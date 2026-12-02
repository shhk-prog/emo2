"""多モデル本実験設定(42 YAML)・Base モデル(plain 境界正準化)・G3 承認補助のテスト。CPU のみ。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import u0_config as cfgmod
import u0_fixtures as fx  # noqa: F401
import u0_multimodel as umm
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MULTI_DIR = PROJECT_ROOT / "configs" / "rebuttal_multimodel"
EXPECTED_MODELS = (
    "llama_instruct",
    "gemma_instruct",
    "olmo_instruct",
    "qwen_base",
    "llama_base",
    "gemma_base",
    "olmo_base",
)


def test_u0_model_and_synthetic_sha256_remain_unchanged():
    """E1/E2 が固定している u0_model.py と u0_synthetic.py の SHA-256 を変更していないこと。"""
    e1 = yaml.safe_load((PROJECT_ROOT / "configs/future_e1_positive_control.yaml").read_text())
    pinned = e1["spec"]["upstream_api"]["files"]
    for rel_path, meta in pinned.items():
        actual = hashlib.sha256((PROJECT_ROOT / rel_path).read_bytes()).hexdigest()
        assert actual == meta["sha256"], f"{rel_path} の SHA-256 が変化した"


def test_all_42_multimodel_configs_exist_and_pass_preflight():
    """7 モデル × G2〜G7 = 42 本の YAML が存在し、iag-03 固定・pad_to=320 で preflight を通る。"""
    import g2_positive_control as g2
    import g3_independent_gate as g3
    import g4_free_generation as g4
    import g5_e4_redesign as g5
    import g6_sensitivity as g6
    import g7_necessity as g7

    env = {"SLURM_JOB_ID": "999999"}
    probe = lambda _dev: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731

    files = sorted(MULTI_DIR.glob("*.yaml"))
    assert len(files) == 42

    for key in EXPECTED_MODELS:
        is_base = key.endswith("_base")
        for g in ("g2", "g3", "g4", "g5", "g6", "g7"):
            p = MULTI_DIR / f"{g}_{key}.yaml"
            assert p.is_file(), f"missing {p}"
            cfg, _ = cfgmod.load_config(p)
            assert cfg["experiment"]["environment_pin"] == {
                "host": "iag-03",
                "gpu_name": "NVIDIA H100 NVL",
            }
            assert umm.resolve_prompt_format(cfg["spec"]) == ("plain" if is_base else "chat")
            if g != "g4":
                assert cfg["spec"]["numerics"] == {"capture_mode": "batch_aligned", "pad_to": 320}
            cfg = cfgmod.with_runtime(
                cfg,
                {
                    "device": "cuda:0",
                    "batch_size": 81,
                    "run_kind": "production",
                    "approval_ref": "test-approval",
                },
            )
            if g == "g2":
                rep = g2.preflight_report(
                    cfg, "production", "test-approval", environ=env, env_probe=probe
                )
            elif g == "g3":
                cfg = cfgmod.with_runtime(cfg, {"phase": "discovery"})
                rep = g3.preflight_report(
                    cfg, "production", "discovery", "test-approval", environ=env, env_probe=probe
                )
            elif g == "g4":
                rep = g4.preflight_report(
                    cfg, "production", "test-approval", environ=env, env_probe=probe
                )
            elif g == "g5":
                rep = g5.preflight_report(
                    cfg, "production", "test-approval", environ=env, env_probe=probe
                )
            elif g == "g6":
                cfg = cfgmod.with_runtime(cfg, {"phase": "discovery"})
                rep = g6.preflight_report(
                    cfg,
                    "production",
                    "test-approval",
                    phase="discovery",
                    environ=env,
                    env_probe=probe,
                )
            else:
                rep = g7.preflight_report(
                    cfg, "production", "test-approval", environ=env, env_probe=probe
                )
            assert rep["ready"] is True, f"{p.name}: {rep['problems']}"


def test_resolve_prompt_format_defaults_and_validation():
    assert umm.resolve_prompt_format({"model": {"variant": "instruct"}}) == "chat"
    assert umm.resolve_prompt_format({"model": {"variant": "base"}}) == "plain"
    assert (
        umm.resolve_prompt_format({"model": {"variant": "base", "prompt_format": "chat"}}) == "chat"
    )
    with pytest.raises(ValueError):
        umm.resolve_prompt_format({"model": {"variant": "base", "prompt_format": "invalid"}})


@pytest.mark.parametrize("family", ["qwen", "llama", "gemma", "olmo"])
def test_format_aware_engine_plain_prepare_on_all_base_tokenizers(family):
    """全 4 Base モデルの実トークナイザで plain の prompt_end / pre_V / pre_A が成立する。"""
    from transformers import AutoTokenizer

    from affective_empathy_eval.models.registry import get_registry

    reg = get_registry(str(PROJECT_ROOT / "configs/models.yaml"), "primary_small")
    spec = reg.get_family(family).get_model_spec("base")
    tok = AutoTokenizer.from_pretrained(
        spec.model_id, revision=spec.revision, local_files_only=True, trust_remote_code=True
    )
    bundle = SimpleNamespace(
        tokenizer=tok,
        model=None,
        adapter=None,
        device="cpu",
        dtype="float32",
        model_id=spec.model_id,
        revision=spec.revision,
    )
    eng = umm.FormatAwareHFEngine(bundle, layer=0, format_type="plain")
    text = "She watched the quiet harbor as the evening light faded."
    p_end = eng.prepare(text, "self", "prompt_end")
    p_v = eng.prepare(text, "self", "pre_V")
    p_a = eng.prepare(text, "self", "pre_A")
    assert p_end.pos == p_v.joint["cand_start"] - 1
    assert p_v.pos >= p_v.joint["cand_start"]
    assert p_a.pos > p_v.pos
    assert eng.model_info()["prompt_format"] == "plain"
    assert eng.model_info()["greedy_sdpa_backend"] == "MATH"


def test_format_aware_engine_generate_greedy_enables_and_restores_determinism():
    """generate_greedy は生成中のみ deterministic を有効化し、終了後に元へ復元する。"""
    import torch

    seen: dict[str, object] = {}

    class DummyModel:
        def generate(self, **kwargs):
            seen["det_inside"] = torch.are_deterministic_algorithms_enabled()
            seen["do_sample"] = kwargs.get("do_sample")
            inp = kwargs["input_ids"]
            return torch.cat([inp, torch.tensor([[10, 11]], dtype=torch.long)], dim=1)

    class DummyTok:
        eos_token_id = 2
        chat_template = ""

        def __len__(self):
            return 100

        def decode(self, ids, skip_special_tokens=True):
            return '{"valence":5,"arousal":5}'

    bundle = SimpleNamespace(
        tokenizer=DummyTok(),
        model=DummyModel(),
        adapter=None,
        device="cpu",
        dtype="float32",
        model_id="dummy",
        revision="rev",
    )
    eng = umm.FormatAwareHFEngine(bundle, layer=0, format_type="chat")
    prep = SimpleNamespace(
        enc={
            "input_ids": torch.tensor([[1, 2, 3]], dtype=torch.long),
            "attention_mask": torch.ones((1, 3), dtype=torch.long),
        }
    )
    prev = torch.are_deterministic_algorithms_enabled()
    out = eng.generate_greedy(prep, max_new_tokens=10)
    assert out == '{"valence":5,"arousal":5}'
    assert seen["det_inside"] is True
    assert seen["do_sample"] is False
    assert torch.are_deterministic_algorithms_enabled() == prev


def test_build_g3_approval_rejects_base_config_and_builds_valid_block(tmp_path):
    """build_g3_approval の承認ブロック生成と基準 config 上書き拒否を検証する。"""
    import build_g3_approval as bga

    # 基準設定の上書きは必ず拒否
    with pytest.raises(ValueError):
        bga.apply_to_config(PROJECT_ROOT / "configs/rebuttal_g3.yaml", {})

    # 既存の完了済み Qwen G2 / G3 Discovery を読み取り専用で検証
    disc_dir = PROJECT_ROOT / "results/rebuttal/g3_independent_gate/g3_disc_prod_001"
    g2_verdict = (
        PROJECT_ROOT / "results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json"
    )
    if disc_dir.is_dir() and g2_verdict.is_file():
        block = bga.build_approval_block(
            discovery_run=disc_dir,
            g2_verdict_path=g2_verdict,
            g3_run_id="g3_test_conf_001",
            approval_ref="test-ref-001",
        )
        assert block["g2_additional_approval"]["g3_run_id"] == "g3_test_conf_001"
        assert block["g2_additional_approval"]["source_g2_run_id"] == "g2_qwen_prod_001"
        # コピーした YAML への apply が spec を壊さないこと
        dst = tmp_path / "g3_dummy.yaml"
        dst.write_text(
            (MULTI_DIR / "g3_llama_instruct.yaml").read_text(encoding="utf-8"), encoding="utf-8"
        )
        before_spec = yaml.safe_load(dst.read_text(encoding="utf-8"))["spec"]
        bga.apply_to_config(dst, block)
        after = yaml.safe_load(dst.read_text(encoding="utf-8"))
        assert after["spec"] == before_spec
        assert json.dumps(
            after["upstream"]["g2_additional_approval"], sort_keys=True
        ) == json.dumps(block["g2_additional_approval"], sort_keys=True)
