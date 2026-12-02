"""G5(E4 の再設計)のテスト。GPU もモデルも使わず、合成の Engine とキャッシュで論理を検証する。"""

import copy
import hashlib
import json

import g5_e4_redesign as g5
import numpy as np
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_gates as gates
import u0_records as rec
import u0_runs as runs
from u0_synthetic import SyntheticEngine

ROOT = fx.ROOT
U0_CFG = {
    "protection": {"roots": ["no_such_root_for_tests"], "excluded": [], "small_file_suffixes": []},
    "run_id": {"pattern": r"^[a-z0-9][a-z0-9_-]{2,63}$"},
    "stats": {"permutation": {"min_b_perm": 100000}},
}
FIT = {
    "method": "pca_procrustes",
    "pca": {"k": 6, "basis_from": "both"},
    "outside_subspace": "keep",
    "stability": {
        "n_splits": 6,
        "seed": 3,
        "max_rotation_angle_deg": 20.0,
        "max_scale_relative_range": 0.2,
        "max_heldout_residual": 0.2,
    },
}


@pytest.fixture(scope="module")
def cfg():
    c = cfgmod.load_config(ROOT / "configs" / "rebuttal_g5.yaml")[0]
    # この fixture は、環境(ホスト・GPU)と、固定済みの upstream の値(実データ向けの k=32 など)に
    # 依らない論理の検証用(合成の世界は Discovery が 20 ペアで、k=32 は使えない)。
    # 固定した値の検証は、実 config を読む専用のテスト(test_config_fixes_.. など)で行う
    c["experiment"].pop("environment_pin", None)
    for key in ("fit_config", "random_donor_spec", "p_exploratory_design", "identity_tolerance"):
        c["upstream"][key] = None
    return c


def _eng(**kw):
    """合成エンジン。数値規約は、config の spec.numerics(batch_aligned)に合わせる。"""
    spec = cfgmod.load_config(ROOT / "configs" / "rebuttal_g5.yaml")[0]["spec"]
    return SyntheticEngine(layer=1, numerics=g5.um.Numerics.from_spec(spec), **kw)


def _args(run_kind, tmp_path, run_id, approval_ref=None):
    argv = ["--run-kind", run_kind, "--run-id", run_id, "--output-root", str(tmp_path)]
    if approval_ref:
        argv += ["--approval-ref", approval_ref]
    return g5.parse_args(argv)


def _affine_world(n=24, d=10, seed=0, noise=0.0):
    """X_S = s0 (X_R − μ_R) Q0 + μ_S の厳密なアフィン関係(整列・補正で復元できる世界)。"""
    r = np.random.default_rng(seed)
    x_r = r.normal(size=(n, d)) * r.uniform(0.5, 2.0, size=d) + r.normal(size=d) * 3
    q0, _ = np.linalg.qr(r.normal(size=(d, d)))
    mu_s = r.normal(size=d) * 4
    s0 = 1.7
    x_s = s0 * (x_r - x_r.mean(0)) @ q0 + mu_s + noise * r.normal(size=(n, d))
    return x_r, x_s, q0, s0, mu_s


def _fit_cfg(k, **over):
    fc = copy.deepcopy(FIT)
    fc["pca"]["k"] = k
    fc.update(over)
    return fc


# ---------------------------------------------------------------- fit_config の検査(BR2.5、BR2.8)
@pytest.mark.parametrize(
    "bad,match",
    [
        (None, "未確定"),
        ("pending", "未確定"),
        ({**FIT, "method": "full_procrustes"}, "method"),
        ({**FIT, "pca": {"k": 24, "basis_from": "both"}}, "一意に決まらない"),
        ({**FIT, "pca": {"k": 30, "basis_from": "both"}}, "一意に決まらない"),
        ({**FIT, "pca": {"k": 0, "basis_from": "both"}}, "整数"),
        ({**FIT, "pca": {"k": 6, "basis_from": "neither"}}, "basis_from"),
        ({**FIT, "outside_subspace": "maybe"}, "outside_subspace"),
        ({**FIT, "stability": {**FIT["stability"], "max_heldout_residual": None}}, "stability"),
        ({**FIT, "stability": {**FIT["stability"], "n_splits": 1}}, "n_splits"),
    ],
)
def test_fit_config_is_validated_and_full_dimension_fit_is_refused(bad, match):
    with pytest.raises(g5.FitConfigError, match=match):
        g5.validate_fit_config(bad, n_fit=24)


def test_effective_rank_shortage_is_refused():
    x_r, x_s, *_ = _affine_world(n=24, d=10)
    with pytest.raises(g5.FitConfigError, match="有効ランク"):
        g5.pca_basis(x_r, x_s, k=12, basis_from="both")  # D = 10 < 12


# ---------------------------------------------------------------- (1) P と OP の数式
def test_procrustes_recovers_a_known_rotation_and_scale():
    r = np.random.default_rng(1)
    z = r.normal(size=(30, 5))
    q0, _ = np.linalg.qr(r.normal(size=(5, 5)))
    q, s = g5._procrustes(z, 2.5 * z @ q0)
    assert np.allclose(q, q0, atol=1e-8) and s == pytest.approx(2.5)
    assert np.allclose(q @ q.T, np.eye(5), atol=1e-10)


def test_op_recovers_the_affine_map_exactly_while_r_o_p_do_not():
    x_r, x_s, q0, s0, mu_s = _affine_world(n=24, d=10)
    t = g5.fit_transforms(x_r, x_s, _fit_cfg(10))  # k = D = 10 < 24。基底は全次元(回転)
    h = x_r[:5]
    target = x_s[:5]
    err = {
        c: np.abs(np.array([g5.apply_transform(c, row, t) for row in h]) - target).max()
        for c in g5.CONDITIONS
    }
    assert (
        err["R"] > 1.0 and err["O"] > 0.5 and err["P"] > 0.5
    )  # 補正・整列のどれかが欠けると外れる
    out = np.array([g5.apply_transform("OP", row, t) for row in h])
    assert np.allclose(out, target, atol=1e-6)  # OP だけが、平均の差と回転・スケールを復元する


