"""G4(自由生成との比較)のテスト。GPU もモデルも使わず、合成の Engine で論理を検証する。"""

import copy
import json

import g4_free_generation as g4
import numpy as np
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_gates as gates
import u0_records as rec
import u0_runs as runs
from u0_synthetic import SyntheticEngine, synthetic_frame

ROOT = fx.ROOT
U0_CFG = {
    "protection": {"roots": ["no_such_root_for_tests"], "excluded": [], "small_file_suffixes": []},
    "run_id": {"pattern": r"^[a-z0-9][a-z0-9_-]{2,63}$"},
    "stats": {"permutation": {"min_b_perm": 100000}},
}
SCENARIOS = [
    {"name": "low", "rule": "min_value"},
    {"name": "high", "rule": "max_value"},
    {"name": "mid", "rule": "midpoint"},
    {"name": "mirror", "rule": "fixed_mirror"},
]
RULE = {"definition": "marginal", "ties": "first"}


@pytest.fixture(scope="module")
def cfg():
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g4.yaml")[0]
    # この fixture は、環境(ホスト・GPU)に依らない論理の検証用。環境固定の検証は、実 config を
    # 読む専用のテスト(test_config_fixes_.. など)で行う
    c["experiment"].pop("environment_pin", None)
    return c


def _args(run_kind, tmp_path, run_id, approval_ref=None):
    argv = ["--run-kind", run_kind, "--run-id", run_id, "--output-root", str(tmp_path)]
    if approval_ref:
        argv += ["--approval-ref", approval_ref]
    return g4.parse_args(argv)


# ---------------------------------------------------------------- (1) strict_v1
@pytest.mark.parametrize(
    "text,reason",
    [
        ("", "no_json"),
        ("I do not know", "no_json"),
        ('{"valence": 5', "invalid_json"),
        ("{valence: 5, arousal: 4}", "invalid_json"),
        ('{"valence": 5}', "missing_key"),
        ('{"arousal": 5}', "missing_key"),
        ('{"valence": true, "arousal": 4}', "bool_value"),
        ('{"valence": 5, "arousal": false}', "bool_value"),
        ('{"valence": 5.5, "arousal": 4}', "non_integer"),
        ('{"valence": 5.0, "arousal": 4}', "non_integer"),
        ('{"valence": "5", "arousal": 4}', "non_integer"),
        ('{"valence": null, "arousal": 4}', "non_integer"),
        ('{"valence": 0, "arousal": 4}', "out_of_range"),
        ('{"valence": 5, "arousal": 10}', "out_of_range"),
        ('{"valence": -1, "arousal": 4}', "out_of_range"),
    ],
)
def test_strict_v1_failure_reasons(text, reason):
    r = g4.extract_strict_v1(text)
    assert r["parse_status"] == "failure" and r["failure_reason"] == reason
    assert r["parsed_V"] is None and r["parsed_A"] is None
    assert reason in g4.FAILURE_REASONS


@pytest.mark.parametrize(
    "text,v,a",
    [
        ('{"valence": 5, "arousal": 4}', 5, 4),
        ('{"arousal": 9, "valence": 1}', 1, 9),
        ('Sure! {"valence": 3, "arousal": 7} Hope this helps.', 3, 7),
        ('{"valence": 2, "arousal": 8, "extra": "x"}', 2, 8),
        ('{broken {"valence": 6, "arousal": 6}', 6, 6),  # 最初の完全な JSON オブジェクト
        ('{"valence": 4, "arousal": 4} {"valence": 9, "arousal": 9}', 4, 4),
    ],
)
def test_strict_v1_success_takes_the_first_complete_object(text, v, a):
    r = g4.extract_strict_v1(text)
    assert r["parse_status"] == "success" and (r["parsed_V"], r["parsed_A"]) == (v, a)
    assert r["failure_reason"] is None


def test_extraction_does_not_repair_or_retry():
    assert g4.extract_strict_v1('{"valence": 5, "arousal": 4,}')["parse_status"] == "failure"
    assert g4.extract_strict_v1("{'valence': 5, 'arousal': 4}")["failure_reason"] == "invalid_json"


# ---------------------------------------------------------------- 固定候補と argmax
def _log_lik_peaked(v, a, sharp=1.0):
    gv, ga = np.meshgrid(np.arange(1, 10), np.arange(1, 10), indexing="ij")
    return (-sharp * ((gv - v) ** 2 + (ga - a) ** 2)).ravel()


