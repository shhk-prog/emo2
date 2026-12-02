"""R4（V1 介入効果の自然差に対する相対値）と R5（E2 分解・E4 注入ベクトル診断）の純関数テスト。

モデル・GPU・保存済み結果は使わない（合成データのみ）。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from scripts.rebuttal import r4_v1_natural_shift as r4
from scripts.rebuttal import r5_v1_alignment as r5

# ---------------------------------------------------------------------------
# 共通: ペアの並び
# ---------------------------------------------------------------------------


def _stimuli() -> pd.DataFrame:
    rows = []
    for pid, emo in (("P_b", "rage"), ("P_a", "grief"), ("P_c", "ecstasy")):
        rows.append(
            {"pair_id": pid, "split": "clinical", "text": f"c-{pid}", "target_emotion": emo}
        )
    for pid in ("P_a", "P_b", "P_c"):
        rows.append({"pair_id": pid, "split": "neutral", "text": f"n-{pid}", "target_emotion": ""})
    rows.append({"pair_id": "P_x", "split": "moderate", "text": "m", "target_emotion": "rage"})
    # merge で text_aff / text_neu が付く（run_phase_c.py と同じ）
    return pd.DataFrame(rows)


def test_build_pairs_follows_clinical_order_and_drops_other_splits():
    for mod in (r4, r5):
        pairs = mod.build_pairs(_stimuli())
        assert list(pairs["pair_id"]) == ["P_b", "P_a", "P_c"]
        assert {"text_aff", "text_neu"} <= set(pairs.columns)


def _pair_level(pids, splits, layers=(0, 1)):
    return pd.DataFrame(
        [
            {"layer": lv, "pair_id": p, "eval_split": s}
            for lv in layers
            for p, s in zip(pids, splits)
        ]
    )


def test_attach_split_checks_order_and_values():
    pairs = r4.build_pairs(_stimuli())
    ok = _pair_level(["P_b", "P_a", "P_c"], ["discovery", "confirmation", "discovery"])
    out = r4.attach_split(pairs, ok)
    assert list(out["eval_split"]) == ["discovery", "confirmation", "discovery"]
    assert list(r5.split_from_pair_level(pairs, ok)) == list(out["eval_split"])

    wrong_order = _pair_level(["P_a", "P_b", "P_c"], ["discovery", "confirmation", "discovery"])
    with pytest.raises(AssertionError):
        r4.attach_split(pairs, wrong_order)
    with pytest.raises(AssertionError):
        r5.split_from_pair_level(pairs, wrong_order)

    inconsistent = ok.copy()
    inconsistent.loc[
        (inconsistent["layer"] == 1) & (inconsistent["pair_id"] == "P_a"), "eval_split"
    ] = "discovery"
    with pytest.raises(AssertionError):
        r4.attach_split(pairs, inconsistent)


def test_expected_signs_use_target_emotion():
    pairs = r4.build_pairs(_stimuli())
    s = r4.expected_signs(pairs)
    # rage: V=-1, A=+1 / grief: V=-1, A=-1 / ecstasy: V=+1, A=+1
    assert list(s["V"]) == [-1, -1, 1]
    assert list(s["A"]) == [1, -1, 1]


# ---------------------------------------------------------------------------
# R4
# ---------------------------------------------------------------------------


def test_natural_shifts_is_aff_minus_neu():
    base = {
        f"clean_e{a}_{t}_{c}": np.full(4, v)
        for a in ("v", "a")
        for t in ("r", "s")
        for c, v in (("aff", 5.0), ("neu", 4.5))
    }
    base["clean_ev_s_aff"] = np.array([5.0, 4.0, 4.5, 6.0])
    nat = r4.natural_shifts(base)
    np.testing.assert_allclose(nat["self"]["V"], [0.5, -0.5, 0.0, 1.5])
    np.testing.assert_allclose(nat["reader"]["A"], 0.5)


def test_projection_coefficient_cases():
    rng = np.random.default_rng(0)
    n = rng.normal(size=(50, 2))
    assert r4.projection_coefficient(0.3 * n, n) == pytest.approx(0.3)
    orth = np.column_stack([-n[:, 1], n[:, 0]])  # 各ペアで自然差に直交
    assert r4.projection_coefficient(orth, n) == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(r4.projection_coefficient(n, np.zeros_like(n)))
    # NaN を含むペアは除外する
    s = 2.0 * n
    s[0, 0] = np.nan
    assert r4.projection_coefficient(s, n) == pytest.approx(2.0)


def test_ratio_stats_known_values():
    nat = np.array([[3.0, 4.0], [0.0, 2.0], [1.0, 0.0]])  # ノルム 5, 2, 1
    shift = 0.1 * nat
    st = r4.ratio_stats(shift, nat)
    assert st["median_pairwise_ratio"] == pytest.approx(0.1)
    assert st["ratio_of_mean_magnitudes"] == pytest.approx(0.1)
    assert st["ratio_of_norm_of_means"] == pytest.approx(0.1)
    assert st["projection_beta_VA"] == pytest.approx(0.1)
    assert st["min_natural_magnitude"] == pytest.approx(1.0)
    # 符号が逆なら大きさの比は同じで、射影係数だけ負になる
    st2 = r4.ratio_stats(-shift, nat)
    assert st2["ratio_of_mean_magnitudes"] == pytest.approx(0.1)
    assert st2["projection_beta_VA"] == pytest.approx(-0.1)


def test_bootstrap_ratio_ci_contains_point_and_is_deterministic():
    rng = np.random.default_rng(1)
    nat = rng.normal(size=(40, 2))
    shift = 0.2 * nat + rng.normal(scale=0.01, size=(40, 2))
    a = r4.bootstrap_ratio_ci(shift, nat, 200, np.random.default_rng(3), 0.95)
    b = r4.bootstrap_ratio_ci(shift, nat, 200, np.random.default_rng(3), 0.95)
    assert a == b
    lo, hi = a["projection_beta_VA"]
    assert lo < 0.2 < hi
    m_lo, m_hi = r4.mean_ci(np.full(10, 2.0), 50, np.random.default_rng(0), 0.95)
    assert m_lo == m_hi == pytest.approx(2.0)


def test_peak_layer_matches_nanargmax_row():
    e3 = pd.DataFrame({"layer": [0, 1, 2], "magnitude_reader": [0.1, np.nan, 0.3]})
    assert r4.peak_layer(e3, "magnitude_reader") == (2, pytest.approx(0.3))


TEX21 = r"""
\label{tab:v1_causal_profile}
\multirow{2}{*}{\textbf{Qwen 2.5 1.5B}} & Base       & Valence & L16 (0.59)   & 2.56       & L16 (0.59)   & 2.46       & 0.805      & 0.390      \\
                                 & Instruct   & Valence & L1 (0.04)    & 0.98       & L8 (0.30)    & 0.86       & 0.799      & 0.000      \\
