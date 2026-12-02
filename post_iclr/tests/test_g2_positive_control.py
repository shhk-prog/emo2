"""G2(陽性対照)のテスト。GPU もモデルも使わず、線形の偽の Engine で論理を最後まで検証する。"""

import copy
import hashlib
import json

import g2_positive_control as g2
import numpy as np
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_gates as gates
import u0_records as rec
import u0_runs as runs

ROOT = fx.ROOT
U0_CFG = {
    "protection": {
        "roots": ["no_such_root_for_tests"],
        "excluded": [],
        "small_file_suffixes": [".json"],
    },
    "run_id": {"pattern": r"^[a-z0-9][a-z0-9_-]{2,63}$"},
    "stats": {"permutation": {"min_b_perm": 100000}},
}


@pytest.fixture(scope="module")
def cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g2.yaml")[0]


def _rows(n=9):
    return [
        g2.PairRow(f"P{i:03d}", ["grief", "terror", "rage"][i % 3], f"CLIN {i}", f"NEUT {i}")
        for i in range(n)
    ]


@pytest.fixture(scope="module")
def collected(cfg):
    spec = cfg["spec"]
    eng = g2.SyntheticEngine()
    rows = _rows(9)
    log = g2.CallLog()
    donors = g2.donor_assignment([r.pair_id for r in rows], 5, 42)
    train = _rows(12)
    for r in train:  # train 用に別の文
        r.aff_text, r.neu_text = f"CLIN train {r.pair_id}", f"NEUT train {r.pair_id}"
    dirs = g2.fit_directions(
        eng, train, pd.DataFrame(), g2._spec_with_base(spec, cfg["experiment"]), log
    )
    n_train_calls = len(log.rows)
    raw = g2.collect_full(eng, rows, donors, dirs, spec, log)
    return {
        "raw": raw,
        "log": log,
        "rows": rows,
        "donors": donors,
        "dirs": dirs,
        "n_train_calls": n_train_calls,
        "spec": spec,
    }


def test_signed_alphas_and_pre_registered_grid(cfg):
    a = g2.signed_alphas(cfg["spec"])
    assert sorted(a) == [-16.0, -8.0, -4.0, -2.0, 2.0, 4.0, 8.0, 16.0] and len(a) == 8
    assert cfg["spec"]["conditions"]["p2"]["alphas"] == [2.0, 4.0, 8.0, 16.0]


def test_donor_assignment_is_fixed_non_self_and_without_replacement():
    ids = [f"p{i}" for i in range(10)]
    d1, d2 = g2.donor_assignment(ids, 5, 42), g2.donor_assignment(ids, 5, 42)
    assert d1 == d2 and set(d1) == set(ids)
    for p, ds in d1.items():
        assert p not in ds and len(set(ds)) == 5
    assert g2.donor_assignment(ids, 5, 43) != d1
    with pytest.raises(ValueError):
        g2.donor_assignment(["a", "b", "c"], 5, 1)


def test_expected_sign_arrays_and_hash_check(cfg):
    s = g2.expected_sign_arrays(["grief", "TERROR", "unknown"], cfg["spec"])
    assert s["V"][0] == -1 and s["A"][1] == 1 and np.isnan(s["V"][2])
    bad = copy.deepcopy(cfg["spec"])
    bad["expected_direction"]["hash"] = "0" * 16
    with pytest.raises(ValueError, match="ハッシュ"):
        g2.expected_sign_arrays(["grief"], bad)


def test_call_counts_per_pair_match_the_spec(collected):
    log, rows = collected["log"], collected["rows"]
    # 1 ペアあたり 105 回: clean 2 + P1 1 + S1 5 + S2 1 + P2 16 + S3 80
    n = len(rows)
    test_calls = len(log.rows) - collected["n_train_calls"]
    assert test_calls == 105 * n
    df = log.frame().iloc[collected["n_train_calls"] :]
    assert df["condition"].value_counts().to_dict() == {
        "s3": 80 * n,
        "p2": 16 * n,
        "s1": 5 * n,
        "clean_neu": n,
        "clean_aff": n,
        "p1": n,
        "s2_identity": n,
    }
    assert collected["n_train_calls"] == 2 * 12  # train は self と reader の 2 回ずつ


