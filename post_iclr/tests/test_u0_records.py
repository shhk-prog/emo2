"""U0 u0_records(manifest v2、開始記録、承認、分割、判定の値域)のテスト。CPU のみ。"""

import copy

import pytest
import u0_fixtures as fx
import u0_records as rec


def _manifest(**over):
    m = {
        "analysis": "a",
        "run_id": "run001",
        "status": "completed",
        "error": None,
        "role": "r",
        "replaces_primary_analysis": False,
        "started_at": "t0",
        "finished_at": "t1",
        "command": ["x"],
        "git_sha": "abc",
        "git_dirty_paths": [],
        "config_path": "c.yaml",
        "config_sha256": fx.SHA_A,
        "python": "3.12",
        "platform": "linux",
        "host": "h",
        "inputs_sha256": {},
        "outputs_sha256": {},
        "notes": None,
        "manifest_schema_version": 2,
        "execution_status": "success",
        "experiment_id": "g2",
        "run_kind": "cpu_test",
        "code_state": fx.make_code_state(),
        "environment": fx.make_environment("cpu_test"),
        "protection": {"unchanged": True},
        "negative_result_saved": False,
        "start_record_sha256": fx.SHA_B,
        "scientific_verdict": "inconclusive",
    }
    m.update(over)
    return m


def test_valid_v2_manifest_passes():
    rec.validate_manifest(_manifest())


@pytest.mark.parametrize("key", ["code_state", "environment", "protection", "start_record_sha256"])
def test_v2_missing_required_field_is_rejected(key):
    m = _manifest()
    del m[key]
    with pytest.raises(rec.RecordError):
        rec.validate_manifest(m)


def test_v1_manifest_is_readable_and_version_defaults_to_1():
    v1 = {
        k: v
        for k, v in _manifest().items()
        if k in rec.V1_REQUIRED or k in ("error", "role", "notes")
    }
    assert rec.normalize_manifest(v1)["manifest_schema_version"] == 1
    rec.validate_manifest(v1)  # v1 は v1 の必須項目だけで通る


def test_unknown_fields_are_ignored():
    rec.validate_manifest(_manifest(future_field={"x": 1}))


def test_status_and_execution_status_must_correspond():
    with pytest.raises(rec.RecordError, match="対応しない"):
        rec.validate_manifest(_manifest(status="completed", execution_status="failed"))
    rec.validate_manifest(
        _manifest(status="failed", execution_status="failed", scientific_verdict="not_applicable")
    )


def test_failed_run_requires_not_applicable_verdict():
    with pytest.raises(rec.RecordError):
        rec.validate_manifest(
            _manifest(status="failed", execution_status="failed", scientific_verdict="inconclusive")
        )


@pytest.mark.parametrize("word", ["established", "not_established", "GO", "NO_GO"])
def test_reserved_verdicts_are_rejected(word):
    with pytest.raises(rec.RecordError, match="予約語"):
        rec.validate_scientific_verdict(word, "success")
    with pytest.raises(rec.RecordError, match="予約語"):
        rec.assert_no_reserved({"a": [{"verdict": word}]})


def test_reserved_words_inside_prose_are_allowed():
    rec.assert_no_reserved({"note": "established は予約語なので出力しない"})


def test_untracked_code_file_requires_sha256():
    cs = fx.make_code_state(untracked_sha=None)
    cs["code_files"][0].pop("sha256")
    with pytest.raises(rec.RecordError, match="untracked"):
        rec.validate_code_state(cs)


def test_duplicate_code_file_paths_are_rejected():
    cs = fx.make_code_state()
    cs["code_files"].append(copy.deepcopy(cs["code_files"][0]))
    with pytest.raises(rec.RecordError, match="重複"):
        rec.validate_code_state(cs)


def test_gpu_manifest_requires_approval_and_slurm_job_id():
    env = fx.make_environment("production", job_id=None)
    m = _manifest(run_kind="production", environment=env, approval=fx.make_approval("run001"))
    with pytest.raises(rec.RecordError, match="slurm.job_id"):
        rec.validate_manifest(m)
    env = fx.make_environment("production", job_id="42")
    rec.validate_manifest(
        _manifest(run_kind="production", environment=env, approval=fx.make_approval("run001"))
    )
    with pytest.raises(rec.RecordError):
        rec.validate_manifest(_manifest(run_kind="production", environment=env))


def test_cpu_test_environment_must_have_no_gpus():
    env = fx.make_environment("production")
    with pytest.raises(rec.RecordError, match="gpus"):
        rec.validate_environment(env, "cpu_test")


def test_protection_change_with_success_is_rejected():
    with pytest.raises(rec.RecordError, match="保護範囲"):
        rec.validate_manifest(_manifest(protection={"unchanged": False}))


def test_start_record_validation():
    rec.validate_start_record(fx.make_start())
    s = fx.make_start()
    del s["protection_before"]
    with pytest.raises(rec.RecordError):
        rec.validate_start_record(s)


def test_approval_ref_must_not_be_blank():
    ap = fx.make_approval("run001")
    ap["ref"] = "  "
    with pytest.raises(rec.RecordError, match="ref"):
        rec.validate_approval(ap)


def _g2_approval(**over):
    d = {
        "ref": "msg-1",
        "g3_run_id": "g3run",
        "source_g2_run_id": "g2run",
        "g2_verdict_sha256": fx.SHA_A,
        "g2_verdict": "inconclusive",
        "constraints_acknowledged": True,
        "recorded_at": "2026-11-16T00:00:00Z",
    }
    d.update(over)
    return d


def test_g2_additional_approval_structure():
    rec.validate_g2_additional_approval(_g2_approval())
    for bad in (
        _g2_approval(ref=""),
        _g2_approval(g2_verdict_sha256="zz"),
        _g2_approval(g2_verdict="maybe"),
        _g2_approval(constraints_acknowledged=False),
    ):
        with pytest.raises(rec.RecordError):
            rec.validate_g2_additional_approval(bad)
    d = _g2_approval()
    del d["g3_run_id"]
    with pytest.raises(rec.RecordError):
        rec.validate_g2_additional_approval(d)


def test_split_record_validation():
    ok = {
        "seed": 1,
        "unit_of_split": "pair_id",
        "ratio": [0.5, 0.5],
        "discovery_pair_ids_sha256": fx.SHA_A,
        "confirmation_pair_ids_sha256": fx.SHA_B,
        "n_discovery": 3,
        "n_confirmation": 3,
        "disjoint_verified": True,
        "source_dataset": {"path": "d.csv", "sha256": fx.SHA_A},
        "prior_usage_review": {"path": "r.md", "sha256": fx.SHA_B},
    }
    rec.validate_split_record(ok)
    bad = dict(ok, disjoint_verified=False)
    with pytest.raises(rec.RecordError):
        rec.validate_split_record(bad)
