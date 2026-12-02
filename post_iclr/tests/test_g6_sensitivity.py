"""G6(陽性対照・検出感度の再校正)のテスト。GPU・実モデルは使わない(合成の Engine と小さな torch)。

事前登録基準(docs/rebuttal_g6_recalibration/implementation_plan_v2.md)が config とコードに固定されて
いること、恒等性(P-0b)、統計(β・Δβ・ブートストラップ)、判定ロジック、データ漏洩の防止、停止条件を検証する。
"""

import copy
import json

import g6_sensitivity as g6
import numpy as np
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_model as um
import u0_records as rec
import u0_stats as st
from test_u0_model import PAD, _engine, _ShapeSensitiveLM, _TinyLM
from u0_synthetic import SyntheticEngine

ROOT = fx.ROOT
U0_CFG = {
    "protection": {"roots": ["no_such_root_for_tests"], "excluded": [], "small_file_suffixes": []},
    "run_id": {"pattern": r"^[a-z0-9][a-z0-9_-]{2,63}$"},
    "stats": {"permutation": {"min_b_perm": 100000}},
}


@pytest.fixture(scope="module")
def cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g6.yaml")[0]


@pytest.fixture(scope="module")
def spec(cfg):
    return cfg["spec"]


def _eng(spec, **kw):
    return SyntheticEngine(
        layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(spec), **kw
    )


def _args(run_kind, tmp_path, run_id, phase="discovery", extra=None):
    argv = [
        "--run-kind",
        run_kind,
        "--run-id",
        run_id,
        "--output-root",
        str(tmp_path),
        "--phase",
        phase,
    ]
    return g6.parse_args(argv + (extra or []))