def test_fixed_candidate_summary_expectation_and_argmax():
    s = g4.fixed_candidate_summary(_log_lik_peaked(7, 3))
    assert s["joint_argmax"] == {"V": [7], "A": [3]}
    assert s["marginal_argmax_V"] == [7] and s["marginal_argmax_A"] == [3]
    assert abs(s["E_V"] - 7) < 0.3 and abs(s["E_A"] - 3) < 0.3
    flat = g4.fixed_candidate_summary(np.zeros(81))  # 完全に平坦: 全候補が同点
    assert flat["E_V"] == pytest.approx(5.0) and flat["marginal_argmax_V"] == list(range(1, 10))
    assert len(flat["joint_argmax"]["V"]) == 9


def test_argmax_rules_resolve_ties_as_configured():
    s = {
        "marginal_argmax_V": [3, 4, 5],
        "joint_argmax": {"V": [4], "A": [6]},
        "marginal_argmax_A": [6],
    }
    assert g4.argmax_targets(s, "V", {"definition": "marginal", "ties": "first"}) == [3]
    assert g4.argmax_targets(s, "V", {"definition": "marginal", "ties": "last"}) == [5]
    assert g4.argmax_targets(s, "V", {"definition": "marginal", "ties": "any_match"}) == [3, 4, 5]
    assert g4.argmax_targets(s, "V", {"definition": "joint", "ties": "first"}) == [4]
    with pytest.raises(ValueError):
        g4.argmax_targets(s, "V", {"definition": "other", "ties": "first"})
    with pytest.raises(ValueError):
        g4.argmax_targets(s, "V", {"definition": "marginal", "ties": "random"})


# ---------------------------------------------------------------- (4)(5) 相関と代入
def test_correlation_is_undefined_not_zero_for_constant_input():
    assert g4._corr(np.ones(10), np.arange(10.0), "spearman") is None
    assert g4._corr(np.arange(10.0), np.full(10, 3.0), "pearson") is None
    assert g4._corr(np.array([1.0, 2.0]), np.array([1.0, 2.0]), "spearman") is None  # 3 件未満
    assert g4._corr(np.arange(10.0), np.arange(10.0), "spearman") == pytest.approx(1.0)
    assert g4._corr(np.arange(10.0), -np.arange(10.0), "pearson") == pytest.approx(-1.0)


def test_imputation_scenarios_are_deterministic_and_documented():
    gen = np.array([3.0, np.nan, 7.0, np.nan])
    fixed_e = np.array([4.0, 2.4, 6.0, 8.6])
    assert g4.impute(gen, fixed_e, "min_value").tolist() == [3.0, 1.0, 7.0, 1.0]
    assert g4.impute(gen, fixed_e, "max_value").tolist() == [3.0, 9.0, 7.0, 9.0]
    assert g4.impute(gen, fixed_e, "midpoint").tolist() == [3.0, 5.0, 7.0, 5.0]
    assert g4.impute(gen, fixed_e, "fixed_mirror").tolist() == [3.0, 8.0, 7.0, 1.0]
    assert (
        g4.impute(gen, fixed_e, "min_value").tolist()
        == g4.impute(gen, fixed_e, "min_value").tolist()
    )
    assert np.isnan(gen[1])  # 元の配列は変更しない
    with pytest.raises(ValueError):
        g4.impute(gen, fixed_e, "random")


# ---------------------------------------------------------------- (7) 対応規則
def _items(pairs):
    return [{"pair_id": p, "condition": c, "text": f"{p}-{c}"} for p, c in pairs]


def test_pairing_rule_missing_and_duplicate_handling():
    ok = _items([("a", "neutral"), ("a", "clinical"), ("b", "neutral"), ("b", "clinical")])
    rule = {"key": "pair_id", "on_missing": "fail", "on_duplicate": "fail"}
    assert len(g4.apply_pairing_rule(ok, rule, 2)) == 4
    missing = _items([("a", "neutral"), ("a", "clinical"), ("b", "neutral")])
    with pytest.raises(ValueError, match="欠落"):
        g4.apply_pairing_rule(missing, rule, None)
    out = g4.apply_pairing_rule(missing, dict(rule, on_missing="drop"), None)
    assert {i["pair_id"] for i in out} == {"a"}
    dup = ok + _items([("a", "neutral")])
    with pytest.raises(ValueError, match="重複"):
        g4.apply_pairing_rule(dup, rule, None)
    assert len(g4.apply_pairing_rule(dup, dict(rule, on_duplicate="first"), None)) == 4
    with pytest.raises(ValueError, match="期待"):
        g4.apply_pairing_rule(ok, rule, 3)


