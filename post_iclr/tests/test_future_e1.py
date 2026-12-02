"""E1（探索的な較正）のテスト。CPU のみ・合成 Engine・合成データ。GPU・実データは使わない。"""

import csv
import io
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts" / "future"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import e1_gate_calibration as cal  # noqa: E402
import e1_positive_control as pc  # noqa: E402

from affective_empathy_eval import future_prereg as fp  # noqa: E402
from affective_empathy_eval.interventions import estimate_interventional_slope  # noqa: E402
from affective_empathy_eval.statistics import compute_bootstrap_ci  # noqa: E402

CFG = yaml.safe_load((ROOT / "configs" / "future_e1_positive_control.yaml").read_text("utf-8"))
SPEC = CFG["spec"]
GRID = SPEC["slope_spec"]["alpha_grid"]


# ---------------------------------------------------------------- 傾きと集計（U8）
def test_per_pair_slope_equals_gate_estimator_and_hand_ols():
    shifts = np.array([[a * 0.4 + 0.01 for a in GRID], [a * -0.2 for a in GRID]])
    s = cal.per_pair_slopes(GRID, shifts)
    assert s[0] == pytest.approx(0.4) and s[1] == pytest.approx(-0.2)
    assert s[0] == estimate_interventional_slope(GRID, shifts[0])


def test_bootstrap_ci_matches_gate_helper_and_reports_median_and_point():
    v = np.random.default_rng(0).normal(0.3, 0.2, size=60)
    b = cal.bootstrap_mean(v, n_boot=1000, seed=42, level=0.95)
    pt, lo, hi = compute_bootstrap_ci(v)
    assert b["point_estimate"] == pytest.approx(pt)
    assert b["ci_lower"] == pytest.approx(lo) and b["ci_upper"] == pytest.approx(hi)
    assert "bootstrap_median" in b and "point_estimate" in b


def test_alpha_grid_matches_v3_config_and_slope_spec_hash_is_stable():
    v3 = yaml.safe_load((ROOT / "configs" / "v3_experiments.yaml").read_text("utf-8"))
    # v3 設定のどこかの alpha_grid と一致すること（Gate の格子の写し）
    found = []

    def walk(o):
        if isinstance(o, dict):
            for k, val in o.items():
                if k == "alpha_grid":
                    found.append([float(x) for x in val])
                walk(val)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(v3)
    assert [float(a) for a in GRID] in found
    assert fp.spec_hash(SPEC["slope_spec"]) == fp.spec_hash(dict(SPEC["slope_spec"]))


def test_slope_spec_mismatch_between_calibration_and_evaluation_is_refused():
    rows = _rows(20, seed=1)
    h = fp.spec_hash(SPEC["slope_spec"])
    with pytest.raises(cal.SlopeSpecMismatchError):
        cal.run_calibration(
            CFG,
            rows,
            rows,
            cal_slope_spec_hash=h,
            eval_slope_spec_hash="x",
            independence={"independent": True},
            identity_ok=True,
        )


# ---------------------------------------------------------------- 閾値の式（符号・絶対値）
def stats(median, lo, hi=None, point=None):
    return {
        "bootstrap_median": median,
        "ci_lower": lo,
        "ci_upper": hi or lo + 0.2,
        "point_estimate": point if point is not None else median,
        "n": 50,
    }


def test_rule_b_is_half_of_bootstrap_median_when_defined():
    t = cal.thresholds_for_axis(stats(0.40, 0.25), 0.2, b_factor=0.5, c=0.5)
    assert t["B"] == pytest.approx(0.20)
    assert t["A"] == pytest.approx(0.25)
    assert t["C"] == pytest.approx(0.10)


def test_rule_b_undefined_for_nonpositive_median_or_lower_bound_and_never_uses_abs():
    neg = cal.thresholds_for_axis(stats(-0.4, -0.6), 0.2, b_factor=0.5, c=0.5)
    assert neg["B"] is None and neg["A"] is None  # 絶対値で 0.2 にしない
    straddle = cal.thresholds_for_axis(stats(0.30, -0.05), 0.2, b_factor=0.5, c=0.5)
    assert straddle["B"] is None and "B" in straddle["reasons"]  # 床値を代入しない


def test_rule_c_is_undefined_when_aligned_natural_is_not_positive():
    t = cal.thresholds_for_axis(stats(0.4, 0.2), -0.1, b_factor=0.5, c=0.5)
    assert t["C"] is None
    assert cal.thresholds_for_axis(stats(0.4, 0.2), None, b_factor=0.5, c=0.5)["C"] is None


