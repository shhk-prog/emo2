"""G1-b 後処理（g1_postprocess_v3_gate.py）の CPU テスト。GPU・モデル重みは使わない。

検証の柱:
  - 保存値から mean_softmax で組み直した Gate 量が、run_real_state_induction の計算式を写した
    独立なオラクル（compute_expected_va を使う素朴な実装）と一致する。
  - VA 候補が同じ長さなら sum_softmax_T<m> = mean_softmax、mode = mode_mean。
  - Topic 候補が違う長さのとき、平均・合計・argmax が違う分布・違う最頻値になりうる。
  - 絶対閾値は全スコア方式で維持され、再較正は別の表にある。
  - 記録の欠け・重複・dry_run 入力を拒否する。
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

import g1_postprocess_v3_gate as pp  # noqa: E402
import g1_rescore_v3_gate as g1b  # noqa: E402

from affective_empathy_eval.interventions import estimate_interventional_slope  # noqa: E402
from affective_empathy_eval.likelihood import build_va_candidates, compute_expected_va  # noqa: E402
from affective_empathy_eval.scoring_variants import ScoreVariant, variant_probs  # noqa: E402
from affective_empathy_eval.statistics import compute_bootstrap_ci  # noqa: E402

G1_CONFIG = ROOT / "configs" / "rebuttal_g1_scoring.yaml"
V3_CONFIG = ROOT / "configs" / "v3_experiments.yaml"
ALPHA_GRID = [-1.0, -0.5, 0.0, 0.5, 1.0]
K = 5
N_VA = 81
M_VA = 12
TOPIC_LENS = [6, 7, 6, 7]  # 実データの Topic 候補数（TOPIC_OPTIONS）と同じ 4 個
CANDS = build_va_candidates()


def _records(n_rows=8, seed=0, topic_lens=None, va_len=M_VA):
    """run_real_state_induction と同じタグ・同じ呼び出し順の合成記録（g1b の記録形式）。"""
    rng = np.random.default_rng(seed)
    topic_lens = np.asarray(topic_lens if topic_lens is not None else TOPIC_LENS)
    recs = []

    def va(strength):
        s = -1.5 * va_len * np.ones(N_VA) + strength * rng.standard_normal(N_VA)
        return {
            "sum_log_likelihood": s,
            "n_candidate_tokens": np.full(N_VA, va_len, dtype=np.int64),
            "n_scored_tokens": np.full(N_VA, va_len, dtype=np.int64),
        }

    def tp():
        s = -1.2 * topic_lens + 2.0 * rng.standard_normal(len(topic_lens))
        return {
            "sum_log_likelihood": s,
            "n_candidate_tokens": topic_lens.astype(np.int64),
            "n_scored_tokens": topic_lens.astype(np.int64),
        }

    def add(phase, cond, rid, raw, space="VA_81", **extra):
        recs.append(
            {
                "phase": phase,
                "condition": cond,
                "pair_id": f"P{rid}",
                "row_id": f"R{rid}",
                "candidate_space": space,
                **extra,
                **raw,
            }
        )

    for rid in range(2):  # train 記録（後処理は使わない）
        add("train", "train_self", 100 + rid, va(3.0))
        add("train", "train_reader", 100 + rid, va(3.0))
    for rid in range(n_rows):
        add("test", "clean_neu", rid, va(3.0))
        add("test", "clean_aff", rid, va(3.0))
        for a in ALPHA_GRID:
            for ax in ("v", "a"):
                add("test", "inject_affect", rid, va(3.0), axis=ax, alpha=a)
        for ax in ("v", "a"):
            for k in range(K):
                add("test", "inject_random", rid, va(3.0), axis=ax, alpha=1.0, control_k=k)
            for k in range(K):
                add("test", "inject_orthogonal", rid, va(3.0), axis=ax, alpha=1.0, control_k=k)
        add("test", "ablate_subspace", rid, va(3.0))
        add("test", "topic_clean", rid, tp(), "TOPIC")
        for ax in ("v", "a"):
            add("test", "topic_inject_affect", rid, tp(), "TOPIC", axis=ax, alpha=1.0)
    return recs


def _inputs_from(recs):
    tags, arrays = g1b.records_to_tables(recs)
    return {
        "tags": tags,
        "va": {
            "sum_log_likelihood": arrays["VA_81"]["sum_log_likelihood"],
            "n_candidate_tokens": arrays["VA_81"]["n_candidate_tokens"],
        },
        "topic": {
            "sum_log_likelihood": arrays["TOPIC"]["sum_log_likelihood"],
            "n_candidate_tokens": arrays["TOPIC"]["n_candidate_tokens"],
        },
    }


def _oracle_results(recs, ref_alpha=1.0, min_nat=0.05):
    """run_real_state_induction のサンプル計算を、記録から素朴なループで写したオラクル。

    スコアは主解析どおり token mean（sum / n_candidate_tokens）で、期待値は compute_expected_va、
    Topic は softmax(mean LL)。
    """
    test_ids = list(dict.fromkeys(r["row_id"] for r in recs if r["phase"] == "test"))

    def mean_ll(r):
        return np.asarray(r["sum_log_likelihood"]) / np.asarray(r["n_candidate_tokens"])

    def ev(r):
        return compute_expected_va(mean_ll(r), CANDS)

    def topic_p(r):
        ll = mean_ll(r)
        z = np.exp(ll - ll.max())
        return z / z.sum()

    by = {}
    for r in recs:
        if r["phase"] == "test":
            by.setdefault(r["row_id"], []).append(r)

    def pick(rid, cond, axis=None, alpha=None, k=None):
        hits = [
            r
            for r in by[rid]
            if r["condition"] == cond
            and (axis is None or r.get("axis") == axis)
            and (alpha is None or np.isclose(r.get("alpha"), alpha))
            and (k is None or r.get("control_k") == k)
        ]
        assert len(hits) == 1, (rid, cond, axis, alpha, k, len(hits))
        return hits[0]

    out = {f"{q}_{ax}": [] for q in ("slope", "spec", "att", "topic") for ax in "va"}
    for rid in test_ids:
        neu = ev(pick(rid, "clean_neu"))
        aff = ev(pick(rid, "clean_aff"))
        abl = ev(pick(rid, "ablate_subspace"))
        for col, ax in enumerate("va"):
            shifts = [ev(pick(rid, "inject_affect", ax, a))[col] - neu[col] for a in ALPHA_GRID]
            out[f"slope_{ax}"].append(estimate_interventional_slope(ALPHA_GRID, shifts))
            ref_i = [i for i, a in enumerate(ALPHA_GRID) if np.isclose(a, ref_alpha)][0]
            eff = abs(shifts[ref_i])
            rand = float(
                np.mean([abs(ev(pick(rid, "inject_random", ax, ref_alpha, k))[col] - neu[col])
                         for k in range(K)])
            )  # fmt: skip
            perp = float(
                np.mean([abs(ev(pick(rid, "inject_orthogonal", ax, ref_alpha, k))[col] - neu[col])
                         for k in range(K)])
            )  # fmt: skip
            out[f"spec_{ax}"].append(eff - max(rand, perp))
            nat = abs(aff[col] - neu[col])
            res = abs(abl[col] - neu[col])
            if nat > min_nat:
                out[f"att_{ax}"].append(float((nat - res) / nat))
            clean_p = topic_p(pick(rid, "topic_clean"))
            patch_p = topic_p(pick(rid, "topic_inject_affect", ax))
            out[f"topic_{ax}"].append(0.5 * float(np.sum(np.abs(patch_p - clean_p))))
    res = {}
    for ax in "va":
        res[f"slope_{ax}_ci"] = _tri(out[f"slope_{ax}"])
        res[f"specificity_{ax}_ci"] = _tri(out[f"spec_{ax}"])
        res[f"attenuation_ratio_{ax}_ci"] = _tri(out[f"att_{ax}"])
        res[f"topic_tvd_{ax}_ci"] = _tri(out[f"topic_{ax}"])
    return res


def _tri(values):
    p, lo, hi = compute_bootstrap_ci(values)
    return {"point": p, "ci_lower": lo, "ci_upper": hi}


def _gate(res):
    from v3.primary.run_rq1_state_induction import evaluate_go_no_go_gate

    crit = yaml.safe_load(V3_CONFIG.read_text(encoding="utf-8"))["gate_criteria"]
    return evaluate_go_no_go_gate(res, crit)


def _pp_results(inputs, variant, min_nat=0.05):
    recs_idx = pp.build_test_index(inputs["tags"], ALPHA_GRID, K)
    p_va = variant_probs(
        inputs["va"]["sum_log_likelihood"], inputs["va"]["n_candidate_tokens"], variant
    )
    p_tp = variant_probs(
        inputs["topic"]["sum_log_likelihood"], inputs["topic"]["n_candidate_tokens"], variant
    )
    e = p_va @ pp.va_value_matrix()
    s = pp.sample_metrics(e, p_tp, recs_idx, ALPHA_GRID, 1.0, {"v": min_nat, "a": min_nat})
    return pp.gate_results_from_samples(s), s, recs_idx


MEAN = ScoreVariant(name="mean_softmax", base="mean", temperature=1.0)


def _close(a, b, tol=1e-9):
    return (np.isnan(a) and np.isnan(b)) or abs(a - b) < tol


def _assert_gate_equal(a, b, tol=1e-9):
    """判定（bool・文字列）は完全一致、数値は浮動小数点の丸め誤差の範囲で一致。"""
    assert a.keys() == b.keys()
    for k in a:
        if isinstance(a[k], float):
            assert abs(a[k] - b[k]) < tol, k
        else:
            assert a[k] == b[k], k


def test_mean_softmax_reconstruction_matches_independent_oracle_and_gate():
    recs = _records()
    res, _, _ = _pp_results(_inputs_from(recs), MEAN)
    ora = _oracle_results(recs)
    for key in pp.GATE_RESULT_KEYS:
        for f in ("point", "ci_lower", "ci_upper"):
            assert _close(res[key][f], ora[key][f]), (key, f, res[key][f], ora[key][f])
    _assert_gate_equal(_gate(res), _gate(ora))


def test_estimate_slope_and_va_value_matrix_use_primary_definitions():
    vals = pp.va_value_matrix()
    assert vals.shape == (81, 2)
    assert vals[:, 0].min() == 1.0 and vals[:, 0].max() == 9.0
    # 傾きは主解析の estimate_interventional_slope（dose 格子との回帰）と一致
    recs = _records(n_rows=3, seed=3)
    _, s, _ = _pp_results(_inputs_from(recs), MEAN)
    assert len(s["slope_v"]) == 3 and np.isfinite(s["slope_v"]).all()


def test_equal_length_va_equivalences():
    recs = _records()
    inp = _inputs_from(recs)
    p_mean = variant_probs(inp["va"]["sum_log_likelihood"], inp["va"]["n_candidate_tokens"], MEAN)
    t_eq = ScoreVariant(name="t", base="sum", temperature=float(M_VA))
    p_t = variant_probs(inp["va"]["sum_log_likelihood"], inp["va"]["n_candidate_tokens"], t_eq)
    assert np.max(np.abs(p_mean - p_t)) < 1e-12
    mode_sum = ScoreVariant(name="m", base="sum", mode=True)
    mode_mean = ScoreVariant(name="mm", base="mean", mode=True)
    assert np.array_equal(
        variant_probs(inp["va"]["sum_log_likelihood"], inp["va"]["n_candidate_tokens"], mode_sum),
        variant_probs(inp["va"]["sum_log_likelihood"], inp["va"]["n_candidate_tokens"], mode_mean),
    )
    # build_variants は VA 長が一定なら T=m の等価確認用変換を追加し、mode_mean も加える
    cfg = yaml.safe_load(G1_CONFIG.read_text(encoding="utf-8"))
    names = [v.name for v in pp.build_variants(cfg, inp["va"]["n_candidate_tokens"])]
    assert "sum_softmax_T12" in names and "mode_mean" in names and "mean_softmax" in names
    checks = pp.va_length_equivalence(
        {"va": inp["va"]}, pp.build_variants(cfg, inp["va"]["n_candidate_tokens"])
    )
    hard = [c for c in checks if not c["informational"]]
    assert hard and all(c["passed"] for c in hard)


def test_unequal_va_length_skips_equivalence_variant():
    cfg = yaml.safe_load(G1_CONFIG.read_text(encoding="utf-8"))
    ntok = np.array([[12] * 40 + [13] * 41])
    names = [v.name for v in pp.build_variants(cfg, ntok)]
    assert not any(n.endswith("T12") or n.endswith("T13") for n in names)
    assert "mode_mean" in names


def test_topic_unequal_lengths_make_mean_sum_and_argmax_differ():
    # 同じ summed LL でも、候補長が違えば mean と sum で分布も最頻値も変わる
    s = np.array([[-6.0, -7.0, -6.9]])
    n = np.array([[6, 7, 7]])
    mean_p = variant_probs(s, n, ScoreVariant(name="a", base="mean"))
    sum_p = variant_probs(s, n, ScoreVariant(name="b", base="sum"))
    assert not np.allclose(mean_p, sum_p)
    am_mean = variant_probs(s, n, ScoreVariant(name="c", base="mean", mode=True))
    am_sum = variant_probs(s, n, ScoreVariant(name="d", base="sum", mode=True))
    # mean: -1.0, -1.0, -0.986 → 候補 2 / sum: 候補 0
    assert am_mean.argmax() == 2 and am_sum.argmax() == 0
    rep = pp.topic_length_report({"topic": {"sum_log_likelihood": s, "n_candidate_tokens": n}})
    byname = {r["check"]: r for r in rep}
    assert byname["topic_candidate_length_distinct_values"]["value"] == 2
    assert byname["topic_argmax_sum_differs_from_argmax_mean_rate"]["value"] == 1.0
    assert all(r["informational"] for r in rep)  # 判定には使わない


def test_topic_tvd_depends_on_length_treatment_in_gate_inputs():
    recs = _records(topic_lens=TOPIC_LENS)
    inp = _inputs_from(recs)
    _, s_mean, _ = _pp_results(inp, MEAN)
    _, s_sum, _ = _pp_results(inp, ScoreVariant(name="s", base="sum"))
    assert not np.allclose(s_mean["topic_v"], s_sum["topic_v"])


def test_absolute_thresholds_are_identical_for_every_variant_and_recal_is_separate():
    recs = _records()
    inp = _inputs_from(recs)
    crit = yaml.safe_load(V3_CONFIG.read_text(encoding="utf-8"))["gate_criteria"]
    cfg = yaml.safe_load(G1_CONFIG.read_text(encoding="utf-8"))
    rows, scales = [], {}
    base_nat = None
    for v in pp.build_variants(cfg, inp["va"]["n_candidate_tokens"]):
        res, s, _ = _pp_results(inp, v)
        gate = _gate(res)
        rows += pp.quantity_rows(v.name, v.role, res, gate, crit)
        nat = {ax: float(np.mean(s[f"natural_{ax}"])) for ax in "va"}
        if v.name == "mean_softmax":
            base_nat = nat
        scales[v.name] = {ax: nat[ax] / base_nat[ax] for ax in "va"}
    q = pd.DataFrame(rows)
    for key, (_, ckey, _) in pp.QUANTITY_CRITERIA.items():
        thr = q[q["quantity"] == key]["threshold_absolute"].unique()
        assert list(thr) == [float(crit[ckey])]
    assert scales["mean_softmax"] == {"v": 1.0, "a": 1.0}
    # 再較正は別関数・別列名で、GO / NO_GO の判定列を持たない
    res, s, _ = _pp_results(inp, MEAN)
    rr = pp.recalibration_rows(
        "mean_softmax", "primary_reproduction", {"v": 2.0, "a": 0.5}, res,
        {"v": 3, "a": 4}, crit, 0.05,
    )  # fmt: skip
    assert {r["axis"] for r in rr} == {"v", "a"}
    r_v = [r for r in rr if r["axis"] == "v"][0]
    assert r_v["slope_threshold_recal"] == pytest.approx(crit["min_sufficiency_slope"] * 2.0)
    assert r_v["necessity_threshold_unscaled"] == crit["min_necessity_attenuation"]
    assert r_v["necessity_natural_shift_filter_recal"] == pytest.approx(0.05 * 2.0)
    assert r_v["topic_tvd_recalibrated"] is False
    assert not any("decision" in c for c in rr[0])


def test_attenuation_filter_edge_cases():
    # 自然変位フィルタを大きくすると減衰率に入る行が減る。0 件なら NaN、1 件なら CI は点推定
    recs = _records(n_rows=5, seed=1)
    inp = _inputs_from(recs)
    _, s_lo, _ = _pp_results(inp, MEAN, min_nat=0.0)
    _, s_hi, _ = _pp_results(inp, MEAN, min_nat=10.0)
    assert len(s_lo["att_v"]) == 5 and len(s_hi["att_v"]) == 0
    assert np.isnan(pp._ci_att(s_hi["att_v"])["point"])
    one = pp._ci_att(np.array([0.3]))
    assert one == {"point": 0.3, "ci_lower": 0.3, "ci_upper": 0.3}


def test_build_test_index_rejects_missing_and_duplicate_records():
    recs = _records(n_rows=3)
    tags = _inputs_from(recs)["tags"]
    drop = tags.drop(tags[(tags["condition"] == "ablate_subspace")].index[0])
    with pytest.raises(ValueError, match="記録が欠けている"):
        pp.build_test_index(drop, ALPHA_GRID, K)
    dup = pd.concat([tags, tags[tags["condition"] == "clean_neu"].iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="重複"):
        pp.build_test_index(dup, ALPHA_GRID, K)
    bad_alpha = tags.copy()
    bad_alpha.loc[bad_alpha["condition"] == "inject_affect", "alpha"] = 7.0
    with pytest.raises(ValueError, match="alpha"):
        pp.build_test_index(bad_alpha, ALPHA_GRID, K)
    with pytest.raises(ValueError, match="phase=test"):
        pp.build_test_index(tags[tags["phase"] == "train"], ALPHA_GRID, K)


def test_compare_to_rq1_detects_tampering():
    recs = _records()
    res, _, _ = _pp_results(_inputs_from(recs), MEAN)
    gate = _gate(res)
    payload = {"results": json.loads(json.dumps(_oracle_results(recs))), "gate_decision": gate}
    checks, _ = pp.compare_to_rq1(res, gate, payload, "t")
    assert all(c["passed"] for c in checks)
    payload["results"]["slope_v_ci"]["ci_lower"] += 1e-3
    checks, _ = pp.compare_to_rq1(res, gate, payload, "t")
    assert not all(c["passed"] for c in checks)
    payload2 = {"results": payload["results"], "gate_decision": {**gate, "decision": "GO"}}
    checks, _ = pp.compare_to_rq1(res, gate, payload2, "t")
    assert any((not c["passed"]) and c["check"].endswith("decision_equal") for c in checks)


def _fixture_config(tmp_path, n_train=2, n_test=8, primary_decision=None, va_override=None):
    """小さな合成記録用の設定（expected_records を合成記録の件数にする）。閾値は V3 設定のまま。"""
    cfg = yaml.safe_load(G1_CONFIG.read_text(encoding="utf-8"))
    va = n_train * 2 + n_test * (3 + 2 * len(ALPHA_GRID) + 4 * K)
    cfg["v3_gate"]["expected_records"] = {
        "VA_81": va if va_override is None else va_override,
        "TOPIC": n_test * 3,
        "train_rows": n_train,
        "test_rows": n_test,
    }
    if primary_decision is not None:
        prim = tmp_path / "primary.json"
        prim.write_text(
            json.dumps({"gate_decision": {"decision": primary_decision}}), encoding="utf-8"
        )
        cfg["v3_gate"]["primary_results"] = str(prim)
    cfg["output_root"] = str(tmp_path / "unused_root")
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return str(path)


def _full_info(dry_run, **override):
    """本番 run の model_info.json に入るはずの項目（環境・dtype・コード SHA-256 など）。"""
    crit = yaml.safe_load(V3_CONFIG.read_text(encoding="utf-8"))["gate_criteria"]
    info = {
        "dry_run": dry_run,
        "alpha_grid": ALPHA_GRID,
        "num_random_controls": K,
        "specificity_reference_alpha": 1.0,
        "gate_criteria": crit,
    }
    if not dry_run:
        info.update(
            {
                "structure_check": {"passed": True, "failed": []},
                "runtime_environment": {
                    "host": "h",
                    "torch": "2.x",
                    "torch_device_name": "GPU",
                },
                "actual_dtype": "torch.bfloat16",
                "code_sha256": {"scripts/rebuttal/g1_rescore_v3_gate.py": "0" * 64},
            }
        )
    info.update(override)
    return info


def _write_run(tmp_path, recs, dry_run, with_rq1=True, tamper=False, info_override=None):
    base = tmp_path / "g1b_run" / "v3_gate" / "qwen"
    base.mkdir(parents=True)
    inp = _inputs_from(recs)
    inp["tags"].to_csv(base / "records.csv", index=False)
    np.savez_compressed(
        base / "raw_va.npz",
        sum_log_likelihood=inp["va"]["sum_log_likelihood"].astype(np.float64),
        n_candidate_tokens=inp["va"]["n_candidate_tokens"].astype(np.int16),
        n_scored_tokens=inp["va"]["n_candidate_tokens"].astype(np.int16),
    )
    np.savez_compressed(
        base / "raw_topic.npz",
        sum_log_likelihood=inp["topic"]["sum_log_likelihood"].astype(np.float64),
        n_candidate_tokens=inp["topic"]["n_candidate_tokens"].astype(np.int16),
        n_scored_tokens=inp["topic"]["n_candidate_tokens"].astype(np.int16),
    )
    (base / "model_info.json").write_text(
        json.dumps(_full_info(dry_run, **(info_override or {}))),
        encoding="utf-8",
    )
    if with_rq1:
        res = _oracle_results(recs)
        if tamper:
            res["specificity_v_ci"]["ci_lower"] += 0.5
        (base / "rq1_results.json").write_text(
            json.dumps({"target_layer": 14, "results": res, "gate_decision": _gate(res)}),
            encoding="utf-8",
        )
    return tmp_path / "g1b_run"


def test_main_end_to_end_verifies_reconstruction(tmp_path):
    run_dir = _write_run(tmp_path, _records(), dry_run=False)
    out = tmp_path / "out"
    cfg = _fixture_config(tmp_path)
    rc = pp.main(
        ["--config", cfg, "--g1b-run", str(run_dir), "--output-root", str(out), "--run-id", "t1"]
    )
    assert rc == 0
    d = out / "g1_scoring" / "t1"
    summary = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    assert (
        summary["all_checks_passed"]
        and summary["reproducibility_verified_against_same_run_rq1_results"]
    )
    assert summary["fixed_constraints"]["directions"].startswith("d_V・d_A は主解析")
    for f in ("gate_decisions.csv", "gate_quantities.csv", "variant_effects.csv",
              "recalibration_descriptive.csv", "verification.csv", "manifest.json"):  # fmt: skip
        assert (d / f).is_file()
    dec = pd.read_csv(d / "gate_decisions.csv")
    assert dec.loc[dec["variant"] == "mean_softmax", "decision_matches_mean_softmax"].all()
    # 既存の出力先は上書きしない
    with pytest.raises(FileExistsError):
        pp.main(
            [
                "--config",
                cfg,
                "--g1b-run",
                str(run_dir),
                "--output-root",
                str(out),
                "--run-id",
                "t1",
            ]
        )


def test_main_fails_when_same_run_rq1_results_disagree(tmp_path):
    run_dir = _write_run(tmp_path, _records(), dry_run=False, tamper=True)
    rc = pp.main(
        [
            "--config",
            _fixture_config(tmp_path),
            "--g1b-run",
            str(run_dir),
            "--output-root",
            str(tmp_path / "o"),
            "--run-id",
            "t2",
        ]
    )
    assert rc == 1
    s = json.loads((tmp_path / "o" / "g1_scoring" / "t2" / "summary.json").read_text("utf-8"))
    assert (
        not s["all_checks_passed"]
        and not s["reproducibility_verified_against_same_run_rq1_results"]
    )


def test_main_refuses_dry_run_input_unless_allowed_and_does_not_claim_reproducibility(tmp_path):
    run_dir = _write_run(tmp_path, _records(), dry_run=True, with_rq1=False)
    out = tmp_path / "o"
    cfg = _fixture_config(tmp_path)
    with pytest.raises(ValueError, match="dry_run"):
        pp.main(
            ["--config", cfg, "--g1b-run", str(run_dir), "--output-root", str(out),
             "--run-id", "d0"]
        )  # fmt: skip
    rc = pp.main(
        ["--config", cfg, "--g1b-run", str(run_dir), "--output-root", str(out),
         "--run-id", "d1", "--allow-dry-run"]
    )  # fmt: skip
    assert rc == 0
    s = json.loads((out / "g1_scoring" / "d1" / "summary.json").read_text("utf-8"))
    assert s["dry_run_input"] is True
    assert s["reproducibility_verified_against_same_run_rq1_results"] is False
    assert any("dry-run" in x or "実データ" in x for x in s["not_verified"])


def test_main_rejects_family_outside_approval():
    with pytest.raises(ValueError, match="承認範囲"):
        pp.main(["--g1b-run", "x", "--family", "llama"])


EXISTING_DRY = sorted(
    (ROOT / "results/rebuttal/g1_scoring").glob("2026*/v3_gate/qwen/model_info.json")
)


@pytest.mark.skipif(not EXISTING_DRY, reason="既存の G1-b dry-run 出力が無い")
def test_existing_dry_run_output_is_processed_without_claiming_results(tmp_path):
    """既存の dry-run 出力（合成記録）で構造を確認する。数値は解釈しない。再現性は証明しない。"""
    run_dir = EXISTING_DRY[0].parents[2]
    rc = pp.main(
        [
            "--g1b-run",
            str(run_dir),
            "--output-root",
            str(tmp_path),
            "--run-id",
            "x",
            "--allow-dry-run",
        ]
    )
    assert rc == 0
    s = json.loads((tmp_path / "g1_scoring" / "x" / "summary.json").read_text("utf-8"))
    assert s["dry_run_input"] and not s["reproducibility_verified_against_same_run_rq1_results"]


# ---------------------------------------------------------------------------
# GPU 本番前の検証: 構造チェック・閾値不変・非再現の報告・検証不合格の扱い
# ---------------------------------------------------------------------------
def _run_main(tmp_path, run_dir, cfg, rid):
    out = tmp_path / "o"
    rc = pp.main(
        ["--config", cfg, "--g1b-run", str(run_dir), "--output-root", str(out), "--run-id", rid]
    )
    d = out / "g1_scoring" / rid
    return rc, d, json.loads((d / "summary.json").read_text("utf-8"))


def _failed_manifest(d):
    return json.loads((d / "manifest.json").read_text("utf-8"))


def test_structure_check_failure_saves_results_and_is_not_a_pass(tmp_path):
    # 設定の固定値（VA 2182 に相当）と記録数が違う -> 結果は保存、合格扱いにしない
    run_dir = _write_run(tmp_path, _records(), dry_run=False)
    cfg = _fixture_config(tmp_path, va_override=2182)
    rc, d, s = _run_main(tmp_path, run_dir, cfg, "s1")
    assert rc == 1 and not s["all_checks_passed"]
    assert any(c.startswith("structure/n_records_VA_81") for c in s["failed_checks"])
    assert (d / "gate_decisions.csv").is_file() and (d / "verification.csv").is_file()
    m = _failed_manifest(d)
    assert m["status"] == "verification_failed" and m["error"]


def test_rescore_structure_check_failure_is_propagated(tmp_path):
    run_dir = _write_run(
        tmp_path,
        _records(),
        dry_run=False,
        info_override={"structure_check": {"passed": False, "failed": ["n_records_TOPIC"]}},
    )
    rc, d, s = _run_main(tmp_path, run_dir, _fixture_config(tmp_path), "s2")
    assert rc == 1 and "rescore_structure_check_passed" in s["failed_checks"]


def test_changed_gate_criteria_in_model_info_fails(tmp_path):
    crit = yaml.safe_load(V3_CONFIG.read_text(encoding="utf-8"))["gate_criteria"]
    crit = {**crit, "min_sufficiency_slope": crit["min_sufficiency_slope"] / 2}
    run_dir = _write_run(tmp_path, _records(), dry_run=False, info_override={"gate_criteria": crit})
    rc, d, s = _run_main(tmp_path, run_dir, _fixture_config(tmp_path), "c1")
    assert rc == 1 and "gate_criteria_equal_v3_config" in s["failed_checks"]


@pytest.mark.parametrize(
    "drop", ["runtime_environment", "code_sha256", "structure_check", "actual_dtype"]
)
def test_production_run_requires_environment_and_code_records(tmp_path, drop):
    run_dir = _write_run(tmp_path, _records(), dry_run=False)
    p = run_dir / "v3_gate" / "qwen" / "model_info.json"
    info = json.loads(p.read_text("utf-8"))
    del info[drop]
    p.write_text(json.dumps(info), encoding="utf-8")
    rc, d, s = _run_main(tmp_path, run_dir, _fixture_config(tmp_path), "e1")
    assert rc == 1 and not s["all_checks_passed"]


def test_non_reproduction_of_primary_decision_is_reported_not_hidden(tmp_path):
    recs = _records()
    res = _oracle_results(recs)
    same = _gate(res)["decision"]
    other = "GO" if same != "GO" else "NO_GO"
    run_dir = _write_run(tmp_path, recs, dry_run=False)
    cfg = _fixture_config(tmp_path, primary_decision=other)
    rc, d, s = _run_main(tmp_path, run_dir, cfg, "n1")
    # 内部の再構成は合格のまま、主解析との判定の違いは非再現として明示する（閾値は変えない）
    assert s["all_checks_passed"] and rc == 2
    assert s["primary_reproduction"]["status"] == "non_reproduction"
    assert s["primary_reproduction"]["decision_primary"] == other
    assert (
        s["thresholds"]["absolute_gate_criteria"]
        == yaml.safe_load(V3_CONFIG.read_text("utf-8"))["gate_criteria"]
    )
    assert any("非再現" in n for n in _failed_manifest(d)["notes"])
    assert (d / "gate_decisions.csv").is_file()
    # 同じ判定なら再現
    run2 = tmp_path / "second"
    run2.mkdir()
    run_dir2 = _write_run(run2, recs, dry_run=False)
    rc2, _, s2 = _run_main(run2, run_dir2, _fixture_config(run2, primary_decision=same), "n2")
    assert rc2 == 0 and s2["primary_reproduction"]["status"] == "reproduced"
