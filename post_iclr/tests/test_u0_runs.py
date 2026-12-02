"""U0 u0_runs(run_id、原子的な確保、書き込み規則、manifest)のテスト。CPU のみ。"""

import json
import multiprocessing as mp
import os
import re
from pathlib import Path

import pandas as pd
import pytest
import u0_fixtures as fx
import u0_records as rec
import u0_runs as runs


def _alloc(tmp_path, run_id="run001", run_kind="cpu_test", experiment_id="u0_check"):
    return runs.U0Run.allocate(
        tmp_path, "u0_test", experiment_id, run_kind, run_id=run_id, config_sha256=fx.SHA_A
    )


def _begin(run, run_kind="cpu_test", job_id=None):
    return run.begin(**fx.begin_kwargs(run_kind, run.run_id, job_id))


def test_duplicate_run_id_is_refused_and_existing_is_untouched(tmp_path):
    first = _alloc(tmp_path)
    first.write_text("keep.txt", "original")
    with pytest.raises(runs.RunExistsError):
        _alloc(tmp_path)
    assert (first.out_dir / "keep.txt").read_text() == "original"


@pytest.mark.parametrize("bad", ["AB", "a", "Run001", "../x", "a b c", "a" * 70])
def test_manual_run_id_pattern_violation_is_refused(tmp_path, bad):
    with pytest.raises(runs.RunWriteError, match="パターン"):
        _alloc(tmp_path, run_id=bad)


def test_auto_run_id_format_and_uniqueness(tmp_path):
    a = runs.U0Run.allocate(
        tmp_path, "u0_test", "u0_check", "cpu_test", git_sha="abcdef0123", config_sha256=fx.SHA_A
    )
    b = runs.U0Run.allocate(
        tmp_path, "u0_test", "u0_check", "cpu_test", git_sha="abcdef0123", config_sha256=fx.SHA_A
    )
    pat = r"^\d{8}T\d{6}Z_abcdef0_[0-9a-f]{8}_[0-9a-f]{8}$"
    assert re.match(pat, a.run_id) and re.match(pat, b.run_id)
    assert a.run_id != b.run_id


def _worker(root, q):
    try:
        runs.U0Run.allocate(
            root, "u0_test", "u0_check", "cpu_test", run_id="race001", config_sha256=fx.SHA_A
        )
        q.put("ok")
    except runs.RunExistsError:
        q.put("exists")


def test_concurrent_allocation_has_exactly_one_winner(tmp_path):
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    procs = [ctx.Process(target=_worker, args=(str(tmp_path), q)) for _ in range(6)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=60)
        assert not p.is_alive()
    results = sorted(q.get(timeout=5) for _ in procs)
    assert results.count("ok") == 1
    assert results.count("exists") == 5


def test_start_only_run_is_incomplete_and_not_usable(tmp_path):
    run = _alloc(tmp_path)
    assert runs.run_state(run.out_dir) == "allocated"
    _begin(run)
    assert runs.run_state(run.out_dir) == "started"
    assert not runs.is_usable_result(run.out_dir)
    run.finish("completed", protection_check={"unchanged": True})
    assert runs.run_state(run.out_dir) == "completed"
    assert runs.is_usable_result(run.out_dir)
    assert runs.run_state(tmp_path / "nope") == "absent"


def test_begin_refuses_missing_required_fields(tmp_path):
    run = _alloc(tmp_path)
    kw = fx.begin_kwargs()
    kw["protection_before"] = {}
    with pytest.raises(rec.RecordError):
        run.begin(**kw)
    assert not (run.out_dir / "manifest.start.json").exists()


def test_gpu_run_requires_approval_record(tmp_path):
    run = _alloc(tmp_path, run_kind="production", experiment_id="g2")
    kw = fx.begin_kwargs("production", run.run_id, "77")
    kw.pop("approval")
    with pytest.raises(runs.RunStateError, match="承認"):
        run.begin(**kw)


