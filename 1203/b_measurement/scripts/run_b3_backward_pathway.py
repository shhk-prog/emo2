#!/usr/bin/env python3
"""B3：後方経路の検証 — 81 候補同時尤度での E[V] 変化を「V 数字トークン項」と「V より後のトークン項」に厳密分解（GPU 用）。

設計（レビュー修正 2）:
- 81 候補 c=(v, a) のトークン長 m（一定）に対し、平均対数尤度を
    mean_ll(c) = S_pre(c) + S_V(c) + S_post(c)
  の 3 つの非重複区間に厳密分解する:
    - S_pre(c)  : V 数字トークンより前のトークン和 / m
    - S_V(c)    : V 数字トークン 1 トークンの対数尤度 / m（前方経路）
    - S_post(c) : V 数字トークンより後のトークン（A 数字・カンマ・閉じ括弧等）の和 / m（後方経路）
- G8 必要性設定（window-window-pre_A）での行ごと射影除去前後について、同一の 81 候補 softmax で次を比較する:
    1) total_joint81            : S_pre_abl + S_V_abl + S_post_abl による E[V] 変化（全変化）
    2) v_token_only_forward     : S_pre_clean + S_V_abl + S_post_clean による E[V] 変化（V 数字項のみ介入）
    3) post_v_tokens_only_back  : S_pre_clean + S_V_clean + S_post_abl による E[V] 変化（V 後項のみ介入）
- pre_A での除去がほぼ完全に後者（post_v_tokens_only_back）を通じて E[V] を動かし、
  V 数字トークン項自体は因果マスクにより不変（0.0）であることを数値と図 3 で示す。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.paths import FOLLOWUP_ROOT, POST_ICLR_ROOT, ensure_post_iclr_imports
from followup_core.readout import verify_single_token_digits
from followup_core.runner import FollowupRun, make_run_id
from followup_core.sites import resolve_site

ensure_post_iclr_imports()
import u0_model
import u0_stats
from affective_empathy_eval.models.hooks import ActivationHookManager
from affective_empathy_eval.prompts import get_generation_stage_tokens


def _expected_v_from_mean_ll(mean_ll: np.ndarray, v_values: np.ndarray) -> float:
    ll = np.asarray(mean_ll, dtype=np.float64)
    shifted = ll - np.max(ll)
    ex = np.exp(shifted)
    probs = ex / np.sum(ex)
    return float(np.sum(probs * np.asarray(v_values, dtype=np.float64)))


def decompose_joint81_v_shift(
    per_token_ll_clean: np.ndarray,
    per_token_ll_abl: np.ndarray,
    v_token_idx: int,
    v_values: np.ndarray,
) -> dict[str, float]:
    """81 候補のトークン単位対数尤度 (81, m) から、E[V] の変化を V 数字項と V より後の項へ厳密分解する。"""
    c_ll = np.asarray(per_token_ll_clean, dtype=np.float64)
    a_ll = np.asarray(per_token_ll_abl, dtype=np.float64)
    if c_ll.shape != a_ll.shape or c_ll.ndim != 2:
        raise ValueError(
            f"per_token_ll は同形の 2 次元 (K, m): {c_ll.shape} vs {a_ll.shape}"
        )
    _, m = c_ll.shape
    jv = int(v_token_idx)
    if not (0 <= jv < m):
        raise ValueError(f"v_token_idx={jv} が候補トークン長 m={m} の範囲外")

    s_pre_c = c_ll[:, :jv].sum(axis=1) / m
    s_v_c = c_ll[:, jv] / m
    s_post_c = c_ll[:, jv + 1 :].sum(axis=1) / m

    s_pre_a = a_ll[:, :jv].sum(axis=1) / m
    s_v_a = a_ll[:, jv] / m
    s_post_a = a_ll[:, jv + 1 :].sum(axis=1) / m

    ev_clean = _expected_v_from_mean_ll(s_pre_c + s_v_c + s_post_c, v_values)
    ev_abl_total = _expected_v_from_mean_ll(s_pre_a + s_v_a + s_post_a, v_values)
    ev_v_only = _expected_v_from_mean_ll(s_pre_c + s_v_a + s_post_c, v_values)
    ev_post_v_only = _expected_v_from_mean_ll(s_pre_c + s_v_c + s_post_a, v_values)

    shift_total = ev_abl_total - ev_clean
    shift_v_only = ev_v_only - ev_clean
    shift_post_v_only = ev_post_v_only - ev_clean
    max_abs_v_ll_diff = float(np.max(np.abs(a_ll[:, jv] - c_ll[:, jv])))
    max_abs_post_v_ll_diff = (
        float(np.max(np.abs(a_ll[:, jv + 1 :] - c_ll[:, jv + 1 :])))
        if jv + 1 < m
        else 0.0
    )

    return {
        "ev_clean": float(ev_clean),
        "ev_abl_total": float(ev_abl_total),
        "ev_v_token_only": float(ev_v_only),
        "ev_post_v_only": float(ev_post_v_only),
        "shift_total": float(shift_total),
        "shift_v_token_only": float(shift_v_only),
        "shift_post_v_only": float(shift_post_v_only),
        "residual_interaction": float(shift_total - shift_v_only - shift_post_v_only),
        "max_abs_v_token_ll_diff": max_abs_v_ll_diff,
        "max_abs_post_v_ll_diff": max_abs_post_v_ll_diff,
    }


def _score_per_token_ll_joint81(
    engine: Any,
    prep: Any,
    *,
    layers: list[int],
    positions: list[int],
    patch: np.ndarray | None = None,
) -> tuple[np.ndarray, int]:
    """81 候補の各トークン対数尤度 (81, m) と候補内 V 数字位置 v_token_idx を返す。"""
    tok = engine.bundle.tokenizer
    cand_strings = [c["json_str"] for c in engine.candidates]
    seqs, starts, length, pad_id = u0_model.build_joint_batch(
        tok, prep.prompt, cand_strings, engine.numerics.pad_to
    )
    cand_lens = [len(ids) - st for ids, st in zip(seqs, starts, strict=True)]
    if len(set(cand_lens)) != 1:
        raise ValueError(f"候補トークン長が一定でない: {set(cand_lens)}")
    m = cand_lens[0]

    # 候補内 V 数字トークン位置をテンプレートから同定
    tpl_str = cand_strings[u0_model.TEMPLATE_CANDIDATE_INDEX]
    tpl_toks = tok.encode(tpl_str, add_special_tokens=False)
    offsets = get_generation_stage_tokens(tpl_toks, tok, candidate_str=tpl_str)
    v_token_idx = int(offsets["V_value"])

    device = next(engine.bundle.model.parameters()).device
    inp, att = u0_model._pad_tensors(seqs, length, pad_id, device)

    def _forward_ctx():
        hm = ActivationHookManager(engine.bundle.adapter)
        for i, li in enumerate(layers):
            hm.register_patch_hook(
                layer_idx=int(li),
                patch_tensor=torch.tensor(patch[:, i], device=engine.bundle.device),
                token_indices=list(positions),
                hook_point=engine.hook_point,
            )
        return hm

    with torch.no_grad():
        if patch is not None:
            with _forward_ctx():
                outputs = engine.bundle.model(input_ids=inp, attention_mask=att)
        else:
            outputs = engine.bundle.model(input_ids=inp, attention_mask=att)
        logits = outputs.logits
        min_step = max(0, min(starts) - 1)
        log_probs = F.log_softmax(logits[:, min_step:-1, :].float(), dim=-1)

    per_tok = np.zeros((len(seqs), m), dtype=np.float64)
    for i, (ids, c_start) in enumerate(zip(seqs, starts, strict=True)):
        for j, tid in enumerate(ids[c_start:]):
            rel = (c_start - 1 + j) - min_step
            per_tok[i, j] = float(log_probs[i, rel, tid].item())
    return per_tok, v_token_idx


def _fit_rank1_direction_per_layer(
    h_cli: np.ndarray, h_neu: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """(N_fit, L, T, D) の Clinical/Neutral 差分から各 (L, T) の正規直交基底 Q (L, T, D, 1) と μ を推定。"""
    diff = (h_cli - h_neu).mean(axis=0)
    mu = h_neu.mean(axis=0)
    norms = np.linalg.norm(diff, axis=-1, keepdims=True)
    q = diff / np.clip(norms, 1e-8, None)
    return q[..., None].astype(np.float32), mu.astype(np.float32)


def _plot_fig3(summary_df: pd.DataFrame, out_png: Path, out_pdf: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    x = np.arange(len(summary_df))
    colors = ["#E45756", "#4C78A8", "#F58518"]
    ax.bar(
        x, summary_df["toward_neutral_V"], color=colors[: len(summary_df)], width=0.55
    )
    yerr_lo = np.maximum(summary_df["toward_neutral_V"] - summary_df["ci_lower"], 0.0)
    yerr_hi = np.maximum(summary_df["ci_upper"] - summary_df["toward_neutral_V"], 0.0)
    ax.errorbar(
        x,
        summary_df["toward_neutral_V"],
        yerr=[yerr_lo, yerr_hi],
        fmt="none",
        color="black",
        capsize=4,
    )
    ax.axhline(0.0, color="black", linewidth=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(summary_df["component"], fontsize=9)
    ax.set_ylabel("V-axis Toward-Neutral Shift Under pre_A Ablation")
    ax.set_title(
        "B3: Decomposition of Joint81 E[V] Shift (Forward V-Token vs. Backward Post-V Terms)"
    )
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    fig.savefig(out_pdf)
    plt.close(fig)


def run_b3(
    model_key: str,
    dataset: str,
    phase: str,
    *,
    device: str,
    out_root: Path,
    dry_run: bool = False,
    seq: int = 1,
    run_id: str | None = None,
) -> Path:
    cfg = yaml.safe_load(
        (FOLLOWUP_ROOT / "b_measurement" / "configs" / "b2_b3_models.yaml").read_text(
            encoding="utf-8"
        )
    )
    b3_cfg = cfg["b3"]
    site = resolve_site(model_key, position="pre_A")

    data_dir = POST_ICLR_ROOT / "g8" / "data" / f"{dataset}_192"
    df_all = pd.read_csv(data_dir / "g8_pairs.csv")
    split = json.loads((data_dir / "g8_split.json").read_text(encoding="utf-8"))
    key = "discovery" if phase == "disc" else "confirmation"
    pids = (
        set(split[key]) if isinstance(split[key], list) else set(split[key]["pair_ids"])
    )
    pairs_df = df_all[df_all["pair_id"].isin(pids)].copy().reset_index(drop=True)
    if dry_run:
        pairs_df = pairs_df.head(int(b3_cfg["dry_run_n_pairs"])).reset_index(drop=True)

    n_fit = max(2, len(pairs_df) // 2)
    fit_df = pairs_df.iloc[:n_fit].reset_index(drop=True)
    eval_df = pairs_df.iloc[n_fit:].reset_index(drop=True)

    rid = run_id or make_run_id(
        "B3" + ("dry" if dry_run else ""), model_key, dataset, phase, seq
    )
    t0 = time.perf_counter()

    with FollowupRun(
        out_root,
        rid,
        "B3",
        extra_meta={
            "model_key": model_key,
            "model_id": site.model_id,
            "dataset": dataset,
            "phase": phase,
            "dry_run": dry_run,
            "design": "joint81_per_token_ll_decomposition",
        },
    ) as run:
        bundle = u0_model.load_pinned_model(
            site.model_id,
            device=device,
            models_config=str(POST_ICLR_ROOT / "configs" / "models.yaml"),
        )
        verify_single_token_digits(bundle.tokenizer)

        numerics = u0_model.Numerics(
            capture_mode="batch_aligned", pad_to=int(b3_cfg["pad_to"])
        )
        engine = u0_model.HFEngine(
            bundle,
            layer=site.single_layer,
            space="va81",
            batch_size=int(b3_cfg["batch_size"]),
            numerics=numerics,
        )
        layers = list(site.window_layers)
        v_values = np.array([c["valence"] for c in engine.candidates], dtype=np.float64)

        # Fit 部分空間（pre_A window-window）
        h_cli_fit, h_neu_fit = [], []
        for _, r in fit_df.iterrows():
            pc = engine.prepare(str(r["text_affective"]), task="self", stage="pre_A")
            pn = engine.prepare(str(r["text_neutral"]), task="self", stage="pre_A")
            pos_c = engine.site_positions(pc, int(b3_cfg["span_len"]))
            pos_n = engine.site_positions(pn, int(b3_cfg["span_len"]))
            h_cli_fit.append(engine.capture_site(pc, layers, pos_c))
            h_neu_fit.append(engine.capture_site(pn, layers, pos_n))

        q_arr, mu_arr = _fit_rank1_direction_per_layer(
            np.stack(h_cli_fit), np.stack(h_neu_fit)
        )

        # Eval: 81 候補のトークン単位対数尤度から V 数字項 vs V 後項を厳密分解
        tn_total, tn_v_only, tn_post_v_only = [], [], []
        max_v_ll_diffs, max_post_ll_diffs = [], []
        pair_rows: list[dict[str, Any]] = []

        for _, r in eval_df.iterrows():
            t_cli = str(r["text_affective"])
            t_neu = str(r["text_neutral"])
            p_cli_a = engine.prepare(t_cli, task="self", stage="pre_A")
            p_neu_a = engine.prepare(t_neu, task="self", stage="pre_A")
            pos_a = engine.site_positions(p_cli_a, int(b3_cfg["span_len"]))

            rows_cli = engine.capture_site_rows(p_cli_a, layers, pos_a)  # (81, L, T, D)
            patched = rows_cli.copy()
            for li in range(len(layers)):
                for ti in range(len(pos_a)):
                    q = q_arr[li, ti]
                    mu = mu_arr[li, ti]
                    centered = rows_cli[:, li, ti, :] - mu
                    patched[:, li, ti, :] = (
                        rows_cli[:, li, ti, :] - (centered @ q) @ q.T
                    )

            ll_cli_clean, v_idx = _score_per_token_ll_joint81(
                engine, p_cli_a, layers=layers, positions=pos_a, patch=None
            )
            ll_cli_abl, _ = _score_per_token_ll_joint81(
                engine, p_cli_a, layers=layers, positions=pos_a, patch=patched
            )
            ll_neu_clean, _ = _score_per_token_ll_joint81(
                engine, p_neu_a, layers=layers, positions=pos_a, patch=None
            )

            ev_neu = _expected_v_from_mean_ll(ll_neu_clean.mean(axis=1), v_values)
            dec = decompose_joint81_v_shift(ll_cli_clean, ll_cli_abl, v_idx, v_values)
            sgn = 1.0 if (dec["ev_clean"] - ev_neu) >= 0.0 else -1.0

            # toward_neutral = sgn * (ev_clean - ev_after) = -sgn * shift
            t_tot = float(-sgn * dec["shift_total"])
            t_v = float(-sgn * dec["shift_v_token_only"])
            t_post = float(-sgn * dec["shift_post_v_only"])

            tn_total.append(t_tot)
            tn_v_only.append(t_v)
            tn_post_v_only.append(t_post)
            max_v_ll_diffs.append(dec["max_abs_v_token_ll_diff"])
            max_post_ll_diffs.append(dec["max_abs_post_v_ll_diff"])

            pair_rows.append(
                {
                    "pair_id": r["pair_id"],
                    "natural_sign": sgn,
                    "toward_neutral_total": t_tot,
                    "toward_neutral_v_token_only": t_v,
                    "toward_neutral_post_v_only": t_post,
                    "residual_interaction": float(-sgn * dec["residual_interaction"]),
                    "max_abs_v_token_ll_diff": dec["max_abs_v_token_ll_diff"],
                    "max_abs_post_v_ll_diff": dec["max_abs_post_v_ll_diff"],
                }
            )

        res_rows: list[dict[str, Any]] = []
        for label, vals in (
            ("total_joint81", tn_total),
            ("v_token_only_forward", tn_v_only),
            ("post_v_tokens_only_backward", tn_post_v_only),
        ):
            arr = np.asarray(vals, dtype=np.float64)
            b = u0_stats.bootstrap_many(
                {"mean": lambda x: float(np.mean(x))},
                {"x": arr},
                n_boot=int(b3_cfg["n_boot"]),
                seed=int(b3_cfg["seed"]),
            )["mean"]
            res_rows.append(
                {
                    "model": model_key,
                    "dataset": dataset,
                    "phase": phase,
                    "component": label,
                    "n_eval": len(arr),
                    "toward_neutral_V": float(b["estimate"]),
                    "ci_lower": float(b["ci_lower"]),
                    "ci_upper": float(b["ci_upper"]),
                    "max_abs_shift": float(np.max(np.abs(arr))),
                }
            )

        tot_est = res_rows[0]["toward_neutral_V"]
        post_est = res_rows[2]["toward_neutral_V"]
        backward_share = float(post_est / tot_est) if abs(tot_est) > 1e-12 else None

        summary_df = pd.DataFrame(res_rows)
        summary_df.to_csv(run.path("b3_backward_pathway.csv"), index=False)
        pd.DataFrame(pair_rows).to_csv(run.path("b3_pair_level.csv"), index=False)
        _plot_fig3(
            summary_df,
            run.path("fig3_backward_pathway.png"),
            run.path("fig3_backward_pathway.pdf"),
        )
        run.write_json(
            "b3_summary.json",
            {
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "backward_pathway_share": backward_share,
                "max_abs_v_token_ll_diff_overall": float(max(max_v_ll_diffs)),
                "max_abs_post_v_ll_diff_overall": float(max(max_post_ll_diffs)),
                "rows": res_rows,
            },
        )
        print(f"[B3 OK] {run.out_dir} ({time.perf_counter() - t0:.1f}s)")
        return run.out_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B3: Backward pathway decomposition of Joint81 E[V] shift under pre_A ablation"
    )
    parser.add_argument(
        "--model", type=str, required=True, choices=["qwen1.5b", "qwen7b", "llama8b"]
    )
    parser.add_argument(
        "--dataset", type=str, required=True, choices=["emobank", "goemotions"]
    )
    parser.add_argument("--phase", type=str, default="conf", choices=["disc", "conf"])
    parser.add_argument("--device", type=str, default="cuda:0")
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--seq", type=int, default=1)
    parser.add_argument("--run-id", type=str, default=None)
    args = parser.parse_args()

    run_b3(
        args.model,
        args.dataset,
        args.phase,
        device=args.device,
        out_root=Path(args.out_root),
        dry_run=args.dry_run,
        seq=args.seq,
        run_id=args.run_id,
    )


if __name__ == "__main__":
    main()
