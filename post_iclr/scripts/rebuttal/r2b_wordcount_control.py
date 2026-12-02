#!/usr/bin/env python3
"""R2b: 語数交絡の感度分析（Reader–Self Δ 結合に対する語数差の調整）。CPU のみ。

R2（`r2_behavioral_coupling.py`）と同じ 192 組の clinical–neutral ペアで、
ΔWC = word_count(clinical) − word_count(neutral) を共変量に加えた偏相関を比べる。
入力は 8 モデルの Behavioral raw CSV（読むだけ）と、再現確認用の R2 の `r2_long.csv`・公表結合表。

条件（偏相関は OLS 残差の Pearson r。切片を含む）:
  C0 無調整 / C1 ΔWC / C2 ΔWC＋感情 / C3 ΔWC＋ΔW / C4 ΔWC＋感情＋ΔW
探索的な補助分析（q なし、主解析と区別）:
  E1 = C4 ＋ ΔWC の 2 乗（標準化した ΔWC）/ E2 = ΔWC を ln(語数比) に置き換えた C4

主解析は 8 モデル × V/A（16 組）。D は参考値で q を付けない。
Δr = r(C0) − 偏相関（C1〜C4）。同じ再標本の添字を全条件で共有し、再標本ごとに調整を再推定して、
Δr の対応のある percentile CI を作る。Δr ≥ 0.05 は変化の記述的な目安で、同等性や交絡の不存在を示す
基準ではない。調整後も正の相関が残ることは、語数交絡の完全な排除を意味しない。

検定と FDR（実行前に docs/decision_log.md に記録した仕様）:
  偏相関の p は両側 t 検定（df = n − 2 − 共変量数）。族は条件ごとに 1 つ（C0〜C4 の 5 族）、
  各族は 8 モデル × V/A の 16 検定、BH-FDR。D・探索的分析・記述統計・Δr は族に入れない。

出力（results/rebuttal/r2b_wordcount_control/<run_id>/、ReanalysisRun。既存ファイルは上書きしない）:
  r2b_long.csv           モデル × 軸 × 分析ごとの推定値・CI・p・q・Δr
  r2b_wide.csv           モデル × 軸の無調整・調整後の相関と Δr（C4）
  r2b_wordcount_descriptives.csv  ΔWC の分布
  verification.csv       検証（失敗が 1 つでもあれば終了コード 1）
  summary.json           範囲・件数・方法
事後的な感度分析で、主解析を置き換えない。
"""

from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import PROJECT_ROOT  # noqa: E402,F401  (sys.path にプロジェクトルートを入れる)
from r2_behavioral_coupling import pair_clinical_neutral, pearson_p, stable_rng  # noqa: E402

from affective_empathy_eval.reanalysis import (  # noqa: E402
    ReanalysisRun,
    dummy_matrix,
    load_config,
    pearson,
    resolve,
)
from affective_empathy_eval.statistics import (  # noqa: E402
    apply_benjamini_hochberg,
    compute_correlation_bootstrap_ci,
)

DEFAULT_CONFIG = "configs/rebuttal_reanalysis.yaml"
ANALYSIS = "r2b_wordcount_control"
AXES = (("V", "v"), ("A", "a"), ("D", "d"))
FDR_AXES = ("V", "A")
EXPECTED_PAIRS = 192
TOL_R2_R = 1e-9
TOL_PUBLISHED = 1e-6
DELTA_R_MARK = 0.05  # 記述的な目安（判定基準ではない）

# 条件名 -> 共変量の構成。wc=ΔWC、emo=感情ダミー、w=ΔW、wc2=標準化 ΔWC の 2 乗、lr=ln(語数比)
CONDITIONS: dict[str, tuple[str, ...]] = {
    "C0": (),
    "C1": ("wc",),
    "C2": ("wc", "emo"),
    "C3": ("wc", "w"),
    "C4": ("wc", "emo", "w"),
}
EXPLORATORY: dict[str, tuple[str, ...]] = {
    "E1_quadratic_wc": ("wc", "wc2", "emo", "w"),
    "E2_log_ratio_wc": ("lr", "emo", "w"),
}
FDR_FAMILIES = tuple(CONDITIONS)  # C0..C4 の 5 族

LONG_COLUMNS = [
    "model",
    "axis",
    "analysis",
    "covariates",
    "estimate",
    "ci_low",
    "ci_high",
    "p",
    "q",
    "n",
    "n_covariates",
    "df",
    "delta_r",
    "delta_r_ci_low",
    "delta_r_ci_high",
    "delta_r_ge_0p05_descriptive",
    "n_boot_valid",
    "role",
    "p_method",
    "ci_method",
]


