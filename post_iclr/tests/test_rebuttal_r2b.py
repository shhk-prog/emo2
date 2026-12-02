"""R2b（語数交絡の感度分析）の単体テスト。GPU・モデル重みは使わない。"""

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

import r2b_wordcount_control as r2b  # noqa: E402

from affective_empathy_eval.reanalysis import dummy_matrix, partial_corr, pearson  # noqa: E402

EMOTIONS = [
    "rage",
    "terror",
    "grief",
    "ecstasy",
    "amazement",
    "vigilance",
    "loathing",
    "admiration",
]


def _frame(n_pairs=192, seed=0, wc_shift=True):
    """R2 と同じ列を持つ合成データ。clinical と neutral が pair_id で 1:1。"""
    rng = np.random.default_rng(seed)
    emo = np.array([EMOTIONS[i % 8] for i in range(n_pairs)])
    shared = rng.normal(size=n_pairs)
    rows = []
    for split, off in (("clinical", 1.0), ("neutral", 0.0)):
        d = {
            "split": split,
            "pair_id": [f"P{i}" for i in range(n_pairs)],
            "target_emotion": emo,
            "word_count": (
                rng.integers(60, 120, n_pairs)
                + (rng.integers(0, 30, n_pairs) if wc_shift and off else 0)
            ),
        }
        for ax in "vad":
            for pre in "wrs":
                d[f"{pre}_e{ax}"] = 5 + off * shared + rng.normal(0, 0.3, n_pairs)
        rows.append(pd.DataFrame(d))
    return pd.concat(rows, ignore_index=True)


def test_partial_corr_stacked_matches_reanalysis_partial_corr_and_closed_form():
    rng = np.random.default_rng(1)
    z = rng.normal(size=100)
    x = z + rng.normal(size=100)
    y = z + rng.normal(size=100)
    des = np.column_stack([np.ones(100), z])
    a = r2b.partial_corr_stacked(x, y, des)
    assert a == pytest.approx(partial_corr(x, y, des))
    rxy, rxz, ryz = pearson(x, y), pearson(x, z), pearson(y, z)
    assert a == pytest.approx((rxy - rxz * ryz) / np.sqrt((1 - rxz**2) * (1 - ryz**2)))


def test_partial_corr_p_equals_regression_coefficient_p():
    """偏相関の t 検定は、y ~ D + x の x の係数の t 検定と同じ。"""
    rng = np.random.default_rng(2)
    n = 120
    z = rng.normal(size=(n, 2))
    x = z @ [0.5, -0.3] + rng.normal(size=n)
    y = 0.4 * x + z @ [0.2, 0.1] + rng.normal(size=n)
    des = np.column_stack([np.ones(n), z])
    r = r2b.partial_corr_stacked(x, y, des)
    p, dof = r2b.partial_corr_p(r, n, k=2)
    full = np.column_stack([des, x])
    beta, *_ = np.linalg.lstsq(full, y, rcond=None)
    res = y - full @ beta
    s2 = res @ res / (n - full.shape[1])
    se = np.sqrt(s2 * np.linalg.inv(full.T @ full)[-1, -1])
    p_ref = 2 * stats.t.sf(abs(beta[-1] / se), n - full.shape[1])
    assert dof == n - 2 - 2
    assert p == pytest.approx(p_ref, rel=1e-8)


def test_build_design_columns_and_rank():
    m = r2b.validate_pair_data(_frame(), "x")
    emo = m["target_emotion_clin"].astype(str).to_numpy()
    dwc = (m["word_count_clin"] - m["word_count_neut"]).to_numpy(float)
    d_w = (m["w_ev_clin"] - m["w_ev_neut"]).to_numpy(float)
    full = np.arange(len(m))
    des = r2b.build_design(("wc", "emo", "w"), full, dwc, emo, d_w)
    assert des.shape == (192, 1 + 1 + 7 + 1)  # 切片 + ΔWC + 感情ダミー 7 + ΔW
    assert r2b.design_rank_ok(des)
    # 完全共線（ΔW が ΔWC の定数倍）なら列フルランクではない
    des_bad = r2b.build_design(("wc", "w"), full, dwc, emo, 2 * dwc)
    assert not r2b.design_rank_ok(des_bad)


