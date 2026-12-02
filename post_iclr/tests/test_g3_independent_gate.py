"""G3(独立評価)のテスト。GPU もモデルも使わず、線形の偽の Engine で論理を最後まで検証する。"""

import copy
import hashlib
import importlib.util
import json

import g3_independent_gate as g3
import numpy as np
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_gates as gates
import u0_records as rec
import u0_runs as runs
import u0_split as sp
import u0_stats as st
import yaml
from u0_synthetic import SyntheticEngine, synthetic_frame

ROOT = fx.ROOT
U0_CFG = {
    "protection": {"roots": ["no_such_root_for_tests"], "excluded": [], "small_file_suffixes": []},
    "run_id": {"pattern": r"^[a-z0-9][a-z0-9_-]{2,63}$"},
    "stats": {"permutation": {"min_b_perm": 100000}},
}
PROTOCOL = {
    "cv_folds": 3,
    "ridge_alphas": [0.1, 10.0],
    "preprocessing": "none",
    "tie_break": "lowest_layer",
}


@pytest.fixture(scope="module")
def cfg():
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]
    cfgmod.set_path(c, "upstream.split_seed", 11)
    cfgmod.set_path(c, "upstream.selection_protocol", PROTOCOL)
    cfgmod.set_path(c, "upstream.control_seed", 42)
    # この fixture は、環境(ホスト・GPU)に依らない論理の検証用。環境固定の検証は、実 config を
    # 読む専用のテスト(test_config_fixes_..、test_discovery_preflight_.. など)で行う
    c["experiment"].pop("environment_pin", None)
    return c


def _args(phase, run_kind, tmp_path, run_id, **extra):
    argv = [
        "--phase",
        phase,
        "--run-kind",
        run_kind,
        "--run-id",
        run_id,
        "--output-root",
        str(tmp_path),
    ]
    for k, v in extra.items():
        argv += [f"--{k.replace('_', '-')}", str(v)]
    return g3.parse_args(argv)


def _conf_engine(**kw):
    """Confirmation の合成エンジン。数値規約は、config の spec.numerics に合わせる。"""
    spec = cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]["spec"]
    return SyntheticEngine(layer=0, numerics=g3.um.Numerics.from_spec(spec), **kw)


def _discovery(cfg, tmp_path, run_id="g3disc001", n_pairs=60):
    out = g3.execute(
        cfg,
        _args("discovery", "cpu_test", tmp_path, run_id),
        engine=SyntheticEngine(layer=0),
        df=synthetic_frame(n_pairs),
        u0_cfg=U0_CFG,
    )
    return out


