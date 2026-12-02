"""U0 共通基盤: 記録(manifest、開始記録、コード状態、環境、承認、分割、保護)の構造と検証。

CPU のみ。モデルも GPU も読まない。検証は dict を受け取って ``RecordError`` を投げる形にし、
JSON にそのまま書ける dict を扱う(契約 C2、C3、C5、C7)。
確認的な成立を表す値(established、not_established、GO、NO_GO)は出力しない(NFR2.7)。
"""

from __future__ import annotations

import re
from typing import Any

SCHEMA_VERSION = 2
RUN_KINDS = ("dry_run", "production", "cpu_test")
EXPERIMENT_IDS = ("g2", "g3", "g4", "g5", "g6", "g7", "g8", "u0_check")
STATUSES = ("completed", "failed")
EXECUTION_STATUSES = ("success", "failed")
GIT_STATUSES = ("tracked_clean", "tracked_modified", "untracked", "unknown")
CODE_ROLES = ("entrypoint", "python_module", "config", "spec", "split_file")
ALLOWED_VERDICTS = ("inconclusive", "not_applicable")
RESERVED_VERDICTS = ("established", "not_established", "GO", "NO_GO")
# C7 の g2_verdict.json の verdict の値域(契約の列挙。U1 が書く値は inconclusive に限る)
G2_VERDICT_ENUM = ("established", "not_established", "inconclusive")

_STATUS_TO_EXECUTION = {"completed": "success", "failed": "failed"}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# v1 の manifest が持つ項目(意味を変えない。v2 は項目を加えるだけ)
V1_REQUIRED = (
    "analysis",
    "run_id",
    "status",
    "started_at",
    "finished_at",
    "command",
    "git_sha",
    "config_path",
    "config_sha256",
)
V2_REQUIRED = (
    "manifest_schema_version",
    "run_id",
    "analysis",
    "experiment_id",
    "run_kind",
    "status",
    "execution_status",
    "started_at",
    "finished_at",
    "command",
    "code_state",
    "environment",
    "inputs_sha256",
    "outputs_sha256",
    "protection",
    "negative_result_saved",
    "start_record_sha256",
)
START_REQUIRED = (
    "manifest_schema_version",
    "run_id",
    "started_at",
    "command",
    "code_state",
    "environment",
    "inputs_sha256",
    "protection_before",
)
G2_ADDITIONAL_APPROVAL_REQUIRED = (
    "ref",
    "g3_run_id",
    "source_g2_run_id",
    "g2_verdict_sha256",
    "g2_verdict",
    "constraints_acknowledged",
    "recorded_at",
)


class RecordError(ValueError):
    """記録の構造や値が契約に反するときの例外。"""


def _need(d: Any, keys: tuple[str, ...], where: str) -> None:
    if not isinstance(d, dict):
        raise RecordError(f"{where}: dict が必要(実際: {type(d).__name__})")
    missing = [k for k in keys if k not in d or d[k] is None]
    if missing:
        raise RecordError(f"{where}: 必須項目がない: {missing}")


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.match(value))


def validate_sha_map(d: Any, where: str) -> None:
    if not isinstance(d, dict):
        raise RecordError(f"{where}: dict が必要")
    for k, v in d.items():
        if not is_sha256(v):
            raise RecordError(f"{where}: {k} の値が SHA-256(64 桁の 16 進)ではない")


def validate_file_ref(d: Any, where: str) -> None:
    _need(d, ("path", "sha256"), where)
    if not is_sha256(d["sha256"]):
        raise RecordError(f"{where}: sha256 が不正")


def validate_code_file(d: Any) -> None:
    _need(d, ("path", "git_status", "role"), "CodeFile")
    if d["git_status"] not in GIT_STATUSES:
        raise RecordError(f"CodeFile: git_status が不正: {d['git_status']}")
    if d["role"] not in CODE_ROLES:
        raise RecordError(f"CodeFile: role が不正: {d['role']}")
    # untracked のファイルは必ず内容ハッシュを持つ(Git の差分に現れないため)
    if d["git_status"] == "untracked" and not is_sha256(d.get("sha256")):
        raise RecordError(f"CodeFile: untracked の {d['path']} は sha256 が必須")
    if "sha256" in d and d["sha256"] is not None and not is_sha256(d["sha256"]):
        raise RecordError(f"CodeFile: {d['path']} の sha256 が不正")


def validate_code_state(d: Any) -> None:
    _need(
        d,
        ("git_sha", "git_diff_sha256", "git_dirty_paths", "code_files", "code_bundle_sha256"),
        "CodeState",
    )
    if not is_sha256(d["git_diff_sha256"]):
        raise RecordError("CodeState: git_diff_sha256 が不正")
    if not is_sha256(d["code_bundle_sha256"]):
        raise RecordError("CodeState: code_bundle_sha256 が不正")
    if not isinstance(d["code_files"], list):
        raise RecordError("CodeState: code_files は list")
    seen: set[str] = set()
    for cf in d["code_files"]:
        validate_code_file(cf)
        if cf["path"] in seen:
            raise RecordError(f"CodeState: code_files に重複: {cf['path']}")
        seen.add(cf["path"])