\multirow{2}{*}{\textbf{OLMo 2 1B}} & Base       & Valence & L4 (0.27)    & 6.14       & L4 (0.27)    & 1.66       & 0.715      & 0.210      \\
\end{table}
"""  # noqa: E501


def test_parse_table21():
    t = r4.parse_table21(TEX21)
    assert t["qwen_base"]["reader"] == (16, pytest.approx(2.56e-3))
    assert t["qwen_instruct"]["self"] == (8, pytest.approx(0.86e-3))
    assert t["olmo_base"]["reader"] == (4, pytest.approx(6.14e-3))
    with pytest.raises(ValueError):
        r4.parse_table21("no table here")


# ---------------------------------------------------------------------------
# R5: E2 分解
# ---------------------------------------------------------------------------

TEX19 = r"""
\label{tab:v1_shared_geometry}
\multirow{4}{*}{\textbf{Qwen 2.5 1.5B}} & \multirow{2}{*}{Base} & Valence  & $-$52.885    & $-$20.468    & 0.900      & 0.162      & 0.590      \\
                                 &                    & Arousal  & $-$47.760    & $-$25.065    & 0.851      & 0.065      & 0.435      \\
                                 & \multirow{2}{*}{Instruct} & Valence  & $-$9.094     & $-$8.785     & 0.810      & 0.144      & 1.010      \\
                                 &                    & Arousal  & $-$11.702    & $-$18.340    & 0.928      & $-$0.001   & 0.171      \\
