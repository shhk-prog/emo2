"""U0 共通基盤: run の確保・書き込み・manifest(契約 C1、C2、BR1.1〜1.5、BR2.1〜2.6)。

既存の ``ReanalysisRun`` は呼ばず、独立のクラスで実装する(BR1.5)。

- 出力先は ``<output_root>/<analysis>/<run_id>/``。``os.mkdir``(``exist_ok`` なし)で原子的に確保し、
  すでに存在すれば ``RunExistsError`` で拒否して既存を一切変更しない。
- 書き込みは一時ファイルに書いてから、上書きしない形で置く。部分的な JSON を残さない。
- ``manifest.start.json`` は開始時に 1 度、``manifest.json`` は終了時に 1 度だけ作る。
  ``manifest.json`` がなければ「未完了」で、成功結果として使わない。
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import u0_protection as prot
import u0_records as rec

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATTERN = r"^[a-z0-9][a-z0-9_-]{2,63}$"
RESERVED_FILES = ("manifest.start.json", "manifest.json", "run.log")
_ANALYSIS_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_GIT_STATUS_MAP = {
    "clean": "tracked_clean",
    "modified": "tracked_modified",
    "untracked": "untracked",
    "unknown": "unknown",
}


class RunExistsError(FileExistsError):
    """出力先がすでに存在する(重複 run_id、同時確保の負け)。既存は変更しない。"""


class RunWriteError(RuntimeError):
    """出力先の外・既存ファイル・入力への書き込みなど、書き込み規則への違反。"""


class RunStateError(RuntimeError):
    """開始前の finish、二重の finish など、状態遷移の違反。"""


def now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_json(obj: Any) -> Any:
    """NaN と無限大を null に、numpy の値を Python の値にして、JSON に書ける形にする。"""
    try:
        import numpy as np
    except ImportError:  # pragma: no cover - numpy は必須依存
        np = None
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if np is not None:
        if isinstance(obj, np.ndarray):
            return sanitize_json(obj.tolist())
        if isinstance(obj, np.generic):
            return sanitize_json(obj.item())
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def _dump_json(obj: Any) -> bytes:
    text = json.dumps(sanitize_json(obj), indent=2, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode("utf-8")


def _atomic_write_new(path: Path, data: bytes) -> None:
    """一時ファイルに書いてから、既存を上書きしない形で置く。失敗時は何も残さない。"""
    if path.exists() or path.is_symlink():
        raise RunWriteError(f"既存のファイルは上書きしない: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)  # 既存があれば FileExistsError(原子的に上書きを拒否)
        except FileExistsError as e:
            raise RunWriteError(f"既存のファイルは上書きしない: {path}") from e
        except OSError:
            # link を使えないファイルシステム(NAS など)では、存在確認の後に rename する
            if path.exists():
                raise RunWriteError(f"既存のファイルは上書きしない: {path}") from None
            os.replace(tmp, path)
            return
    finally:
        if tmp.exists():
            tmp.unlink()


def _git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        ).stdout
    except Exception:  # noqa: BLE001 - 記録だけなので失敗しても続ける
        return ""


def git_head_sha() -> str:
    return _git("rev-parse", "HEAD").strip() or "nogit"


# 実機の経路(u0_model)が遅延 import する既存ライブラリ。sys.modules に現れない時点でも記録する。
RUNTIME_DEPENDENCIES = (
    "src/affective_empathy_eval/likelihood.py",
    "src/affective_empathy_eval/models/hooks.py",
    "src/affective_empathy_eval/models/adapters.py",
    "src/affective_empathy_eval/models/registry.py",
    "src/affective_empathy_eval/interventions.py",
    "src/affective_empathy_eval/prompts.py",
    "src/affective_empathy_eval/data.py",
)

# (関数名, 必須の引数)。実機の経路が使う機能。無いと実行時に TypeError なので起動前に拒否する。
RUNTIME_CAPABILITIES = (
    ("compute_sequence_likelihoods_for_candidates", "raw_recorder"),
    ("compute_sequence_likelihoods_for_candidates", "generation_patch"),
)


def check_runtime_capabilities() -> dict[str, Any]:
    """likelihood.py が実機の経路に必要な引数を持つかを、モデルを読まずに検査する。"""
    import inspect

    from affective_empathy_eval import likelihood

    found: dict[str, bool] = {}
    for func, param in RUNTIME_CAPABILITIES:
        fn = getattr(likelihood, func, None)
        found[f"{func}({param})"] = bool(fn) and param in inspect.signature(fn).parameters
    return {"ok": all(found.values()), "capabilities": found}


def build_code_state(
    entrypoint: str,
    extra_files: list[tuple[str, str]] | None = None,
    *,
    library_names: list[str] | None = None,
) -> dict[str, Any]:
    """コードの状態(CodeState)。呼び出す g1_common は薄いラッパーに閉じる(変更に備える)。

    ``extra_files`` は (パス, role)。読み込まれた Python は sys.modules から集める。
    未追跡のファイルは Git の差分に現れないので、内容の SHA-256 を必ず記録する。
    """
    from importlib import metadata

    import g1_common

    extra = list(extra_files or [])
    dep_files = [d for d in RUNTIME_DEPENDENCIES if (PROJECT_ROOT / d).is_file()]
    hashes = g1_common.collect_code_hashes([entrypoint, *[p for p, _ in extra], *dep_files])
    states = g1_common.git_path_states(sorted(hashes))
    roles = {p: r for p, r in extra}
    code_files = []
    for path in sorted(hashes):
        if path == Path(entrypoint).as_posix():
            role = "entrypoint"
        else:
            role = roles.get(path, "python_module")
        code_files.append(
            {
                "path": path,
                "sha256": hashes[path],
                "git_status": _GIT_STATUS_MAP.get(states.get(path, "unknown"), "unknown"),
                "role": role,
            }
        )
    diff = subprocess.run(
        ["git", "diff", "HEAD", "--binary"], cwd=PROJECT_ROOT, capture_output=True, timeout=300
    ).stdout
    versions: dict[str, str] = {}
    for name in library_names or ["torch", "transformers", "numpy", "scipy", "pandas"]:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = "not_installed"
    caps = check_runtime_capabilities()
    uncommitted = [
        c["path"]
        for c in code_files
        if c["role"] == "python_module" and c["git_status"] in ("tracked_modified", "untracked")
    ]
    return {
        "runtime_dependency_paths": dep_files,
        "runtime_capabilities": caps,
        "uncommitted_code_dependencies": uncommitted,
        "git_sha": git_head_sha(),
        "git_diff_sha256": hashlib.sha256(diff).hexdigest(),
        "git_dirty_paths": [ln for ln in _git("status", "--porcelain").splitlines() if ln],
        "entrypoint": Path(entrypoint).as_posix(),
        "code_files": code_files,
        "code_bundle_sha256": g1_common.code_bundle_sha256(hashes),
        "library_versions": versions,
    }


def build_environment(device: str, run_kind: str) -> dict[str, Any]:
    """実行環境(Environment)。GPU 計算は行わない。cpu_test の gpus は空にする。"""
    import platform

    import g1_common

    raw = g1_common.collect_g1b_environment(device)
    gpus: list[dict[str, Any]] = []
    if run_kind != "cpu_test" and raw.get("torch_device_name"):
        gpus.append(
            {
                "name": raw.get("torch_device_name"),
                "uuid": raw.get("torch_device_uuid"),
                "memory_gb": round((raw.get("torch_device_total_memory_mib") or 0) / 1024, 1),
            }
        )
    slurm = raw.get("slurm") or {}
    smi = raw.get("nvidia_smi") or {}
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "host": raw.get("host"),
        "torch": raw.get("torch"),
        "cuda_runtime": raw.get("torch_cuda"),
        "cudnn": raw.get("cudnn"),
        "driver": (smi.get("driver_version") if isinstance(smi, dict) else None),
        "gpus": gpus,
        "slurm": {
            "job_id": slurm.get("SLURM_JOB_ID"),
            "partition": slurm.get("SLURM_JOB_PARTITION"),
            "node": slurm.get("SLURM_JOB_NODELIST"),
        },
    }


class U0Run:
    """1 回の実験の実行。出力先ディレクトリ 1 つに対応する。"""

    def __init__(
        self, out_dir: Path, run_id: str, analysis: str, experiment_id: str, run_kind: str
    ):
        self.out_dir = out_dir
        self.run_id = run_id
        self.analysis = analysis
        self.experiment_id = experiment_id
        self.run_kind = run_kind
        self.started_at: str | None = None
        self.inputs: dict[str, str] = {}
        self._input_paths: set[Path] = set()
        self.outputs: dict[str, str] = {}
        self._start: dict[str, Any] | None = None
        self._start_sha: str | None = None
        self._extras: dict[str, Any] = {}
        self.manifest: dict[str, Any] | None = None
        self.protection_probe: Any = None

    # ------------------------------------------------------------------ 確保
    @classmethod
    def allocate(
        cls,
        output_root: str | Path,
        analysis: str,
        experiment_id: str,
        run_kind: str,
        *,
        run_id: str | None = None,
        git_sha: str = "nogit",
        config_sha256: str = "",
        pattern: str = DEFAULT_PATTERN,
    ) -> U0Run:
        if experiment_id not in rec.EXPERIMENT_IDS:
            raise RunWriteError(f"experiment_id が不正: {experiment_id}")
        if run_kind not in rec.RUN_KINDS:
            raise RunWriteError(f"run_kind が不正: {run_kind}")
        if not _ANALYSIS_RE.match(analysis):
            raise RunWriteError(f"analysis 名が不正: {analysis}")
        if run_id is not None:
            if not re.match(pattern, run_id):
                raise RunWriteError(f"run_id がパターンに一致しない: {run_id!r}")
        else:
            utc = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            run_id = f"{utc}_{git_sha[:7]}_{config_sha256[:8]}_{secrets.token_hex(4)}"
        root = Path(output_root)
        if not root.is_absolute():
            root = PROJECT_ROOT / root
        parent = root / analysis
        parent.mkdir(parents=True, exist_ok=True)
        out_dir = parent / run_id
        try:
            os.mkdir(out_dir)  # exist_ok を使わない: 同時確保は 1 つだけ成功する
        except FileExistsError as e:
            raise RunExistsError(f"出力先がすでに存在する(既存は変更しない): {out_dir}") from e
        if out_dir.resolve().parent != parent.resolve():
            raise RunWriteError("出力先が output_root/analysis の直下ではない")
        run = cls(out_dir, run_id, analysis, experiment_id, run_kind)
        run.log("allocate", f"run_id={run_id} run_kind={run_kind} experiment_id={experiment_id}")
        return run

    # ------------------------------------------------------------------ 書き込み規則
    def _target(self, name: str, *, internal: bool = False) -> Path:
        p = Path(name)
        if p.is_absolute() or ".." in p.parts or not p.parts:
            raise RunWriteError(f"出力先の外には書けない: {name!r}")
        if not internal and p.as_posix() in RESERVED_FILES:
            raise RunWriteError(f"{name} は U0 が管理するファイル(直接は書けない)")
        target = (self.out_dir / p).resolve()
        if self.out_dir.resolve() not in target.parents:
            raise RunWriteError(f"出力先の外には書けない: {name!r}")
        if target in self._input_paths:
            raise RunWriteError(f"入力ファイルには書けない: {name!r}")
        return target

    def register_input(self, path: str | Path) -> str:
        p = Path(path)
        p = p if p.is_absolute() else PROJECT_ROOT / p
        rp = p.resolve()
        if self.out_dir.resolve() in rp.parents:
            raise RunWriteError(f"出力先の中のファイルは入力にできない: {path}")
        sha = prot.sha256_file(rp)
        try:
            key = rp.relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            key = str(rp)
        self.inputs[key] = sha
        self._input_paths.add(rp)
        return sha

    def _write(self, name: str, data: bytes) -> Path:
        target = self._target(name)
        _atomic_write_new(target, data)
        self.outputs[Path(name).as_posix()] = hashlib.sha256(data).hexdigest()
        return target

    def write_bytes(self, name: str, data: bytes) -> Path:
        return self._write(name, data)

    def write_text(self, name: str, text: str) -> Path:
        return self._write(name, text.encode("utf-8"))

    def write_json(self, name: str, obj: Any, allow_keys: tuple[str, ...] = ()) -> Path:
        """JSON を書く。確認的な予約語は拒否する(allow_keys のトップレベル項目だけは検査しない)。"""
        rec.assert_no_reserved(obj, where=name, allow_keys=allow_keys)
        return self._write(name, _dump_json(obj))

    def write_csv(self, name: str, df: Any) -> Path:
        return self._write(name, df.to_csv(index=False).encode("utf-8"))

    def output_path(self, name: str) -> Path:
        """外部ライブラリ(np.savez など)が直接書く場合のパス。書いた後に register_output を呼ぶ。"""
        target = self._target(name)
        if target.exists():
            raise RunWriteError(f"既存のファイルは上書きしない: {name!r}")
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def register_output(self, name: str) -> str:
        target = self._target(name)
        sha = prot.sha256_file(target)
        self.outputs[Path(name).as_posix()] = sha
        return sha

    def log(self, stage: str, message: str) -> None:
        line = f"{now_utc()}\t{stage}\t{message}\n"
        with open(self.out_dir / "run.log", "a", encoding="utf-8") as f:
            f.write(line)

    # ------------------------------------------------------------------ manifest
    def begin(
        self,
        *,
        command: list[str],
        code_state: dict[str, Any],
        environment: dict[str, Any],
        protection_before: dict[str, Any],
        config_path: str | None = None,
        config_sha256: str | None = None,
        seeds: dict[str, Any] | None = None,
        approval: dict[str, Any] | None = None,
        spec_ref: dict[str, Any] | None = None,
        split: dict[str, Any] | None = None,
        upstream_runs: list[dict[str, Any]] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """manifest.start.json を 1 度だけ作る。必須項目が欠けていれば開始を拒否する。"""
        if self._start is not None:
            raise RunStateError("開始記録はすでに作成済み")
        self.started_at = now_utc()
        start = {
            "manifest_schema_version": rec.SCHEMA_VERSION,
            "run_id": self.run_id,
            "analysis": self.analysis,
            "experiment_id": self.experiment_id,
            "run_kind": self.run_kind,
            "started_at": self.started_at,
            "command": list(command),
            "code_state": code_state,
            "environment": environment,
            "approval": approval,
            "inputs_sha256": dict(self.inputs),
            "protection_before": prot.public_digest(protection_before),
            "spec_ref": spec_ref,
        }
        rec.validate_start_record(start)
        if self.run_kind in ("dry_run", "production") and approval is None:
            raise RunStateError("GPU 実行(dry_run、production)には承認の記録が必要")
        data = _dump_json(start)
        _atomic_write_new(self._target("manifest.start.json", internal=True), data)
        self._start = start
        self._start_sha = hashlib.sha256(data).hexdigest()
        self._extras = {
            "config_path": config_path,
            "config_sha256": config_sha256,
            "seeds": seeds or {},
            "split": split,
            "upstream_runs": upstream_runs or [],
            **(extra or {}),
        }
        self.log("begin", "manifest.start.json を作成")
        return start

    def finish(
        self,
        status: str,
        error: str | None = None,
        *,
        protection_check: dict[str, Any] | None = None,
        negative_result_saved: bool = False,
        scientific_verdict: str | None = None,
        notes: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """manifest.json を 1 度だけ作る。保護範囲に変更があれば、成功扱いにしない(BR5.1)。"""
        if self._start is None:
            raise RunStateError("開始記録がない run は finish できない")
        if self.manifest is not None:
            raise RunStateError("manifest.json はすでに作成済み(1 度だけ作る)")
        if status not in rec.STATUSES:
            raise RunStateError(f"status が不正: {status}")
        reserved = {
            "status",
            "execution_status",
            "protection",
            "scientific_verdict",
            "error",
            "run_id",
            "analysis",
            "experiment_id",
            "run_kind",
            "start_record_sha256",
            "manifest_schema_version",
        }
        clash = reserved & set(extra or {})
        if clash:  # 判定や保護の結果を、extra で上書きして成功に見せかけることを許さない
            raise RunStateError(f"extra で上書きできない項目: {sorted(clash)}")
        if protection_check is None and status == "completed":
            raise RunStateError("成功の記録には保護の検査(protection_check)が必要")
        check = protection_check or {"unchanged": None, "note": "not_evaluated"}
        if check.get("unchanged") is False and status == "completed":
            status, error = "failed", "protected_path_modified"
        execution_status = "success" if status == "completed" else "failed"
        verdict = "not_applicable" if execution_status == "failed" else scientific_verdict
        rec.validate_scientific_verdict(verdict, execution_status)

        start = self._start
        env = start["environment"]
        manifest: dict[str, Any] = {
            # v1 の項目(意味は変えない)
            "analysis": self.analysis,
            "run_id": self.run_id,
            "status": status,
            "error": error,
            "role": "rebuttal_additional_experiment",
            "replaces_primary_analysis": False,
            "started_at": start["started_at"],
            "finished_at": now_utc(),
            "command": start["command"],
            "git_sha": start["code_state"]["git_sha"],
            "git_dirty_paths": start["code_state"]["git_dirty_paths"],
            "config_path": self._extras.get("config_path"),
            "config_sha256": self._extras.get("config_sha256"),
            "python": env["python"],
            "platform": env["platform"],
            "host": env["host"],
            "inputs_sha256": dict(self.inputs),
            "outputs_sha256": {k: v for k, v in self.outputs.items() if k not in RESERVED_FILES},
            "notes": notes,
            # v2 の追加項目
            "manifest_schema_version": rec.SCHEMA_VERSION,
            "execution_status": execution_status,
            "experiment_id": self.experiment_id,
            "run_kind": self.run_kind,
            "code_state": start["code_state"],
            "environment": env,
            "seeds": self._extras.get("seeds", {}),
            "split": self._extras.get("split"),
            "approval": start.get("approval"),
            "protection": check,
            "spec_ref": start.get("spec_ref"),
            "upstream_runs": self._extras.get("upstream_runs", []),
            "negative_result_saved": bool(negative_result_saved),
            "scientific_verdict": verdict,
            "start_record_sha256": self._start_sha,
        }
        for (
            k,
            v,
        ) in self._extras.items():  # begin() の extra(phase、determinism など)も manifest に残す
            manifest.setdefault(k, v)
        manifest.update(extra or {})
        rec.validate_manifest(manifest)
        rec.assert_no_reserved(manifest, where="manifest")
        _atomic_write_new(self._target("manifest.json", internal=True), _dump_json(manifest))
        self.manifest = manifest
        self.log("finish", f"status={status} error={error}")
        return manifest

    def __enter__(self) -> U0Run:
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is not None and self._start is not None and self.manifest is None:
            check = None
            try:
                check = self.protection_probe() if self.protection_probe else None
            except Exception:  # noqa: BLE001 - 例外処理中なので、保護の再検査の失敗は握りつぶす
                check = None
            self.log("exception", f"{exc_type.__name__}: {exc}")
            self.finish("failed", error=f"{exc_type.__name__}: {exc}", protection_check=check)
        return False


def run_state(out_dir: str | Path) -> str:
    """run の状態: absent / allocated / started / completed / failed / invalid。

    ``started``(manifest.start.json のみ)は未完了で、成功結果として使わない(BR2.6)。
    """
    d = Path(out_dir)
    if not d.is_dir():
        return "absent"
    final, start = d / "manifest.json", d / "manifest.start.json"
    if final.exists():
        try:
            m = json.loads(final.read_text(encoding="utf-8"))
            rec.validate_manifest(m)
        except (ValueError, OSError):
            return "invalid"
        return "completed" if m.get("status") == "completed" else "failed"
    return "started" if start.exists() else "allocated"


def is_usable_result(out_dir: str | Path) -> bool:
    return run_state(out_dir) == "completed"