def validate_environment(d: Any, run_kind: str) -> None:
    _need(d, ("python", "platform", "host", "gpus", "slurm"), "Environment")
    if not isinstance(d["gpus"], list):
        raise RecordError("Environment: gpus は list")
    if run_kind == "cpu_test" and d["gpus"]:
        raise RecordError("Environment: cpu_test では gpus は空")
    if not isinstance(d["slurm"], dict):
        raise RecordError("Environment: slurm は dict")


def validate_approval(d: Any, run_id: str | None = None) -> None:
    _need(d, ("kind", "ref", "recorded_at", "run_id", "conditions"), "ApprovalRecord")
    if d["kind"] not in ("dry_run", "production"):
        raise RecordError(f"ApprovalRecord: kind が不正: {d['kind']}")
    if not isinstance(d["ref"], str) or not d["ref"].strip():
        raise RecordError("ApprovalRecord: ref が空")
    if run_id is not None and d["run_id"] != run_id:
        raise RecordError("ApprovalRecord: run_id が run と一致しない")


def validate_split_record(d: Any) -> None:
    _need(
        d,
        (
            "seed",
            "unit_of_split",
            "ratio",
            "discovery_pair_ids_sha256",
            "confirmation_pair_ids_sha256",
            "n_discovery",
            "n_confirmation",
            "disjoint_verified",
            "source_dataset",
            "prior_usage_review",
        ),
        "SplitRecord",
    )
    if d["unit_of_split"] != "pair_id":
        raise RecordError("SplitRecord: unit_of_split は pair_id")
    if d["disjoint_verified"] is not True:
        raise RecordError("SplitRecord: disjoint_verified が true ではない")
    if int(d["n_discovery"]) < 1 or int(d["n_confirmation"]) < 1:
        raise RecordError("SplitRecord: n_discovery と n_confirmation は 1 以上")
    for k in ("discovery_pair_ids_sha256", "confirmation_pair_ids_sha256"):
        if not is_sha256(d[k]):
            raise RecordError(f"SplitRecord: {k} が不正")
    validate_file_ref(d["source_dataset"], "SplitRecord.source_dataset")
    validate_file_ref(d["prior_usage_review"], "SplitRecord.prior_usage_review")


def validate_start_record(d: Any) -> None:
    _need(d, START_REQUIRED, "StartRecord")
    if d["manifest_schema_version"] != SCHEMA_VERSION:
        raise RecordError("StartRecord: manifest_schema_version が 2 ではない")
    validate_code_state(d["code_state"])
    run_kind = d.get("run_kind", "cpu_test")
    validate_environment(d["environment"], run_kind)
    validate_sha_map(d["inputs_sha256"], "StartRecord.inputs_sha256")
    if (
        not isinstance(d["protection_before"], dict)
        or "listing_digest" not in d["protection_before"]
    ):
        raise RecordError("StartRecord: protection_before に listing_digest がない")
    if d.get("approval") is not None:
        validate_approval(d["approval"], d["run_id"])
    if d.get("spec_ref") is not None:
        validate_file_ref(d["spec_ref"], "StartRecord.spec_ref")


def normalize_manifest(d: dict[str, Any]) -> dict[str, Any]:
    """v1 の manifest を読み込めるようにする。manifest_schema_version がなければ 1。"""
    out = dict(d)
    out.setdefault("manifest_schema_version", 1)
    return out


def assert_no_reserved(obj: Any, where: str = "output", allow_keys: tuple[str, ...] = ()) -> None:
    """確認的な成立を表す語が値として現れたら拒否する(NFR2.7)。

    文字列の値が予約語と完全一致する場合だけを検出する。説明文の一部としての言及は許す。
    ``allow_keys`` は、トップレベルの項目のうち検査しないもの。旧 Gate の「記述的な旧 Gate 判定」
    (``legacy_gate``、``gate_decision``)は、科学的判定とは別の項目として GO / NO_GO を持てる(C6)。
    """
    stack: list[tuple[str, Any]] = []
    if isinstance(obj, dict) and allow_keys:
        for k, v in obj.items():
            if k not in allow_keys:
                stack.append((f"{where}.{k}", v))
    else:
        stack.append((where, obj))
    while stack:
        path, cur = stack.pop()
        if isinstance(cur, dict):
            for k, v in cur.items():
                stack.append((f"{path}.{k}", v))
        elif isinstance(cur, (list, tuple)):
            for i, v in enumerate(cur):
                stack.append((f"{path}[{i}]", v))
        elif isinstance(cur, str) and cur in RESERVED_VERDICTS:
            raise RecordError(f"{path}: 予約語 {cur!r} は出力しない(確認的判定は行わない)")


