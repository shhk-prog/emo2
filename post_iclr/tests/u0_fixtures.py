"""U0〜G5 のテストが共有する合成データ(CPU のみ。既存の結果やモデルは使わない)。"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

SHA_A = hashlib.sha256(b"a").hexdigest()
SHA_B = hashlib.sha256(b"b").hexdigest()


def make_code_state(untracked_sha: str | None = SHA_A) -> dict:
    return {
        "git_sha": "abc1234",
        "git_diff_sha256": SHA_A,
        "git_dirty_paths": [" M x.py"],
        "entrypoint": "scripts/rebuttal/x.py",
        "code_files": [
            {
                "path": "scripts/rebuttal/x.py",
                "sha256": untracked_sha,
                "git_status": "untracked",
                "role": "entrypoint",
            }
        ],
        "code_bundle_sha256": SHA_B,
        "library_versions": {"numpy": "2.0"},
    }


def make_environment(run_kind: str = "cpu_test", job_id: str | None = None) -> dict:
    gpus = [] if run_kind == "cpu_test" else [{"name": "H200", "uuid": "GPU-x", "memory_gb": 140}]
    return {
        "python": "3.12.0",
        "platform": "linux",
        "host": "h200-01",
        "torch": "2.14.0",
        "cuda_runtime": "13.0",
        "gpus": gpus,
        "slurm": {"job_id": job_id, "partition": None, "node": None},
    }


def make_protection_before() -> dict:
    return {
        "listing_digest": SHA_A,
        "content_hashes": {},
        "roots": [],
        "symlinks_followed": False,
    }


def make_approval(run_id: str, kind: str = "dry_run") -> dict:
    return {
        "kind": kind,
        "ref": "approval-msg-0001",
        "recorded_at": "2026-11-16T00:00:00Z",
        "run_id": run_id,
        "conditions": {"command": "srun ...", "device": "cuda:0", "slurm_job_id": "123"},
    }


def make_start(run_id: str = "run001", run_kind: str = "cpu_test") -> dict:
    return {
        "manifest_schema_version": 2,
        "run_id": run_id,
        "run_kind": run_kind,
        "started_at": "2026-11-16T00:00:00Z",
        "command": ["python", "x.py"],
        "code_state": make_code_state(),
        "environment": make_environment(run_kind),
        "inputs_sha256": {},
        "protection_before": make_protection_before(),
    }


def begin_kwargs(
    run_kind: str = "cpu_test", run_id: str = "run001", job_id: str | None = None
) -> dict:
    kw: dict = {
        "command": ["python", "x.py"],
        "code_state": make_code_state(),
        "environment": make_environment(run_kind, job_id),
        "protection_before": make_protection_before(),
        "config_path": "configs/x.yaml",
        "config_sha256": SHA_A,
        "seeds": {"global": 42},
    }
    if run_kind != "cpu_test":
        kw["approval"] = make_approval(run_id, run_kind)
    return kw