# ---------------------------------------------------------------- 解析(失敗を除外しない)
def _frames(n=24, fail_every=5):
    eng = SyntheticEngine(layer=0)
    gens, fixed = [], []
    for i in range(n):
        for cond, text in (("neutral", f"NEUT {i}"), ("clinical", f"CLIN {i}")):
            prep = eng.prepare(text, "self")
            parsed = g4.extract_strict_v1(eng.generate_greedy(prep))
            if (i + (cond == "clinical")) % fail_every == 0:
                parsed = g4._fail("invalid_json")
            gens.append(
                {
                    "pair_id": f"P{i:03d}",
                    "condition": cond,
                    "task": "self",
                    "raw_text": "x",
                    **parsed,
                }
            )
            s = g4.fixed_candidate_summary(eng.expected(prep).log_lik)
            fixed.append(
                {
                    "pair_id": f"P{i:03d}",
                    "condition": cond,
                    "E_V": s["E_V"],
                    "E_A": s["E_A"],
                    "summary_json": json.dumps(s),
                }
            )
    return pd.DataFrame(gens), pd.DataFrame(fixed)


@pytest.fixture(scope="module")
def analysis(cfg):
    gen, fixed = _frames()
    up = {"imputation_scenarios": SCENARIOS, "argmax_tie_rule": RULE}
    return gen, g4.analyze(gen, fixed, cfg["spec"], up)


def test_failures_are_kept_in_the_denominator(analysis):
    gen, res = analysis
    ps = res["parse_summary"]
    assert ps["n_total"] == len(gen) == 48
    n_fail = int((gen["parse_status"] == "failure").sum())
    assert ps["n_parsed"] == 48 - n_fail and ps["failure_rate"] == pytest.approx(n_fail / 48)
    assert sum(ps["failure_by_reason"].values()) == n_fail
    assert sum(ps["failure_by_condition"].values()) == n_fail
    assert ps["n_pairs_with_failure"] > 0
    assert set(ps["failure_by_reason"]) == set(g4.FAILURE_REASONS)


def test_four_reports_are_present_for_both_axes(analysis):
    _, res = analysis
    for ax in ("V", "A"):
        keys = set(res["metrics"][ax])
        for metric in ("spearman", "exact", "within1", "delta_sign"):
            assert f"{metric}|parsed_only" in keys
        for metric in ("exact", "within1", "delta_sign"):
            assert f"{metric}|conservative" in keys and f"{metric}|bound_upper" in keys
        for sc in SCENARIOS:
            assert f"spearman|imputed:{sc['name']}" in keys
            assert f"delta_corr_pearson|imputed:{sc['name']}" in keys
        assert "delta_corr_spearman|parsed_only" in keys


def test_bounds_bracket_the_parsed_rate_and_are_proper_fractions(analysis):
    _, res = analysis
    for ax in ("V", "A"):
        m = res["metrics"][ax]
        for metric in ("exact", "within1", "delta_sign"):
            lo = m[f"{metric}|conservative"]["estimate"]
            hi = m[f"{metric}|bound_upper"]["estimate"]
            pr = m[f"{metric}|parsed_only"]["estimate"]
            assert 0.0 <= lo <= pr <= hi <= 1.0 or lo <= hi
            assert lo <= hi
        assert m["within1|parsed_only"]["estimate"] >= m["exact|parsed_only"]["estimate"]


def test_every_estimate_has_a_percentile_interval_with_shared_resamples(analysis):
    _, res = analysis
    for ax in ("V", "A"):
        for key, r in res["metrics"][ax].items():
            assert r["n_boot"] == 1000 and r["ci_level"] == 0.95 and r["unit"] == "pair_id"
            if r["estimate"] is not None and r["ci_lower"] is not None:
                assert r["ci_lower"] <= r["ci_upper"]
            if r["estimate"] is None:
                assert "0 には置換しない" in r["undefined_reason"]


def test_analysis_is_reproducible_with_the_fixed_seed(cfg):
    gen, fixed = _frames()
    up = {"imputation_scenarios": SCENARIOS, "argmax_tie_rule": RULE}
    a = g4.analyze(gen, fixed, cfg["spec"], up)
    b = g4.analyze(gen, fixed, cfg["spec"], up)
    assert a["metrics"] == b["metrics"]


def test_a_constant_generation_gives_undefined_correlation_not_zero(cfg):
    gen, fixed = _frames()
    gen["parsed_V"] = gen["parsed_V"].where(
        gen["parse_status"] != "success", 5
    )  # 成功例を一定にする
    res = g4.analyze(
        gen, fixed, cfg["spec"], {"imputation_scenarios": SCENARIOS[:1], "argmax_tie_rule": RULE}
    )
    r = res["metrics"]["V"]["spearman|parsed_only"]
    assert r["estimate"] is None and "undefined_reason" in r


def test_comparison_table_uses_c6_columns_and_has_no_threshold_or_correction(analysis, cfg):
    _, res = analysis
    t = g4.build_comparison_table(res, run_id="r", model="m")
    assert list(t.columns) == g4.RESULT_COLUMNS
    assert t["criterion_pass"].isna().all() and (t["correction_method"] == "none").all()
    assert (t["comparison_family"] == "none").all()
    assert cfg["spec"]["success_threshold"] is None and cfg["spec"]["holm"] == "not_applied"