def validate_scientific_verdict(verdict: Any, execution_status: str) -> None:
    """科学的判定の値域(inconclusive または not_applicable)。実行失敗は not_applicable。"""
    if verdict is None:
        return
    if verdict in RESERVED_VERDICTS:
        raise RecordError(f"scientific_verdict に予約語 {verdict!r} は使えない")
    if verdict not in ALLOWED_VERDICTS:
        raise RecordError(f"scientific_verdict が許可された値ではない: {verdict!r}")
    if execution_status == "failed" and verdict != "not_applicable":
        raise RecordError("execution_status=failed の run は scientific_verdict=not_applicable")


def validate_g2_additional_approval(d: Any) -> None:
    """C2 の g2_additional_approval の構造。ref の存在だけで承認済みとはみなさない。"""
    _need(d, G2_ADDITIONAL_APPROVAL_REQUIRED, "g2_additional_approval")
    if not isinstance(d["ref"], str) or not d["ref"].strip():
        raise RecordError("g2_additional_approval: ref が空")
    if not is_sha256(d["g2_verdict_sha256"]):
        raise RecordError("g2_additional_approval: g2_verdict_sha256 が不正")
    if d["g2_verdict"] not in G2_VERDICT_ENUM:
        raise RecordError(f"g2_additional_approval: g2_verdict が不正: {d['g2_verdict']}")
    if d["constraints_acknowledged"] is not True:
        raise RecordError("g2_additional_approval: 解釈上の制約の確認(true)が必要")


def validate_manifest(d: dict[str, Any]) -> None:
    """manifest.json の検証。v1 は v1 の必須項目だけ、v2 は v2 の必須項目を検証する。"""
    m = normalize_manifest(d)
    version = m["manifest_schema_version"]
    if version == 1:
        _need(m, V1_REQUIRED, "Manifest(v1)")
        if m["status"] not in STATUSES and m["status"] != "verification_failed":
            raise RecordError(f"Manifest(v1): status が不正: {m['status']}")
        return
    if version != SCHEMA_VERSION:
        raise RecordError(f"Manifest: 未知の manifest_schema_version: {version}")
    _need(m, V2_REQUIRED, "Manifest(v2)")
    for k in V1_REQUIRED:
        if k not in m:
            raise RecordError(f"Manifest(v2): v1 の項目 {k} がない(v1 の意味は変えない)")
    if m["status"] not in STATUSES:
        raise RecordError(f"Manifest: status が不正: {m['status']}")
    if m["execution_status"] not in EXECUTION_STATUSES:
        raise RecordError(f"Manifest: execution_status が不正: {m['execution_status']}")
    if _STATUS_TO_EXECUTION[m["status"]] != m["execution_status"]:
        raise RecordError("Manifest: status と execution_status が対応しない")
    if m["experiment_id"] not in EXPERIMENT_IDS:
        raise RecordError(f"Manifest: experiment_id が不正: {m['experiment_id']}")
    if m["run_kind"] not in RUN_KINDS:
        raise RecordError(f"Manifest: run_kind が不正: {m['run_kind']}")
    validate_code_state(m["code_state"])
    validate_environment(m["environment"], m["run_kind"])
    validate_sha_map(m["inputs_sha256"], "Manifest.inputs_sha256")
    validate_sha_map(m["outputs_sha256"], "Manifest.outputs_sha256")
    if not is_sha256(m["start_record_sha256"]):
        raise RecordError("Manifest: start_record_sha256 が不正")
    if not isinstance(m["negative_result_saved"], bool):
        raise RecordError("Manifest: negative_result_saved は bool")
    prot = m["protection"]
    if not isinstance(prot, dict) or "unchanged" not in prot:
        raise RecordError("Manifest: protection に unchanged がない")
    if m["run_kind"] in ("dry_run", "production"):
        validate_approval(m.get("approval"), m["run_id"])
        if not (m["environment"].get("slurm") or {}).get("job_id"):
            raise RecordError("Manifest: GPU 実行には slurm.job_id が必要")
    if m.get("approval") is not None:
        validate_approval(m["approval"], m["run_id"])
    if m.get("split") is not None:
        _need(m["split"], ("seed", "ratio"), "Manifest.split")
    if m.get("spec_ref") is not None:
        validate_file_ref(m["spec_ref"], "Manifest.spec_ref")
    if m.get("g2_additional_approval") is not None:
        validate_g2_additional_approval(m["g2_additional_approval"])
    validate_scientific_verdict(m.get("scientific_verdict"), m["execution_status"])
    if m["execution_status"] == "failed" and m.get("scientific_verdict") not in (
        None,
        "not_applicable",
    ):
        raise RecordError("Manifest: 失敗 run の科学的判定は not_applicable")
    if prot.get("unchanged") is False and m["execution_status"] != "failed":
        raise RecordError("Manifest: 保護範囲に変更があるのに execution_status が failed ではない")