def test_finish_requires_begin_and_only_once(tmp_path):
    run = _alloc(tmp_path)
    with pytest.raises(runs.RunStateError, match="開始記録"):
        run.finish("completed", protection_check={"unchanged": True})
    _begin(run)
    run.finish("completed", protection_check={"unchanged": True})
    with pytest.raises(runs.RunStateError, match="1 度だけ"):
        run.finish("completed", protection_check={"unchanged": True})
    with pytest.raises(runs.RunStateError):
        _begin(run)


def test_manifest_contents_v1_fields_and_v2_fields(tmp_path):
    run = _alloc(tmp_path)
    inp = tmp_path / "in.txt"
    inp.write_text("data")
    run.register_input(inp)
    run.write_csv("t.csv", pd.DataFrame({"a": [1, 2]}))
    _begin(run)
    m = run.finish(
        "completed",
        protection_check={"unchanged": True},
        scientific_verdict="inconclusive",
        negative_result_saved=True,
    )
    on_disk = json.loads((run.out_dir / "manifest.json").read_text())
    assert on_disk["manifest_schema_version"] == 2
    for k in rec.V1_REQUIRED:
        assert k in on_disk
    assert on_disk["replaces_primary_analysis"] is False
    assert on_disk["execution_status"] == "success" and on_disk["status"] == "completed"
    assert on_disk["outputs_sha256"].keys() == {"t.csv"}
    assert on_disk["negative_result_saved"] is True
    assert (
        m["start_record_sha256"]
        == runs.hashlib.sha256((run.out_dir / "manifest.start.json").read_bytes()).hexdigest()
    )
    rec.validate_manifest(on_disk)


def test_writes_outside_existing_reserved_and_inputs_are_refused(tmp_path):
    run = _alloc(tmp_path)
    inp = tmp_path / "in.txt"
    inp.write_text("data")
    run.register_input(inp)
    run.write_text("ok.txt", "x")
    for bad in ("../escape.txt", "/abs.txt", "a/../../b.txt"):
        with pytest.raises(runs.RunWriteError):
            run.write_text(bad, "x")
    with pytest.raises(runs.RunWriteError, match="既存"):
        run.write_text("ok.txt", "y")
    for reserved in ("manifest.json", "manifest.start.json", "run.log"):
        with pytest.raises(runs.RunWriteError, match="管理するファイル"):
            run.write_text(reserved, "x")
    assert (run.out_dir / "ok.txt").read_text() == "x"


def test_input_inside_output_dir_is_refused(tmp_path):
    run = _alloc(tmp_path)
    run.write_text("made.txt", "x")
    with pytest.raises(runs.RunWriteError, match="入力にできない"):
        run.register_input(run.out_dir / "made.txt")


def test_write_json_sanitizes_nan_and_rejects_reserved_verdict(tmp_path):
    run = _alloc(tmp_path)
    run.write_json("s.json", {"x": float("nan"), "y": [1.0, float("inf")]})
    assert json.loads((run.out_dir / "s.json").read_text()) == {"x": None, "y": [1.0, None]}
    with pytest.raises(rec.RecordError):
        run.write_json("bad.json", {"verdict": "established"})
    assert not (run.out_dir / "bad.json").exists()


def test_no_partial_file_when_the_final_placement_fails(tmp_path, monkeypatch):
    run = _alloc(tmp_path)

    def boom(*a, **k):
        raise OSError("simulated")

    monkeypatch.setattr(runs.os, "link", boom)
    monkeypatch.setattr(runs.os, "replace", boom)
    with pytest.raises(OSError):
        run.write_json("part.json", {"a": 1})
    left = [p.name for p in run.out_dir.iterdir() if p.name != "run.log"]
    assert left == []


def test_exception_inside_with_writes_failed_manifest(tmp_path):
    with pytest.raises(ValueError, match="boom"):
        with _alloc(tmp_path) as run:
            _begin(run)
            raise ValueError("boom")
    m = json.loads((run.out_dir / "manifest.json").read_text())
    assert m["status"] == "failed" and m["execution_status"] == "failed"
    assert m["scientific_verdict"] == "not_applicable"
    assert "boom" in m["error"]
    assert runs.run_state(run.out_dir) == "failed"