# ---------------------------------------------------------------------------
# 純関数
# ---------------------------------------------------------------------------
def validate_pair_data(df: pd.DataFrame, model: str) -> pd.DataFrame:
    """ペア対応・欠損・語数列を検証し、clinical–neutral のペア表を返す。違反は ValueError。"""
    need = ["word_count", "split", "pair_id", "target_emotion"]
    for pre in "wrs":
        need += [f"{pre}_e{d}" for _, d in AXES]
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise ValueError(f"{model}: 必要な列がありません: {missing}")
    sub = df[df["split"].isin(["clinical", "neutral"])]
    if sub[need].isna().any().any():
        bad = sub[need].isna().sum()
        raise ValueError(f"{model}: 欠損があります: {bad[bad > 0].to_dict()}")
    if (sub["word_count"] <= 0).any():
        raise ValueError(f"{model}: word_count に 0 以下があります")
    m = pair_clinical_neutral(df)  # pair_id の重複・1:1 でない場合は例外
    if len(m) != EXPECTED_PAIRS:
        raise ValueError(f"{model}: ペア数が {EXPECTED_PAIRS} ではありません: {len(m)}")
    if not (m["target_emotion_clin"] == m["target_emotion_neut"]).all():
        raise ValueError(f"{model}: target_emotion がペア内で一致しません")
    return m


def build_design(
    covariates: tuple[str, ...],
    idx: np.ndarray,
    dwc: np.ndarray,
    emo: np.ndarray,
    d_w: np.ndarray,
    wc2: np.ndarray | None = None,
    log_ratio: np.ndarray | None = None,
) -> np.ndarray:
    """切片を含む計画行列。idx は再標本の添字（全標本なら arange）。感情ダミーは idx で作り直す。"""
    n = len(idx)
    cols = [np.ones(n)]
    for c in covariates:
        if c == "wc":
            cols.append(dwc[idx])
        elif c == "wc2":
            if wc2 is None:
                raise ValueError("wc2 が指定されていません")
            cols.append(wc2[idx])
        elif c == "lr":
            if log_ratio is None:
                raise ValueError("log_ratio が指定されていません")
            cols.append(log_ratio[idx])
        elif c == "w":
            cols.append(d_w[idx])
        elif c == "emo":
            cols.extend(list(dummy_matrix(emo[idx])[:, 1:].T))
        else:
            raise ValueError(f"未知の共変量: {c}")
    return np.column_stack(cols)


def partial_corr_stacked(x: np.ndarray, y: np.ndarray, design: np.ndarray) -> float:
    """design に回帰した x・y の残差同士の Pearson r（design は切片を含む）。"""
    yy = np.column_stack([np.asarray(x, float), np.asarray(y, float)])
    beta, *_ = np.linalg.lstsq(design, yy, rcond=None)
    res = yy - design @ beta
    return pearson(res[:, 0], res[:, 1])


def partial_corr_p(r: float, n: int, k: int) -> tuple[float, int]:
    """偏相関 r（共変量 k 個）の両側 t 検定の p と自由度。"""
    df = n - 2 - k
    if df <= 0 or not np.isfinite(r) or abs(r) >= 1:
        return float("nan"), df
    t = r * np.sqrt(df / (1.0 - r * r))
    return float(2 * stats.t.sf(abs(t), df)), df


def design_rank_ok(design: np.ndarray) -> bool:
    return bool(np.linalg.matrix_rank(design) == design.shape[1])


def percentile_ci(values: np.ndarray, ci_level: float) -> tuple[float, float, int]:
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return float("nan"), float("nan"), 0
    a = (1.0 - ci_level) / 2.0
    return float(np.quantile(v, a)), float(np.quantile(v, 1.0 - a)), int(v.size)


def eta_squared(y: np.ndarray, groups: np.ndarray) -> float:
    y = np.asarray(y, float)
    total = float(np.sum((y - y.mean()) ** 2))
    if total == 0:
        return float("nan")
    between = 0.0
    for g in pd.unique(groups):
        yg = y[np.asarray(groups) == g]
        between += len(yg) * (yg.mean() - y.mean()) ** 2
    return float(between / total)


