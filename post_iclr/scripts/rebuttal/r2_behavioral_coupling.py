#!/usr/bin/env python3
"""R2: 行動的 Reader–Self 結合（RQ4 delta coupling）の再解析。

論文 App. D.11 の定義: ΔR_i = R(clinical_i) − R(neutral_i)（pair_id で対応）、
r_Δ = Pearson(ΔR, ΔS)、方向揃えなし、192 ペア、ペアブートストラップ。

この再解析で行うこと（すべて既存の raw CSV を読むだけの追加解析）:
1. r_Δ の再現と公表値（behavioral_aipsy_coupling_rq4.csv）との照合
2. 感情カテゴリー（target_emotion）を統制した偏相関、層別ブートストラップ CI、群内置換 p
3. 感情 + domain_label、感情×domain（48 セル）を統制した偏相関
4. 感情別の r（各 n=24）
5. 課題特異性: r(ΔW,ΔR), r(ΔW,ΔS)、ΔW（+感情）を統制した R–S 偏相関
6. 非感情 null: neutral のみ、complex_neutral のみでの r(R,S)（生スコア）
7. ペア入替 null（全体での入替と、感情内での入替）
8. 強度レベル内（triplet_id で対応）: Moderate−Neutral、Clinical−Moderate
9. Δ の大きさ: SD(ΔR), SD(ΔS) と感情カテゴリーが説明する分散 η²

BH-FDR は、解析ごとに V/A の 16 検定（8 モデル × 2 軸）を 1 族として付ける。
D は参考値として出し、FDR 族には入れない（q は空欄）。

入力は読むだけで、出力は results/rebuttal/r2_behavioral_coupling/<run_id>/ に新規作成する。
"""

from __future__ import annotations

import argparse
import json
import zlib
from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy import stats

from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    ReanalysisRun,
    bootstrap_corr_ci,
    dummy_matrix,
    load_config,
    partial_corr,
    pearson,
    shuffled_pair_null,
    within_group_permutation_p,
)
from affective_empathy_eval.statistics import (
    apply_benjamini_hochberg,
    compute_correlation_bootstrap_ci,
)

AXES = (("V", "v"), ("A", "a"), ("D", "d"))
FDR_AXES = ("V", "A")
LONG_COLUMNS = [
    "model",
    "axis",
    "analysis",
    "estimate",
    "ci_low",
    "ci_high",
    "p",
    "q",
    "n",
    "p_method",
    "ci_method",
]


# ---------------------------------------------------------------------------
# 純関数
# ---------------------------------------------------------------------------


def stable_rng(seed: int, *keys: str) -> np.random.Generator:
    """seed と文字列キーから決まる独立な乱数列（解析の実行順に依存しない）。"""
    return np.random.default_rng([int(seed), *(zlib.crc32(k.encode("utf-8")) for k in keys)])


def pair_clinical_neutral(df: pd.DataFrame) -> pd.DataFrame:
    """clinical と neutral を pair_id で 1:1 に対応させる。"""
    clin = df[df["split"] == "clinical"]
    neu = df[df["split"] == "neutral"]
    if clin["pair_id"].duplicated().any() or neu["pair_id"].duplicated().any():
        raise ValueError("pair_id が split 内で重複しています")
    merged = clin.merge(neu, on="pair_id", suffixes=("_clin", "_neut"), validate="one_to_one")
    return merged.reset_index(drop=True)


def triplet_frame(df: pd.DataFrame) -> pd.DataFrame:
    """clinical / moderate / neutral を triplet_id で対応させる（triplet_id のある行だけ）。"""
    parts = {}
    for split, suf in (("clinical", "clin"), ("moderate", "mod"), ("neutral", "neut")):
        sub = df[(df["split"] == split) & df["triplet_id"].notna()]
        if sub["triplet_id"].duplicated().any():
            raise ValueError(f"triplet_id が {split} 内で重複しています")
        parts[suf] = sub.set_index("triplet_id").add_suffix(f"_{suf}")
    out = parts["clin"].join(parts["mod"], how="inner").join(parts["neut"], how="inner")
    return out.reset_index()


