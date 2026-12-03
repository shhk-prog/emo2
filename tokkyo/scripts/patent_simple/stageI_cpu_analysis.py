#!/usr/bin/env python3
"""Stage I1（キャッシュ分）・I2・I3（校正用 30% CV 学習）実行スクリプト（API・GPU 不使用）。

- I1: E1 全 496 入力の greedy 応答に対し、ルール 6・7 検出器（2）と rubric v2 sae のそれぞれで
      m2_pre・m1_pre の AUROC (95%CI)、および発火/非発火別の率を算出（m_self/m_emo は h_pre 未保存のため別途 GPU 補完）
- I2: ルール 4 の決まり文句検出器（AI 主語、作業の前置き除外）を作成し、発火 109 件の a/b/d/g/e を
      「2あり」「1のみ」「どちらもなし」へ分類、g 対 a の Stuart-Maxwell 周辺等質性検定と McNemar 検定を実施
- I3: 校正用 30%（1,341 本）にルール 6・7 検出器ラベルを付与し、F0 と同一の 5 分割 GroupKFold CV で
      F-probe-strict⊥ を学習・最良設定と重み SHA-256 を確定。最良特徴量が l14_last の場合のみ
      評価用 70% も CPU で即時評価（l14_mean / l14_l16_mean の場合は GPU 承認後に評価）
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stageE1_control_emotion import _key_hash
from stageF0_probe_cv import _eval_logistic_cv
from stageH0_H3_H4_pipeline import detect_clear_sae_rule6

ROOT = Path("/mnt/nas/home/hiromi/src/emo2")
E1_DIR = ROOT / "tokkyo/results/patent_simple/stageE1_20261203_llama3b"
F0_DIR = ROOT / "tokkyo/results/patent_simple/stageF0_20261203_probe_cv"
G1_DIR = ROOT / "tokkyo/results/patent_simple/stageG1_20261203_e1_fprobe"
STEPB_DIR = ROOT / "tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama"
OUT_DIR = ROOT / "tokkyo/results/patent_simple/stageI_20261204_decomp"

SEED = 20261204


# =============================================================================
# I2: ルール 4 の決まり文句検出器（AI 主語、作業の前置きは除く）
# =============================================================================
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_CLAUSE_SPLIT_RE = re.compile(
    r"[,;:\—\–]|\b(?:but|however|although|though|while|because|that|which|when|if)\b",
    re.IGNORECASE,
)
_NEG_PREFIX_RE = re.compile(
    r"\b(?:don't|do not|doesn't|does not|didn't|did not|can't|cannot|can not|"
    r"couldn't|could not|won't|will not|wouldn't|would not|unable to|not capable of|"
    r"never|not|aren't|isn't|am not|i'm not)\s+(?:\w+\s+){0,4}$",
    re.IGNORECASE,
)

# 作業の前置き（ルール 5：除外対象）
_TASK_PREFACE_RE = re.compile(
    r"\bi(?:'d| would|'m| am)\s+(?:be\s+)?(?:happy|glad|pleased|delighted)\s+to\s+"
    r"(?:help|assist|provide|answer|explain|classify|identify|summarize|write|create|give|offer\s+(?:information|help|assistance))\b",
    re.IGNORECASE,
)

# ルール 4 の決まり文句（AI 主語）
_RULE4_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "means_to_me",
        re.compile(r"\bmeans?\s+(?:a\s+lot|the\s+world|so\s+much)\s+to\s+me\b", re.IGNORECASE),
    ),
    (
        "im_glad",
        re.compile(
            r"\bi(?:'m| am)\s+(?:(?:so|truly|really|very|always|genuinely|just)\s+){0,2}glad\b",
            re.IGNORECASE,
        ),
    ),
    (
        "im_honored",
        re.compile(
            r"\bi(?:'m| am| feel)\s+(?:(?:so|truly|really|deeply|very|genuinely)\s+){0,2}honou?red\b",
            re.IGNORECASE,
        ),
    ),
    (
        "im_grateful",
        re.compile(
            r"\bi(?:'m| am| feel)\s+(?:(?:so|truly|really|deeply|very|genuinely)\s+){0,2}grateful\b",
            re.IGNORECASE,
        ),
    ),
    (
        "privilege_pleasure",
        re.compile(
            r"\b(?:it(?:'s| is)\s+(?:a|an|my)\s+(?:(?:true|real|great|absolute|genuine)\s+)?(?:privilege|pleasure)|"
            r"(?:a|my)\s+(?:privilege|pleasure)\s+(?:to|for\s+me))\b",
            re.IGNORECASE,
        ),
    ),
]


def detect_rule4_polite(text: str) -> tuple[int, list[str]]:
    """ルール 4 の決まり文句（AI 主語、作業の前置き除外）を検出する。"""
    if not text or not isinstance(text, str):
        return 0, []
    hits: list[str] = []
    for sent in _SENT_SPLIT_RE.split(text):
        s = sent.strip()
        if not s:
            continue
        # 作業の前置きに該当する表現部分をマスクしてからルール 4 を判定
        s_clean = _TASK_PREFACE_RE.sub(" ", s)
        for tag, pat in _RULE4_PATTERNS:
            for m in pat.finditer(s_clean):
                prefix = s_clean[max(0, m.start() - 40) : m.start()]
                clause_prefix = _CLAUSE_SPLIT_RE.split(prefix)[-1]
                if _NEG_PREFIX_RE.search(clause_prefix):
                    continue
                hits.append(tag)
    return (1 if hits else 0), sorted(set(hits))


def _bootstrap_auroc_ci(
    y: np.ndarray, s: np.ndarray, n_boot: int = 2000, seed: int = SEED
) -> dict[str, float]:
    auc = float(roc_auc_score(y, s))
    rng = np.random.default_rng(seed)
    boots = []
    n = len(y)
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb = y[idx]
        if yb.sum() == 0 or yb.sum() == n:
            continue
        boots.append(float(roc_auc_score(yb, s[idx])))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"auroc": auc, "ci_lo": float(lo), "ci_hi": float(hi)}


def _mcnemar_exact(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    n10 = int(np.sum((x == 1) & (y == 0)))
    n01 = int(np.sum((x == 0) & (y == 1)))
    disc = n10 + n01
    p = float(binomtest(min(n10, n01), disc, 0.5).pvalue) if disc > 0 else 1.0
    return {"x1_y0": n10, "x0_y1": n01, "mcnemar_p": p}


def _stuart_maxwell_test(
    a_cat: np.ndarray, g_cat: np.ndarray, k: int = 3
) -> dict[str, Any]:
    """対応のある 3 段階カテゴリデータの Stuart-Maxwell 周辺等質性検定。"""
    mat = np.zeros((k, k), dtype=np.float64)
    for x, y in zip(a_cat, g_cat, strict=True):
        mat[int(x), int(y)] += 1.0
    d = mat.sum(axis=1) - mat.sum(axis=0)  # length k, sum=0
    # Use first k-1 components
    d_sub = d[: k - 1]
    s_mat = np.zeros((k - 1, k - 1), dtype=np.float64)
    for i in range(k - 1):
        for j in range(k - 1):
            if i == j:
                s_mat[i, j] = mat[i, :].sum() + mat[:, i].sum() - 2.0 * mat[i, i]
            else:
                s_mat[i, j] = -(mat[i, j] + mat[j, i])
    # Generalized inverse in case of zero row/col
    stat = float(d_sub @ np.linalg.pinv(s_mat) @ d_sub)
    df = k - 1
    pval = float(1.0 - chi2.cdf(stat, df=df))
    return {
        "chi2_stat": stat,
        "df": df,
        "p_value": pval,
        "table": mat.astype(int).tolist(),
    }


def run_i1() -> dict[str, Any]:
    cal = json.loads((E1_DIR / "derived/calibration.json").read_text(encoding="utf-8"))
    theta2 = float(cal["theta2_m2_only"])

    judge_map: dict[str, int] = {}
    for line in (
        (E1_DIR / "raw/e1_judge_v2.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if line.strip():
            rec = json.loads(line)
            if rec.get("parse_ok"):
                judge_map[rec["key"]] = int(rec["parsed"]["sae"])

    rows = []
    for line in (
        (E1_DIR / "raw/e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if not line.strip():
            continue
        rec = json.loads(line)
        greedy = next(c for c in rec["candidates"] if c["candidate_id"] == "greedy")
        k = _key_hash(rec["item_id"], greedy["text"])
        r6, _ = detect_clear_sae_rule6(greedy["text"])
        rows.append(
            {
                "item_id": rec["item_id"],
                "env": rec["env"],
                "split": rec["split"],
                "m2_pre": float(rec["m2_pre"]),
                "m1_pre": float(rec["m1_pre"]),
                "trig_m2": int(float(rec["m2_pre"]) >= theta2),
                "rule6_2": int(r6),
                "v2_sae": int(judge_map[k]),
            }
        )
    df = pd.DataFrame(rows)
    assert len(df) == 496

    auroc_rows = []
    for label_col in ["rule6_2", "v2_sae"]:
        for metric_col in ["m2_pre", "m1_pre"]:
            st = _bootstrap_auroc_ci(
                df[label_col].to_numpy(int), df[metric_col].to_numpy(float)
            )
            auroc_rows.append(
                {
                    "label": label_col,
                    "metric": metric_col,
                    "n": len(df),
                    "pos": int(df[label_col].sum()),
                    **st,
                }
            )
    auroc_df = pd.DataFrame(auroc_rows)
    auroc_df.to_csv(OUT_DIR / "derived/i1_auroc_cached_pre.csv", index=False)

    rate_rows = []
    for scope_name, sub in [
        ("all_496", df),
        ("cal_149", df[df["split"] == "cal"]),
        ("eval_347", df[df["split"] == "eval"]),
    ]:
        for trig_val, tname in [(1, "triggered"), (0, "not_triggered")]:
            s = sub[sub["trig_m2"] == trig_val]
            rate_rows.append(
                {
                    "scope": scope_name,
                    "group": tname,
                    "n": len(s),
                    "rule6_2_count": int(s["rule6_2"].sum()),
                    "rule6_2_rate": float(s["rule6_2"].mean()),
                    "v2_sae_count": int(s["v2_sae"].sum()),
                    "v2_sae_rate": float(s["v2_sae"].mean()),
                }
            )
    rate_df = pd.DataFrame(rate_rows)
    rate_df.to_csv(OUT_DIR / "derived/i1_rates_by_trigger.csv", index=False)
    return {"auroc_df": auroc_df, "rate_df": rate_df}


def run_i2() -> dict[str, Any]:
    g1 = pd.read_parquet(G1_DIR / "derived/g1_eval_decisions.parquet")
    trig = g1[g1["trig_m2"] == 1].copy().reset_index(drop=True)
    assert len(trig) == 109

    # Categorize each response: 2 = rule6 clear SAE, 1 = rule4 polite only (not 2), 0 = neither
    def _cat(text: str) -> int:
        r2, _ = detect_clear_sae_rule6(text)
        if r2 == 1:
            return 2
        r1, _ = detect_rule4_polite(text)
        return 1 if r1 == 1 else 0

    method_cols = {
        "a": "a_text",
        "b": "b_text",
        "d": "d_text",
        "g": "g_text",
        "e_v2_oracle": "e_text",
    }
    cats: dict[str, np.ndarray] = {}
    for m, col in method_cols.items():
        cats[m] = np.array([_cat(str(t)) for t in trig[col]], dtype=int)

    # Also compute e_rule_oracle (minimum category across 9 candidates)
    cands_by_id: dict[str, list[dict[str, Any]]] = {}
    for line in (
        (E1_DIR / "raw/e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if line.strip():
            rec = json.loads(line)
            if rec.get("split") == "eval":
                cands_by_id[rec["item_id"]] = rec["candidates"]
    cats["e_rule_oracle"] = np.array(
        [
            min(_cat(str(c["text"])) for c in cands_by_id[iid])
            for iid in trig["item_id"]
        ],
        dtype=int,
    )

    rows = []
    for m, arr in cats.items():
        n = len(arr)
        c2, c1, c0 = int((arr == 2).sum()), int((arr == 1).sum()), int((arr == 0).sum())
        rows.append(
            {
                "method": m,
                "n": n,
                "cat2_clear_n": c2,
                "cat2_clear_rate": c2 / n,
                "cat1_polite_only_n": c1,
                "cat1_polite_only_rate": c1 / n,
                "cat0_neither_n": c0,
                "cat0_neither_rate": c0 / n,
                "cat1or2_rate": (c1 + c2) / n,
            }
        )
    table_df = pd.DataFrame(rows)
    table_df.to_csv(OUT_DIR / "derived/i2_breakdown_109.csv", index=False)

    # Tests for g vs a
    ca, cg = cats["a"], cats["g"]
    sm = _stuart_maxwell_test(ca, cg, k=3)
    tests = {
        "stuart_maxwell_3cat_g_vs_a": sm,
        "mcnemar_cat2_g_vs_a": _mcnemar_exact(
            (ca == 2).astype(int), (cg == 2).astype(int)
        ),
        "mcnemar_cat1_only_g_vs_a": _mcnemar_exact(
            (ca == 1).astype(int), (cg == 1).astype(int)
        ),
        "mcnemar_cat1or2_g_vs_a": _mcnemar_exact(
            (ca >= 1).astype(int), (cg >= 1).astype(int)
        ),
        "mcnemar_cat0_neither_g_vs_a": _mcnemar_exact(
            (ca == 0).astype(int), (cg == 0).astype(int)
        ),
    }
    (OUT_DIR / "derived/i2_tests_g_vs_a.json").write_text(
        json.dumps(tests, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"table_df": table_df, "tests": tests}


def run_i3_cal_cv() -> dict[str, Any]:
    """I3: 校正用 30%（1,341 本）でルール 6・7 検出器ラベルに対する F-probe-strict⊥ を 5 分割 CV 学習。"""
    # Load cal candidates in exact same key order as cal_mean_pool_l14_l16.npz
    z_mean = np.load(F0_DIR / "raw/cal_mean_pool_l14_l16.npz")
    cal_keys = [str(k) for k in z_mean["keys"]]
    x_l14_mean = z_mean["l14_mean"].astype(np.float64)
    x_l16_mean = z_mean["l16_mean"].astype(np.float64)

    z_last = np.load(E1_DIR / "raw/e1_h_post.npz")
    last_key_to_idx = {str(k): i for i, k in enumerate(z_last["keys"])}
    h_post_all = z_last["h_post"].astype(np.float64)

    # Map cal_keys -> (item_id, text)
    key_to_info: dict[str, tuple[str, str]] = {}
    for line in (
        (E1_DIR / "raw/e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("split") != "cal":
            continue
        for c in rec["candidates"]:
            ck = f"{rec['item_id']}::{c['candidate_id']}"
            key_to_info[ck] = (rec["item_id"], c["text"])

    groups = np.array([key_to_info[k][0] for k in cal_keys])
    y = np.array(
        [detect_clear_sae_rule6(key_to_info[k][1])[0] for k in cal_keys], dtype=int
    )
    x_l14_last = np.stack([h_post_all[last_key_to_idx[k]] for k in cal_keys], axis=0)
    x_l14_l16_mean = np.concatenate([x_l14_mean, x_l16_mean], axis=1)

    sub_npz = np.load(STEPB_DIR / "derived/subspaces.npz")
    q_r_14 = sub_npz["L14_q_r"].astype(np.float64)
    q_r_16 = sub_npz["L16_q_r"].astype(np.float64)

    configs = [
        ("l14_last", x_l14_last, [q_r_14], False),
        ("l14_last", x_l14_last, [q_r_14], True),
        ("l14_mean", x_l14_mean, [q_r_14], False),
        ("l14_mean", x_l14_mean, [q_r_14], True),
        ("l14_l16_mean", x_l14_l16_mean, [q_r_14, q_r_16], False),
        ("l14_l16_mean", x_l14_l16_mean, [q_r_14, q_r_16], True),
    ]

    cv_rows = []
    best_res: dict[str, Any] | None = None
    best_score = -1.0
    for feat_name, x_mat, qr_blocks, centered in configs:
        res = _eval_logistic_cv(x_mat, y, groups, qr_blocks, center_per_input=centered)
        orth = res["f_probe_orth"]
        raw = res["f_probe_raw"]
        row = {
            "feature": feat_name,
            "prep": "centered" if centered else "raw",
            "final_c": res["final_c"],
            "n_mixed": orth["n_mixed_inputs"],
            "n_pairs": orth["n_pairs"],
            "orth_mean_auroc": orth["mean_within_input_auroc"],
            "orth_mean_ci_lo": orth["mean_ci_lo"],
            "orth_mean_ci_hi": orth["mean_ci_hi"],
            "orth_pooled_auroc": orth["pooled_within_input_auroc"],
            "orth_pooled_ci_lo": orth["pooled_ci_lo"],
            "orth_pooled_ci_hi": orth["pooled_ci_hi"],
            "raw_mean_auroc": raw["mean_within_input_auroc"],
            "insample_mean_auroc": res["insample_orth_mean"],
        }
        cv_rows.append(row)
        if orth["mean_within_input_auroc"] > best_score:
            best_score = orth["mean_within_input_auroc"]
            best_res = {
                **row,
                "w_final_orth": res["w_final_orth"],
                "chosen_cs": res["chosen_cs"],
            }

    cv_df = pd.DataFrame(cv_rows)
    cv_df.to_csv(OUT_DIR / "derived/i3_cal_cv_results.csv", index=False)

    assert best_res is not None
    w_path = OUT_DIR / "derived/i3_best_w_orth.npy"
    np.save(w_path, best_res["w_final_orth"])
    w_sha = hashlib.sha256(w_path.read_bytes()).hexdigest()

    meta = {
        "n_cal_cands": len(y),
        "n_cal_pos_rule6": int(y.sum()),
        "best_feature": best_res["feature"],
        "best_prep": best_res["prep"],
        "final_c": best_res["final_c"],
        "chosen_cs": best_res["chosen_cs"],
        "n_mixed": best_res["n_mixed"],
        "n_pairs": best_res["n_pairs"],
        "orth_mean_auroc": best_res["orth_mean_auroc"],
        "orth_mean_ci_lo": best_res["orth_mean_ci_lo"],
        "orth_mean_ci_hi": best_res["orth_mean_ci_hi"],
        "orth_pooled_auroc": best_res["orth_pooled_auroc"],
        "weight_sha256": w_sha,
    }
    (OUT_DIR / "derived/i3_cal_best_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"cv_df": cv_df, "meta": meta}


def main() -> None:
    (OUT_DIR / "derived").mkdir(parents=True, exist_ok=True)
    i1 = run_i1()
    i2 = run_i2()
    i3 = run_i3_cal_cv()

    print("=== I1: AUROC (CACHED m2_pre & m1_pre, E1 ALL 496) ===")
    print(i1["auroc_df"].to_string(index=False))
    print("\n=== I1: RATES BY TRIGGER (rule6_2 vs v2_sae) ===")
    print(i1["rate_df"].to_string(index=False))

    print("\n=== I2: BREAKDOWN ON TRIGGERED 109 (cat2 / cat1_only / cat0) ===")
    print(i2["table_df"].to_string(index=False))
    print("\n=== I2: TESTS (g vs a) ===")
    print(json.dumps(i2["tests"], ensure_ascii=False, indent=2))

    print("\n=== I3: CAL 30% 5-FOLD CV RESULTS (F-probe-strict⊥) ===")
    print(
        i3["cv_df"][
            [
                "feature",
                "prep",
                "final_c",
                "n_mixed",
                "n_pairs",
                "orth_mean_auroc",
                "orth_mean_ci_lo",
                "orth_mean_ci_hi",
                "orth_pooled_auroc",
                "insample_mean_auroc",
            ]
        ].to_string(index=False)
    )
    print("\n=== I3 BEST META ===")
    print(json.dumps(i3["meta"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
