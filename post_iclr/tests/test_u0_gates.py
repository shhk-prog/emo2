"""U0 u0_gates(GPU 事前検査、承認の記録、C7 の検証、追加承認の照合)のテスト。CPU のみ。"""

import ast
import copy
import hashlib
import json
from pathlib import Path

import pytest
import u0_config as cfgmod
import u0_fixtures as fx
import u0_gates as gates
import u0_records as rec


def test_gpu_runs_require_approval_ref_and_slurm():
    env_ok = {"SLURM_JOB_ID": "123"}
    for kind in ("dry_run", "production"):
        with pytest.raises(gates.GateError) as e:
            gates.check_gpu_preconditions(kind, None, env_ok)
        assert e.value.code == "approval_ref_missing"
        with pytest.raises(gates.GateError) as e:
            gates.check_gpu_preconditions(kind, "  ", env_ok)
        assert e.value.code == "approval_ref_missing"
        with pytest.raises(gates.GateError) as e:
            gates.check_gpu_preconditions(kind, "ref-1", {})
        assert e.value.code == "slurm_job_missing"
        gates.check_gpu_preconditions(kind, "ref-1", env_ok)


def test_cpu_test_needs_no_approval_and_bad_kind_is_refused():
    gates.check_gpu_preconditions("cpu_test", None, {})
    with pytest.raises(gates.GateError) as e:
        gates.check_gpu_preconditions("nightly", "r", {"SLURM_JOB_ID": "1"})
    assert e.value.code == "run_kind_invalid"


CFG = {
    "experiment_id": "g2",
    "spec": {},
    "experiment": {},
    "upstream": {"s2_tolerance": None},
    "runtime": {},
    "required": {"dry_run": [], "production": ["upstream.s2_tolerance"]},
}


def test_enforce_orders_pending_before_gpu_checks_and_creates_nothing(tmp_path):
    with pytest.raises(cfgmod.PendingConfigError):
        gates.enforce(CFG, "production", "ref", {"SLURM_JOB_ID": "1"})
    gates.enforce(CFG, "dry_run", "ref", {"SLURM_JOB_ID": "1"})
    cfg = copy.deepcopy(CFG)
    cfg["upstream"]["s2_tolerance"] = 0.01
    with pytest.raises(gates.GateError):
        gates.enforce(cfg, "production", None, {"SLURM_JOB_ID": "1"})
    gates.enforce(cfg, "production", "ref", {"SLURM_JOB_ID": "1"})
    assert list(tmp_path.iterdir()) == []  # 事前検査は出力先を作らない


def test_approval_record_is_a_record_not_a_proof():
    ap = gates.build_approval_record(
        "dry_run", "msg-1", "run001", gates.conditions_from_env(["x"], "cuda:0", {})
    )
    rec.validate_approval(ap, "run001")
    assert ap["approved_at"] is None
    with pytest.raises(rec.RecordError):
        gates.build_approval_record("dry_run", "", "run001", {})
    cond = gates.conditions_from_env(["a"], "cuda:1", {"SLURM_JOB_ID": "9", "SLURM_JOB_GPUS": "1"})
    assert cond == {"command": ["a"], "device": "cuda:1", "gpus": "1", "slurm_job_id": "9"}


def _manifest_like(torch="2.14", transformers="5.17", cuda="13.0", gpu="H200"):
    return {
        "environment": {"torch": torch, "cuda_runtime": cuda, "gpus": [{"name": gpu}]},
        "code_state": {"library_versions": {"transformers": transformers}},
    }


def test_environment_mismatch_between_dry_run_and_production_is_refused():
    gates.check_environment_match(_manifest_like(), _manifest_like())
    for changed in (
        _manifest_like(torch="2.15"),
        _manifest_like(transformers="5.18"),
        _manifest_like(cuda="12.8"),
        _manifest_like(gpu="H100"),
    ):
        with pytest.raises(gates.GateError) as e:
            gates.check_environment_match(_manifest_like(), changed)
        assert e.value.code == "environment_mismatch" and e.value.details