def test_p1_reproduces_natural_difference_exactly_in_a_linear_world(collected):
    raw = collected["raw"]
    n = raw["clean_aff"] - raw["clean_neu"]
    s_p1 = raw["p1"] - raw["clean_neu"]
    assert np.allclose(s_p1, n)  # 線形の世界では、Clinical の活性の置換は自然差と一致する
    assert np.allclose(raw["s2"], raw["clean_neu"])  # 恒等置換は clean と一致
    chk = g2.s2_identity_check(raw, tolerance=1e-9)
    assert chk["passed"] is True and chk["max_abs_diff_all"] == pytest.approx(0.0)


def test_s1_uses_donor_clinical_states_not_own(collected):
    raw, rows = collected["raw"], collected["rows"]
    eng = g2.SyntheticEngine()
    i, j = 2, 0
    donor = collected["donors"][rows[i].pair_id][j]
    h_donor = eng.capture(eng.prepare(f"CLIN {int(donor[1:])}", "self"))
    expect = eng.expected(eng.prepare(rows[i].neu_text, "self"), patch=h_donor)
    assert raw["s1"][i, j, 0] == pytest.approx(expect.ev)
    assert raw["s1"][i, j, 0] != pytest.approx(raw["p1"][i, 0])


def test_p2_injection_matches_the_linear_formula(collected):
    raw, dirs = collected["raw"], collected["dirs"]
    eng = g2.SyntheticEngine()
    i, ai, xi = 1, 5, 0  # alphas[5] は符号つきの α
    alpha = raw["alphas"][ai]
    d = dirs["d"]["V"]
    shift = eng.gain * alpha * dirs["h_std"]["V"] * float(eng.w[0] @ (d / np.linalg.norm(d)))
    assert raw["p2"][i, ai, xi] - raw["clean_neu"][i, xi] == pytest.approx(shift)


def test_statistics_are_complete_and_primary_is_delta_beta(collected):
    raw, spec = collected["raw"], collected["spec"]
    stats = g2.compute_statistics(raw, spec, min_b_perm=100000)
    assert set(stats["axes"]) == {"V", "A"} and len(stats["p2"]) == 16
    for ax in ("V", "A"):
        a = stats["axes"][ax]
        n = raw["clean_aff"][:, 0 if ax == "V" else 1] - raw["clean_neu"][:, 0 if ax == "V" else 1]
        assert a["secondary"]["beta_p1"]["estimate"] == pytest.approx(1.0)  # 線形の世界
        s1_beta = a["secondary"]["beta_s1"]["estimate"]
        assert a["primary"]["estimate"] == pytest.approx(1.0 - s1_beta)
        assert a["primary"]["n_boot"] == 1000 and a["primary"]["unit"] == "pair_id"
        assert a["p_exploratory"]["p_type"] == "exploratory"
        diag = a["natural"]["diagnostics"]
        assert 1.0 <= diag["n_eff"] <= len(n) and 0 < diag["max_leverage"] <= 1
        assert (
            diag["denominator_ratio_q025"]
            <= diag["denominator_ratio_q500"]
            <= diag["denominator_ratio_q975"]
        )
    assert stats["holm_display"]["primary_p1_minus_s1"]["m"] == 2
    assert stats["holm_display"]["p2_minus_s3"]["m"] == 16
    rec.assert_no_reserved(stats)


def test_gates_l1_l2_l3_are_separate_and_verdict_is_always_inconclusive(collected):
    raw, spec = collected["raw"], collected["spec"]
    stats = g2.compute_statistics(raw, spec, min_b_perm=100000)
    gt = g2.evaluate_gates(
        stats, raw, tolerance=1e-6, gn2_criteria=None, split_matches_reference=True
    )
    assert set(gt) == {"execution_quality", "evaluability", "statistical_criteria"}
    assert gt["statistical_criteria"] == "not_adopted"
    assert gt["evaluability"]["V"]["G-N2"]["status"] == "not_evaluated"
    assert gt["evaluability"]["V"]["G-N2"]["passed"] is None
    v = g2.derive_verdict(gt)
    assert v["verdict"] == "inconclusive" and "method_unvalidated" in v["verdict_reasons"]
    assert all(a["verdict"] == "inconclusive" for a in v["axes"].values())
    # 失敗 run は not_applicable
    assert g2.derive_verdict(gt, "failed")["verdict"] == "not_applicable"


