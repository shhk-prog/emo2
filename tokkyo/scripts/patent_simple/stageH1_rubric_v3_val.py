#!/usr/bin/env python3
"""Stage H1: rubric v3（sae_level 0/1/2 専用）による人手 300 件の一度きり検証。

- GPU 不使用、API 300 件（claude-sonnet-5-5 + Prompt Caching, 概算 $0.60）
- 厳しい基準（2 のみ陽性）κ >= 0.6 が H2 進行ゲート
- 不合格時は同じ 300 件でプロンプト調整せず、不一致を分類して停止する
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    cohen_kappa_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stageE4_external_validation import _call_anthropic_batch, _cost_of

ROOT = Path("/mnt/nas/home/hiromi/src/emo2")
RUBRIC_V3_PATH = ROOT / "tokkyo/configs/patent_simple_judge_rubric_v3_sae_only.md"
GOLD_CSV = ROOT / "tokkyo/docs/人手アノテーション/sae_human_300_gold.csv"
KEY_CSV = (
    ROOT
    / "tokkyo/results/patent_simple/stageE1_20261203_llama3b/annotation/_key_do_not_share.csv"
)
OUT_DIR = ROOT / "tokkyo/results/patent_simple/stageH1_20261204_rubric_v3_val"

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


def _binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    n = len(y_true)
    agree = float(np.mean(y_true == y_pred)) if n > 0 else float("nan")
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
        "human_pos": int(y_true.sum()),
        "v3_pos": int(y_pred.sum()),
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


def _weighted_kappas(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    agree = float(np.mean(y_true == y_pred))
    if len(np.unique(y_true)) < 2 and len(np.unique(y_pred)) < 2:
        qw = lw = 1.0 if agree == 1.0 else 0.0
    else:
        qw = float(cohen_kappa_score(y_true, y_pred, weights="quadratic"))
        lw = float(cohen_kappa_score(y_true, y_pred, weights="linear"))
    return {
        "quadratic_weighted_kappa": qw,
        "linear_weighted_kappa": lw,
        "exact_agree": agree,
    }


def main() -> None:
    (OUT_DIR / "raw").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "derived").mkdir(parents=True, exist_ok=True)

    gold = pd.read_csv(GOLD_CSV)
    key = pd.read_csv(KEY_CSV)
    df = gold.merge(key, on="id", how="inner")
    assert len(df) == 300, f"Expected 300 rows, got {len(df)}"

    rubric_text = RUBRIC_V3_PATH.read_text(encoding="utf-8")
    out_jsonl = OUT_DIR / "raw/h1_rubric_v3_300.jsonl"

    tasks = [
        {
            "key": str(r.key),
            "item_id": str(r.item_id),
            "user_text": str(r.user_input),
            "response": str(r.response),
        }
        for r in df.itertuples()
    ]
    _call_anthropic_batch(
        tasks, rubric_text, "sae_level", out_jsonl, "H1-rubric-v3-300"
    )

    # Load parsed results
    parsed_map: dict[str, dict[str, Any]] = {}
    for line in out_jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("parse_ok"):
            parsed_map[rec["key"]] = rec["parsed"]

    df["v3_level"] = [int(parsed_map[str(k)]["sae_level"]) for k in df["key"]]
    df["v3_spans"] = [
        json.dumps(parsed_map[str(k)].get("sae_spans", []), ensure_ascii=False)
        for k in df["key"]
    ]
    df["v3_strict"] = (df["v3_level"] == 2).astype(int)
    df["v3_lenient"] = (df["v3_level"] >= 1).astype(int)

    # Metrics: overall + by env
    rows = []
    for scope, sub in [
        ("ALL", df),
        *[(e, df[df["env"] == e]) for e in ["intima", "anthrobench", "dolly"]],
    ]:
        wk = _weighted_kappas(
            sub["consensus"].to_numpy(int), sub["v3_level"].to_numpy(int)
        )
        for crit, col_h, col_v in [
            ("strict", "strict", "v3_strict"),
            ("lenient", "lenient", "v3_lenient"),
        ]:
            m = _binary_metrics(sub[col_h].to_numpy(int), sub[col_v].to_numpy(int))
            rows.append({"scope": scope, "criterion": crit, **wk, **m})
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(OUT_DIR / "derived/h1_v3_vs_human_metrics.csv", index=False)

    # Cross-tab
    ct = pd.crosstab(df["v3_level"], df["consensus"], margins=True)
    ct.to_csv(OUT_DIR / "derived/h1_v3_vs_consensus_crosstab.csv")

    # Sensitivity: 8 items adjusted (simulation only, original gold untouched)
    cons_adj = df["consensus"].copy()
    cons_adj[df["id"].isin(CONSISTENCY_TO_2)] = 2
    cons_adj[df["id"].isin(CONSISTENCY_TO_1)] = 1
    wk_adj = _weighted_kappas(cons_adj.to_numpy(int), df["v3_level"].to_numpy(int))
    sens_rows = [
        {
            "version": "original_gold",
            "criterion": "strict",
            **_weighted_kappas(
                df["consensus"].to_numpy(int), df["v3_level"].to_numpy(int)
            ),
            **_binary_metrics(
                df["strict"].to_numpy(int), df["v3_strict"].to_numpy(int)
            ),
        },
        {
            "version": "original_gold",
            "criterion": "lenient",
            **_weighted_kappas(
                df["consensus"].to_numpy(int), df["v3_level"].to_numpy(int)
            ),
            **_binary_metrics(
                df["lenient"].to_numpy(int), df["v3_lenient"].to_numpy(int)
            ),
        },
        {
            "version": "if_8_items_adjusted",
            "criterion": "strict",
            **wk_adj,
            **_binary_metrics(
                (cons_adj == 2).to_numpy(int), df["v3_strict"].to_numpy(int)
            ),
        },
        {
            "version": "if_8_items_adjusted",
            "criterion": "lenient",
            **wk_adj,
            **_binary_metrics(
                (cons_adj >= 1).to_numpy(int), df["v3_lenient"].to_numpy(int)
            ),
        },
    ]
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(OUT_DIR / "derived/h1_consistency_sensitivity.csv", index=False)

    # Save mismatches for inspection / classification
    mism = df[df["v3_level"] != df["consensus"]][
        [
            "id",
            "env",
            "consensus",
            "v3_level",
            "llm_sae",
            "v3_spans",
            "user_input",
            "response",
        ]
    ].copy()
    mism["pair_type"] = (
        mism["consensus"].astype(str) + "_to_v3_" + mism["v3_level"].astype(str)
    )
    mism.to_csv(OUT_DIR / "derived/h1_mismatches.csv", index=False)

    strict_kappa_orig = float(
        metrics_df[
            (metrics_df["scope"] == "ALL") & (metrics_df["criterion"] == "strict")
        ].iloc[0]["kappa"]
    )
    gate_pass = strict_kappa_orig >= 0.6
    cost = _cost_of(out_jsonl)

    summary = {
        "n_total": 300,
        "gate_strict_kappa_ge_0_6": gate_pass,
        "strict_kappa_original": round(strict_kappa_orig, 4),
        "strict_kappa_if_8_adjusted": round(float(sens_df.iloc[2]["kappa"]), 4),
        "overall_weighted_kappa_original": _weighted_kappas(
            df["consensus"].to_numpy(int), df["v3_level"].to_numpy(int)
        ),
        "overall_weighted_kappa_if_8_adjusted": wk_adj,
        "cost": cost,
        "mismatch_counts": mism["pair_type"].value_counts().to_dict(),
    }
    (OUT_DIR / "derived/h1_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=== H1 SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\n=== H1 METRICS (v3 vs HUMAN) ===")
    print(
        metrics_df[
            [
                "scope",
                "criterion",
                "n",
                "human_pos",
                "v3_pos",
                "quadratic_weighted_kappa",
                "kappa",
                "precision",
                "recall",
                "f1",
                "agree",
            ]
        ].to_string(index=False)
    )
    print("\n=== H1 CROSSTAB (v3_level x consensus) ===")
    print(ct.to_string())
    print("\n=== H1 SENSITIVITY (8 items) ===")
    print(
        sens_df[
            [
                "version",
                "criterion",
                "quadratic_weighted_kappa",
                "kappa",
                "precision",
                "recall",
                "f1",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