def test_judgement_uses_strict_greater_than():
    assert cal.judge_axis({"ci_lower": 0.21}, 0.20)["pass"] is True
    assert cal.judge_axis({"ci_lower": 0.20}, 0.20)["pass"] is False
    assert cal.judge_axis({"ci_lower": 0.9}, None)["status"] == "not_evaluable"
    # 負の傾きを絶対値で読み替えない
    assert cal.judge_axis({"ci_lower": -0.5}, 0.2)["pass"] is False


def test_required_n_formula_matches_hand_calculation():
    n = cal.required_n(gamma_cal=0.4, theta=0.2, s=0.5, z_alpha=1.959964, z_power=0.841621)
    assert n == pytest.approx(((1.959964 + 0.841621) * 0.5 / 0.2) ** 2)
    assert cal.required_n(0.1, 0.2, 0.5, 1.96, 0.84) == float("inf")


# ---------------------------------------------------------------- ラベル（U4・U9・U12）
LABELS = SPEC["labels"]
OK = {"V": {"status": "evaluated", "pass": True}, "A": {"status": "evaluated", "pass": True}}


def label(axes=OK, **kw):
    base = dict(
        labels=LABELS,
        strong_detected=True,
        identity_ok=True,
        independent=True,
        allow_confirmatory=False,
    )
    base.update(kw)
    return cal.decide_label(axes, **base)


def test_labels_are_never_confirmatory_under_the_exploratory_config():
    d = label()
    assert d["confirmatory"] is False and d["label"].startswith(LABELS["exploratory_prefix"])
    assert d["gate_claim"] == "none" and d["scope"] == "min_sufficiency_slope_only"


def test_confirmatory_label_only_when_independent_and_allowed():
    assert label(independent=True, allow_confirmatory=True)["label"] == LABELS["met"]
    d = label(independent=False, allow_confirmatory=True)
    assert d["confirmatory"] is False and d["label"] == LABELS["exploratory_prefix"] + LABELS["met"]


def test_not_evaluable_cases():
    assert label(strong_detected=False)["label"] == LABELS["not_evaluable"]
    assert label(identity_ok=False)["label"] == LABELS["not_evaluable"]
    und = {"V": OK["V"], "A": {"status": "not_evaluable", "pass": None}}
    assert label(und)["label"] == LABELS["not_evaluable"]


def test_not_met_when_one_axis_fails_and_no_reserved_words():
    bad = {"V": OK["V"], "A": {"status": "evaluated", "pass": False}}
    d = label(bad)
    assert d["label"].endswith(LABELS["not_met"])
    fp.assert_no_reserved(d)
    for v in (LABELS["met"], LABELS["not_met"], LABELS["not_evaluable"]):
        assert v not in fp.RESERVED_VERDICTS


# ---------------------------------------- 合成 Engine での収集（解析的に検算）
def _collect(seed=1, n=24, h_cal=None, engine=None):
    eng = engine or pc.SyntheticEngine()
    pairs = pc.synthetic_pairs(n, seed=seed)
    return eng, pairs, pc.collect(eng, pairs, SPEC, h_cal=h_cal)


def test_collect_slopes_match_the_linear_model_analytically():
    eng, pairs, res = _collect()
    layer = SPEC["site"]["layer"]  # 合成 Engine の注入層は site_layer。層 14 を指定してもよい
    assert layer == 14
    # 合成 Engine は n_layers=6, site_layer=3: 部位の層を合わせた spec で解析的に検算
    spec = {**SPEC, "site": {**SPEC["site"], "layer": eng.site_layer}}
    res = pc.collect(eng, pairs, spec, h_cal=None)
    for r in res["rows"]:
        prep_n = eng.prepare(next(p for p in pairs if p["pair_id"] == r["pair_id"])["text_neu"])
        prep_a = eng.prepare(next(p for p in pairs if p["pair_id"] == r["pair_id"])["text_aff"])
        u = (
            eng.site_state(prep_a, [eng.site_layer])[0]
            - eng.site_state(prep_n, [eng.site_layer])[0]
        )
        u = u / np.linalg.norm(u)
        expected = eng.gain[r["axis"]] * r["sigma"] * float(u @ eng.w[r["axis"]]) / np.sqrt(eng.d)
        assert r["gamma_raw"] == pytest.approx(expected, rel=1e-9, abs=1e-12)
        sgn = pc.sign_for(r["emotion"], r["axis"])
        assert r["gamma"] == pytest.approx(sgn * expected, rel=1e-9, abs=1e-12)


def test_identity_at_alpha_zero_is_exact_and_violation_stops_the_run():
    eng, pairs, res = _collect()
    assert res["max_identity_abs_diff"] == 0.0

    class Broken(pc.SyntheticEngine):
        def patched(self, prep, layers, states):
            ev, ea = super().patched(prep, layers, states)
            return ev + 1e-6, ea

    with pytest.raises(pc.IdentityError):
        pc.collect(Broken(), pairs, SPEC, h_cal=None)