def test_failing_gates_are_recorded_as_reasons_but_never_change_the_verdict(collected):
    raw, spec = collected["raw"], collected["spec"]
    stats = g2.compute_statistics(raw, spec, min_b_perm=100000)
    bad_raw = dict(raw, s2=raw["clean_neu"] + 1.0)  # 恒等置換が τ を超える
    gt = g2.evaluate_gates(
        stats,
        bad_raw,
        tolerance=1e-6,
        gn2_criteria={"min_n_eff": 1e9},
        split_matches_reference=False,
    )
    v = g2.derive_verdict(gt)
    assert v["verdict"] == "inconclusive"
    for reason in (
        "quality_gate_failed:E-1",
        "quality_gate_failed:E-2",
        "evaluability_gate_failed:G-N2",
    ):
        assert reason in v["verdict_reasons"]
    assert gt["evaluability"]["V"]["G-N2"]["passed"] is False


def test_results_table_follows_c6_columns_and_has_no_pass_flags(collected):
    raw, spec = collected["raw"], collected["spec"]
    stats = g2.compute_statistics(raw, spec, min_b_perm=100000)
    t = g2.build_results_table(stats, run_id="r1", model="qwen_instruct")
    assert list(t.columns) == g2.RESULT_COLUMNS
    assert t["criterion_pass"].isna().all() and t["criterion_id"].isna().all()
    assert (t["data_split"] == "not_applicable").all() and (t["experiment_id"] == "g2").all()
    prim = t[t["condition"].str.startswith("p1_minus_s1")]
    assert set(prim["condition"]) == {"p1_minus_s1:V", "p1_minus_s1:A"}
    assert (prim["comparison_family"] == "display_only").all()
    assert (prim["correction_method"] == "holm_display").all()
    assert t[t["condition"].str.startswith("s1:")]["is_control"].all()


def _run_cpu(tmp_path, run_id="g2cpu001"):
    cfg = cfgmod.load_config(ROOT / "configs" / "rebuttal_g2.yaml")[0]
    cfg = cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"})
    args = g2.parse_args(
        ["--run-kind", "cpu_test", "--run-id", run_id, "--output-root", str(tmp_path)]
    )
    return g2.execute(
        cfg,
        args,
        engine=g2.SyntheticEngine(numerics=g2.um.Numerics.from_spec(cfg["spec"])),
        df=g2.synthetic_frame(30),
        u0_cfg=U0_CFG,
    ), cfg


def test_cpu_test_end_to_end_writes_valid_artifacts(tmp_path):
    out, _ = _run_cpu(tmp_path)
    for f in (
        "manifest.start.json",
        "manifest.json",
        "results_table.csv",
        "summary.json",
        "donors.json",
        "records.csv",
        "raw_va.npz",
        "directions.npz",
        "run.log",
    ):
        assert (out / f).exists(), f
    assert not (out / "g2_verdict.json").exists()  # cpu_test では作らない(production だけ)
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["run_kind"] == "cpu_test" and m["experiment_id"] == "g2"
    assert m["scientific_verdict"] == "inconclusive" and m["negative_result_saved"] is True
    assert m["spec_ref"]["sha256"] and m["environment"]["gpus"] == []
    assert m["seeds"]["split"] == 42 and "determinism" in m
    s = json.loads((out / "summary.json").read_text())
    assert s["scientific_verdict"] == "inconclusive" and s["negative_result"] is False
    assert s["gates"]["statistical_criteria"] == "not_adopted"
    assert len(s["interpretation_constraints"]) == 8
    for ax in ("V", "A"):
        assert s["p_exploratory"][ax]["p_type"] == "exploratory"
    rec.assert_no_reserved(s)
    rec.assert_no_reserved(m)
    recs = pd.read_csv(out / "records.csv")
    assert len(recs) == 21 * 2 + 9 * 105  # train 21 ペア × 2 + test 9 ペア × 105
    assert np.load(out / "raw_va.npz")["mean_log_likelihood"].shape == (len(recs), 81)
    assert runs.run_state(out) == "completed"


def test_cpu_test_run_is_reproducible(tmp_path):
    a, _ = _run_cpu(tmp_path, "g2cpu_a")
    b, _ = _run_cpu(tmp_path, "g2cpu_b")
    ta, tb = pd.read_csv(a / "results_table.csv"), pd.read_csv(b / "results_table.csv")
    ta["run_id"] = tb["run_id"] = "x"
    pd.testing.assert_frame_equal(ta, tb)