\end{table}
"""  # noqa: E501


def test_parse_table19_handles_latex_minus():
    t = r5.parse_table19(TEX19)
    assert t[("qwen_base", "valence")]["r2_cross_r_to_s"] == pytest.approx(-52.885)
    assert t[("qwen_base", "arousal")]["alignment_gain"] == pytest.approx(0.435)
    assert t[("qwen_instruct", "arousal")]["r2_aligned_transfer"] == pytest.approx(-0.001)
    assert len(t) == 4


def _toy_e1_e2():
    layers = [0, 1, 2]
    e1 = pd.DataFrame(
        {
            "layer": layers,
            "relative_depth": [0.0, 0.5, 1.0],
            "target_V_human_r2_reader": [0.1, 0.4, 0.2],
            "target_V_human_r2_self": [0.1, 0.2, 0.5],
            "target_A_human_r2_reader": [0.3, 0.1, 0.0],
            "target_A_human_r2_self": [0.3, 0.1, 0.0],
        }
    )
    rows = []
    for lv in layers:
        for tgt, gain in (("Valence_human", [0.5, 0.1, 0.2][lv]), ("Arousal_human", -0.1 + lv)):
            rows.append(
                {
                    "layer": lv,
                    "relative_depth": lv / 2,
                    "target": tgt,
                    "is_held_out": True,
                    **{c: float(lv) for c in r5.E2_COLS},
                    "alignment_gain": gain,
                }
            )
    return e1, pd.DataFrame(rows)


def test_e2_rows_selection_rules():
    e1, e2 = _toy_e1_e2()
    rows = pd.DataFrame(r5.e2_rows_for_model("m", e1, e2))
    sel = rows.set_index(["axis", "selection"])["layer"]
    assert sel[("valence", "table19_max_alignment_gain")] == 0
    assert sel[("valence", "e1_reader_peak")] == 1
    assert sel[("valence", "e1_self_peak")] == 2
    assert sel[("arousal", "table19_max_alignment_gain")] == 2
    assert sel[("arousal", "e1_reader_peak")] == 0
    summ = rows[(rows["selection"] == "all_layers_summary") & (rows["axis"] == "arousal")].iloc[0]
    assert summ["alignment_gain_frac_positive"] == pytest.approx(2 / 3)
    assert summ["alignment_gain_median"] == pytest.approx(0.9)
    e2_bad = e2.copy()
    e2_bad.loc[0, "is_held_out"] = False
    with pytest.raises(AssertionError):
        r5.e2_rows_for_model("m", e1, e2_bad)


# ---------------------------------------------------------------------------
# R5: 注入ベクトル
# ---------------------------------------------------------------------------


def test_row_cos_and_rel_err():
    a = np.array([[1.0, 0.0], [1.0, 1.0]])
    b = np.array([[2.0, 0.0], [-1.0, -1.0]])
    np.testing.assert_allclose(r5.row_cos(a, b), [1.0, -1.0])
    np.testing.assert_allclose(r5.rel_err(a, b), [0.5, 2.0])


def test_procrustes_recovers_rotation_and_offset_cancels_in_differences():
    rng = np.random.default_rng(0)
    n, d = 60, 6
    tgt = rng.normal(size=(n, d))
    q, _ = np.linalg.qr(rng.normal(size=(d, d)))
    src = tgt @ q.T + 5.0  # 回転 + 平均オフセット
    p = r5.fit_procrustes(src, tgt, k_max=d)
    np.testing.assert_allclose(r5.apply_affine(p, src), tgt, atol=1e-8)
    # 差分への写像は線形部分だけで、絶対状態の写像の差と一致する（オフセットは相殺）
    delta = src[:10] - src[10:20]
    via_states = r5.apply_affine(p, src[:10]) - r5.apply_affine(p, src[10:20])
    np.testing.assert_allclose(r5.apply_linear(p, delta), via_states, atol=1e-10)
    # 直交写像なのでノルムは保存される
    np.testing.assert_allclose(
        np.linalg.norm(r5.apply_linear(p, delta), axis=1), np.linalg.norm(delta, axis=1)
    )
    # k は n−1 と D で頭打ち
    assert int(r5.fit_procrustes(src[:4], tgt[:4], k_max=64)["k"]) == 3


def test_derangements_have_no_fixed_points_and_are_reproducible():
    a = r5.derangements(15, 5, seed=42)
    b = r5.derangements(15, 5, seed=42)
    assert len(a) == 5
    for x, y in zip(a, b):
        np.testing.assert_array_equal(x, y)
        assert not np.any(x == np.arange(15))
        assert sorted(x) == list(range(15))


def _toy_states(n=40, d=8, seed=0, same_delta=False):
    rng = np.random.default_rng(seed)
    s_neu = rng.normal(size=(n, d))
    d_s = rng.normal(scale=0.3, size=(n, d))
    d_r = d_s.copy() if same_delta else d_s + rng.normal(scale=0.1, size=(n, d))
    r_neu = s_neu + 2.0  # Reader は平均がずれた同じ状態
    return {
        "s_neu": s_neu,
        "s_aff": s_neu + d_s,
        "r_neu": r_neu,
        "r_aff": r_neu + d_r,
    }


def test_injection_diagnostics_on_synthetic_states():
    h = _toy_states(same_delta=True)
    split = np.array(["discovery", "confirmation"] * 20)
    perms = r5.derangements(20, 3, seed=1)
    summ, maha, pair_rows = r5.injection_diagnostics(h, split, perms, 4, 0.9, (1.0, 2.0))
    assert summ["cos_matched_mean"] == pytest.approx(1.0)
    assert summ["rel_err_raw_matched_mean"] == pytest.approx(0.0, abs=1e-12)
    assert summ["cos_random_donor_mean"] < 0.9
    assert summ["max_abs_diff_affine_vs_linear_delta"] < 1e-10
    # オフセットは平均で 2·sqrt(D)、補正後の絶対距離は raw より小さい
    assert summ["norm_mean_offset_mu_s_minus_mu_r"] == pytest.approx(2.0 * np.sqrt(8), rel=1e-6)
    assert summ["abs_clin_dist_offset_corrected_mean"] < summ["abs_clin_dist_raw_mean"]
    assert len(pair_rows) == 20
    m = pd.DataFrame(maha).set_index(["state", "alpha"])
    real = m[m.index.get_level_values(0) == "real_self_confirmation_aff_and_neu"].iloc[0]
    assert real["exceed_rate"] == pytest.approx(0.1, abs=0.051)
    # α=1 の self 差分注入は実在の Self Clinical 状態そのもの
    self1 = m.loc[("s_neu_plus_alpha_self_delta", 1.0)]
    aff = m[m.index.get_level_values(0) == "real_self_confirmation_aff"].iloc[0]
    assert self1["mahalanobis_mean"] == pytest.approx(aff["mahalanobis_mean"])
    rnd = m.loc[("s_neu_plus_alpha_random_donor_reader_delta", 1.0)]
    assert rnd["n"] == 20 * 3


def test_injection_diagnostics_aligned_not_worse_when_reader_is_rotated():
    rng = np.random.default_rng(5)
    n, d = 60, 6
    h = _toy_states(n=n, d=d, seed=2, same_delta=True)
    q, _ = np.linalg.qr(rng.normal(size=(d, d)))
    h["r_aff"] = h["s_aff"] @ q.T + 1.0
    h["r_neu"] = h["s_neu"] @ q.T + 1.0
    split = np.array(["discovery", "confirmation"] * (n // 2))
    summ, _, _ = r5.injection_diagnostics(h, split, r5.derangements(n // 2, 2, 0), d, 0.95, (1.0,))
    assert summ["rel_err_aligned_matched_mean"] < 1e-6 < summ["rel_err_raw_matched_mean"]