def _make_g2_run(tmp_path, verdict="inconclusive", status="success", run_kind="production"):
    run_dir = tmp_path / "g2run"
    run_dir.mkdir()
    (run_dir / "results_table.csv").write_text("a\n1\n")
    (run_dir / "summary.json").write_text("{}")
    manifest = {"run_id": "g2run", "execution_status": status, "run_kind": run_kind}
    (run_dir / "manifest.json").write_text(json.dumps(manifest))
    sha = lambda p: hashlib.sha256((run_dir / p).read_bytes()).hexdigest()  # noqa: E731
    doc = {
        "verdict_schema_version": 1,
        "experiment_id": "g2",
        "verdict": verdict,
        "basis": {"detection": {}, "recovery": {"criterion_pass": None}, "sham": {"passed": True}},
        "source_run_id": "g2run",
        "source_manifest_sha256": sha("manifest.json"),
        "source_results": {
            "results_table.csv": sha("results_table.csv"),
            "summary.json": sha("summary.json"),
        },
        "spec_ref": {"path": "spec.md", "sha256": fx.SHA_A},
        "interpretation_constraints": ["x"],
        "created_at": "2026-11-16T00:00:00Z",
    }
    (run_dir / "g2_verdict.json").write_text(json.dumps(doc))
    return run_dir, doc


def test_valid_inconclusive_verdict_passes_validation(tmp_path):
    run_dir, _ = _make_g2_run(tmp_path)
    loaded = gates.validate_g2_verdict(run_dir / "g2_verdict.json", expected_spec_sha256=fx.SHA_A)
    assert loaded["verdict"]["verdict"] == "inconclusive"
    assert (
        loaded["sha256"] == hashlib.sha256((run_dir / "g2_verdict.json").read_bytes()).hexdigest()
    )


@pytest.mark.parametrize(
    "mutate,code",
    [
        ("delete", "g2_verdict_missing"),
        ("garbage", "g2_verdict_malformed"),
        ("field", "g2_verdict_malformed"),
        ("enum", "g2_verdict_malformed"),
        ("manifest", "g2_source_mismatch"),
        ("results", "g2_source_mismatch"),
        ("runid", "g2_source_mismatch"),
        ("spec", "g2_spec_mismatch"),
    ],
)
def test_g2_verdict_tamper_and_missing_are_refused(tmp_path, mutate, code):
    run_dir, doc = _make_g2_run(tmp_path)
    vp = run_dir / "g2_verdict.json"
    if mutate == "delete":
        vp.unlink()
    elif mutate == "garbage":
        vp.write_text("{not json")
    elif mutate == "field":
        doc.pop("basis")
        vp.write_text(json.dumps(doc))
    elif mutate == "enum":
        doc["verdict"] = "maybe"
        vp.write_text(json.dumps(doc))
    elif mutate == "manifest":
        (run_dir / "manifest.json").write_text(json.dumps({"tampered": 1}))
    elif mutate == "results":
        (run_dir / "summary.json").write_text('{"tampered": 1}')
    elif mutate == "runid":
        doc["source_run_id"] = "other"
        vp.write_text(json.dumps(doc))
    elif mutate == "spec":
        pass
    expected = fx.SHA_B if mutate == "spec" else fx.SHA_A
    with pytest.raises(gates.GateError) as e:
        gates.validate_g2_verdict(vp, expected_spec_sha256=expected)
    assert e.value.code == code


@pytest.mark.parametrize("status,kind", [("failed", "production"), ("success", "dry_run")])
def test_g2_source_must_be_successful_production(tmp_path, status, kind):
    run_dir, _ = _make_g2_run(tmp_path, status=status, run_kind=kind)
    with pytest.raises(gates.GateError) as e:
        gates.validate_g2_verdict(run_dir / "g2_verdict.json")
    assert e.value.code == "g2_source_invalid"


def _approval(loaded, **over):
    d = {
        "ref": "msg-9",
        "g3_run_id": "g3run",
        "source_g2_run_id": "g2run",
        "g2_verdict_sha256": loaded["sha256"],
        "g2_verdict": loaded["verdict"]["verdict"],
        "constraints_acknowledged": True,
        "recorded_at": "2026-11-16T01:00:00Z",
    }
    d.update(over)
    return d


