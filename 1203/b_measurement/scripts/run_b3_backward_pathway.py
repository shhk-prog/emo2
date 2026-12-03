#!/usr/bin/env python3
"""B3：後方経路の検証 — 81 候補同時尤度での E[V] 変化を「V 数字トークン項」と「V より後のトークン項」に厳密分解（GPU 用）。

設計（レビュー修正 2＋窓重複検査・純粋後方窓の追加）:
- 81 候補 c=(v, a) のトークン長 m（一定）に対し、平均対数尤度を
    mean_ll(c) = S_pre(c) + S_V(c) + S_post(c)
  の 3 つの非重複区間に厳密分解する:
    - S_pre(c)  : V 数字トークンより前のトークン和 / m
    - S_V(c)    : V 数字トークン 1 トークンの対数尤度 / m（前方経路）
    - S_post(c) : V 数字トークンより後のトークン（A 数字・カンマ・閉じ括弧等）の和 / m（後方経路）
- 2 つの除去窓条件を並べて評価し、純粋な後方経路を切り出す:
    A) ``pre_A_window_g8``   : G8 必要性設定（window-window-pre_A, span_len=8）の窓。
       窓内に ``pre_V``（および ``V_value``）が含まれるかを明示検査して出力へ記録する。
    B) ``post_v_only_window``: 補助条件として、V 数字トークンより厳密に後の位置のみ
       （``p > V_value`` かつ ``p <= pre_A``）に限定した窓。``pre_V`` を含まないため、
       因果マスクにより V 数字項の変化は 0.0 となり、純粋な後方経路のみを切り出せる。
- 各窓条件で 3 成分（``total_joint81`` / ``v_token_only_forward`` / ``post_v_tokens_only_backward``）を
  算出し、CSV・JSON・図 3（2 パネル比較）へ保存する。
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


def inspect_pre_a_window(
    pos_a: list[int],
    cand_start: int,
    stage_offsets: dict[str, int],
) -> dict[str, Any]:
    """pre_A 除去窓に pre_V や V_value が含まれるかを検査し、V 数字より厳密に後の補助窓を返す。"""
    pre_v_abs = int(cand_start) + int(stage_offsets["pre_V"])
    v_val_abs = int(cand_start) + int(stage_offsets["V_value"])
    pre_a_abs = int(cand_start) + int(stage_offsets["pre_A"])
    pos_sorted = sorted(int(p) for p in pos_a)
    post_v_only = [p for p in pos_sorted if p > v_val_abs]
    if not post_v_only:
        raise ValueError(
            f"V 数字位置 ({v_val_abs}) より後のトークンが pre_A 窓 ({pos_sorted}) に存在しない"
        )
    return {
        "pre_v_abs_pos": pre_v_abs,
        "v_value_abs_pos": v_val_abs,
        "pre_a_abs_pos": pre_a_abs,
        "window_positions": pos_sorted,
        "window_rel_cand_positions": [p - int(cand_start) for p in pos_sorted],
        "window_len": len(pos_sorted),
        "window_includes_pre_v": pre_v_abs in pos_sorted,
        "window_includes_v_value": v_val_abs in pos_sorted,
        "window_n_positions_le_pre_v": sum(1 for p in pos_sorted if p <= pre_v_abs),
        "post_v_only_positions": post_v_only,
        "post_v_only_rel_cand_positions": [p - int(cand_start) for p in post_v_only],
        "post_v_only_len": len(post_v_only),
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

    if patch is not None:
        if not positions:
            raise ValueError("patch 指定時の positions が空")
        min_seq = min(len(ids) for ids in seqs)
        if any(not (0 <= int(p) < min_seq) for p in positions):
            raise IndexError(f"patch 位置 {positions} が候補系列長 {min_seq} の範囲外")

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
    modes = list(dict.fromkeys(summary_df["window_mode"].tolist()))
    n_panels = max(1, len(modes))
    fig, axes = plt.subplots(
        1, n_panels, figsize=(6.2 * n_panels, 4.4), sharey=True, squeeze=False
    )
    colors = ["#E45756", "#4C78A8", "#F58518"]
    for idx_m, mode in enumerate(modes):
        ax = axes[0, idx_m]
        sub = summary_df[summary_df["window_mode"] == mode].reset_index(drop=True)
        x = np.arange(len(sub))
        ax.bar(x, sub["toward_neutral_V"], color=colors[: len(sub)], width=0.55)
        yerr_lo = np.maximum(sub["toward_neutral_V"] - sub["ci_lower"], 0.0)
        yerr_hi = np.maximum(sub["ci_upper"] - sub["toward_neutral_V"], 0.0)
        ax.errorbar(
            x,
            sub["toward_neutral_V"],
            yerr=[yerr_lo, yerr_hi],
            fmt="none",
            color="black",
            capsize=4,
        )
        ax.axhline(0.0, color="black", linewidth=1.0)
        ax.set_xticks(x)
        ax.set_xticklabels(sub["component"], fontsize=8.5, rotation=12)
        inc_pre_v = bool(sub["window_includes_pre_v"].iloc[0])
        w_len = int(sub["window_len"].iloc[0])
        ax.set_title(
            f"{mode}\n(len={w_len}, includes_pre_V={inc_pre_v})",
            fontsize=10,
        )
        if idx_m == 0:
            ax.set_ylabel("V-axis Toward-Neutral Shift Under Ablation")
    fig.suptitle(
        "B3: Joint81 E[V] Decomposition — G8 pre_A Window vs. Strictly Post-V Window",
        fontsize=11,
    )
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    fig.savefig(out_pdf)
    plt.close(fig)


def _evaluate_window_mode(
    engine: Any,
    fit_df: pd.DataFrame,
    eval_df: pd.DataFrame,
    *,
    model_key: str,
    dataset: str,
    phase: str,
    layers: list[int],
    span_len: int,
    window_mode: str,
    v_values: np.ndarray,
    n_boot: int,
    seed: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """単一の窓条件（pre_A_window_g8 または post_v_only_window）で Fit + Eval 分解を実行する。"""
    if window_mode not in ("pre_A_window_g8", "post_v_only_window"):
        raise ValueError(f"未知の window_mode: {window_mode!r}")

    def _resolve_positions(prep_a: Any) -> tuple[list[int], dict[str, Any]]:
        pos_g8 = engine.site_positions(prep_a, span_len)
        info = inspect_pre_a_window(
            pos_g8,
            int(prep_a.joint["cand_start"]),
            prep_a.joint["stage_offsets"],
        )
        if window_mode == "pre_A_window_g8":
            return info["window_positions"], info
        return info["post_v_only_positions"], info

    h_cli_fit, h_neu_fit = [], []
    fit_includes_pre_v: list[bool] = []
    fit_includes_v_val: list[bool] = []
    sample_window_info: dict[str, Any] | None = None

    for _, r in fit_df.iterrows():
        pc = engine.prepare(str(r["text_affective"]), task="self", stage="pre_A")
        pn = engine.prepare(str(r["text_neutral"]), task="self", stage="pre_A")
        pos_c, info_c = _resolve_positions(pc)
        pos_n, _ = _resolve_positions(pn)
        if sample_window_info is None:
            sample_window_info = info_c
        fit_includes_pre_v.append(
            info_c["window_includes_pre_v"]
            if window_mode == "pre_A_window_g8"
            else False
        )
        fit_includes_v_val.append(
            info_c["window_includes_v_value"]
            if window_mode == "pre_A_window_g8"
            else False
        )
        h_cli_fit.append(engine.capture_site(pc, layers, pos_c))
        h_neu_fit.append(engine.capture_site(pn, layers, pos_n))

    q_arr, mu_arr = _fit_rank1_direction_per_layer(
        np.stack(h_cli_fit), np.stack(h_neu_fit)
    )

    tn_total, tn_v_only, tn_post_v_only = [], [], []
    max_v_ll_diffs, max_post_ll_diffs = [], []
    pair_rows: list[dict[str, Any]] = []

    for _, r in eval_df.iterrows():
        t_cli = str(r["text_affective"])
        t_neu = str(r["text_neutral"])
        p_cli_a = engine.prepare(t_cli, task="self", stage="pre_A")
        p_neu_a = engine.prepare(t_neu, task="self", stage="pre_A")
        pos_eval, info_eval = _resolve_positions(p_cli_a)
        inc_pre_v = (
            info_eval["window_includes_pre_v"]
            if window_mode == "pre_A_window_g8"
            else False
        )
        inc_v_val = (
            info_eval["window_includes_v_value"]
            if window_mode == "pre_A_window_g8"
            else False
        )
        rel_pos = (
            info_eval["window_rel_cand_positions"]
            if window_mode == "pre_A_window_g8"
            else info_eval["post_v_only_rel_cand_positions"]
        )

        rows_cli = engine.capture_site_rows(p_cli_a, layers, pos_eval)  # (81, L, T, D)
        patched = rows_cli.copy()
        for li in range(len(layers)):
            for ti in range(len(pos_eval)):
                q = q_arr[li, ti]
                mu = mu_arr[li, ti]
                centered = rows_cli[:, li, ti, :] - mu
                patched[:, li, ti, :] = rows_cli[:, li, ti, :] - (centered @ q) @ q.T

        ll_cli_clean, v_idx = _score_per_token_ll_joint81(
            engine, p_cli_a, layers=layers, positions=pos_eval, patch=None
        )
        ll_cli_abl, _ = _score_per_token_ll_joint81(
            engine, p_cli_a, layers=layers, positions=pos_eval, patch=patched
        )
        ll_neu_clean, _ = _score_per_token_ll_joint81(
            engine, p_neu_a, layers=layers, positions=pos_eval, patch=None
        )

        ev_neu = _expected_v_from_mean_ll(ll_neu_clean.mean(axis=1), v_values)
        dec = decompose_joint81_v_shift(ll_cli_clean, ll_cli_abl, v_idx, v_values)
        sgn = 1.0 if (dec["ev_clean"] - ev_neu) >= 0.0 else -1.0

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
                "window_mode": window_mode,
                "pair_id": r["pair_id"],
                "window_len": len(pos_eval),
                "window_includes_pre_v": inc_pre_v,
                "window_includes_v_value": inc_v_val,
                "window_rel_cand_positions": json.dumps(rel_pos),
                "natural_sign": sgn,
                "toward_neutral_total": t_tot,
                "toward_neutral_v_token_only": t_v,
                "toward_neutral_post_v_only": t_post,
                "residual_interaction": float(-sgn * dec["residual_interaction"]),
                "max_abs_v_token_ll_diff": dec["max_abs_v_token_ll_diff"],
                "max_abs_post_v_ll_diff": dec["max_abs_post_v_ll_diff"],
            }
        )

    window_includes_pre_v_any = any(bool(r["window_includes_pre_v"]) for r in pair_rows)
    window_includes_v_val_any = any(
        bool(r["window_includes_v_value"]) for r in pair_rows
    )
    window_len_used = int(pair_rows[0]["window_len"]) if pair_rows else 0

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
            n_boot=n_boot,
            seed=seed,
        )["mean"]
        res_rows.append(
            {
                "model": model_key,
                "dataset": dataset,
                "phase": phase,
                "window_mode": window_mode,
                "window_len": window_len_used,
                "window_includes_pre_v": window_includes_pre_v_any,
                "window_includes_v_value": window_includes_v_val_any,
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

    mode_meta = {
        "window_mode": window_mode,
        "window_len": window_len_used,
        "window_includes_pre_v": window_includes_pre_v_any,
        "window_includes_v_value": window_includes_v_val_any,
        "fit_includes_pre_v_any": any(fit_includes_pre_v),
        "fit_includes_v_value_any": any(fit_includes_v_val),
        "sample_window_geometry": sample_window_info,
        "backward_pathway_share": backward_share,
        "max_abs_v_token_ll_diff_overall": float(max(max_v_ll_diffs)),
        "max_abs_post_v_ll_diff_overall": float(max(max_post_ll_diffs)),
    }
    return res_rows, pair_rows, mode_meta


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
            "design": "joint81_per_token_ll_decomposition_with_post_v_only_aux",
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

        all_res_rows: list[dict[str, Any]] = []
        all_pair_rows: list[dict[str, Any]] = []
        by_mode_meta: dict[str, Any] = {}

        for w_mode in ("pre_A_window_g8", "post_v_only_window"):
            r_rows, p_rows, m_meta = _evaluate_window_mode(
                engine,
                fit_df,
                eval_df,
                model_key=model_key,
                dataset=dataset,
                phase=phase,
                layers=layers,
                span_len=int(b3_cfg["span_len"]),
                window_mode=w_mode,
                v_values=v_values,
                n_boot=int(b3_cfg["n_boot"]),
                seed=int(b3_cfg["seed"]),
            )
            all_res_rows.extend(r_rows)
            all_pair_rows.extend(p_rows)
            by_mode_meta[w_mode] = m_meta

        summary_df = pd.DataFrame(all_res_rows)
        summary_df.to_csv(run.path("b3_backward_pathway.csv"), index=False)
        pd.DataFrame(all_pair_rows).to_csv(run.path("b3_pair_level.csv"), index=False)
        _plot_fig3(
            summary_df,
            run.path("fig3_backward_pathway.png"),
            run.path("fig3_backward_pathway.pdf"),
        )
        run.write_json(
            "b3_summary.json",
            {
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "by_window_mode": by_mode_meta,
                "rows": all_res_rows,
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