def assign_fdr(df: pd.DataFrame, families: tuple[str, ...] = FDR_FAMILIES) -> pd.DataFrame:
    """条件（analysis）ごとに、V/A の行（p が有限）を 1 族として BH-FDR の q を付ける。

    families 以外の analysis（探索的分析・記述統計）と D 軸には q を付けない。
    """
    out = df.copy()
    out["q"] = np.nan
    for fam in families:
        mask = (out["analysis"] == fam) & out["axis"].isin(FDR_AXES) & np.isfinite(out["p"])
        if mask.sum() == 0:
            continue
        out.loc[mask, "q"] = apply_benjamini_hochberg(out.loc[mask, "p"].astype(float).values)
    return out


def _row(model, axis, analysis, covs, est, ci, p, n, k, df, role, p_method, ci_method, **kw):
    return {
        "model": model,
        "axis": axis,
        "analysis": analysis,
        "covariates": "+".join(covs) if covs else "none",
        "estimate": float(est),
        "ci_low": float(ci[0]),
        "ci_high": float(ci[1]),
        "p": float(p),
        "q": np.nan,
        "n": int(n),
        "n_covariates": int(k),
        "df": df,
        "delta_r": kw.get("delta_r", np.nan),
        "delta_r_ci_low": kw.get("delta_r_ci_low", np.nan),
        "delta_r_ci_high": kw.get("delta_r_ci_high", np.nan),
        "delta_r_ge_0p05_descriptive": kw.get("delta_r_ge", None),
        "n_boot_valid": kw.get("n_boot_valid", 0),
        "role": role,
        "p_method": p_method,
        "ci_method": ci_method,
    }


