#!/usr/bin/env python3
"""B3：後方経路の検証（pre_A 部分空間除去を同時尤度 vs 単一トークン V 読み取りで比較、GPU 用）。

仕様（実装計画書 §3）:
- G8 の必要性設定（window-window-pre_A：5 層 × 直前 8 トークン）での行ごと部分空間除去を、
  (a) 81 候補同時尤度の V 読み取り（後方経路が存在するため非ゼロの「見かけの V 効果」が生じ得る）
  (b) 単一トークン数字 V 読み取り（pre_V 位置は pre_A より手前のため構造的に 0.0 になる）
  の両方で実測し、図 3（fig3_backward_pathway.png）および比較表を出力する。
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
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.hooks import subspace_ablate
from followup_core.paths import (
    FOLLOWUP_ROOT,
    POST_ICLR_ROOT,
    ensure_post_iclr_imports,
)
from followup_core.readout import (
    digit_distribution,
    joint81_expected,
    verify_single_token_digits,
)
from followup_core.runner import FollowupRun, make_run_id
from followup_core.sites import resolve_site

ensure_post_iclr_imports()
import u0_model
import u0_stats


def _fit_rank2_direction_per_layer(
    h_cli: np.ndarray, h_neu: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """(N_fit, L, T, D) の Clinical/Neutral 差分から各 (L, T) の正規直交基底 Q (L, T, D, 1) と μ を推定。"""
    diff = (h_cli - h_neu).mean(axis=0)  # (L, T, D)
    mu = h_neu.mean(axis=0)  # (L, T, D)
    norms = np.linalg.norm(diff, axis=-1, keepdims=True)
    q = diff / np.clip(norms, 1e-8, None)
    return q[..., None].astype(np.float32), mu.astype(
        np.float32
    )  # (L, T, D, 1), (L, T, D)


def _plot_fig3(summary_df: pd.DataFrame, out_png: Path, out_pdf: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    x = np.arange(len(summary_df))
    ax.bar(x, summary_df["toward_neutral_V"], color=["#E45756", "#4C78A8"], width=0.55)
    yerr_lo = summary_df["toward_neutral_V"] - summary_df["ci_lower"]
    yerr_hi = summary_df["ci_upper"] - summary_df["toward_neutral_V"]
    ax.errorbar(
        x,
        summary_df["toward_neutral_V"],
        yerr=[np.maximum(yerr_lo, 0), np.maximum(yerr_hi, 0)],
        fmt="none",
        color="black",
        capsize=4,
    )
    ax.axhline(0.0, color="black", linewidth=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(summary_df["readout"], fontsize=10)
    ax.set_ylabel("Apparent V-axis Toward-Neutral Shift (pre_A ablation)")
    ax.set_title("B3: Backward Pathway Artifact Under Joint81 vs. Single-Token Readout")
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

        # Fit 部分空間（pre_A window-window）
        h_cli_fit, h_neu_fit = [], []
        for _, r in fit_df.iterrows():
            pc = engine.prepare(str(r["text_affective"]), task="self", stage="pre_A")
            pn = engine.prepare(str(r["text_neutral"]), task="self", stage="pre_A")
            pos_c = engine.site_positions(pc, int(b3_cfg["span_len"]))
            pos_n = engine.site_positions(pn, int(b3_cfg["span_len"]))
            h_cli_fit.append(engine.capture_site(pc, layers, pos_c))
            h_neu_fit.append(engine.capture_site(pn, layers, pos_n))

        q_arr, mu_arr = _fit_rank2_direction_per_layer(
            np.stack(h_cli_fit), np.stack(h_neu_fit)
        )

        # Eval: (a) 同時尤度 V 読み取り vs (b) 単一トークン V 読み取り
        tn_joint81, tn_single_tok = [], []
        pair_rows: list[dict[str, Any]] = []

        for _, r in eval_df.iterrows():
            t_cli = str(r["text_affective"])
            t_neu = str(r["text_neutral"])
            p_cli_a = engine.prepare(t_cli, task="self", stage="pre_A")
            p_neu_a = engine.prepare(t_neu, task="self", stage="pre_A")
            p_cli_v = engine.prepare(t_cli, task="self", stage="pre_V")
            p_neu_v = engine.prepare(t_neu, task="self", stage="pre_V")
            pos_a = engine.site_positions(p_cli_a, int(b3_cfg["span_len"]))

            # (a) 同時尤度（row-wise pre_A ablation）
            rows_cli = engine.capture_site_rows(p_cli_a, layers, pos_a)  # (B, L, T, D)
            # h' = h - Q Q^T (h - mu)
            patched = rows_cli.copy()
            for li in range(len(layers)):
                for ti in range(len(pos_a)):
                    q = q_arr[li, ti]  # (D, 1)
                    mu = mu_arr[li, ti]  # (D,)
                    centered = rows_cli[:, li, ti, :] - mu
                    patched[:, li, ti, :] = (
                        rows_cli[:, li, ti, :] - (centered @ q) @ q.T
                    )

            j_cli = joint81_expected(
                engine, p_cli_a, layers=layers, positions=pos_a, patch=None
            ).ev
            j_neu = joint81_expected(
                engine, p_neu_a, layers=layers, positions=pos_a, patch=None
            ).ev
            j_abl = joint81_expected(
                engine, p_cli_a, layers=layers, positions=pos_a, patch=patched
            ).ev
            sgn_j = 1.0 if (j_cli - j_neu) >= 0 else -1.0
            tn_j = sgn_j * (j_cli - j_abl)

            # (b) 単一トークン V 読み取り（pre_V プレフィックスに pre_A 位置のフックを渡す）
            # pre_A の位置は pre_V プレフィックス長より後ろのため、構造的に V ロジットへ影響しない
            hooks_pre_a = [
                (
                    layers[li],
                    [pos_a[ti]],
                    subspace_ablate(q_arr[li, ti], mu_arr[li, ti]),
                )
                for li in range(len(layers))
                for ti in range(len(pos_a))
            ]
            st_cli = digit_distribution(
                p_cli_v, "V", engine=engine, pad_to=int(b3_cfg["pad_to"])
            ).expected
            st_neu = digit_distribution(
                p_neu_v, "V", engine=engine, pad_to=int(b3_cfg["pad_to"])
            ).expected
            st_abl = digit_distribution(
                p_cli_v,
                "V",
                engine=engine,
                hooks=hooks_pre_a,
                pad_to=int(b3_cfg["pad_to"]),
            ).expected
            sgn_s = 1.0 if (st_cli - st_neu) >= 0 else -1.0
            tn_s = sgn_s * (st_cli - st_abl)

            tn_joint81.append(tn_j)
            tn_single_tok.append(tn_s)
            pair_rows.append(
                {
                    "pair_id": r["pair_id"],
                    "joint81_toward_neutral_V": float(tn_j),
                    "single_token_toward_neutral_V": float(tn_s),
                }
            )

        res_rows: list[dict[str, Any]] = []
        for label, vals in (
            ("joint81_mean_ll", tn_joint81),
            ("single_token_digit", tn_single_tok),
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
                    "readout": label,
                    "n_eval": len(arr),
                    "toward_neutral_V": float(b["estimate"]),
                    "ci_lower": float(b["ci_lower"]),
                    "ci_upper": float(b["ci_upper"]),
                    "max_abs_shift": float(np.max(np.abs(arr))),
                }
            )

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
            {"elapsed_sec": round(time.perf_counter() - t0, 2), "rows": res_rows},
        )
        print(f"[B3 OK] {run.out_dir} ({time.perf_counter() - t0:.1f}s)")
        return run.out_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B3: Backward pathway verification (pre_A ablation on V readout)"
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