def test_protection_change_turns_success_into_failed(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    m = run.finish(
        "completed",
        protection_check={"unchanged": False, "content_mismatches": ["x"]},
        scientific_verdict="inconclusive",
    )
    assert m["status"] == "failed" and m["error"] == "protected_path_modified"
    assert m["scientific_verdict"] == "not_applicable"


def test_failed_run_forces_not_applicable_even_if_a_verdict_is_given(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    m = run.finish("failed", error="e", scientific_verdict="inconclusive")
    assert m["scientific_verdict"] == "not_applicable"


def test_reserved_verdict_is_refused_at_finish(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    with pytest.raises(rec.RecordError):
        run.finish(
            "completed", protection_check={"unchanged": True}, scientific_verdict="established"
        )


def test_run_log_records_stages(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    run.log("stage", "hello")
    run.finish("completed", protection_check={"unchanged": True})
    text = (run.out_dir / "run.log").read_text()
    for token in ("allocate", "begin", "stage\thello", "finish"):
        assert token in text


def test_output_path_and_register_output(tmp_path):
    run = _alloc(tmp_path)
    p = run.output_path("sub/arr.bin")
    p.write_bytes(b"123")
    sha = run.register_output("sub/arr.bin")
    assert run.outputs["sub/arr.bin"] == sha
    with pytest.raises(runs.RunWriteError):
        run.output_path("sub/arr.bin")


def test_build_code_state_records_untracked_hashes_and_validates():
    cs = runs.build_code_state("scripts/rebuttal/u0_runs.py")
    rec.validate_code_state(cs)
    paths = {c["path"] for c in cs["code_files"]}
    assert "scripts/rebuttal/u0_runs.py" in paths
    entry = next(c for c in cs["code_files"] if c["path"] == "scripts/rebuttal/u0_runs.py")
    assert entry["role"] == "entrypoint" and len(entry["sha256"]) == 64


def test_build_environment_for_cpu_test_has_no_gpus():
    env = runs.build_environment("cpu", "cpu_test")
    rec.validate_environment(env, "cpu_test")
    assert env["gpus"] == []
    assert os.path.exists(Path(runs.PROJECT_ROOT) / "scripts" / "rebuttal" / "u0_runs.py")


def test_extra_cannot_override_status_protection_or_verdict(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    for bad in (
        {"status": "completed"},
        {"execution_status": "success"},
        {"protection": {"unchanged": True}},
        {"scientific_verdict": "inconclusive"},
        {"error": None},
    ):
        with pytest.raises(runs.RunStateError, match="上書きできない"):
            run.finish("completed", protection_check={"unchanged": False}, extra=bad)
    assert run.manifest is None  # 拒否された finish は manifest を作らない


def test_success_requires_a_protection_check_but_failure_does_not(tmp_path):
    run = _alloc(tmp_path)
    _begin(run)
    with pytest.raises(runs.RunStateError, match="保護の検査"):
        run.finish("completed")
    m = run.finish("failed", error="e")
    assert m["status"] == "failed" and m["protection"]["unchanged"] is None


def test_code_state_records_runtime_dependencies_and_capabilities():
    """実機の経路が使う既存ライブラリを、遅延 import でも記録する(raw_recorder への依存を含む)。"""
    state = runs.build_code_state("scripts/rebuttal/g2_positive_control.py")
    paths = {c["path"]: c for c in state["code_files"]}
    lk = paths["src/affective_empathy_eval/likelihood.py"]
    assert "src/affective_empathy_eval/likelihood.py" in state["runtime_dependency_paths"]
    assert len(lk["sha256"]) == 64
    assert state["runtime_capabilities"]["ok"] is True
    assert (
        "compute_sequence_likelihoods_for_candidates(raw_recorder)"
        in (state["runtime_capabilities"]["capabilities"])
    )
    assert isinstance(state["uncommitted_code_dependencies"], list)
