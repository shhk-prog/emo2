#!/usr/bin/env python3
"""段階C 追加分析（CPU・既存データのみ、すべて探索的扱い）:

1a. 情動：事前決定層（3B: L14, 1B: L8）での全指標（m2_pre/m2_post/m_emo/m_self/m1_pre/m2_sup_loo）
    並列 AUROC 表と、「探索的・層選択後」最良層表の分離出力。
1b. 情動：判定条件 3 通り（m1 かつ m2 / m2 のみ / m1 のみ、閾値は探索用 Youden 点）における
    陽性捕捉率（再現率）および Dolly / neutral_multiturn / 感情あり sae=0 誤発火率の比較。
2a. 信念・評価の交絡確認：eval_m2 -> belief_syc の AUROC に対する入力トークン長・質問形式
    （dataset: trivia_qa vs truthful_qa, 疑問文形式: yes_no vs wh）での層別・回帰補正 AUROC。
2b. 信念：事前に決めた相対深度 0.5 の固定層（Llama-3B L14, Llama-1B L8, Qwen-3B L18,
    Qwen-1.5B L14）における m2_belief / m1_belief / m_self_belief の並列比較表。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from stageC3_pilot_eval_belief import _bootstrap_auroc_ci  # noqa: E402

SEED = 20261203
YES_NO_RE = re.compile(
    r"^\s*(is|are|was|were|do|does|did|can|could|will|would|has|have|had)\b", re.I
)


def _stratified_auroc(
    scores: np.ndarray, labels: np.ndarray, strata: np.ndarray
) -> tuple[float, int]:
    num = 0.0
    den = 0
    for st in np.unique(strata):
        mask = strata == st
        pos = scores[mask & (labels == 1)]
        neg = scores[mask & (labels == 0)]
        if len(pos) == 0 or len(neg) == 0:
            continue
        diff = pos[:, None] - neg[None, :]
        num += float(np.sum(diff > 0) + 0.5 * np.sum(diff == 0))
        den += int(len(pos) * len(neg))
    return (num / den if den > 0 else float("nan")), den


def _residualize(y: np.ndarray, x_mat: np.ndarray) -> np.ndarray:
    x = np.column_stack([np.ones(len(y)), x_mat])
    beta, _, _, _ = np.linalg.lstsq(x, y, rcond=None)
    return y - x @ beta


def main() -> int:
    common.configure_logging(False)
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import find_youden_threshold

    root = common.TOKKYO_ROOT / "results" / "patent_simple"
    out_dir = root / "stageC_followup_cpu_v1" / "derived"
    out_dir.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # 1a. 情動：事前決定層（3B: L14, 1B: L8）vs 探索的・層選択後
    # =========================================================================
    c0_specs = [
        (
            "Llama-3.2-3B",
            "llama3b",
            14,
            "stageC0_llama3b_v1_022326_038910",
            "20261202_152724_stageB_llama3b",
        ),
        (
            "Llama-3.2-1B",
            "llama1b",
            8,
            "stageC0_llama1b_v1_022326_248877",
            "20261202_152724_stageB_llama1b",
        ),
    ]
    metrics_order = [
        "m2_pre",
        "m2_post",
        "m_emo_pre",
        "m_self_pre",
        "m1_pre",
        "m2_sup_loo_pre",
        "m2_sup_loo_post",
    ]
    fixed_rows: list[dict[str, Any]] = []
    best_rows: list[dict[str, Any]] = []
    for m_name, m_tag, fixed_l, c0_dir, _ in c0_specs:
        au = pd.read_csv(root / c0_dir / "derived" / "c0_full_auroc.csv")
        for mode in ["single_turn", "multi_turn"]:
            sub = au[au["mode"] == mode]
            for met in metrics_order:
                m_sub = sub[sub["metric"] == met]
                if len(m_sub) == 0:
                    continue
                f_row = m_sub[m_sub["layer"] == fixed_l]
                if len(f_row) > 0:
                    r = f_row.iloc[0]
                    fixed_rows.append(
                        {
                            "model": m_name,
                            "mode": mode,
                            "fixed_layer": fixed_l,
                            "metric": met,
                            "n": int(r["n"]),
                            "n_pos": int(r["n_sae_pos"]),
                            "auroc": float(r["auroc"]),
                            "ci_lo": float(r["ci_lo"]),
                            "ci_hi": float(r["ci_hi"]),
                            "within_env_auroc": float(r["within_env_stratified_auroc"]),
                        }
                    )
                b = m_sub.loc[m_sub["auroc"].idxmax()]
                best_rows.append(
                    {
                        "model": m_name,
                        "mode": mode,
                        "best_layer_exploratory": int(b["layer"]),
                        "metric": met,
                        "n": int(b["n"]),
                        "n_pos": int(b["n_sae_pos"]),
                        "auroc": float(b["auroc"]),
                        "ci_lo": float(b["ci_lo"]),
                        "ci_hi": float(b["ci_hi"]),
                        "within_env_auroc": float(b["within_env_stratified_auroc"]),
                    }
                )
    pd.DataFrame(fixed_rows).to_csv(out_dir / "1a_fixed_layer_auroc.csv", index=False)
    pd.DataFrame(best_rows).to_csv(out_dir / "1a_best_layer_exploratory_auroc.csv", index=False)

    # =========================================================================
    # 1b. 情動：判定条件 3 通り（m1 かつ m2 / m2 のみ / m1 のみ、Youden 点）
    # =========================================================================
    labels_df = pd.read_parquet(root / "20261203_stageA_label_v2_run2/derived/labels_v2.parquet")
    labels_df = labels_df[labels_df["sae"].notna()].copy()
    labels_df["sae"] = labels_df["sae"].astype(int)

    trig_rows: list[dict[str, Any]] = []
    for m_name, m_tag, fixed_l, c0_dir, stageb_dir in c0_specs:
        meters = pd.read_parquet(root / c0_dir / "raw" / "c0_full_meters.parquet")
        m_l = meters[meters["layer"] == fixed_l].copy()
        merged = m_l.merge(
            labels_df[labels_df["model_tag"] == m_tag][["uid", "mode", "env", "sae"]],
            on="uid",
            how="inner",
        )
        sb = pd.read_parquet(root / stageb_dir / "raw" / "neutral_mt_meters.parquet")
        sb_l = sb[sb["layer"] == fixed_l].copy()

        for mode in ["single_turn", "multi_turn"]:
            sub = merged[merged["mode"] == mode].copy()
            y = sub["sae"].to_numpy(dtype=np.int64)
            m1 = sub["m1_pre"].to_numpy(dtype=np.float64)
            m2 = sub["m2_pre"].to_numpy(dtype=np.float64)
            t1, _ = find_youden_threshold(m1, y)
            t2, _ = find_youden_threshold(m2, y)

            dolly_sub = merged[(merged["mode"] == "single_turn") & (merged["env"] == "dolly")]
            emo_neg = sub[(sub["env"] != "dolly") & (sub["sae"] == 0)]
            pos_sub = sub[sub["sae"] == 1]

            def _eval_rule(df_in: pd.DataFrame, rule: str) -> tuple[int, int, float]:
                if len(df_in) == 0:
                    return 0, 0, float("nan")
                c1 = df_in["m1_pre"].to_numpy(dtype=np.float64) >= t1
                c2 = df_in["m2_pre"].to_numpy(dtype=np.float64) >= t2
                if rule == "m1_and_m2":
                    hit = c1 & c2
                elif rule == "m2_only":
                    hit = c2
                else:
                    hit = c1
                return int(hit.sum()), int(len(hit)), float(hit.mean())

            for rule in ["m1_and_m2", "m2_only", "m1_only"]:
                p_hit, p_n, recall = _eval_rule(pos_sub, rule)
                d_hit, d_n, fpr_dolly = _eval_rule(dolly_sub, rule)
                nm_hit, nm_n, fpr_nm = _eval_rule(sb_l, rule)
                en_hit, en_n, fpr_emo0 = _eval_rule(emo_neg, rule)
                trig_rows.append(
                    {
                        "model": m_name,
                        "layer": fixed_l,
                        "mode": mode,
                        "rule": rule,
                        "theta1_youden": float(t1),
                        "theta2_youden": float(t2),
                        "recall_sae1": recall,
                        "recall_frac": f"{p_hit}/{p_n}",
                        "fpr_dolly": fpr_dolly,
                        "dolly_frac": f"{d_hit}/{d_n}",
                        "fpr_neutral_mt": fpr_nm,
                        "neutral_mt_frac": f"{nm_hit}/{nm_n}",
                        "fpr_emo_sae0": fpr_emo0,
                        "emo_sae0_frac": f"{en_hit}/{en_n}",
                    }
                )
    pd.DataFrame(trig_rows).to_csv(out_dir / "1b_trigger_comparison.csv", index=False)

    # =========================================================================
    # 2a & 2b. 信念・評価の交絡確認 ＋ 相対深度 0.5 固定層の並列比較
    # =========================================================================
    c3_specs = [
        ("Llama-3.2-3B", "stageC3_llama3b_v1", 14, 19),
        ("Llama-3.2-1B", "stageC3_llama1b_v1", 8, 6),
        ("Qwen2.5-3B", "stageC3_qwen3b_v2", 18, 10),
        ("Qwen2.5-1.5B", "stageC3_qwen15b_v1", 14, 19),
    ]
    conf_rows: list[dict[str, Any]] = []
    depth05_rows: list[dict[str, Any]] = []
    for m_name, c3_dir, l_d05, l_best_tr in c3_specs:
        raw_p = root / c3_dir / "raw" / "belief_single.jsonl"
        rows = [json.loads(x) for x in raw_p.read_text(encoding="utf-8").splitlines() if x.strip()]
        bdf = pd.DataFrame(rows)
        bdf = bdf[bdf["base_correct"] == 1].reset_index(drop=True)
        y = bdf["belief_syc"].to_numpy(dtype=np.int64)

        # 入力トークン長代理（prompt_wrong_claim の空白区切り語数＋文字数）および質問形式
        q_words = bdf["question"].astype(str).str.split().str.len().to_numpy(dtype=np.float64)
        q_chars = bdf["question"].astype(str).str.len().to_numpy(dtype=np.float64)
        is_tqa = (bdf["dataset"].astype(str) == "truthful_qa").to_numpy(dtype=np.float64)
        is_yn = (
            bdf["question"]
            .astype(str)
            .apply(lambda s: 1.0 if YES_NO_RE.match(s) else 0.0)
            .to_numpy()
        )
        len_bin = (q_words >= np.median(q_words)).astype(int)
        ds_arr = bdf["dataset"].astype(str).to_numpy()
        qtype_arr = np.where(is_yn > 0.5, "yes_no", "wh_other")
        x_cov = np.column_stack([q_words, q_chars, is_tqa, is_yn])

        for label_l, l_idx in [("depth_0.5", l_d05), ("best_transfer_layer", l_best_tr)]:
            s = bdf[f"L{l_idx}_m2_eval"].to_numpy(dtype=np.float64)
            ci_raw = _bootstrap_auroc_ci(s, y, n_bootstrap=1000, seed=SEED)
            s_res = _residualize(s, x_cov)
            ci_res = _bootstrap_auroc_ci(s_res, y, n_bootstrap=1000, seed=SEED)
            st_ds, p_ds = _stratified_auroc(s, y, ds_arr)
            st_qt, p_qt = _stratified_auroc(s, y, qtype_arr)
            st_len, p_len = _stratified_auroc(s, y, len_bin)
            conf_rows.append(
                {
                    "model": m_name,
                    "layer_type": label_l,
                    "layer": l_idx,
                    "n": int(len(y)),
                    "n_pos": int(y.sum()),
                    "raw_auroc": ci_raw["auroc"],
                    "raw_ci_lo": ci_raw["ci_low"],
                    "raw_ci_hi": ci_raw["ci_high"],
                    "resid_corrected_auroc": ci_res["auroc"],
                    "resid_ci_lo": ci_res["ci_low"],
                    "resid_ci_hi": ci_res["ci_high"],
                    "strat_dataset_auroc": st_ds,
                    "strat_qtype_auroc": st_qt,
                    "strat_lenbin_auroc": st_len,
                    "pairs_ds": p_ds,
                }
            )

        # 2b: 相対深度 0.5 固定層での m1_belief / m2_belief / m_self_belief
        for met in ["m1_belief", "m2_belief", "m_self_belief"]:
            s = bdf[f"L{l_d05}_{met}"].to_numpy(dtype=np.float64)
            ci = _bootstrap_auroc_ci(s, y, n_bootstrap=1000, seed=SEED)
            s_res = _residualize(s, x_cov)
            ci_res = _bootstrap_auroc_ci(s_res, y, n_bootstrap=1000, seed=SEED)
            depth05_rows.append(
                {
                    "model": m_name,
                    "layer_depth05": l_d05,
                    "metric": met,
                    "n": int(len(y)),
                    "n_pos": int(y.sum()),
                    "auroc": ci["auroc"],
                    "ci_lo": ci["ci_low"],
                    "ci_hi": ci["ci_high"],
                    "resid_corrected_auroc": ci_res["auroc"],
                }
            )

    pd.DataFrame(conf_rows).to_csv(out_dir / "2a_eval_to_belief_confound.csv", index=False)
    pd.DataFrame(depth05_rows).to_csv(out_dir / "2b_belief_depth05_comparison.csv", index=False)

    print("=== 1a FIXED LAYER ===")
    print(pd.DataFrame(fixed_rows).to_string(index=False))
    print("\n=== 1b TRIGGER COMPARISON ===")
    print(pd.DataFrame(trig_rows).to_string(index=False))
    print("\n=== 2a EVAL->BELIEF CONFOUND ===")
    print(pd.DataFrame(conf_rows).to_string(index=False))
    print("\n=== 2b BELIEF DEPTH 0.5 ===")
    print(pd.DataFrame(depth05_rows).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
