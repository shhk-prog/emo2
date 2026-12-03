#!/usr/bin/env python3
"""B4：位置 × 層の介入感度地図（既存 G3・G6・G8 の実測集計、CPU のみ）。

入力（読み取り専用）:
- post_iclr/results/rebuttal/g3_independent_gate/*/results_table.csv
- post_iclr/results/rebuttal/g6_sensitivity/*/results_table.csv
- post_iclr/results/rebuttal/g8_independent_eval/*/sensitivity_results_table.csv

出力（1203/b_measurement/results/<run_id>/）:
- b4_sensitivity_map.csv
- b4_coverage_report.json（既存値で足りるか、追加全層スイープが必要かの判定）
- fig2_sensitivity_map.png / fig2_sensitivity_map.pdf
- manifest.json（protection.unchanged = True）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.paths import FOLLOWUP_ROOT, POST_ICLR_ROOT
from followup_core.runner import FollowupRun, make_run_id


def _extract_position(cond: str) -> str:
    for pos in ("prompt_end", "pre_V", "pre_A"):
        if pos in cond:
            return pos
    return "other"


def _extract_layer_mode(cond: str) -> str:
    if cond.startswith("window-"):
        return "window"
    if cond.startswith("single-"):
        return "single"
    return "single"


def collect_sensitivity_rows() -> pd.DataFrame:
    reb = POST_ICLR_ROOT / "results" / "rebuttal"
    records: list[dict[str, Any]] = []

    # 1) G6 (AIPsy discovery/confirmation)
    for d in sorted((reb / "g6_sensitivity").iterdir()):
        if not d.is_dir() or "dry" in d.name:
            continue
        mf = d / "manifest.json"
        rt = d / "results_table.csv"
        if not (mf.exists() and rt.exists()):
            continue
        if json.loads(mf.read_text(encoding="utf-8")).get("status") != "completed":
            continue
        df = pd.read_csv(rt)
        sub = df[df["statistic"].isin(["beta_matched", "delta_beta"])]
        for _, r in sub.iterrows():
            cond = str(r["condition"])
            records.append(
                {
                    "source": "G6",
                    "dataset": "aipsy",
                    "run_id": d.name,
                    "model": str(r["model"]),
                    "phase": str(r["phase"]),
                    "condition": cond,
                    "position": _extract_position(cond),
                    "layer_mode": _extract_layer_mode(cond),
                    "axis": str(r["axis"]),
                    "statistic": str(r["statistic"]),
                    "effect_size": float(r["effect_size"]),
                    "ci_lower": float(r["ci_lower"]),
                    "ci_upper": float(r["ci_upper"]),
                }
            )

    # 2) G8 (EmoBank / GoEmotions discovery & confirmation)
    for d in sorted((reb / "g8_independent_eval").iterdir()):
        if not d.is_dir() or "dry" in d.name:
            continue
        mf = d / "manifest.json"
        rt = d / "sensitivity_results_table.csv"
        if not (mf.exists() and rt.exists()):
            continue
        if json.loads(mf.read_text(encoding="utf-8")).get("status") != "completed":
            continue
        ds = (
            "emobank"
            if "emobank" in d.name
            else ("goemotions" if "goemotions" in d.name else "aipsy_moderate")
        )
        df = pd.read_csv(rt)
        sub = df[df["statistic"].isin(["beta_matched", "delta_beta"])]
        for _, r in sub.iterrows():
            cond = str(r["condition"])
            records.append(
                {
                    "source": "G8",
                    "dataset": ds,
                    "run_id": d.name,
                    "model": str(r["model"]),
                    "phase": str(r["phase"]),
                    "condition": cond,
                    "position": _extract_position(cond),
                    "layer_mode": _extract_layer_mode(cond),
                    "axis": str(r["axis"]),
                    "statistic": str(r["statistic"]),
                    "effect_size": float(r["effect_size"]),
                    "ci_lower": float(r["ci_lower"]),
                    "ci_upper": float(r["ci_upper"]),
                }
            )

    return pd.DataFrame(records)


def plot_fig2(df: pd.DataFrame, out_png: Path, out_pdf: Path) -> None:
    sub = df[
        (df["source"] == "G8")
        & (df["phase"] == "discovery")
        & (df["axis"] == "V")
        & (df["statistic"] == "beta_matched")
        & (
            df["condition"].isin(
                ["single-token-prompt_end", "single-token-pre_V", "single-token-pre_A"]
            )
        )
    ].copy()

    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.6), sharey=True)
    for ax, ds in zip(axes, ("emobank", "goemotions")):
        dsub = sub[sub["dataset"] == ds]
        piv = dsub.pivot_table(
            index="run_id", columns="position", values="effect_size", aggfunc="mean"
        ).reindex(columns=["prompt_end", "pre_V", "pre_A"])
        if piv.empty:
            ax.text(0.5, 0.5, f"No data for {ds}", ha="center", va="center")
            continue
        im = ax.imshow(piv.values, aspect="auto", cmap="viridis", vmin=0.0, vmax=1.2)
        ax.set_xticks(range(3))
        ax.set_xticklabels(["prompt_end", "pre_V", "pre_A"])
        ax.set_yticks(range(len(piv.index)))
        ax.set_yticklabels([x.replace(f"g8_{ds}_", "") for x in piv.index], fontsize=8)
        ax.set_title(f"G8 {ds} — V-axis β_matched (single-token)")
        for i in range(piv.shape[0]):
            for j in range(piv.shape[1]):
                val = piv.values[i, j]
                if not np.isnan(val):
                    ax.text(
                        j,
                        i,
                        f"{val:.2f}",
                        ha="center",
                        va="center",
                        color="white" if val < 0.7 else "black",
                        fontsize=8,
                    )
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    fig.savefig(out_pdf)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B4: Position x Layer sensitivity map from G3/G6/G8 (CPU only)"
    )
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--seq", type=int, default=1)
    args = parser.parse_args()

    run_id = args.run_id or make_run_id("B4", "allmodels", "g6_g8", "all", args.seq)
    with FollowupRun(args.out_root, run_id, "B4", extra_meta={"phase": "B"}) as run:
        df = collect_sensitivity_rows()
        df.to_csv(run.path("b4_sensitivity_map.csv"), index=False)
        plot_fig2(
            df,
            run.path("fig2_sensitivity_map.png"),
            run.path("fig2_sensitivity_map.pdf"),
        )

        # 位置ごとのサマリー（G8 Discovery single-token V）
        pos_summary = (
            df[
                (df["source"] == "G8")
                & (df["phase"] == "discovery")
                & (df["axis"] == "V")
                & (df["statistic"] == "beta_matched")
                & (df["condition"].str.startswith("single-token-"))
            ]
            .groupby(["dataset", "position"])["effect_size"]
            .agg(["count", "median", "min", "max"])
            .reset_index()
            .to_dict("records")
        )
        coverage = {
            "total_rows": len(df),
            "positions_covered": sorted(df["position"].unique().tolist()),
            "sources_covered": sorted(df["source"].unique().tolist()),
            "g8_single_token_v_summary": pos_summary,
            "full_layer_sweep_needed": True,
            "note": (
                "G6・G8 は相対深さ 0.7 付近（single/window）の 3 位置（prompt_end / pre_V / pre_A）を網羅している。"
                "位置間の決定的な感度差（prompt_end ≈ 0.00–0.03 vs pre_V ≈ 0.95–1.19）は既存値だけで十分に示せるが、"
                "全層（L0..L27）× 3 位置の 2 次元ヒートマップを載せる場合のみ Qwen2.5-1.5B で追加スイープを実行する。"
            ),
        }
        run.write_json("b4_coverage_report.json", coverage)
        print(f"[B4 OK] {run.out_dir} (rows={len(df)})")


if __name__ == "__main__":
    main()
