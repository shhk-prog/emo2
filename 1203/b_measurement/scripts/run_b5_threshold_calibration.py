#!/usr/bin/env python3
"""B5：閾値較正の事例（V3 Gate 閾値 vs 自然変化 vs 陽性対照の統合表・図 4、CPU のみ）。

入力（読み取り専用）:
- post_iclr/results/rebuttal/r1_v3_gate/*/gate_criteria_all_runs.csv
- post_iclr/results/rebuttal/g2_positive_control/g2_qwen_prod_001/results_table.csv
- post_iclr/results/future/e1_positive_control/e1_judgeinstruct_001/e1_result.json
- post_iclr/results/future/e1_positive_control/e1_judgebase_001/e1_result.json
- post_iclr/results/rebuttal/g8_independent_eval/g8_emobank_s1_conf_001/sensitivity_results_table.csv
- iclr2027_submitted/behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_sensitivity_rq1.csv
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
from followup_core.paths import (
    FOLLOWUP_ROOT,
    ICLR_SUBMITTED_ROOT,
    POST_ICLR_ROOT,
)
from followup_core.runner import FollowupRun, make_run_id


def _latest_file(root: Path, pattern: str) -> Path:
    matches = sorted(root.rglob(pattern))
    if not matches:
        raise FileNotFoundError(f"{root} に {pattern} が見つかりません")
    return matches[-1]


def build_b5_table() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    # 1) R1 V3 Gate 基準・閾値
    r1_csv = _latest_file(
        POST_ICLR_ROOT / "results" / "rebuttal" / "r1_v3_gate",
        "gate_criteria_all_runs.csv",
    )
    df_r1 = pd.read_csv(r1_csv)
    for axis in ("valence", "arousal"):
        sub = df_r1[
            (df_r1["run"] == "primary")
            & (df_r1["axis"] == axis)
            & (df_r1["criterion"] == "sufficiency_slope")
        ]
        if len(sub):
            r = sub.iloc[0]
            rows.append(
                {
                    "stage": "ICLR V3 Gate (prompt_end)",
                    "model": "qwen_instruct (1.5B)",
                    "axis": "V" if axis == "valence" else "A",
                    "metric": "sufficiency_slope",
                    "value": float(r["point"]),
                    "ci_lower": float(r["ci_low"]),
                    "ci_upper": float(r["ci_high"]),
                    "threshold": float(r["threshold"]),
                    "note": "V3 Gate 閾値 0.10 は自然な変化そのものより大きい",
                }
            )

    # 2) ICLR Behavioral 自然変化（Qwen-1.5B Instruct, AIPsy Self）
    beh_csv = (
        ICLR_SUBMITTED_ROOT
        / "behavioral"
        / "results"
        / "derived"
        / "aipsy_4split_summary"
        / "behavioral_aipsy_sensitivity_rq1.csv"
    )
    if beh_csv.exists():
        df_b = pd.read_csv(beh_csv)
        for dim in ("V", "A"):
            sub = df_b[
                (df_b["model"] == "qwen_instruct")
                & (df_b["task"] == "s")
                & (df_b["dimension"] == dim)
            ]
            if len(sub):
                r = sub.iloc[0]
                rows.append(
                    {
                        "stage": "ICLR Natural Shift (AIPsy Self)",
                        "model": "qwen_instruct (1.5B)",
                        "axis": dim,
                        "metric": "direction_aligned_mean_diff",
                        "value": float(r["direction_aligned_mean_diff"]),
                        "ci_lower": float(r["aligned_ci_low"]),
                        "ci_upper": float(r["aligned_ci_high"]),
                        "threshold": 0.10,
                        "note": "自然変化の大きさが Gate 閾値 0.10 未満",
                    }
                )

    # 3) G2 Positive Control (prompt_end)
    g2_csv = (
        POST_ICLR_ROOT
        / "results"
        / "rebuttal"
        / "g2_positive_control"
        / "g2_qwen_prod_001"
        / "results_table.csv"
    )
    if g2_csv.exists():
        df_g2 = pd.read_csv(g2_csv)
        for dim in ("V", "A"):
            sub = df_g2[df_g2["condition"] == f"p1:{dim}:beta"]
            if len(sub):
                r = sub.iloc[0]
                rows.append(
                    {
                        "stage": "G2 Positive Control (prompt_end)",
                        "model": "qwen_instruct (1.5B)",
                        "axis": dim,
                        "metric": "beta_matched",
                        "value": float(r["effect_size"]),
                        "ci_lower": float(r["ci_lower"]),
                        "ci_upper": float(r["ci_upper"]),
                        "threshold": np.nan,
                        "note": "prompt_end 陽性対照の検出力は極めて弱い",
                    }
                )

    # 4) Future E1 (GoEmotions 独立刺激での強陽性対照 & 主介入)
    for var, mlabel in (
        ("instruct", "qwen_instruct (1.5B)"),
        ("base", "qwen_base (1.5B)"),
    ):
        e1_p = (
            POST_ICLR_ROOT
            / "results"
            / "future"
            / "e1_positive_control"
            / f"e1_judge{var}_001"
            / "e1_result.json"
        )
        if e1_p.exists():
            d = json.loads(e1_p.read_text(encoding="utf-8"))
            for dim in ("V", "A"):
                sc = d["strong_control"][dim]
                ev = d["axes"][dim]["evaluation"]
                rows.append(
                    {
                        "stage": "E1 Strong Control (GoEmotions)",
                        "model": mlabel,
                        "axis": dim,
                        "metric": "strong_control_beta",
                        "value": float(sc["beta"]),
                        "ci_lower": float(sc["ci_lower"]),
                        "ci_upper": np.nan,
                        "threshold": 0.0,
                        "note": f"CI lower > 0 で検出 (detected={sc['detected']})",
                    }
                )
                rows.append(
                    {
                        "stage": "E1 Primary Prompt-End Slope",
                        "model": mlabel,
                        "axis": dim,
                        "metric": "evaluation_slope",
                        "value": float(ev["point_estimate"]),
                        "ci_lower": float(ev["ci_lower"]),
                        "ci_upper": float(ev["ci_upper"]),
                        "threshold": np.nan,
                        "note": "prompt_end 主介入スロープは 0 近傍",
                    }
                )

    # 5) G8 Pre-V Full Replace (EmoBank Stage 1, Qwen-1.5B)
    g8_csv = (
        POST_ICLR_ROOT
        / "results"
        / "rebuttal"
        / "g8_independent_eval"
        / "g8_emobank_s1_conf_001"
        / "sensitivity_results_table.csv"
    )
    if g8_csv.exists():
        df_g8 = pd.read_csv(g8_csv)
        for dim in ("V", "A"):
            sub = df_g8[
                (df_g8["condition"] == "single-token-pre_V")
                & (df_g8["axis"] == dim)
                & (df_g8["statistic"] == "beta_matched")
            ]
            if len(sub):
                r = sub.iloc[0]
                rows.append(
                    {
                        "stage": "G8 Positive Control (pre_V, EmoBank)",
                        "model": "qwen_instruct (1.5B)",
                        "axis": dim,
                        "metric": "beta_matched",
                        "value": float(r["effect_size"]),
                        "ci_lower": float(r["ci_lower"]),
                        "ci_upper": float(r["ci_upper"]),
                        "threshold": 0.0,
                        "note": "pre_V 全状態置換で機能する陽性対照を確立",
                    }
                )

    return pd.DataFrame(rows)


def plot_fig4(df: pd.DataFrame, out_png: Path, out_pdf: Path) -> None:
    sub = df[(df["model"] == "qwen_instruct (1.5B)") & (df["axis"] == "V")].copy()
    fig, ax = plt.subplots(figsize=(9.2, 4.5))
    y = np.arange(len(sub))
    colors = [
        "#D62728" if "Gate" in s else ("#2CA02C" if "G8" in s else "#4C78A8")
        for s in sub["stage"]
    ]
    ax.barh(y, sub["value"], color=colors, alpha=0.85)
    ax.axvline(
        0.10,
        color="crimson",
        linestyle="--",
        linewidth=1.3,
        label="Uncalibrated V3 Gate threshold (0.10)",
    )
    ax.set_yticks(y)
    ax.set_yticklabels(sub["stage"], fontsize=9)
    ax.set_xlabel("Observed Effect / Natural Shift (Valence, Qwen2.5-1.5B-Instruct)")
    ax.set_title(
        "B5: Uncalibrated Gate Threshold vs. Natural Shift & Positive Controls"
    )
    for i, val in enumerate(sub["value"]):
        ax.text(max(val, 0.0) + 0.015, i, f"{val:.4f}", va="center", fontsize=8)
    ax.set_xlim(-0.05, max(1.28, float(sub["value"].max()) + 0.15))
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    fig.savefig(out_pdf)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B5: Threshold calibration case study (CPU only)"
    )
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--seq", type=int, default=1)
    args = parser.parse_args()

    run_id = args.run_id or make_run_id(
        "B5", "qwen1.5b", "r1_g2_e1_g8", "all", args.seq
    )
    with FollowupRun(args.out_root, run_id, "B5", extra_meta={"phase": "B"}) as run:
        df = build_b5_table()
        df.to_csv(run.path("b5_threshold_calibration.csv"), index=False)
        plot_fig4(
            df,
            run.path("fig4_threshold_calibration.png"),
            run.path("fig4_threshold_calibration.pdf"),
        )
        run.write_json(
            "b5_summary.json", {"n_rows": len(df), "rows": df.to_dict("records")}
        )
        print(f"[B5 OK] {run.out_dir} (rows={len(df)})")


if __name__ == "__main__":
    main()