def test_unadjusted_condition_equals_pearson_and_bootstrap_is_reproducible():
    df = _frame()
    kw = {"seed": 42, "n_boot": 40, "ci_level": 0.95}
    rows1, desc1, checks1 = r2b.analyze_model("m", df, **kw)
    rows2, _, _ = r2b.analyze_model("m", df, **kw)
    assert pd.DataFrame(rows1).equals(pd.DataFrame(rows2))
    m = r2b.validate_pair_data(df, "m")
    d_r = (m["r_ev_clin"] - m["r_ev_neut"]).to_numpy(float)
    d_s = (m["s_ev_clin"] - m["s_ev_neut"]).to_numpy(float)
    c0 = next(r for r in rows1 if r["axis"] == "V" and r["analysis"] == "C0")
    assert c0["estimate"] == pytest.approx(pearson(d_r, d_s))
    assert desc1["n_pairs"] == 192
    assert all(c["passed"] for c in checks1)


def test_delta_r_is_unadjusted_minus_adjusted_and_ci_is_paired():
    rows, _, _ = r2b.analyze_model("m", _frame(), seed=42, n_boot=60, ci_level=0.95)
    by = {(r["axis"], r["analysis"]): r for r in rows}
    for c in ("C1", "C2", "C3", "C4"):
        r = by[("V", c)]
        assert r["delta_r"] == pytest.approx(by[("V", "C0")]["estimate"] - r["estimate"])
        assert r["delta_r_ci_low"] <= r["delta_r_ci_high"]
        assert r["delta_r_ge_0p05_descriptive"] == (r["delta_r"] >= r2b.DELTA_R_MARK)
        assert r["n_boot_valid"] == 60
    assert np.isnan(by[("V", "C0")]["delta_r"])  # C0 に Δr は無い
    assert by[("V", "C4")]["n_covariates"] == 9
    assert by[("V", "C3")]["n_covariates"] == 2


def test_wordcount_driven_coupling_drops_when_adjusted():
    """語数差が Reader と Self の両方を動かす合成データでは、ΔWC 調整で相関が下がる。"""
    rng = np.random.default_rng(5)
    n = 192
    emo = np.array([EMOTIONS[i % 8] for i in range(n)])
    wc_neut = rng.integers(60, 100, n)
    dwc = rng.integers(0, 80, n)
    rows = []
    for split, off in (("clinical", 1), ("neutral", 0)):
        d = {"split": split, "pair_id": [f"P{i}" for i in range(n)], "target_emotion": emo,
             "word_count": wc_neut + off * dwc}  # fmt: skip
        for ax in "vad":
            for pre in "wrs":
                d[f"{pre}_e{ax}"] = 5 + off * 0.05 * dwc + rng.normal(0, 0.2, n)
        rows.append(pd.DataFrame(d))
    df = pd.concat(rows, ignore_index=True)
    out, _, _ = r2b.analyze_model("m", df, seed=42, n_boot=40, ci_level=0.95)
    by = {(r["axis"], r["analysis"]): r for r in out}
    assert by[("V", "C0")]["estimate"] > 0.5
    assert by[("V", "C1")]["estimate"] < 0.2
    assert by[("V", "C1")]["delta_r"] > 0.4


def test_validation_rejects_bad_inputs():
    df = _frame()
    dup = df.copy()
    dup.loc[dup.index[1], "pair_id"] = dup.loc[dup.index[0], "pair_id"]
    with pytest.raises(ValueError):
        r2b.validate_pair_data(dup, "m")
    nan = df.copy()
    nan.loc[nan.index[3], "word_count"] = np.nan
    with pytest.raises(ValueError, match="欠損"):
        r2b.validate_pair_data(nan, "m")
    zero = df.copy()
    zero.loc[zero.index[3], "word_count"] = 0
    with pytest.raises(ValueError, match="word_count"):
        r2b.validate_pair_data(zero, "m")
    with pytest.raises(ValueError, match="ペア数"):
        r2b.validate_pair_data(_frame(n_pairs=96), "m")
    with pytest.raises(ValueError, match="必要な列"):
        r2b.validate_pair_data(df.drop(columns=["word_count"]), "m")


