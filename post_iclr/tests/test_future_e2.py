"""E2（状態数を絞った感度分析）のテスト。

CPU のみ・合成データ。EmoBank の実データは使わない（U13）。
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts" / "future"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import e2_precheck as pre  # noqa: E402
import e2_state_space as e2  # noqa: E402

from affective_empathy_eval import future_prereg as fp  # noqa: E402
from affective_empathy_eval import state_space as ss  # noqa: E402
from affective_empathy_eval.statistics import compute_correlation_bootstrap_ci  # noqa: E402

CFG = yaml.safe_load((ROOT / "configs" / "future_e2_state_space.yaml").read_text("utf-8"))
SPEC = CFG["spec"]
RNG = np.random.default_rng(0)
# ブートストラップの回数・seed・水準は既定値を持たない（R-07）。設定の値を渡す
_DB = SPEC["comparison"]["difference_ci"]
BOOT_KW = {"n_boot": _DB["n_boot"], "seed": _DB["seed"], "level": _DB["level"]}
_IDB = SPEC["identifiability"]["bootstrap"]
IDENT_KW = {
    "n_boot": _IDB["n_boot"],
    "seed": _IDB["seed"],
    "level": _IDB["level"],
    "one_sided_percentile": float(SPEC["identifiability"]["null_percentile"]),
}


# ---------------------------------------------------------------- U1: 制限と再正規化
def test_candidate_order_matches_the_library_builders():
    from affective_empathy_eval.likelihood import build_va_candidates, build_vad_candidates

    assert [c["json_str"] for c in ss.va_candidates()] == [
        c["json_str"] for c in build_va_candidates()
    ]
    assert [c["json_str"] for c in ss.vad_candidates()] == [
        c["json_str"] for c in build_vad_candidates()
    ]


def test_restricted_lattices_are_subsets_with_expected_sizes_and_values():
    cands = ss.vad_candidates()
    i5, i3 = ss.restricted_index("vad125_restricted"), ss.restricted_index("vad27_restricted")
    assert len(i5) == 125 and len(i3) == 27
    assert set(i3) <= set(i5)
    for i in i5:
        assert {cands[i]["valence"], cands[i]["arousal"], cands[i]["dominance"]} <= {1, 3, 5, 7, 9}
    for i in i3:
        assert {cands[i]["valence"], cands[i]["arousal"], cands[i]["dominance"]} <= {1, 5, 9}
    assert list(i5) == sorted(i5)  # 元の順序のまま


def test_renormalization_matches_hand_computation_and_equals_restricted_softmax_mass():
    m = RNG.normal(-3.0, 0.5, size=729)
    idx = ss.restricted_index("vad125_restricted")
    p_sub = ss.softmax_over(m, idx)
    assert p_sub.sum() == pytest.approx(1.0)
    manual = np.exp(m[idx] - m[idx].max())
    manual /= manual.sum()
    assert np.allclose(p_sub, manual)
    p729 = ss.softmax_over(m)  # 729 の Softmax を S に限って割り直した値と同一
    assert np.allclose(p_sub, p729[idx] / p729[idx].sum())


def test_expected_values_use_the_original_1_to_9_values():
    cands = ss.vad_candidates()
    idx = ss.restricted_index("vad27_restricted", cands)
    m = np.zeros(729)  # 一様 → S の中の値の平均
    p = ss.softmax_over(m, idx)
    ev = ss.expected_axis(p, ss.axis_values(cands, "valence", idx))
    assert ev == pytest.approx(np.mean([1, 5, 9]))  # 1〜3 に付け替えた値（2）ではない


def test_restricted_names_and_wording_guard():
    assert all(s.endswith("_restricted") for s in ss.RESTRICTED_LEVELS)
    assert "va81" in ss.SPACES and "vad729" in ss.SPACES
    assert set(SPEC["restriction"]["names_forbidden_in_reports"]) == {"5段階", "3段階で再測定"}
    assert SPEC["restriction"]["kind"] == "lattice_subset_of_vad729"
    res_text = json.dumps(e2.analyze_variant(*_synthetic(n=30)[:2], SPEC), ensure_ascii=False)
    assert "5段階" not in res_text and "3段階で再測定" not in res_text


# ---------------------------------------------------------------- U3: H と D
def test_entropy_and_discriminability_basic_properties():
    u = np.full(729, 1 / 729)
    assert ss.h_norm(u) == pytest.approx(1.0) and ss.discriminability(u) == pytest.approx(0.0)
    peaked = np.zeros(81)
    peaked[3] = 1.0
    assert ss.h_norm(peaked) == pytest.approx(0.0) and ss.discriminability(peaked) == pytest.approx(
        1.0
    )
    p = ss.softmax_over(RNG.normal(size=(5, 125)))
    assert np.allclose(ss.discriminability(p), 1.0 - ss.h_norm(p))


def test_threshold_is_the_95th_percentile_of_d_not_a_quantile_of_h():
    d_null = np.abs(RNG.normal(0.01, 0.005, size=500))
    tau = ss.null_threshold_d(d_null)
    assert tau == pytest.approx(np.percentile(d_null, 95))
    h_null = 1.0 - d_null
    assert tau == pytest.approx(1.0 - np.percentile(h_null, 5))  # 数値的に同じ量（向きが逆）
    out = ss.identifiability_verdict(d_null, d_null + 0.5, **IDENT_KW)
    assert "tau_d" in out and not any(k.startswith("tau_h") or "h_quantile" in k for k in out)


def test_identifiability_requires_ci_lower_above_tau_strictly():
    d_null = np.abs(RNG.normal(0.01, 0.005, size=500))
    strong = ss.identifiability_verdict(d_null, np.full(192, 0.5), **IDENT_KW)
    assert strong["satisfied"] is True and strong["ci_lower"] > strong["tau_d"]
    weak = ss.identifiability_verdict(d_null, d_null[:192], **IDENT_KW)  # 帰無と同じ分布
    assert weak["satisfied"] is False
    # 区間の上端だけが閾値を超える場合は満たさない（下限を使う）
    med, lo, hi = ss.bootstrap_median_ci(np.r_[np.full(96, 0.0), np.full(96, 1.0)], **BOOT_KW)
    assert lo <= 0.5 <= hi


def test_degenerate_null_is_not_evaluable():
    out = ss.identifiability_verdict(np.full(100, 0.01), np.full(50, 0.5), **IDENT_KW)
    assert out["not_evaluable"] is True and out["satisfied"] is None


# ---------------------------------------------------------------- U3: 対照の生成
POOL = [f"sentence number {i} about nothing in particular here" for i in range(40)]


def test_control_texts_are_deterministic_and_length_matched():
    wcs = [74, 100, 163]
    a = ss.build_control_texts(POOL, wcs, 30, seed=42)
    b = ss.build_control_texts(POOL, wcs, 30, seed=42)
    c = ss.build_control_texts(POOL, wcs, 30, seed=43)
    assert a == b and a != c
    assert {len(t.split()) for t in a} <= set(wcs)
    pool_words = {w for s in POOL for w in s.split()}
    assert all(set(t.split()) <= pool_words for t in a)  # 語の集合は素材のもの


def test_word_order_is_shuffled():
    t = ss.build_control_texts(["a b c d e f g h i j"], [10], 5, seed=1)
    assert all(sorted(x.split()) == sorted("a b c d e f g h i j".split()) for x in t)
    assert any(x != "a b c d e f g h i j" for x in t)


def test_controls_overlapping_with_aipsy_are_stopped_by_the_independence_check():
    aipsy = [{"pair_id": "P1", "text": "alpha beta gamma delta epsilon zeta eta theta"}]
    ctl = ["alpha beta gamma delta epsilon zeta eta theta"]
    o = fp.text_overlap(ctl, [r["text"] for r in aipsy])
    assert o["exact"] == 1  # 重なりがあれば停止の対象


def test_emobank_pool_is_refused_until_license_is_confirmed():
    pool = SPEC["null_controls"]["pool"]
    assert pool["source_path"] is None and pool["license_confirmed"] is False
    with pytest.raises(fp.PreregError):
        fp.assert_source_allowed("v1/data/processed/stimuli_vad_3way.csv", pool)
    with pytest.raises(fp.PreregError):
        e2.main(["make-controls", "--run-id", "e2_ctl_001"])  # 素材未設定で停止（書き込みなし）


# ---------------------------------------------------------------- U5: 相関と同値性
def test_delta_coupling_matches_the_primary_analysis_function():
    x, y = RNG.normal(size=80), RNG.normal(size=80)
    assert ss.delta_coupling(x, y) == compute_correlation_bootstrap_ci(x, y, method="pearson")


def test_paired_difference_shares_indices():
    x, y = RNG.normal(size=60), RNG.normal(size=60)
    d = ss.paired_corr_diff_ci(x, y, x, y, **BOOT_KW)
    assert (
        d["diff"] == 0.0 and d["ci_lower"] == 0.0 and d["ci_upper"] == 0.0
    )  # 添字共有なら差は常に 0
    z = RNG.normal(size=60)
    assert ss.paired_corr_diff_ci(x, y, x, z, **BOOT_KW)["ci_upper"] != 0.0


def ci(lo, hi):
    return {"ci_lower": lo, "ci_upper": hi, "diff": (lo + hi) / 2}


def test_equivalence_requires_whole_interval_inside_delta():
    assert ss.equivalence_verdict(ci(-0.05, 0.06), 0.10)["robust"] is True
    # 0 を含んでいても、上端が δ を超えれば頑健としない
    v = ss.equivalence_verdict(ci(-0.04, 0.13), 0.10)
    assert v["robust"] is False and v["within_delta"] is False
    # 区間が広すぎて収まらない場合も「頑健でない」（差がないとは言わない）
    assert ss.equivalence_verdict(ci(-0.30, 0.30), 0.10)["robust"] is False
    # ちょうど端は収まる
    assert ss.equivalence_verdict(ci(-0.10, 0.10), 0.10)["robust"] is True
    assert (
        ss.equivalence_verdict({"ci_lower": math.nan, "ci_upper": math.nan}, 0.1)["robust"] is False
    )


def test_sign_condition_applies_only_when_reference_ci_excludes_zero():
    inside = ci(-0.02, 0.02)
    flip = ss.equivalence_verdict(inside, 0.10, r_ref_ci=(0.5, 0.7), r_s=-0.1, r_ref=0.6)
    assert flip["sign_required"] and flip["robust"] is False
    near_zero = ss.equivalence_verdict(inside, 0.10, r_ref_ci=(-0.1, 0.2), r_s=-0.05, r_ref=0.05)
    assert near_zero["sign_required"] is False and near_zero["robust"] is True


def test_judgment_labels_are_only_two_and_never_claim_validity():
    assert ss.JUDGMENT_LABELS == ("基準の範囲で矛盾なし", "未確認")
    assert ss.overall_judgment(True, True) == "基準の範囲で矛盾なし"
    assert ss.overall_judgment(True, False) == "未確認"
    assert ss.overall_judgment(False, True) == "未確認"


# ---------------------------------------------------------------- 結合（合成）
def _synthetic(n=40, signal=1.0, seed=3):
    rng = np.random.default_rng(seed)
    base729 = rng.normal(-3, 0.3, size=(n, 2, 2, 729))
    base81 = rng.normal(-3, 0.3, size=(n, 2, 2, 81))
    cv, ca = ss.vad_candidates(), ss.va_candidates()
    vv = np.array([c["valence"] for c in cv])
    va = np.array([c["valence"] for c in ca])
    amp = rng.normal(size=n)  # ペアごとの共通の変位 → Reader と Self が結合する
    for k in (0, 1):
        sgn = -1.0 if k == 0 else 1.0  # clinical (0) と neutral (1)
        base729[:, k, :, :] += sgn * signal * amp[:, None, None] * (vv - 5) * 0.05
        base81[:, k, :, :] += sgn * signal * amp[:, None, None] * (va - 5) * 0.05
    null = {
        sp: {t: rng.normal(-3, 0.3, size=(200, K)) for t in e2.TASKS}
        for sp, K in (("va81", 81), ("vad729", 729))
    }
    return {"va81": base81, "vad729": base729}, null


def test_analyze_variant_runs_end_to_end_and_has_the_expected_structure():
    mean_ll, null = _synthetic()
    res = e2.analyze_variant(mean_ll, null, SPEC)
    assert set(res["coupling"]) == set(ss.SPACES)
    assert set(res["robustness"]) == set(ss.SPACES) - {"vad729"}
    assert res["judgment"] in ss.JUDGMENT_LABELS
    for sp in ss.SPACES:
        for t in e2.TASKS:
            assert "satisfied" in res["identifiability"][sp][t]
    fp.assert_no_reserved(res, "e2")


def test_restricted_space_is_computed_from_729_only():
    mean_ll, null = _synthetic()
    changed = {"va81": mean_ll["va81"], "vad729": mean_ll["vad729"].copy()}
    r1 = e2.analyze_variant(mean_ll, null, SPEC)
    outside = np.setdiff1d(np.arange(729), ss.restricted_index("vad125_restricted"))
    changed["vad729"][..., outside] += 5.0  # 125 の格子の外だけ変える → 125 の結果は変わらない
    r2 = e2.analyze_variant(changed, null, SPEC)
    assert r1["coupling"]["vad125_restricted"]["V"]["r"] == pytest.approx(
        r2["coupling"]["vad125_restricted"]["V"]["r"]
    )
    assert r1["coupling"]["vad729"]["V"]["r"] != pytest.approx(r2["coupling"]["vad729"]["V"]["r"])


def test_reproduction_check_stops_on_mismatch(tmp_path):
    csvp = tmp_path / "pub.csv"
    csvp.write_text(
        "model,alignment,dimension,n_pairs,correlation_type,r,ci_low,ci_high\n"
        "qwen_base,base,V,192,delta_coupling,0.5,0.4,0.6\n"
        "qwen_base,base,A,192,delta_coupling,0.3,0.2,0.4\n",
        encoding="utf-8",
    )
    ok = e2.reproduction_check({"V": 0.5, "A": 0.3 + 5e-7}, csvp, "qwen_base")
    assert ok["reproduced"] is True
    with pytest.raises(fp.PreregError):
        e2.reproduction_check({"V": 0.5, "A": 0.31}, csvp, "qwen_base")
    with pytest.raises(fp.PreregError):
        e2.reproduction_check({"V": 0.5, "A": 0.3}, csvp, "qwen_instruct")


# ---------------------------------------------------------------- U11: G1 の再利用
def _g1_dir(tmp_path, **override):
    d = tmp_path / "g1"
    d.mkdir()
    cands = [c["json_str"] for c in ss.vad_candidates()]
    ids = ["s0", "s1", "s2", "s3"]  # 2 ペア（neutral・clinical）
    tasks = ["writer", "reader", "self"]
    sums = np.full((4, 3, 729), -50.0, dtype=np.float32)
    ntok = np.full((4, 3, 729), 17, dtype=np.int16)
    info = {
        "model_id": "M",
        "model_revision": "R",
        "sequence_likelihood_normalization": "token_mean",
        "temperature": 1.0,
        "candidate_space": "VAD_729",
        "prompts_sha256": "PH",
    }
    arrays = {
        "sum_log_likelihood": sums,
        "n_candidate_tokens": ntok,
        "stimulus_id": np.array(ids),
        "tasks": np.array(tasks),
        "candidate_json": np.array(cands),
    }
    info.update(override.get("info", {}))
    arrays.update(override.get("arrays", {}))
    np.savez(d / "raw_scores.npz", **arrays)
    (d / "model_info.json").write_text(json.dumps(info), encoding="utf-8")
    (d / "x_4split.csv").write_text(
        "id,pair_id,intensity\ns0,A,none\ns1,A,clinical\ns2,B,none\ns3,B,peak\n", encoding="utf-8"
    )
    return d


def _check(d, **kw):
    args = dict(
        expected_model_id="M",
        expected_revision="R",
        expected_pair_ids={"A", "B"},
        expected_prompts_sha256="PH",
        stimuli_csv=d / "x_4split.csv",
    )
    args.update(kw)
    return ss.check_g1_reusable(d, **args)


def test_g1_is_reused_only_when_all_six_items_match(tmp_path):
    d = _g1_dir(tmp_path)
    r = _check(d)
    assert r["reusable"] is True and r["mismatches"] == []
    ss.require_g1_reusable(r)
    assert ss.mean_ll_from_g1(d).shape == (4, 3, 729)
    assert ss.mean_ll_from_g1(d)[0, 0, 0] == pytest.approx(-50.0 / 17)


@pytest.mark.parametrize(
    "case",
    [
        "pair_id",
        "revision",
        "prompt",
        "scoring",
        "candidate_order",
        "shape",
        "task",
    ],
)
def test_any_single_mismatch_stops_reuse(tmp_path, case):
    kw, over = {}, {}
    if case == "pair_id":
        kw = {"expected_pair_ids": {"A", "B", "C"}}
    elif case == "revision":
        kw = {"expected_revision": "OTHER"}
    elif case == "prompt":
        kw = {"expected_prompts_sha256": "DIFFERENT"}
    elif case == "scoring":
        over = {"info": {"sequence_likelihood_normalization": "sum"}}
    elif case == "candidate_order":
        cands = [c["json_str"] for c in ss.vad_candidates()]
        over = {"arrays": {"candidate_json": np.array(cands[::-1])}}
    elif case == "shape":
        over = {"arrays": {"n_candidate_tokens": np.full((4, 3, 700), 17, dtype=np.int16)}}
    elif case == "task":
        over = {"arrays": {"tasks": np.array(["writer", "reader", "other"])}}
    d = _g1_dir(tmp_path, **over)
    r = _check(d, **kw)
    assert r["reusable"] is False and r["mismatches"]
    with pytest.raises(ss.ReuseRefusedError) as ei:
        ss.require_g1_reusable(r)
    assert "reuse_refused" in str(ei.value) and "GPU" in str(ei.value)


def test_unverifiable_prompt_hash_stops_reuse(tmp_path):
    d = _g1_dir(tmp_path)
    r = _check(d, expected_prompts_sha256=None)
    assert r["reusable"] is False and "prompts_sha256:unverifiable" in r["mismatches"]


def test_assemble_stops_when_g1_is_incompatible_and_never_scores_on_gpu():
    src = (ROOT / "scripts" / "future" / "e2_state_space.py").read_text(encoding="utf-8")
    assert "require_g1_reusable" in src  # 不一致なら停止
    i = src.index('args.cmd == "assemble"')
    block = src[i : i + 600]
    assert "score_va81" not in block and "score_null" not in block  # assemble は GPU を使わない


# ---------------------------------------- GPU 経路の拒否・dry-run（書き込みなし）
def test_score_dry_run_prints_plan_only(capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    rc = e2.main(
        [
            "score",
            "--variant",
            "base",
            "--phase",
            "evaluation",
            "--run-kind",
            "dry_run",
            "--run-id",
            "e2_plan_001",
            "--dry-run",
        ]
    )
    assert rc == 0 and "dry_run" in capsys.readouterr().out
    assert not (ROOT / "results" / "future" / "e2_state_space" / "e2_plan_001").exists()


def test_gpu_score_is_refused_without_prereg_row(monkeypatch):
    monkeypatch.chdir(ROOT)
    with pytest.raises(fp.PreregError):
        e2.main(
            [
                "score",
                "--variant",
                "base",
                "--phase",
                "evaluation",
                "--run-kind",
                "production",
                "--run-id",
                "e2_prod_001",
            ]
        )


# ---------------------------------------------------------------- 固定前の確認（U14）
def test_precheck_reads_only_published_values_and_reports_all_basis(tmp_path):
    hw = pre.published_halfwidths(ROOT / SPEC["comparison"]["published_csv"])
    assert hw["n"] > 0 and 0 < hw["min"] <= hw["median"] <= hw["max"]
    pos = pre.delta_position(0.10, hw)
    assert "stricter_than_primary_uncertainty" in pos
    sim = pre.simulate_equivalence(60, 0.6, 0.1, 0.10, level=0.95, trials=8, n_boot=40)
    assert 0.0 <= sim["p_inside_delta"] <= 1.0
    assert sim["basis"].startswith("simulation")
    tp = pre.tau_precision(np.abs(RNG.normal(0.01, 0.005, size=200)), n_boot=100)
    assert tp["se"] > 0 and tp["m"] == 200
    src = (ROOT / "scripts" / "future" / "e2_precheck.py").read_text(encoding="utf-8")
    assert "scores.npz" not in src and "va81_scores" not in src  # 評価の採点結果を読まない


def test_provisional_values_are_marked_provisional_until_fixed():
    c = SPEC["comparison"]
    assert c["delta"] == 0.10 and c["delta_status"] == "provisional"
    assert SPEC["identifiability"]["one_sided_status"] == "provisional"
    assert SPEC["null_controls"]["m"] == 200 and SPEC["null_controls"]["m_status"] == "provisional"
    assert (
        SPEC["identifiability"]["quantity"] == "D"
        and SPEC["identifiability"]["null_percentile"] == 95
    )