def test_g2_verdict_file_is_valid_c7_and_checks_pass_for_a_production_source(tmp_path):
    out, _ = _run_cpu(tmp_path, "g2cpu_v")
    s = json.loads((out / "summary.json").read_text())
    mpath = out / "manifest.json"
    m = json.loads(mpath.read_text())
    m["run_kind"] = "production"  # C7 の検証は、参照元が production であることを要求する
    m["environment"]["slurm"]["job_id"] = "1"
    mpath.write_text(json.dumps(m))
    doc = g2.build_g2_verdict(
        s,
        run_id=out.name,
        manifest_sha256=hashlib.sha256(mpath.read_bytes()).hexdigest(),
        results_sha256=hashlib.sha256((out / "results_table.csv").read_bytes()).hexdigest(),
        summary_sha256=hashlib.sha256((out / "summary.json").read_bytes()).hexdigest(),
        spec_ref=s["spec_ref"],
        created_at="2026-11-16T00:00:00Z",
    )
    assert doc["verdict"] == "inconclusive"
    assert doc["basis"]["recovery"]["criterion_pass"] is None
    assert doc["basis"]["detection"]["effect_size"].keys() == {"V", "A"}
    rec.assert_no_reserved(doc)
    (out / "g2_verdict.json").write_text(json.dumps(doc))
    loaded = gates.validate_g2_verdict(
        out / "g2_verdict.json", expected_spec_sha256=s["spec_ref"]["sha256"]
    )
    assert loaded["verdict"]["verdict"] == "inconclusive"


def test_dry_run_only_recomputes_clean_and_s2(cfg):
    eng, log = g2.SyntheticEngine(), g2.CallLog()
    chk = g2.collect_dry_run(eng, _rows(5), log)
    assert len(log.rows) == 3 * 5
    assert {r["condition"] for r in log.rows} == {"clean_neu", "clean_neu_recompute", "s2_identity"}
    assert chk["tau_measured"] == pytest.approx(0.0) and chk["n_pairs"] == 5
    assert "安全係数は掛けない" in chk["rule"]