def test_constant_wordcount_difference_is_rejected():
    df = _frame(wc_shift=False)
    df.loc[df["split"] == "clinical", "word_count"] = (
        df.loc[df["split"] == "neutral", "word_count"].to_numpy() + 10
    )
    with pytest.raises(ValueError, match="定数"):
        r2b.analyze_model("m", df, seed=42, n_boot=10, ci_level=0.95)


def test_fdr_families_are_fixed_and_exclude_d_and_exploratory():
    rows = []
    rng = np.random.default_rng(3)
    for model in range(8):
        for axis in ("V", "A", "D"):
            for analysis in (*r2b.CONDITIONS, *r2b.EXPLORATORY, "desc_corr_dWC_dR"):
                rows.append({"model": f"m{model}", "axis": axis, "analysis": analysis,
                             "p": rng.uniform(0, 0.2), "q": np.nan})  # fmt: skip
    out = r2b.assign_fdr(pd.DataFrame(rows))
    fam = out[out["q"].notna()]
    assert set(fam["analysis"]) == set(r2b.CONDITIONS)
    assert set(fam["axis"]) == {"V", "A"}
    assert fam.groupby("analysis").size().eq(16).all()  # 8 モデル × V/A
    assert (fam["q"] >= fam["p"] - 1e-12).all()
    assert out[out["axis"] == "D"]["q"].isna().all()
    assert out[out["analysis"].isin(r2b.EXPLORATORY)]["q"].isna().all()


def test_dummy_matrix_rebuilt_per_resample_keeps_residuals():
    """再標本で感情の水準が欠けても、ダミーを作り直した残差は全水準の one-hot と同じ。"""
    rng = np.random.default_rng(4)
    emo = np.array([EMOTIONS[i % 8] for i in range(64)])
    x, y = rng.normal(size=64), rng.normal(size=64)
    idx = np.arange(0, 64, 2)  # 偶数番目だけ（水準は残る）
    idx2 = np.flatnonzero(np.isin(emo, EMOTIONS[:5]))  # 3 水準が欠ける再標本
    for ix in (idx, idx2):
        a = r2b.partial_corr_stacked(x[ix], y[ix], dummy_matrix(emo[ix]))
        onehot = np.column_stack([(emo[ix] == e).astype(float) for e in EMOTIONS])
        onehot = onehot[:, onehot.any(axis=0)]
        assert a == pytest.approx(r2b.partial_corr_stacked(x[ix], y[ix], onehot))


R2_LONG = sorted(glob.glob(str(ROOT / "results/rebuttal/r2_behavioral_coupling/*/r2_long.csv")))
RAW = ROOT / "behavioral/results/raw/aipsy_4split/behavioral_aipsy_qwen_base_4split.csv"


@pytest.mark.skipif(
    len(R2_LONG) != 1 or not RAW.is_file(), reason="R2 の正式 run または raw CSV が無い"
)
def test_c0_reproduces_saved_r2_on_real_qwen_base():
    """実データ（読むだけ）: 無調整 r が R2 の保存値と一致し、検証がすべて合格する。"""
    df = pd.read_csv(RAW)
    r2_long = pd.read_csv(R2_LONG[0])
    published = pd.read_csv(
        ROOT / "behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_coupling_rq4.csv"
    )
    rows, desc, checks = r2b.analyze_model(
        "qwen_base", df, seed=42, n_boot=1000, ci_level=0.95, published=published, r2_long=r2_long
    )
    assert all(c["passed"] for c in checks), [c for c in checks if not c["passed"]]
    assert desc["n_pairs"] == 192
    assert any(c["check"].endswith("c0_equals_r2_delta_coupling") for c in checks)