def analyze_model(
    model: str,
    df: pd.DataFrame,
    seed: int,
    n_boot: int,
    ci_level: float,
    published: pd.DataFrame | None = None,
    r2_long: pd.DataFrame | None = None,
) -> tuple[list[dict], dict, list[dict]]:
    """1 モデルの全分析。(行, ΔWC の記述統計, 検証行) を返す。"""
    m = validate_pair_data(df, model)
    n = len(m)
    emo = m["target_emotion_clin"].astype(str).to_numpy()
    wc_clin = m["word_count_clin"].to_numpy(dtype=float)
    wc_neut = m["word_count_neut"].to_numpy(dtype=float)
    dwc = wc_clin - wc_neut
    checks: list[dict] = []
    ok_sd = bool(np.std(dwc) > 0)
    checks.append(_chk(f"{model}/delta_wc_not_constant", float(np.std(dwc)), None, ok_sd))
    if not ok_sd:
        raise ValueError(f"{model}: ΔWC が定数です")
    log_ratio = np.log(wc_clin / wc_neut)
    wc2 = ((dwc - dwc.mean()) / dwc.std()) ** 2
    full = np.arange(n)
    all_conditions = {**CONDITIONS, **EXPLORATORY}

    rows: list[dict] = []
    desc_boot_idx = {}
    for axis, d in AXES:
        d_r = (m[f"r_e{d}_clin"] - m[f"r_e{d}_neut"]).to_numpy(dtype=float)
        d_s = (m[f"s_e{d}_clin"] - m[f"s_e{d}_neut"]).to_numpy(dtype=float)
        d_w = (m[f"w_e{d}_clin"] - m[f"w_e{d}_neut"]).to_numpy(dtype=float)
        rng = stable_rng(seed, model, axis, "r2b_boot")
        idx_all = rng.integers(0, n, size=(n_boot, n))
        desc_boot_idx[axis] = idx_all

        def stat(cond_name, idx, d_r=d_r, d_s=d_s, d_w=d_w):
            covs = all_conditions[cond_name]
            if not covs:
                return pearson(d_r[idx], d_s[idx])
            des = build_design(covs, idx, dwc, emo, d_w, wc2, log_ratio)
            return partial_corr_stacked(d_r[idx], d_s[idx], des)

        # 点推定と計画行列のランク検証
        point: dict[str, float] = {}
        ks: dict[str, int] = {}
        for name, covs in all_conditions.items():
            if covs:
                des = build_design(covs, full, dwc, emo, d_w, wc2, log_ratio)
                ks[name] = des.shape[1] - 1
                full_rank = design_rank_ok(des)
                rank = float(np.linalg.matrix_rank(des))
                checks.append(
                    _chk(
                        f"{model}/{axis}/{name}/design_full_rank",
                        rank,
                        float(des.shape[1]),
                        full_rank,
                    )
                )
                if not full_rank:
                    raise ValueError(f"{model}/{axis}/{name}: 計画行列が列フルランクではありません")
            else:
                ks[name] = 0
            point[name] = stat(name, full)

        # 再標本ごとに調整を再推定（添字は全条件で共有）
        boot = {name: np.empty(n_boot) for name in all_conditions}
        for b in range(n_boot):
            idx = idx_all[b]
            for name in all_conditions:
                boot[name][b] = stat(name, idx)

        for name, covs in all_conditions.items():
            lo, hi, nv = percentile_ci(boot[name], ci_level)
            p, dof = (
                (pearson_p(d_r, d_s), n - 2)
                if not covs
                else partial_corr_p(point[name], n, ks[name])
            )
            kw: dict = {"n_boot_valid": nv}
            if covs:
                dr_b = boot["C0"] - boot[name]
                dlo, dhi, _ = percentile_ci(dr_b, ci_level)
                delta = point["C0"] - point[name]
                kw.update(delta_r=delta, delta_r_ci_low=dlo, delta_r_ci_high=dhi,
                          delta_r_ge=bool(delta >= DELTA_R_MARK))  # fmt: skip
            role = (
                "reference_D"
                if axis == "D"
                else ("exploratory" if name in EXPLORATORY else "primary_VA")
            )
            rows.append(
                _row(model, axis, name, covs, point[name], (lo, hi), p, n, ks[name], dof, role,
                     "pearson_t" if not covs else "partial_t_df=n-2-k",
                     "pair_bootstrap_percentile_shared_indices", **kw)
            )  # fmt: skip

        # 記述: 語数差と ΔR・ΔS・ΔW の相関
        for label, other in (("dR", d_r), ("dS", d_s), ("dW", d_w)):
            est = pearson(dwc, other)
            bs = np.array([pearson(dwc[i], other[i]) for i in idx_all])
            lo, hi, nv = percentile_ci(bs, ci_level)
            rows.append(
                _row(model, axis, f"desc_corr_dWC_{label}", ("wc",), est, (lo, hi),
                     pearson_p(dwc, other), n, 0, n - 2, "descriptive",
                     "pearson_t", "pair_bootstrap_percentile_shared_indices", n_boot_valid=nv)
            )  # fmt: skip

        # R2 の無調整 r の再現と、公表 CI の再現（R2 と同じ関数・seed）
        if r2_long is not None:
            ref = r2_long[
                (r2_long["model"] == model)
                & (r2_long["axis"] == axis)
                & (r2_long["analysis"] == "delta_coupling")
            ]
            if len(ref) != 1:
                checks.append(
                    _chk(f"{model}/{axis}/r2_delta_coupling_found", float(len(ref)), 1.0, False)
                )
            else:
                diff = abs(point["C0"] - float(ref["estimate"].iloc[0]))
                checks.append(_chk(f"{model}/{axis}/c0_equals_r2_delta_coupling", diff, TOL_R2_R,
                                   diff < TOL_R2_R))  # fmt: skip
        if published is not None:
            pub = published[
                (published["model"] == model)
                & (published["dimension"] == axis)
                & (published["correlation_type"] == "delta_coupling")
            ]
            if len(pub) != 1:
                checks.append(_chk(f"{model}/{axis}/published_found", float(len(pub)), 1.0, False))
            else:
                _, lo, hi = compute_correlation_bootstrap_ci(
                    d_r, d_s, method="pearson", n_boot=n_boot, ci_level=ci_level, seed=seed
                )
                row = pub.iloc[0]
                diff = max(
                    abs(point["C0"] - float(row["r"])),
                    abs(lo - float(row["ci_low"])),
                    abs(hi - float(row["ci_high"])),
                )
                checks.append(_chk(f"{model}/{axis}/c0_and_r2_ci_equal_published", diff,
                                   TOL_PUBLISHED, diff < TOL_PUBLISHED))  # fmt: skip

    desc = {
        "model": model,
        "n_pairs": n,
        "wc_clinical_mean": float(wc_clin.mean()),
        "wc_neutral_mean": float(wc_neut.mean()),
        "dWC_mean": float(dwc.mean()),
        "dWC_sd": float(dwc.std(ddof=1)),
        "dWC_min": float(dwc.min()),
        "dWC_q25": float(np.quantile(dwc, 0.25)),
        "dWC_median": float(np.median(dwc)),
        "dWC_q75": float(np.quantile(dwc, 0.75)),
        "dWC_max": float(dwc.max()),
        "dWC_frac_positive": float(np.mean(dwc > 0)),
        "dWC_n_zero": int(np.sum(dwc == 0)),
        "eta2_emotion_dWC": eta_squared(dwc, emo),
    }
    checks.append(_chk(f"{model}/n_pairs_is_{EXPECTED_PAIRS}", float(n), float(EXPECTED_PAIRS),
                       n == EXPECTED_PAIRS))  # fmt: skip
    return rows, desc, checks