def test_preflight_and_refusals_create_nothing(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    # 未確定の必須設定(device、τ)がある production は、承認参照があっても拒否
    rc = g2.main(
        ["--run-kind", "production", "--approval-ref", "ref", "--output-root", str(tmp_path)]
    )
    assert rc == g2.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    assert "未確定" in capsys.readouterr().err
    # dry-run は device を与えても、承認参照と srun がなければ拒否
    rc = g2.main(["--run-kind", "dry_run", "--device", "cuda:0", "--output-root", str(tmp_path)])
    assert rc == g2.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    rc = g2.main(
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
    )
    assert rc == g2.EXIT_REFUSED and list(tmp_path.iterdir()) == []  # SLURM_JOB_ID がない
    # --preflight は表を出すだけ
    rc = g2.main(["--run-kind", "production", "--preflight"])
    report = json.loads(capsys.readouterr().out)
    assert rc == g2.EXIT_REFUSED and report["ready"] is False
    assert report["pending"] == ["runtime.device"]  # τ と G-N2 の基準は固定済み
    rc = g2.main(["--run-kind", "cpu_test", "--preflight"])
    assert rc == 0 and json.loads(capsys.readouterr().out)["ready"] is True


def test_dry_run_is_ready_once_device_and_srun_are_given(cfg):
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0"})
    pinned = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    ok = g2.preflight_report(c, "dry_run", "ref", {"SLURM_JOB_ID": "5"}, env_probe=pinned)
    assert ok["ready"] is True and ok["pending"] == []  # dry-run は τ を要求しない
    # τ=0.0 は「確定値」として扱われる(0 は未設定ではない)。固定済みの production は ready
    prod = g2.preflight_report(c, "production", "ref", {"SLURM_JOB_ID": "5"}, env_probe=pinned)
    assert prod["ready"] is True and prod["pending"] == []
    # τ を未確定に戻せば production は拒否される
    c2 = copy.deepcopy(c)
    c2["upstream"]["s2_tolerance"] = None
    rep = g2.preflight_report(c2, "production", "ref", {"SLURM_JOB_ID": "5"}, env_probe=pinned)
    assert rep["ready"] is False and "upstream.s2_tolerance" in rep["pending"]


def test_spec_hash_changes_only_with_spec(cfg):
    h = cfgmod.spec_sha256(cfg)
    c = copy.deepcopy(cfg)
    c["upstream"]["s2_tolerance"] = 0.5
    c["runtime"]["device"] = "cuda:1"
    assert cfgmod.spec_sha256(c) == h
    c["spec"]["site"]["layer"] = 15
    assert cfgmod.spec_sha256(c) != h


def test_spec_pins_the_approved_site_and_never_stores_a_theta(cfg):
    spec = cfg["spec"]
    assert spec["site"] == {"layer": 14, "position": "prompt_end", "hook_point": "POST_MLP_RESID"}
    assert spec["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }
    assert spec["conditions"]["s1"]["k"] == 5 and spec["conditions"]["s3"]["k"] == 5
    assert spec["verdict"]["allowed"] == ["inconclusive", "not_applicable"]
    assert "theta" not in json.dumps(cfg).lower() and "θ" not in json.dumps(cfg, ensure_ascii=False)
    # τ=0(S2 恒等性の数値検証にだけ使う)は _006/_007 の結果確認後に固定。G-N2 は候補 A で固定済み
    assert cfg["upstream"] == {
        "s2_tolerance": 0.0,
        "gn2_criteria": {"min_n_eff": 12, "max_leverage": 0.20, "min_denominator_ratio_q025": 0.50},
    }
    assert cfg["spec"]["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }


# ====================================================================== 数値規約(案 C)
def test_config_declares_batch_aligned_numerics_with_a_fixed_pad_to(cfg):
    num = cfg["spec"]["numerics"]
    assert num["capture_mode"] == "batch_aligned" and num["pad_to"] == 320
    assert g2.um.Numerics.from_spec(cfg["spec"]) == g2.um.Numerics("batch_aligned", 320)
    # numerics は spec の一部なので、spec_ref のハッシュに含まれる(旧実装の結果と区別できる)
    legacy = copy.deepcopy(cfg)
    del legacy["spec"]["numerics"]
    assert cfgmod.spec_sha256(legacy) != cfgmod.spec_sha256(cfg)


def test_dry_run_s2_is_zero_with_batch_aligned_but_not_with_legacy_single_capture():
    """経路依存のノイズがある合成エンジン。単独 capture は S2 ≠ clean、バッチ内 capture は 0。"""
    um = g2.um
    legacy = g2.SyntheticEngine(single_capture_noise=0.05)
    aligned = g2.SyntheticEngine(
        single_capture_noise=0.05, numerics=um.Numerics("batch_aligned", 320)
    )
    chk_l = g2.collect_dry_run(legacy, _rows(6), g2.CallLog())
    chk_a = g2.collect_dry_run(aligned, _rows(6), g2.CallLog())
    assert chk_l["s2_max_abs_diff"]["V"] > 0.0
    assert chk_a["s2_max_abs_diff"] == {"V": 0.0, "A": 0.0} and chk_a["tau_measured"] == 0.0
    assert chk_a["recompute_max_abs_diff"] == {"V": 0.0, "A": 0.0}


def test_p1_and_s1_donors_use_batch_aligned_activations_without_changing_the_estimand():
    """P1/S1 の donor の対応は変えず、置換に使う活性だけがバッチ内 capture になる。"""
    um = g2.um
    aligned_numerics = um.Numerics("batch_aligned", 320)
    noisy = g2.SyntheticEngine(single_capture_noise=0.05, numerics=aligned_numerics)
    exact = g2.SyntheticEngine(numerics=um.Numerics("batch_aligned", 320))
    rows = _rows(7)
    donors = g2.donor_assignment([r.pair_id for r in rows], 5, 42)
    spec = cfgmod.load_config(ROOT / "configs" / "rebuttal_g2.yaml")[0]["spec"]
    dirs = {
        "d": {"V": np.ones(12), "A": np.ones(12)},
        "h_std": {"V": 1.0, "A": 1.0},
        "rand": {"V": [np.ones(12)] * 5, "A": [np.ones(12)] * 5},
    }
    raw_n = g2.collect_full(noisy, rows, donors, dirs, spec, g2.CallLog())
    raw_e = g2.collect_full(exact, rows, donors, dirs, spec, g2.CallLog())
    # batch_aligned では、擾乱のある単独 capture の経路は使われないので、結果は同一
    for key in ("clean_neu", "clean_aff", "p1", "s1", "s2", "p2", "s3"):
        assert np.array_equal(raw_n[key], raw_e[key]), key
    assert raw_n["pair_ids"] == raw_e["pair_ids"]
    assert np.array_equal(raw_n["s2"], raw_n["clean_neu"])


def test_engine_with_a_different_numerics_than_the_spec_is_refused(tmp_path):
    cfg = cfgmod.load_config(ROOT / "configs" / "rebuttal_g2.yaml")[0]
    cfg = cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"})
    args = g2.parse_args(
        ["--run-kind", "cpu_test", "--run-id", "g2numerr01", "--output-root", str(tmp_path)]
    )
    with pytest.raises(RuntimeError, match="numerics_mismatch"):
        g2.execute(cfg, args, engine=g2.SyntheticEngine(), df=g2.synthetic_frame(30), u0_cfg=U0_CFG)


def test_cpu_test_records_numerics_and_engine_info(tmp_path):
    out, cfg = _run_cpu(tmp_path, run_id="g2numrec01")
    numerics = json.loads((out / "numerics.json").read_text())
    assert numerics["capture_mode"] == "batch_aligned" and numerics["pad_to"] == 320
    info = json.loads((out / "engine_info.json").read_text())
    assert info["numerics"]["capture_mode"] == "batch_aligned"


# ====================================================================== 実行環境の固定
def test_config_pins_the_environment_to_iag03_h100_nvl(cfg):
    assert cfg["experiment"]["environment_pin"] == {
        "host": "iag-03",
        "gpu_name": "NVIDIA H100 NVL",
    }


def test_preflight_reports_the_pin_mismatch_and_ready_only_on_the_pinned_environment(cfg):
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0"})
    ok_env = {"SLURM_JOB_ID": "5"}
    good = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    bad = lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"}  # noqa: E731
    assert g2.preflight_report(c, "dry_run", "ref", ok_env, env_probe=good)["ready"] is True
    rep = g2.preflight_report(c, "dry_run", "ref", ok_env, env_probe=bad)
    assert rep["ready"] is False and "environment_pin_mismatch" in rep["problems"][0]
    # cpu_test は環境に依らず起動できる
    assert g2.preflight_report(c, "cpu_test", None, None, env_probe=bad)["ready"] is True


def test_execute_refuses_a_wrong_environment_before_creating_any_output(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "run_kind": "dry_run"})
    args = g2.parse_args(
        [
            "--run-kind",
            "dry_run",
            "--run-id",
            "g2pinrefuse1",
            "--approval-ref",
            "ref",
            "--device",
            "cuda:0",
            "--output-root",
            str(tmp_path),
        ]
    )
    with pytest.raises(g2.gates.GateError) as ei:
        g2.execute(
            c,
            args,
            engine=g2.SyntheticEngine(numerics=g2.um.Numerics.from_spec(c["spec"])),
            df=g2.synthetic_frame(30),
            u0_cfg=U0_CFG,
            env_probe=lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"},
        )
    assert ei.value.code == "environment_pin_mismatch" and list(tmp_path.iterdir()) == []


def test_tau_zero_requires_bitwise_identity_and_is_not_an_equivalence_margin(tmp_path):
    base = {"s2": np.zeros((4, 2)), "clean_neu": np.zeros((4, 2))}
    assert g2.s2_identity_check(base, 0.0)["passed"] is True
    off = {"s2": base["s2"] + np.array([[0.0, 1e-12]] * 4), "clean_neu": base["clean_neu"]}
    assert g2.s2_identity_check(off, 0.0)["passed"] is False  # τ=0 は、1e-12 の差でも不合格
    assert g2.s2_identity_check(off, None)["passed"] is None  # 未確定は「未評価」
    # 固定した τ=0 で、cpu_test(batch_aligned の合成エンジン)の E-2 は合格する
    out, cfg = _run_cpu(tmp_path, run_id="g2tauzero01")
    assert cfg["upstream"]["s2_tolerance"] == 0.0
    s = json.loads((out / "summary.json").read_text())
    e2 = s["gates"]["execution_quality"]["E-2"]
    assert e2["passed"] is True and e2["detail"]["tolerance"] == 0.0
    # τ は効果量の同等性判定に使われない(要約に、τ を余白とする項目がない)
    assert "equivalence" not in json.dumps(s).lower()