@pytest.fixture(scope="module")
def disc_run(cfg, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g3")
    return _discovery(cfg, tmp), tmp


# ---------------------------------------------------------------- (1) 分割と過去の分割
def test_split_is_disjoint_stratified_and_recorded(disc_run):
    out, _ = disc_run
    split = sp.load_split(out / "split.json")
    d, c = split["discovery_pair_ids"], split["confirmation_pair_ids"]
    assert set(d).isdisjoint(c) and len(d) == len(c) == 30
    emo = synthetic_frame(60).set_index("pair_id")["target_emotion"]
    for e in emo.unique():
        assert sum(emo[p] == e for p in d) == sum(emo[p] == e for p in c)
    assert split["seed"] == 11 and split["unit_of_split"] == "pair_id"
    m = json.loads((out / "manifest.json").read_text())
    assert m["seeds"]["split"] == 11 and m["phase"] == "discovery"


def test_prior_overlap_counts_are_recorded_and_known_limits_listed(disc_run):
    out, _ = disc_run
    prior = json.loads((out / "prior_usage.json").read_text())
    rq1 = prior["sources"]["rq1"]
    assert rq1["train"]["n"] + rq1["test"]["n"] == 60
    assert (
        rq1["train"]["overlap_with_new_confirmation"] + rq1["test"]["overlap_with_new_confirmation"]
        == 30
    )
    assert prior["n_pairs_used_in_any_reconstructed_prior_split"] == 60
    assert any("V1" in x["source"] or "v1" in x["source"] for x in prior["not_reconstructed"])


def test_rq3_split_reconstruction_matches_the_rq3_procedure():
    df = synthetic_frame(40)
    d, c = g3.rq3_pair_split_ids(df, 0.5, 42)
    rng = np.random.RandomState(42)
    uniq = df["pair_id"].unique()
    rng.shuffle(uniq)
    assert d == {str(p) for p in uniq[:20]} and c == {str(p) for p in uniq[20:]}


# ---------------------------------------------------------------- (2) 漏れの防止
def test_discovery_states_use_only_discovery_pairs(disc_run):
    out, _ = disc_run
    split = sp.load_split(out / "split.json")
    z = np.load(out / "discovery_hidden.npz")
    used = set(z["pair_ids"].tolist())
    assert used <= set(split["discovery_pair_ids"])
    assert used.isdisjoint(split["confirmation_pair_ids"])
    with pytest.raises(sp.ConfirmationLeakError):
        sp.assert_discovery_only(
            list(used) + [split["confirmation_pair_ids"][0]],
            split["confirmation_pair_ids"],
            "層選択",
        )


# ---------------------------------------------------------------- (3)(4) 層選択、方向、対照
def test_layer_selection_picks_the_peak_layer_in_the_synthetic_world(disc_run):
    out, _ = disc_run
    sel = json.loads((out / "selected_config.json").read_text())
    for key, site in sel["sites"].items():
        assert site["layer"] == 3, key  # 合成世界の振幅は 3 層目で最大
        assert len(site["cv_r2_by_layer"]) == 8
        assert site["cv_r2"] == max(r["r2"] for r in site["cv_r2_by_layer"])
    assert set(sel["sites"]) == {f"{p}:{a}" for p in ("prompt_end", "pre_V", "pre_A") for a in "VA"}


def test_tie_break_rule_and_protocol_validation():
    rows = [{"layer": i, "r2": r} for i, r in enumerate([0.1, 0.5, 0.2, 0.5])]
    assert g3.select_layer(rows, "lowest_layer") == 1
    assert g3.select_layer(rows, "highest_layer") == 3
    with pytest.raises(ValueError):
        g3.select_layer(rows, "random")


def test_cv_r2_is_out_of_fold_and_nonnegative_for_a_real_signal():
    rng = np.random.default_rng(0)
    y = rng.normal(size=60)
    good = np.stack(
        [
            y[:, None] * rng.normal(size=(1, 10)) + 0.1 * rng.normal(size=(60, 10)),
            rng.normal(size=(60, 10)),
        ],
        axis=1,
    )  # 層 0 に信号、層 1 は雑音
    rows = g3.cv_r2_by_layer(good, y, PROTOCOL)
    assert rows[0]["r2"] > 0.8 and rows[1]["r2"] < 0.3
    assert set(rows[0]["r2_by_alpha"]) == {"0.1", "10.0"}
    std = g3.cv_r2_by_layer(good, y, dict(PROTOCOL, preprocessing="standardize"))
    assert std[0]["r2"] > 0.8


def test_controls_are_unit_norm_k5_reproducible_and_orthogonal_ones_are_perpendicular():
    d = np.random.default_rng(1).normal(size=16)
    d = d / np.linalg.norm(d)
    r1, p1 = g3.make_controls(d, "V", 42, 5, 5)
    r2, p2 = g3.make_controls(d, "V", 42, 5, 5)
    assert r1.shape == p1.shape == (5, 16) and np.array_equal(r1, r2) and np.array_equal(p1, p2)
    assert np.allclose(np.linalg.norm(r1, axis=1), 1.0, atol=1e-6)
    assert np.allclose(np.linalg.norm(p1, axis=1), 1.0, atol=1e-6)
    assert np.allclose(p1 @ d, 0.0, atol=1e-6)
    ra, _ = g3.make_controls(d, "A", 42, 5, 5)  # A 軸は別の seed(+100)
    assert not np.array_equal(r1, ra)
    r3, _ = g3.make_controls(d, "V", 43, 5, 5)
    assert not np.array_equal(r1, r3)


def test_selected_arrays_have_the_expected_keys_and_shapes(disc_run):
    out, _ = disc_run
    z = np.load(out / "selected_arrays.npz")
    k = "prompt_end__V"
    assert z[f"{k}__d_v"].shape == (12,) and z[f"{k}__rand"].shape == (5, 12)
    assert z[f"{k}__perp"].shape == (5, 12) and z[f"{k}__mu_neu"].shape == (12,)


# ---------------------------------------------------------------- Discovery の manifest とハッシュ
def test_discovery_manifest_records_selected_config_hashes(disc_run):
    out, _ = disc_run
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert (
        m["selected_config_sha256"]
        == hashlib.sha256((out / "selected_config.json").read_bytes()).hexdigest()
    )
    assert (
        m["selected_arrays_sha256"]
        == hashlib.sha256((out / "selected_arrays.npz").read_bytes()).hexdigest()
    )
    t = pd.read_csv(out / "discovery_table.csv")
    assert (t["data_split"] == "discovery").all() and t["selected"].sum() == 6


# ---------------------------------------------------------------- Confirmation(cpu_test)
@pytest.fixture(scope="module")
def conf_run(cfg, disc_run):
    out_d, tmp = disc_run
    out = g3.execute(
        cfg,
        _args("confirmation", "cpu_test", tmp, "g3conf001"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    return out, out_d


def test_confirmation_uses_only_confirmation_pairs_and_writes_valid_artifacts(conf_run):
    out, out_d = conf_run
    for f in (
        "manifest.json",
        "manifest.start.json",
        "results_table.csv",
        "summary.json",
        "records.csv",
        "run.log",
    ):
        assert (out / f).exists(), f
    split = sp.load_split(out_d / "split.json")
    recs = pd.read_csv(out / "records.csv")
    assert set(recs["pair_id"]) <= set(split["confirmation_pair_ids"])
    assert set(recs["pair_id"]).isdisjoint(split["discovery_pair_ids"])
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["phase"] == "confirmation" and m["scientific_verdict"] == "inconclusive"
    assert m["upstream_runs"][0]["relation"] == "discovery_run"
    assert (
        m["selected_config_sha256"]
        == json.loads((out_d / "manifest.json").read_text())["selected_config_sha256"]
    )


def test_scientific_verdict_is_always_inconclusive_and_legacy_gate_is_separate(conf_run):
    out, _ = conf_run
    s = json.loads((out / "summary.json").read_text())
    assert (
        s["scientific_verdict"] == "inconclusive" and "method_unvalidated" in s["verdict_reasons"]
    )
    assert s["negative_result"] is False and s["gates"]["statistical_criteria"] == "not_adopted"
    assert s["gate_decision_kind"] == "descriptive_legacy"
    assert (
        s["legacy_gate"]["kind"] == "descriptive_legacy"
        and s["legacy_gate"]["correction"] == "none"
    )
    assert s["scientific_verdict"] not in ("GO", "NO_GO")
    assert s["legacy_gate"]["decision"] in ("GO", "GO (Valence-only)", "GO (Arousal-only)", "NO_GO")
    cells = {(c["position"], c["axis"]) for c in s["legacy_gate"]["cells"]}
    assert cells == {("prompt_end", "V"), ("prompt_end", "A"), ("pre_V", "V"), ("pre_A", "A")}
    # 生成段階の位置は話題統制が定義されないため、判定は not_evaluable
    stage = [c for c in s["legacy_gate"]["cells"] if c["position"] != "prompt_end"]
    assert all(c["decision"] == "not_evaluable" for c in stage)
    assert all(c["criteria"]["evaluation"]["topic_tvd"]["satisfied"] is None for c in stage)
    validate = g3.validate_constraints(s)
    assert validate is None
    assert s["exploratory_vs_independent"] == {"exploratory_n": 30, "independent_n": 30}


def test_results_table_has_confirmation_split_and_null_criterion_pass(conf_run):
    out, _ = conf_run
    t = pd.read_csv(out / "results_table.csv")
    assert list(t.columns) == g3.RESULT_COLUMNS
    assert (t["data_split"] == "confirmation").all() and t["criterion_pass"].isna().all()
    legacy = t[t["condition"].str.startswith("legacy:")]
    assert len(legacy) >= 12 and (legacy["correction_method"] == "none").all()
    contrast = t[t["condition"].str.startswith("specificity_contrast:")]
    assert (contrast["comparison_family"] == "display_only").all()


def test_p_values_are_withheld_until_the_design_is_fixed(conf_run):
    out, _ = conf_run
    s = json.loads((out / "summary.json").read_text())
    assert s["p_exploratory"] is None and s["holm_display"] == {}
    for entry in s["specificity_contrast"].values():
        assert entry["p_exploratory"] is None and "U2-O4" in entry["p_exploratory_note"]
        assert (
            entry["random"]["ci_lower"]
            <= entry["random"]["estimate"]
            <= entry["random"]["ci_upper"]
        )
    assert s["sensitivity_excluding_rq2_15"]["performed"] is False
    assert s["secondary_recalibration"]["status"] == "not_evaluated"


def test_exploratory_p_is_output_with_notes_once_the_design_is_given(cfg, disc_run, tmp_path):
    out_d, _ = disc_run
    c = copy.deepcopy(cfg)
    cfgmod.set_path(
        c,
        "upstream.p_exploratory_design",
        {"label_unit": "pair", "controls": ["random"], "b_perm": 100000, "seed": 7},
    )
    out = g3.execute(
        c,
        _args("confirmation", "cpu_test", tmp_path, "g3p001"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    s = json.loads((out / "summary.json").read_text())
    ps = s["p_exploratory"]
    assert set(ps) == {"prompt_end:V", "prompt_end:A", "pre_V:V", "pre_A:A"}
    for p in ps.values():
        st.validate_p_exploratory(p)
        assert p["B_perm"] == 100000 and p["design"]["controls"] == ["random"]
    assert set(s["holm_display"]) == {"prompt_end", "generation_stage"}
    assert all(h["correction_method"] == "holm_display" for h in s["holm_display"].values())


def test_sensitivity_analysis_excludes_the_listed_pairs(cfg, disc_run, tmp_path):
    out_d, _ = disc_run
    split = sp.load_split(out_d / "split.json")
    ids = split["confirmation_pair_ids"][:15]
    f = tmp_path / "rq2_ids.txt"
    f.write_text("# RQ2 の因果評価の 15 件\n" + "\n".join(ids) + "\n")
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.rq2_causal_pair_ids_file", str(f))
    out = g3.execute(
        c,
        _args("confirmation", "cpu_test", tmp_path, "g3sens001"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    sens = json.loads((out / "summary.json").read_text())["sensitivity_excluding_rq2_15"]
    assert sens["performed"] is True and len(sens["excluded_pair_ids"]) == 15
    for cell in sens["cells"].values():
        assert cell["n_after_exclusion"] == 15 and cell["descriptive_only"] is True


# ---------------------------------------------------------------- (12) 旧 Gate は既存関数と一致
def _rq1_gate():
    path = ROOT / "v3" / "primary" / "run_rq1_state_induction.py"
    spec = importlib.util.spec_from_file_location("rq1_for_g3_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.evaluate_go_no_go_gate


def _ci(point, lo, hi):
    return {"point": point, "ci_lower": lo, "ci_upper": hi}


@pytest.mark.parametrize("seed", range(12))
def test_legacy_decision_matches_the_existing_evaluate_go_no_go_gate(seed):
    gate_fn = _rq1_gate()
    gate_cfg = yaml.safe_load((ROOT / "configs" / "v3_experiments.yaml").read_text())[
        "gate_criteria"
    ]
    r = np.random.default_rng(seed)

    def cis():
        return {
            "slope": _ci(*sorted_triplet(r, 0.0, 0.3)),
            "specificity": _ci(*sorted_triplet(r, -0.05, 0.15)),
            "necessity": _ci(*sorted_triplet(r, -0.1, 0.3)),
            "topic_tvd": _ci(*sorted_triplet(r, 0.0, 0.3)),
        }

    cv, ca = cis(), cis()
    results = {}
    for ax, c in (("v", cv), ("a", ca)):
        results[f"slope_{ax}_ci"] = c["slope"]
        results[f"specificity_{ax}_ci"] = c["specificity"]
        results[f"attenuation_ratio_{ax}_ci"] = c["necessity"]
        results[f"topic_tvd_{ax}_ci"] = c["topic_tvd"]
    for c in (cv, ca):
        for v in c.values():
            v["n"] = 50
    existing = gate_fn(results, gate_cfg)
    mine_v = g3.legacy_cell_decision(cv, gate_cfg)["decision"]
    mine_a = g3.legacy_cell_decision(ca, gate_cfg)["decision"]
    assert mine_v == existing["decision_valence"] and mine_a == existing["decision_arousal"]
    assert g3.legacy_position_decision(mine_v, mine_a) == existing["decision"]


def sorted_triplet(r, lo, hi):
    a = np.sort(r.uniform(lo, hi, size=3))
    return float(a[1]), float(a[0]), float(a[2])


def test_legacy_thresholds_in_config_equal_the_existing_gate_criteria(cfg):
    existing = yaml.safe_load((ROOT / "configs" / "v3_experiments.yaml").read_text())[
        "gate_criteria"
    ]
    mine = cfg["spec"]["legacy_gate"]
    for k in (
        "min_sufficiency_slope",
        "min_specificity_diff",
        "min_necessity_attenuation",
        "max_topic_tvd",
    ):
        assert mine[k] == existing[k]


def test_legacy_position_decision_labels():
    assert g3.legacy_position_decision("GO", "GO") == "GO"
    assert g3.legacy_position_decision("GO", "NO_GO") == "GO (Valence-only)"
    assert g3.legacy_position_decision("NO_GO", "GO") == "GO (Arousal-only)"
    assert g3.legacy_position_decision("NO_GO", "NO_GO") == "NO_GO"
    assert g3.legacy_position_decision("not_evaluable", "GO") is None


# ---------------------------------------------------------------- 事前検査と拒否
def test_constraints_validation_detects_missing_items():
    ok = {"interpretation_constraints": g3.INTERPRETATION_CONSTRAINTS}
    g3.validate_constraints(ok)
    for drop in ("デコード性能", "新しい部位選択の手続き", "効果の不存在"):
        bad = {
            "interpretation_constraints": [
                c for c in g3.INTERPRETATION_CONSTRAINTS if drop not in c
            ]
        }
        with pytest.raises(rec.RecordError, match="制約"):
            g3.validate_constraints(bad)


def test_confirmation_is_refused_when_selected_config_was_tampered(cfg, disc_run, tmp_path):
    out_d, tmp = disc_run
    import shutil

    copy_dir = tmp_path / "g3_discovery_copy"
    shutil.copytree(out_d, copy_dir)
    sel = json.loads((copy_dir / "selected_config.json").read_text())
    sel["sites"]["prompt_end:V"]["layer"] = 0  # 結果を見て層を選び直した、という改ざん
    (copy_dir / "selected_config.json").write_text(json.dumps(sel))
    with pytest.raises(gates.GateError) as e:
        g3.execute(
            cfg,
            _args("confirmation", "cpu_test", tmp_path, "g3tamper01"),
            engine=_conf_engine(),
            df=synthetic_frame(60),
            u0_cfg=U0_CFG,
            discovery_dir=copy_dir,
        )
    assert e.value.code == "selected_config_hash_mismatch"
    assert not (tmp_path / "g3_independent_gate" / "g3tamper01").exists()  # 出力先を作る前に拒否


def test_confirmation_is_refused_when_discovery_is_incomplete(cfg, tmp_path):
    d = tmp_path / "g3_discovery_started"
    d.mkdir()
    (d / "manifest.start.json").write_text("{}")
    with pytest.raises(gates.GateError) as e:
        g3.load_discovery(d)
    assert e.value.code == "discovery_incomplete"


def test_preflight_and_refusals_create_nothing(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    base = ["--output-root", str(tmp_path)]
    # 未確定の値(device)が残る discovery は拒否(split_seed などは 2026-11-17 に固定済み)
    rc = g3.main(["--phase", "discovery", "--run-kind", "dry_run", "--approval-ref", "r", *base])
    assert rc == g3.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    assert "未確定" in capsys.readouterr().err
    # confirmation の production は、G2 の検証に使う値が未確定なら拒否
    rc = g3.main(
        [
            "--phase",
            "confirmation",
            "--run-kind",
            "production",
            "--approval-ref",
            "r",
            "--device",
            "cuda:0",
            *base,
        ]
    )
    assert rc == g3.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    rc = g3.main(["--phase", "discovery", "--run-kind", "production", "--preflight"])
    report = json.loads(capsys.readouterr().out)
    assert rc == g3.EXIT_REFUSED and not report["ready"]
    assert report["pending"] == ["runtime.device"]  # Discovery の設定は固定済み
    rc = g3.main(["--phase", "confirmation", "--run-kind", "production", "--preflight"])
    pending = json.loads(capsys.readouterr().out)["pending"]
    # Confirmation の入力(discovery_run、G2 の verdict、追加承認)は 2026-11-17 に記録済み
    assert pending == ["runtime.device"]
    rc = g3.main(["--phase", "discovery", "--run-kind", "cpu_test", "--preflight"])
    assert rc == 0 and json.loads(capsys.readouterr().out)["ready"] is True


def test_dry_run_requirements_are_separate_from_production(cfg):
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "phase": "confirmation"})
    cfgmod.set_path(c, "upstream.discovery_run", "x")
    pinned = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    env = {"SLURM_JOB_ID": "1"}
    ok = g3.preflight_report(c, "dry_run", "confirmation", "r", env, env_probe=pinned)
    assert ok["ready"] is True  # dry-run の Confirmation は G2 の値を要求しない
    prod = g3.preflight_report(c, "production", "confirmation", "r", env, env_probe=pinned)
    assert prod["ready"] is True and prod["pending"] == []  # G2 の値は記録済み
    # production だけが G2 の値を要求する(dry-run は要求しない)
    c2 = copy.deepcopy(c)
    cfgmod.set_path(c2, "upstream.g2_verdict_path", None)
    cfgmod.set_path(c2, "upstream.g2_additional_approval", None)
    assert g3.preflight_report(c2, "dry_run", "confirmation", "r", env, env_probe=pinned)["ready"]
    prod2 = g3.preflight_report(c2, "production", "confirmation", "r", env, env_probe=pinned)
    assert not prod2["ready"] and "upstream.g2_verdict_path" in prod2["pending"]


# ---------------------------------------------------------------- (8) production の C7
# 検証と追加承認
def _g2_run(tmp_path):
    run_dir = tmp_path / "g2run"
    run_dir.mkdir()
    (run_dir / "results_table.csv").write_text("a\n1\n")
    (run_dir / "summary.json").write_text("{}")
    (run_dir / "manifest.json").write_text(
        json.dumps({"run_id": "g2run", "execution_status": "success", "run_kind": "production"})
    )

    def sha(p):
        return hashlib.sha256((run_dir / p).read_bytes()).hexdigest()

    doc = {
        "verdict_schema_version": 1,
        "experiment_id": "g2",
        "verdict": "inconclusive",
        "basis": {"detection": {}, "recovery": {"criterion_pass": None}, "sham": {"passed": True}},
        "source_run_id": "g2run",
        "source_manifest_sha256": sha("manifest.json"),
        "source_results": {
            "results_table.csv": sha("results_table.csv"),
            "summary.json": sha("summary.json"),
        },
        "spec_ref": {"path": "s", "sha256": fx.SHA_A},
        "interpretation_constraints": ["x"],
        "created_at": "2026-11-16T00:00:00Z",
    }
    (run_dir / "g2_verdict.json").write_text(json.dumps(doc))
    return run_dir / "g2_verdict.json", hashlib.sha256(
        (run_dir / "g2_verdict.json").read_bytes()
    ).hexdigest()


def _approval(sha, **over):
    d = {
        "ref": "msg-77",
        "g3_run_id": "g3prod001",
        "source_g2_run_id": "g2run",
        "g2_verdict_sha256": sha,
        "g2_verdict": "inconclusive",
        "constraints_acknowledged": True,
        "recorded_at": "2026-11-16T01:00:00Z",
    }
    d.update(over)
    return d


def test_production_confirmation_requires_c7_validation_and_matching_additional_approval(
    cfg, disc_run, tmp_path
):
    out_d, _ = disc_run
    vp, sha = _g2_run(tmp_path)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.g2_additional_approval", _approval(sha))
    args = _args("confirmation", "production", tmp_path, "g3prod001", approval_ref="r")
    pre = g3.precheck_confirmation(c, args, out_d, vp)
    assert pre["g2_checked"] is True and pre["g2_info"]["g2_verdict_sha256"] == sha
    assert [u["relation"] for u in pre["upstream_runs"]] == ["discovery_run", "g2_verdict_source"]

    bad = copy.deepcopy(c)
    cfgmod.set_path(bad, "upstream.g2_additional_approval", _approval(sha, g3_run_id="other"))
    with pytest.raises(gates.GateError) as e:
        g3.precheck_confirmation(bad, args, out_d, vp)
    assert e.value.code == "g2_additional_approval_mismatch"
    none = copy.deepcopy(c)
    cfgmod.set_path(none, "upstream.g2_additional_approval", None)
    with pytest.raises(gates.GateError) as e:
        g3.precheck_confirmation(none, args, out_d, vp)
    assert e.value.code == "g2_additional_approval_required"
    no_id = _args("confirmation", "production", tmp_path, "g3prod001")
    no_id.run_id = None
    with pytest.raises(gates.GateError) as e:
        g3.precheck_confirmation(c, no_id, out_d, vp)
    assert e.value.code == "run_id_required"
    (vp.parent / "summary.json").write_text('{"tampered": 1}')
    with pytest.raises(gates.GateError) as e:
        g3.precheck_confirmation(c, args, out_d, vp)
    assert e.value.code == "g2_source_mismatch"


def test_full_production_confirmation_run_with_a_faked_srun_environment(
    cfg, disc_run, tmp_path, monkeypatch
):
    out_d, _ = disc_run
    vp, sha = _g2_run(tmp_path)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.g2_additional_approval", _approval(sha))
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE-GPU", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "999", "partition": "test", "node": "n0"}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    monkeypatch.setenv("SLURM_JOB_ID", "999")
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "batch_size": 81, "phase": "confirmation"})
    args = _args("confirmation", "production", tmp_path, "g3prod001", approval_ref="msg-approve-1")
    out = g3.execute(
        c,
        args,
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
        g2_verdict_path=vp,
    )
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["run_kind"] == "production" and m["g2_verdict_sha256"] == sha
    assert m["g2_additional_approval"]["g3_run_id"] == "g3prod001"
    assert m["approval"]["ref"] == "msg-approve-1"
    assert {u["relation"] for u in m["upstream_runs"]} == {"discovery_run", "g2_verdict_source"}
    assert runs.run_state(out) == "completed"


def test_dry_run_confirmation_processes_only_a_few_pairs(cfg, disc_run, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    out_d, _ = disc_run
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE-GPU", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "5", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "phase": "confirmation"})
    out = g3.execute(
        c,
        _args("confirmation", "dry_run", tmp_path, "g3dry001", approval_ref="r"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    assert chk["n_pairs"] == 4 and len(chk["cells"]) == 4
    assert not (out / "summary.json").exists()  # dry-run は判定を作らない
    m = json.loads((out / "manifest.json").read_text())
    assert m["scientific_verdict"] is None and m["run_kind"] == "dry_run"


def test_spec_pins_approved_values(cfg):
    spec = cfg["spec"]
    assert spec["alpha_grid"] == [-1.0, -0.5, 0.0, 0.5, 1.0] and spec["controls"] == {
        "k_random": 5,
        "k_orthogonal": 5,
    }
    assert spec["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }
    assert spec["data"]["split"]["ratio"] == [0.5, 0.5]
    assert [(c["position"], c["axis"]) for c in spec["cells"]] == [
        ("prompt_end", "V"),
        ("prompt_end", "A"),
        ("pre_V", "V"),
        ("pre_A", "A"),
    ]
    assert spec["verdict"]["allowed"] == ["inconclusive", "not_applicable"]


# ====================================================================== selection_protocol の検証
APPROVED_PROTOCOL = {
    "cv_folds": 8,
    "ridge_alphas": [1.0, 10.0, 100.0, 1000.0, 10000.0],
    "preprocessing": "standardize",
    "tie_break": "lowest_layer",
}
DATASET = ROOT / "v1" / "data" / "processed" / "aipsy_4split_all.csv"


def _discovery_ids_and_emotions(seed=20261117):
    from affective_empathy_eval.data import load_v3_matched_pair_table

    df = load_v3_matched_pair_table(str(DATASET))  # 本番と同じ読み込み(Clinical 側の 192 ペア)
    ids = sorted(df["pair_id"].astype(str).unique())
    emo = dict(zip(df["pair_id"].astype(str), df["target_emotion"].astype(str), strict=True))
    disc, _ = sp.split_pair_ids(ids, seed, (0.5, 0.5), emo)
    return sorted(disc), emo


@pytest.mark.skipif(not DATASET.exists(), reason="データセットがない")
def test_eight_folds_on_sorted_discovery_ids_are_exactly_leave_one_emotion_out():
    from sklearn.model_selection import KFold

    disc, emo = _discovery_ids_and_emotions()
    assert len(disc) == 96
    folds = list(KFold(n_splits=8, shuffle=False).split(np.arange(96)))
    held = []
    for tr, te in folds:
        te_emos = {emo[disc[i]] for i in te}
        tr_emos = {emo[disc[i]] for i in tr}
        assert len(te) == 12 and len(te_emos) == 1  # 各 fold は 1 感情だけ
        assert te_emos.isdisjoint(tr_emos)  # 訓練側に、その感情は 1 つもない
        held.append(next(iter(te_emos)))
    assert sorted(held) == sorted(set(emo.values())) and len(set(held)) == 8  # 8 感情が 1 回ずつ


def _blocks_data(n_emotions=8, per=12, dim=6, seed=0):
    rng = np.random.default_rng(seed)
    emo = np.repeat(np.arange(n_emotions), per)
    # 特徴の尺度が感情(fold)ごとに大きく違う: 全データで標準化すると漏洩が起きる
    scale = np.repeat(np.exp(rng.normal(size=n_emotions)), per)[:, None]
    x = rng.normal(size=(n_emotions * per, 1, dim)) * scale[:, :, None] + emo[:, None, None]
    return emo, x


def test_standardization_is_fit_on_the_training_fold_only_no_leakage():
    """標準化は fold の訓練側だけで fit する。全データで fit した場合とは、結果が違う。"""
    from sklearn.linear_model import Ridge
    from sklearn.model_selection import KFold
    from sklearn.preprocessing import StandardScaler

    emo, x = _blocks_data()
    y = emo.astype(float) + np.random.default_rng(1).normal(scale=0.3, size=len(emo))
    proto = {**APPROVED_PROTOCOL, "ridge_alphas": [10.0]}
    got = g3.cv_r2_by_layer(x, y, proto)[0]["r2"]

    def oof(fit_scaler_on_all):
        pred = np.zeros_like(y)
        xl = x[:, 0, :]
        sc_all = StandardScaler().fit(xl)
        for tr, te in KFold(n_splits=8, shuffle=False).split(np.arange(len(y))):
            sc = sc_all if fit_scaler_on_all else StandardScaler().fit(xl[tr])
            pred[te] = (
                Ridge(alpha=10.0).fit(sc.transform(xl[tr]), y[tr]).predict(sc.transform(xl[te]))
            )
        return 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)

    assert got == pytest.approx(oof(False), abs=1e-12)  # 訓練側だけで fit した版と一致
    assert abs(got - oof(True)) > 1e-6  # 全データで fit した(漏洩のある)版とは一致しない


def test_cv_r2_is_pooled_out_of_fold_and_defined_when_y_is_constant_within_each_emotion():
    """R² は、全 fold の out-of-fold 予測を集めてから 1 つ計算する(fold ごとの R² は使わない)。

    各 fold(= 1 感情)の中で y が一定でも、fold 内の分散が 0 であることは問題にならない
    (fold ごとの R² なら 0 割りで定義できないが、pooled R² の分母は全体の分散)。
    """
    emo, x = _blocks_data()
    y_const_within = emo.astype(float)  # 各感情の中で一定。感情間では異なる
    for k in range(8):  # fold ごとの R² の分母は 0
        assert np.sum((y_const_within[emo == k] - y_const_within[emo == k].mean()) ** 2) == 0
    rows = g3.cv_r2_by_layer(x, y_const_within, APPROVED_PROTOCOL)
    r2 = rows[0]["r2"]
    assert np.isfinite(r2) and r2 <= 1.0
    # 分母は全体の分散(8 個の水準の分散)で、pooled R² の定義と一致する
    sst = float(np.sum((y_const_within - y_const_within.mean()) ** 2))
    assert sst > 0
    # 全体で y が一定なら、R² は定義できない(nan)。選択は ValueError で止まる(黙って選ばない)
    rows_c = g3.cv_r2_by_layer(x, np.ones(len(emo)), APPROVED_PROTOCOL)
    assert np.isnan(rows_c[0]["r2"])
    with pytest.raises(ValueError):
        g3.select_layer(rows_c, "lowest_layer")


def test_cv_alpha_choice_uses_the_same_oof_folds_so_r2_is_selection_optimistic_and_descriptive():
    """ridge の alpha は、同じ out-of-fold R² の最大で層ごとに選ぶ(入れ子の CV ではない)。

    したがって報告する R² は、alpha と層の選択に対して楽観的な値で、汎化性能の証拠ではない
    (層選択のための記述的な値)。選択は Discovery の中で完結し、Confirmation には触れない。
    """
    emo, x = _blocks_data()
    y = emo.astype(float)
    row = g3.cv_r2_by_layer(x, y, APPROVED_PROTOCOL)[0]
    assert row["r2"] == max(row["r2_by_alpha"].values())  # 最大の alpha の R² をそのまま報告する
    assert set(row["r2_by_alpha"]) == {"1.0", "10.0", "100.0", "1000.0", "10000.0"}


# ====================================================================== 承認済みの設定(2026-11-17)
def test_config_fixes_the_approved_discovery_settings_and_the_environment():
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]
    up = c["upstream"]
    assert up["split_seed"] == 20261117 and up["control_seed"] == 1117
    assert up["selection_protocol"] == APPROVED_PROTOCOL
    # 結果に依存する値(p 値の設計、RQ2 の 15 件、recalibration の基準)は、今回は null のまま。
    # 該当する結果は「未評価」と記録し、事後的に基準を追加しない
    for key in (
        "p_exploratory_design",
        "rq2_causal_pair_ids_file",
        "recalibration_reference_natural_shift",
    ):
        assert up[key] is None, key
    assert up["discovery_run"] == "results/rebuttal/g3_independent_gate/g3_disc_prod_001"
    assert up["g2_verdict_path"].endswith("g2_qwen_prod_001/g2_verdict.json")
    assert c["experiment"]["environment_pin"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    # 新しい seed は、過去の分割(RQ1、RQ3)の seed 42 と異なる
    assert up["split_seed"] != 42 and c["spec"]["data"]["prior_splits"]["rq1"]["seed"] == 42
    assert cfgmod.pending_keys(
        cfgmod.with_runtime(c, {"phase": "discovery"}), "dry_run", "discovery"
    ) == ["runtime.device"]


def test_discovery_preflight_is_ready_only_on_the_pinned_environment():
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "phase": "discovery"})
    env = {"SLURM_JOB_ID": "3"}
    good = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    bad = lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"}  # noqa: E731
    for kind in ("dry_run", "production"):
        assert g3.preflight_report(c, kind, "discovery", "r", env, env_probe=good)["ready"] is True
        rep = g3.preflight_report(c, kind, "discovery", "r", env, env_probe=bad)
        assert rep["ready"] is False and "environment_pin_mismatch" in rep["problems"][0]
    assert g3.preflight_report(c, "cpu_test", "discovery", None, None, env_probe=bad)["ready"]


def test_execute_refuses_a_wrong_environment_before_creating_any_output(tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "phase": "discovery", "run_kind": "dry_run"})
    args = g3.parse_args(
        [
            "--phase",
            "discovery",
            "--run-kind",
            "dry_run",
            "--run-id",
            "g3pinrefuse1",
            "--approval-ref",
            "ref",
            "--device",
            "cuda:0",
            "--output-root",
            str(tmp_path),
        ]
    )
    with pytest.raises(gates.GateError) as ei:
        g3.execute(
            c,
            args,
            engine=SyntheticEngine(),
            df=synthetic_frame(),
            u0_cfg=U0_CFG,
            env_probe=lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"},
        )
    assert ei.value.code == "environment_pin_mismatch" and list(tmp_path.iterdir()) == []


# ====================================================================== 分割の検証(2026-11-17)
# `g3_disc_dry_001` の split.json の SHA-256(新しい分割。seed 20261117)
DRY001_DISC_SHA = "49220f95175208c22e52737527afd66d1b0bb4f5a9c8919a2a57b96489479fbe"
DRY001_CONF_SHA = "1cceb06829deb35605fa42c6db8b1c5111f51c88a973bc5d49de57889bb4fde1"
# 過去の RQ3 分割(seed 42)の再構成。警告の修正の前後で変わらない(修正前の値を固定)
RQ3_DISC_SHA = "f292c07548739087888f1385a62a1139921f7f0f4d42239b23c7f6308821dd28"
RQ3_CONF_SHA = "18d0368cd1c096a2cad233baccab7b90a3d444708dd4d6b6f27365d4d1bec98e"


def _sha_lines(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def _real_pair_table():
    from affective_empathy_eval.data import load_v3_matched_pair_table

    return load_v3_matched_pair_table(str(DATASET))


@pytest.mark.skipif(not DATASET.exists(), reason="データセットがない")
def test_rq3_reconstruction_has_no_arrow_shuffle_warning_and_the_split_is_unchanged():
    import warnings

    df = _real_pair_table()
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # 警告が出れば失敗する
        disc, conf = g3.rq3_pair_split_ids(df, 0.5, 42)
    assert len(disc) == len(conf) == 96 and disc.isdisjoint(conf)
    assert _sha_lines(disc) == RQ3_DISC_SHA and _sha_lines(conf) == RQ3_CONF_SHA
    # list を shuffle する(RQ1 と同じ流儀)参照実装と一致する
    rng = np.random.RandomState(42)
    lst = list(df["pair_id"].unique())
    rng.shuffle(lst)
    assert {str(p) for p in lst[:96]} == disc


def test_rq3_reconstruction_does_not_mutate_or_depend_on_the_input_frame():
    df = pd.DataFrame({"pair_id": [f"P_x-d{i}-v1" for i in range(20)] * 2})
    before = df.copy()
    a = g3.rq3_pair_split_ids(df, 0.5, 7)
    b = g3.rq3_pair_split_ids(df, 0.5, 7)
    assert a == b and len(a[0]) == len(a[1]) == 10 and a[0].isdisjoint(a[1])
    pd.testing.assert_frame_equal(df, before)  # 入力は変更されない


@pytest.mark.skipif(not DATASET.exists(), reason="データセットがない")
def test_new_split_is_deterministic_disjoint_stratified_and_matches_the_dry_run_001_record():
    df = _real_pair_table()
    ids = [str(i) for i in df["pair_id"]]
    emo = dict(zip(ids, df["target_emotion"].astype(str), strict=True))
    seed = 20261117
    disc, conf = sp.split_pair_ids(ids, seed, (0.5, 0.5), emo)
    # dry-run `_001` の split.json と同じ分割(決定的)
    assert _sha_lines(disc) == DRY001_DISC_SHA and _sha_lines(conf) == DRY001_CONF_SHA
    assert len(disc) == len(conf) == 96
    assert len(set(disc)) == 96 and len(set(conf)) == 96 and not set(disc) & set(conf)
    assert set(disc) | set(conf) == set(ids) and len(ids) == 192
    for group in (disc, conf):
        counts = pd.Series([emo[i] for i in group]).value_counts()
        assert len(counts) == 8 and set(counts) == {12}  # 各感情 12 ペア
    # 入力の順序に依存しない
    rev = sp.split_pair_ids(list(reversed(ids)), seed, (0.5, 0.5), emo)
    rnd = sp.split_pair_ids(list(np.random.default_rng(3).permutation(ids)), seed, (0.5, 0.5), emo)
    assert rev == (disc, conf) and rnd == (disc, conf)
    # 別の seed では別の分割になる(seed が効いている)
    assert sp.split_pair_ids(ids, seed + 1, (0.5, 0.5), emo)[0] != disc
    # 重複する pair_id は拒否される
    with pytest.raises(sp.SplitError):
        sp.split_pair_ids([*ids, ids[0]], seed, (0.5, 0.5), emo)


# ====================================================================== 隠れ状態の有限性ガード
def _states(n=4, layers=5, dim=3):
    rng = np.random.default_rng(0)
    return {
        p: {c: rng.normal(size=(n, layers, dim)) for c in ("aff", "neu")}
        for p in ("prompt_end", "pre_V", "pre_A")
    }


def test_finite_check_passes_on_normal_values_and_does_not_change_them():
    st_arr = _states()
    before = {p: {c: a.copy() for c, a in d.items()} for p, d in st_arr.items()}
    ids = [f"P{i}" for i in range(4)]
    diag = g3.check_hidden_finite(st_arr, ids, np.ones(4), np.zeros(4))
    assert diag["ok"] is True and diag["n_nan"] == 0 and diag["n_inf"] == 0
    assert diag["n_values"] == 3 * 2 * 4 * 5 * 3 + 8  # 全位置 × aff/neu × ペア × 層 × 次元 + y
    assert len(diag["cells"]) == 6 and diag["locations"] == []
    for p, d in st_arr.items():  # 値は変更しない(補完も除外もしない)
        for c, a in d.items():
            assert np.array_equal(a, before[p][c])


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_finite_check_reports_position_and_count_of_nan_and_inf(bad):
    st_arr = _states()
    st_arr["pre_V"]["neu"][2, 3, 1] = bad
    st_arr["pre_V"]["neu"][2, 3, 2] = bad  # 同じ (ペア, 層) に 2 件
    st_arr["prompt_end"]["aff"][0, 0, 0] = bad
    ids = [f"P{i}" for i in range(4)]
    diag = g3.check_hidden_finite(st_arr, ids)
    assert diag["ok"] is False
    assert (diag["n_nan"], diag["n_inf"]) == ((3, 0) if np.isnan(bad) else (0, 3))
    assert diag["cells"]["pre_V:neu"]["n_nan" if np.isnan(bad) else "n_inf"] == 2
    locs = {(x["position"], x["condition"], x["pair_id"], x["layer"]): x for x in diag["locations"]}
    assert locs[("pre_V", "neu", "P2", 3)]["n_nonfinite"] == 2
    assert locs[("prompt_end", "aff", "P0", 0)]["n_nonfinite"] == 1
    assert len(locs) == 2  # 他の位置・条件には異常がない
    assert diag["cells"]["pre_A:aff"]["n_nan"] == 0


def test_finite_check_covers_reader_targets_and_truncates_locations():
    ids = [f"P{i}" for i in range(4)]
    diag = g3.check_hidden_finite(_states(), ids, np.array([1.0, np.nan, 3.0, 4.0]), np.ones(4))
    assert diag["ok"] is False and diag["reader_targets"]["reader_v"]["n_nan"] == 1
    assert diag["locations"][0]["position"] == "reader_prediction"
    st_arr = _states(n=4, layers=5, dim=3)
    st_arr["prompt_end"]["aff"][:] = np.nan  # 全部が異常: 件数は全数、位置は最大 max_locations 件
    diag = g3.check_hidden_finite(st_arr, ids, max_locations=7)
    assert diag["n_nan"] == 4 * 5 * 3 and len(diag["locations"]) == 7
    assert diag["locations_truncated"] is True


class _NanEngine(SyntheticEngine):
    """特定の文の特定の層・位置で、隠れ状態が非有限値になる合成エンジン。"""

    def __init__(self, bad_value, **kw):
        super().__init__(**kw)
        self.bad_value = bad_value

    def capture_all_layers(self, prep):
        h = super().capture_all_layers(prep)
        if prep.stage == "pre_A" and prep.text.startswith("NEUT"):
            h = h.copy()
            h[2, 1] = self.bad_value
        return h


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_discovery_stops_before_layer_selection_when_a_hidden_state_is_not_finite(
    cfg, tmp_path, monkeypatch, bad
):
    def must_not_run(*a, **k):
        raise AssertionError("層選択に進んではいけない")

    monkeypatch.setattr(g3, "run_selection", must_not_run)
    with pytest.raises(g3.NonFiniteHiddenStateError) as ei:
        g3.execute(
            cfg,
            _args("discovery", "cpu_test", tmp_path, "g3nonfinite1"),
            engine=_NanEngine(bad, layer=0),
            df=synthetic_frame(60),
            u0_cfg=U0_CFG,
        )
    assert "non_finite_hidden_state" in str(ei.value)
    out = tmp_path / "g3_independent_gate" / "g3nonfinite1"
    diag = json.loads((out / "hidden_finite_check.json").read_text())
    assert diag["ok"] is False and diag["locations"]
    assert all(x["position"] == "pre_A" and x["layer"] == 2 for x in diag["locations"])
    assert not (out / "selected_config.json").exists()  # 選択の成果物はできない
    m = json.loads((out / "manifest.json").read_text())
    assert m["status"] == "failed" and m["execution_status"] == "failed"
    assert "NonFiniteHiddenStateError" in m["error"]
    assert m["scientific_verdict"] == "not_applicable"  # 実行の失敗。科学的判定は行わない


def test_discovery_with_finite_values_records_the_check_and_proceeds(cfg, tmp_path):
    out = _discovery(cfg, tmp_path, run_id="g3finiteok1")
    diag = json.loads((out / "hidden_finite_check.json").read_text())
    assert diag["ok"] is True and diag["n_nan"] == diag["n_inf"] == 0
    assert (out / "selected_config.json").exists()
    m = json.loads((out / "manifest.json").read_text())
    assert "hidden_finite_check.json" in m["outputs_sha256"]


# ============================================================ Confirmation の数値規約(2026-11-17)
G2_VERDICT = ROOT / "results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json"
DISCOVERY_SPEC_SHA = "25b4959e532f5899c7d6d62a87509eabe45e6f171aca3ac1d3fb3a817f259ed7"


def _real_cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g3.yaml")[0]


def test_numerics_apply_to_confirmation_only_and_the_spec_hash_change_is_numerics_only():
    c = _real_cfg()
    assert c["spec"]["numerics"] == {"capture_mode": "batch_aligned", "pad_to": 320}
    um_ = g3.um
    assert g3.numerics_for_phase(c["spec"], "confirmation") == um_.Numerics("batch_aligned", 320)
    assert g3.numerics_for_phase(c["spec"], "discovery") == um_.Numerics()  # Discovery は従来のまま
    before = copy.deepcopy(c)
    del before["spec"]["numerics"]
    # numerics の追加前の spec_ref は、Discovery の run が記録した値と一致する(変更は numerics だけ)
    assert cfgmod.spec_sha256(before) == DISCOVERY_SPEC_SHA
    assert cfgmod.spec_sha256(c) != DISCOVERY_SPEC_SHA


def test_g2_additional_approval_is_recorded_from_the_real_verdict_file_and_matches_the_run():
    c = _real_cfg()
    ap = c["upstream"]["g2_additional_approval"]
    assert ap["ref"] == "g3-confirmation-after-g2-inconclusive-20261117"
    assert ap["constraints_acknowledged"] is True and ap["g2_verdict"] == "inconclusive"
    assert ap["g3_run_id"] == "g3_conf_prod_001" and ap["source_g2_run_id"] == "g2_qwen_prod_001"
    rec.validate_g2_additional_approval(ap)
    text = " ".join(ap["acknowledged_constraints"])
    for needle in ("NO_GO", "独立性の限界", "既存データ", "legacy_single", "batch_aligned"):
        assert needle in text or needle.replace("既存データ", "過去の分析") in text, needle
    if not G2_VERDICT.exists():
        pytest.skip("G2 の g2_verdict.json がない")
    assert ap["g2_verdict_sha256"] == hashlib.sha256(G2_VERDICT.read_bytes()).hexdigest()
    done = gates.check_g3_production(
        g3_run_id="g3_conf_prod_001",
        verdict_path=G2_VERDICT,
        approval=ap,
        upstream_runs=[{"run_id": "g2_qwen_prod_001"}],
    )
    assert (
        done["g2_verdict"] == "inconclusive"
        and done["g2_verdict_sha256"] == ap["g2_verdict_sha256"]
    )
    with pytest.raises(gates.GateError) as ei:  # 別の run_id には使えない
        gates.check_g3_production(
            g3_run_id="g3_conf_prod_002",
            verdict_path=G2_VERDICT,
            approval=ap,
            upstream_runs=[{"run_id": "g2_qwen_prod_001"}],
        )
    assert ei.value.code == "g2_additional_approval_mismatch"


def _noisy_engines():
    spec = _real_cfg()["spec"]
    aligned = SyntheticEngine(
        layer=0, single_capture_noise=0.05, numerics=g3.um.Numerics.from_spec(spec)
    )
    legacy = SyntheticEngine(layer=0, single_capture_noise=0.05)
    return aligned, legacy


def _id_inputs():
    spec = _real_cfg()["spec"]
    rows = [g3.PairRow(f"P{i}", "grief", f"CLIN {i}", f"NEUT {i}") for i in range(3)]
    sites = {
        "prompt_end:V": {"layer": 3},
        "prompt_end:A": {"layer": 3},
        "pre_V:V": {"layer": 3},
        "pre_A:A": {"layer": 3},
    }
    return rows, spec["cells"], sites


def test_identity_check_passes_with_batch_aligned_on_all_three_positions_and_fails_with_legacy():
    aligned, legacy = _noisy_engines()
    rows, cells, sites = _id_inputs()
    ok = g3.identity_check(aligned, rows, cells, sites)
    assert ok["passed"] is True and ok["max_abs_diff"] == {"V": 0.0, "A": 0.0}
    assert ok["positions"] == ["pre_A", "pre_V", "prompt_end"]  # 3 位置すべて
    assert ok["by_position"]["pre_A"]["basis"] == "template_row"  # pre_A はテンプレートの行で判定
    assert ok["by_position"]["prompt_end"]["basis"] == "all_candidates"
    assert ok["n_checks"] == 3 * 2 * 3  # 3 ペア × (3 位置 × aff/neu。prompt_end の V・A は同じ検査)
    bad = g3.identity_check(legacy, rows, cells, sites)
    assert (
        bad["passed"] is False and bad["max_abs_diff"]["V"] > 0.0
    )  # 従来の単独 capture は一致しない


def test_dry_run_records_the_identity_check_numerics_and_engine_info(
    cfg, disc_run, tmp_path, monkeypatch
):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    out_d, _ = disc_run
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE-GPU", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "5", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "phase": "confirmation"})
    out = g3.execute(
        c,
        _args("confirmation", "dry_run", tmp_path, "g3dryid01", approval_ref="r"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    idc = chk["identity_check"]
    assert (
        idc["passed"] is True
        and idc["n_pairs"] == 4
        and idc["positions"]
        == [
            "pre_A",
            "pre_V",
            "prompt_end",
        ]
    )
    assert chk["production_blocked_by_identity_check"] is False
    assert chk["numerics"]["capture_mode"] == "batch_aligned" and chk["numerics"]["pad_to"] == 320
    nd = json.loads((out / "numerics.json").read_text())
    assert nd["mixed_numerics"] is True  # Discovery(従来)と Confirmation(整合)の相違を記録
    assert nd["discovery_run"]["numerics"] == {"capture_mode": "legacy_single", "pad_to": None}
    # このテストの Discovery は numerics 入りの config で作ったので同じハッシュ。実際の Discovery
    # (g3_disc_prod_001)は numerics なしで、ハッシュが変わることは別のテストで固定している
    sh = nd["spec_sha256"]
    assert sh["changed_by_spec_numerics"] == (sh["discovery_run"] != sh["confirmation"])
    assert sh["confirmation"] == cfgmod.spec_sha256(c)
    assert (out / "identity_check.json").exists() and (out / "engine_info.json").exists()
    m = json.loads((out / "manifest.json").read_text())
    assert {"numerics.json", "identity_check.json", "engine_info.json"} <= set(m["outputs_sha256"])


class _BrokenIdentityEngine(SyntheticEngine):
    """自己活性の置換が clean と一致しない(数値規約が成立しない)合成エンジン。"""

    def capture_for_patch(self, prep, layer=None):
        return super().capture_for_patch(prep, layer) + 1e-6


def test_production_stops_before_evaluation_when_the_identity_check_fails(
    cfg, disc_run, tmp_path, monkeypatch
):
    out_d, _ = disc_run
    vp, sha = _g2_run(tmp_path)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.g2_additional_approval", _approval(sha, g3_run_id="g3prodid01"))
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE-GPU", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "999", "partition": "test", "node": "n0"}
        return env

    def must_not_run(*a, **k):
        raise AssertionError("評価に進んではいけない")

    monkeypatch.setattr(runs, "build_environment", fake_env)
    monkeypatch.setattr(g3, "collect_confirmation", must_not_run)
    monkeypatch.setenv("SLURM_JOB_ID", "999")
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "batch_size": 81, "phase": "confirmation"})
    spec = c["spec"]
    engine = _BrokenIdentityEngine(layer=0, numerics=g3.um.Numerics.from_spec(spec))
    args = _args("confirmation", "production", tmp_path, "g3prodid01", approval_ref="msg-1")
    with pytest.raises(g3.IdentityCheckError) as ei:
        g3.execute(
            c,
            args,
            engine=engine,
            df=synthetic_frame(60),
            u0_cfg=U0_CFG,
            discovery_dir=out_d,
            g2_verdict_path=vp,
        )
    assert "identity_check_failed" in str(ei.value)
    out = tmp_path / "g3_independent_gate" / "g3prodid01"
    idc = json.loads((out / "identity_check.json").read_text())
    assert idc["passed"] is False and idc["n_pairs"] == 2  # production は先頭の 2 ペア
    m = json.loads((out / "manifest.json").read_text())
    assert m["status"] == "failed" and "IdentityCheckError" in m["error"]
    assert not (out / "summary.json").exists() and not (out / "results_table.csv").exists()


def test_numerics_mismatch_is_refused_for_both_phases(cfg, disc_run, tmp_path):
    out_d, _ = disc_run
    # Confirmation: 従来の規約のエンジンは拒否(spec.numerics は batch_aligned)
    with pytest.raises(RuntimeError, match="numerics_mismatch"):
        g3.execute(
            cfg,
            _args("confirmation", "cpu_test", tmp_path, "g3mismatch1"),
            engine=SyntheticEngine(layer=0),
            df=synthetic_frame(60),
            u0_cfg=U0_CFG,
            discovery_dir=out_d,
        )
    # Discovery: 整合の規約のエンジンは拒否(Discovery は従来の規約で固定。再計算しない)
    with pytest.raises(RuntimeError, match="numerics_mismatch"):
        g3.execute(
            cfg,
            _args("discovery", "cpu_test", tmp_path, "g3mismatch2"),
            engine=_conf_engine(),
            df=synthetic_frame(60),
            u0_cfg=U0_CFG,
        )


def test_confirmation_summary_records_numerics_and_identity_is_skipped_in_cpu_test(conf_run):
    out, _ = conf_run
    s = json.loads((out / "summary.json").read_text())
    assert s["numerics"]["mixed_numerics"] is True
    assert s["numerics"]["confirmation"]["capture_mode"] == "batch_aligned"
    assert (
        s["identity_check"] is None
    )  # cpu_test では検査しない(identity_check_n_pairs は dry_run/production)


# ========================================================= pre_A の記述的な対照(2026-11-17)
class _StructuralPreAEngine(SyntheticEngine):
    """pre_A の置換が、テンプレート以外の候補に構造的な差を作る合成エンジン(実モデルの模型)。"""

    def expected(self, prep, *, layer=None, patch=None, inject=None, tag=None):
        res = super().expected(prep, layer=layer, patch=patch, inject=inject, tag=tag)
        if prep.stage == "pre_A" and patch is not None:
            off = np.linspace(0.0, 0.5, len(res.log_lik))
            off[g3.um.TEMPLATE_CANDIDATE_INDEX] = 0.0  # テンプレートの行は一致する
            res = g3.um.ExpectedResult(
                ev=res.ev + 0.03, ea=res.ea + 0.02, log_lik=res.log_lik + off
            )
        return res


class _RecordingEngine(SyntheticEngine):
    """expected の呼び出し(条件、patch)を記録する。"""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.calls = []

    def expected(self, prep, *, layer=None, patch=None, inject=None, tag=None):
        self.calls.append(
            {
                "condition": (tag or {}).get("condition"),
                "stage": prep.stage,
                "patch": None if patch is None else np.array(patch, copy=True),
            }
        )
        return super().expected(prep, layer=layer, patch=patch, inject=inject, tag=tag)


def _cell_inputs(position, axis, layer=3, seed=0):
    spec = _real_cfg()["spec"]
    rng = np.random.default_rng(seed)
    d = rng.normal(size=12)
    arrays = {
        f"{position}__{axis}__d_v": d / np.linalg.norm(d),
        f"{position}__{axis}__d_a": rng.normal(size=12),
        f"{position}__{axis}__rand": rng.normal(size=(5, 12)),
        f"{position}__{axis}__perp": rng.normal(size=(5, 12)),
        f"{position}__{axis}__mu_neu": rng.normal(size=12),
    }
    site = {"layer": layer, "h_std_v": 1.0, "h_std_a": 1.0}
    return spec, {"position": position, "axis": axis}, site, arrays


def test_self_patch_control_is_computed_only_for_pre_a_with_the_unablated_activation():
    num = g3.um.Numerics.from_spec(_real_cfg()["spec"])
    pair = g3.PairRow("P0", "grief", "CLIN 0", "NEUT 0")
    for pos, axis in (("pre_A", "A"), ("prompt_end", "V"), ("pre_V", "V")):
        spec, cell, site, arrays = _cell_inputs(pos, axis)
        eng = _RecordingEngine(layer=3, numerics=num)
        log = g3.CallLog()
        s = g3.evaluate_cell_on_pair(eng, pair, cell, site, arrays, spec, log, {})
        conds = [c["condition"] for c in eng.calls]
        if pos == "pre_A":
            ctrl = s["self_patch_control"]
            assert conds.count("self_patch_control") == 1 and conds.index(
                "self_patch_control"
            ) > conds.index("ablate_subspace")  # 減衰量の計算の後
            prep_aff = eng.prepare(pair.aff_text, "self", "pre_A")
            h_aff = eng.capture_for_patch(prep_aff, layer=3)
            call = next(c for c in eng.calls if c["condition"] == "self_patch_control")
            np.testing.assert_array_equal(call["patch"], h_aff)  # 除去なしの、そのままの活性
            abl = next(c for c in eng.calls if c["condition"] == "ablate_subspace")
            assert not np.array_equal(abl["patch"], h_aff)  # 除去ありの置換とは別
            assert set(ctrl) >= {
                "shift_ev",
                "shift_ea",
                "max_abs_loglik_diff_all_candidates",
                "template_row_abs_loglik_diff",
                "natural_shift",
                "ablation_residual_shift",
            }
        else:
            assert s["self_patch_control"] is None and "self_patch_control" not in conds


def test_self_patch_control_does_not_change_the_attenuation_or_other_indicators():
    """減衰量は、除去ありの置換だけから決まる。対照の値は、減衰量・自然差・傾きに使われない。"""
    num = g3.um.Numerics.from_spec(_real_cfg()["spec"])
    pair = g3.PairRow("P0", "grief", "CLIN 0", "NEUT 0")
    spec, cell, site, arrays = _cell_inputs("pre_A", "A")
    # 構造的な差が大きい合成エンジンでも、減衰量・自然差は、対照のない場合の式と一致する
    eng = _StructuralPreAEngine(layer=3, numerics=num)
    log = g3.CallLog()
    s = g3.evaluate_cell_on_pair(eng, pair, cell, site, arrays, spec, log, {})
    rows = {r["condition"]: r for r in log.rows if r["pair_id"] == "P0" and r["axis"] != "both"}
    both = {r["condition"]: r for r in log.rows if r["axis"] == "both"}
    clean_aff, clean_neu = both["clean_aff"]["ea"], both["clean_neu"]["ea"]
    abl = rows["ablate_subspace"]["ea"]
    natural = abs(clean_aff - clean_neu)
    min_nat = spec["legacy_gate"]["attenuation_min_natural_shift"]
    expected = (natural - abs(abl - clean_neu)) / natural if natural > min_nat else None
    assert s["natural_shift"] == pytest.approx(natural)
    assert (s["attenuation_ratio"] is None) == (expected is None)
    if expected is not None:
        assert s["attenuation_ratio"] == pytest.approx(expected)
    ctrl = s["self_patch_control"]
    assert ctrl["shift_ea"] == pytest.approx(0.02) and ctrl["shift_ev"] == pytest.approx(0.03)
    # 対照の呼び出しは、条件別の 1 回だけ追加される(prompt_end の同じ軸より 1 回多い)
    n_pre_a = len(log.rows)
    eng2 = _RecordingEngine(layer=3, numerics=num)
    log2 = g3.CallLog()
    sp_, c2, st2, ar2 = _cell_inputs("prompt_end", "A")
    g3.evaluate_cell_on_pair(eng2, pair, c2, st2, ar2, sp_, log2, {})
    assert n_pre_a - len(log2.rows) == 1 + 0  # 対照の 1 回(topic の分は prompt_end が持つ)


def test_summary_of_the_control_records_structural_differences_without_thresholds():
    num = g3.um.Numerics.from_spec(_real_cfg()["spec"])
    spec = _real_cfg()["spec"]
    eng = _StructuralPreAEngine(layer=3, numerics=num)
    rows = [g3.PairRow(f"P{i}", "grief", f"CLIN {i}", f"NEUT {i}") for i in range(4)]
    sites = {
        "prompt_end:V": {"layer": 3, "h_std_v": 1.0, "h_std_a": 1.0},
        "prompt_end:A": {"layer": 3, "h_std_v": 1.0, "h_std_a": 1.0},
        "pre_V:V": {"layer": 3, "h_std_v": 1.0, "h_std_a": 1.0},
        "pre_A:A": {"layer": 3, "h_std_v": 1.0, "h_std_a": 1.0},
    }
    arrays = {}
    for pos, ax in (("prompt_end", "V"), ("prompt_end", "A"), ("pre_V", "V"), ("pre_A", "A")):
        arrays.update(_cell_inputs(pos, ax)[3])
    samples = g3.collect_confirmation(eng, rows, spec["cells"], sites, arrays, spec, g3.CallLog())
    summ = g3.summarize_self_patch_control(samples)
    assert set(summ) == {"pre_A:A"}  # 対象は pre_A × A だけ
    c = summ["pre_A:A"]
    assert c["n_pairs"] == 4
    assert c["template_row_identity_passed"] is True  # テンプレート行は一致する
    assert c["all_candidates_identity_passed"] is False  # 全候補は一致しない(構造的な差)
    assert c["max_abs_loglik_diff_all_candidates"] == pytest.approx(0.5)
    assert c["abs_shift_A"]["max"] == pytest.approx(0.02) and c["abs_shift_V"][
        "max"
    ] == pytest.approx(0.03)
    assert "全候補での恒等性を意味しない" in c["note"]
    assert not any("threshold" in k or "pass_flag" in k for k in c)  # 新しい閾値・判定を作らない
    # 結果は文字列・数値の記述だけで、確認的な語を含まない
    rec.assert_no_reserved(summ)


def test_identity_check_reports_scope_and_does_not_call_a_template_row_pass_an_all_candidate_pass():
    num = g3.um.Numerics.from_spec(_real_cfg()["spec"])
    eng = _StructuralPreAEngine(layer=3, numerics=num)
    rows, cells, sites = _id_inputs()
    rep = g3.identity_check(eng, rows, cells, sites)
    assert rep["passed"] is True  # 判定対象(prompt_end・pre_V は全候補、pre_A はテンプレート行)は 0
    assert rep["passed_scope"] == {
        "pre_A": "template_row_only",
        "pre_V": "all_candidates",
        "prompt_end": "all_candidates",
    }
    assert rep["all_candidates_identity_passed"] == {
        "pre_A": False,  # テンプレート行の合格を、全候補の合格と表現しない
        "pre_V": True,
        "prompt_end": True,
    }
    assert "全候補での恒等性ではない" in rep["note"]
    assert rep["by_position"]["pre_A"]["max_info_all_candidates"] > 0.0


def test_pre_a_necessity_is_labelled_unverified_in_summary_dry_run_check_and_constraints(
    cfg, disc_run, tmp_path, monkeypatch
):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    out_d, _ = disc_run
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE-GPU", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "5", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0", "phase": "confirmation"})
    num = g3.um.Numerics.from_spec(c["spec"])
    out = g3.execute(
        c,
        _args("confirmation", "dry_run", tmp_path, "g3dryctl01", approval_ref="r"),
        engine=_StructuralPreAEngine(layer=0, numerics=num),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    st = chk["necessity_scientific_status"]["pre_A:A"]
    assert st["status"] == "unverified_structural_confound"
    assert st["template_row_pass_is_not_all_candidates_pass"] is True
    ctl = chk["pre_A_self_patch_control"]["pre_A:A"]
    assert ctl["n_pairs"] == 4 and ctl["all_candidates_identity_passed"] is False
    # (合成エンジンは clean が層に依存するため、ここではテンプレート行の一致を検査しない。
    #  実モデルでは clean は層に依存しない。テンプレート行の一致は上の集計のテストで検査する)
    assert "template_row_identity_passed" in ctl
    assert chk["identity_check"]["passed"] is True  # 判定の範囲はテンプレート行
    assert chk["identity_check"]["passed_scope"]["pre_A"] == "template_row_only"
    # 解釈上の制約に、未検証の記述が入っている
    text = "\n".join(g3.INTERPRETATION_CONSTRAINTS)
    assert "pre_A × A の必要性" in text and "科学的には未検証" in text
    assert "全候補での恒等性の合格と解釈しない" in text
    g3.validate_constraints({"interpretation_constraints": g3.INTERPRETATION_CONSTRAINTS})


def test_confirmation_with_the_control_leaves_discovery_files_and_selection_untouched(
    cfg, disc_run, tmp_path
):
    out_d, _ = disc_run

    def digest():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out_d.iterdir())}

    before = digest()
    out = g3.execute(
        cfg,
        _args("confirmation", "cpu_test", tmp_path, "g3untouch01"),
        engine=_conf_engine(),
        df=synthetic_frame(60),
        u0_cfg=U0_CFG,
        discovery_dir=out_d,
    )
    assert digest() == before  # Discovery の選択・分割・seed・層・alpha は変わらない
    s = json.loads((out / "summary.json").read_text())
    assert s["necessity_scientific_status"]["pre_A:A"]["status"] == "unverified_structural_confound"
    assert s["pre_A_self_patch_control"]["pre_A:A"]["n_pairs"] == 30
    m = json.loads((out / "manifest.json").read_text())
    assert m["protection"]["unchanged"] is True and m["scientific_verdict"] == "inconclusive"
    sel = json.loads((out_d / "selected_config.json").read_text())
    assert sel["split_seed"] == 11 and sel["selection_protocol"] == PROTOCOL  # 固定したまま
