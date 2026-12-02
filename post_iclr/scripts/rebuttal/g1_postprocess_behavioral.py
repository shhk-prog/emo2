#!/usr/bin/env python3
"""G1-a 後処理（CPU のみ）: 保存済み summed LL から代替スコアを再計算し、行動結合を集計する。

入力は G1 本番 run が保存した `behavioral/<tag>/raw_scores.npz`（候補ごとの summed LL と
トークン数）と、同じ run の `behavioral_aipsy_<tag>_4split.csv`、公表済みの結合表だけである。
モデル重みは読まず、GPU も使わない。測定プロトコル（トークン平均 LL の softmax, T=1）は
変えない。ここで作るスコアはすべて**事後的な感度分析**であり、主解析を置き換えない。

計算するスコア変換（configs/rebuttal_g1_scoring.yaml の `scoring` と同じ定義）:
  mean_softmax   softmax(L/m, T=1)       主解析の再現（検証用）
  sum_softmax    softmax(L, T=1)         候補集合に制限した完全 JSON の条件付き確率
  mode           argmax(L)               最頻値（同点は np.argmax と同じく先頭）
  sum_softmax_T<温度>  softmax(L, T)          温度スイープ（T=m は mean_softmax と同じ）

行動結合（R2 `r2_behavioral_coupling.py` と同じ定義・同じペア・同じ bootstrap 設定）:
  ΔX_i = X(clinical_i) − X(neutral_i)（pair_id で 1:1、192 ペア）、方向揃えなし。
  r(ΔR,ΔS) とその 95% CI（ペア bootstrap、configs/rebuttal_reanalysis.yaml の seed・回数）、
  Writer 対照 r(ΔW,ΔR)・r(ΔW,ΔS)・ΔW を統制した R–S 偏相関（CI は ΔW の計画行列を引き直す）、
  感情カテゴリー（target_emotion）を統制した偏相関（感情層別 bootstrap）。
  軸は V/A/D。mode は最頻値（g 列）、それ以外は期待値（e 列）で結合を計算する。

出力（results/rebuttal/g1_scoring/<run_id>/、ReanalysisRun。既存ファイルは上書きしない）:
  variant_summary.csv       スコア変換 x 課題ごとのエントロピー・最大確率・E の範囲・最頻値
  variant_expectations.csv  スコア変換 x 刺激 x 課題の E_V/E_A/E_D・最頻値・p555・エントロピー
  coupling.csv              スコア変換 x 軸ごとの結合指標（CI 付き）
  verification.csv          必須検証の結果（許容誤差つき）
  sign_significance.csv     符号・CI の 0 との関係。comparison_kind で 2 種類に分ける:
                            score_sensitivity（同一 run の mean-softmax との比較）と
                            primary_reproducibility（同じ読み出し方式同士の run 間比較。mode は
                            主解析の最頻値基準）。評価不能（NaN・無限）は NA とし件数から除く
  coupling_primary_mode.csv 主解析 raw CSV の最頻値列から作った結合指標（mode の再現性の参照）
  summary.json              検証の合否、環境差とスコア方式の効果の切り分け、モデル別の再現性

対象モデルは設定の `behavioral.models` の 8 つ（--model-tag）。候補トークン数 m は固定値を
仮定せず、入力 `raw_scores.npz` の実測値から取る（Qwen/Llama/OLMo は 17、Gemma は 15 だが、
コードはその値に依存しない）。重みを読まない dry-run の合成 run は `--allow-dry-run` が無ければ
拒否し、通した場合も再現性・主解析との一致は主張しない。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import (  # noqa: E402
    PROJECT_ROOT,  # noqa: F401  (sys.path にプロジェクトルートを入れる)
    behavioral_columns_from_probs,
    behavioral_score_columns,
    replace_score_columns,
)
from r2_behavioral_coupling import pair_clinical_neutral, stable_rng  # noqa: E402

from affective_empathy_eval.reanalysis import (  # noqa: E402
    ReanalysisRun,
    bootstrap_corr_ci,
    dummy_matrix,
    load_config,
    partial_corr,
    pearson,
    resolve,
)
from affective_empathy_eval.scoring_variants import (  # noqa: E402
    ScoreVariant,
    softmax_last_axis,
    variant_probs,
    variants_from_config,
)
from affective_empathy_eval.statistics import compute_correlation_bootstrap_ci  # noqa: E402

DEFAULT_G1_CONFIG = "configs/rebuttal_g1_scoring.yaml"
DEFAULT_REANALYSIS_CONFIG = "configs/rebuttal_reanalysis.yaml"
DEFAULT_G1_RUN = "results/rebuttal/g1_scoring/g1_beh_qwen_base_001"
PUBLISHED_COUPLING = (
    "behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_coupling_rq4.csv"
)
# 設定 `behavioral.models` と同じ 8 モデル（run.py の tag 規約）。GPU 本番は 1 モデルずつ別途承認。
ALLOWED_TAGS = (
    "qwen_base",
    "qwen_instruct",
    "llama_base",
    "llama_instruct",
    "gemma_base",
    "gemma_instruct",
    "olmo_base",
    "olmo_instruct",
)
AXES = (("V", "v"), ("A", "a"), ("D", "d"))
TASKS = ("writer", "reader", "self")

# 検証の許容誤差
TOL_IDENTITY = 1e-12  # softmax(mean,T=1) と softmax(sum,T=m) の確率の最大差
TOL_STORED_E = 1e-6  # 保存 CSV の期待値（float32 保存の summed LL 由来）との最大差
TOL_COUPLING_R = 1e-6
TOL_COUPLING_CI = 1e-5

# 符号・有意性の比較に使う指標（値, CI 下限, CI 上限）
SIGN_METRICS = (
    ("r_RS", "r_RS_ci_low", "r_RS_ci_high"),
    ("partial_RS_given_W", "partial_RS_given_W_ci_low", "partial_RS_given_W_ci_high"),
    (
        "partial_RS_given_emotion",
        "partial_RS_given_emotion_ci_low",
        "partial_RS_given_emotion_ci_high",
    ),
)
SIGN_REFERENCE_VARIANT = "primary_raw_csv"

COUPLING_COLUMNS = [
    "variant",
    "source",
    "axis",
    "basis",
    "r_RS",
    "r_RS_ci_low",
    "r_RS_ci_high",
    "r_WR",
    "r_WS",
    "partial_RS_given_W",
    "partial_RS_given_W_ci_low",
    "partial_RS_given_W_ci_high",
    "partial_RS_given_emotion",
    "partial_RS_given_emotion_ci_low",
    "partial_RS_given_emotion_ci_high",
    "sd_dR",
    "sd_dS",
    "n_pairs",
]


# ---------------------------------------------------------------------------
# 純関数
# ---------------------------------------------------------------------------
def build_variants(scoring_cfg: dict) -> list[ScoreVariant]:
    """設定の `scoring` ブロックのスコア変換（variants と summed LL の温度スイープ）。

    温度スイープの名前は `sum_softmax_T<温度>`（variants_from_config が展開する）。
    """
    return list(variants_from_config(scoring_cfg))


def entropy_and_pmax(probs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """候補軸（末尾）のエントロピー（nat）と最大確率。"""
    p = np.asarray(probs, dtype=np.float64)
    ent = -(p * np.log(np.clip(p, 1e-300, 1.0))).sum(axis=-1)
    return ent, p.max(axis=-1)


def variant_columns(
    sum_ll: np.ndarray,
    n_tokens: np.ndarray,
    variant: ScoreVariant,
    triplets: list[tuple[int, int, int]],
) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """スコア変換の確率から raw CSV と同じ列（E・最頻値・p555）を作る。確率も返す。"""
    probs = variant_probs(sum_ll, n_tokens, variant)
    return behavioral_columns_from_probs(probs, triplets), probs


def variant_frame(
    meta_df: pd.DataFrame,
    sum_ll: np.ndarray,
    n_tokens: np.ndarray,
    variant: ScoreVariant,
    triplets: list[tuple[int, int, int]],
) -> tuple[pd.DataFrame, np.ndarray]:
    cols, probs = variant_columns(sum_ll, n_tokens, variant, triplets)
    return replace_score_columns(meta_df, cols), probs


def coupling_rows(
    df: pd.DataFrame,
    *,
    variant: str,
    source: str,
    basis: str,
    seed: int,
    n_boot: int,
    ci_level: float,
) -> list[dict]:
    """R2 と同じ定義の結合指標。basis="e" は期待値列、"g" は最頻値列を使う。

    delta_coupling の CI は R2 と同じ `compute_correlation_bootstrap_ci`（seed 固定）。
    他の CI は R2 と同じ `bootstrap_corr_ci` と `stable_rng(seed, model, axis, key)`。
    """
    if basis not in ("e", "g"):
        raise ValueError(f"basis は 'e' か 'g': {basis!r}")
    m = pair_clinical_neutral(df)
    if not (m["target_emotion_clin"] == m["target_emotion_neut"]).all():
        raise ValueError("target_emotion がペア内で一致しません")
    emo = m["target_emotion_clin"].astype(str).values
    n = len(m)
    rows = []
    for axis, d in AXES:
        d_r = (m[f"r_{basis}{d}_clin"] - m[f"r_{basis}{d}_neut"]).to_numpy(dtype=float)
        d_s = (m[f"s_{basis}{d}_clin"] - m[f"s_{basis}{d}_neut"]).to_numpy(dtype=float)
        d_w = (m[f"w_{basis}{d}_clin"] - m[f"w_{basis}{d}_neut"]).to_numpy(dtype=float)
        r_rs = pearson(d_r, d_s)
        _, lo, hi = compute_correlation_bootstrap_ci(
            d_r, d_s, method="pearson", n_boot=n_boot, ci_level=ci_level, seed=seed
        )
        des_w = np.column_stack([np.ones(n), d_w])
        pc_w = partial_corr(d_r, d_s, des_w)
        ci_w = bootstrap_corr_ci(
            d_r,
            d_s,
            n_boot,
            stable_rng(seed, "g1_post", axis, "partial_writer"),
            design_fn=lambda i: np.column_stack([np.ones(len(i)), d_w[i]]),
            ci_level=ci_level,
        )
        pc_e = partial_corr(d_r, d_s, dummy_matrix(emo))
        ci_e = bootstrap_corr_ci(
            d_r,
            d_s,
            n_boot,
            stable_rng(seed, "g1_post", axis, "partial_emotion"),
            strata=emo,
            design_fn=lambda i: dummy_matrix(emo[i]),
            ci_level=ci_level,
        )
        rows.append(
            {
                "variant": variant,
                "source": source,
                "axis": axis,
                "basis": basis,
                "r_RS": r_rs,
                "r_RS_ci_low": lo,
                "r_RS_ci_high": hi,
                "r_WR": pearson(d_w, d_r),
                "r_WS": pearson(d_w, d_s),
                "partial_RS_given_W": pc_w,
                "partial_RS_given_W_ci_low": ci_w[0],
                "partial_RS_given_W_ci_high": ci_w[1],
                "partial_RS_given_emotion": pc_e,
                "partial_RS_given_emotion_ci_low": ci_e[0],
                "partial_RS_given_emotion_ci_high": ci_e[1],
                "sd_dR": float(np.std(d_r, ddof=1)),
                "sd_dS": float(np.std(d_s, ddof=1)),
                "n_pairs": n,
            }
        )
    return rows


def summarize_variant(
    variant: ScoreVariant,
    probs: np.ndarray,
    cols: dict[str, np.ndarray],
    triplets: list[tuple[int, int, int]],
) -> list[dict]:
    """課題ごとのエントロピー・最大確率・期待値の範囲と SD・最頻値の集中。"""
    ent, pmax = entropy_and_pmax(probs)
    n_cand = probs.shape[-1]
    trip = np.asarray(triplets)
    rows = []
    for t, task in enumerate(TASKS):
        pre = task[0]
        row = {
            "variant": variant.name,
            "role": variant.role,
            "task": task,
            "n_stimuli": probs.shape[0],
            "n_candidates": n_cand,
            "entropy_mean": float(ent[:, t].mean()),
            "entropy_max_possible": float(np.log(n_cand)),
            "pmax_mean": float(pmax[:, t].mean()),
            "pmax_uniform": 1.0 / n_cand,
        }
        for ax, d in (("V", "v"), ("A", "a"), ("D", "d")):
            e = cols[f"{pre}_e{d}"]
            row[f"E_{ax}_min"] = float(e.min())
            row[f"E_{ax}_max"] = float(e.max())
            row[f"E_{ax}_sd"] = float(e.std(ddof=1))
        modes = np.argmax(probs[:, t, :], axis=-1)
        vals, counts = np.unique(modes, return_counts=True)
        top = int(np.argmax(counts))
        row["n_distinct_modes"] = int(len(vals))
        row["top_mode"] = "(" + ",".join(str(int(x)) for x in trip[vals[top]]) + ")"
        row["top_mode_fraction"] = float(counts[top] / len(modes))
        row["mode_555_fraction"] = float(
            np.mean([tuple(int(x) for x in trip[k]) == (5, 5, 5) for k in modes])
        )
        rows.append(row)
    return rows


def expectation_rows(
    variant: ScoreVariant,
    stimulus_ids: list[str],
    probs: np.ndarray,
    cols: dict[str, np.ndarray],
) -> pd.DataFrame:
    ent, pmax = entropy_and_pmax(probs)
    parts = []
    for t, task in enumerate(TASKS):
        pre = task[0]
        parts.append(
            pd.DataFrame(
                {
                    "variant": variant.name,
                    "id": stimulus_ids,
                    "task": task,
                    "ev": cols[f"{pre}_ev"],
                    "ea": cols[f"{pre}_ea"],
                    "ed": cols[f"{pre}_ed"],
                    "gv": cols[f"{pre}_gv"],
                    "ga": cols[f"{pre}_ga"],
                    "gd": cols[f"{pre}_gd"],
                    "p555": cols[f"{pre}_p555"],
                    "entropy": ent[:, t],
                    "pmax": pmax[:, t],
                }
            )
        )
    return pd.concat(parts, ignore_index=True)


def identity_check(sum_ll: np.ndarray, n_tokens: np.ndarray) -> dict:
    """全候補が同長 m なら softmax(L/m, T=1) = softmax(L, T=m)（確率の最大差を返す）。"""
    n_min, n_max = int(n_tokens.min()), int(n_tokens.max())
    if n_min != n_max:
        return {"all_same_length": False, "m": None, "max_abs_diff": float("nan"), "passed": False}
    m = n_min
    p_mean = variant_probs(sum_ll, n_tokens, ScoreVariant("mean_softmax", base="mean"))
    p_sum_t = softmax_last_axis(np.asarray(sum_ll, dtype=np.float64), float(m))
    diff = float(np.abs(p_mean - p_sum_t).max())
    return {
        "all_same_length": True,
        "m": m,
        "max_abs_diff": diff,
        "tolerance": TOL_IDENTITY,
        "passed": bool(diff < TOL_IDENTITY),
    }


def compare_coupling(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """同じ軸の結合指標の差（a − b）。軸の順序をそろえて返す。"""
    cols = [
        "r_RS",
        "r_RS_ci_low",
        "r_RS_ci_high",
        "r_WR",
        "r_WS",
        "partial_RS_given_W",
        "partial_RS_given_emotion",
    ]
    aa = a.set_index("axis")[cols]
    bb = b.set_index("axis")[cols].loc[aa.index]
    out = (aa - bb).add_prefix("diff_").reset_index()
    return out


def _sign(x: float) -> int:
    return 0 if (not np.isfinite(x) or x == 0) else (1 if x > 0 else -1)


SENSITIVITY_REFERENCE_VARIANT = "mean_softmax"
PRIMARY_MODE_VARIANT = "primary_raw_csv_mode"
SIGN_TABLE_COLUMNS = [
    "comparison_kind",
    "variant",
    "source",
    "axis",
    "metric",
    "reference",
    "value",
    "ci_low",
    "ci_high",
    "evaluable",
    "ci_excludes_zero",
    "reference_value",
    "reference_ci_low",
    "reference_ci_high",
    "reference_ci_excludes_zero",
    "diff_vs_reference",
    "sign_reversed",
    "lost_significance",
    "gained_significance",
    "not_evaluable_reason",
]


def _significance(lo: float, hi: float) -> str:
    """95% CI が 0 を含まない: 'yes'、含む: 'no'、CI が有限でない（定義不能）: 'NA'。"""
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return "NA"
    return "no" if lo <= 0.0 <= hi else "yes"


def _compare_one(
    comparison_kind: str,
    r: pd.Series,
    ref: pd.Series | None,
    reference_name: str,
    metric: str,
    lo: str,
    hi: str,
) -> dict:
    """1 行（変換 x 軸 x 指標）の符号・有意性の比較。評価不能（値・CI が有限でない、
    参照が無い）な比較は符号逆転・消失・出現のどれにも数えない。"""
    v, vlo, vhi = float(r[metric]), float(r[lo]), float(r[hi])
    if ref is None:
        rv = rlo = rhi = float("nan")
    else:
        rv, rlo, rhi = float(ref[metric]), float(ref[lo]), float(ref[hi])
    sig, rsig = _significance(vlo, vhi), _significance(rlo, rhi)
    reasons = []
    if ref is None:
        reasons.append("reference_missing")
    elif not (np.isfinite(rv) and rsig != "NA"):
        reasons.append("reference_not_finite")
    if not (np.isfinite(v) and sig != "NA"):
        reasons.append("value_not_finite")
    evaluable = not reasons
    return {
        "comparison_kind": comparison_kind,
        "variant": r["variant"],
        "source": r["source"],
        "axis": r["axis"],
        "metric": metric,
        "reference": reference_name,
        "value": v,
        "ci_low": vlo,
        "ci_high": vhi,
        "evaluable": evaluable,
        "ci_excludes_zero": sig,
        "reference_value": rv,
        "reference_ci_low": rlo,
        "reference_ci_high": rhi,
        "reference_ci_excludes_zero": rsig,
        "diff_vs_reference": v - rv if evaluable else float("nan"),
        "sign_reversed": bool(evaluable and _sign(v) * _sign(rv) < 0),
        "lost_significance": bool(evaluable and rsig == "yes" and sig == "no"),
        "gained_significance": bool(evaluable and rsig == "no" and sig == "yes"),
        "not_evaluable_reason": ";".join(reasons),
    }


def sign_significance_table(
    coupling_df: pd.DataFrame,
    primary_mode_df: pd.DataFrame | None = None,
    *,
    reference: str = SIGN_REFERENCE_VARIANT,
) -> pd.DataFrame:
    """符号・有意性の比較表。比較の種類を 2 つに分ける（基準を混ぜない）。

    - score_sensitivity: 同一 G1-a run の再計算 mean-softmax（期待値基準）と、同じ run の
      代替方式（sum-softmax の各温度・mode）。スコア方式の効果だけを見る。mode は最頻値基準の
      結合を期待値基準の mean-softmax と比べるため「読み出しが違う」感度比較である。
    - primary_reproducibility: 同じ読み出し方式同士を run 間で比べる。
        mean_softmax（E 基準）と g1_stored_csv（E 基準）は主解析 raw CSV（E 基準）と、
        mode（g 基準）は主解析 raw CSV の最頻値列から作った primary_mode_df（g 基準）と比べる。
        主解析に対応する読み出しが無い sum-softmax は対象外。primary_mode_df が無ければ、
        mode は参照なし（評価不能）として行を残す。

    「有意」は 95% CI が 0 を含まないこと（新しい検定ではなく、保存済み CI の読み取り）。
    NaN・無限の値や CI は有意と判定せず、`evaluable=False`、`ci_excludes_zero='NA'` とし、
    符号逆転・有意性の消失・出現には数えない。
    """
    for name in (reference, SENSITIVITY_REFERENCE_VARIANT):
        if coupling_df[coupling_df["variant"] == name].empty:
            raise ValueError(f"参照 variant {name!r} が coupling にありません")

    def by_axis(df: pd.DataFrame, variant: str) -> dict[str, pd.Series]:
        sub = df[df["variant"] == variant]
        return {row["axis"]: row for _, row in sub.iterrows()}

    sens_ref = by_axis(coupling_df, SENSITIVITY_REFERENCE_VARIANT)
    prim_ref = by_axis(coupling_df, reference)
    mode_ref = by_axis(primary_mode_df, PRIMARY_MODE_VARIANT) if primary_mode_df is not None else {}
    recomputed = coupling_df[coupling_df["source"] == "recomputed_from_summed_ll"]
    rows = []
    for _, r in recomputed[recomputed["variant"] != SENSITIVITY_REFERENCE_VARIANT].iterrows():
        for metric, lo, hi in SIGN_METRICS:
            rows.append(
                _compare_one(
                    "score_sensitivity",
                    r,
                    sens_ref.get(r["axis"]),
                    SENSITIVITY_REFERENCE_VARIANT,
                    metric,
                    lo,
                    hi,
                )
            )
    repro = coupling_df[
        coupling_df["variant"].isin([SENSITIVITY_REFERENCE_VARIANT, "g1_stored_csv", "mode"])
    ]
    for _, r in repro.iterrows():
        if r["variant"] == "mode":
            ref, ref_name = mode_ref.get(r["axis"]), PRIMARY_MODE_VARIANT
        else:
            ref, ref_name = prim_ref.get(r["axis"]), reference
        for metric, lo, hi in SIGN_METRICS:
            rows.append(_compare_one("primary_reproducibility", r, ref, ref_name, metric, lo, hi))
    return pd.DataFrame(rows, columns=SIGN_TABLE_COLUMNS)


def summarize_sign_table(sign_df: pd.DataFrame) -> dict:
    """比較の種類ごとの件数。評価不能は別記する（符号逆転・消失・出現には含めない）。"""
    out = {}
    key = ["variant", "axis", "metric"]
    for kind, g in sign_df.groupby("comparison_kind", sort=False):
        out[kind] = {
            "references": sorted(g["reference"].unique().tolist()),
            "n_rows": int(len(g)),
            "n_evaluable": int(g["evaluable"].sum()),
            "n_not_evaluable": int((~g["evaluable"]).sum()),
            "not_evaluable": g.loc[~g["evaluable"], [*key, "not_evaluable_reason"]].to_dict(
                "records"
            ),
            "sign_reversed": g.loc[g["sign_reversed"], key].to_dict("records"),
            "lost_significance": g.loc[g["lost_significance"], key].to_dict("records"),
            "gained_significance": g.loc[g["gained_significance"], key].to_dict("records"),
        }
    return out


def read_g1_model_info(g1_dir: Path, tag: str) -> dict:
    """G1 本番 run の model_info.json（モデル・revision・dtype・一致確認）。タグの不一致は例外。"""
    path = g1_dir / "model_info.json"
    if not path.is_file():
        raise FileNotFoundError(f"model_info.json がありません: {path}")
    info = json.loads(path.read_text(encoding="utf-8"))
    if info.get("tag") != tag:
        raise ValueError(
            f"入力 run のモデルが違います: model_info.tag={info.get('tag')!r} != {tag!r}"
        )
    return info


def reproducibility_checks(
    info: dict,
    repro: pd.DataFrame | None,
    *,
    dry_run_input: bool,
    require_environment: bool = True,
) -> list[dict]:
    """モデル別の再現性チェック。hard は検証の合否に入り、informational は記録だけ。

    - hard（実 run のみ）: 主解析 manifest との model_id・revision・候補・データ・
      is_instruct の一致、
      実際の dtype が主解析と同じ、トークン数を採点中に実測した、保存値からの再構成誤差。
    - informational: 主解析との期待値の差・最頻値の一致率（実行環境で動くので合否にしない）。
    """
    out: list[dict] = []

    def add(name, value, tol, passed, note="", informational=False):
        out.append(
            {
                "check": name,
                "value": value,
                "tolerance": tol,
                "passed": bool(passed),
                "note": note,
                "informational": informational,
            }
        )

    if dry_run_input:
        add("input_is_dry_run_synthetic", 1.0, None, True,
            "合成 summed LL。再現性・主解析との一致は主張しない", informational=True)  # fmt: skip
        return out
    cons = info.get("primary_manifest_consistency") or {}
    for k in ("model_id", "model_revision", "candidate_hash", "dataset_hash", "is_instruct"):
        ok = cons.get(k) is True
        add(f"primary_manifest_{k}_matches", 0.0 if ok else 1.0, 0.0, ok)
    pd_dtype = cons.get("primary_actual_dtype")
    ok = pd_dtype is not None and info.get("actual_dtype") == pd_dtype
    add("actual_dtype_equals_primary", 0.0 if ok else 1.0, 0.0, ok,
        f"G1={info.get('actual_dtype')} primary={pd_dtype}")  # fmt: skip
    ok = info.get("n_tokens_source") == "measured_during_scoring"
    add("candidate_tokens_measured_during_scoring", 0.0 if ok else 1.0, 0.0, ok,
        str(info.get("n_tokens_source")))  # fmt: skip
    rec = info.get("stored_mean_softmax_max_abs_diff_E")
    ok = rec is not None and float(rec) < TOL_STORED_E
    add("stored_mean_softmax_reconstruction_E", float("nan") if rec is None else float(rec),
        TOL_STORED_E, ok, "G1 本番が保存値から mean-softmax を組み直した誤差")  # fmt: skip
    env = info.get("runtime_environment")
    add("runtime_environment_recorded", 0.0 if env else 1.0, 0.0,
        bool(env) or not require_environment,
        "ホスト・GPU・torch 等（環境差を切り分けるための記録）"
        + ("" if require_environment else "。--allow-missing-environment で緩和（記録なし）"),
        informational=False)  # fmt: skip
    if repro is not None:
        e_rows = repro[repro["column"].str.match(r"^[wrs]_e[vad]$")]
        g_rows = repro[repro["column"].str.match(r"^[wrs]_g[vad]$")]
        add("vs_primary_max_abs_diff_E", float(e_rows["max_abs_diff"].max()), None, True,
            "主解析 raw CSV との期待値の最大差（実行環境の違いを含む。合否にしない）",
            informational=True)  # fmt: skip
        n_total = int(g_rows["n_matched"].iloc[0]) * len(g_rows)
        n_g = int(
            round(float((1.0 - g_rows["exact_match_rate"]).sum() * g_rows["n_matched"].iloc[0]))
        )
        add("vs_primary_mode_entries_differing", float(n_g), None, True,
            f"最頻値の (刺激,課題,軸) のうち主解析と異なる数（全 {n_total} 件中）",
            informational=True)  # fmt: skip
    return out


# ---------------------------------------------------------------------------
# 実行
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="G1-a 後処理: 代替スコアと行動結合（CPU のみ）")
    p.add_argument("--config", default=DEFAULT_G1_CONFIG, help="スコア変換の定義（G1 設定）")
    p.add_argument(
        "--reanalysis-config",
        default=DEFAULT_REANALYSIS_CONFIG,
        help="seed・bootstrap 回数・CI 水準（R2 と同じ設定）",
    )
    p.add_argument(
        "--g1-run", default=DEFAULT_G1_RUN, help="G1 本番 run のディレクトリ（読むだけ）"
    )
    p.add_argument("--model-tag", default="qwen_base", choices=ALLOWED_TAGS)
    p.add_argument(
        "--allow-dry-run",
        action="store_true",
        help="重みを読まない dry-run の合成 run を処理する（出力経路の確認用。数値は解釈しない）",
    )
    p.add_argument(
        "--allow-missing-environment",
        action="store_true",
        help="実行環境の記録が無い旧 run（g1_beh_qwen_base_001）用。新規 run では使わない",
    )
    p.add_argument("--run-id", default=None)
    return p.parse_args(argv)


MODE_CELL_COLS = [
    "stimulus", "task", "axis", "stored_mode", "recon_mode", "n_tied_at_max", "classification",
]  # fmt: skip


def classify_mode_mismatches(
    sum_ll: np.ndarray,
    n_tok: np.ndarray,
    stored: pd.DataFrame,
    recon: pd.DataFrame,
    triplets: list[tuple[int, int, int]],
) -> dict:
    """G1 本番の保存 mode と再構成 mode が異なる全セルを分類する。

    - explained_by_float32_tie: G1 本番が保存した候補（3 軸そろった三つ組）が、float32 保存の
      トークン平均スコアの最大値と厳密に同点の候補に含まれる。保存前の丸め前スコアでは
      順位が違い得る（G1 本番は丸め前、再構成は float32 保存値で argmax するため）。
      これは「丸めによる説明と整合的」という分類であり、保存前の真の順位の証明ではない。
    - unexplained: それ以外（0 件でなければ検証不合格）。
    元の不一致数 n_total は書き換えず、説明可能な件数と別に返す。
    """
    score = sum_ll.astype(np.float64) / np.where(n_tok > 0, n_tok, 1)
    trip = np.asarray(triplets)
    rows = []
    for t, task in enumerate(TASKS):
        pre = task[0]
        cols = [f"{pre}_g{c}" for c in "vad"]
        st = stored[cols].to_numpy()
        rc = recon[cols].to_numpy()
        for i in np.where((st != rc).any(axis=1))[0]:
            tied = np.where(score[i, t] == score[i, t].max())[0]
            tied_set = {tuple(int(x) for x in trip[k]) for k in tied}
            stored_triplet = tuple(int(x) for x in st[i])
            explained = stored_triplet in tied_set and len(tied_set) > 1
            for k, c in enumerate("vad"):
                if st[i, k] != rc[i, k]:
                    rows.append(
                        {
                            "stimulus": str(stored["id"].iloc[i]),
                            "task": task,
                            "axis": c.upper(),
                            "stored_mode": int(st[i, k]),
                            "recon_mode": int(rc[i, k]),
                            "n_tied_at_max": int(len(tied)),
                            "classification": "explained_by_float32_tie"
                            if explained
                            else "mode_mismatch_unexplained",
                        }
                    )
    n_exp = sum(r["classification"] == "explained_by_float32_tie" for r in rows)
    return {
        "n_total": len(rows),
        "n_explained_by_float32_tie": n_exp,
        "n_unexplained": len(rows) - n_exp,
        "cells": rows,
    }


def _max_abs(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.max(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    g1_cfg, g1_hash = load_config(args.config)
    ra_cfg, _ = load_config(args.reanalysis_config)
    seed, n_boot, ci_level = (
        int(ra_cfg["seed"]),
        int(ra_cfg["bootstrap_n"]),
        float(ra_cfg["ci_level"]),
    )
    tag = args.model_tag
    g1_dir = resolve(args.g1_run) / "behavioral" / tag
    g1_info = read_g1_model_info(g1_dir, tag)
    dry_run_input = bool(g1_info.get("dry_run"))
    if dry_run_input and not args.allow_dry_run:
        raise SystemExit(
            "入力は重みを読まない dry-run の合成 run です。処理するなら --allow-dry-run を付けて"
            "ください（出力経路の確認用で、数値は解釈しません）。"
        )

    with ReanalysisRun.start(
        g1_cfg["analysis"], args.config, g1_hash, g1_cfg["output_root"], run_id=args.run_id
    ) as run:
        run.notes.append("kind=g1a_behavioral_postprocess（CPU のみ。モデル重み・GPU は使わない）")
        run.notes.append(
            "事後的な感度分析。主解析を置き換えない。スコア方式の効果と環境差を混同しない。"
        )
        if dry_run_input:
            run.notes.append("入力は dry-run の合成値。再現性・主解析との一致は主張しない。")
        run.register_input(args.reanalysis_config)
        run.register_input(g1_dir / "model_info.json")
        npz_path = run.register_input(g1_dir / "raw_scores.npz")
        csv_path = run.register_input(g1_dir / f"behavioral_aipsy_{tag}_4split.csv")
        pub_path = run.register_input(PUBLISHED_COUPLING)
        primary_csv = run.register_input(g1_cfg["behavioral"]["primary_raw_glob"].format(model=tag))

        z = np.load(npz_path, allow_pickle=False)
        sum_ll = z["sum_log_likelihood"].astype(np.float64)
        n_tok = z["n_candidate_tokens"]
        n_scored = z["n_scored_tokens"]
        stim_ids = [str(s) for s in z["stimulus_id"]]
        tasks = [str(t) for t in z["tasks"]]
        triplets = [tuple(int(x) for x in t) for t in z["candidate_vad"]]
        if tasks != list(TASKS):
            raise ValueError(f"課題の順序が想定と違います: {tasks}")

        g1_df = pd.read_csv(csv_path)
        if g1_df["id"].astype(str).tolist() != stim_ids:
            raise ValueError("raw_scores.npz と G1 CSV の刺激順が一致しません")
        meta_df = g1_df.drop(columns=behavioral_score_columns())
        primary_df = pd.read_csv(primary_csv)
        published = pd.read_csv(pub_path)

        variants = build_variants(g1_cfg["scoring"])

        # ---- 各スコア変換 ----
        summaries, expectations, coupling = [], [], []
        frames: dict[str, pd.DataFrame] = {}
        for v in variants:
            df_v, probs = variant_frame(meta_df, sum_ll, n_tok, v, triplets)
            cols, _ = variant_columns(sum_ll, n_tok, v, triplets)
            frames[v.name] = df_v
            summaries += summarize_variant(v, probs, cols, triplets)
            expectations.append(expectation_rows(v, stim_ids, probs, cols))
            basis = "g" if v.mode else "e"
            coupling += coupling_rows(
                df_v, variant=v.name, source="recomputed_from_summed_ll", basis=basis,
                seed=seed, n_boot=n_boot, ci_level=ci_level,
            )  # fmt: skip
        # 比較用: G1 が保存した CSV（再計算ではない値）と主解析の raw CSV
        stored = coupling_rows(
            g1_df, variant="g1_stored_csv", source="g1_stored_csv", basis="e",
            seed=seed, n_boot=n_boot, ci_level=ci_level,
        )  # fmt: skip
        prim = coupling_rows(
            primary_df, variant="primary_raw_csv", source="primary_raw_csv", basis="e",
            seed=seed, n_boot=n_boot, ci_level=ci_level,
        )  # fmt: skip
        coupling += stored + prim
        # 主解析 raw CSV の最頻値列（g 基準）。mode の再現性の参照。
        # coupling.csv は変えず別ファイルに残す
        prim_mode_df = pd.DataFrame(
            coupling_rows(
                primary_df, variant=PRIMARY_MODE_VARIANT, source="primary_raw_csv", basis="g",
                seed=seed, n_boot=n_boot, ci_level=ci_level,
            )
        )[COUPLING_COLUMNS]  # fmt: skip
        coupling_df = pd.DataFrame(coupling)[COUPLING_COLUMNS]

        # ---- 必須検証 ----
        checks: list[dict] = []

        def add(name: str, value: float, tol: float | None, passed: bool, note: str = "") -> None:
            checks.append(
                {
                    "check": name,
                    "value": value,
                    "tolerance": tol,
                    "passed": bool(passed),
                    "note": note,
                }
            )

        same_len = bool(n_tok.min() == n_tok.max())
        add("all_candidates_same_length", float(n_tok.max() - n_tok.min()), 0.0, same_len,
            f"m={int(n_tok.min())}..{int(n_tok.max())}")  # fmt: skip
        add("n_scored_equals_n_candidate_tokens", float(np.abs(n_scored - n_tok).max()), 0.0,
            np.array_equal(n_scored, n_tok))  # fmt: skip
        ident = identity_check(sum_ll, n_tok)
        add("mean_softmax_T1_equals_sum_softmax_T_m", ident["max_abs_diff"], TOL_IDENTITY,
            ident["passed"], f"max abs diff of probabilities, m={ident['m']}")  # fmt: skip
        # T=m の sum softmax は mean_softmax と同じ期待値（m はこの run の実測。格子に無ければ
        # その場で作る。モデルごとに m が違っても必ずこの等価性を確かめる）
        m_len = ident["m"]
        if m_len is not None:
            sweep_name = f"sum_softmax_T{float(m_len):g}"
            cols_e = [c for c in behavioral_score_columns() if c.endswith(("_ev", "_ea", "_ed"))]
            if sweep_name in frames:
                a = frames[sweep_name]
            else:
                a, _ = variant_frame(
                    meta_df, sum_ll, n_tok,
                    ScoreVariant(sweep_name, base="sum", temperature=float(m_len)), triplets,
                )  # fmt: skip
            b = frames["mean_softmax"]
            d_t = _max_abs(a[cols_e].to_numpy(), b[cols_e].to_numpy())
            add(f"{sweep_name}_equals_mean_softmax_expectations", d_t, TOL_IDENTITY,
                d_t < TOL_IDENTITY,
                "格子にある" if sweep_name in frames else "格子に無いので追加計算")  # fmt: skip
        # mean と sum の最頻値は常に同じ（全候補が同長のとき argmax は変わらない）
        am_mean = np.argmax(sum_ll / np.where(n_tok > 0, n_tok, 1), axis=-1)
        am_sum = np.argmax(sum_ll, axis=-1)
        add("argmax_mean_equals_argmax_sum", float(np.sum(am_mean != am_sum)), 0.0,
            np.array_equal(am_mean, am_sum), "number of differing (stimulus, task)")  # fmt: skip
        # 既存 G1 の期待値・最頻値・p555 との一致
        cols_e = [c for c in behavioral_score_columns() if c.endswith(("_ev", "_ea", "_ed"))]
        d_e = _max_abs(frames["mean_softmax"][cols_e].to_numpy(), g1_df[cols_e].to_numpy())
        add("mean_softmax_expectations_equal_g1_stored", d_e, TOL_STORED_E, d_e < TOL_STORED_E,
            "G1 保存 CSV の E 列との最大差（summed LL は float32 保存）")  # fmt: skip
        cols_p = [c for c in behavioral_score_columns() if c.endswith("_p555")]
        d_p = _max_abs(frames["mean_softmax"][cols_p].to_numpy(), g1_df[cols_p].to_numpy())
        add("mean_softmax_p555_equal_g1_stored", d_p, TOL_STORED_E, d_p < TOL_STORED_E)
        cols_g = [c for c in behavioral_score_columns() if c.endswith(("_gv", "_ga", "_gd"))]
        n_g = int(np.sum(frames["mean_softmax"][cols_g].to_numpy() != g1_df[cols_g].to_numpy()))
        mode_cls = classify_mode_mismatches(sum_ll, n_tok, g1_df, frames["mean_softmax"], triplets)
        # value は元の不一致数のまま。合否は説明不能な不一致が 0 件かどうか（基準は緩めない）
        add("mean_softmax_modes_equal_g1_stored", float(n_g), 0.0,
            mode_cls["n_unexplained"] == 0,
            f"元の不一致 {n_g} 件（float32 同点で説明可能 {mode_cls['n_explained_by_float32_tie']}"
            f" / 説明不能 {mode_cls['n_unexplained']}）。同点は丸めによる説明と整合的という分類で、"
            "保存前の真の順位の証明ではない")  # fmt: skip
        # 結合の再現: 再計算 mean_softmax と G1 保存 CSV
        rec = coupling_df[coupling_df["variant"] == "mean_softmax"].reset_index(drop=True)
        sto = coupling_df[coupling_df["variant"] == "g1_stored_csv"].reset_index(drop=True)
        dd = compare_coupling(rec, sto)
        add("delta_coupling_r_equals_g1_stored", float(dd["diff_r_RS"].abs().max()), TOL_COUPLING_R,
            dd["diff_r_RS"].abs().max() < TOL_COUPLING_R)  # fmt: skip
        ci_diff = float(dd[["diff_r_RS_ci_low", "diff_r_RS_ci_high"]].abs().to_numpy().max())
        add(
            "delta_coupling_ci_equals_g1_stored",
            ci_diff,
            TOL_COUPLING_CI,
            ci_diff < TOL_COUPLING_CI,
        )
        wd = float(dd[["diff_r_WR", "diff_r_WS", "diff_partial_RS_given_W"]].abs().to_numpy().max())
        add("writer_control_equals_g1_stored", wd, TOL_COUPLING_R, wd < TOL_COUPLING_R)
        # 公表値との照合は G1 とは別（主解析 CSV と公表表: 同じ関数・seed）
        pub_rows = published[
            (published["model"] == tag) & (published["correlation_type"] == "delta_coupling")
        ].set_index("dimension")
        prim_rows = coupling_df[coupling_df["variant"] == "primary_raw_csv"].set_index("axis")
        pub_r = float(max(abs(prim_rows.loc[ax, "r_RS"] - pub_rows.loc[ax, "r"]) for ax, _ in AXES))
        pub_ci = float(
            max(
                max(
                    abs(prim_rows.loc[ax, "r_RS_ci_low"] - pub_rows.loc[ax, "ci_low"]),
                    abs(prim_rows.loc[ax, "r_RS_ci_high"] - pub_rows.loc[ax, "ci_high"]),
                )
                for ax, _ in AXES
            )
        )
        add(
            "primary_raw_csv_delta_coupling_equals_published_r",
            pub_r,
            TOL_COUPLING_R,
            pub_r < TOL_COUPLING_R,
        )
        add(
            "primary_raw_csv_delta_coupling_equals_published_ci",
            pub_ci,
            TOL_COUPLING_CI,
            pub_ci < TOL_COUPLING_CI,
        )
        add("mode_mismatch_unexplained", float(mode_cls["n_unexplained"]), 0.0,
            mode_cls["n_unexplained"] == 0,
            "G1 保存 mode と再構成 mode の不一致のうち float32 同点で説明できない数")  # fmt: skip
        for c in checks:
            c["informational"] = False
        checks.append(
            {
                "check": "mode_mismatch_explained_by_float32_tie",
                "value": float(mode_cls["n_explained_by_float32_tie"]),
                "tolerance": None,
                "passed": True,
                "note": "丸めによる説明と整合的な同点セル数（保存前の真の順位の証明ではない。"
                "元の不一致数は mean_softmax_modes_equal_g1_stored の value）",
                "informational": True,
            }
        )
        repro_path = g1_dir / "reproducibility_vs_primary.csv"
        repro_df = None
        if repro_path.is_file():
            run.register_input(repro_path)
            repro_df = pd.read_csv(repro_path)
        checks += reproducibility_checks(
            g1_info,
            repro_df,
            dry_run_input=dry_run_input,
            require_environment=not args.allow_missing_environment,
        )
        verification = pd.DataFrame(checks)
        hard = verification[~verification["informational"]]

        # ---- 環境差とスコア方式の効果の切り分け ----
        prim_c = coupling_df[coupling_df["variant"] == "primary_raw_csv"].reset_index(drop=True)
        env = compare_coupling(sto, prim_c)  # 同じ mean-softmax、環境（実行 run）だけが違う
        score_eff = {}
        for name in [v.name for v in variants if v.name != "mean_softmax"]:
            cur = coupling_df[coupling_df["variant"] == name].reset_index(drop=True)
            score_eff[name] = {
                ax: float(x) for ax, x in zip(cur["axis"], cur["r_RS"] - rec["r_RS"], strict=True)
            }
        sep = {
            "environment_effect": {
                "definition": "G1 保存 CSV（iag-02）− 主解析 CSV。同じ mean-softmax、環境のみ違う",
                "max_abs_diff_r_RS": float(env["diff_r_RS"].abs().max()),
                "max_abs_diff_partial_RS_given_W": float(
                    env["diff_partial_RS_given_W"].abs().max()
                ),
                "max_abs_diff_ci_bound": float(
                    env[["diff_r_RS_ci_low", "diff_r_RS_ci_high"]].abs().to_numpy().max()
                ),
            },
            "scoring_effect": {
                "definition": "各スコア変換 − 再計算 mean_softmax。同じ summed LL、変換のみ差",
                "r_RS_diff_by_variant_and_axis": score_eff,
                "max_abs_diff_r_RS_excluding_argmax": float(
                    max(abs(x) for k, v in score_eff.items() if k != "mode" for x in v.values())
                ),
                "max_abs_diff_r_RS_argmax": float(max(abs(x) for x in score_eff["mode"].values())),
            },
        }

        run.write_csv("variant_summary.csv", pd.DataFrame(summaries))
        run.write_csv("variant_expectations.csv", pd.concat(expectations, ignore_index=True))
        run.write_csv("coupling.csv", coupling_df)
        run.write_csv("verification.csv", verification)
        sign_df = sign_significance_table(coupling_df, prim_mode_df)
        run.write_csv("sign_significance.csv", sign_df)
        run.write_csv("coupling_primary_mode.csv", prim_mode_df)
        run.write_csv(
            "mode_mismatch_cells.csv", pd.DataFrame(mode_cls["cells"], columns=MODE_CELL_COLS)
        )
        all_passed = bool(hard["passed"].all())
        sign_summary = summarize_sign_table(sign_df)
        sign_summary_note = (
            "有意 = 95% CI が 0 を含まない（保存済み CI の読み取り。新しい検定ではない）。"
            "NaN・無限の値や CI は評価不能（NA）とし、符号逆転・消失・出現に数えない。"
            "score_sensitivity は同一 run の mean_softmax との比較、primary_reproducibility は"
            "同じ読み出し方式同士の run 間比較（mode は主解析の最頻値基準）。"
        )
        run.write_json(
            "summary.json",
            {
                "kind": "g1a_behavioral_postprocess",
                "model_tag": tag,
                "all_checks_passed": all_passed,
                "failed_checks": hard.loc[~hard["passed"], "check"].tolist(),
                "dry_run_input": dry_run_input,
                "g1_run": str(resolve(args.g1_run).relative_to(PROJECT_ROOT)),
                "g1_model_info": {
                    k: g1_info.get(k)
                    for k in (
                        "tag",
                        "model_id",
                        "model_revision",
                        "is_instruct",
                        "actual_dtype",
                        "n_stimuli",
                        "device",
                        "elapsed_sec",
                        "n_tokens_source",
                        "n_candidate_tokens_min",
                        "n_candidate_tokens_max",
                        "primary_manifest_consistency",
                    )
                },  # fmt: skip
                "sign_and_significance": {**sign_summary, "note": sign_summary_note},
                "mode_mismatch_vs_g1_stored": {
                    "n_total_original": mode_cls["n_total"],
                    "n_explained_by_float32_tie": mode_cls["n_explained_by_float32_tie"],
                    "n_unexplained": mode_cls["n_unexplained"],
                    "note": "同点の分類は丸めによる説明と整合的という意味で、"
                    "保存前の真の順位を証明するものではない",
                },
                "separation_environment_vs_scoring": sep,
                "identity": ident,
                "method": {
                    "status": "事後的な感度分析（主解析を置き換えない）",
                    "inputs": {
                        "raw_scores": str(npz_path.relative_to(PROJECT_ROOT)),
                        "g1_csv": str(csv_path.relative_to(PROJECT_ROOT)),
                        "primary_raw_csv": str(primary_csv.relative_to(PROJECT_ROOT)),
                        "published_coupling": PUBLISHED_COUPLING,
                    },
                    "variants": [
                        {
                            "name": v.name,
                            "base": v.base,
                            "temperature": v.temperature,
                            "mode": v.mode,
                            "role": v.role,
                        }
                        for v in variants
                    ],  # fmt: skip
                    "pairing": "pair_clinical_neutral（pair_id で 1:1、192 ペア。R2 と同じ関数）",
                    "delta": "ΔX = X(clinical) − X(neutral)、方向揃えなし",
                    "bootstrap": {
                        "seed": seed,
                        "n": n_boot,
                        "ci_level": ci_level,
                        "delta_coupling": "R2 と同じ compute_correlation_bootstrap_ci",
                        "partial": "bootstrap_corr_ci + stable_rng(seed, 'g1_post', 軸, キー)",
                        "partial_emotion": "target_emotion 層別の再抽出",
                        "partial_writer": "ΔW（切片込み）を再抽出ごとに引き直す",
                    },
                    "mode_basis": "mode は g 列（最頻値）、それ以外は E 列（期待値）で結合を計算",
                    "ties": "argmax の同点は先頭（np.argmax）",
                    "code": [
                        "scripts/rebuttal/g1_postprocess_behavioral.py",
                        "scripts/rebuttal/g1_common.py",
                        "scripts/rebuttal/r2_behavioral_coupling.py（ペア定義・乱数）",
                        "src/affective_empathy_eval/scoring_variants.py",
                        "src/affective_empathy_eval/reanalysis.py",
                    ],
                },
            },
        )
        manifest = run.finish()

    print(f"[G1 post] 出力: {run.out_dir}")
    print(f"[G1 post] manifest: {manifest}")
    print(verification.to_string(index=False))
    for kind, ss in sign_summary.items():
        print(
            f"[G1 post] {kind}: 符号の逆転 {len(ss['sign_reversed'])} 件 / "
            f"有意性の消失 {len(ss['lost_significance'])} 件 / "
            f"有意性の出現 {len(ss['gained_significance'])} 件 / "
            f"評価不能（NA）{ss['n_not_evaluable']} 件"
            f"（評価可能 {ss['n_evaluable']}/{ss['n_rows']}）"
        )
    print(f"[G1 post] 全検証: {'合格' if all_passed else '不合格'}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
