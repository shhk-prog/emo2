"""U0 u0_stats(β、Δβ、bootstrap、探索的 p、Holm の表示)のテスト。CPU のみ。"""

import numpy as np
import pytest
import u0_fixtures as fx  # noqa: F401
import u0_records as rec
import u0_stats as st
from statsmodels.stats.multitest import multipletests

RNG = np.random.default_rng(0)


def test_beta_known_values():
    n = np.array([1.0, -2.0, 3.0, 0.5])
    assert st.beta(n, n) == pytest.approx(1.0)  # 完全な再現で β = 1
    assert st.beta(0.5 * n, n) == pytest.approx(0.5)
    assert st.beta(-n, n) == pytest.approx(-1.0)  # n 自身の符号を使う
    assert st.beta(np.zeros(4), n) == 0.0
    big = RNG.normal(size=2000)
    assert abs(st.beta(RNG.normal(size=2000), big)) < 0.1  # 無相関で 0 付近


def test_beta_rejects_degenerate_input():
    with pytest.raises(st.StatsError):
        st.beta([1.0, 2.0], [0.0, 0.0])
    with pytest.raises(st.StatsError):
        st.beta([1.0], [1.0, 2.0])
    with pytest.raises(st.StatsError):
        st.beta([], [])


def test_centered_beta_removes_constant_shift():
    n = np.array([1.0, -1.0, 2.0, -0.5, 0.3])
    assert st.centered_beta(np.full(5, 0.7), n) == pytest.approx(0.0, abs=1e-12)
    assert st.centered_beta(n + 3.0, n) == pytest.approx(1.0)  # 定数のシフトは影響しない
    assert st.beta(np.full(5, 0.7), n) != pytest.approx(0.0, abs=1e-3)


def test_delta_beta_averages_donors_within_pair_first():
    n = np.array([1.0, 2.0, -1.0])
    own = np.array([1.0, 2.0, -1.0])  # own が完全に n を再現
    donors = np.array([[0.0, 0.0], [1.0, 3.0], [0.5, 0.5]])
    sbar = donors.mean(axis=1)
    expected = np.sum((own - sbar) * n) / np.sum(n * n)
    assert st.delta_beta(own, donors, n) == pytest.approx(expected)
    # donor が own と同じなら Δβ = 0
    assert st.delta_beta(own, np.tile(own[:, None], (1, 5)), n) == pytest.approx(0.0)
    # donor を先に平均しているので、donor の順序や K の分割に依存しない
    assert st.delta_beta(own, donors[:, ::-1], n) == pytest.approx(expected)
    with pytest.raises(st.StatsError):
        st.delta_beta(own[:2], donors, n)
    with pytest.raises(st.StatsError):
        st.delta_beta(own, np.array([1.0, 2.0, 3.0]), n)


def test_mean_recovery_ratio_and_undefined_case():
    assert st.mean_recovery_ratio([1.0, 3.0], [2.0, 2.0]) == pytest.approx(1.0)
    assert st.mean_recovery_ratio([1.0, 1.0], [1.0, -1.0]) is None  # n̄ = 0 は評価不能
    assert st.mean_recovery_ratio([1.0, 1.0], [np.nan, 1.0]) is None


def test_bootstrap_indices_are_shared_and_reproducible():
    a = st.make_bootstrap_indices(10, 50, seed=3)
    b = st.make_bootstrap_indices(10, 50, seed=3)
    assert a.shape == (50, 10) and np.array_equal(a, b)
    assert not np.array_equal(a, st.make_bootstrap_indices(10, 50, seed=4))
    with pytest.raises(st.StatsError):
        st.make_bootstrap_indices(0, 10, 1)


def test_bootstrap_many_shares_indices_across_statistics_and_axes():
    n_v, n_a = RNG.normal(size=30), RNG.normal(size=30)
    s_v, s_a = 0.5 * n_v + RNG.normal(scale=0.1, size=30), 0.2 * n_a
    out = st.bootstrap_many(
        {
            "beta_v": lambda s_v, n_v, **_: st.beta(s_v, n_v),
            "beta_a": lambda s_a, n_a, **_: st.beta(s_a, n_a),
        },
        {"s_v": s_v, "n_v": n_v, "s_a": s_a, "n_a": n_a},
        n_boot=300,
        seed=11,
    )
    assert out["beta_v"]["ci_lower"] < out["beta_v"]["estimate"] < out["beta_v"]["ci_upper"]
    assert 0.3 < out["beta_v"]["estimate"] < 0.7
    assert out["beta_a"]["estimate"] == pytest.approx(0.2)
    assert out["beta_v"]["n_boot"] == 300 and out["beta_v"]["unit"] == "pair_id"
    # 同じ indices を渡せば、同じ結果になる(添字の共有)
    idx = st.make_bootstrap_indices(30, 300, 11)
    again = st.bootstrap_many(
        {"beta_v": lambda s_v, n_v, **_: st.beta(s_v, n_v)},
        {"s_v": s_v, "n_v": n_v},
        indices=idx,
        n_boot=300,
        seed=11,
    )
    assert again["beta_v"]["ci_lower"] == pytest.approx(out["beta_v"]["ci_lower"])


def test_bootstrap_counts_undefined_replicates():
    x = np.array([0.0, 0.0, 0.0, 1.0])  # 再標本で n の二乗和が 0 になることがある

    def fn(n, s):
        return st.beta(s, n)

    out = st.bootstrap_many({"b": fn}, {"n": x, "s": x}, n_boot=400, seed=1)
    assert out["b"]["n_undefined"] > 0
    assert out["b"]["estimate"] == pytest.approx(1.0)