def _run(cfg, tmp_path, run_id, phase="discovery", engine=None, world=None, extra=None):
    out = g6.execute(
        cfg,
        _args("cpu_test", tmp_path, run_id, phase, extra),
        engine=engine or _eng(cfg["spec"]),
        world=world if world is not None else g6.synthetic_world(40),
        u0_cfg=U0_CFG,
    )
    return out, json.loads((out / "summary.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 事前登録基準の固定
def test_preregistered_values_are_fixed_in_the_config(cfg, spec):
    assert spec["sites"]["layers"] == {"single": [20], "window": [18, 19, 20, 21, 22]}
    assert spec["sites"]["span_len"] == 8 and spec["sites"]["n_layers"] == 28
    assert spec["sites"]["positions"] == ["prompt_end", "pre_V", "pre_A"]
    assert spec["selection"]["priority"] == {
        "layer_condition": ["single", "window"],
        "span_condition": ["token", "window"],
        "position": ["prompt_end", "pre_V", "pre_A"],
    }
    assert spec["selection"]["on_none"] == "no_confirmation"
    c = spec["criteria"]
    assert c["P0a_natural_difference"] == {"statistic": "aligned_natural", "ci_lower_gt": 0.0}
    # v2.1(2026-11-18 改訂): pre_A の P-0b は全候補(旧 v2 は template_row)
    assert c["P0b_identity"] == {"abs_diff": 0.0, "pre_A_basis": "all_candidates"}
    assert spec["sites"]["pre_A_state"] == "row_wise"
    assert c["P1_detection"] == {"statistic": "beta_matched", "ci_lower_gt": 0.0}
    assert c["P3_specificity"] == {"statistic": "delta_beta", "ci_lower_gt": 0.0}
    assert c["overall"] == "both_axes_required" and c["theta_pos"] is None
    assert spec["stats"]["bootstrap"] == {
        "unit": "pair_id",
        "n_boot": 1000,
        "seed": 42,
        "level": 0.95,
    }
    assert spec["numerics"] == {"capture_mode": "batch_aligned", "pad_to": 320}
    assert spec["space"] == "va81"
    assert spec["sign_table"]["hash"] == "af53da940c835a9b"
    assert cfg["upstream"]["random_donor_spec"] == {"k": 5, "seed": 42}
    assert cfg["upstream"]["identity_tolerance"] == 0.0
    assert cfg["experiment"]["environment_pin"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    assert spec["verdict"]["manifest"] == "inconclusive"
    assert set(spec["verdict"]["labels"]) == {g6.LABEL_CALIBRATED, g6.LABEL_NOT_ESTABLISHED}


OLD_SPEC_SHA_V2 = "5676f744b963c9131df2b8cadfe3302b81abde70f116b545d8962b37f91d1d4d"  # dry-run 001
SPEC_SHA_V2_1 = "5ef95958c0e24c640c4c9b4e0ae9a80ea342dddb24402d1eda7094eaeb2c01b2"


def test_spec_hash_is_pinned_and_differs_from_the_v2_spec_of_dry_run_001(cfg):
    """spec のハッシュを固定する。変更は、改訂履歴に残し、このテストと同時に更新する。"""
    assert cfgmod.spec_sha256(cfg) == SPEC_SHA_V2_1
    assert SPEC_SHA_V2_1 != OLD_SPEC_SHA_V2
    old = copy.deepcopy(cfg)  # v2 の spec を再現すると、dry-run 001 が記録したハッシュに一致する
    del old["spec"]["sites"]["pre_A_state"]
    old["spec"]["criteria"]["P0b_identity"]["pre_A_basis"] = "template_row"
    assert cfgmod.spec_sha256(old) == OLD_SPEC_SHA_V2


def test_twelve_configs_in_lexicographic_priority_order(spec):
    configs = g6.build_configs(spec)
    assert len(configs) == 12
    ids = [c["config_id"] for c in configs]
    assert ids[0] == "single-token-prompt_end" and ids[-1] == "window-window-pre_A"
    assert ids == spec["selection"]["registered_config_ids"]
    # 辞書式: 位置が最も速く変わり、層条件が最も遅く変わる
    keys = [
        (
            spec["selection"]["priority"]["layer_condition"].index(c["layer_condition"]),
            spec["selection"]["priority"]["span_condition"].index(c["span_condition"]),
            spec["selection"]["priority"]["position"].index(c["position"]),
        )
        for c in configs
    ]
    assert keys == sorted(keys)
    assert {c["span_len"] for c in configs} == {1, 8}
    assert {tuple(c["layers"]) for c in configs} == {(20,), (18, 19, 20, 21, 22)}


def test_registry_mismatch_is_refused(spec):
    bad = copy.deepcopy(spec)
    bad["selection"]["registered_config_ids"][0], bad["selection"]["registered_config_ids"][1] = (
        bad["selection"]["registered_config_ids"][1],
        bad["selection"]["registered_config_ids"][0],
    )
    with pytest.raises(g6.G6Error, match="事前登録"):
        g6.build_configs(bad)
    bad2 = copy.deepcopy(spec)
    bad2["sites"]["layers"]["window"] = [18, 19, 20, 21, 40]
    with pytest.raises(g6.G6Error, match="層"):
        g6.build_configs(bad2)


def test_identity_tolerance_cannot_be_relaxed(cfg, tmp_path):
    c = copy.deepcopy(cfg)
    c["upstream"]["identity_tolerance"] = 1e-6
    with pytest.raises(g6.G6Error, match="0.0"):
        g6.execute(
            c,
            _args("cpu_test", tmp_path, "g6_tol_relaxed"),
            engine=_eng(c["spec"]),
            world=g6.synthetic_world(40),
            u0_cfg=U0_CFG,
        )


# ---------------------------------------------------------------- 符号表(P-0a)
def test_sign_table_is_fixed_and_unknown_emotion_stops(spec):
    sg = g6.sign_vectors(["grief", "terror", "rage", "ecstasy"], spec)
    assert sg["V"].tolist() == [-1, -1, -1, 1] and sg["A"].tolist() == [-1, 1, 1, 1]
    with pytest.raises(g6.G6Error):
        g6.sign_vectors(["grief", "not_an_emotion"], spec)  # 観測で補わない
    bad = copy.deepcopy(spec)
    bad["sign_table"]["hash"] = "0" * 16
    with pytest.raises(ValueError, match="ハッシュ"):
        g6.sign_vectors(["grief"], bad)


def test_p0a_uses_the_fixed_sign_not_the_observed_sign(spec):
    """σ は表の値。n_i の観測された符号でペアごとに反転して揃えることはしない。"""
    n = np.array([0.5, 0.4, 0.6, 0.5, 0.45, 0.55, 0.5, 0.4])
    sg_wrong = -np.ones(8)  # 表の符号が自然な差と逆向き
    idx = st.make_bootstrap_indices(8, 200, 42)
    bs = {"n_boot": 200, "seed": 42, "level": 0.95}
    s = np.ones(8)
    out = g6.axis_statistics(s, np.zeros((8, 5)), n, sg_wrong, idx, bs, True)
    assert out["P0a_natural_difference"]["passed"] is False
    assert out["axis_status"] == "not_evaluable" and out["axis_success"] is False
    # 反転(np.sign(n) を使う)すれば通るが、そのような処理を行う関数はない
    assert not hasattr(g6, "align_by_observed_sign")
    out2 = g6.axis_statistics(s, np.zeros((8, 5)), n, np.ones(8), idx, bs, True)
    assert out2["P0a_natural_difference"]["passed"] is True


# ---------------------------------------------------------------- 統計(β・Δβ・ブートストラップ)
def _toy(n_pairs=30, k=5, seed=0, effect=1.0):
    rng = np.random.default_rng(seed)
    n = rng.normal(0.5, 0.3, n_pairs)
    s_m = effect * 0.4 * n + rng.normal(0, 0.05, n_pairs)
    s_r = rng.normal(0.0, 0.05, (n_pairs, k))
    return s_m, s_r, n


def test_beta_and_delta_beta_match_the_closed_form_and_p13_use_the_lower_bound(spec):
    s_m, s_r, n = _toy()
    bs = {"n_boot": 1000, "seed": 42, "level": 0.95}
    idx = st.make_bootstrap_indices(len(n), bs["n_boot"], bs["seed"])
    out = g6.axis_statistics(s_m, s_r, n, np.ones(len(n)), idx, bs, True)
    beta = float(np.sum(s_m * n) / np.sum(n * n))
    dbeta = float(np.sum((s_m - s_r.mean(axis=1)) * n) / np.sum(n * n))
    assert out["P1_detection"]["beta_matched"]["estimate"] == pytest.approx(beta, abs=1e-12)
    assert out["P3_specificity"]["delta_beta"]["estimate"] == pytest.approx(dbeta, abs=1e-12)
    # ペア寄与 δ_i の和 / Σ n² と同じ
    delta_i = (s_m - s_r.mean(axis=1)) * n
    assert delta_i.sum() / np.sum(n * n) == pytest.approx(dbeta, abs=1e-12)
    # 区間は同じ再標本の添字(seed 42、B=1000)から。独立に再計算して一致する
    reps = [float(np.sum((s_m[i] - s_r[i].mean(axis=1)) * n[i]) / np.sum(n[i] ** 2)) for i in idx]
    lo = float(np.percentile(reps, 2.5))
    assert out["P3_specificity"]["delta_beta"]["ci_lower"] == pytest.approx(lo, abs=1e-12)
    assert out["P1_detection"]["passed"] and out["P3_specificity"]["passed"]
    assert out["axis_status"] == "success" and out["axis_success"] is True
    assert out["P1_detection"]["beta_matched"]["n_boot"] == 1000


def test_axis_requires_both_p1_and_p3_and_p0b(spec):
    bs = {"n_boot": 400, "seed": 42, "level": 0.95}
    s_m, s_r, n = _toy()
    idx = st.make_bootstrap_indices(len(n), bs["n_boot"], bs["seed"])
    ones = np.ones(len(n))
    # matched が検出されるが random と同程度(P-3 不成立)
    out = g6.axis_statistics(s_m, np.repeat(s_m[:, None], 5, axis=1), n, ones, idx, bs, True)
    assert out["P1_detection"]["passed"] and not out["P3_specificity"]["passed"]
    assert out["axis_status"] == "not_success"
    # 効果なし(P-1 不成立)
    z = g6.axis_statistics(np.zeros(len(n)), s_r, n, ones, idx, bs, True)
    assert not z["P1_detection"]["passed"] and z["axis_status"] == "not_success"
    # 恒等性違反(P-0b)
    b = g6.axis_statistics(s_m, s_r, n, ones, idx, bs, False)
    assert b["P0b_identity"]["passed"] is False and b["axis_success"] is False
    # 退化(Σn²=0)は not_evaluable
    d = g6.axis_statistics(s_m, s_r, np.zeros(len(n)), ones, idx, bs, True)
    assert d["axis_status"] == "not_evaluable"


def test_bootstrap_is_reproducible_and_shared_across_configs(cfg, spec, tmp_path):
    out1, s1 = _run(cfg, tmp_path, "g6_repro_a")
    out2, s2 = _run(cfg, tmp_path, "g6_repro_b")
    assert s1["config_results"] == s2["config_results"]
    a = s1["config_results"]["single-token-prompt_end"]["axes"]["V"]["P1_detection"]["beta_matched"]
    assert a["n_boot"] == 1000 and a["ci_level"] == 0.95


# ---------------------------------------------------------------- 恒等性(P-0b)
def test_all_twelve_configs_have_zero_identity_difference(spec):
    eng = _eng(spec)
    configs = g6.build_configs(spec)
    rows = g6.synthetic_world(40).iloc[:3]
    inputs, _ = g6.collect_pair_inputs(eng, rows, configs, 28, 8, pre_a_state="row_wise")
    clean = []
    for pi in inputs:
        clean.append(
            {
                "neu": {
                    p: eng.expected_site(
                        pi[p]["p_neu"], layers=[0], positions=pi[p]["positions_neu"][-1:]
                    )
                    for p in ("prompt_end", "pre_V", "pre_A")
                }
            }
        )
    chk = g6.identity_precheck(eng, inputs, configs, clean, 0.0)
    assert chk["within_tolerance"] and chk["max_gated_abs_diff"] == 0.0
    assert set(chk["by_config"]) == {c["config_id"] for c in configs}
    assert all(v == 0.0 for v in chk["by_config"].values())
    # v2.1: pre_A も候補ごとの状態の置換で、全 81 候補の恒等性が成立する
    assert all(chk["all_candidates_identity_passed"][c["config_id"]] for c in configs)
    assert {x["basis"] for x in chk["checks"]} == {"all_candidates"}


def test_legacy_template_row_mode_reproduces_the_dry_run_001_scope(spec):
    """旧仕様(template_row): pre_A はテンプレート行だけで判定し、全候補では一致しない(構造的)。"""
    eng = _eng(spec)
    configs = g6.build_configs(spec)
    rows = g6.synthetic_world(40).iloc[:2]
    inputs, _ = g6.collect_pair_inputs(eng, rows, configs, 28, 8, pre_a_state="template_row")
    clean = [
        {
            "neu": {
                p: eng.expected_site(
                    pi[p]["p_neu"], layers=[0], positions=pi[p]["positions_neu"][-1:]
                )
                for p in ("prompt_end", "pre_V", "pre_A")
            }
        }
        for pi in inputs
    ]
    chk = g6.identity_precheck(eng, inputs, configs, clean, 0.0)
    assert chk["within_tolerance"]
    for c in configs:
        assert chk["all_candidates_identity_passed"][c["config_id"]] is (c["position"] != "pre_A")
    bases = {x["basis"] for x in chk["checks"] if x["config_id"].endswith("pre_A")}
    assert bases == {"template_row"}


def test_identity_violation_stops_the_run(cfg, spec, tmp_path):
    class Leaky(SyntheticEngine):
        def expected_site(self, prep, *, layers, positions, patch=None, tag=None):
            res = super().expected_site(prep, layers=layers, positions=positions, patch=patch)
            if patch is not None and prep.stage == "prompt_end" and len(layers) == 1:
                own = self._site_state(prep, layers, positions).astype(np.float32)
                if np.array_equal(np.asarray(patch, dtype=np.float32), own):  # 恒等の置換だけ
                    res.log_lik = res.log_lik + 1e-9
            return res

    eng = Leaky(layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(spec))
    with pytest.raises(g6.IdentityGateError):
        g6.execute(
            cfg,
            _args("cpu_test", tmp_path, "g6_id_fail"),
            engine=eng,
            world=g6.synthetic_world(40),
            u0_cfg=U0_CFG,
        )
    man = json.loads((tmp_path / "g6_sensitivity" / "g6_id_fail" / "manifest.json").read_text())
    assert man["status"] == "failed" and man["execution_status"] == "failed"
    assert not (tmp_path / "g6_sensitivity" / "g6_id_fail" / "summary.json").exists()


# ---------------------------------------------------------------- スパン境界・数値異常の停止
def test_span_boundary_mismatch_stops(spec):
    class Uneven(SyntheticEngine):
        def site_positions(self, prep, span_len):
            pos = super().site_positions(prep, span_len)
            return pos[1:] if prep.text.startswith("CLIN") and span_len > 1 else pos

    eng = Uneven(layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(spec))
    with pytest.raises(g6.SpanBoundaryError, match="スパン"):
        g6.collect_pair_inputs(eng, g6.synthetic_world(40).iloc[:2], g6.build_configs(spec), 28, 8)


def test_non_finite_expected_value_stops(cfg, spec, tmp_path):
    class Nan(SyntheticEngine):
        def expected_site(self, prep, *, layers, positions, patch=None, tag=None):
            res = super().expected_site(prep, layers=layers, positions=positions, patch=patch)
            if patch is not None and len(layers) == 5:
                res.ev = float("nan")
            return res

    eng = Nan(layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(spec))
    with pytest.raises(g6.NonFiniteResultError):
        g6.execute(
            cfg,
            _args("cpu_test", tmp_path, "g6_nan"),
            engine=eng,
            world=g6.synthetic_world(40),
            u0_cfg=U0_CFG,
        )


def test_numerics_mismatch_is_refused(cfg, tmp_path):
    bad = SyntheticEngine(layer=20, n_layers=28, numerics=um.Numerics())  # legacy
    with pytest.raises(RuntimeError, match="numerics_mismatch"):
        g6.execute(
            cfg,
            _args("cpu_test", tmp_path, "g6_numerics"),
            engine=bad,
            world=g6.synthetic_world(40),
            u0_cfg=U0_CFG,
        )


# ---------------------------------------------------------------- Discovery → 選択 → Confirmation
def test_discovery_selects_the_first_config_in_priority_order(spec):
    configs = g6.build_configs(spec)

    def fake(success_ids):
        return {
            c["config_id"]: {
                "all_axes_success": c["config_id"] in success_ids,
            }
            for c in configs
        }

    r = fake({"window-token-pre_V", "single-window-pre_A", "window-window-prompt_end"})
    assert g6.select_config(r, configs)["selected"] == "single-window-pre_A"  # 層条件が最優先
    r = fake({"single-window-pre_V", "single-window-prompt_end"})
    assert g6.select_config(r, configs)["selected"] == "single-window-prompt_end"  # 位置は最後
    r = fake({"single-token-pre_A", "single-window-prompt_end"})
    assert g6.select_config(r, configs)["selected"] == "single-token-pre_A"  # スパンが位置より先
    none = g6.select_config(fake(set()), configs)
    assert none["selected"] is None and "P-5" in none["reason"]


def test_final_verdict_needs_both_axes_and_keeps_axis_results_separate():
    def res(v, a, v_status="success", a_status="success"):
        mk = lambda ok, status: {"axis_success": ok, "axis_status": status}  # noqa: E731
        return {
            "x": {
                "all_axes_success": bool(v and a),
                "axes": {"V": mk(v, v_status), "A": mk(a, a_status)},
                "axis_limited_success": [ax for ax, ok in (("V", v), ("A", a)) if ok],
                "not_evaluable_axes": [
                    ax for ax, s in (("V", v_status), ("A", a_status)) if s == "not_evaluable"
                ],
            }
        }

    both = g6.final_verdict(res(True, True), "x")
    assert both["g6_calibration"] == g6.LABEL_CALIBRATED
    one = g6.final_verdict(res(True, False, a_status="not_success"), "x")
    assert one["g6_calibration"] == g6.LABEL_NOT_ESTABLISHED and one["axis_limited_success"] == [
        "V"
    ]
    ne = g6.final_verdict(res(True, False, a_status="not_evaluable"), "x")
    assert ne["g6_calibration"] == g6.LABEL_NOT_ESTABLISHED
    assert ne["not_evaluable_axes"] == ["A"] and ne["axis_results"]["A"] == "not_evaluable"


def _discovery_dir(cfg, tmp_path, rid="g6_disc_a"):
    """cpu_test の Discovery の run を、production の形式(run_kind と status)に見立てて使う。"""
    out, _ = _run(cfg, tmp_path, rid)
    man_path = out / "manifest.json"
    man = json.loads(man_path.read_text())
    man["run_kind"] = "production"  # Confirmation の読み込みの検査用(出力ファイルのハッシュは実物)
    man_path.write_text(json.dumps(man))
    return out


def test_confirmation_evaluates_only_the_selected_config_on_confirmation_pairs(cfg, tmp_path):
    ddir = _discovery_dir(cfg, tmp_path)
    sel = json.loads((ddir / "selection.json").read_text())
    assert sel["selected"] is not None
    out, s = _run(
        cfg, tmp_path, "g6_conf_a", "confirmation", extra=["--discovery-run-dir", str(ddir)]
    )
    assert list(s["config_results"]) == [sel["selected"]]  # 選択した 1 構成だけ
    assert s["g6_final"]["config_id"] == sel["selected"]
    assert s["g6_final"]["g6_calibration"] in (g6.LABEL_CALIBRATED, g6.LABEL_NOT_ESTABLISHED)
    assert s["selected_from"]["discovery_run_id"] == "g6_disc_a"
    assert s["scientific_verdict"] == "inconclusive"
    man = json.loads((out / "manifest.json").read_text())
    assert man["scientific_verdict"] == "inconclusive" and man["status"] == "completed"
    assert set(s["config_results"][sel["selected"]]["axes"]) == {"V", "A"}


def test_confirmation_never_uses_discovery_pairs_and_discovery_never_uses_confirmation(
    cfg, tmp_path
):
    ddir = _discovery_dir(cfg, tmp_path, "g6_disc_b")
    world = g6.synthetic_world(40)
    out, _ = _run(
        cfg, tmp_path, "g6_conf_b", "confirmation", extra=["--discovery-run-dir", str(ddir)]
    )
    ids = json.loads((out / "positions.json").read_text())["pairs"]
    conf = set(world[world.eval_split == "confirmation"].pair_id)
    assert {p["pair_id"] for p in ids} == conf and len(ids) == 20
    out_d = tmp_path / "g6_sensitivity" / "g6_disc_b" / "positions.json"
    disc = json.loads(out_d.read_text())["pairs"]
    assert {p["pair_id"] for p in disc}.isdisjoint(conf)
    recs = pd.read_csv(out / "records.csv")
    assert set(recs.pair_id).isdisjoint(set(world[world.eval_split == "discovery"].pair_id))


def test_confirmation_is_refused_when_no_config_was_selected_or_registry_differs(cfg, tmp_path):
    ddir = _discovery_dir(cfg, tmp_path, "g6_disc_c")
    sel_path = ddir / "selection.json"
    man_path = ddir / "manifest.json"
    # 構成が選ばれていない Discovery(P-5): Confirmation へ進まない
    import hashlib

    sel = json.loads(sel_path.read_text())
    sel["selected"] = None
    sel_path.write_text(json.dumps(sel))
    man = json.loads(man_path.read_text())
    man["outputs_sha256"]["selection.json"] = hashlib.sha256(sel_path.read_bytes()).hexdigest()
    man_path.write_text(json.dumps(man))
    with pytest.raises(g6.G6Error, match="P-5"):
        _run(cfg, tmp_path, "g6_conf_c", "confirmation", extra=["--discovery-run-dir", str(ddir)])
    # 登録された構成の違い
    sel["selected"] = "single-token-prompt_end"
    sel["registry_sha256"] = "0" * 64
    sel_path.write_text(json.dumps(sel))
    man["outputs_sha256"]["selection.json"] = hashlib.sha256(sel_path.read_bytes()).hexdigest()
    man_path.write_text(json.dumps(man))
    with pytest.raises(g6.G6Error, match="登録"):
        _run(cfg, tmp_path, "g6_conf_d", "confirmation", extra=["--discovery-run-dir", str(ddir)])


def test_selection_file_tamper_is_detected(cfg, tmp_path):
    ddir = _discovery_dir(cfg, tmp_path, "g6_disc_d")
    sel = json.loads((ddir / "selection.json").read_text())
    sel["selected"] = "window-window-pre_A"  # 手で書き換える(manifest のハッシュと不一致)
    (ddir / "selection.json").write_text(json.dumps(sel))
    with pytest.raises(g6.G6Error, match="ハッシュ"):
        _run(cfg, tmp_path, "g6_conf_e", "confirmation", extra=["--discovery-run-dir", str(ddir)])


def test_leak_guards_refuse_overlapping_pairs(cfg, tmp_path):
    world = g6.synthetic_world(40)
    # 同じ pair_id が両方の分割に入る(分割の破れ)
    broken = pd.concat([world, world.iloc[[0]].assign(eval_split="confirmation")])
    with pytest.raises(Exception) as ei:
        _run(cfg, tmp_path, "g6_leak", world=broken)
    assert "分割" in str(ei.value) or "split" in str(ei.value).lower() or "pair" in str(ei.value)


def test_dry_run_uses_only_discovery_pairs_and_saves_no_effects(cfg, spec, tmp_path, monkeypatch):
    monkeypatch.setenv("SLURM_JOB_ID", "999999")
    cfg2 = copy.deepcopy(cfg)
    # dry_run を cpu 環境で動かすため、GPU の前提(SLURM・環境固定)を外して検証する
    cfg2["experiment"].pop("environment_pin", None)
    args = _args("cpu_test", tmp_path, "g6_dry_like", extra=["--approval-ref", "g6-test-ref"])
    args.run_kind = "dry_run"
    import u0_gates as gates

    orig = (gates.check_gpu_preconditions, gates.check_environment_pin)
    gates.check_gpu_preconditions = lambda *a, **k: None
    gates.check_environment_pin = lambda *a, **k: None
    try:
        out = g6.execute(
            cfg2,
            args,
            engine=_eng(spec),
            world=g6.synthetic_world(40),
            u0_cfg=U0_CFG,
        )
    finally:
        gates.check_gpu_preconditions, gates.check_environment_pin = orig
    files = {p.name for p in out.iterdir()}
    assert (
        "summary.json" not in files
        and "results_table.csv" not in files
        and "records.csv" not in files
    )
    chk = json.loads((out / "dry_run_check.json").read_text())
    assert chk["n_pairs"] == 4 and chk["n_configs"] == 12
    assert chk["donor_pool_pairs"] == 8  # random donor(k=5)の活性は Discovery の先頭 8 ペアから
    # 構成別の実測時間・メモリ・実効スパン長(効果は保存しない)
    tc = json.loads((out / "timing_check.json").read_text())
    assert set(tc["per_config"]) == {c["config_id"] for c in g6.build_configs(spec)}
    assert all(v["calls_per_pair"] == 7 for v in tc["per_config"].values())
    assert tc["projection_seconds"]["discovery_96_pairs_12_configs"] > 0
    assert '"ev"' not in json.dumps(tc) and "beta" not in json.dumps(tc)  # 効果は保存しない
    assert (
        chk["effective_span_tokens"]["pre_V"]["span"]
        < chk["effective_span_tokens"]["pre_A"]["span"]
    )
    assert chk["effective_span_tokens"]["prompt_end"] == {"single_token": 1, "span": 8}
    assert chk["pre_A_state"] == "row_wise" and "all_candidates" in chk["pre_A_identity_scope"]
    assert chk["production_blocked_by_identity_check"] is False
    assert chk["identity_max_gated_abs_diff"] == 0.0 and chk["span_boundaries_consistent"]
    pos = json.loads((out / "positions.json").read_text())["pairs"]
    world = g6.synthetic_world(40)
    assert {p["pair_id"] for p in pos} <= set(world[world.eval_split == "discovery"].pair_id)


# ---------------------------------------------------------------- 出力の整合
def test_outputs_complete_and_no_reserved_values(cfg, tmp_path):
    out, s = _run(cfg, tmp_path, "g6_full")
    files = {p.name for p in out.iterdir()}
    for f in (
        "summary.json",
        "results_table.csv",
        "records.csv",
        "selection.json",
        "positions.json",
        "identity_check.json",
        "numerics.json",
        "manifest.json",
    ):
        assert f in files
    man = json.loads((out / "manifest.json").read_text())
    rec.assert_no_reserved(man, "manifest")
    assert s["scientific_verdict"] == "inconclusive"
    assert s["identity"]["max_gated_abs_diff"] == 0.0 and s["identity"]["tolerance"] == 0.0
    # 全層置換は「参考値」。判定に使われない(上限という語を使わない)
    assert (
        "note" in s["reference_all_layers"] and "上限ではない" in s["reference_all_layers"]["note"]
    )
    recs = pd.read_csv(out / "records.csv")
    n = 20
    kinds = recs.kind.value_counts().to_dict()
    assert kinds["matched"] == n * 12 and kinds["random"] == n * 12 * 5
    assert kinds["reference_all_layers"] == n * 3 and kinds["clean_aff"] == n
    assert recs[["ev", "ea"]].map(np.isfinite).all().all()
    tab = pd.read_csv(out / "results_table.csv")
    assert set(tab.statistic) == {"aligned_natural", "beta_matched", "delta_beta"}


def test_random_donors_exclude_self_and_use_five_with_seed_42(cfg):
    d = g6.g5.random_donors(20, cfg["upstream"]["random_donor_spec"])
    assert all(len(x) == 5 and i not in x and len(set(x)) == 5 for i, x in enumerate(d))
    assert d == g6.g5.random_donors(20, {"k": 5, "seed": 42})


def test_preflight_refuses_pending_discovery_run_for_confirmation(cfg):
    rep = g6.preflight_report(cfg, "production", "ref", "confirmation", environ={})
    assert "upstream.discovery_run" in rep["pending"] and not rep["ready"]
    assert rep["registry"]["n_configs"] == 12


# ---------------------------------------------------------------- 実 torch の小さなモデル
def _aligned(model_cls=_ShapeSensitiveLM):
    return _engine(model_cls, um.Numerics("batch_aligned", PAD))


def test_pre_a_row_wise_only_changes_the_pre_a_configs(cfg, tmp_path):
    """v2.1 の同値性: prompt_end・pre_V の 8 構成の結果は、旧仕様(template_row)と完全に同一。"""
    old = copy.deepcopy(cfg)
    old["spec"]["sites"]["pre_A_state"] = "template_row"
    _, s_new = _run(cfg, tmp_path, "g6_equiv_new")
    _, s_old = _run(old, tmp_path, "g6_equiv_old")
    same = [k for k in s_new["config_results"] if not k.endswith("pre_A")]
    diff = [k for k in s_new["config_results"] if k.endswith("pre_A")]
    assert len(same) == 8 and len(diff) == 4
    for k in same:
        assert s_new["config_results"][k]["axes"] == s_old["config_results"][k]["axes"], k
    assert any(
        s_new["config_results"][k]["axes"] != s_old["config_results"][k]["axes"] for k in diff
    )
    for pos in ("prompt_end", "pre_V"):
        assert s_new["reference_all_layers"][pos] == s_old["reference_all_layers"][pos]


def test_hf_pre_a_row_wise_identity_is_exact_on_all_81_candidates():
    eng = _aligned()
    prep = eng.prepare("I feel strange today", "self", "pre_A")
    for layers, span in (([1], 1), ([0, 1, 2], 4)):
        pos = eng.site_positions(prep, span)
        clean = eng.expected_site(prep, layers=layers, positions=pos)
        rows = eng.capture_site_rows(prep, layers, pos)
        assert rows.shape[0] == 81 and rows.shape[1:3] == (len(layers), len(pos))
        s2 = eng.expected_site(prep, layers=layers, positions=pos, patch=rows)
        assert np.array_equal(s2.log_lik, clean.log_lik), (layers, span)  # 全候補でビット一致
    # 行間で状態が違う(pre_A の構造)ので、テンプレート行を全行へ複製した旧方式とは結果が違う
    pos = eng.site_positions(prep, 1)
    rows = eng.capture_site_rows(prep, [1], pos)
    tmpl = rows[um.TEMPLATE_CANDIDATE_INDEX]
    assert np.abs(rows - tmpl).max() > 0
    broadcast = eng.expected_site(prep, layers=[1], positions=pos, patch=tmpl)
    clean = eng.expected_site(prep, layers=[1], positions=pos)
    assert not np.array_equal(broadcast.log_lik, clean.log_lik)


def test_hf_row_wise_equals_template_path_where_rows_are_identical():
    """prompt_end・pre_V は行間で状態が同じ: 行ごとの置換は、テンプレート行の置換と一致する。"""
    eng = _aligned()
    for stage in ("prompt_end", "pre_V"):
        recipient = eng.prepare("It is a calm afternoon", "self", stage)
        donor = eng.prepare("She slammed the door", "self", stage)
        for layers, span in (([1], 1), ([0, 1, 2], 4)):
            pos_d = eng.site_positions(donor, span)
            pos_r = eng.site_positions(recipient, span)
            tmpl = eng.expected_site(
                recipient,
                layers=layers,
                positions=pos_r,
                patch=eng.capture_site(donor, layers, pos_d),
            )
            rows = eng.capture_site_rows(donor, layers, pos_d)
            rw = eng.expected_site(recipient, layers=layers, positions=pos_r, patch=rows)
            assert np.array_equal(tmpl.log_lik, rw.log_lik), (stage, layers, span)


def test_hf_row_wise_patch_checks_the_number_of_rows():
    eng = _aligned(_TinyLM)
    prep = eng.prepare("I feel strange today", "self", "pre_A")
    pos = eng.site_positions(prep, 1)
    with pytest.raises(ValueError, match="行数"):
        eng.expected_site(prep, layers=[1], positions=pos, patch=np.zeros((80, 1, 1, 16)))


def test_hf_site_identity_is_exact_for_multi_layer_and_span_with_batch_aligned():
    eng = _aligned()
    for stage in ("prompt_end", "pre_V"):
        prep = eng.prepare("I feel strange today", "self", stage)
        for layers in ([1], [0, 1, 2]):
            for span in (1, 4):
                pos = eng.site_positions(prep, span)
                clean = eng.expected_site(prep, layers=layers, positions=pos)
                own = eng.capture_site(prep, layers, pos)
                s2 = eng.expected_site(prep, layers=layers, positions=pos, patch=own)
                assert np.array_equal(s2.log_lik, clean.log_lik), (stage, layers, span)
    # pre_A はテンプレート行だけ一致する(構造的)
    prep = eng.prepare("I feel strange today", "self", "pre_A")
    pos = eng.site_positions(prep, 4)
    clean = eng.expected_site(prep, layers=[1], positions=pos)
    s2 = eng.expected_site(prep, layers=[1], positions=pos, patch=eng.capture_site(prep, [1], pos))
    d = np.abs(s2.log_lik - clean.log_lik)
    assert d[um.TEMPLATE_CANDIDATE_INDEX] == 0.0 and d.max() > 0.0


def test_hf_site_single_token_equals_the_existing_single_site_path():
    eng = _aligned(_TinyLM)
    prep = eng.prepare("It is a calm afternoon", "self")
    other = eng.prepare("She slammed the door", "self")
    h_other = eng.capture_for_patch(other, layer=1)
    old = eng.expected(prep, layer=1, patch=h_other)
    new = eng.expected_site(
        prep,
        layers=[1],
        positions=[prep.pos],
        patch=eng.capture_site(other, [1], [other.pos]),
    )
    assert np.array_equal(old.log_lik, new.log_lik)


def test_hf_site_positions_are_end_aligned_and_stay_inside_the_candidate_for_stages():
    eng = _aligned(_TinyLM)
    pe = eng.prepare("I feel strange today", "self")
    assert eng.site_positions(pe, 1) == [pe.pos]
    p8 = eng.site_positions(pe, 8)
    assert p8 == list(range(pe.pos - 7, pe.pos + 1)) and p8[-1] == pe.pos
    pv = eng.prepare("I feel strange today", "self", "pre_V")
    pos_v = eng.site_positions(pv, 8)
    assert pos_v[-1] == pv.pos and pos_v[0] >= pv.joint["cand_start"]
    # 短い文でも先頭より前に出ない
    short = eng.prepare("ab", "self")
    assert min(eng.site_positions(short, 8)) >= 0


def test_hf_site_shape_checks_and_legacy_numerics_are_refused():
    eng = _aligned(_TinyLM)
    prep = eng.prepare("I feel strange today", "self")
    with pytest.raises(ValueError, match="形"):
        eng.expected_site(prep, layers=[0, 1], positions=[prep.pos], patch=np.zeros((1, 1, 16)))
    legacy = _engine(_TinyLM)
    p = legacy.prepare("I feel strange today", "self")
    with pytest.raises(RuntimeError, match="batch_aligned"):
        legacy.capture_site(p, [0], [p.pos])
    with pytest.raises(RuntimeError, match="batch_aligned"):
        legacy.expected_site(p, layers=[0], positions=[p.pos])


def test_hf_site_donor_patch_changes_output_and_multi_layer_differs_from_single():
    eng = _aligned(_TinyLM)
    prep = eng.prepare("It is a calm afternoon", "self")
    donor = eng.prepare("She slammed the door", "self")
    layers = [0, 1, 2]
    clean = eng.expected_site(prep, layers=[0], positions=[prep.pos])
    one = eng.expected_site(
        prep, layers=[1], positions=[prep.pos], patch=eng.capture_site(donor, [1], [donor.pos])
    )
    allv = eng.expected_site(
        prep,
        layers=layers,
        positions=[prep.pos],
        patch=eng.capture_site(donor, layers, [donor.pos]),
    )
    assert abs(one.ev - clean.ev) > 0 and abs(allv.ev - one.ev) > 0