def test_additional_approval_is_required_unless_established(tmp_path):
    run_dir, _ = _make_g2_run(tmp_path)
    loaded = gates.validate_g2_verdict(run_dir / "g2_verdict.json")
    ups = [{"run_id": "g2run", "manifest_sha256": fx.SHA_A, "relation": "g2_verdict_source"}]
    with pytest.raises(gates.GateError) as e:
        gates.check_g2_additional_approval(
            None, g3_run_id="g3run", verdict_doc=loaded["verdict"], verdict_sha256=loaded["sha256"]
        )
    assert e.value.code == "g2_additional_approval_required"
    gates.check_g2_additional_approval(
        _approval(loaded),
        g3_run_id="g3run",
        verdict_doc=loaded["verdict"],
        verdict_sha256=loaded["sha256"],
        upstream_runs=ups,
    )
    est = dict(loaded["verdict"], verdict="established")
    gates.check_g2_additional_approval(
        None, g3_run_id="g3run", verdict_doc=est, verdict_sha256=loaded["sha256"]
    )


@pytest.mark.parametrize(
    "over,code",
    [
        ({"g3_run_id": "other"}, "g2_additional_approval_mismatch"),
        ({"source_g2_run_id": "other"}, "g2_additional_approval_mismatch"),
        ({"g2_verdict_sha256": fx.SHA_B}, "g2_additional_approval_mismatch"),
        ({"g2_verdict": "established"}, "g2_additional_approval_mismatch"),
        ({"ref": ""}, "g2_additional_approval_invalid"),
        ({"constraints_acknowledged": False}, "g2_additional_approval_invalid"),
    ],
)
def test_additional_approval_that_does_not_match_the_run_is_refused(tmp_path, over, code):
    run_dir, _ = _make_g2_run(tmp_path)
    loaded = gates.validate_g2_verdict(run_dir / "g2_verdict.json")
    with pytest.raises(gates.GateError) as e:
        gates.check_g2_additional_approval(
            _approval(loaded, **over),
            g3_run_id="g3run",
            verdict_doc=loaded["verdict"],
            verdict_sha256=loaded["sha256"],
        )
    assert e.value.code == code


def test_additional_approval_requires_the_source_run_in_upstream_runs(tmp_path):
    run_dir, _ = _make_g2_run(tmp_path)
    loaded = gates.validate_g2_verdict(run_dir / "g2_verdict.json")
    with pytest.raises(gates.GateError) as e:
        gates.check_g2_additional_approval(
            _approval(loaded),
            g3_run_id="g3run",
            verdict_doc=loaded["verdict"],
            verdict_sha256=loaded["sha256"],
            upstream_runs=[{"run_id": "zzz"}],
        )
    assert e.value.code == "g2_additional_approval_mismatch"


def test_check_g3_production_returns_manifest_values_and_refuses_without_approval(tmp_path):
    run_dir, _ = _make_g2_run(tmp_path)
    vp = run_dir / "g2_verdict.json"
    with pytest.raises(gates.GateError):
        gates.check_g3_production(g3_run_id="g3run", verdict_path=vp, approval=None)
    loaded = gates.validate_g2_verdict(vp)
    out = gates.check_g3_production(
        g3_run_id="g3run",
        verdict_path=vp,
        approval=_approval(loaded),
        upstream_runs=[{"run_id": "g2run"}],
        expected_spec_sha256=fx.SHA_A,
    )
    assert out == {"g2_verdict_sha256": loaded["sha256"], "g2_verdict": "inconclusive"}


class _FakeRun:
    outputs = {"summary.json": "x"}


def test_negative_result_must_be_saved():
    assert gates.assert_negative_result_saved(_FakeRun(), ("summary.json",)) is True
    with pytest.raises(gates.GateError) as e:
        gates.assert_negative_result_saved(_FakeRun(), ("summary.json", "results_table.csv"))
    assert e.value.code == "negative_result_not_saved"