def test_evaluation_uses_the_frozen_calibration_states_not_its_own():
    eng, _, cal_res = _collect(seed=1)
    _, _, ev_frozen = _collect(seed=2, h_cal=cal_res["h_cal"])
    _, _, ev_own = _collect(seed=2, h_cal=None)
    assert np.array_equal(ev_frozen["h_cal"], cal_res["h_cal"])
    s_frozen = [r["sigma"] for r in ev_frozen["rows"]]
    s_own = [r["sigma"] for r in ev_own["rows"]]
    assert not np.allclose(s_frozen, s_own)  # 評価側で再推定していない


def test_unknown_emotion_is_refused_instead_of_using_the_observed_sign():
    with pytest.raises(fp.PreregError):
        pc.sign_for("not-an-emotion", "V")


def test_degenerate_natural_difference_is_refused():
    eng = pc.SyntheticEngine()
    pairs = [
        {"pair_id": "d1", "emotion": "grief", "text_neu": "same text", "text_aff": "same text"}
    ]
    with pytest.raises(fp.PreregError):
        pc.collect(eng, pairs, SPEC, h_cal=None)


# ---------------------------------------------------------------- 結合（合成）
def _rows(n, seed):
    eng = pc.SyntheticEngine()
    spec = {**SPEC, "site": {**SPEC["site"], "layer": eng.site_layer}}
    res = pc.collect(eng, pc.synthetic_pairs(n, seed=seed), spec, h_cal=None)
    out = []
    for r in res["rows"]:
        out.append({k: str(v) for k, v in r.items()})
    return out


def test_end_to_end_synthetic_calibration_produces_exploratory_result_without_gate_claim():
    cal_rows, ev_rows = _rows(40, 1), _rows(40, 2)
    h = fp.spec_hash(SPEC["slope_spec"])
    res = cal.run_calibration(
        CFG,
        cal_rows,
        ev_rows,
        cal_slope_spec_hash=h,
        eval_slope_spec_hash=h,
        independence={"independent": True},
        identity_ok=cal.identity_from_rows(cal_rows) and cal.identity_from_rows(ev_rows),
    )
    d = res["decision"]
    assert d["confirmatory"] is False and d["gate_claim"] == "none"
    assert d["label"] in {
        LABELS["exploratory_prefix"] + LABELS["met"],
        LABELS["exploratory_prefix"] + LABELS["not_met"],
        LABELS["not_evaluable"],
    }
    for a in cal.AXES:
        ax = res["axes"][a]
        assert "point_estimate" in ax["calibration"] and "bootstrap_median" in ax["calibration"]
    assert "Gate 全体の判定は行わない" in res["note"]


def test_confirmatory_path_stays_closed_by_config():
    assert SPEC["allow_confirmatory_labels"] is False
    assert SPEC["gate_scope"] == "min_sufficiency_slope" and SPEC["gate_claim"] == "none"


def test_beta_matched_is_secondary_and_not_part_of_the_label():
    eng, pairs, res = _collect()
    sec = pc.beta_matched_secondary(res["rows"])
    assert set(sec) == {"V", "A"}


def test_records_csv_roundtrip_through_future_run(tmp_path):
    from affective_empathy_eval.future_runs import FutureRun

    eng, pairs, res = _collect(n=6)
    run = FutureRun(
        tmp_path, "e1_positive_control", "e1_syn_001", experiment_id="e1", run_kind="cpu_test"
    )
    # 実際の固定値（spec.upstream_api）で検査する。G6 が u0_model.py を変えるとここで検出される
    run.start(spec_hash=fp.spec_hash(SPEC), upstream_api=SPEC["upstream_api"], repo_root=ROOT)
    pc.write_rows_csv(run, "records.csv", res["rows"])
    rows = list(csv.DictReader(io.StringIO((run.out_dir / "records.csv").read_text())))
    assert len(rows) == 12 and {"gamma", "aligned_natural", "strong_shift"} <= set(rows[0])


# ---------------------------------------------------------------- GPU run の拒否（U4・NFR1）
def test_main_dry_run_prints_plan_and_writes_nothing(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    before = set(Path("scratch").glob("future_cpu_test*")) if Path("scratch").exists() else set()
    rc = pc.main(["--run-kind", "production", "--run-id", "e1_plan_001", "--dry-run"])
    assert rc == 0 and "dry_run" in capsys.readouterr().out
    after = set(Path("scratch").glob("future_cpu_test*")) if Path("scratch").exists() else set()
    assert before == after


def test_main_refuses_gpu_run_without_prereg_or_frozen_stimuli(monkeypatch):
    monkeypatch.chdir(ROOT)
    with pytest.raises(fp.PreregError):
        pc.main(["--run-kind", "production", "--run-id", "e1_prod_001"])