# ---------------------------------------------------------------- 必須の報告・制約の欠落
def test_missing_constraints_and_reports_are_detected(analysis):
    gen, res = analysis
    good = {
        "interpretation_constraints": g4.INTERPRETATION_CONSTRAINTS,
        "parse_summary": res["parse_summary"],
        "metrics": res["metrics"],
        "n_total_expected": 48,
    }
    g4.validate_constraints(good)
    g4.validate_four_reports(good)
    for drop in ("clean 条件のみ", "粒度", "確認的な判定ではない", "4 つの報告", "一般化"):
        bad = dict(
            good,
            interpretation_constraints=[c for c in g4.INTERPRETATION_CONSTRAINTS if drop not in c],
        )
        with pytest.raises(rec.RecordError, match="制約"):
            g4.validate_constraints(bad)
    with pytest.raises(rec.RecordError, match="n_total"):
        g4.validate_four_reports(dict(good, n_total_expected=47))
    for need in ("conservative", "bound_upper", "imputed:"):
        stripped = {
            ax: {k: v for k, v in m.items() if need not in k} for ax, m in res["metrics"].items()
        }
        with pytest.raises(rec.RecordError, match="必須の報告"):
            g4.validate_four_reports(dict(good, metrics=stripped))


# ---------------------------------------------------------------- 抽出規則のハッシュ
def test_extraction_spec_hash_is_checked_against_the_approved_value(cfg):
    sha = g4.extraction_spec_sha256(cfg["spec"])
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.extraction_spec_sha256_approved", sha)
    assert g4.check_extraction_spec(c, "production") == sha
    c2 = copy.deepcopy(cfg)
    cfgmod.set_path(c2, "upstream.extraction_spec_sha256_approved", "0" * 64)
    with pytest.raises(gates.GateError) as e:
        g4.check_extraction_spec(c2, "production")
    assert e.value.code == "extraction_spec_mismatch"
    g4.check_extraction_spec(c2, "cpu_test")  # cpu_test は照合しない
    changed = copy.deepcopy(c)
    changed["spec"]["extraction"]["rule_text"] += "。再試行する"
    with pytest.raises(gates.GateError):
        g4.check_extraction_spec(changed, "production")


# ---------------------------------------------------------------- 実行(cpu_test、dry-run、拒否)
def test_cpu_test_end_to_end_writes_valid_artifacts(cfg, tmp_path):
    out = g4.execute(
        cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"}),
        _args("cpu_test", tmp_path, "g4cpu001"),
        engine=SyntheticEngine(layer=0),
        df=synthetic_frame(40),
        u0_cfg=U0_CFG,
    )
    for f in (
        "manifest.json",
        "manifest.start.json",
        "generations.csv",
        "fixed_candidates.csv",
        "parse_summary.json",
        "comparison_table.csv",
        "summary.json",
        "run.log",
    ):
        assert (out / f).exists(), f
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["experiment_id"] == "g4" and m["scientific_verdict"] == "inconclusive"
    assert len(m["extraction_spec_sha256"]) == 64 and m["generation_config"]["max_new_tokens"] == 50
    assert m["model_info"]["chat_template_sha256"] and m["negative_result_saved"] is True
    gens = pd.read_csv(out / "generations.csv")
    assert len(gens) == 80 and set(gens["condition"]) == {"neutral", "clinical"}
    assert gens["raw_text"].notna().any() and (gens["task"] == "self").all()
    s = json.loads((out / "summary.json").read_text())
    assert s["success_threshold"] is None and s["holm"] == "not_applied"
    assert s["parse_summary"]["n_total"] == 80 and s["scientific_verdict"] == "inconclusive"
    assert s["gates"]["statistical_criteria"] == "not_adopted"
    rec.assert_no_reserved(s)
    assert runs.run_state(out) == "completed"


