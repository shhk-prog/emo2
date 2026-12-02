"""Tests for --chat-template-date pinning across V1 Phase C, E6, and run.py."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest

from affective_empathy_eval import run as runner

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _RecordingTokenizer:
    def __init__(self, reject_system: bool = False):
        self.reject_system = reject_system
        self.calls: list[dict[str, Any]] = []

    def apply_chat_template(self, messages, **kwargs):
        self.calls.append({"messages": messages, "kwargs": dict(kwargs)})
        if self.reject_system and any(m.get("role") == "system" for m in messages):
            raise ValueError("system role unsupported")
        ds = kwargs.get("date_string", "<default>")
        return f"TEMPLATE(n={len(messages)},date={ds})"


@pytest.mark.parametrize(
    ("mod_name", "rel_path"),
    [
        ("run_phase_c_mod", "v1/primary/run_phase_c.py"),
        ("run_e6_mod", "v1/primary/phase_c/run_e6_specialization.py"),
    ],
)
def test_format_prompt_chat_template_date_behavior(mod_name: str, rel_path: str) -> None:
    mod = _load_module(mod_name, rel_path)

    # 1) Default (None): does not pass date_string kwarg (strict backward compatibility)
    tok_default = _RecordingTokenizer()
    out_default = mod.format_prompt(tok_default, "hello", "reader", is_instruct=True)
    assert out_default == "TEMPLATE(n=2,date=<default>)"
    assert "date_string" not in tok_default.calls[0]["kwargs"]

    # 2) Explicit chat_template_date: passes date_string kwarg
    tok_pinned = _RecordingTokenizer()
    out_pinned = mod.format_prompt(
        tok_pinned,
        "hello",
        "self",
        is_instruct=True,
        chat_template_date="30 Nov 2026",
    )
    assert out_pinned == "TEMPLATE(n=2,date=30 Nov 2026)"
    assert tok_pinned.calls[0]["kwargs"]["date_string"] == "30 Nov 2026"

    # 3) Fallback without system role still preserves date_string
    tok_fallback = _RecordingTokenizer(reject_system=True)
    out_fb = mod.format_prompt(
        tok_fallback,
        "hello",
        "reader",
        is_instruct=True,
        chat_template_date="30 Nov 2026",
    )
    assert out_fb == "TEMPLATE(n=1,date=30 Nov 2026)"
    assert len(tok_fallback.calls) == 2
    assert tok_fallback.calls[1]["kwargs"]["date_string"] == "30 Nov 2026"

    # 4) Base model (is_instruct=False): never calls apply_chat_template
    tok_base = _RecordingTokenizer()
    out_base = mod.format_prompt(
        tok_base,
        "hello",
        "reader",
        is_instruct=False,
        chat_template_date="30 Nov 2026",
    )
    assert tok_base.calls == []
    assert "Output:\n" in out_base


def test_run_v1_propagates_chat_template_date_only_to_phase_c_and_e6(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded_cmds: list[list[str]] = []
    monkeypatch.setattr(runner, "run_command", lambda cmd: recorded_cmds.append(list(cmd)))

    args_with_date = SimpleNamespace(
        model_set="scale_3b",
        family="llama",
        base_model=None,
        instruct_model=None,
        device="cuda:0",
        dry_run=False,
        max_samples=None,
        force=False,
        all_layers=False,
        chat_template_date="30 Nov 2026",
    )
    runner.run_v1(args_with_date, "python")

    phase_c_cmds = [c for c in recorded_cmds if c[1] == "v1/primary/run_phase_c.py"]
    e6_cmds = [c for c in recorded_cmds if c[1] == "v1/primary/phase_c/run_e6_specialization.py"]
    phase_ab_scripts = ("v1/primary/run_phase_a.py", "v1/primary/run_phase_b.py")
    phase_ab_cmds = [c for c in recorded_cmds if c[1] in phase_ab_scripts]

    assert len(phase_c_cmds) == 2
    assert len(e6_cmds) == 2
    for cmd in phase_c_cmds + e6_cmds:
        idx = cmd.index("--chat-template-date")
        assert cmd[idx + 1] == "30 Nov 2026"
    for cmd in phase_ab_cmds:
        assert "--chat-template-date" not in cmd

    # Unset -> flag omitted everywhere
    recorded_cmds.clear()
    args_no_date = SimpleNamespace(**{**vars(args_with_date), "chat_template_date": None})
    runner.run_v1(args_no_date, "python")
    for cmd in recorded_cmds:
        assert "--chat-template-date" not in cmd


def test_llama_instruct_pinned_date_matches_30_nov_2026_prompt_hash() -> None:
    """When local Llama-3.2-3B-Instruct tokenizer cache is available, verify exact hash match."""
    transformers = pytest.importorskip("transformers")
    try:
        tok_llama = transformers.AutoTokenizer.from_pretrained(
            "meta-llama/Llama-3.2-3B-Instruct",
            revision="0cb88a4f764b7a12671c53f0838cd831a0843b95",
            local_files_only=True,
        )
    except Exception:
        pytest.skip("Local Llama-3.2-3B-Instruct tokenizer cache not available")

    mod = _load_module("run_phase_c_hash_check", "v1/primary/run_phase_c.py")
    sample_prompt = mod.format_prompt(
        tok_llama,
        "A test sentence.",
        "reader",
        is_instruct=True,
        chat_template_date="30 Nov 2026",
    )
    assert "Today Date: 30 Nov 2026" in sample_prompt

    data_path = REPO_ROOT / "v1/data/processed/aipsy_4split_all.csv"
    if not data_path.exists():
        pytest.skip("aipsy_4split_all.csv not available")

    df = pd.read_csv(data_path)
    merged = (
        pd.merge(
            df[df["split"] == "clinical"].copy(),
            df[df["split"] == "neutral"].copy(),
            on="pair_id",
            suffixes=("_aff", "_neu"),
        )
        .dropna(subset=["text_aff", "text_neu"])
        .reset_index(drop=True)
    )

    pinned = "30 Nov 2026"
    all_prompts = (
        [mod.format_prompt(tok_llama, t, "reader", True, pinned) for t in merged["text_aff"]]
        + [mod.format_prompt(tok_llama, t, "reader", True, pinned) for t in merged["text_neu"]]
        + [mod.format_prompt(tok_llama, t, "self", True, pinned) for t in merged["text_aff"]]
        + [mod.format_prompt(tok_llama, t, "self", True, pinned) for t in merged["text_neu"]]
    )
    prompt_hash = hashlib.sha256("".join(all_prompts).encode("utf-8")).hexdigest()[:16]
    assert prompt_hash == "569b82de3287a331"

    # Also confirm Qwen2.5-3B-Instruct tolerates date_string cleanly when cached
    try:
        tok_qwen = transformers.AutoTokenizer.from_pretrained(
            "Qwen/Qwen2.5-3B-Instruct",
            revision="aa8e72537993ba99e69dfaafa59ed015b17504d1",
            local_files_only=True,
        )
    except Exception:
        return
    qwen_prompt = mod.format_prompt(
        tok_qwen,
        "A test sentence.",
        "reader",
        is_instruct=True,
        chat_template_date=pinned,
    )
    assert "A test sentence." in qwen_prompt
