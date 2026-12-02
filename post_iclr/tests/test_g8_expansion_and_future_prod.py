"""G8 多モデル拡張（12 YAML）と Future E1〜E3 本番実行準備の CPU 検証テスト。

GPU・モデル重み・ネットワークは使わず、設定・保護検査・role フィルタ・事前登録整合性を検証する。
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts" / "future", ROOT / "scripts" / "rebuttal"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import e1_gate_calibration as cal  # noqa: E402
import e1_positive_control as pc  # noqa: E402
import e1_stimulus_split as split  # noqa: E402
import e2_state_space as e2  # noqa: E402
import e3_preflight as e3  # noqa: E402
import g7_necessity as g7  # noqa: E402
import g8_independent_eval as g8  # noqa: E402
import u0_model as um  # noqa: E402

from affective_empathy_eval import future_prereg as fp  # noqa: E402
from affective_empathy_eval import future_runs as fr  # noqa: E402

U0_CFG = yaml.safe_load((ROOT / "configs" / "rebuttal_u0.yaml").read_text(encoding="utf-8"))

G8_EXPANSION_TAGS = ("llama1b", "gemma1b", "olmo1b", "qwen3b", "qwen7b", "llama8b")
G8_DATASETS = ("emobank", "goemotions")


# =========================================================================== 1. G8 拡張 12 YAML
@pytest.mark.parametrize("dataset", G8_DATASETS)
@pytest.mark.parametrize("tag", G8_EXPANSION_TAGS)
def test_g8_expansion_configs_are_wellformed_and_pinned(dataset: str, tag: str) -> None:
    cfg_path = ROOT / "g8" / "configs" / f"g8_{dataset}_stage2_{tag}.yaml"
    assert cfg_path.is_file(), f"missing: {cfg_path}"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert cfg["experiment_id"] == "g8"
    spec = cfg["spec"]
    assert spec["stage"] == "stage2"
    model = spec["model"]
    assert model["prompt_format"] == "chat"
    assert len(str(model["expected_chat_template_sha256"])) == 64
    assert spec["numerics"]["pad_to"] == 320
    # sites の相対深度整合性（単層が窓の中央、0 <= layer < n_layers）
    n_layers = spec["sites"]["n_layers"]
    single = spec["sites"]["layers"]["single"]
    window = spec["sites"]["layers"]["window"]
    assert len(single) == 1
    assert 0 <= single[0] < n_layers
    assert single[0] in window
    assert all(0 <= li < n_layers for li in window)
    # 凍結済みデータセット参照が存在し整合する
    loaded = g8.verify_frozen_g8_data(spec, base=ROOT)
    df = loaded["df"]
    assert int((df["eval_split"] == "discovery").sum()) == 96
    assert int((df["eval_split"] == "confirmation").sum()) == 96


def test_g8_expansion_cpu_test_end_to_end(tmp_path: Path) -> None:
    cfg_rel = "g8/configs/g8_emobank_stage2_qwen3b.yaml"
    cfg = yaml.safe_load((ROOT / cfg_rel).read_text(encoding="utf-8"))
    assert (
        cfg["spec"]["model"]["expected_chat_template_sha256"]
        == "cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f"
    )
    cfg["spec"]["stats"]["bootstrap"]["n_boot"] = 50
    s1_dir = ROOT / "results" / "rebuttal" / "g8_independent_eval" / "g8_emobank_s1_conf_001"
    assert s1_dir.is_dir()
    u0_tmp = {
        **U0_CFG,
        "protection": {"roots": [], "excluded": [], "small_file_suffixes": [".json"]},
    }
    eng = g7.AblationSyntheticEngine(
        layer=26,
        n_layers=36,
        peak_layer=26,
        numerics=um.Numerics.from_spec(cfg["spec"]),
    )
    cfg["spec"]["model"]["expected_chat_template_sha256"] = eng.model_info()["chat_template_sha256"]
    args = SimpleNamespace(
        config=cfg_rel,
        run_kind="cpu_test",
        phase="discovery",
        discovery_run_dir=None,
        stage1_run_dir=str(s1_dir),
        run_id="g8_exp_cpu_disc_001",
        approval_ref=None,
        device="cpu",
        batch_size=81,
        output_root=str(tmp_path / "out"),
    )
    out_d = g8.execute(cfg, args, engine=eng, u0_cfg=u0_tmp, base=ROOT)
    mf = json.loads((out_d / "manifest.json").read_text(encoding="utf-8"))
    assert mf["status"] == "completed"
    assert (out_d / "selection.json").is_file()


# ===================================================================== 2. FutureRun 保護修正
def test_future_run_excludes_own_out_dir_from_protect_roots(tmp_path: Path) -> None:
    """output_root が protect_roots 配下でも自身の出力を誤検知せず、外部改変は検知する。"""
    results_dir = tmp_path / "results"
    existing = results_dir / "existing_keep.txt"
    existing.parent.mkdir(parents=True)
    existing.write_text("immutable", encoding="utf-8")

    # 正常系: 外部ファイルは不変、自身の out_dir に書き込む
    run1 = fr.FutureRun(
        results_dir / "future",
        "e1_positive_control",
        "e1_ok_001",
        experiment_id="e1",
        run_kind="production",
    )
    run1.start(
        spec_hash="h",
        approval_ref="decision_log:test20261124",
        slurm_job_id="99999",
        protect_roots=[results_dir],
        upstream_api={"files": {}},
    )
    run1.write_text("records.csv", "a,b\n1,2\n")
    run1.finish("completed")
    assert fr.is_usable_result(run1.out_dir)

    # 異常系: 保護対象の外部ファイルが書き換わったら必ず failed になる
    run2 = fr.FutureRun(
        results_dir / "future",
        "e1_positive_control",
        "e1_bad_001",
        experiment_id="e1",
        run_kind="production",
    )
    run2.start(
        spec_hash="h",
        approval_ref="decision_log:test20261124",
        slurm_job_id="99999",
        protect_roots=[results_dir],
        upstream_api={"files": {}},
    )
    existing.write_text("tampered!", encoding="utf-8")
    run2.finish("completed")
    mf2 = json.loads((run2.out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert mf2["status"] == "failed"
    assert str(existing) in mf2["protection_check"]["changed"]


# =========================================================================== 3. E1 role フィルタ
def test_e1_filter_pairs_by_ids_role_matches_reverify_independence(tmp_path: Path) -> None:
    pairs = pc.synthetic_pairs(6, seed=11)
    cal_p, ev_p = pairs[:3], pairs[3:]
    ids_path = tmp_path / "ids.csv"
    ids_path.write_bytes(split.ids_file_bytes(cal_p, ev_p))

    got_cal = pc.filter_pairs_by_ids_role(pairs, ids_path, "calibration")
    got_ev = pc.filter_pairs_by_ids_role(pairs, ids_path, "evaluation")
    assert [p["pair_id"] for p in got_cal] == sorted(p["pair_id"] for p in cal_p)
    assert [p["pair_id"] for p in got_ev] == sorted(p["pair_id"] for p in ev_p)
    assert set(p["pair_id"] for p in got_cal).isdisjoint(p["pair_id"] for p in got_ev)

    # 存在しない phase は拒否
    with pytest.raises(fp.PreregError):
        pc.filter_pairs_by_ids_role(pairs, ids_path, "unknown_phase")

    # 欠損 pair_id も拒否
    with pytest.raises(fp.PreregError):
        pc.filter_pairs_by_ids_role(pairs[:2], ids_path, "evaluation")


# ===================================================================== 4. E1/E2/E3 本番準備確認
def test_future_e1_prod_config_and_frozen_split_are_preregistered() -> None:
    cfg_path = ROOT / "future" / "configs" / "e1_positive_control_prod.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    sh = fp.spec_hash(cfg["spec"])
    fp.require_prereg_row(ROOT / cfg["experiment"]["decision_log"], "e1", sh)

    ids_path = ROOT / "results" / "future" / "e1_stimulus_split" / "e1_split_001" / "ids.csv"
    indep_path = (
        ROOT / "results" / "future" / "e1_stimulus_split" / "e1_split_001" / "independence.json"
    )
    assert ids_path.is_file() and indep_path.is_file()
    fp.require_stimuli_frozen(ids_path, ROOT / cfg["experiment"]["decision_log"])
    indep = json.loads(indep_path.read_text(encoding="utf-8"))
    assert indep["independent"] is True

    # 上流 API 固定チェック（u0_model.py / u0_synthetic.py が無改変であること）
    rep = fp.check_upstream_api(cfg["spec"]["upstream_api"], ROOT)
    assert rep["matches"] is True

    # role フィルタ結果が 96 / 96 に分かれ、reverify_from_files で verified=True になること
    stim_csv = ROOT / "future" / "data" / "e1_goemotions_192.csv"
    prov_json = ROOT / "future" / "data" / "e1_goemotions_192_provenance.json"
    all_pairs = pc.load_pairs_csv(stim_csv)
    cal_pairs = pc.filter_pairs_by_ids_role(all_pairs, ids_path, "calibration")
    ev_pairs = pc.filter_pairs_by_ids_role(all_pairs, ids_path, "evaluation")
    assert len(cal_pairs) == 96 and len(ev_pairs) == 96
    reverified = cal.reverify_from_files(
        cfg,
        indep,
        cal_pairs,
        ev_pairs,
        stimuli_csv=str(stim_csv),
        ids_csv=str(ids_path),
        provenance_json=str(prov_json),
    )
    assert reverified["verified"] is True and reverified["independent"] is True


def test_future_e2_prod_config_and_controls_are_preregistered() -> None:
    cfg_path = ROOT / "future" / "configs" / "e2_state_space_prod.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    sh = fp.spec_hash(cfg["spec"])
    fp.require_prereg_row(ROOT / cfg["experiment"]["decision_log"], "e2", sh)

    rep = fp.check_upstream_api(cfg["spec"]["upstream_api"], ROOT)
    assert rep["matches"] is True

    ctl_path = ROOT / "results" / "future" / "e2_null_controls" / "e2_ctl_001" / "controls.json"
    assert ctl_path.is_file()
    ctl = json.loads(ctl_path.read_text(encoding="utf-8"))
    assert len(ctl["texts"]) == 200
    assert fr.is_usable_result(ctl_path.parent)

    # G1 再利用互換性（qwen base / instruct）
    pair_ids = e2.aipsy_pair_ids(ROOT / cfg["experiment"]["stimuli_path"])
    for var in ("instruct", "base"):
        res = e2.check_g1(cfg, var, pair_ids)
        assert res["reusable"] is True, res["mismatches"]


def test_future_e3_scale_3b_preflight_passes() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "future_e3_scale.yaml").read_text(encoding="utf-8"))
    models = yaml.safe_load((ROOT / "configs" / "models.yaml").read_text(encoding="utf-8"))
    res = e3.preflight(
        cfg,
        models,
        model_sets=["scale_3b"],
        families=["qwen", "llama"],
        stages=["behavioral", "v1"],
    )
    assert len(res["commands"]) == 8
    assert res["model_sets"]["scale_3b"]["output_root"] == "results/ablation/scale_3b"


def test_upstream_pinned_files_unchanged() -> None:
    """u0_model.py・u0_synthetic.py の SHA-256 が固定値と完全一致すること。"""
    u0m = hashlib.sha256((ROOT / "scripts/rebuttal/u0_model.py").read_bytes()).hexdigest()
    u0s = hashlib.sha256((ROOT / "scripts/rebuttal/u0_synthetic.py").read_bytes()).hexdigest()
    assert u0m == "9eae248d17fcc9fe876792476769e21913c3d7df20aba3b632a5ce8d4be71a9e"
    assert u0s == "34dde4a49d1188b68c9d1431d3ec1e17c37e56acafaeaa5970609afd97ce34d8"


def test_run_py_isolates_scale_3b_outputs_from_primary_iclr_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """scale_3b の behavioral / v1 出力が results/ablation/scale_3b/ へ隔離されること。"""
    from affective_empathy_eval import run as runner

    captured_beh: list[list[str]] = []
    captured_v1: list[list[str]] = []

    args_base = SimpleNamespace(
        models_config="configs/models.yaml",
        model_set="scale_3b",
        family="qwen",
        base_model=None,
        instruct_model=None,
        device="cuda:0",
        dry_run=False,
        max_samples=None,
        batch_size=None,
        force=False,
        all_layers=False,
    )

    monkeypatch.setattr(runner, "run_command", lambda cmd: captured_beh.append(list(cmd)))
    runner.run_behavioral(args_base, "python")
    assert len(captured_beh) == 6  # 2 variants * (emobank + aipsy) + 2 summaries
    for cmd in captured_beh:
        assert "--out-dir" in cmd, cmd
        out_val = cmd[cmd.index("--out-dir") + 1]
        assert out_val.startswith("results/ablation/scale_3b/"), out_val
        assert not out_val.startswith("behavioral/results"), out_val
        if "--input-dir" in cmd:
            in_val = cmd[cmd.index("--input-dir") + 1]
            assert in_val.startswith("results/ablation/scale_3b/"), in_val

    monkeypatch.setattr(runner, "run_command", lambda cmd: captured_v1.append(list(cmd)))
    runner.run_v1(args_base, "python")
    assert len(captured_v1) >= 11  # 2 variants * 5 scripts + 1 summary
    for cmd in captured_v1:
        assert "--out-dir" in cmd, cmd
        out_val = cmd[cmd.index("--out-dir") + 1]
        assert out_val.startswith("results/ablation/scale_3b/"), out_val
        assert not out_val.startswith("v1/results"), out_val
        if "run_phase_c.py" in cmd[1]:
            assert "--cache-dir" in cmd
            assert cmd[cmd.index("--cache-dir") + 1] == "results/ablation/scale_3b/cache"
        if "summarize_phase_c.py" in cmd[1]:
            assert "--model-set" in cmd and cmd[cmd.index("--model-set") + 1] == "scale_3b"
            assert cmd[cmd.index("--input-dir") + 1].startswith("results/ablation/scale_3b/")