def test_p_and_op_differ_only_by_centering_in_definition_but_not_necessarily_in_q_and_s():
    x_r, x_s, *_ = _affine_world(n=24, d=10, seed=2)
    t = g5.fit_transforms(x_r, x_s, _fit_cfg(8))
    d = t["diagnostics"]
    assert d["q_vs_qc_rotation_angles_deg"]["max"] >= 0.0 and d["s"] > 0 and d["s_c"] > 0
    assert d["n_fit"] == 24 and d["effective_rank"] >= 8 and "回転" in d["note"]
    # P は平均を差し引かず、復元もしない。OP は μ_R を引き μ_S を戻す
    h = x_r[0]
    p_out = g5.apply_transform("P", h, t)
    op_out = g5.apply_transform("OP", h, t)
    assert not np.allclose(p_out, op_out)
    t_zero_mean = dict(t, mu_r=np.zeros_like(t["mu_r"]), mu_s=np.zeros_like(t["mu_s"]))
    assert np.allclose(g5.apply_transform("O", h, t_zero_mean), h)  # 平均が 0 なら O は何もしない


def test_outside_subspace_keep_versus_discard():
    x_r, x_s, *_ = _affine_world(n=24, d=10, seed=3)
    keep = g5.fit_transforms(x_r, x_s, _fit_cfg(4, outside_subspace="keep"))
    drop = g5.fit_transforms(x_r, x_s, _fit_cfg(4, outside_subspace="discard"))
    h = x_r[1]
    for c in ("P", "OP"):
        k_out, d_out = g5.apply_transform(c, h, keep), g5.apply_transform(c, h, drop)
        assert not np.allclose(k_out, d_out)
        # discard は部分空間の中にだけ値を持つ(O の μ_S は OP の復元として含まれる)
        base = keep["mu_s"] if c == "OP" else 0.0
        assert np.allclose(
            (d_out - base) - ((d_out - base) @ drop["u"]) @ drop["u"].T, 0.0, atol=1e-8
        )
    assert np.allclose(g5.apply_transform("R", h, keep), h)
    with pytest.raises(ValueError):
        g5.apply_transform("X", h, keep)


