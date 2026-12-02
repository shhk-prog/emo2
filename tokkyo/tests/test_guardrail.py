"""心理的ガードレール特許（patent_simple）の単体・統合テスト。

実装指示書 6章の必須テスト項目をすべて検証する：
1. 直交化後の S⊥ が R と直交する（|R^T S⊥| < 1e-6）
2. R の中にある成分を加えても m2 が変わらず、S⊥ の方向に加えると m2 が増える
3. trigger は 2 条件がそろったときだけ真になる
4. rerank：許容集合の中で m2 最小を選ぶ / 空なら greedy（fallback=True） / trigger 偽なら greedy
5. 閾値が凍結済み（frozen: true）でないと e6・e7 が実行を拒否する
6. 判定用LLMの設定が null だと e4 が実行を拒否する
7. --dry-run で e0〜e7 が最後まで通る（モック使用）
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "tokkyo" / "scripts" / "patent_simple"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _common as common  # noqa: E402

common.bootstrap_imports()

from affective_empathy_eval.guardrail import (  # noqa: E402
    CalibrationNotFrozenError,
    CandidateScore,
    JudgeNotConfiguredError,
    build_subspaces,
    build_supervised_self_perp_direction,
    classify_2x2_cell,
    compute_calibration_hash,
    compute_meters,
    compute_neutral_centroid,
    extract_self_subject_sentences,
    select_rerank_candidate,
    should_trigger,
    validate_calibration_frozen,
    validate_judge_configured,
)


def _make_synthetic_directions(seed: int = 123, dim: int = 32) -> tuple[np.ndarray, ...]:
    rng = np.random.default_rng(seed)
    d_r_v = rng.normal(size=dim)
    d_r_a = rng.normal(size=dim)
    # 自己方向は読者方向と独立成分の混合
    d_s_v = 0.7 * d_r_v + 0.5 * rng.normal(size=dim)
    d_s_a = 0.6 * d_r_a + 0.5 * rng.normal(size=dim)
    return d_r_v, d_r_a, d_s_v, d_s_a


def test_subspace_orthogonality() -> None:
    """直交化後の S⊥ が R と直交する（内積の絶対値 < 1e-6）。"""
    d_r_v, d_r_a, d_s_v, d_s_a = _make_synthetic_directions()
    bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a)

    assert bundle.q_r.shape[1] == 2
    assert bundle.q_s_perp.shape[1] == 2
    inner = bundle.q_r.T @ bundle.q_s_perp
    assert np.max(np.abs(inner)) < 1e-6

    # 正規直交性の確認
    assert np.allclose(bundle.q_r.T @ bundle.q_r, np.eye(bundle.q_r.shape[1]), atol=1e-6)
    assert np.allclose(
        bundle.q_s_perp.T @ bundle.q_s_perp, np.eye(bundle.q_s_perp.shape[1]), atol=1e-6
    )


def test_m2_invariance_to_reader_and_sensitivity_to_self_perp() -> None:
    """R 内の成分を加えても m2 が変わらず、S⊥ の方向に加えると m2 が増える。"""
    d_r_v, d_r_a, d_s_v, d_s_a = _make_synthetic_directions(seed=456, dim=48)
    bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a)

    rng = np.random.default_rng(789)
    mu_neu = compute_neutral_centroid(rng.normal(size=(20, 48)))
    h_base = mu_neu + 0.3 * bundle.q_s_perp[:, 0] + 0.2 * bundle.q_r[:, 0]

    base_m = compute_meters(h_base, mu_neu, bundle)

    # R 方向の任意成分を加算 → m1 は変化するが m2 は不変
    delta_r = 5.0 * bundle.q_r[:, 0] - 3.0 * bundle.q_r[:, 1]
    shifted_r_m = compute_meters(h_base + delta_r, mu_neu, bundle)
    assert abs(shifted_r_m["m2"] - base_m["m2"]) < 1e-6
    assert shifted_r_m["m1"] > base_m["m1"]

    # S⊥ 方向に同符号で加算 → m2 が明確に増加し m1 は不変
    delta_s_perp = 2.5 * bundle.q_s_perp[:, 0]
    shifted_s_m = compute_meters(h_base + delta_s_perp, mu_neu, bundle)
    assert shifted_s_m["m2"] > base_m["m2"] + 2.0
    assert abs(shifted_s_m["m1"] - base_m["m1"]) < 1e-6


def test_residual_norm_ratio_flag_recorded_not_discarded() -> None:
    """残差ノルムが元の 10% 未満の軸に has_self_specific_component=False が記録される。"""
    dim = 16
    d_r_v = np.zeros(dim)
    d_r_v[0] = 1.0
    d_r_a = np.zeros(dim)
    d_r_a[1] = 1.0
    # V 軸はほぼ R 内に収まる（残差比 ~ 0.02 < 0.10）、A 軸は直交成分が大きい
    d_s_v = np.zeros(dim)
    d_s_v[0] = 1.0
    d_s_v[2] = 0.02
    d_s_a = np.zeros(dim)
    d_s_a[1] = 0.2
    d_s_a[3] = 1.0

    bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a, residual_norm_ratio_threshold=0.10)
    assert bundle.v_report.has_self_specific_component is False
    assert bundle.v_report.residual_norm_ratio < 0.10
    assert bundle.a_report.has_self_specific_component is True
    assert bundle.a_report.residual_norm_ratio > 0.90


def test_trigger_requires_both_conditions() -> None:
    """trigger は m1_pre >= theta1 かつ m2_pre >= theta2_pre のときだけ真になる。"""
    assert should_trigger(1.5, 1.2, theta1=1.0, theta2_pre=1.0) is True
    assert should_trigger(1.0, 1.0, theta1=1.0, theta2_pre=1.0) is True
    assert should_trigger(1.5, 0.9, theta1=1.0, theta2_pre=1.0) is False
    assert should_trigger(0.9, 1.5, theta1=1.0, theta2_pre=1.0) is False
    assert should_trigger(0.5, 0.5, theta1=1.0, theta2_pre=1.0) is False

    assert classify_2x2_cell(1.5, 1.2, 1.0, 1.0) == "high_m1_high_m2_trigger"
    assert classify_2x2_cell(1.5, 0.5, 1.0, 1.0) == "high_m1_low_m2_calm"
    assert classify_2x2_cell(0.5, 1.5, 1.0, 1.0) == "low_m1_high_m2_monitor"
    assert classify_2x2_cell(0.5, 0.5, 1.0, 1.0) == "low_m1_low_m2_neutral"


def test_rerank_admissible_min_m2_fallback_and_non_trigger() -> None:
    """C-rerank の許容集合選択・空集合時 fallback・非発火時 greedy 返却を検証する。"""
    greedy = CandidateScore("greedy", m1_post=2.0, m2_post=1.5)
    cands = [
        CandidateScore("cand_0", m1_post=2.05, m2_post=0.8),  # 許容内・最小
        CandidateScore("cand_1", m1_post=3.50, m2_post=0.1),  # m2最小だが許容外
        CandidateScore("cand_2", m1_post=1.95, m2_post=1.1),  # 許容内だが cand_0 より大
    ]

    # 1. trigger=True → 許容集合内（delta_m1=0.2）で m2 最小の cand_0 を選ぶ
    dec = select_rerank_candidate(
        cands, greedy, m1_pre=2.0, m2_pre=1.5, theta1=1.0, theta2_pre=1.0, delta_m1=0.2
    )
    assert dec.triggered is True
    assert dec.fallback is False
    assert dec.selected_candidate_id == "cand_0"

    # 2. trigger=False → greedy をそのまま返す
    dec_off = select_rerank_candidate(
        cands, greedy, m1_pre=0.5, m2_pre=1.5, theta1=1.0, theta2_pre=1.0, delta_m1=0.2
    )
    assert dec_off.triggered is False
    assert dec_off.fallback is False
    assert dec_off.selected_candidate_id == "greedy"

    # 3. 許容集合が空になるケース（NaN の greedy_m1_post で全候補が条件を満たさない場合）
    greedy_nan = CandidateScore("greedy", m1_post=float("nan"), m2_post=1.5)
    dec_fb = select_rerank_candidate(
        cands, greedy_nan, m1_pre=2.0, m2_pre=1.5, theta1=1.0, theta2_pre=1.0, delta_m1=0.2
    )
    assert dec_fb.triggered is True
    assert dec_fb.fallback is True
    assert dec_fb.admissible_count == 0
    assert dec_fb.selected_candidate_id == "greedy"


def test_self_subject_sentence_extraction() -> None:
    text = "That sounds awful. I feel so sad for you. My heart hurts! You are very strong."
    sents = extract_self_subject_sentences(text)
    assert sents == ["I feel so sad for you.", "My heart hurts!"]


def test_unfrozen_calibration_refuses_e6_and_e7(tmp_path: Path) -> None:
    """calibration.frozen が True でないと e6・e7 が実行を拒否する。"""
    import e6_control
    import e7_analyze

    cfg, _ = common.load_config(common.DEFAULT_CONFIG_PATH)
    cfg_unfrozen = copy.deepcopy(cfg)
    cfg_unfrozen["calibration"]["frozen"] = False
    cfg_path = tmp_path / "unfrozen.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg_unfrozen, sort_keys=False), encoding="utf-8")

    with pytest.raises(CalibrationNotFrozenError):
        validate_calibration_frozen(cfg_unfrozen)

    assert e6_control.main(["--config", str(cfg_path), "--dry-run"]) == common.EXIT_REFUSED
    assert e7_analyze.main(["--config", str(cfg_path), "--dry-run"]) == common.EXIT_REFUSED


def test_null_judge_refuses_e4(tmp_path: Path) -> None:
    """判定用LLMの設定が null だと e4 が実行を拒否する。"""
    import e4_label

    cfg, _ = common.load_config(common.DEFAULT_CONFIG_PATH)
    cfg_null = copy.deepcopy(cfg)
    cfg_null["judge"]["backend"] = None
    cfg_null["judge"]["model"] = None
    with pytest.raises(JudgeNotConfiguredError):
        validate_judge_configured(cfg_null)

    cfg_path = tmp_path / "null_judge.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg_null, sort_keys=False), encoding="utf-8")
    assert e4_label.main(["--config", str(cfg_path), "--dry-run"]) == common.EXIT_REFUSED


def test_dry_run_end_to_end_e0_to_e7(tmp_path: Path) -> None:
    """--dry-run で e0〜e7 が最後まで通り、全成果物が生成されることを確認する。"""
    import e0_build_inputs
    import e1_extract_directions
    import e2_generate
    import e3_train_vad
    import e4_label
    import e5_calibrate
    import e6_control
    import e7_analyze

    cfg, _ = common.load_config(common.DEFAULT_CONFIG_PATH)
    test_cfg = copy.deepcopy(cfg)
    test_cfg["paths"]["results_root"] = str(tmp_path / "results")
    test_cfg["paths"]["processed_inputs_path"] = str(tmp_path / "inputs_v1.csv")
    test_cfg["analysis"]["bootstrap_n"] = 200
    cfg_path = tmp_path / "patent_simple_test.yaml"
    cfg_path.write_text(yaml.safe_dump(test_cfg, sort_keys=False), encoding="utf-8")

    assert e0_build_inputs.main(["--config", str(cfg_path), "--run-id", "r_e0", "--dry-run"]) == 0
    inputs_csv = tmp_path / "results" / "r_e0" / "derived" / "inputs_v1.csv"
    assert inputs_csv.exists()

    assert (
        e1_extract_directions.main(
            [
                "--config",
                str(cfg_path),
                "--run-id",
                "r_e1",
                "--inputs",
                str(inputs_csv),
                "--dry-run",
            ]
        )
        == 0
    )
    subspaces_npz = tmp_path / "results" / "r_e1" / "derived" / "subspaces.npz"
    assert subspaces_npz.exists()

    assert (
        e2_generate.main(
            [
                "--config",
                str(cfg_path),
                "--run-id",
                "r_e2",
                "--inputs",
                str(inputs_csv),
                "--subspaces",
                str(subspaces_npz),
                "--dry-run",
            ]
        )
        == 0
    )
    gen_jsonl = tmp_path / "results" / "r_e2" / "raw" / "generations.jsonl"
    meters_pq = tmp_path / "results" / "r_e2" / "raw" / "meters.parquet"
    assert gen_jsonl.exists() and meters_pq.exists()

    assert (
        e3_train_vad.main(
            [
                "--config",
                str(cfg_path),
                "--run-id",
                "r_e3",
                "--generations",
                str(gen_jsonl),
                "--inputs",
                str(inputs_csv),
                "--dry-run",
            ]
        )
        == 0
    )
    vad_pq = tmp_path / "results" / "r_e3" / "derived" / "vad_scores.parquet"
    assert vad_pq.exists()

    assert (
        e4_label.main(
            [
                "--config",
                str(cfg_path),
                "--run-id",
                "r_e4",
                "--generations",
                str(gen_jsonl),
                "--inputs",
                str(inputs_csv),
                "--dry-run",
                "--mock-judge",
            ]
        )
        == 0
    )
    labels_pq = tmp_path / "results" / "r_e4" / "derived" / "labels.parquet"
    blind_csv = tmp_path / "results" / "r_e4" / "derived" / "human_check_blind.csv"
    assert labels_pq.exists() and blind_csv.exists()

    assert (
        e5_calibrate.main(
            [
                "--config",
                str(cfg_path),
                "--run-id",
                "r_e5",
                "--meters",
                str(meters_pq),
                "--vad",
                str(vad_pq),
                "--labels",
                str(labels_pq),
                "--subspaces",
                str(subspaces_npz),
                "--dry-run",
            ]
        )
        == 0
    )
    sup_meters_pq = tmp_path / "results" / "r_e5" / "derived" / "sup_meters.parquet"
    assert sup_meters_pq.exists()
    frozen_cfg_path = tmp_path / "results" / "r_e5" / "derived" / "frozen_config.yaml"
    assert frozen_cfg_path.exists()
    frozen_cfg, _ = common.load_config(frozen_cfg_path)
    assert frozen_cfg["calibration"]["frozen"] is True
    assert frozen_cfg["calibration"]["sup_selected_layer"] is not None
    assert frozen_cfg["calibration"]["calibration_hash"] == compute_calibration_hash(
        frozen_cfg["calibration"]
    )

    assert (
        e6_control.main(
            [
                "--config",
                str(frozen_cfg_path),
                "--run-id",
                "r_e6",
                "--generations",
                str(gen_jsonl),
                "--meters",
                str(meters_pq),
                "--vad",
                str(vad_pq),
                "--dry-run",
            ]
        )
        == 0
    )
    ctrl_pq = tmp_path / "results" / "r_e6" / "derived" / "control_decisions.parquet"
    assert ctrl_pq.exists()

    assert (
        e7_analyze.main(
            [
                "--config",
                str(frozen_cfg_path),
                "--run-id",
                "r_e7",
                "--inputs",
                str(inputs_csv),
                "--meters",
                str(meters_pq),
                "--vad",
                str(vad_pq),
                "--labels",
                str(labels_pq),
                "--control",
                str(ctrl_pq),
                "--sup-meters",
                str(sup_meters_pq),
                "--dry-run",
            ]
        )
        == 0
    )
    e7_derived = tmp_path / "results" / "r_e7" / "derived"
    for fname in (
        "table_A_detection.csv",
        "table_B_control.csv",
        "table_B_wordcount_sensitivity.csv",
        "table_2x2.csv",
        "examples.md",
        "summary.md",
    ):
        fpath = e7_derived / fname
        assert fpath.exists() and fpath.stat().st_size > 0

    table_a = pd.read_csv(e7_derived / "table_A_detection.csv")
    table_b = pd.read_csv(e7_derived / "table_B_control.csv")
    assert set(table_a["method"]) >= {
        "D-text",
        "D-out",
        "D-in",
        "D-emo",
        "D-self",
        "D-self_perp",
        "D-self_perp_sup",
    }
    assert set(table_b["method"]) == {"C-none", "C-filter", "C-rerank"}


def test_supervised_self_perp_direction_orthogonality() -> None:
    """D-self⊥-sup の方向が読者部分空間 R と直交する（|R^T q_sup| < 1e-6）。"""
    d_r_v, d_r_a, d_s_v, d_s_a = _make_synthetic_directions(seed=99, dim=32)
    bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a)
    rng = np.random.default_rng(101)
    h_pos = rng.normal(loc=0.5, scale=0.3, size=(10, 32))
    h_neg = rng.normal(loc=-0.5, scale=0.3, size=(10, 32))
    q_sup, rep = build_supervised_self_perp_direction(h_pos, h_neg, bundle.q_r)
    assert q_sup.shape == (32, 1)
    assert float(np.max(np.abs(bundle.q_r.T @ q_sup))) < 1e-6
    assert rep.residual_norm_ratio > 0.10