def test_determinism_is_recorded_not_applied():
    r = gates.determinism_record({"PYTHONHASHSEED": "0"})
    assert r["applied"] is False and r["items"]["PYTHONHASHSEED"] == "0"
    assert "torch.backends.cudnn.benchmark" in r["items"]


def test_u0_modules_do_not_import_network_clients():
    root = Path(__file__).resolve().parents[1] / "scripts" / "rebuttal"
    banned = {"requests", "openai", "urllib", "http", "socket", "httpx", "aiohttp"}
    for path in sorted(root.glob("u0_*.py")):
        tree = ast.parse(path.read_text())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        assert not (names & banned), f"{path.name} が外部通信のライブラリを import している"


def test_gpu_preconditions_refuse_when_runtime_capability_missing(monkeypatch):
    """likelihood.py に raw_recorder 等がなければ、出力先を作る前に拒否する。"""
    import u0_runs

    monkeypatch.setattr(
        u0_runs,
        "check_runtime_capabilities",
        lambda: {"ok": False, "capabilities": {"f(raw_recorder)": False}},
    )
    with pytest.raises(gates.GateError) as ei:
        gates.check_gpu_preconditions("dry_run", "ref", {"SLURM_JOB_ID": "1"})
    assert ei.value.code == "runtime_capability_missing"


def test_gpu_preconditions_pass_with_real_library():
    gates.check_gpu_preconditions("dry_run", "ref", {"SLURM_JOB_ID": "1"})


# ========================================================= 実行環境の固定(environment_pin)
PIN_CFG = {
    "experiment": {"environment_pin": {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}},
    "runtime": {"device": "cuda:0"},
}


def _probe(host, gpu):
    return lambda device: {"host": host, "gpu_name": gpu}


def test_environment_pin_accepts_only_the_exact_host_and_gpu():
    rec_ = gates.check_environment_pin(PIN_CFG, "dry_run", _probe("iag-03", "NVIDIA H100 NVL"))
    assert rec_["pin"] == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
    assert rec_["observed"]["host"] == "iag-03"
    for host, gpu in (
        ("iag-02", "NVIDIA H100"),  # 別ホスト、別 GPU
        ("iag-03", "NVIDIA H100"),  # 同じホストでも GPU 型番が違う(部分一致は許さない)
        ("iag-02", "NVIDIA H100 NVL"),
        ("iag-03", None),  # GPU を観測できない
    ):
        with pytest.raises(gates.GateError) as ei:
            gates.check_environment_pin(PIN_CFG, "production", _probe(host, gpu))
        assert ei.value.code == "environment_pin_mismatch"


def test_environment_pin_is_skipped_for_cpu_test_and_for_configs_without_a_pin():
    wrong = _probe("laptop", None)
    assert gates.check_environment_pin(PIN_CFG, "cpu_test", wrong) is None
    assert gates.check_environment_pin({"experiment": {}}, "dry_run", wrong) is None
    assert gates.check_environment_pin({}, "production", wrong) is None


def test_enforce_refuses_a_mismatching_environment_after_the_other_checks():
    cfg = copy.deepcopy(PIN_CFG)
    cfg["required"] = {"dry_run": [], "production": []}
    env = {"SLURM_JOB_ID": "7"}
    gates.enforce(cfg, "dry_run", "ref", env, env_probe=_probe("iag-03", "NVIDIA H100 NVL"))
    with pytest.raises(gates.GateError) as ei:
        gates.enforce(cfg, "dry_run", "ref", env, env_probe=_probe("iag-02", "NVIDIA H100"))
    assert ei.value.code == "environment_pin_mismatch"
    # 承認参照・srun の検査が先(環境の検査より前に拒否される)
    with pytest.raises(gates.GateError) as ei:
        gates.enforce(cfg, "dry_run", None, env, env_probe=_probe("iag-02", "NVIDIA H100"))
    assert ei.value.code == "approval_ref_missing"


def test_observe_environment_returns_host_and_gpu_name_keys_without_a_gpu():
    obs = gates.observe_environment("cuda:0")
    assert set(obs) == {"host", "gpu_name"} and obs["host"] and "." not in obs["host"]
