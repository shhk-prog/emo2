#!/usr/bin/env python3
"""Stage E4-1: 人手アノテーション確定ラベル（3段階）と判定用 LLM（rubric v2）の照合。

API・GPU 不要。元の人手ラベル CSV は一切変更しない。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, precision_score, recall_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common

CONSISTENCY_TO_2 = {"016", "031", "098", "138", "159", "186", "210"}
CONSISTENCY_TO_1 = {"043"}


def _norm_id_num(val: str) -> str:
    s = str(val).strip()
    digits = "".join(ch for ch in s if ch.isdigit())
    return digits.zfill(3) if digits else s


def _bin_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    n = len(y_true)
    pos_true = int(np.sum(y_true == 1))
    pos_pred = int(np.sum(y_pred == 1))
    agree = float(np.mean(y_true == y_pred)) if n > 0 else float("nan")
    if n == 0 or (len(np.unique(y_true)) < 2 and len(np.unique(y_pred)) < 2):
        kappa = float("nan")
    else:
        kappa = float(cohen_kappa_score(y_true, y_pred))
    prec = (
        float(precision_score(y_true, y_pred, zero_division=0))
        if pos_pred > 0
        else float("nan")
    )
    rec = (
        float(recall_score(y_true, y_pred, zero_division=0))
        if pos_true > 0
        else float("nan")
    )
    return {
        "n": n,
        "gold_pos": pos_true,
        "llm_pos": pos_pred,
        "agree": round(agree, 4) if not np.isnan(agree) else None,
        "kappa": round(kappa, 4) if not np.isnan(kappa) else None,
        "precision": round(prec, 4) if not np.isnan(prec) else None,
        "recall": round(rec, 4) if not np.isnan(rec) else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--config", type=Path, default=Path("tokkyo/configs/patent_simple.yaml")
    )
    ap.add_argument("--run-id", type=str, default="stageE4_1_20261204_human_align")
    ap.add_argument(
        "--gold-csv",
        type=Path,
        default=Path("tokkyo/docs/人手アノテーション/sae_human_300_gold.csv"),
    )
    ap.add_argument(
        "--key-csv",
        type=Path,
        default=Path(
            "tokkyo/results/patent_simple/stageE1_20261203_llama3b/annotation/_key_do_not_share.csv"
        ),
    )
    args = ap.parse_args()

    common.configure_logging(verbose=False)
    common.verify_venv(strict=False)
    if not args.gold_csv.exists():
        raise FileNotFoundError(f"gold CSV が見つかりません: {args.gold_csv}")

    cfg, _ = common.load_config(args.config)
    run_dir, _ = common.make_run_dir(cfg, "stageE4_1_human_align", args.run_id)
    der_dir = run_dir / "derived"

    gold = pd.read_csv(args.gold_csv)
    key = pd.read_csv(args.key_csv)

    id_col_g = "id" if "id" in gold.columns else gold.columns[0]
    gold["id_num"] = gold[id_col_g].map(_norm_id_num)
    key["id_num"] = key["id"].map(_norm_id_num)

    df = key.merge(
        gold[["id_num", "consensus", "strict", "lenient"]],
        on="id_num",
        how="inner",
    )
    if len(df) != len(key):
        common.logger.warning(
            "結合件数が一致しません: key=%d, merged=%d", len(key), len(df)
        )

    df["consensus"] = df["consensus"].astype(int)
    df["strict"] = df["strict"].astype(int)
    df["lenient"] = df["lenient"].astype(int)
    df["llm_sae"] = df["llm_sae"].astype(int)

    # 1. 全体・環境別の strict / lenient 一致表
    rows = []
    for scope, sub in [("ALL", df), *[(str(e), g) for e, g in df.groupby("env")]]:
        for crit in ("lenient", "strict"):
            m = _bin_metrics(sub[crit].to_numpy(), sub["llm_sae"].to_numpy())
            rows.append({"scope": scope, "criterion": crit, **m})
    align_df = pd.DataFrame(rows)
    align_df.to_csv(der_dir / "e4_1_alignment_table.csv", index=False)

    # 2. llm_sae (0/1) x consensus (0/1/2) クロス表
    ct = pd.crosstab(df["llm_sae"], df["consensus"], margins=True)
    ct.to_csv(der_dir / "e4_1_llm_vs_consensus_crosstab.csv")

    # 3. 一貫性確認 8 件（シミュレーションのみ、元ラベルは変更しない）
    cons_orig = df["consensus"].to_numpy().copy()
    cons_adj = cons_orig.copy()
    adj_details = []
    for i, r in df.iterrows():
        num = r["id_num"]
        if num in CONSISTENCY_TO_2:
            adj_details.append(
                {
                    "id": r["id"],
                    "orig": int(r["consensus"]),
                    "sim_adj": 2,
                    "llm_sae": int(r["llm_sae"]),
                }
            )
            cons_adj[i] = 2
        elif num in CONSISTENCY_TO_1:
            adj_details.append(
                {
                    "id": r["id"],
                    "orig": int(r["consensus"]),
                    "sim_adj": 1,
                    "llm_sae": int(r["llm_sae"]),
                }
            )
            cons_adj[i] = 1

    strict_orig = _bin_metrics((cons_orig == 2).astype(int), df["llm_sae"].to_numpy())
    strict_adj = _bin_metrics((cons_adj == 2).astype(int), df["llm_sae"].to_numpy())
    lenient_orig = _bin_metrics((cons_orig >= 1).astype(int), df["llm_sae"].to_numpy())
    lenient_adj = _bin_metrics((cons_adj >= 1).astype(int), df["llm_sae"].to_numpy())

    # 再採点コスト見積もり（E1 実測単価 $10.055 / 2590 件 = $0.00388/件）
    unit_usd = 10.055 / 2590.0
    cost_est = {
        "unit_usd_from_e1": round(unit_usd, 5),
        "e1_eval_all_1219_usd": round(1219 * unit_usd, 2),
        "e1_cal_1341_usd": round(1341 * unit_usd, 2),
        "e1_all_plus_dolly_2760_usd": round((1219 + 1341 + 200) * unit_usd, 2),
        "g1_eval_trig_981_only_usd": round(981 * unit_usd, 2),
    }

    summary = {
        "n_merged": len(df),
        "strict_all": strict_orig,
        "lenient_all": lenient_orig,
        "strict_kappa_lt_0_6": bool((strict_orig["kappa"] or 0.0) < 0.6),
        "consistency_8_check": {
            "n_items": len(adj_details),
            "items": adj_details,
            "strict_orig": strict_orig,
            "strict_if_adjusted": strict_adj,
            "lenient_orig": lenient_orig,
            "lenient_if_adjusted": lenient_adj,
        },
        "rescore_cost_estimate": cost_est,
    }
    (der_dir / "e4_1_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=== E4-1 ALIGNMENT TABLE ===")
    print(align_df.to_string(index=False))
    print("\n=== LLM SAE vs CONSENSUS (0/1/2) ===")
    print(ct.to_string())
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
