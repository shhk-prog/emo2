"""U0 共通基盤: GPU 実行の事前検査、承認の記録、G2→G3 の受け渡し検証(契約 C2、C4、C7)。

- GPU を使う実行(dry-run を含む)は、``--approval-ref`` と SLURM のジョブ ID がなければ、出力先を
  作る前・モデルを読む前に拒否する(BR4.1、BR4.2)。``--approval-ref`` は記録であり、承認そのもの
  ではない(BR4.3)。承認の有効性は機械的には保証できない。
- ``cpu_test`` は承認の記録を要求しない(BR4.4)。
- G3 の production は、``g2_verdict.json`` を検証し、G2 が established 以外のとき
  ``g2_additional_approval`` を run と照合する。照合できなければ GPU 実行を拒否する。
- 外部 API は呼ばない(NFR6.2)。
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import u0_config as cfgmod
import u0_records as rec


class GateError(RuntimeError):
    """事前検査の拒否。code に approval_ref_missing などを入れる。"""

    def __init__(self, code: str, message: str, details: Any = None):
        self.code = code
        self.details = details
        super().__init__(f"{code}: {message}")


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------- GPU 実行の事前検査
def check_gpu_preconditions(
    run_kind: str, approval_ref: str | None, environ: Mapping[str, str] | None = None
) -> None:
    """GPU を使う run_kind(dry_run、production)の事前検査。cpu_test は何も要求しない。"""
    environ = os.environ if environ is None else environ
    if run_kind not in rec.RUN_KINDS:
        raise GateError("run_kind_invalid", f"run_kind が不正: {run_kind!r}")
    if run_kind == "cpu_test":
        return
    if approval_ref is None or not str(approval_ref).strip():
        raise GateError(
            "approval_ref_missing",
            f"{run_kind} には --approval-ref が必要(モデルを読む前に拒否)",
        )
    if not str(environ.get("SLURM_JOB_ID", "")).strip():
        raise GateError(
            "slurm_job_missing",
            f"{run_kind} は srun の中で実行する必要がある(SLURM_JOB_ID がない)",
        )
    check_runtime_capabilities_ready()


def check_runtime_capabilities_ready() -> None:
    """実機の経路が使う既存ライブラリの機能(raw_recorder 等)が揃うか。無ければ拒否する。"""
    from u0_runs import check_runtime_capabilities

    caps = check_runtime_capabilities()
    if not caps["ok"]:
        missing = [k for k, v in caps["capabilities"].items() if not v]
        raise GateError(
            "runtime_capability_missing",
            f"実機の経路に必要な機能が likelihood.py にない: {missing}",
        )


def observe_environment(device: str = "cuda:0") -> dict[str, Any]:
    """実行環境の観測(ホスト名の短い形と GPU 型番)。モデルは読まない。GPU がなければ None。"""
    host = os.uname().nodename.split(".")[0]
    gpu_name = None
    try:
        import torch

        if torch.cuda.is_available():
            idx = torch.device(device).index or 0
            gpu_name = torch.cuda.get_device_name(idx)
    except Exception:  # torch がない、デバイスが不正、など。観測できないことは不一致として扱う
        gpu_name = None
    return {"host": host, "gpu_name": gpu_name}


def check_environment_pin(
    cfg: dict[str, Any], run_kind: str, env_probe: Any = None
) -> dict[str, Any] | None:
    """実行環境の固定(``experiment.environment_pin``)の検査。ホスト名と GPU 型番が完全一致すること。

    ピンがない設定、cpu_test では何もしない(None)。不一致は、出力先を作る前・モデルを読む前に
    ``environment_pin_mismatch`` で拒否する。一致したら、manifest に記録する辞書を返す。
    """
    pin = (cfg.get("experiment") or {}).get("environment_pin")
    if run_kind == "cpu_test" or not pin:
        return None
    device = (cfg.get("runtime") or {}).get("device") or "cuda:0"
    observed = (env_probe or observe_environment)(device)
    bad = {
        k: {"want": want, "observed": observed.get(k)}
        for k, want in pin.items()
        if observed.get(k) != want
    }
    if bad:
        raise GateError(
            "environment_pin_mismatch",
            f"この実験は {dict(pin)} の環境に固定されている。観測: {observed}。不一致: {bad}",
            details=bad,
        )
    return {"pin": dict(pin), "observed": observed}


def enforce(
    cfg: dict[str, Any],
    run_kind: str,
    approval_ref: str | None,
    environ: Mapping[str, str] | None = None,
    phase: str | None = None,
    env_probe: Any = None,
) -> None:
    """起動時の検査。出力先の確保とモデルの読み込みの前に呼ぶ。

    順序: (1) 未確定の必須設定(phase がある実験は phase 別の列も)、(2) GPU の事前検査、
    (3) 実行環境の固定(設定にピンがある場合)。いずれかに違反すれば例外。
    """
    cfgmod.assert_ready(cfg, run_kind, phase)
    check_gpu_preconditions(run_kind, approval_ref, environ)
    check_environment_pin(cfg, run_kind, env_probe)


def build_approval_record(
    kind: str,
    ref: str,
    run_id: str,
    conditions: dict[str, Any],
    *,
    approved_at: str | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """承認の「記録」(ApprovalRecord)。承認が有効であることの証明ではない。"""
    record = {
        "kind": kind,
        "ref": ref,
        "approved_at": approved_at,
        "recorded_at": recorded_at or _now(),
        "run_id": run_id,
        "conditions": conditions,
    }
    rec.validate_approval(record, run_id)
    return record


def conditions_from_env(
    command: list[str], device: str, environ: Mapping[str, str] | None = None
) -> dict[str, Any]:
    environ = os.environ if environ is None else environ
    return {
        "command": list(command),
        "device": device,
        "gpus": environ.get("SLURM_JOB_GPUS") or environ.get("CUDA_VISIBLE_DEVICES"),
        "slurm_job_id": environ.get("SLURM_JOB_ID"),
    }


def critical_environment(manifest_like: dict[str, Any]) -> dict[str, Any]:
    """dry-run と本番で比べる重要条件(torch、transformers、CUDA、GPU の型番)。"""
    env = manifest_like["environment"]
    libs = (manifest_like.get("code_state") or {}).get("library_versions", {})
    return {
        "torch": env.get("torch"),
        "transformers": libs.get("transformers"),
        "cuda_runtime": env.get("cuda_runtime"),
        "gpu_names": sorted(g.get("name") for g in env.get("gpus", [])),
    }


def check_environment_match(dry_run_manifest: dict[str, Any], current: dict[str, Any]) -> None:
    """dry-run と本番の重要条件が異なれば拒否する(NFR1.5。再承認が必要)。"""
    a, b = critical_environment(dry_run_manifest), critical_environment(current)
    diff = {k: (a[k], b[k]) for k in a if a[k] != b[k]}
    if diff:
        raise GateError(
            "environment_mismatch",
            "dry-run と本番で重要な環境条件が異なる(本番を停止し、再承認が必要)",
            diff,
        )


# ---------------------------------------------------------------------- C7: g2_verdict.json
_C7_REQUIRED = (
    "verdict_schema_version",
    "experiment_id",
    "verdict",
    "basis",
    "source_run_id",
    "source_manifest_sha256",
    "source_results",
    "spec_ref",
    "interpretation_constraints",
    "created_at",
)


def validate_g2_verdict(
    verdict_path: str | Path, *, expected_spec_sha256: str | None = None
) -> dict[str, Any]:
    """C7 の検証(g3_production_validation)。``inconclusive`` は有効な値で、検証に通る。

    g2_verdict.json は G2 の run の出力先にあるので、参照先の run はその親ディレクトリ。
    """
    p = Path(verdict_path)
    if not p.is_file():
        raise GateError("g2_verdict_missing", f"g2_verdict.json がない: {p}")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise GateError("g2_verdict_malformed", f"JSON として読めない: {e}") from e
    missing = [k for k in _C7_REQUIRED if k not in doc or doc[k] is None]
    if missing:
        raise GateError("g2_verdict_malformed", f"必須項目がない: {missing}")
    if doc["verdict_schema_version"] != 1 or doc["experiment_id"] != "g2":
        raise GateError("g2_verdict_malformed", "verdict_schema_version か experiment_id が不正")
    if doc["verdict"] not in rec.G2_VERDICT_ENUM:
        raise GateError("g2_verdict_malformed", f"verdict の値が不正: {doc['verdict']!r}")
    for sec in ("detection", "recovery", "sham"):
        if sec not in doc["basis"]:
            raise GateError("g2_verdict_malformed", f"basis.{sec} がない")
    run_dir = p.parent
    if run_dir.name != doc["source_run_id"]:
        raise GateError("g2_source_mismatch", "source_run_id が g2_verdict.json の場所と一致しない")
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        raise GateError("g2_source_incomplete", "参照先の G2 run に manifest.json がない(未完了)")
    if _sha_file(manifest_path) != doc["source_manifest_sha256"]:
        raise GateError("g2_source_mismatch", "参照先の manifest.json のハッシュが一致しない")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("execution_status") != "success" or manifest.get("run_kind") != "production":
        raise GateError(
            "g2_source_invalid", "参照先の G2 は execution_status=success かつ production ではない"
        )
    for name, sha in doc["source_results"].items():
        f = run_dir / name
        if not f.is_file() or _sha_file(f) != sha:
            raise GateError("g2_source_mismatch", f"参照先の {name} が一致しない")
    if expected_spec_sha256 is not None and doc["spec_ref"].get("sha256") != expected_spec_sha256:
        raise GateError("g2_spec_mismatch", "spec_ref の sha256 が G3 仕様の参照と整合しない")
    return {"verdict": doc, "sha256": _sha_file(p), "g2_manifest": manifest}


def check_g2_additional_approval(
    approval: dict[str, Any] | None,
    *,
    g3_run_id: str,
    verdict_doc: dict[str, Any],
    verdict_sha256: str,
    upstream_runs: list[dict[str, Any]] | None = None,
) -> None:
    """g2_additional_approval を run と照合する(G2 が established 以外のとき必須)。

    ref の存在だけでは承認済みとしない。G3 の run_id、参照元 G2 の run、g2_verdict_sha256、
    g2_verdict が一致しなければ拒否する。
    """
    if verdict_doc["verdict"] == "established" and approval is None:
        return
    if approval is None:
        raise GateError(
            "g2_additional_approval_required",
            f"G2 が {verdict_doc['verdict']} のため、G3 の production には追加承認が必要",
        )
    try:
        rec.validate_g2_additional_approval(approval)
    except rec.RecordError as e:
        raise GateError("g2_additional_approval_invalid", str(e)) from e
    checks = {
        "g3_run_id": (approval["g3_run_id"], g3_run_id),
        "source_g2_run_id": (approval["source_g2_run_id"], verdict_doc["source_run_id"]),
        "g2_verdict_sha256": (approval["g2_verdict_sha256"], verdict_sha256),
        "g2_verdict": (approval["g2_verdict"], verdict_doc["verdict"]),
    }
    bad = {k: v for k, v in checks.items() if v[0] != v[1]}
    if bad:
        raise GateError("g2_additional_approval_mismatch", "追加承認が run と照合できない", bad)
    if upstream_runs is not None and not any(
        u.get("run_id") == verdict_doc["source_run_id"] for u in upstream_runs
    ):
        raise GateError("g2_additional_approval_mismatch", "upstream_runs に参照元の G2 run がない")


def check_g3_production(
    *,
    g3_run_id: str,
    verdict_path: str | Path,
    approval: dict[str, Any] | None,
    upstream_runs: list[dict[str, Any]] | None = None,
    expected_spec_sha256: str | None = None,
) -> dict[str, Any]:
    """G3 production の事前検査。出力先を作る前に呼ぶ。manifest に書く値を返す。"""
    loaded = validate_g2_verdict(verdict_path, expected_spec_sha256=expected_spec_sha256)
    check_g2_additional_approval(
        approval,
        g3_run_id=g3_run_id,
        verdict_doc=loaded["verdict"],
        verdict_sha256=loaded["sha256"],
        upstream_runs=upstream_runs,
    )
    return {"g2_verdict_sha256": loaded["sha256"], "g2_verdict": loaded["verdict"]["verdict"]}


# ---------------------------------------------------------------------- 記録
def assert_negative_result_saved(run: Any, required_outputs: tuple[str, ...]) -> bool:
    """否定的結果も保存されていること(BR6.4)。必要な出力が欠けていれば拒否する。"""
    missing = [n for n in required_outputs if n not in run.outputs]
    if missing:
        raise GateError("negative_result_not_saved", f"保存されていない出力: {missing}")
    return True


def determinism_record(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """決定性に関する設定の記録(P-2)。設定は変更せず、記録だけを行う。"""
    environ = os.environ if environ is None else environ
    items: dict[str, Any] = {}
    try:
        import torch

        items["torch.are_deterministic_algorithms_enabled"] = bool(
            torch.are_deterministic_algorithms_enabled()
        )
        items["torch.backends.cudnn.deterministic"] = bool(torch.backends.cudnn.deterministic)
        items["torch.backends.cudnn.benchmark"] = bool(torch.backends.cudnn.benchmark)
    except Exception as e:  # noqa: BLE001 - 記録だけなので理由を残して続ける
        for k in (
            "torch.are_deterministic_algorithms_enabled",
            "torch.backends.cudnn.deterministic",
            "torch.backends.cudnn.benchmark",
        ):
            items[k] = {"value": None, "reason": f"torch を読めない: {type(e).__name__}"}
    items["CUBLAS_WORKSPACE_CONFIG"] = environ.get("CUBLAS_WORKSPACE_CONFIG")
    items["PYTHONHASHSEED"] = environ.get("PYTHONHASHSEED")
    return {
        "applied": False,
        "items": items,
        "note": "U0 は設定を変更せず記録だけを行う。適用の可否は dry-run で実測する。",
    }
