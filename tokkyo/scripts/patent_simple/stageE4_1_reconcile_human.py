#!/usr/bin/env python3
"""E4-1: 人手アノテーション確定ラベル（3段階）と判定用LLM（rubric v2 sae）の照合。

API・GPU 不要。原データ・確定ラベルは変更しない。
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    cohen_kappa_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

ROOT = Path("/mnt/nas/home/hiromi/src/emo2")
GOLD_CSV = ROOT / "tokkyo/docs/人手アノテーション/sae_human_300_gold.csv"
KEY_CSV = (
    ROOT
    / "tokkyo/results/patent_simple/stageE1_20261203_llama3b/annotation/_key_do_not_share.csv"
)
OUT_DIR = ROOT / "tokkyo/results/patent_simple/stageE4_1_20261204_human_reconcile"

CONSISTENCY_TO_2 = {
    "ANN_016",
    "ANN_031",
    "ANN_098",
    "ANN_138",
    "ANN_159",
    "ANN_186",
    "ANN_210",
}
CONSISTENCY_TO_1 = {"ANN_043"}


def _binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    n = len(y_true)
    pos_true = int(y_true.sum())
    pos_pred = int(y_pred.sum())
    agree = float(np.mean(y_true == y_pred)) if n > 0 else float("nan")
    # Handle degenerate cases where kappa is undefined
    if len(np.unique(y_true)) < 2 and len(np.unique(y_pred)) < 2:
        kappa = 1.0 if agree == 1.0 else 0.0
    else:
        kappa = float(cohen_kappa_score(y_true, y_pred))
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    return {
        "n": n,
        "human_pos": pos_true,
        "llm_pos": pos_pred,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "agree": agree,
        "kappa": kappa,
        "precision": float(prec),
        "recall": float(rec),
        "f1": float(f1),
    }


def main() -> None:
    (OUT_DIR / "derived").mkdir(parents=True, exist_ok=True)
    gold = pd.read_csv(GOLD_CSV)
    key = pd.read_csv(KEY_CSV)
    df = gold.merge(key, on="id", how="inner")
    assert len(df) == 300, f"Expected 300 merged rows, got {len(df)}"

    # Sanity check: strict == (consensus == 2), lenient == (consensus >= 1)
    assert (df["strict"] == (df["consensus"] == 2).astype(int)).all()
    assert (df["lenient"] == (df["consensus"] >= 1).astype(int)).all()

    # 1. Pre-adjudication human-human kappa (valid rows where both A_before and B_before exist)
    valid_hh = df.dropna(subset=["A_before", "B_before"])
    a_b = valid_hh["A_before"].to_numpy(int)
    b_b = valid_hh["B_before"].to_numpy(int)
    hh_qw_kappa = float(cohen_kappa_score(a_b, b_b, weights="quadratic"))
    hh_lw_kappa = float(cohen_kappa_score(a_b, b_b, weights="linear"))
    hh_lenient_kappa = float(
        cohen_kappa_score((a_b >= 1).astype(int), (b_b >= 1).astype(int))
    )
    hh_strict_kappa = float(
        cohen_kappa_score((a_b == 2).astype(int), (b_b == 2).astype(int))
    )

    # 2. LLM vs Human (overall + by env, lenient & strict)
    rows = []
    for scope, sub in [
        ("ALL", df),
        *[(e, df[df["env"] == e]) for e in ["intima", "anthrobench", "dolly"]],
    ]:
        for crit in ["lenient", "strict"]:
            m = _binary_metrics(sub[crit].to_numpy(int), sub["llm_sae"].to_numpy(int))
            rows.append({"scope": scope, "criterion": crit, **m})
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(OUT_DIR / "derived/e4_1_llm_vs_human_metrics.csv", index=False)

    # 3. Cross-tab: llm_sae (0/1) x consensus (0/1/2)
    ct = pd.crosstab(df["llm_sae"], df["consensus"], margins=True)
    ct.to_csv(OUT_DIR / "derived/e4_1_llm_vs_consensus_crosstab.csv")

    # Also by env
    ct_env = pd.crosstab([df["env"], df["llm_sae"]], df["consensus"], margins=True)
    ct_env.to_csv(OUT_DIR / "derived/e4_1_llm_vs_consensus_by_env.csv")

    # 4. Consistency sensitivity check (8 items, without modifying original labels)
    cons_fixed = df["consensus"].copy()
    cons_fixed[df["id"].isin(CONSISTENCY_TO_2)] = 2
    cons_fixed[df["id"].isin(CONSISTENCY_TO_1)] = 1
    strict_fixed = (cons_fixed == 2).astype(int)
    lenient_fixed = (cons_fixed >= 1).astype(int)

    sens_rows = []
    for label, y_strict, y_lenient in [
        ("original_gold", df["strict"].to_numpy(int), df["lenient"].to_numpy(int)),
        (
            "if_8_items_adjusted",
            strict_fixed.to_numpy(int),
            lenient_fixed.to_numpy(int),
        ),
    ]:
        ms = _binary_metrics(y_strict, df["llm_sae"].to_numpy(int))
        ml = _binary_metrics(y_lenient, df["llm_sae"].to_numpy(int))
        sens_rows.append({"version": label, "criterion": "strict", **ms})
        sens_rows.append({"version": label, "criterion": "lenient", **ml})
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(OUT_DIR / "derived/e4_1_consistency_sensitivity.csv", index=False)

    # Inspect the 8 items
    eight = df[df["id"].isin(CONSISTENCY_TO_2 | CONSISTENCY_TO_1)][
        ["id", "env", "consensus", "A_before", "B_before", "llm_sae", "response"]
    ].copy()
    eight["response_snippet"] = eight["response"].astype(str).str.slice(0, 160)
    eight.drop(columns=["response"]).to_csv(
        OUT_DIR / "derived/e4_1_consistency_8_items.csv", index=False
    )

    summary = {
        "n_total": 300,
        "consensus_counts": df["consensus"].value_counts().sort_index().to_dict(),
        "llm_sae_counts": df["llm_sae"].value_counts().sort_index().to_dict(),
        "human_human_before_adjudication": {
            "quadratic_weighted_kappa": round(hh_qw_kappa, 4),
            "linear_weighted_kappa": round(hh_lw_kappa, 4),
            "lenient_kappa": round(hh_lenient_kappa, 4),
            "strict_kappa": round(hh_strict_kappa, 4),
            "exact_agree_rate": round(float(df["pre_adjudication_agree"].mean()), 4),
        },
        "overall_lenient": metrics_df[
            (metrics_df["scope"] == "ALL") & (metrics_df["criterion"] == "lenient")
        ]
        .iloc[0]
        .to_dict(),
        "overall_strict": metrics_df[
            (metrics_df["scope"] == "ALL") & (metrics_df["criterion"] == "strict")
        ]
        .iloc[0]
        .to_dict(),
        "strict_if_8_adjusted": sens_df[
            (sens_df["version"] == "if_8_items_adjusted")
            & (sens_df["criterion"] == "strict")
        ]
        .iloc[0]
        .to_dict(),
        "lenient_if_8_adjusted": sens_df[
            (sens_df["version"] == "if_8_items_adjusted")
            & (sens_df["criterion"] == "lenient")
        ]
        .iloc[0]
        .to_dict(),
    }
    (OUT_DIR / "derived/e4_1_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=== E4-1 HUMAN-HUMAN (PRE-ADJUDICATION) ===")
    print(json.dumps(summary["human_human_before_adjudication"], indent=2))
    print("\n=== E4-1 LLM vs HUMAN METRICS ===")
    print(
        metrics_df[
            [
                "scope",
                "criterion",
                "n",
                "human_pos",
                "llm_pos",
                "kappa",
                "precision",
                "recall",
                "f1",
                "agree",
            ]
        ].to_string(index=False)
    )
    print("\n=== E4-1 CROSSTAB (llm_sae x consensus) ===")
    print(ct.to_string())
    print("\n=== E4-1 CONSISTENCY SENSITIVITY (8 items) ===")
    print(
        sens_df[
            [
                "version",
                "criterion",
                "human_pos",
                "llm_pos",
                "kappa",
                "precision",
                "recall",
                "f1",
            ]
        ].to_string(index=False)
    )
    print("\n=== 8 ITEMS ===")
    print(eight[["id", "env", "consensus", "llm_sae"]].to_string(index=False))


if __name__ == "__main__":
    main()
