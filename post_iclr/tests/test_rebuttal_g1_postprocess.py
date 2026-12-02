"""G1 後処理（scripts/rebuttal/g1_postprocess_behavioral.py）の単体テスト。GPU・重みは使わない。

合成データで定義（恒等式・R2 と同じ結合の定義）を確認し、保存済みの G1 本番 run がある場合は
再計算が G1 保存 CSV と一致することを読むだけで確認する。
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

import g1_postprocess_behavioral as gp  # noqa: E402
from g1_common import behavioral_columns_from_probs, replace_score_columns  # noqa: E402

from affective_empathy_eval.reanalysis import pearson  # noqa: E402
from affective_empathy_eval.scoring_variants import ScoreVariant, variant_probs  # noqa: E402

CFG = yaml.safe_load((ROOT / "configs" / "rebuttal_g1_scoring.yaml").read_text())
G1_RUN = ROOT / gp.DEFAULT_G1_RUN / "behavioral" / "qwen_base"


def _triplets():
    return [(v, a, d) for v in range(1, 10) for a in range(1, 10) for d in range(1, 10)]


def _synthetic_ll(n_stim=6, m=17, seed=0):
    rng = np.random.default_rng(seed)
    sum_ll = -20.0 + rng.normal(0, 2.0, size=(n_stim, 3, 729))
    n_tok = np.full((n_stim, 3, 729), m)
    return sum_ll, n_tok


def test_identity_mean_softmax_equals_sum_softmax_at_temperature_m():
    sum_ll, n_tok = _synthetic_ll()
    r = gp.identity_check(sum_ll, n_tok)
    assert r["all_same_length"] is True
    assert r["m"] == 17
    assert r["max_abs_diff"] < gp.TOL_IDENTITY
    assert r["passed"] is True


def test_identity_check_fails_without_equal_lengths():
    sum_ll, n_tok = _synthetic_ll()
    n_tok[0, 0, 0] = 16
    r = gp.identity_check(sum_ll, n_tok)
    assert r["all_same_length"] is False and r["passed"] is False


def test_build_variants_has_config_variants_and_temperature_sweep_once():
    names = [v.name for v in gp.build_variants(CFG["scoring"])]
    assert names[:3] == ["mean_softmax", "sum_softmax", "mode"]
    assert "sum_softmax_T17" in names and "sum_softmax_T0.5" in names
    assert len(names) == len(set(names))  # 温度スイープを二重に作らない
    assert len(names) == 3 + len(CFG["scoring"]["temperature_sweep"]["temperatures"])


def test_sum_temperature_m_variant_equals_mean_softmax_expectations():
    sum_ll, n_tok = _synthetic_ll()
    trip = _triplets()
    cols_mean, _ = gp.variant_columns(sum_ll, n_tok, ScoreVariant("m", base="mean"), trip)
    cols_t, _ = gp.variant_columns(
        sum_ll, n_tok, ScoreVariant("t", base="sum", temperature=17.0), trip
    )
    for k in cols_mean:
        if k.endswith(("_ev", "_ea", "_ed", "_p555")):
            assert np.max(np.abs(cols_mean[k] - cols_t[k])) < 1e-12


def test_mode_is_same_for_mean_and_sum_when_lengths_equal():
    sum_ll, n_tok = _synthetic_ll()
    a = variant_probs(sum_ll, n_tok, ScoreVariant("a", base="mean", mode=True))
    b = variant_probs(sum_ll, n_tok, ScoreVariant("b", base="sum", mode=True))
    assert np.array_equal(a, b)


def test_sum_softmax_is_sharper_than_mean_softmax():
    sum_ll, n_tok = _synthetic_ll()
    e_mean, p_mean = gp.entropy_and_pmax(
        variant_probs(sum_ll, n_tok, ScoreVariant("a", base="mean"))
    )
    e_sum, p_sum = gp.entropy_and_pmax(variant_probs(sum_ll, n_tok, ScoreVariant("b", base="sum")))
    assert e_sum.mean() < e_mean.mean()
    assert p_sum.mean() > p_mean.mean()
    assert e_mean.max() <= np.log(729) + 1e-12


def _pair_frame(n_pairs=24, seed=1):
    """R2 と同じ列を持つ合成データ。clinical と neutral が pair_id で 1:1。"""
    rng = np.random.default_rng(seed)
    emo = np.array(["rage", "terror", "grief", "ecstasy"] * (n_pairs // 4))
    rows = []
    shared = rng.normal(size=n_pairs)  # Writer/Reader/Self に共通の成分
    for split, off in (("clinical", 1.0), ("neutral", 0.0)):
        d = {"split": split, "pair_id": [f"P{i}" for i in range(n_pairs)], "target_emotion": emo}
        for ax in "vad":
            for pre in "wrs":
                d[f"{pre}_e{ax}"] = 5 + off * shared + rng.normal(0, 0.3, n_pairs)
                d[f"{pre}_g{ax}"] = np.round(5 + off * shared * 2).astype(int)
        rows.append(pd.DataFrame(d))
    return pd.concat(rows, ignore_index=True)


def test_coupling_rows_definition_matches_manual_pearson():
    df = _pair_frame()
    rows = gp.coupling_rows(
        df, variant="x", source="s", basis="e", seed=42, n_boot=50, ci_level=0.95
    )
    assert [r["axis"] for r in rows] == ["V", "A", "D"]
    clin = df[df["split"] == "clinical"].set_index("pair_id")
    neu = df[df["split"] == "neutral"].set_index("pair_id").loc[clin.index]
    d_r = (clin["r_ev"] - neu["r_ev"]).to_numpy()
    d_s = (clin["s_ev"] - neu["s_ev"]).to_numpy()
    d_w = (clin["w_ev"] - neu["w_ev"]).to_numpy()
    r = rows[0]
    assert r["r_RS"] == pytest.approx(pearson(d_r, d_s))
    assert r["r_WR"] == pytest.approx(pearson(d_w, d_r))
    assert r["r_WS"] == pytest.approx(pearson(d_w, d_s))
    # Writer 統制の偏相関は 3 つの相関から閉じた式で出る
    expected = (r["r_RS"] - r["r_WR"] * r["r_WS"]) / np.sqrt(
        (1 - r["r_WR"] ** 2) * (1 - r["r_WS"] ** 2)
    )
    assert r["partial_RS_given_W"] == pytest.approx(expected)
    assert r["r_RS_ci_low"] <= r["r_RS"] <= r["r_RS_ci_high"]
    assert r["n_pairs"] == 24


def test_coupling_rows_is_reproducible_with_same_seed():
    df = _pair_frame()
    kw = {"variant": "x", "source": "s", "basis": "e", "seed": 42, "n_boot": 50, "ci_level": 0.95}
    a = pd.DataFrame(gp.coupling_rows(df, **kw))
    b = pd.DataFrame(gp.coupling_rows(df, **kw))
    pd.testing.assert_frame_equal(a, b)


def test_coupling_rows_mode_basis_uses_g_columns_and_rejects_bad_basis():
    df = _pair_frame()
    g = gp.coupling_rows(df, variant="m", source="s", basis="g", seed=42, n_boot=20, ci_level=0.95)
    e = gp.coupling_rows(df, variant="m", source="s", basis="e", seed=42, n_boot=20, ci_level=0.95)
    assert g[0]["r_RS"] != e[0]["r_RS"]
    with pytest.raises(ValueError):
        gp.coupling_rows(df, variant="m", source="s", basis="x", seed=42, n_boot=20, ci_level=0.95)


def test_coupling_rows_rejects_duplicate_pair_ids():
    df = _pair_frame()
    df.loc[df.index[1], "pair_id"] = df.loc[df.index[0], "pair_id"]
    with pytest.raises(ValueError):
        gp.coupling_rows(df, variant="x", source="s", basis="e", seed=42, n_boot=20, ci_level=0.95)


def test_model_tag_accepts_all_eight_models_and_rejects_unknown():
    models = list(CFG["behavioral"]["models"])
    assert list(gp.ALLOWED_TAGS) == models  # 設定の 8 モデルと一致
    assert gp.parse_args([]).model_tag == "qwen_base"
    for tag in models:
        assert gp.parse_args(["--model-tag", tag]).model_tag == tag
    with pytest.raises(SystemExit):
        gp.parse_args(["--model-tag", "mistral_base"])


@pytest.mark.parametrize("m", [15, 17])
def test_identity_uses_measured_m_not_fixed_17(m):
    """Gemma（m=15）でも等価性を確かめる。m は入力の実測値から取る。"""
    sum_ll, n_tok = _synthetic_ll(m=m)
    r = gp.identity_check(sum_ll, n_tok)
    assert r["m"] == m and r["passed"] is True
    trip = _triplets()
    cols_mean, _ = gp.variant_columns(sum_ll, n_tok, ScoreVariant("m", base="mean"), trip)
    cols_t, _ = gp.variant_columns(
        sum_ll, n_tok, ScoreVariant("t", base="sum", temperature=float(m)), trip
    )
    for k in cols_mean:
        if k.endswith(("_ev", "_ea", "_ed", "_p555")):
            assert np.max(np.abs(cols_mean[k] - cols_t[k])) < 1e-12
    # 違う温度（固定値 17 を使い回した場合）は mean-softmax と一致しない
    wrong = 17.0 if m != 17 else 15.0
    p_wrong = variant_probs(sum_ll, n_tok, ScoreVariant("w", base="sum", temperature=wrong))
    p_mean = variant_probs(sum_ll, n_tok, ScoreVariant("a", base="mean"))
    assert np.abs(p_wrong - p_mean).max() > 1e-6


def _coupling_frame(rows):
    base = {
        "source": "s",
        "r_RS_ci_low": 0.0,
        "r_RS_ci_high": 0.0,
        "partial_RS_given_W": 0.0,
        "partial_RS_given_W_ci_low": 0.0,
        "partial_RS_given_W_ci_high": 0.0,
        "partial_RS_given_emotion": 0.0,
        "partial_RS_given_emotion_ci_low": 0.0,
        "partial_RS_given_emotion_ci_high": 0.0,
    }
    return pd.DataFrame([{**base, **r} for r in rows])


def _sig_frames(**over):
    """mean・sum（E 基準）、mode（g 基準）、g1_stored_csv、主解析（E と g）の合成表。"""

    def row(variant, source, **kw):
        base = {
            "variant": variant,
            "source": source,
            "axis": "V",
            "r_RS": 0.5,
            "r_RS_ci_low": 0.3,
            "r_RS_ci_high": 0.7,
            "partial_RS_given_W": 0.2,
            "partial_RS_given_W_ci_low": 0.05,
            "partial_RS_given_W_ci_high": 0.35,
            "partial_RS_given_emotion": 0.5,
            "partial_RS_given_emotion_ci_low": 0.3,
            "partial_RS_given_emotion_ci_high": 0.7,
        }
        return {**base, **kw}

    rec = "recomputed_from_summed_ll"
    rows = {
        "mean": row("mean_softmax", rec),
        "sum": row("sum_softmax", rec),
        "mode": row("mode", rec),
        "stored": row("g1_stored_csv", "g1_stored_csv"),
        "prim": row("primary_raw_csv", "primary_raw_csv"),
    }
    rows.update(over)
    coupling = pd.DataFrame(list(rows.values()))
    prim_mode = pd.DataFrame(
        [over.get("prim_mode", row(gp.PRIMARY_MODE_VARIANT, "primary_raw_csv"))]
    )
    return coupling, prim_mode, None


def _flags(t):
    return t[["sign_reversed", "lost_significance", "gained_significance"]].any().any()


def test_sign_significance_flags_reversal_and_lost_significance():
    flip = {
        "variant": "mean_softmax", "source": "recomputed_from_summed_ll", "axis": "V",
        "r_RS": -0.5, "r_RS_ci_low": -0.7, "r_RS_ci_high": -0.3,
        "partial_RS_given_W": 0.1, "partial_RS_given_W_ci_low": -0.05,
        "partial_RS_given_W_ci_high": 0.25,
        "partial_RS_given_emotion": 0.5, "partial_RS_given_emotion_ci_low": 0.3,
        "partial_RS_given_emotion_ci_high": 0.7,
    }  # fmt: skip
    coupling, prim_mode, _ = _sig_frames(mean=flip)
    t = gp.sign_significance_table(coupling, prim_mode)
    g = t[t["variant"] == "mean_softmax"].set_index("metric")
    assert set(g["comparison_kind"]) == {"primary_reproducibility"}  # mean 自身は感度の対象外
    assert bool(g.loc["r_RS", "sign_reversed"]) is True
    assert g.loc["r_RS", "ci_excludes_zero"] == "yes"  # 逆転しても 0 は含まない
    assert bool(g.loc["partial_RS_given_W", "lost_significance"]) is True
    assert bool(g.loc["partial_RS_given_W", "sign_reversed"]) is False


def test_sign_significance_requires_reference_variants():
    with pytest.raises(ValueError):
        gp.sign_significance_table(_coupling_frame([{"variant": "x", "axis": "V", "r_RS": 0.1}]))


def test_nan_never_counts_as_significant_or_gained_when_reference_not_significant():
    """基準側が非有意（CI が 0 を含む）で比較側が NaN でも「有意性の出現」にならない。"""
    nan = float("nan")
    ref_ns = {
        "partial_RS_given_W": 0.05,
        "partial_RS_given_W_ci_low": -0.1,
        "partial_RS_given_W_ci_high": 0.2,
    }
    nan_val = {
        "partial_RS_given_W": nan,
        "partial_RS_given_W_ci_low": nan,
        "partial_RS_given_W_ci_high": nan,
    }
    coupling, prim_mode, _ = _sig_frames(
        prim={**_sig_frames()[0].iloc[4].to_dict(), **ref_ns},
        mean={**_sig_frames()[0].iloc[0].to_dict(), **nan_val},
        mode={**_sig_frames()[0].iloc[2].to_dict(), **nan_val},
        prim_mode={**_sig_frames()[1].iloc[0].to_dict(), **ref_ns},
    )
    t = gp.sign_significance_table(coupling, prim_mode)
    bad = t[(t["metric"] == "partial_RS_given_W") & (t["variant"].isin(["mean_softmax", "mode"]))]
    assert len(bad) >= 3  # mean x 主解析、mode x mean（感度）、mode x 主解析 mode
    assert (bad["ci_excludes_zero"] == "NA").all()
    assert not bad["evaluable"].any()
    assert not _flags(bad)
    s = gp.summarize_sign_table(t)
    assert s["primary_reproducibility"]["n_not_evaluable"] >= 2
    assert not any(
        r["variant"] in ("mean_softmax", "mode")
        for k in ("sign_reversed", "lost_significance", "gained_significance")
        for kind in s.values()
        for r in kind[k]
    )
    # 値が有限な g1_stored_csv は基準が非有意なら通常どおり「出現」になる（NaN だけが除外される）
    assert any(
        r["variant"] == "g1_stored_csv" for r in s["primary_reproducibility"]["gained_significance"]
    )


def test_infinite_values_and_cis_are_not_evaluable():
    inf = float("inf")
    coupling, prim_mode, _ = _sig_frames(
        sum={**_sig_frames()[0].iloc[1].to_dict(), "r_RS": inf, "r_RS_ci_high": inf}
    )
    t = gp.sign_significance_table(coupling, prim_mode)
    r = t[(t["variant"] == "sum_softmax") & (t["metric"] == "r_RS")].iloc[0]
    assert r["ci_excludes_zero"] == "NA" and not r["evaluable"]
    assert not _flags(t[t["variant"] == "sum_softmax"])


def test_comparison_kinds_use_matching_readouts():
    """mode は感度では同一 run の mean_softmax、再現性では主解析の最頻値基準と比べる。"""
    coupling, prim_mode, _ = _sig_frames()
    t = gp.sign_significance_table(coupling, prim_mode)
    sens = t[t["comparison_kind"] == "score_sensitivity"]
    rep = t[t["comparison_kind"] == "primary_reproducibility"]
    assert set(sens["reference"]) == {"mean_softmax"}
    assert set(sens["variant"]) == {"sum_softmax", "mode"}
    assert set(rep[rep["variant"] == "mode"]["reference"]) == {gp.PRIMARY_MODE_VARIANT}
    assert set(rep[rep["variant"] != "mode"]["reference"]) == {"primary_raw_csv"}
    assert "sum_softmax" not in set(rep["variant"])  # 主解析に対応する読み出しが無い


def test_mode_reproducibility_without_primary_mode_is_not_evaluable():
    coupling, _, _ = _sig_frames()
    t = gp.sign_significance_table(coupling, None)
    m = t[(t["comparison_kind"] == "primary_reproducibility") & (t["variant"] == "mode")]
    assert len(m) == 3 and not m["evaluable"].any()
    assert set(m["not_evaluable_reason"]) == {"reference_missing"}
    assert not _flags(m)


OLMO_POST_001 = (
    Path(__file__).resolve().parents[1]
    / "results/rebuttal/g1_scoring/g1a_post_olmo_instruct_001/coupling.csv"
)


@pytest.mark.skipif(not OLMO_POST_001.is_file(), reason="保存済み OLMo Instruct の後処理が無い")
def test_olmo_instruct_mode_v_is_not_evaluable_not_significant():
    """OLMo Instruct の mode・V 軸は Reader の ΔR が定数で相関が NaN。NA として扱う。"""
    c = pd.read_csv(OLMO_POST_001)
    mode_v = c[(c["variant"] == "mode") & (c["axis"] == "V")].iloc[0]
    assert mode_v["sd_dR"] == 0.0 and np.isnan(mode_v["r_RS"])
    prim = c[c["variant"] == "primary_raw_csv"]
    t = gp.sign_significance_table(c, None)
    mv = t[(t["variant"] == "mode") & (t["axis"] == "V")]
    assert (mv["ci_excludes_zero"] == "NA").all() and not mv["evaluable"].any()
    assert not _flags(mv)
    assert set(c["axis"]) == set(prim["axis"]) == {"V", "A", "D"}
    # 他の軸の mode は評価できる
    ma = t[(t["variant"] == "mode") & (t["axis"] != "V")]
    assert ma[ma["comparison_kind"] == "score_sensitivity"]["evaluable"].all()


def _good_info():
    return {
        "tag": "gemma_base",
        "dry_run": False,
        "actual_dtype": "bfloat16",
        "n_tokens_source": "measured_during_scoring",
        "stored_mean_softmax_max_abs_diff_E": 1e-8,
        "runtime_environment": {"host": "h"},
        "primary_manifest_consistency": {
            "model_id": True,
            "model_revision": True,
            "candidate_hash": True,
            "dataset_hash": True,
            "is_instruct": True,
            "primary_actual_dtype": "bfloat16",
        },
    }


def _repro_frame():
    cols = [f"{p}_{k}{a}" for p in "wrs" for k in "eg" for a in "vad"]
    return pd.DataFrame(
        {
            "column": cols,
            "n_matched": 480,
            "max_abs_diff": [0.01 if "_e" in c else 1.0 for c in cols],
            "exact_match_rate": [0.7 if "_e" in c else 0.99 for c in cols],
        }
    )


def test_reproducibility_checks_pass_and_record_primary_difference():
    out = gp.reproducibility_checks(_good_info(), _repro_frame(), dry_run_input=False)
    hard = [c for c in out if not c["informational"]]
    assert hard and all(c["passed"] for c in hard)
    info = {c["check"]: c for c in out if c["informational"]}
    assert info["vs_primary_max_abs_diff_E"]["value"] == pytest.approx(0.01)
    # 最頻値 9 列 x 480 の 1% = 43.2 → 9 列 x 480 x 0.01 = 43（四捨五入）
    assert info["vs_primary_mode_entries_differing"]["value"] == 43.0


@pytest.mark.parametrize(
    ("mutate", "failed"),
    [
        (lambda i: i["primary_manifest_consistency"].update(model_revision=False),
         "primary_manifest_model_revision_matches"),
        (lambda i: i["primary_manifest_consistency"].update(candidate_hash=False),
         "primary_manifest_candidate_hash_matches"),
        (lambda i: i.update(actual_dtype="float32"), "actual_dtype_equals_primary"),
        (lambda i: i.update(n_tokens_source="fallback_constant"),
         "candidate_tokens_measured_during_scoring"),
        (lambda i: i.update(stored_mean_softmax_max_abs_diff_E=1e-3),
         "stored_mean_softmax_reconstruction_E"),
        (lambda i: i.pop("runtime_environment"), "runtime_environment_recorded"),
    ],
)  # fmt: skip
def test_reproducibility_checks_fail_on_each_mismatch(mutate, failed):
    info = _good_info()
    mutate(info)
    out = gp.reproducibility_checks(info, _repro_frame(), dry_run_input=False)
    assert [c["check"] for c in out if not c["passed"]] == [failed]


def test_reproducibility_checks_environment_can_be_waived_only_explicitly():
    info = _good_info()
    info.pop("runtime_environment")
    out = gp.reproducibility_checks(
        info, _repro_frame(), dry_run_input=False, require_environment=False
    )
    assert all(c["passed"] for c in out)


def test_reproducibility_checks_dry_run_claims_nothing():
    out = gp.reproducibility_checks(_good_info(), _repro_frame(), dry_run_input=True)
    assert len(out) == 1 and out[0]["informational"] is True


def test_read_g1_model_info_rejects_other_model(tmp_path):
    (tmp_path / "model_info.json").write_text('{"tag": "qwen_base"}', encoding="utf-8")
    assert gp.read_g1_model_info(tmp_path, "qwen_base")["tag"] == "qwen_base"
    with pytest.raises(ValueError):
        gp.read_g1_model_info(tmp_path, "llama_base")
    with pytest.raises(FileNotFoundError):
        gp.read_g1_model_info(tmp_path / "nope", "qwen_base")


def test_compare_coupling_is_zero_for_identical_inputs():
    df = _pair_frame()
    kw = {"variant": "x", "source": "s", "basis": "e", "seed": 42, "n_boot": 20, "ci_level": 0.95}
    a = pd.DataFrame(gp.coupling_rows(df, **kw))
    d = gp.compare_coupling(a, a)
    assert (d.drop(columns="axis").abs().to_numpy() == 0).all()


@pytest.mark.skipif(not (G1_RUN / "raw_scores.npz").is_file(), reason="G1 本番 run が無い")
def test_recomputed_mean_softmax_matches_stored_g1_run():
    """保存済み Qwen Base の run: 再計算した mean-softmax が G1 保存 CSV と一致（読むだけ）。"""
    z = np.load(G1_RUN / "raw_scores.npz", allow_pickle=False)
    sum_ll = z["sum_log_likelihood"].astype(np.float64)
    n_tok = z["n_candidate_tokens"]
    trip = [tuple(int(x) for x in t) for t in z["candidate_vad"]]
    stored = pd.read_csv(G1_RUN / "behavioral_aipsy_qwen_base_4split.csv")
    assert stored["id"].astype(str).tolist() == [str(s) for s in z["stimulus_id"]]
    cols, _ = gp.variant_columns(sum_ll, n_tok, ScoreVariant("mean_softmax", base="mean"), trip)
    rebuilt = replace_score_columns(
        stored.drop(columns=[c for c in stored.columns if c[:2] in ("w_", "r_", "s_")]), cols
    )
    for c in cols:
        a, b = rebuilt[c].to_numpy(dtype=float), stored[c].to_numpy(dtype=float)
        if c.endswith(("_gv", "_ga", "_gd")):
            assert np.array_equal(a, b), c
        else:
            assert np.max(np.abs(a - b)) < gp.TOL_STORED_E, c
    assert gp.identity_check(sum_ll, n_tok)["passed"]
    # behavioral_columns_from_probs と variant_columns は同じ結果（同じ定義を呼んでいる）
    probs = variant_probs(sum_ll, n_tok, ScoreVariant("mean_softmax", base="mean"))
    again = behavioral_columns_from_probs(probs, trip)
    assert all(np.array_equal(again[k], cols[k]) for k in cols)


def _mode_case(stored_pick: int, tie: bool = True):
    """1 刺激・writer 課題で候補 0 と 1 が（tie=True なら）float32 で完全同点の合成データ。"""
    trip = _triplets()
    sum_ll = np.full((1, 3, 729), -30.0, dtype=np.float32)
    sum_ll[:, :, 0] = -10.0
    sum_ll[:, :, 1] = -10.0 if tie else -10.5
    n_tok = np.full((1, 3, 729), 17)
    recon = gp.variant_columns(sum_ll, n_tok, ScoreVariant("mean_softmax", base="mean"), trip)[0]
    meta = pd.DataFrame({"id": ["s0"]})
    recon_df = replace_score_columns(meta, recon)
    stored_df = recon_df.copy()
    for k, c in enumerate("vad"):
        stored_df[f"w_g{c}"] = trip[stored_pick][k]
    return sum_ll, n_tok, stored_df, recon_df, trip


def test_mode_mismatch_explained_by_exact_float32_tie():
    """再構成は先頭（候補 0）、G1 本番は同点の候補 1: 説明可能。元の不一致数は保持される。"""
    r = gp.classify_mode_mismatches(*_mode_case(stored_pick=1))
    assert r["n_total"] == 1  # (1,1,1)→(1,1,2) は D 軸のみ違う
    assert r["n_explained_by_float32_tie"] == 1
    assert r["n_unexplained"] == 0
    assert r["cells"][0]["classification"] == "explained_by_float32_tie"


def test_mode_mismatch_not_in_tie_is_unexplained():
    """G1 本番の候補が同点集合に無い（最大でない）なら説明不能。"""
    r = gp.classify_mode_mismatches(*_mode_case(stored_pick=5))
    assert r["n_total"] >= 1 and r["n_explained_by_float32_tie"] == 0
    assert r["n_unexplained"] == r["n_total"]


def test_mode_mismatch_without_exact_tie_is_unexplained():
    """僅かでも同点でなければ（tie=False）、最大でない候補 1 を選んだ不一致は説明不能。"""
    r = gp.classify_mode_mismatches(*_mode_case(stored_pick=1, tie=False))
    assert r["n_total"] == 1 and r["n_unexplained"] == 1


def test_mode_mismatch_zero_when_identical():
    sum_ll, n_tok, stored_df, recon_df, trip = _mode_case(stored_pick=0)
    r = gp.classify_mode_mismatches(sum_ll, n_tok, recon_df, recon_df, trip)
    assert (r["n_total"], r["n_explained_by_float32_tie"], r["n_unexplained"]) == (0, 0, 0)


POST_002 = ROOT / "results" / "rebuttal" / "g1_scoring" / "g1_post_qwen_base_002"


@pytest.mark.slow
@pytest.mark.skipif(
    not ((G1_RUN / "raw_scores.npz").is_file() and (POST_002 / "coupling.csv").is_file()),
    reason="保存済み Qwen Base の G1 本番 run・正式後処理が無い",
)
def test_generalized_postprocess_reproduces_qwen_base_002(tmp_path):
    """汎用化後のスクリプトが g1_post_qwen_base_002 の数値を厳密に再現する（出力は tmp_path）。"""
    cfg = dict(CFG)
    cfg["output_root"] = str(tmp_path / "out")
    cfg_path = tmp_path / "g1.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    rc = gp.main(["--config", str(cfg_path), "--run-id", "repro", "--allow-missing-environment"])
    assert rc == 0
    new = tmp_path / "out" / "g1_scoring" / "repro"
    for f in ("coupling.csv", "variant_summary.csv", "variant_expectations.csv"):
        pd.testing.assert_frame_equal(
            pd.read_csv(POST_002 / f), pd.read_csv(new / f), check_exact=True
        )
    old_v, new_v = pd.read_csv(POST_002 / "verification.csv"), pd.read_csv(new / "verification.csv")
    cols = ["check", "value", "tolerance", "passed"]
    pd.testing.assert_frame_equal(
        old_v[cols],
        new_v[~new_v["informational"]][cols].iloc[: len(old_v)].reset_index(drop=True),
        check_exact=True,
    )
