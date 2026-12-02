"""E3（スケール検証）の前提検査・資源見積もりのテスト。CPU のみ。ネットワーク・GPU は使わない。"""

import copy
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts" / "future"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import e3_preflight as e3  # noqa: E402
import estimate_resources as er  # noqa: E402

CFG = yaml.safe_load((ROOT / "configs" / "future_e3_scale.yaml").read_text("utf-8"))
MODELS = yaml.safe_load((ROOT / "configs" / "models.yaml").read_text("utf-8"))
GATE_OK = {
    "scale_3b_completed": "docs/x",
    "author_approval_ref": "a",
    "gpu_admin_approval_ref": "g",
}


def with_gate(cfg, gate):
    c = copy.deepcopy(cfg)
    c["spec"]["scale_7b_gate"] = gate
    return c


def test_pinned_revisions_exist_for_qwen_and_llama_in_both_scale_sets():
    for ms in ("scale_3b", "scale_7b"):
        out = e3.check_revisions(MODELS, ms, ["qwen", "llama"])
        assert len(out) == 4 and all(len(v["revision"]) == 40 for v in out.values())


def test_unpinned_revision_stops():
    m = copy.deepcopy(MODELS)
    del m["model_sets"]["scale_3b"]["qwen"]["instruct_revision"]
    with pytest.raises(e3.PreflightError, match="revision_unpinned"):
        e3.check_revisions(m, "scale_3b", ["qwen", "llama"])


def test_unknown_model_set_or_family_is_refused():
    with pytest.raises(e3.PreflightError):
        e3.check_revisions(MODELS, "scale_9b", ["qwen"])
    with pytest.raises(e3.PreflightError):
        e3.check_revisions(MODELS, "scale_3b", ["olmo"])  # 3B に olmo はない


@pytest.mark.parametrize(
    "fam,stage,ms",
    [
        (["olmo"], ["behavioral"], ["scale_3b"]),
        (["qwen"], ["v2"], ["scale_3b"]),
        (["qwen"], ["v3"], ["scale_7b"]),
        (["qwen"], ["behavioral"], ["scale_validation"]),
        (["gemma"], ["v1"], ["scale_3b"]),
    ],
)
def test_out_of_scope_family_stage_or_model_set_is_refused(fam, stage, ms):
    with pytest.raises(e3.PreflightError):
        e3.check_scope(fam, stage, ms)


def test_in_scope_passes():
    e3.check_scope(["qwen", "llama"], ["behavioral", "v1"], ["scale_3b", "scale_7b"])


@pytest.mark.parametrize(
    "missing", ["scale_3b_completed", "author_approval_ref", "gpu_admin_approval_ref"]
)
def test_7b_requires_all_three_conditions(missing):
    gate = {**GATE_OK, missing: None}
    with pytest.raises(e3.PreflightError, match="scale_7b_gate_incomplete"):
        e3.preflight(
            with_gate(CFG, gate),
            MODELS,
            model_sets=["scale_7b"],
            families=["qwen", "llama"],
            stages=["behavioral"],
        )


def test_committed_config_leaves_the_admin_approval_empty_so_7b_is_blocked():
    g = CFG["spec"]["scale_7b_gate"]
    assert g["gpu_admin_approval_ref"] is None
    with pytest.raises(e3.PreflightError):
        e3.preflight(
            CFG,
            MODELS,
            model_sets=["scale_7b"],
            families=["qwen", "llama"],
            stages=["behavioral", "v1"],
        )


def test_7b_gate_is_not_opened_by_self_declared_values_alone():
    """設定に値を書いただけ（自己申告）では 7B のコマンドは出ない（R-10）。

    記録で開く場合（実行記録と決定ログの行）は tests/test_future_hardening.py で確認する。
    """
    with pytest.raises(e3.PreflightError, match="scale_7b_gate_incomplete"):
        e3.preflight(
            with_gate(CFG, GATE_OK),
            MODELS,
            model_sets=["scale_7b"],
            families=["qwen", "llama"],
            stages=["behavioral", "v1"],
        )


def test_3b_commands_have_expected_shape_and_production_is_flagged_approval_only():
    res = e3.preflight(
        CFG,
        MODELS,
        model_sets=["scale_3b"],
        families=["qwen", "llama"],
        stages=["behavioral", "v1"],
    )
    cmds = res["commands"]
    assert len(cmds) == 8
    dry = [c for c in cmds if c["kind"] == "dry_run"]
    prod = [c for c in cmds if c["kind"] == "production_after_approval_only"]
    assert len(dry) == len(prod) == 4
    for c in dry:
        assert c["command"].startswith("python -m affective_empathy_eval.run --stage ")
        assert "--model-set scale_3b" in c["command"] and c["command"].endswith("--dry-run")
        assert "--family" in c["command"]
    for c in prod:
        assert "--dry-run" not in c["command"]
    assert res["model_sets"]["scale_3b"]["output_root"] == "results/ablation/scale_3b"


def test_unchanged_vs_primary_and_order_are_fixed_in_config():
    s = CFG["spec"]
    assert s["order"] == ["scale_3b", "scale_7b"] and s["stages"] == ["behavioral", "v1"]
    assert s["families"] == ["qwen", "llama"]
    assert {"stimuli", "prompts", "inference_parameters", "metrics", "statistics"} <= set(
        s["unchanged_vs_primary"]
    )
    assert s["layer_comparison"] == "relative_depth"


def test_preflight_does_not_execute_run_py():
    src = (ROOT / "scripts" / "future" / "e3_preflight.py").read_text(encoding="utf-8")
    assert "subprocess" not in src and "os.system" not in src  # コマンドを組み立てるだけ


def test_primary_small_revisions_were_not_changed():
    q = MODELS["model_sets"]["primary_small"]["qwen"]
    assert q["instruct_revision"] == "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    assert q["base_revision"] == "8faed761d45a263340a0528343f099c05c9a4323"


# ---------------------------------------- 資源見積もり（推定と実測を分ける）
RES = yaml.safe_load((ROOT / "configs" / "future_resources.yaml").read_text("utf-8"))


def test_every_row_has_basis_and_measured_is_reported_as_unmeasured():
    rows = er.build_table(RES)
    assert rows and all(r["basis"] == "estimated_from_logs" for r in rows)
    assert all(r["measured"] == "未実測" and r["measured_basis"] is None for r in rows)
    assert "未実測" in er.render_markdown(rows)


def test_measured_values_are_kept_in_a_separate_column_and_do_not_overwrite_estimates():
    cfg = copy.deepcopy(RES)
    cfg["items"][0]["measured"] = {"hours": 0.9, "vram_gb": 7.1, "source": "e1_dry_001"}
    row = er.build_table(cfg)[0]
    assert row["measured"]["hours"] == 0.9 and row["measured_basis"] == "gpu_run"
    assert row["estimated_hours_h100"] == RES["items"][0]["hours_h100"]  # 推定は残る
    assert row["basis"] == "estimated_from_logs"


def test_v1_rows_are_flagged_low_confidence():
    v1 = [i for i in RES["items"] if i["id"].endswith("_v1")]
    assert v1 and all("管理者" in i["formula"] or "確度" in i["formula"] for i in v1)