def test_rotation_angles_of_known_rotations():
    assert np.allclose(g5.rotation_angles_deg(np.eye(4), np.eye(4)), 0.0)
    th = np.radians(30)
    rot = np.eye(4)
    rot[:2, :2] = [[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]
    ang = g5.rotation_angles_deg(np.eye(4), rot)
    assert ang.max() == pytest.approx(30.0, abs=1e-6) and sorted(ang)[0] == pytest.approx(
        0.0, abs=1e-6
    )


# ---------------------------------------------------------------- (1b) 安定性
def test_stability_passes_for_a_clean_map_and_fails_for_a_noisy_one_with_fixed_criteria():
    x_r, x_s, *_ = _affine_world(n=40, d=10, seed=4, noise=0.0)
    t = g5.fit_transforms(x_r, x_s, _fit_cfg(10))
    ok = g5.stability_check(x_r, x_s, t)
    assert ok["by_condition"]["OP"]["stable"] is True and ok["n_splits"] == 6
    rng = np.random.default_rng(0)
    x_s_noisy = rng.normal(size=x_s.shape) * 5  # Reader と Self の関係が学習できない世界
    tn = g5.fit_transforms(x_r, x_s_noisy, _fit_cfg(10))
    bad = g5.stability_check(x_r, x_s_noisy, tn)
    assert (
        bad["by_condition"]["P"]["stable"] is False or bad["by_condition"]["OP"]["stable"] is False
    )
    assert bad["criteria"]["max_rotation_angle_deg"] == 20.0  # 基準は fit_config の事前固定


def test_stability_is_reproducible_with_the_fixed_seed():
    x_r, x_s, *_ = _affine_world(n=40, d=10, seed=5, noise=0.2)
    t = g5.fit_transforms(x_r, x_s, _fit_cfg(6))
    assert g5.stability_check(x_r, x_s, t) == g5.stability_check(x_r, x_s, t)


# ---------------------------------------------------------------- (2)(3) 学習のデータとハッシュ
def test_learning_depends_only_on_discovery_neutral_arrays():
    x_r, x_s, *_ = _affine_world(n=24, d=10, seed=6)
    t1 = g5.fit_transforms(x_r, x_s, _fit_cfg(6))
    # Clinical や Confirmation の配列は fit_transforms に渡さない(シグネチャが Neutral の 2
    # 行列だけ)
    import inspect

    assert list(inspect.signature(g5.fit_transforms).parameters) == ["x_r", "x_s", "fc"]
    sha = hashlib.sha256(b"ids").hexdigest()
    a, b = (
        g5.transform_sha256(t1, sha),
        g5.transform_sha256(g5.fit_transforms(x_r, x_s, _fit_cfg(6)), sha),
    )
    assert a == b and len(a) == 64
    assert g5.transform_sha256(t1, hashlib.sha256(b"other").hexdigest()) != a
    t3 = g5.fit_transforms(x_r, x_s, _fit_cfg(5))
    assert g5.transform_sha256(t3, sha) != a
    x_s2 = x_s.copy()
    x_s2[0] += 0.5
    assert g5.transform_sha256(g5.fit_transforms(x_r, x_s2, _fit_cfg(6)), sha) != a


def test_random_donors_exclude_self_are_unique_and_reproducible():
    d1 = g5.random_donors(12, {"k": 5, "seed": 7})
    assert d1 == g5.random_donors(12, {"k": 5, "seed": 7}) and len(d1) == 12
    for i, ds in enumerate(d1):
        assert i not in ds and len(set(ds)) == 5
    assert g5.random_donors(12, {"k": 5, "seed": 8}) != d1
    with pytest.raises(ValueError):
        g5.random_donors(5, {"k": 5, "seed": 7})


# ---------------------------------------------------------------- 陽性対照の状態(BR3.4)
@pytest.mark.parametrize(
    "lo,hi,ev,status",
    [
        (0.1, 0.5, True, "detected"),
        (-0.2, 0.3, True, "not_detected"),
        (-0.6, -0.1, True, "reverse_direction_observed"),
        (0.1, 0.5, False, "not_evaluable"),
        (None, None, True, "not_evaluable"),
        (0.0, 0.4, True, "not_detected"),
    ],
)
def test_positive_control_status_depends_only_on_the_interval_position(lo, hi, ev, status):
    assert g5.pc_status(lo, hi, ev) == status


def test_not_evaluable_when_the_natural_difference_is_degenerate():
    assert g5._evaluable(np.array([1.0, -2.0])) is True
    assert g5._evaluable(np.zeros(4)) is False
    assert g5._evaluable(np.array([1.0, np.nan])) is False


def test_sensitivity_limited_is_attached_when_self_to_self_is_not_detected(cfg):
    stab = {"by_condition": {"P": {"stable": True}, "OP": {"stable": True}}}
    pcs = {
        "self_to_self_primary": {
            "V": {"status": "detected"},
            "A": {"status": "reverse_direction_observed"},
        }
    }
    v = g5.condition_verdicts({}, pcs, stab)
    assert v["R:V"]["interpretation_flag"] is None and v["R:V"]["display"] == "inconclusive"
    assert v["OP:A"]["interpretation_flag"] == "sensitivity_limited"
    assert v["OP:A"]["display"] == "exploratory_only" and v["OP:A"]["verdict"] == "inconclusive"
    unstable = {"by_condition": {"P": {"stable": False}, "OP": {"stable": True}}}
    v2 = g5.condition_verdicts(
        {},
        {"self_to_self_primary": {"V": {"status": "detected"}, "A": {"status": "detected"}}},
        unstable,
    )
    assert v2["P:V"]["display"] == "exploratory_only"
    assert "quality_gate_failed:transform_unstable" in v2["P:V"]["verdict_reasons"]
    assert v2["R:V"]["display"] == "inconclusive" and v2["OP:V"]["display"] == "inconclusive"
    assert all(x["verdict"] == "inconclusive" for x in {**v, **v2}.values())


# ---------------------------------------------------------------- 実行(cpu_test)
@pytest.fixture(scope="module")
def cpu_run(cfg, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g5")
    eng = _eng()
    out = g5.execute(
        cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"}),
        _args("cpu_test", tmp, "g5cpu001"),
        engine=eng,
        world=g5.synthetic_world(eng, 40),
        u0_cfg=U0_CFG,
    )
    return out


def test_cpu_test_end_to_end_writes_valid_artifacts(cpu_run):
    out = cpu_run
    for f in (
        "manifest.json",
        "manifest.start.json",
        "transforms.json",
        "transforms.npz",
        "results_table.csv",
        "summary.json",
        "records.csv",
        "run.log",
    ):
        assert (out / f).exists(), f
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["experiment_id"] == "g5" and m["scientific_verdict"] == "inconclusive"
    assert (
        m["transform_sha256"]
        == json.loads((out / "transforms.json").read_text())["transform_sha256"]
    )
    assert m["fit_pair_ids_sha256"] and m["random_donor_spec"]["k"] == 5
    assert runs.run_state(out) == "completed"
    tj = json.loads((out / "transforms.json").read_text())
    assert tj["fit_data"] == "discovery_neutral_only" and "fit_diagnostics" in tj
    assert set(tj["stability"]["by_condition"]) == {"P", "OP"}


def test_summary_is_descriptive_with_required_fields_and_no_confirmatory_values(cpu_run):
    s = json.loads((cpu_run / "summary.json").read_text())
    assert s["scientific_verdict"] == "inconclusive" and s["negative_result"] is False
    assert "method_unvalidated" in s["verdict_reasons"]
    pcs = s["positive_control_status"]
    assert set(pcs) >= {
        "self_to_self_primary",
        "reader_to_reader_auxiliary",
        "sign_convention",
        "note",
    }
    for name in ("self_to_self_primary", "reader_to_reader_auxiliary"):
        for ax in ("V", "A"):
            assert pcs[name][ax]["status"] in (
                "detected",
                "not_detected",
                "reverse_direction_observed",
                "not_evaluable",
            )
    assert pcs["sign_convention"]["primary"] == "own_natural_difference_sign"
    assert len(s["condition_verdicts"]) == 8
    assert all(v["verdict"] == "inconclusive" for v in s["condition_verdicts"].values())
    assert s["gates"]["statistical_criteria"] == "not_adopted"
    assert s["p_exploratory"] if "p_exploratory" in s else True
    rec.assert_no_reserved(s)
    g5.validate_constraints(s)
    assert s["statistics"]["conditions"].keys() == {"R", "O", "P", "OP"}
    assert s["holm_display"] is None  # U4-O2 が未確定の間は p 値(と Holm)を出さない
    assert (
        s["data_usage_record"]["n_discovery"] == 20
        and s["data_usage_record"]["n_confirmation"] == 20
    )


def test_self_to_self_is_detected_in_the_synthetic_world_and_matched_beats_random(cpu_run):
    s = json.loads((cpu_run / "summary.json").read_text())
    for ax in ("V", "A"):
        e = s["statistics"]["positive_controls"]["self_to_self_primary"][ax]
        # 合成世界では、自分の Clinical の活性の置換は自然差と一致する(β = 1)ので、random donor
        # との差は正
        assert e["stats"]["beta_matched"]["estimate"] == pytest.approx(1.0, abs=1e-9)
        d = e["stats"]["delta_beta"]
        assert d["estimate"] > 0
        # 状態は、区間の位置だけから決まる(下限 > 0 なら detected)
        want = g5.pc_status(d["ci_lower"], d["ci_upper"], True)
        assert s["positive_control_status"]["self_to_self_primary"][ax]["status"] == want


def test_identity_substitution_equals_clean_in_the_synthetic_world(cpu_run):
    recs = pd.read_csv(cpu_run / "records.csv")
    clean = recs[recs["condition"] == "clean_sn"].set_index("pair_id")
    ident = recs[recs["condition"] == "identity_self"].set_index("pair_id")
    assert np.allclose(clean.loc[ident.index, "ev"], ident["ev"], atol=1e-9)
    g = json.loads((cpu_run / "summary.json").read_text())["gates"]["execution_quality"]
    assert g["E-2"]["max_abs_diff"] < 1e-9 and g["E-2"]["passed"] is None  # τ 未確定の間は未判定
    assert g["E-5"]["passed"] is True


def test_results_table_follows_c6_and_has_null_pass_flags(cpu_run):
    t = pd.read_csv(cpu_run / "results_table.csv")
    assert list(t.columns) == g5.RESULT_COLUMNS
    assert t["criterion_pass"].isna().all() and (t["data_split"] == "confirmation").all()
    main = t[t["condition"].str.endswith(":delta_beta") & t["condition"].str.match(r"^(R|O|P|OP):")]
    assert len(main) == 8  # R、O、P、OP × V、A
    assert (main["comparison_family"] == "display_only").all()
    assert t[t["condition"].str.contains("beta_random")]["is_control"].all()


def test_cpu_test_run_is_reproducible(cfg, tmp_path):
    eng = _eng()
    c = cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"})
    outs = []
    for rid in ("g5repro_a", "g5repro_b"):
        outs.append(
            g5.execute(
                c,
                _args("cpu_test", tmp_path, rid),
                engine=eng,
                world=g5.synthetic_world(eng, 40),
                u0_cfg=U0_CFG,
            )
        )
    ta, tb = (pd.read_csv(o / "results_table.csv") for o in outs)
    ta["run_id"] = tb["run_id"] = "x"
    pd.testing.assert_frame_equal(ta, tb)
    sha = [json.loads((o / "transforms.json").read_text())["transform_sha256"] for o in outs]
    assert sha[0] == sha[1]


def test_exploratory_p_is_output_only_after_the_design_is_given(cfg, tmp_path):
    eng = _eng()
    c = cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"})
    cfgmod.set_path(c, "upstream.p_exploratory_design", {"b_perm": 100000, "seed": 5})
    out = g5.execute(
        c,
        _args("cpu_test", tmp_path, "g5p001"),
        engine=eng,
        world=g5.synthetic_world(eng, 40),
        u0_cfg=U0_CFG,
    )
    s = json.loads((out / "summary.json").read_text())
    p = s["statistics"]["conditions"]["OP"]["V"]["p_exploratory"]
    assert p["p_type"] == "exploratory" and p["B_perm"] == 100000 and len(p["notes"]) == 3
    assert s["holm_display"]["m"] == 8 and s["holm_display"]["correction_method"] == "holm_display"


# ---------------------------------------------------------------- キャッシュ(読み取り専用)
def test_real_v1_cache_has_layer_1_prompt_end_states_for_all_192_pairs(cfg):
    cache = g5.load_cache(cfg["spec"])
    for key in ("r_neu", "r_aff", "s_neu", "s_aff"):
        assert cache["arrays"][key].shape == (192, 1536)
    assert cache["meta"]["intervention_position"] == "prompt_end"
    assert cache["meta"]["candidate_schema"] == "vad_triplets_729"
    assert len(cache["npz_sha256"]) == 64


def test_real_v1_split_is_96_96_and_matches_the_cache_row_order(cfg):
    pairs = g5.load_v1_pairs(cfg["spec"])
    assert len(pairs) == 192
    assert (pairs["eval_split"] == "discovery").sum() == 96
    assert (pairs["eval_split"] == "confirmation").sum() == 96
    assert {"text_aff", "text_neu", "target_emotion_aff"} <= set(pairs.columns)


def test_cache_meta_mismatch_is_refused(cfg, tmp_path):
    spec = copy.deepcopy(cfg["spec"])
    cdir = tmp_path / "cache"
    cdir.mkdir()
    np.savez(
        cdir / "hidden_states_n192.npz",
        **{
            f"{k}_1": np.zeros((4, 3), dtype=np.float32)
            for k in ("r_neu", "r_aff", "s_neu", "s_aff")
        },
    )
    (cdir / "hidden_states_n192_meta.json").write_text(
        json.dumps({"intervention_position": "last_token", "candidate_schema": "vad_triplets_729"})
    )
    spec["data"]["cache_dir"] = "cache"
    with pytest.raises(RuntimeError, match="メタ"):
        g5.load_cache(spec, base=tmp_path)
    (cdir / "hidden_states_n192_meta.json").write_text(
        json.dumps({"intervention_position": "prompt_end", "candidate_schema": "vad_triplets_729"})
    )
    ok = g5.load_cache(spec, base=tmp_path)
    assert ok["arrays"]["r_neu"].shape == (4, 3)


# ---------------------------------------------------------------- 事前検査と拒否
def test_preflight_and_refusals_create_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    rc = g5.main(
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
    assert rc == g5.EXIT_REFUSED and list(tmp_path.iterdir()) == []
    assert rc == g5.EXIT_REFUSED  # 承認参照があっても、srun の外なので、出力先を作る前に拒否
    rc = g5.main(["--run-kind", "production", "--preflight"])
    rep = json.loads(capsys.readouterr().out)
    assert rc == g5.EXIT_REFUSED and not rep["ready"]
    assert rep["pending"] == ["runtime.device"]  # 固定済み(2026-11-17)。device だけが残る
    rc = g5.main(["--run-kind", "cpu_test", "--preflight"])
    assert rc == 0 and json.loads(capsys.readouterr().out)["ready"] is True


def test_dry_run_requires_fit_config_but_not_the_identity_tolerance(cfg):
    c = cfgmod.with_runtime(cfg, {"device": "cuda:0"})
    cfgmod.set_path(c, "upstream.fit_config", FIT)
    cfgmod.set_path(c, "upstream.random_donor_spec", {"k": 5, "seed": 1})
    assert g5.preflight_report(c, "dry_run", "r", {"SLURM_JOB_ID": "1"})["ready"] is True
    prod = g5.preflight_report(c, "production", "r", {"SLURM_JOB_ID": "1"})
    assert not prod["ready"] and prod["pending"] == ["upstream.identity_tolerance"]


def test_execute_refuses_gpu_runs_without_approval_ref_before_creating_anything(cfg, tmp_path):
    eng = _eng()
    with pytest.raises(gates.GateError) as e:
        g5.execute(
            cfg,
            _args("dry_run", tmp_path, "g5noappr01"),
            engine=eng,
            world=g5.synthetic_world(eng, 40),
            u0_cfg=U0_CFG,
        )
    assert e.value.code == "approval_ref_missing" and list(tmp_path.iterdir()) == []


def test_dry_run_measures_identity_and_recompute_and_makes_no_verdict(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "9", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.fit_config", FIT)
    cfgmod.set_path(c, "upstream.random_donor_spec", {"k": 5, "seed": 1})
    eng = _eng()
    out = g5.execute(
        c,
        _args("dry_run", tmp_path, "g5dry001", "approval-1"),
        engine=eng,
        world=g5.synthetic_world(eng, 40),
        u0_cfg=U0_CFG,
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    assert chk["n_pairs"] == 4 and chk["identity_and_recompute_max_abs_diff"] < 1e-9
    assert (out / "transforms.json").exists() and not (out / "summary.json").exists()
    assert json.loads((out / "manifest.json").read_text())["scientific_verdict"] is None


def test_spec_pins_the_approved_site_and_has_no_theta(cfg):
    spec = cfg["spec"]
    assert spec["site"] == {"layer": 1, "position": "prompt_end", "hook_point": "POST_MLP_RESID"}
    assert spec["space"] == "vad729" and spec["conditions"] == ["R", "O", "P", "OP"]
    assert (
        spec["data"]["expected_n_discovery"] == 96 and spec["data"]["expected_n_confirmation"] == 96
    )
    assert spec["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }
    assert "theta" not in json.dumps(cfg).lower() and "θ" not in json.dumps(cfg, ensure_ascii=False)
    assert spec["verdict"]["allowed"] == ["inconclusive", "not_applicable"]


def test_check_cache_ready_reports_missing_cache(tmp_path):
    """キャッシュがなければ ok=False で理由を返す(GPU 実行前の確認)。"""
    spec = {
        "data": {
            "cache_dir": "nope",
            "cache_hidden_file": "h.npz",
            "cache_hidden_meta_file": "m.json",
            "cache_expected": {},
        },
        "site": {"layer": 1, "position": "prompt_end"},
    }
    res = g5.check_cache_ready(spec, base=tmp_path)
    assert res["ok"] is False
    assert "FileNotFoundError" in res["error"]


# ====================================================================== 承認済みの設定(2026-11-17)
def _real_cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g5.yaml")[0]


def test_config_fixes_the_approved_values():
    c = _real_cfg()
    up = c["upstream"]
    assert up["fit_config"] == {
        "method": "pca_procrustes",
        "pca": {"k": 32, "basis_from": "both"},
        "outside_subspace": "keep",
        "stability": {
            "n_splits": 20,
            "seed": 20261117,
            "max_rotation_angle_deg": 30,
            "max_scale_relative_range": 0.2,
            "max_heldout_residual": 0.5,
        },
    }
    assert up["random_donor_spec"] == {"k": 5, "seed": 42}
    assert up["p_exploratory_design"] is None  # 探索的 p 値は出さない(区間のみ)
    assert up["identity_tolerance"] == 0.0  # 0 は未設定ではなく、確定値
    assert c["spec"]["numerics"] == {"capture_mode": "batch_aligned", "pad_to": 320}
    assert g5.um.Numerics.from_spec(c["spec"]) == g5.um.Numerics("batch_aligned", 320)
    assert c["experiment"]["environment_pin"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    assert c["experiment"]["identity_check_n_pairs"] == {"dry_run": 4, "production": 2}
    # 数値の閾値の根拠(k < 96 の必須条件、基準は事前固定)
    assert up["fit_config"]["pca"]["k"] < c["spec"]["data"]["expected_n_discovery"]
    g5.validate_fit_config(up["fit_config"], n_fit=96)  # 実データの n_fit=96 で検査に通る
    assert cfgmod.pending_keys(cfgmod.with_runtime(c, {}), "dry_run") == ["runtime.device"]
    assert cfgmod.pending_keys(cfgmod.with_runtime(c, {}), "production") == ["runtime.device"]
    assert "theta" not in json.dumps(c).lower()
    assert c["spec"]["verdict"]["allowed"] == ["inconclusive", "not_applicable"]


def test_config_documents_the_stability_definition_exactly():
    text = (ROOT / "configs" / "rebuttal_g5.yaml").read_text(encoding="utf-8")
    for needle in (
        "numpy.random.default_rng(seed + j)",
        "perm = rng.permutation(96)",
        "perm[:48]",
        "perm[48:]",
        "max_rotation_angle_deg = max_j max(|arg eig(Q_fullᵀ Q_j)|)",
        "scale_relative_range   = (max_j s_j − min_j s_j) / s_full",
        "max_heldout_residual   = max_j ‖ s_j · Z_src,h · Q_j − Z_tgt,h ‖²_F / ‖Z_tgt,h‖²_F",
        "等号を含む",
        "数値規約の混在",
        "20261117 + j",
    ):
        assert needle in text, needle


# ====================================================================== 安定性の指標の定義(固定)
def _stability_world():
    r = np.random.default_rng(12345)
    n, d = 96, 40
    x_r = r.normal(size=(n, d)) * r.uniform(0.5, 2.0, size=d) + r.normal(size=d) * 3
    q0, _ = np.linalg.qr(r.normal(size=(d, d)))
    x_s = 1.4 * (x_r - x_r.mean(0)) @ q0 + r.normal(size=d) * 4 + 0.3 * r.normal(size=(n, d))
    return x_r, x_s


def _stab_cfg(**over):
    fc = {
        "method": "pca_procrustes",
        "pca": {"k": 8, "basis_from": "both"},
        "outside_subspace": "keep",
        "stability": {
            "n_splits": 20,
            "seed": 20261117,
            "max_rotation_angle_deg": 30,
            "max_scale_relative_range": 0.2,
            "max_heldout_residual": 0.5,
        },
    }
    fc["stability"].update(over)
    return fc


def _reference_stability(x_r, x_s, k, n_splits, seed):
    """stability_definition.md(docs/rebuttal_g5_e4_redesign)の定義を、独立に実装した参照。"""
    n = x_r.shape[0]
    mu_r, mu_s = x_r.mean(0), x_s.mean(0)
    b = np.vstack([x_r - mu_r, x_s - mu_s])
    u = np.linalg.svd(b, full_matrices=False)[2][:k].T  # 基底: 全 Discovery で 1 度だけ。固定

    def procrustes(zs, zt):
        a, sig, vt = np.linalg.svd(zs.T @ zt)
        return a @ vt, float(sig.sum() / np.sum(zs**2))

    def ang(q1, q2):
        return np.degrees(np.abs(np.angle(np.linalg.eigvals(q1.T @ q2)))).max()

    out = {}
    for name, c_r, c_s in (("P", 0.0, 0.0), ("OP", mu_r, mu_s)):  # OP は全 Discovery の μ で中心化
        q_full, s_full = procrustes((x_r - c_r) @ u, (x_s - c_s) @ u)
        res, rot, scl = [], [], []
        for j in range(n_splits):
            perm = np.random.default_rng(seed + j).permutation(n)
            fit, hold = perm[: n // 2], perm[n // 2 :]
            q, s = procrustes((x_r[fit] - c_r) @ u, (x_s[fit] - c_s) @ u)
            zt = (x_s[hold] - c_s) @ u
            res.append(np.sum((s * ((x_r[hold] - c_r) @ u) @ q - zt) ** 2) / np.sum(zt**2))
            rot.append(ang(q_full, q))
            scl.append(s)
        out[name] = {
            "max_rotation_angle_deg": max(rot),
            "scale_relative_range": (max(scl) - min(scl)) / s_full,
            "max_heldout_residual": max(res),
        }
    return out


def test_stability_metrics_match_the_documented_definition_and_are_pinned():
    x_r, x_s = _stability_world()
    t = g5.fit_transforms(x_r, x_s, _stab_cfg())
    got = g5.stability_check(x_r, x_s, t)["by_condition"]
    ref = _reference_stability(x_r, x_s, 8, 20, 20261117)
    for name in ("P", "OP"):
        for key, val in ref[name].items():
            assert got[name][key] == pytest.approx(val, rel=1e-9, abs=1e-12), (name, key)
    # 固定した入力での値(定義の変更・実装の変更を検出する。numpy 2.5.3)
    golden = {
        "P": (35.91663675544662, 0.09289992174916657, 0.27806504832108),
        "OP": (32.223752212433276, 0.12385522760469385, 0.6111143574998975),
    }
    for name, (rot, scl, res) in golden.items():
        assert got[name]["max_rotation_angle_deg"] == pytest.approx(rot, rel=1e-9)
        assert got[name]["scale_relative_range"] == pytest.approx(scl, rel=1e-9)
        assert got[name]["max_heldout_residual"] == pytest.approx(res, rel=1e-9)
    assert got["P"]["stable"] is False and got["OP"]["stable"] is False  # 30° と 0.5 を超える


def test_stability_split_indices_use_seed_plus_j_and_a_half_split():
    """分割 j の seed = 20261117 + j。学習 = perm[:48]、held-out = perm[48:]。値を固定する。"""
    first = {
        0: ([79, 11, 40, 63, 77, 4], [62, 27, 51, 33, 53, 85]),
        1: ([3, 40, 80, 77, 91, 89], [86, 6, 21, 24, 81, 0]),
        19: ([10, 94, 17, 67, 92, 25], [36, 88, 83, 50, 77, 54]),
    }
    for j, (fit6, hold6) in first.items():
        perm = np.random.default_rng(20261117 + j).permutation(96)
        assert perm[:6].tolist() == fit6 and perm[48:54].tolist() == hold6
        assert len(perm[:48]) == len(perm[48:]) == 48
        assert (
            set(perm[:48]).isdisjoint(perm[48:]) and len(set(perm)) == 96
        )  # 学習と held-out は互いに素


def test_stability_thresholds_are_inclusive_and_all_three_are_required():
    x_r, x_s = _stability_world()
    base = g5.fit_transforms(x_r, x_s, _stab_cfg())
    v = g5.stability_check(x_r, x_s, base)["by_condition"]
    exact = _stab_cfg(
        max_rotation_angle_deg=max(
            v["P"]["max_rotation_angle_deg"], v["OP"]["max_rotation_angle_deg"]
        ),
        max_scale_relative_range=max(
            v["P"]["scale_relative_range"], v["OP"]["scale_relative_range"]
        ),
        max_heldout_residual=max(v["P"]["max_heldout_residual"], v["OP"]["max_heldout_residual"]),
    )
    t = g5.fit_transforms(x_r, x_s, exact)
    ok = g5.stability_check(x_r, x_s, t)["by_condition"]
    assert ok["P"]["stable"] is True and ok["OP"]["stable"] is True  # 等号を含む
    for key in ("max_rotation_angle_deg", "max_scale_relative_range", "max_heldout_residual"):
        lower = copy.deepcopy(exact)
        lower["stability"][key] = exact["stability"][key] - 1e-6  # どれか 1 つでも超えれば不安定
        tl = g5.fit_transforms(x_r, x_s, lower)
        bad = g5.stability_check(x_r, x_s, tl)["by_condition"]
        assert not (bad["P"]["stable"] and bad["OP"]["stable"]), key


def test_stability_uses_the_fixed_full_discovery_basis_and_full_discovery_means(monkeypatch):
    """PCA の基底は全 Discovery で 1 度だけ。分割ごとに動かさない。OP の μ も全 Discovery の値。"""
    x_r, x_s = _stability_world()
    calls = []
    real = g5.pca_basis
    monkeypatch.setattr(g5, "pca_basis", lambda *a, **k: calls.append(1) or real(*a, **k))
    t = g5.fit_transforms(x_r, x_s, _stab_cfg())
    g5.stability_check(x_r, x_s, t)
    assert len(calls) == 1  # 基底の計算は、変換の学習の 1 回だけ(安定性の 20 分割では計算しない)
    assert np.allclose(t["mu_r"], x_r.mean(0)) and np.allclose(t["mu_s"], x_s.mean(0))
    assert t["u"].shape == (40, 8) and np.allclose(t["u"].T @ t["u"], np.eye(8), atol=1e-10)
    # 変換は Discovery の Neutral の行(96 点)だけから作られる(行を入れ替えても同じ)
    perm = np.random.default_rng(0).permutation(96)
    t2 = g5.fit_transforms(x_r[perm], x_s[perm], _stab_cfg())
    assert t2["s"] == pytest.approx(t["s"], rel=1e-9) and t2["sc"] == pytest.approx(
        t["sc"], rel=1e-9
    )


# ====================================================================== 数値規約・恒等性・環境固定
def _id_rows(n=4):
    pairs, _ = g5.synthetic_world(_eng(), 40)
    return pairs[pairs["eval_split"] == "confirmation"].iloc[:n].reset_index(drop=True)


def test_identity_precheck_is_zero_with_batch_aligned_and_nonzero_with_legacy_single_capture():
    aligned = _eng(single_capture_noise=0.05)
    legacy = SyntheticEngine(layer=1, single_capture_noise=0.05)
    rows = _id_rows()
    ok = g5.identity_precheck(aligned, rows, 1, 0.0)
    assert ok["max_abs_diff"] == 0.0 and ok["within_tolerance"] is True
    assert ok["n_checks"] == 8 and set(ok["identity_max_abs_diff_by_task"]) == {"self", "reader"}
    bad = g5.identity_precheck(legacy, rows, 1, 0.0)
    assert (
        bad["max_abs_diff"] > 0.0 and bad["within_tolerance"] is False
    )  # 従来の単独 capture は不一致
    assert (
        g5.identity_precheck(legacy, rows, 1, None)["within_tolerance"] is None
    )  # 未確定は「未評価」


def test_dry_run_records_identity_by_task_numerics_and_engine_info(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": "9", "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.fit_config", FIT)
    cfgmod.set_path(c, "upstream.random_donor_spec", {"k": 5, "seed": 1})
    cfgmod.set_path(c, "upstream.identity_tolerance", 0.0)
    out = g5.execute(
        c,
        _args("dry_run", tmp_path, "g5dryid01", "approval-1"),
        engine=_eng(),
        world=g5.synthetic_world(_eng(), 40),
        u0_cfg=U0_CFG,
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    assert chk["identity_and_recompute_max_abs_diff"] == 0.0
    assert set(chk["identity_max_abs_diff_by_task"]) == {"self", "reader"}
    assert chk["identity_tolerance"] == 0.0 and chk["production_blocked_by_identity_check"] is False
    assert chk["numerics"]["capture_mode"] == "batch_aligned" and chk["numerics"]["pad_to"] == 320
    nd = json.loads((out / "numerics.json").read_text())
    assert nd["mixed_numerics"] is True  # V1 キャッシュ(従来)と評価(batch_aligned)の混在を明記
    assert "legacy_single" in nd["transform_fit_data"]["capture"]
    assert nd["transform_fit_data"]["source"].startswith("V1 cache")
    assert (out / "identity_check.json").exists() and (out / "engine_info.json").exists()
    m = json.loads((out / "manifest.json").read_text())
    assert {"numerics.json", "identity_check.json", "engine_info.json"} <= set(m["outputs_sha256"])
    assert m["numerics"] == {"capture_mode": "batch_aligned", "pad_to": 320}


class _BrokenIdentityEngine(SyntheticEngine):
    def capture_for_patch(self, prep, layer=None):
        return super().capture_for_patch(prep, layer) + 1e-6


def _fake_srun(monkeypatch, job="9"):
    real = runs.build_environment

    def fake_env(device, run_kind):
        env = real("cpu", "cpu_test")
        env["gpus"] = [{"name": "FAKE", "uuid": "GPU-fake", "memory_gb": 1}]
        env["slurm"] = {"job_id": job, "partition": None, "node": None}
        return env

    monkeypatch.setattr(runs, "build_environment", fake_env)
    monkeypatch.setenv("SLURM_JOB_ID", job)


def test_production_stops_before_the_evaluation_when_identity_exceeds_the_tolerance(
    cfg, tmp_path, monkeypatch
):
    _fake_srun(monkeypatch)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.fit_config", FIT)
    cfgmod.set_path(c, "upstream.random_donor_spec", {"k": 5, "seed": 1})
    cfgmod.set_path(c, "upstream.identity_tolerance", 0.0)
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "run_kind": "production"})

    def must_not_run(*a, **k):
        raise AssertionError("評価に進んではいけない")

    monkeypatch.setattr(g5, "collect", must_not_run)
    spec = c["spec"]
    eng = _BrokenIdentityEngine(layer=1, numerics=g5.um.Numerics.from_spec(spec))
    with pytest.raises(g5.IdentityCheckError) as ei:
        g5.execute(
            c,
            _args("production", tmp_path, "g5prodid01", "ref"),
            engine=eng,
            world=g5.synthetic_world(eng, 40),
            u0_cfg=U0_CFG,
        )
    assert "identity_check_failed" in str(ei.value)
    out = tmp_path / "g5_e4_redesign" / "g5prodid01"
    idc = json.loads((out / "identity_check.json").read_text())
    assert idc["within_tolerance"] is False and idc["n_pairs"] == 2  # production は先頭の 2 ペア
    m = json.loads((out / "manifest.json").read_text())
    assert m["status"] == "failed" and "IdentityCheckError" in m["error"]
    assert not (out / "summary.json").exists() and not (out / "records.csv").exists()


def test_production_proceeds_and_records_numerics_pin_and_cache_difference(
    cfg, tmp_path, monkeypatch
):
    _fake_srun(monkeypatch)
    c = copy.deepcopy(cfg)
    cfgmod.set_path(c, "upstream.fit_config", FIT)
    cfgmod.set_path(c, "upstream.random_donor_spec", {"k": 5, "seed": 1})
    cfgmod.set_path(c, "upstream.identity_tolerance", 0.0)
    c["experiment"]["environment_pin"] = {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    c = cfgmod.with_runtime(c, {"device": "cuda:0", "run_kind": "production"})
    eng = _eng()
    probe = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    out = g5.execute(
        c,
        _args("production", tmp_path, "g5prodok01", "ref"),
        engine=eng,
        world=g5.synthetic_world(eng, 40),
        u0_cfg=U0_CFG,
        env_probe=probe,
    )
    m = json.loads((out / "manifest.json").read_text())
    rec.validate_manifest(m)
    assert m["status"] == "completed" and m["scientific_verdict"] == "inconclusive"
    assert m["environment_pin"]["observed"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    s = json.loads((out / "summary.json").read_text())
    assert s["numerics"]["mixed_numerics"] is True
    assert s["gates"]["execution_quality"]["E-2"]["tolerance"] == 0.0
    assert s["gates"]["execution_quality"]["E-2"]["passed"] is True
    assert "cache_vs_fresh_donor_state_max_abs_diff" in s["gates"]["diagnostics"]
    assert "数値規約の混在" in "\n".join(s["interpretation_constraints"])
    g5.validate_constraints(s)
    assert (out / "identity_check.json").exists() and (out / "engine_info.json").exists()
    assert s["scientific_verdict"] == "inconclusive"
    assert s["statistics"]["conditions"]["OP"]["V"].get("p_exploratory") is None  # p 値は出さない


def test_numerics_mismatch_pad_to_and_environment_pin_are_refused(cfg, tmp_path, monkeypatch):
    c = cfgmod.with_runtime(cfg, {"run_kind": "cpu_test"})
    with pytest.raises(RuntimeError, match="numerics_mismatch"):  # 従来の規約のエンジンは拒否
        g5.execute(
            c,
            _args("cpu_test", tmp_path, "g5mismatch1"),
            engine=SyntheticEngine(layer=1),
            world=g5.synthetic_world(_eng(), 40),
            u0_cfg=U0_CFG,
        )
    # 環境固定: preflight と execute の双方で、不一致を出力先を作る前に拒否する
    real = _real_cfg()
    real = cfgmod.with_runtime(real, {"device": "cuda:0"})
    env = {"SLURM_JOB_ID": "3"}
    good = lambda d: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731
    bad = lambda d: {"host": "iag-02", "gpu_name": "NVIDIA H100"}  # noqa: E731
    for kind in ("dry_run", "production"):
        assert g5.preflight_report(real, kind, "r", env, env_probe=good)["ready"] is True
        rep = g5.preflight_report(real, kind, "r", env, env_probe=bad)
        assert rep["ready"] is False and "environment_pin_mismatch" in rep["problems"][0]
    assert g5.preflight_report(real, "cpu_test", None, None, env_probe=bad)["ready"] is True
    monkeypatch.setenv("SLURM_JOB_ID", "9")
    c2 = cfgmod.with_runtime(real, {"run_kind": "dry_run"})
    with pytest.raises(gates.GateError) as ei:
        g5.execute(
            c2,
            _args("dry_run", tmp_path / "pin", "g5pinrefuse1", "ref"),
            engine=_eng(),
            world=g5.synthetic_world(_eng(), 40),
            u0_cfg=U0_CFG,
            env_probe=bad,
        )
    assert ei.value.code == "environment_pin_mismatch" and not (tmp_path / "pin").exists()