def eta_squared(y: np.ndarray, groups: np.ndarray) -> float:
    """群（カテゴリー）が説明する分散の割合 SS_between / SS_total。"""
    y = np.asarray(y, float)
    groups = np.asarray(groups)
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    if ss_tot == 0:
        return float("nan")
    ss_b = 0.0
    for g in pd.unique(groups):
        yg = y[groups == g]
        ss_b += len(yg) * (yg.mean() - y.mean()) ** 2
    return float(ss_b / ss_tot)


def within_group_shuffled_pair_null(
    clin_r: np.ndarray,
    neu_r: np.ndarray,
    clin_s: np.ndarray,
    neu_s: np.ndarray,
    groups: np.ndarray,
    n_shuffle: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """shuffled_pair_null の群内版: Neutral の相手を同じ感情カテゴリー内でだけ入れ替える。

    Reader と Self に同じ置換を使う点は shuffled_pair_null と同じ。
    """
    clin_r, neu_r = np.asarray(clin_r, float), np.asarray(neu_r, float)
    clin_s, neu_s = np.asarray(clin_s, float), np.asarray(neu_s, float)
    groups = np.asarray(groups)
    idx_by_group = [np.flatnonzero(groups == g) for g in pd.unique(groups)]
    out = np.empty(n_shuffle)
    for k in range(n_shuffle):
        perm = np.arange(len(clin_r))
        for idx in idx_by_group:
            perm[idx] = rng.permutation(idx)
        out[k] = pearson(clin_r - neu_r[perm], clin_s - neu_s[perm])
    return out


def null_upper_p(null: np.ndarray, observed: float) -> float:
    """片側 p = (#{null ≥ observed} + 1) / (n + 1)。"""
    null = np.asarray(null, float)
    null = null[np.isfinite(null)]
    if null.size == 0 or not np.isfinite(observed):
        return float("nan")
    return float((np.sum(null >= observed) + 1) / (null.size + 1))


def pearson_p(x: np.ndarray, y: np.ndarray) -> float:
    if not np.isfinite(pearson(x, y)):
        return float("nan")
    return float(stats.pearsonr(x, y)[1])


def add_fdr(df: pd.DataFrame, fdr_axes: tuple[str, ...] = FDR_AXES) -> pd.DataFrame:
    """analysis ごとに、fdr_axes の行で p が有限のものを 1 族として BH-FDR の q を付ける。"""
    df = df.copy()
    df["q"] = np.nan
    for _, sub in df.groupby("analysis"):
        mask = sub["axis"].isin(fdr_axes) & np.isfinite(sub["p"].astype(float))
        if mask.sum() == 0:
            continue
        idx = sub.index[mask]
        df.loc[idx, "q"] = apply_benjamini_hochberg(df.loc[idx, "p"].astype(float).values)
    return df


# ---------------------------------------------------------------------------
# 解析本体
# ---------------------------------------------------------------------------


def _row(model, axis, analysis, estimate, ci=(np.nan, np.nan), p=np.nan, n=np.nan, **kw):
    return {
        "model": model,
        "axis": axis,
        "analysis": analysis,
        "estimate": float(estimate),
        "ci_low": float(ci[0]),
        "ci_high": float(ci[1]),
        "p": float(p),
        "q": np.nan,
        "n": n,
        "p_method": kw.get("p_method", ""),
        "ci_method": kw.get("ci_method", ""),
    }


def analyze_model(
    model: str,
    df: pd.DataFrame,
    cfg: dict,
    published: pd.DataFrame,
) -> tuple[list[dict], list[dict], list[dict], dict]:
    seed = int(cfg["seed"])
    n_boot = int(cfg["bootstrap_n"])
    ci_level = float(cfg["ci_level"])
    r2 = cfg["r2_behavioral_coupling"]
    n_shuffle = int(r2["n_shuffle"])
    n_perm = int(r2["n_within_category_permutation"])

    m = pair_clinical_neutral(df)
    checks = {
        "n_pairs": len(m),
        "target_emotion_matches_within_pair": bool(
            (m["target_emotion_clin"] == m["target_emotion_neut"]).all()
        ),
        "emotion_matches_within_pair": bool((m["emotion_clin"] == m["emotion_neut"]).all()),
        "clinical_emotion_equals_target_emotion": bool(
            (m["emotion_clin"] == m["target_emotion_clin"]).all()
        ),
        "domain_matches_within_pair": bool((m["domain_clin"] == m["domain_neut"]).all()),
        "domain_label_matches_within_pair": bool(
            (m["domain_label_clin"] == m["domain_label_neut"]).all()
        ),
    }
    if not checks["target_emotion_matches_within_pair"]:
        raise ValueError(f"{model}: target_emotion がペア内で一致しません")
    emo = m["target_emotion_clin"].astype(str).values
    dom_label = m["domain_label_clin"].astype(str).values
    cell = (m["target_emotion_clin"].astype(str) + "|" + m["domain_clin"].astype(str)).values
    checks["n_emotions"] = int(pd.Series(emo).nunique())
    checks["n_domain_labels_clinical"] = int(pd.Series(dom_label).nunique())
    checks["n_cells_emotion_x_domain"] = int(pd.Series(cell).nunique())
    checks["cell_sizes"] = sorted(set(pd.Series(cell).value_counts().tolist()))

    rows: list[dict] = []
    emo_rows: list[dict] = []
    repro: list[dict] = []
    n = len(m)

    def boot(x, y, key, strata=None, design_fn: Callable | None = None):
        return bootstrap_corr_ci(
            x,
            y,
            n_boot,
            stable_rng(seed, model, key, "boot"),
            strata=strata,
            design_fn=design_fn,
            ci_level=ci_level,
        )

    for axis, d in AXES:
        d_r = (m[f"r_e{d}_clin"] - m[f"r_e{d}_neut"]).values
        d_s = (m[f"s_e{d}_clin"] - m[f"s_e{d}_neut"]).values
        d_w = (m[f"w_e{d}_clin"] - m[f"w_e{d}_neut"]).values

        # 1. 再現（論文と同じ関数・seed）
        r_d = pearson(d_r, d_s)
        _, lo, hi = compute_correlation_bootstrap_ci(
            d_r, d_s, method="pearson", n_boot=n_boot, ci_level=ci_level, seed=seed
        )
        rows.append(
            _row(model, axis, "delta_coupling", r_d, (lo, hi), pearson_p(d_r, d_s), n,
                 p_method="pearson_t", ci_method="pair_bootstrap_percentile_as_published")
        )  # fmt: skip
        pub = published[
            (published["model"] == model)
            & (published["dimension"] == axis)
            & (published["correlation_type"] == "delta_coupling")
        ]
        if len(pub) == 1:
            pub = pub.iloc[0]
            repro.append(
                {
                    "model": model,
                    "axis": axis,
                    "r_recomputed": r_d,
                    "r_published": float(pub["r"]),
                    "abs_diff_r": abs(r_d - float(pub["r"])),
                    "ci_low_recomputed": lo,
                    "ci_low_published": float(pub["ci_low"]),
                    "ci_high_recomputed": hi,
                    "ci_high_published": float(pub["ci_high"]),
                    "abs_diff_ci_max": max(
                        abs(lo - float(pub["ci_low"])), abs(hi - float(pub["ci_high"]))
                    ),
                    "n_published": int(pub["n_pairs"]),
                    "n_recomputed": n,
                }
            )
        else:
            repro.append({"model": model, "axis": axis, "error": f"公表行が {len(pub)} 件"})

        # 2. 感情統制
        des_e = dummy_matrix(emo)
        pc = partial_corr(d_r, d_s, des_e)
        ci = boot(d_r, d_s, f"{axis}/emo", strata=emo, design_fn=lambda i: dummy_matrix(emo[i]))
        p = within_group_permutation_p(
            d_r, d_s, emo, des_e, n_perm, stable_rng(seed, model, axis, "perm_emo")
        )
        rows.append(
            _row(model, axis, "partial_emotion", pc, ci, p, n,
                 p_method=f"within_emotion_permutation_one_sided_n{n_perm}",
                 ci_method="emotion_stratified_pair_bootstrap")
        )  # fmt: skip

        # 3a. 感情 + domain_label（加法モデル）
        des_ed = dummy_matrix(emo, dom_label)
        pc = partial_corr(d_r, d_s, des_ed)
        ci = boot(
            d_r, d_s, f"{axis}/emo_dom", strata=emo,
            design_fn=lambda i: dummy_matrix(emo[i], dom_label[i]),
        )  # fmt: skip
        p = within_group_permutation_p(
            d_r, d_s, cell, des_ed, n_perm, stable_rng(seed, model, axis, "perm_emo_dom")
        )
        rows.append(
            _row(model, axis, "partial_emotion_plus_domain_label", pc, ci, p, n,
                 p_method=f"within_cell_permutation_one_sided_n{n_perm}",
                 ci_method="emotion_stratified_pair_bootstrap")
        )  # fmt: skip

        # 3b. 感情×domain の 48 セル
        des_c = dummy_matrix(cell)
        pc = partial_corr(d_r, d_s, des_c)
        ci = boot(d_r, d_s, f"{axis}/cell", strata=cell, design_fn=lambda i: dummy_matrix(cell[i]))
        p = within_group_permutation_p(
            d_r, d_s, cell, des_c, n_perm, stable_rng(seed, model, axis, "perm_cell")
        )
        rows.append(
            _row(model, axis, "partial_emotion_x_domain_cells", pc, ci, p, n,
                 p_method=f"within_cell_permutation_one_sided_n{n_perm}",
                 ci_method="cell_stratified_pair_bootstrap")
        )  # fmt: skip

        # 4. 感情別
        for e in sorted(pd.unique(emo)):
            idx = np.flatnonzero(emo == e)
            r_e = pearson(d_r[idx], d_s[idx])
            ci = boot(d_r[idx], d_s[idx], f"{axis}/per_emotion/{e}")
            emo_rows.append(
                {
                    "model": model,
                    "axis": axis,
                    "emotion": e,
                    "r": r_e,
                    "ci_low": ci[0],
                    "ci_high": ci[1],
                    "p": pearson_p(d_r[idx], d_s[idx]),
                    "q": np.nan,
                    "n": len(idx),
                    "sd_delta_reader": float(np.std(d_r[idx], ddof=1)),
                    "sd_delta_self": float(np.std(d_s[idx], ddof=1)),
                }
            )

        # 5. 課題特異性
        for name, x, y in (("r_dW_dR", d_w, d_r), ("r_dW_dS", d_w, d_s)):
            rows.append(
                _row(model, axis, name, pearson(x, y), boot(x, y, f"{axis}/{name}"),
                     pearson_p(x, y), n, p_method="pearson_t", ci_method="pair_bootstrap")
            )  # fmt: skip
        des_w = np.column_stack([np.ones(n), d_w])
        rows.append(
            _row(model, axis, "partial_dW", partial_corr(d_r, d_s, des_w),
                 boot(d_r, d_s, f"{axis}/pw", design_fn=lambda i: np.column_stack(
                     [np.ones(len(i)), d_w[i]])), n=n, ci_method="pair_bootstrap")
        )  # fmt: skip
        des_we = np.column_stack([des_e, d_w])
        pc = partial_corr(d_r, d_s, des_we)
        ci = boot(
            d_r, d_s, f"{axis}/pwe", strata=emo,
            design_fn=lambda i: np.column_stack([dummy_matrix(emo[i]), d_w[i]]),
        )  # fmt: skip
        p = within_group_permutation_p(
            d_r, d_s, emo, des_we, n_perm, stable_rng(seed, model, axis, "perm_dW_emo")
        )
        rows.append(
            _row(model, axis, "partial_dW_plus_emotion", pc, ci, p, n,
                 p_method=f"within_emotion_permutation_one_sided_n{n_perm}",
                 ci_method="emotion_stratified_pair_bootstrap")
        )  # fmt: skip

        # 6. 非感情 null（生スコア）
        for split in ("neutral", "complex_neutral"):
            sub = df[df["split"] == split]
            x, y = sub[f"r_e{d}"].values, sub[f"s_e{d}"].values
            rows.append(
                _row(model, axis, f"raw_coupling_{split}_only", pearson(x, y),
                     boot(x, y, f"{axis}/raw_{split}"), pearson_p(x, y), len(sub),
                     p_method="pearson_t", ci_method="item_bootstrap")
            )  # fmt: skip

        # 7. ペア入替 null
        cr, nr = m[f"r_e{d}_clin"].values, m[f"r_e{d}_neut"].values
        cs, ns = m[f"s_e{d}_clin"].values, m[f"s_e{d}_neut"].values
        for label, null in (
            (
                "shuffle_null",
                shuffled_pair_null(cr, nr, cs, ns, n_shuffle, stable_rng(seed, model, axis, "sh")),
            ),
            (
                "shuffle_null_within_emotion",
                within_group_shuffled_pair_null(
                    cr, nr, cs, ns, emo, n_shuffle, stable_rng(seed, model, axis, "shw")
                ),
            ),
        ):
            fin = null[np.isfinite(null)]
            a = (1 - ci_level) / 2
            rows.append(
                _row(model, axis, f"{label}_mean", fin.mean(),
                     (np.quantile(fin, a), np.quantile(fin, 1 - a)), n=len(fin),
                     ci_method="null_distribution_central_interval")
            )  # fmt: skip
            rows.append(
                _row(model, axis, f"matched_minus_{label}_mean", r_d - fin.mean(),
                     p=null_upper_p(fin, r_d), n=n,
                     p_method=f"one_sided_null_ge_matched_plus1_n{len(fin)}")
            )  # fmt: skip

        # 9. Δ の大きさ
        for name, x in (("reader", d_r), ("self", d_s)):
            rows.append(_row(model, axis, f"sd_delta_{name}", np.std(x, ddof=1), n=n))
            rows.append(_row(model, axis, f"eta2_emotion_delta_{name}", eta_squared(x, emo), n=n))
            rows.append(_row(model, axis, f"eta2_cell_delta_{name}", eta_squared(x, cell), n=n))

    # 8. 強度レベル内
    t = triplet_frame(df)
    t_emo = t["target_emotion_clin"].astype(str).values
    if (
        not (t["target_emotion_clin"] == t["target_emotion_mod"]).all()
        or not (t["target_emotion_clin"] == t["target_emotion_neut"]).all()
    ):
        raise ValueError(f"{model}: triplet 内で target_emotion が一致しません")
    checks["n_triplets"] = len(t)
    for axis, d in AXES:
        for step, hi_s, lo_s in (
            ("moderate_minus_neutral", "mod", "neut"),
            ("clinical_minus_moderate", "clin", "mod"),
        ):
            d_r = (t[f"r_e{d}_{hi_s}"] - t[f"r_e{d}_{lo_s}"]).values
            d_s = (t[f"s_e{d}_{hi_s}"] - t[f"s_e{d}_{lo_s}"]).values
            nt = len(t)
            rows.append(
                _row(model, axis, f"triplet_{step}", pearson(d_r, d_s),
                     boot(d_r, d_s, f"{axis}/tri/{step}"), pearson_p(d_r, d_s), nt,
                     p_method="pearson_t", ci_method="triplet_bootstrap")
            )  # fmt: skip
            des = dummy_matrix(t_emo)
            ci = boot(
                d_r, d_s, f"{axis}/tri_e/{step}", strata=t_emo,
                design_fn=lambda i, te=t_emo: dummy_matrix(te[i]),
            )  # fmt: skip
            p = within_group_permutation_p(
                d_r, d_s, t_emo, des, n_perm, stable_rng(seed, model, axis, "perm_tri", step)
            )
            rows.append(
                _row(model, axis, f"triplet_{step}_partial_emotion", partial_corr(d_r, d_s, des),
                     ci, p, nt, p_method=f"within_emotion_permutation_one_sided_n{n_perm}",
                     ci_method="emotion_stratified_triplet_bootstrap")
            )  # fmt: skip
    return rows, emo_rows, repro, checks


def _range_summary(long: pd.DataFrame) -> dict:
    out: dict = {}
    for (analysis, axis), sub in long.groupby(["analysis", "axis"]):
        est = sub["estimate"].astype(float)
        entry = {
            "min": float(est.min()),
            "max": float(est.max()),
            "median": float(est.median()),
            "n_models": int(sub["model"].nunique()),
        }
        if sub["q"].notna().any():
            entry["n_q_lt_0_05"] = int((sub["q"] < 0.05).sum())
        if sub["ci_low"].notna().any():
            entry["n_ci_low_gt_0"] = int((sub["ci_low"] > 0).sum())
            entry["min_ci_low"] = float(sub["ci_low"].min())
        out.setdefault(analysis, {})[axis] = entry
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument(
        "--output-root",
        default=None,
        help="開発用の出力先（既定は設定の output_root）。確定 run では指定しない。",
    )
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    root = args.output_root or cfg["output_root"]
    with ReanalysisRun.start("r2_behavioral_coupling", args.config, cfg_hash, root) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    run.register_input(args.config)
    r2 = cfg["r2_behavioral_coupling"]
    published = pd.read_csv(run.register_input(r2["published_summary"]))

    rows, emo_rows, repro, checks = [], [], [], {}
    for model in cfg["models"]:
        df = pd.read_csv(run.register_input(r2["raw_glob"].format(model=model)))
        r, e, rp, ck = analyze_model(model, df, cfg, published)
        rows += r
        emo_rows += e
        repro += rp
        checks[model] = ck
        print(f"[R2] {model} 完了")

    long = add_fdr(pd.DataFrame(rows)[LONG_COLUMNS])
    per_emo = pd.DataFrame(emo_rows)
    mask = per_emo["axis"].isin(FDR_AXES) & np.isfinite(per_emo["p"])
    per_emo.loc[mask, "q"] = apply_benjamini_hochberg(per_emo.loc[mask, "p"].values)
    repro_df = pd.DataFrame(repro)

    run.write_csv("r2_long.csv", long)
    run.write_csv("r2_per_emotion.csv", per_emo)
    run.write_csv("r2_reproduction_check.csv", repro_df)

    tol = 1e-6
    ok_r = bool((repro_df["abs_diff_r"] < tol).all()) if "abs_diff_r" in repro_df else False
    ok_ci = (
        bool((repro_df["abs_diff_ci_max"] < tol).all()) if "abs_diff_ci_max" in repro_df else False
    )
    pe = per_emo[per_emo["axis"].isin(FDR_AXES)]
    summary = {
        "reproduction": {
            "tolerance": tol,
            "all_r_match": ok_r,
            "all_ci_match": ok_ci,
            "max_abs_diff_r": float(repro_df["abs_diff_r"].max()),
            "max_abs_diff_ci": float(repro_df["abs_diff_ci_max"].max()),
        },
        "data_checks": checks,
        "grouping_used": {
            "emotion": "target_emotion（neutral 行の emotion は 'neutral' なので使えない）",
            "domain_label": "clinical 行の domain_label（neutral 側とは文言が異なる）",
            "cell": "target_emotion × domain（数値。ペア内で一致）",
        },
        "fdr": (
            "BH-FDR は analysis ごとに V/A の 16 検定（8 モデル × 2 軸）を 1 族とする。"
            "D は参考値で q を付けない。per_emotion は V/A の 128 検定を 1 族とする。"
        ),
        "permutation_note": (
            "群内置換 p は片側（観測偏相関以上の割合、+1 補正）。"
            "emotion+domain_label の加法モデルの置換はセル（emotion×domain）内で行う。"
        ),
        "ranges_across_models": _range_summary(long),
        "per_emotion_ranges": {
            ax: {
                "min_r": float(s["r"].min()),
                "max_r": float(s["r"].max()),
                "n_negative_r": int((s["r"] < 0).sum()),
                "n_ci_low_gt_0": int((s["ci_low"] > 0).sum()),
                "n_q_lt_0_05": int((s["q"] < 0.05).sum()),
                "n_tests": len(s),
            }
            for ax, s in pe.groupby("axis")
        },
    }
    run.write_json("summary.json", summary)
    manifest = run.finish()
    print(json.dumps(summary["reproduction"], ensure_ascii=False, indent=2))
    print(f"run_id: {run.run_id}")
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
