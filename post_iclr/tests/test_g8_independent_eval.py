"""G8 独立新規データ評価スクリプト(g8_independent_eval.py)のテスト。CPU のみ。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import g6_sensitivity as g6
import g7_necessity as g7
import g8_data_tools as g8data
import g8_independent_eval as g8eval
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx  # noqa: F401
import u0_gates as gates
import u0_model as um
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
U0_CFG = yaml.safe_load((PROJECT_ROOT / "configs/rebuttal_u0.yaml").read_text(encoding="utf-8"))


def _make_frozen_g8_dir(tmp_path, n_pairs: int = 32):
    """テスト用の freeze 済み G8 データディレクトリを作成する。"""
    world = g6.synthetic_world(n_pairs)
    df = pd.DataFrame(
        {
            "pair_id": world["pair_id"].astype(str),
            "emotion": world["target_emotion_aff"].astype(str),
            "domain": 1,
            "domain_label": "d1",
            "creator": "author_a",
            "text_aff": world["text_aff"].astype(str),
            "text_neu": world["text_neu"].astype(str),
            "eval_split": world["eval_split"].astype(str),
        }
    )
    ddir = tmp_path / "g8_data"
    ddir.mkdir()
    pairs_p = ddir / "g8_pairs.csv"
    df.to_csv(pairs_p, index=False)
    split_doc = {
        "rule": "alternate",
        "discovery": sorted(df.loc[df["eval_split"] == "discovery", "pair_id"]),
        "confirmation": sorted(df.loc[df["eval_split"] == "confirmation", "pair_id"]),
        "split_sha256": g8data.split_hash(df),
    }
    (ddir / "g8_split.json").write_text(json.dumps(split_doc, indent=2), encoding="utf-8")
    manifest = {
        "frozen": True,
        "n_pairs": len(df),
        "dataset_sha256": g8data.dataset_hash(df),
        "split_sha256": g8data.split_hash(df),
        "pairs_csv_sha256": g8data.sha256_file(pairs_p),
    }
    (ddir / "g8_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return ddir, df


def _load_stage_cfg(stage: int):
    p = PROJECT_ROOT / f"configs/rebuttal_g8_eval_stage{stage}.yaml"
    cfg, _ = cfgmod.load_config(p)
    return cfg, str(p.relative_to(PROJECT_ROOT))


def test_stage1_and_stage2_configs_load_and_reject_unfrozen_data():
    cfg1, _ = _load_stage_cfg(1)
    cfg2, _ = _load_stage_cfg(2)
    assert cfg1["spec"]["stage"] == "stage1"
    assert cfg2["spec"]["stage"] == "stage2"
    assert (
        cfg2["spec"]["model"]["expected_chat_template_sha256"]
        == "5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4"
    )
    # まだ freeze されていない g8/data に対しては G8EvalError で拒否する
    with pytest.raises(g8eval.G8EvalError):
        g8eval.verify_frozen_g8_data(cfg1["spec"], base=PROJECT_ROOT)


def test_verify_frozen_g8_data_detects_tampering(tmp_path):
    ddir, df = _make_frozen_g8_dir(tmp_path, n_pairs=32)
    cfg, _ = _load_stage_cfg(1)
    cfg["spec"]["data"].update(
        {
            "g8_data_dir": str(ddir),
            "pairs_csv": str(ddir / "g8_pairs.csv"),
            "split_json": str(ddir / "g8_split.json"),
            "manifest_json": str(ddir / "g8_manifest.json"),
            "expected_n_discovery": int((df["eval_split"] == "discovery").sum()),
            "expected_n_confirmation": int((df["eval_split"] == "confirmation").sum()),
        }
    )
    loaded = g8eval.verify_frozen_g8_data(cfg["spec"], base=tmp_path)
    assert len(loaded["df"]) == 32
    assert "target_emotion_aff" in loaded["df"].columns

    # 1 文字改ざんすると必ず拒否される
    p = ddir / "g8_pairs.csv"
    p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(g8eval.G8EvalError):
        g8eval.verify_frozen_g8_data(cfg["spec"], base=tmp_path)


def test_chat_template_sha256_mismatch_refuses():
    cfg2, _ = _load_stage_cfg(2)

    class DummyEngine:
        def model_info(self):
            return {"chat_template_sha256": "0" * 64}

    with pytest.raises(g8eval.G8EvalError):
        g8eval.verify_chat_template_sha256(DummyEngine(), cfg2["spec"])


def test_stage2_scale_3b_registry_and_chat_template_sha256():
    """Stage 2 (scale_3b / Llama-3.2-3B) の revision 解決と chat_template SHA-256 を検証。"""
    import hashlib

    from transformers import AutoTokenizer

    from affective_empathy_eval.models.registry import get_registry

    cfg2, _ = _load_stage_cfg(2)
    m = cfg2["spec"]["model"]
    reg = get_registry(str(PROJECT_ROOT / m["models_config"]), m["model_set"])
    spec = reg.get_family(m["family"]).get_model_spec(m["variant"])
    fam_cfg = reg.get_family_by_model_id(spec.model_id)
    assert fam_cfg is not None
    assert spec.model_id == "meta-llama/Llama-3.2-3B-Instruct"
    assert spec.revision == "0cb88a4f764b7a12671c53f0838cd831a0843b95"
    tok = AutoTokenizer.from_pretrained(
        spec.model_id, revision=spec.revision, local_files_only=True, trust_remote_code=True
    )
    sha = hashlib.sha256(str(getattr(tok, "chat_template", "") or "").encode("utf-8")).hexdigest()
    assert sha == m["expected_chat_template_sha256"]


def test_cpu_end_to_end_discovery_confirmation_and_stage2_gate(tmp_path):
    """Discovery -> Confirmation(選択あり) -> Stage 2 ゲートの一連の流れを CPU で検証する。"""
    ddir, df = _make_frozen_g8_dir(tmp_path, n_pairs=32)
    cfg1, cfg1_rel = _load_stage_cfg(1)
    cfg1["spec"]["data"].update(
        {
            "g8_data_dir": str(ddir),
            "pairs_csv": str(ddir / "g8_pairs.csv"),
            "split_json": str(ddir / "g8_split.json"),
            "manifest_json": str(ddir / "g8_manifest.json"),
            "expected_n_discovery": int((df["eval_split"] == "discovery").sum()),
            "expected_n_confirmation": int((df["eval_split"] == "confirmation").sum()),
        }
    )
    cfg1["spec"]["stats"]["bootstrap"]["n_boot"] = 50  # テスト高速化
    u0_tmp = {
        **U0_CFG,
        "protection": {"roots": [], "excluded": [], "small_file_suffixes": [".json"]},
    }
    eng = g7.AblationSyntheticEngine(
        layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(cfg1["spec"])
    )
    args_d = SimpleNamespace(
        config=cfg1_rel,
        run_kind="cpu_test",
        phase="discovery",
        discovery_run_dir=None,
        stage1_run_dir=None,
        run_id="g8_s1_disc_cpu",
        approval_ref=None,
        device="cpu",
        batch_size=81,
        output_root=str(tmp_path / "out"),
    )
    out_d = g8eval.execute(cfg1, args_d, engine=eng, u0_cfg=u0_tmp, base=tmp_path)
    sel = json.loads((out_d / "selection.json").read_text(encoding="utf-8"))
    assert sel["selected"] is not None
    assert (out_d / "sensitivity_results_table.csv").is_file()
    assert (out_d / "necessity_results_table.csv").is_file()

    # Confirmation を実行
    cfg1_c = yaml.safe_load(yaml.safe_dump(cfg1))
    cfg1_c["upstream"]["discovery_run"] = str(out_d)
    args_c = SimpleNamespace(
        **{**vars(args_d), "phase": "confirmation", "run_id": "g8_s1_conf_cpu"}
    )
    out_c = g8eval.execute(cfg1_c, args_c, engine=eng, u0_cfg=u0_tmp, base=tmp_path)
    sum_c = json.loads((out_c / "summary.json").read_text(encoding="utf-8"))
    assert sum_c["g8_final"]["selected_config_id"] == sel["selected"]

    # Stage 1 ゲート: stage1_gate_passed=True なら通る、False なら拒否される
    if sum_c["g8_final"]["stage1_gate_passed"]:
        gate = g8eval.load_stage1_gate(out_c)
        assert gate["run_id"] == "g8_s1_conf_cpu"
    else:
        with pytest.raises(gates.GateError):
            g8eval.load_stage1_gate(out_c)

    # 強制的に stage1_gate_passed=False にしたコピーでは Stage 2 ゲートが必ず拒否することを確認
    fake_fail = tmp_path / "fake_s1_fail"
    fake_fail.mkdir()
    m_doc = json.loads((out_c / "manifest.json").read_text(encoding="utf-8"))
    (fake_fail / "manifest.json").write_text(json.dumps(m_doc), encoding="utf-8")
    bad_sum = dict(sum_c)
    bad_sum["g8_final"] = {**sum_c["g8_final"], "stage1_gate_passed": False}
    (fake_fail / "summary.json").write_text(json.dumps(bad_sum), encoding="utf-8")
    with pytest.raises(gates.GateError) as exc:
        g8eval.load_stage1_gate(fake_fail)
    assert exc.value.code == "stage1_not_established"
    assert hashlib.sha256((out_c / "manifest.json").read_bytes()).hexdigest()