def test_bootstrap_validates_arguments():
    with pytest.raises(st.StatsError):
        st.bootstrap_many({"b": lambda x: 1.0}, {"x": [1.0, 2.0]}, level=1.5)
    with pytest.raises(st.StatsError):
        st.bootstrap_many({"b": lambda x, y: 1.0}, {"x": [1.0, 2.0], "y": [1.0]})
    with pytest.raises(st.StatsError):
        st.bootstrap_many(
            {"b": lambda x: 1.0}, {"x": [1.0, 2.0]}, indices=np.zeros((5, 3), dtype=int)
        )


def _small_problem():
    r = np.random.default_rng(5)
    n = r.normal(size=5)
    own = 0.6 * n + r.normal(scale=0.2, size=5)
    donors = r.normal(scale=0.3, size=(5, 2))
    return own, donors, n


def test_permutation_matches_full_enumeration_on_small_problem():
    own, donors, n = _small_problem()
    obs_e, null_e = st.enumerate_permutation_statistics(own, donors, n)  # 3^5 = 243 通り
    assert null_e.size == 243
    exact_p = float(np.mean(null_e >= obs_e))
    p = st.make_p_exploratory(own, donors, n, b_perm=200_000, seed=1, min_b_perm=100_000)
    assert p["statistic_observed"] == pytest.approx(obs_e)
    mc = (
        np.sum(st.permutation_statistics(own, donors, n, b_perm=200_000, seed=1)[1] >= obs_e) + 1
    ) / 200_001
    assert p["value"] == pytest.approx(mc)
    assert abs(p["value"] - exact_p) < 0.01


def test_permutation_is_reproducible_and_seed_dependent():
    own, donors, n = _small_problem()
    a = st.permutation_statistics(own, donors, n, b_perm=2000, seed=9)[1]
    b = st.permutation_statistics(own, donors, n, b_perm=2000, seed=9)[1]
    c = st.permutation_statistics(own, donors, n, b_perm=2000, seed=10)[1]
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_permutation_label_choice_is_uniform_and_null_mean_is_zero():
    own, donors, n = _small_problem()
    _, null = st.permutation_statistics(own, donors, n, b_perm=60_000, seed=2)
    # 全ラベルが交換可能なら、帰無分布の平均は 0(K+1 個から own を無作為に選ぶ)
    assert abs(null.mean()) < 0.02
    # 一様に選ばれていれば、全列挙の平均とも一致する
    _, null_e = st.enumerate_permutation_statistics(own, donors, n)
    assert null_e.mean() == pytest.approx(0.0, abs=1e-12)
    assert abs(null.var() - null_e.var()) / null_e.var() < 0.05


def test_permutation_p_is_never_zero_and_can_be_one_sided_extreme():
    n = np.linspace(-1, 1, 12)
    own = 5 * n  # donor より圧倒的に大きい効果
    donors = np.zeros((12, 3))
    p = st.make_p_exploratory(own, donors, n, b_perm=100_000, seed=3, min_b_perm=100_000)
    assert p["value"] > 0  # (b+1)/(B+1) なので 0 にならない
    assert p["value"] == pytest.approx(1 / 100_001)


def test_p_exploratory_carries_type_notes_and_enforces_floor():
    own, donors, n = _small_problem()
    p = st.make_p_exploratory(
        own, donors, n, b_perm=100_000, seed=1, min_b_perm=100_000, design={"label_unit": "pair"}
    )
    assert p["p_type"] == "exploratory" and p["design"] == {"label_unit": "pair"}
    assert p["B_perm"] == 100_000 and len(p["notes"]) == 3
    st.validate_p_exploratory(p)
    with pytest.raises(st.StatsError, match="下限"):
        st.make_p_exploratory(own, donors, n, b_perm=99_999, seed=1, min_b_perm=100_000)
    bad = dict(p, notes=p["notes"][:2])
    with pytest.raises(rec.RecordError, match="注記"):
        st.validate_p_exploratory(bad)
    with pytest.raises(rec.RecordError):
        st.validate_p_exploratory(dict(p, p_type="confirmatory"))
    broken = {k: v for k, v in p.items() if k != "seed"}
    with pytest.raises(rec.RecordError, match="seed"):
        st.validate_p_exploratory(broken)


def test_enumeration_has_a_size_guard():
    with pytest.raises(st.StatsError, match="列挙数"):
        st.enumerate_permutation_statistics(np.ones(30), np.ones((30, 4)), np.ones(30))


def test_holm_matches_statsmodels_and_is_display_only():
    for seed in range(20):
        r = np.random.default_rng(seed)
        ps = {
            f"c{i}": float(p) for i, p in enumerate(r.uniform(0, 0.2, size=int(r.integers(1, 9))))
        }
        out = st.holm_display(ps)
        names = list(ps)
        ref = multipletests([ps[k] for k in names], method="holm")[1]
        for k, v in zip(names, ref, strict=True):
            assert out["adjusted"][k] == pytest.approx(v)
    out = st.holm_display({"a": 0.001, "b": 0.02})
    assert out["comparison_family"] == "display_only"
    assert out["correction_method"] == "holm_display"
    assert out["adjusted"]["a"] == pytest.approx(0.002) and out["adjusted"]["b"] == pytest.approx(
        0.02
    )
    assert out["m"] == 2 and "確認的" in out["note"]


def test_module_cannot_emit_confirmatory_values():
    st.assert_confirmatory_free({"p": st.holm_display({"a": 0.01}), "n": [1, 2]})
    for word in rec.RESERVED_VERDICTS:
        with pytest.raises(rec.RecordError):
            st.assert_confirmatory_free({"x": {"verdict": word}})
    own, donors, n = _small_problem()
    p = st.make_p_exploratory(own, donors, n, b_perm=100_000, seed=1, min_b_perm=100_000)
    st.assert_confirmatory_free(p)  # 探索的 p 自体は予約語を含まない