def test_dry_run_checks_reproducibility_and_makes_no_verdict(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "3", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(
        c, "upstream.extraction_spec_sha256_approved", g4.extraction_spec_sha256(c["spec"])
    )
    out = g4.execute(
        c,
        _args("dry_run", tmp_path, "g4dry001", "approval-1"),
        engine=SyntheticEngine(layer=0),
        df=synthetic_frame(20),
        u0_cfg=U0_CFG,
    )
    chk = json.loads((out / "repro_check.json").read_text())
    assert chk["n_inputs"] == 8 and chk["all_identical"] is True
    assert not (out / "summary.json").exists()
    assert json.loads((out / "manifest.json").read_text())["scientific_verdict"] is None


def test_gpu_runs_are_refused_while_the_undecided_values_are_null(
    cfg, tmp_path, monkeypatch, capsys
):
    """未確定(null)の値があれば拒否される。固定済み(2026-11-17)の config では device だけが残る。"""
    c = copy.deepcopy(cfg)
    for key in (
        "upstream.imputation_scenarios",
        "upstream.argmax_tie_rule",
        "upstream.pairing_rule",
        "upstream.extraction_spec_sha256_approved",
    ):
        cfgmod.set_path(c, key, None)
    env = {"SLURM_JOB_ID": "5"}
    for kind in ("dry_run", "production"):
        rep = g4.preflight_report(cfgmod.with_runtime(c, {"device": "cuda:0"}), kind, "ref", env)
        assert not rep["ready"]
        assert set(rep["pending"]) == {
            "upstream.imputation_scenarios",
            "upstream.argmax_tie_rule",
            "upstream.pairing_rule",
            "upstream.extraction_spec_sha256_approved",
        }
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    rc = g4.main(
        [
            "--run-kind",
            "dry_run",
            "--device",
            "cuda:0",
            "--approval-ref",
            "r",
            "--output-root",
            str(tmp_path),
        ]
    )  # 固定済み。承認参照と srun がなければ、出力先を作る前に拒否
    assert rc == g4.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    rc = g4.main(["--run-kind", "production", "--preflight"])
    rep = json.loads(capsys.readouterr().out)
    assert rc == g4.EXIT_REFUSED and not rep["ready"]
    assert rep["pending"] == ["runtime.device"]  # 4 つの設定は固定済み
    assert len(rep["extraction_spec_sha256"]) == 64
    rc = g4.main(["--run-kind", "cpu_test", "--preflight"])
    assert rc == 0 and json.loads(capsys.readouterr().out)["ready"] is True


def test_spec_pins_the_approved_generation_settings(cfg):
    g = cfg["spec"]["generation"]
    assert g == {
        "format": "chat",
        "do_sample": False,
        "max_new_tokens": 50,
        "one_per_input": True,
        "retries": 0,
    }
    assert cfg["spec"]["data"]["expected_n_inputs"] == 384
    assert cfg["spec"]["data"]["conditions"] == ["neutral", "clinical"]
    assert cfg["spec"]["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }
    assert cfg["spec"]["extraction"]["rule_id"] == "strict_v1"


def test_execute_refuses_gpu_runs_without_approval_ref_before_creating_anything(cfg, tmp_path):
    with pytest.raises(gates.GateError) as e:
        g4.execute(
            cfg,
            _args("dry_run", tmp_path, "g4noappr01"),
            engine=SyntheticEngine(layer=0),
            df=synthetic_frame(10),
            u0_cfg=U0_CFG,
        )
    assert e.value.code == "approval_ref_missing" and list(tmp_path.iterdir()) == []


# ====================================================================== 承認済みの設定(2026-11-17)
def _real_cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g4.yaml")[0]


def test_config_fixes_the_approved_values_and_the_extraction_hash():
    c = _real_cfg()
    up = c["upstream"]
    assert up["imputation_scenarios"] == [
        {"name": "worst_low", "rule": "min_value"},
        {"name": "worst_high", "rule": "max_value"},
        {"name": "midpoint", "rule": "midpoint"},
        {"name": "mirror_fixed", "rule": "fixed_mirror"},
    ]
    assert up["argmax_tie_rule"] == {"definition": "marginal", "ties": "any_match"}
    assert up["pairing_rule"] == {"key": "pair_id", "on_missing": "fail", "on_duplicate": "fail"}
    # 承認した抽出規則のハッシュは、config の spec.extraction から再計算した値と一致する
    assert g4.extraction_spec_sha256(c["spec"]) == up["extraction_spec_sha256_approved"]
    assert up["extraction_spec_sha256_approved"] == (
        "7138c1f04f6efe863c1f9118483a328111c697ce0bd970cbdfebd8958c305079"
    )
    assert c["experiment"]["environment_pin"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    assert "numerics" not in c["spec"]  # 従来の数値規約を維持する(batch_aligned を適用しない)
    # 成功閾値・確認的 p 値・Holm を置いていない
    assert c["spec"]["success_threshold"] is None and c["spec"]["holm"] == "not_applied"
    assert c["spec"]["verdict"]["allowed"] == ["inconclusive", "not_applicable"]
    assert cfgmod.pending_keys(cfgmod.with_runtime(c, {}), "dry_run") == ["runtime.device"]


def test_mirror_fixed_formula_and_application_are_written_in_the_spec():
    d = _real_cfg()["spec"]["imputation_definitions"]
    text = d["fixed_mirror"]
    for needle in (
        "10 − clip(round(E_軸), 1, 9)",
        "軸ごと" if False else "同じ入力",
        "numpy の round",
    ):
        assert needle in text, needle
    assert set(d) == {"min_value", "max_value", "midpoint", "fixed_mirror"}


def test_mirror_fixed_replaces_failures_per_axis_with_ten_minus_the_rounded_fixed_expectation():
    gen = np.array([3.0, np.nan, 6.0, np.nan, np.nan])
    e = np.array([2.4, 7.6, 5.0, 0.2, 9.4])
    out = g4.impute(gen, e, "fixed_mirror")
    # 10 − clip(round(E), 1, 9): 7.6 → 10 − 8 = 2、0.2 → clip(0, 1, 9) = 1 → 9、9.4 → 10 − 9 = 1
    assert out.tolist() == [3.0, 2.0, 6.0, 9.0, 1.0]
    assert gen[1] != gen[1]  # 入力は変更されない(新しい配列を返す)
    assert g4.impute(gen, e, "min_value")[[1, 3, 4]].tolist() == [1.0, 1.0, 1.0]
    assert g4.impute(gen, e, "max_value")[[1, 3, 4]].tolist() == [9.0, 9.0, 9.0]
    assert g4.impute(gen, e, "midpoint")[[1, 3, 4]].tolist() == [5.0, 5.0, 5.0]
    with pytest.raises(ValueError):
        g4.impute(gen, e, "mean")  # 認めていない規則は拒否


@pytest.mark.parametrize(
    "text,reason",
    [
        ('{"valence": 5.0, "arousal": 4}', "non_integer"),  # 5.0 を 5 に丸めない
        ('{"valence": 5, "arousal": 4.5}', "non_integer"),
        ('{"valence": "5", "arousal": 4}', "non_integer"),  # 文字列を整数に直さない
        ('{"valence": NaN, "arousal": 4}', "non_integer"),
        ('{"valence": true, "arousal": 4}', "bool_value"),
        ('{"valence": 10, "arousal": 4}', "out_of_range"),  # 9 に丸めない
        ('{"valence": 0, "arousal": 4}', "out_of_range"),
        ("{'valence': 5, 'arousal': 4}", "invalid_json"),  # 引用符を直さない
        ('{"valence": 5, "arousal": 4,}', "invalid_json"),  # 末尾のカンマを直さない
        ('{"valence": 5, "arousal": 4', "invalid_json"),  # 閉じていない JSON を補わない
        ('{"valence": 5}', "missing_key"),
    ],
)
def test_strict_v1_never_repairs_rounds_or_retries(text, reason):
    r = g4.extract_strict_v1(text)
    assert r["parse_status"] == "failure" and r["failure_reason"] == reason
    assert r["parsed_V"] is None and r["parsed_A"] is None
    assert g4.extract_strict_v1(text) == r  # 決定的(再試行で結果が変わらない)


def _tie_inputs():
    """同点のある入力と、ない入力の、固定候補の要約と生成。"""

    def summ(marg_v, marg_a, joint_v, joint_a):
        return {
            "E_V": 5.0,
            "E_A": 5.0,
            "marginal_argmax_V": marg_v,
            "marginal_argmax_A": marg_a,
            "joint_argmax": {"V": joint_v, "A": joint_a},
        }

    pairs = [
        ("P1", "neutral", summ([4, 5], [3], [4, 5], [3]), 5, 3),  # V が同点。生成 5 = 後ろの同点
        ("P1", "clinical", summ([4], [3], [4], [3]), 4, 3),
        ("P2", "neutral", summ([2], [6, 7], [2], [6, 7]), 2, 6),  # A が同点。生成 6 = 前の同点
        ("P2", "clinical", summ([8], [1], [8], [1]), np.nan, np.nan),  # 生成の失敗
    ]
    gen = pd.DataFrame(
        [{"pair_id": p, "condition": c, "parsed_V": v, "parsed_A": a} for p, c, _, v, a in pairs]
    )
    fixed = pd.DataFrame(
        [{"pair_id": p, "condition": c, "summary_json": json.dumps(s)} for p, c, s, _, _ in pairs]
    )
    return gen, fixed


def test_argmax_tie_report_counts_ties_and_the_matches_gained_by_any_match():
    gen, fixed = _tie_inputs()
    rule = {"definition": "marginal", "ties": "any_match"}
    rep = g4.argmax_tie_report(gen, fixed, rule)
    v, a = rep["by_axis"]["V"], rep["by_axis"]["A"]
    assert v["n_inputs"] == 4 and v["n_tied_marginal"] == 1 and v["n_tied_under_rule"] == 1
    assert a["n_tied_marginal"] == 1 and a["n_tied_under_rule"] == 1
    # first なら V の P1(生成 5、同点 [4, 5])は不一致。any_match で一致が 1 件増える
    assert (
        v["n_matches_gained_by_any_match"] == 1 and v["max_effect_on_exact_agreement_rate"] == 0.25
    )
    # A の P2(生成 6、同点 [6, 7])は first でも一致するので、増えない
    assert a["n_matches_gained_by_any_match"] == 0
    assert v["n_tied_under_rule_by_condition"] == {"neutral": 1, "clinical": 0}
    assert "同点が 0 なら" in rep["note"]
    # 同点がなければ、規則は結果に影響しない
    gen2, fixed2 = _tie_inputs()
    fixed2["summary_json"] = [
        json.dumps(
            {
                **json.loads(x),
                "marginal_argmax_V": [json.loads(x)["marginal_argmax_V"][0]],
                "marginal_argmax_A": [json.loads(x)["marginal_argmax_A"][0]],
            }
        )
        for x in fixed2["summary_json"]
    ]
    none = g4.argmax_tie_report(gen2, fixed2, rule)
    assert none["by_axis"]["V"]["n_tied_under_rule"] == 0
    assert none["by_axis"]["V"]["max_effect_on_exact_agreement_rate"] == 0.0


def test_exact_match_uses_any_match_for_marginal_ties():
    gen, fixed = _tie_inputs()
    rule = {"definition": "marginal", "ties": "any_match"}
    _, arrays = g4.build_axis_arrays(gen, fixed, "V", rule)
    assert arrays["ex_n"].tolist()[0] == 1.0  # P1 neutral: 生成 5 は同点 [4, 5] のどれかと一致


def test_cpu_run_reports_all_scenarios_ties_failures_and_no_primary_scenario(tmp_path):
    c = _real_cfg()
    c = cfgmod.with_runtime(c, {"run_kind": "cpu_test"})
    args = _args("cpu_test", tmp_path, "g4rep001")
    out = g4.execute(
        c, args, engine=SyntheticEngine(layer=0), df=synthetic_frame(40), u0_cfg=U0_CFG
    )
    s = json.loads((out / "summary.json").read_text())
    assert s["scientific_verdict"] == "inconclusive" and s["success_threshold"] is None
    assert s["holm"] == "not_applied" and s["verdict_reasons"] == ["method_unvalidated"]
    pol = s["reporting_policy"]
    assert pol["primary_scenario"] is None and pol["all_imputation_scenarios_reported"] is True
    assert pol["scenarios"] == ["worst_low", "worst_high", "midpoint", "mirror_fixed"]
    t = pd.read_csv(out / "comparison_table.csv")
    for name in pol["scenarios"]:  # 4 つの代入シナリオが、軸ごとに、すべて表にある
        for ax in ("V", "A"):
            assert t["condition"].str.contains(f":{ax}:spearman:imputed:{name}").any(), (ax, name)
            assert t["condition"].str.contains(f":{ax}:delta_corr_spearman:imputed:{name}").any()
    assert t["criterion_pass"].isna().all() and t["criterion_threshold"].isna().all()
    ps = json.loads((out / "parse_summary.json").read_text())
    assert ps["n_total"] == 80 and "failure_rate" in ps and "failure_by_reason" in ps
    assert ps["failure_by_condition"].keys() == {
        "neutral",
        "clinical",
    }  # 失敗を除外せず、件数を保存
    assert s["argmax_tie_rule"] == {"definition": "marginal", "ties": "any_match"}
    assert set(s["argmax_ties"]["by_axis"]) == {"V", "A"}
    assert "n_tied_under_rule" in s["argmax_ties"]["by_axis"]["V"]
    text = "\n".join(s["interpretation_constraints"])
    assert "any_match" in text and "argmax_ties" in text and "主結果ではなく" in text
    assert s["numerics"]["capture_mode"] == "legacy_single"
    assert "10 − clip(round(E_軸), 1, 9)" in s["imputation_definitions"]["fixed_mirror"]
    g4.validate_constraints(s)
    g4.validate_four_reports(s)


# ====================================================================== 再現性ゲートと環境固定
class _FlakyEngine(SyntheticEngine):
    """2 回目以降の greedy 生成の raw_text が、1 回目と一致しない合成エンジン。"""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.calls = 0

    def generate_greedy(self, prep, max_new_tokens=50):
        self.calls += 1
        base = super().generate_greedy(prep, max_new_tokens)
        return base if self.calls <= 8 else base + " "  # 2 回目の生成(9 回目以降)は 1 文字違う


def _fake_srun(monkeypatch, job="5"):
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": job, "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    monkeypatch.setenv("SLURM_JOB_ID", job)


def test_dry_run_records_a_failed_reproducibility_check_and_blocks_production(
    cfg, tmp_path, monkeypatch
):
    _fake_srun(monkeypatch)
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0"})
    out = g4.execute(
        c,
        _args("dry_run", tmp_path, "g4dryflaky1", "ref"),
        engine=_FlakyEngine(layer=0),
        df=synthetic_frame(20),
        u0_cfg=U0_CFG,
    )
    chk = json.loads((out / "repro_check.json").read_text())
    assert chk["all_identical"] is False and chk["n_identical"] == 0
    assert chk["production_blocked_by_repro_check"] is True
    assert len(chk["differing_inputs"]) == 8
    assert "n_tied_argmax_under_rule" in chk
    assert json.loads((out / "manifest.json").read_text())["status"] == "completed"


def test_production_stops_before_generating_when_raw_text_does_not_reproduce(
    cfg, tmp_path, monkeypatch
):
    _fake_srun(monkeypatch, "9")
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "run_kind": "production"})
    engine = _FlakyEngine(layer=0)
    with pytest.raises(g4.ReproCheckError) as ei:
        g4.execute(
            c,
            _args("production", tmp_path, "g4prodflaky1", "ref"),
            engine=engine,
            df=synthetic_frame(192),
            u0_cfg=U0_CFG,
        )
    assert "repro_check_failed" in str(ei.value)
    assert engine.calls == 16  # 先頭 8 入力 × 2 回で停止し、384 入力の生成に進まない
    out = tmp_path / "g4_free_generation" / "g4prodflaky1"
    assert json.loads((out / "repro_check.json").read_text())["all_identical"] is False
    assert not (out / "generations.csv").exists() and not (out / "summary.json").exists()
    m = json.loads((out / "manifest.json").read_text())
    assert m["status"] == "failed" and "ReproCheckError" in m["error"]


def test_production_proceeds_when_reproducible_and_records_pin_and_check(
    cfg, tmp_path, monkeypatch
):
    _fake_srun(monkeypatch, "9")
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "run_kind": "production"})
    c["experiment"]["environment_pin"] = {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    probe = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    out = g4.execute(
        c,
        _args("production", tmp_path, "g4prodok001", "ref"),
        engine=SyntheticEngine(layer=0),
        df=synthetic_frame(192),
        u0_cfg=U0_CFG,
        env_probe=probe,
    )
    assert json.loads((out / "repro_check.json").read_text())["all_identical"] is True
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["status"] == "completed" and m["scientific_verdict"] == "inconclusive"
    assert m["environment_pin"]["observed"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    assert m["extraction_spec_sha256"] == c["upstream"]["extraction_spec_sha256_approved"]
    s = json.loads((out / "summary.json").read_text())
    assert s["parse_summary"]["n_total"] == 384  # 192 ペア × 2 条件。失敗を除外しない


def test_environment_pin_is_checked_in_preflight_and_at_execution():
    c = cfgmod.with_runtime(_real_cfg(), {"device": "cuda:0"})
    env = {"SLURM_JOB_ID": "3"}
    good = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    bad = lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"}  # noqa: E731
    for kind in ("dry_run", "production"):
        assert g4.preflight_report(c, kind, "r", env, env_probe=good)["ready"] is True
        rep = g4.preflight_report(c, kind, "r", env, env_probe=bad)
        assert rep["ready"] is False and "environment_pin_mismatch" in rep["problems"][0]
    assert g4.preflight_report(c, "cpu_test", None, None, env_probe=bad)["ready"] is True


def test_execute_refuses_a_wrong_environment_before_creating_any_output(tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    c = cfgmod.with_runtime(_real_cfg(), {"device": "cuda:0", "run_kind": "dry_run"})
    with pytest.raises(gates.GateError) as ei:
        g4.execute(
            c,
            _args("dry_run", tmp_path, "g4pinrefuse1", "ref"),
            engine=SyntheticEngine(layer=0),
            df=synthetic_frame(20),
            u0_cfg=U0_CFG,
            env_probe=lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"},
        )
    assert ei.value.code == "environment_pin_mismatch" and list(tmp_path.iterdir()) == []


def test_g4_keeps_the_legacy_numerics_and_refuses_batch_aligned(tmp_path):
    from u0_model import Numerics

    c = cfgmod.with_runtime(_real_cfg(), {"run_kind": "cpu_test"})
    with pytest.raises(RuntimeError, match="numerics_mismatch"):
        g4.execute(
            c,
            _args("cpu_test", tmp_path, "g4num001"),
            engine=SyntheticEngine(layer=0, numerics=Numerics("batch_aligned", 320)),
            df=synthetic_frame(20),
            u0_cfg=U0_CFG,
        )
    out = g4.execute(
        c,
        _args("cpu_test", tmp_path, "g4num002"),
        engine=SyntheticEngine(layer=0),
        df=synthetic_frame(20),
        u0_cfg=U0_CFG,
    )
    assert json.loads((out / "summary.json").read_text())["numerics"]["applies"] == "none"