def _chk(name: str, value: float, tol: float | None, passed: bool, note: str = "") -> dict:
    return {
        "check": name,
        "value": float(value),
        "tolerance": tol,
        "passed": bool(passed),
        "informational": False,
        "note": note,
    }


def wide_table(long: pd.DataFrame) -> pd.DataFrame:
    """モデル × 軸の無調整・調整後の相関と Δr（各条件）を 1 行にまとめる。"""
    base = long[long["analysis"].isin(CONDITIONS)]
    out = []
    for (model, axis), sub in base.groupby(["model", "axis"], sort=False):
        s = sub.set_index("analysis")
        row = {"model": model, "axis": axis}
        for c in CONDITIONS:
            row[f"r_{c}"] = s.loc[c, "estimate"]
            row[f"r_{c}_ci_low"] = s.loc[c, "ci_low"]
            row[f"r_{c}_ci_high"] = s.loc[c, "ci_high"]
            if c != "C0":
                row[f"delta_r_{c}"] = s.loc[c, "delta_r"]
                row[f"delta_r_{c}_ci_low"] = s.loc[c, "delta_r_ci_low"]
                row[f"delta_r_{c}_ci_high"] = s.loc[c, "delta_r_ci_high"]
        out.append(row)
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# 実行
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="R2b: 語数交絡の感度分析（CPU のみ）")
    p.add_argument("--config", default=DEFAULT_CONFIG)
    p.add_argument(
        "--r2-long",
        default=None,
        help="再現確認用の R2 の r2_long.csv。省略時は r2_behavioral_coupling/ の唯一の run",
    )
    p.add_argument("--run-id", default=None)
    return p.parse_args(argv)


def _find_r2_long(cfg: dict, arg: str | None) -> Path:
    if arg:
        return resolve(arg)
    pattern = str(resolve(cfg["output_root"]) / "r2_behavioral_coupling" / "*" / "r2_long.csv")
    found = sorted(glob.glob(pattern))
    if len(found) != 1:
        raise FileNotFoundError(
            f"R2 の r2_long.csv が 1 つに決まりません（{len(found)} 件）。--r2-long で指定"
        )
    return Path(found[0])


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, cfg_hash = load_config(args.config)
    seed, n_boot, ci_level = int(cfg["seed"]), int(cfg["bootstrap_n"]), float(cfg["ci_level"])
    r2cfg = cfg["r2_behavioral_coupling"]
    with ReanalysisRun.start(
        ANALYSIS, args.config, cfg_hash, cfg["output_root"], run_id=args.run_id
    ) as run:
        run.notes.append("kind=r2b_wordcount_control（CPU のみ。モデル重み・GPU は使わない）")
        run.notes.append(
            "事後的な感度分析。主解析を置き換えない。仕様は docs/decision_log.md に実行前に記録"
        )
        r2_long_path = run.register_input(_find_r2_long(cfg, args.r2_long))
        published_path = run.register_input(r2cfg["published_summary"])
        r2_long = pd.read_csv(r2_long_path)
        published = pd.read_csv(published_path)

        rows, descs, checks = [], [], []
        frames: dict[str, pd.DataFrame] = {}
        for model in cfg["models"]:
            path = run.register_input(r2cfg["raw_glob"].format(model=model))
            df = pd.read_csv(path)
            frames[model] = df
            r, d, c = analyze_model(model, df, seed, n_boot, ci_level, published, r2_long)
            rows += r
            descs.append(d)
            checks += c
            print(f"[R2b] {model} 完了")

        # 語数列が 8 モデルで同一（刺激の語数はモデルによらない）
        first = next(iter(frames.values()))[["id", "word_count"]].reset_index(drop=True)
        same = all(
            f[["id", "word_count"]].reset_index(drop=True).equals(first) for f in frames.values()
        )
        checks.append(_chk("word_count_identical_across_models", 0.0 if same else 1.0, 0.0, same))
        # 参考: 語数列と本文の空白区切りの語数の一致率（失敗にしない）
        txt = next(iter(frames.values()))
        rate = float((txt["text"].astype(str).str.split().str.len() == txt["word_count"]).mean())
        info = _chk("info_word_count_equals_text_split_rate", rate, None, True,
                    "参考値。語数列の定義と空白区切りの語数の一致率。判定には使わない")  # fmt: skip
        info["informational"] = True
        checks.append(info)

        long = assign_fdr(pd.DataFrame(rows)[LONG_COLUMNS])
        wide = wide_table(long)
        desc_df = pd.DataFrame(descs)
        ver = pd.DataFrame(checks)
        hard = ver[~ver["informational"]]
        all_passed = bool(hard["passed"].all())

        prim = long[(long["role"] == "primary_VA") & long["analysis"].isin(CONDITIONS)]
        summary: dict = {
            "kind": "r2b_wordcount_control",
            "all_checks_passed": all_passed,
            "failed_checks": hard.loc[~hard["passed"], "check"].tolist(),
            "status": "事後的な感度分析（主解析を置き換えない）。調整後も正の相関が残ることは"
            "語数交絡の排除を意味しない",
            "delta_r_mark": f"Δr ≥ {DELTA_R_MARK} は記述的な目安"
            "（同等性・交絡の不存在の基準ではない）",
            "fdr": "条件 C0〜C4 ごとに 1 族（8 モデル × V/A の 16 検定、BH-FDR）。"
            "D・探索的分析・記述統計・Δr は族に入れない",
            "by_condition_VA": {},
            "descriptive_corr_with_dWC": {},
        }
        for c in CONDITIONS:
            s = prim[prim["analysis"] == c]
            entry = {
                "n_tests": int(len(s)),
                "estimate_min": float(s["estimate"].min()),
                "estimate_max": float(s["estimate"].max()),
                "estimate_median": float(s["estimate"].median()),
                "n_ci_low_gt_0": int((s["ci_low"] > 0).sum()),
                "n_q_lt_0_05": int((s["q"] < 0.05).sum()),
            }
            if c != "C0":
                entry.update(
                    delta_r_min=float(s["delta_r"].min()),
                    delta_r_max=float(s["delta_r"].max()),
                    n_delta_r_ge_0p05=int((s["delta_r"] >= DELTA_R_MARK).sum()),
                    delta_r_ge_0p05_model_axis=[
                        f"{r.model}/{r.axis}" for r in s.itertuples() if r.delta_r >= DELTA_R_MARK
                    ],
                    n_delta_r_ci_excludes_0=int(
                        ((s["delta_r_ci_low"] > 0) | (s["delta_r_ci_high"] < 0)).sum()
                    ),
                )
            summary["by_condition_VA"][c] = entry
        for label in ("dR", "dS", "dW"):
            s = long[(long["analysis"] == f"desc_corr_dWC_{label}") & long["axis"].isin(FDR_AXES)]
            summary["descriptive_corr_with_dWC"][label] = {
                "min": float(s["estimate"].min()),
                "max": float(s["estimate"].max()),
            }
        summary["dWC_distribution_ranges"] = {
            "dWC_mean": [float(desc_df["dWC_mean"].min()), float(desc_df["dWC_mean"].max())],
            "dWC_sd": [float(desc_df["dWC_sd"].min()), float(desc_df["dWC_sd"].max())],
            "dWC_frac_positive": [
                float(desc_df["dWC_frac_positive"].min()),
                float(desc_df["dWC_frac_positive"].max()),
            ],
        }
        summary["method"] = {
            "pairs": "pair_clinical_neutral（R2 と同じ関数、192 組）",
            "bootstrap": {
                "seed": seed,
                "n": n_boot,
                "ci_level": ci_level,
                "scheme": "ペア再標本（層別なし）。添字は全条件で共有。再標本ごとに調整を再推定。"
                "R2 の感情統制 CI は感情層別なので、R2 の値とは CI の取り方が異なる",
            },  # fmt: skip
            "partial_p": "両側 t 検定、df = n − 2 − 共変量数",
            "conditions": {k: list(v) for k, v in CONDITIONS.items()},
            "exploratory": {k: list(v) for k, v in EXPLORATORY.items()},
        }

        run.write_csv("r2b_long.csv", long)
        run.write_csv("r2b_wide.csv", wide)
        run.write_csv("r2b_wordcount_descriptives.csv", desc_df)
        run.write_csv("verification.csv", ver)
        run.write_json("summary.json", summary)
        manifest = run.finish()

    print(f"[R2b] 出力: {run.out_dir}")
    print(f"[R2b] manifest: {manifest}")
    print(ver[~ver["passed"]].to_string(index=False) if not all_passed else "[R2b] 全検証: 合格")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
