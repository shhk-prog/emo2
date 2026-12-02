"""E1・E2 専用の run 管理（追記専用・証跡・承認の保証）。

`scripts/rebuttal/u0_runs.py` と同等の保証を、`u0_*` を import せずに実装する
（U10。G6 が並行作業中）。
保証（計画 §4.4）:
- 出力先 ``<output_root>/<analysis>/<run_id>/`` を ``os.mkdir``（``exist_ok`` なし）で
  原子的に確保する
- ファイルは新規作成のみ（一時ファイル→リンク。既存なら拒否）。出力先の外・入力ファイルへは書かない
- 開始記録・manifest は管理ファイル（呼び出し側は直接書けない）。manifest は 1 度だけ
- GPU 実行（dry_run・production）は、承認の参照と SLURM のジョブ ID なしに開始できない
- 成功の記録には作業木の保護検査（実行前後のハッシュの比較）が必要
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from affective_empathy_eval.future_prereg import check_upstream_api, enforce_upstream_api

EXPERIMENT_IDS = ("e1", "e2")
# cpu_test: 合成データ（scratch に書く）。
# cpu_analysis: 保存済みの出力の CPU 後処理（GPU を使わない）
RUN_KINDS = ("cpu_test", "cpu_analysis", "dry_run", "production")
GPU_RUN_KINDS = ("dry_run", "production")
STATUSES = ("completed", "failed")
RUN_ID_RE = re.compile(r"^e[12]_[a-z0-9]+_\d{3}$")
ANALYSIS_RE = re.compile(r"^[a-z0-9_]+$")
MANAGED_FILES = ("run_start.json", "manifest.json")
# 出力を results/ の外（scratch/）に隔離する run 種別（R-03）
ISOLATED_KINDS = ("cpu_test", "dry_run")
# 上流コードの固定（spec.upstream_api）の検査が必須の run 種別（R-01）。
# cpu_analysis は上流コードを使わないので任意。
UPSTREAM_CHECKED_KINDS = ("cpu_test", "dry_run", "production")
# 承認参照の形式（R-04）: ``<種類>:<ID>``。種類は決定ログの行・メッセージ・チケットのどれか。
APPROVAL_REF_RE = re.compile(r"^(decision_log|message|ticket):[A-Za-z0-9][A-Za-z0-9_.-]{3,63}$")
APPROVAL_NOTE = (
    "形式の検査のみ。承認の記録そのもの（決定ログ・承認の発言）との照合はしていない。"
    "GPU 実行の承認は、run_id ごとに著者が確認する"
)


class RunExistsError(FileExistsError):
    """出力先がすでに存在する（既存は変更しない）。"""


class RunWriteError(RuntimeError):
    """上書き・範囲外の書き込みなど、追記専用の違反。"""


class RunStateError(RuntimeError):
    """run の状態遷移の違反。"""


def output_root_for(exp: dict[str, Any], run_kind: str) -> str:
    """run 種別ごとの出力の根。cpu_test・dry_run は scratch/、他は設定の output_root（R-03）。"""
    key = {
        "cpu_test": "cpu_test_output_root",
        "dry_run": "dry_run_output_root",
    }.get(run_kind, "output_root")
    return str(exp[key])


def validate_approval_ref(ref: str | None) -> str:
    """承認参照の**形式**を検査して返す（``decision_log:ID`` など）。

    形式の検査であり、実際に承認されたことの確認ではない（manifest の ``approval_check`` に明記）。
    """
    s = (ref or "").strip()
    if not APPROVAL_REF_RE.match(s):
        raise RunStateError(
            "GPU 実行（dry_run、production）には承認の参照が必要"
            "（形式: decision_log:ID / message:ID / ticket:ID）"
        )
    return s


def now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dump_json(obj: Any) -> bytes:
    return (
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, default=str) + "\n"
    ).encode()


def _atomic_write_new(path: Path, data: bytes) -> None:
    """既存を上書きしない新規作成（一時ファイルに書いてからハードリンク）。"""
    if path.exists() or path.is_symlink():
        raise RunWriteError(f"既存のファイルは上書きしない: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp{os.getpid()}")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)  # 既存なら FileExistsError（原子的）
        except FileExistsError as e:
            raise RunWriteError(f"既存のファイルは上書きしない: {path}") from e
    finally:
        if tmp.exists():
            tmp.unlink()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def take_digest(
    roots: list[str | Path],
    *,
    exclude_dirs: list[str | Path] | None = None,
) -> dict[str, str]:
    """保護対象（既存の成果物）のファイルごとの SHA-256。実行の前後で比べる。

    ``exclude_dirs`` に指定されたディレクトリ配下（自身の run 出力先など）は除外する。
    """
    excluded = [Path(d).resolve() for d in (exclude_dirs or [])]

    def _is_excluded(path: Path) -> bool:
        if not excluded:
            return False
        rp = path.resolve()
        return any(rp == ex or ex in rp.parents for ex in excluded)

    out: dict[str, str] = {}
    for r in roots:
        root = Path(r)
        if root.is_file():
            if not _is_excluded(root):
                out[str(root)] = sha256_file(root)
        elif root.is_dir():
            for p in sorted(root.rglob("*")):
                if p.is_file() and not p.name.startswith("._") and not _is_excluded(p):
                    out[str(p)] = sha256_file(p)
    return out


def compare_digests(before: dict[str, str], after: dict[str, str]) -> dict[str, Any]:
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return {
        "unchanged": not (added or removed or changed),
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def code_state(files: list[str | Path]) -> dict[str, Any]:
    """import した各ファイルの SHA-256 と git の状態。

    G6 の変更ファイルも、読んだ時点のハッシュで記録する。
    """
    hashes = {}
    for f in files:
        p = Path(f)
        hashes[str(p)] = sha256_file(p) if p.is_file() else None
    head = _git("rev-parse", "HEAD")
    dirty = bool(_git("status", "--porcelain", "--untracked-files=no"))
    return {"files_sha256": hashes, "git_head": head or "unknown", "git_dirty": dirty}


def _git(*args: str) -> str:
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=30, check=False)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def environment_record(run_kind: str) -> dict[str, Any]:
    env: dict[str, Any] = {
        "run_kind": run_kind,
        "python": sys.version.split()[0],
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
    }
    if run_kind in GPU_RUN_KINDS:
        try:
            import torch  # noqa: PLC0415

            env["torch"] = torch.__version__
            env["cuda_available"] = bool(torch.cuda.is_available())
            if torch.cuda.is_available():
                env["gpu_name"] = torch.cuda.get_device_name(0)
        except Exception as e:  # GPU 環境でなければ記録だけ
            env["torch_error"] = repr(e)
    return env


class FutureRun:
    """E1・E2 の 1 run。出力先の確保から manifest まで。"""

    def __init__(
        self,
        output_root: str | Path,
        analysis: str,
        run_id: str,
        *,
        experiment_id: str,
        run_kind: str,
        inputs: list[str | Path] | None = None,
    ):
        if experiment_id not in EXPERIMENT_IDS:
            raise RunWriteError(f"experiment_id が不正: {experiment_id}")
        if run_kind not in RUN_KINDS:
            raise RunWriteError(f"run_kind が不正: {run_kind}")
        if not ANALYSIS_RE.match(analysis or ""):
            raise RunWriteError(f"analysis 名が不正: {analysis}")
        if not RUN_ID_RE.match(run_id or "") or not run_id.startswith(experiment_id + "_"):
            raise RunWriteError(f"run_id がパターンに一致しない: {run_id!r}")
        if run_kind in ISOLATED_KINDS and "results" in Path(output_root).resolve().parts:
            # results/ は追記専用の記録。cpu_test と GPU の dry_run の出力は
            # results/ の外（scratch/）に書く（R-03）
            raise RunWriteError(
                f"{run_kind} の出力は results/ 配下に書けない（scratch/ に隔離する）: {output_root}"
            )
        self.experiment_id = experiment_id
        self.run_kind = run_kind
        self.analysis = analysis
        self.run_id = run_id
        self.inputs = [Path(p).resolve() for p in (inputs or [])]
        parent = Path(output_root) / analysis
        parent.mkdir(parents=True, exist_ok=True)
        out = parent / run_id
        try:
            os.mkdir(out)  # exist_ok を使わない: 同時確保は 1 つだけ成功する
        except FileExistsError as e:
            raise RunExistsError(f"出力先がすでに存在する（既存は変更しない）: {out}") from e
        if out.resolve().parent != parent.resolve():
            raise RunWriteError("出力先が output_root/analysis の直下ではない")
        self.out_dir = out
        self._started = False
        self._finished = False
        self._digest_before: dict[str, str] | None = None
        self._protect_roots: list[str | Path] = []

    # ------------------------------------------------------------------ 書き込み
    def _target(self, name: str) -> Path:
        p = (self.out_dir / name).resolve()
        if self.out_dir.resolve() not in p.parents:
            raise RunWriteError(f"出力先の外には書けない: {name!r}")
        if p.name in MANAGED_FILES and p.parent == self.out_dir.resolve():
            raise RunWriteError(f"{name} は run 管理が書くファイル（直接は書けない）")
        if p in self.inputs:
            raise RunWriteError(f"入力ファイルには書けない: {name!r}")
        return p

    def write_bytes(self, name: str, data: bytes) -> Path:
        p = self._target(name)
        _atomic_write_new(p, data)
        return p

    def write_json(self, name: str, obj: Any) -> Path:
        return self.write_bytes(name, _dump_json(obj))

    def write_text(self, name: str, text: str) -> Path:
        return self.write_bytes(name, text.encode())

    # ------------------------------------------------------------------ 状態遷移
    def start(
        self,
        *,
        spec_hash: str,
        approval_ref: str | None = None,
        slurm_job_id: str | None = None,
        protect_roots: list[str | Path] | None = None,
        code_files: list[str | Path] | None = None,
        stimuli_sha256: str | None = None,
        independence: dict[str, Any] | None = None,
        upstream_api: dict[str, Any] | None = None,
        repo_root: str | Path | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        if self._started:
            raise RunStateError("開始記録はすでに作成済み")
        upstream_report: dict[str, Any] | None = None
        if self.run_kind in UPSTREAM_CHECKED_KINDS:
            # 上流コード（u0_model など）の固定は、cpu_test・dry_run・production で必須（R-01）。
            # 不一致なら、GPU を使う前・テストが「通った」と誤解される前に止める。
            if upstream_api is None:
                raise RunStateError(
                    f"{self.run_kind} には上流 API の固定（spec.upstream_api）の検査が必要"
                )
            upstream_report = check_upstream_api(upstream_api, repo_root or Path.cwd())
            enforce_upstream_api(upstream_report, self.run_kind)
        elif upstream_api is not None:
            upstream_report = check_upstream_api(upstream_api, repo_root or Path.cwd())
            enforce_upstream_api(upstream_report, self.run_kind)
        if self.run_kind in GPU_RUN_KINDS:
            approval_ref = validate_approval_ref(approval_ref)
            if not (slurm_job_id and str(slurm_job_id).strip()):
                raise RunStateError("GPU 実行には SLURM のジョブ ID が必要")
        self._protect_roots = list(protect_roots or [])
        self._digest_before = take_digest(self._protect_roots, exclude_dirs=[self.out_dir])
        rec = {
            "experiment_id": self.experiment_id,
            "analysis": self.analysis,
            "run_id": self.run_id,
            "run_kind": self.run_kind,
            "started_at": now_utc(),
            "spec_hash": spec_hash,
            "approval_ref": approval_ref,
            "slurm_job_id": slurm_job_id,
            "code_state": code_state(code_files or []),
            "environment": environment_record(self.run_kind),
            "inputs_sha256": {
                str(p): (sha256_file(p) if p.is_file() else None) for p in self.inputs
            },
            "stimuli_sha256": stimuli_sha256,
            "independence": independence,
            "upstream_api_check": upstream_report,
            "approval_check": {
                "format_validated": self.run_kind in GPU_RUN_KINDS,
                "approval_record_verified": False,
                "note": APPROVAL_NOTE,
            },
            "protected_file_count": len(self._digest_before),
            **(extra or {}),
        }
        _atomic_write_new(self.out_dir / "run_start.json", _dump_json(rec))
        self._started = True

    def finish(
        self,
        status: str,
        *,
        summary: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> Path:
        if not self._started:
            raise RunStateError("開始記録がない run は finish できない")
        if self._finished:
            raise RunStateError("manifest.json はすでに作成済み（1 度だけ作る）")
        if status not in STATUSES:
            raise RunStateError(f"status が不正: {status}")
        reserved = {
            "experiment_id",
            "analysis",
            "run_id",
            "run_kind",
            "status",
            "finished_at",
            "protection_check",
        }
        clash = reserved & set(extra or {})
        if clash:
            raise RunStateError(f"extra で上書きできない項目: {sorted(clash)}")
        after = take_digest(self._protect_roots, exclude_dirs=[self.out_dir])
        protection = compare_digests(self._digest_before or {}, after)
        if status == "completed" and not protection["unchanged"]:
            status = "failed"  # 保護対象が変化した run は成功にしない
        manifest = {
            "experiment_id": self.experiment_id,
            "analysis": self.analysis,
            "run_id": self.run_id,
            "run_kind": self.run_kind,
            "status": status,
            "finished_at": now_utc(),
            "protection_check": protection,
            "summary": summary or {},
            **(extra or {}),
        }
        p = self.out_dir / "manifest.json"
        _atomic_write_new(p, _dump_json(manifest))
        self._finished = True
        return p


def run_state(out_dir: str | Path) -> str:
    """出力先の中身から状態を導出する: allocated / started / final。"""
    d = Path(out_dir)
    if (d / "manifest.json").exists():
        return "final"
    return "started" if (d / "run_start.json").exists() else "allocated"


def is_usable_result(out_dir: str | Path) -> bool:
    d = Path(out_dir)
    p = d / "manifest.json"
    if not p.exists():
        return False
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return m.get("status") == "completed" and bool(m.get("protection_check", {}).get("unchanged"))


class Measure:
    """GPU run の実測（所要時間・VRAM のピーク）。manifest の summary に入れる（区分 C の実測値）。

    GPU が無い・torch が無い環境では VRAM は None（推定値を実測として書かない）。
    """

    def __init__(self) -> None:
        self.elapsed_sec: float | None = None
        self.gpu_peak_memory_gb: float | None = None
        self._t0 = 0.0

    def __enter__(self) -> Measure:
        self._t0 = time.time()
        try:
            import torch  # noqa: PLC0415

            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
        except Exception:  # noqa: BLE001
            pass
        return self

    def __exit__(self, *exc: object) -> None:
        self.elapsed_sec = time.time() - self._t0
        try:
            import torch  # noqa: PLC0415

            if torch.cuda.is_available():
                self.gpu_peak_memory_gb = torch.cuda.max_memory_allocated() / 1e9
        except Exception:  # noqa: BLE001
            pass

    def as_dict(self) -> dict[str, Any]:
        return {
            "elapsed_sec": self.elapsed_sec,
            "gpu_peak_memory_gb": self.gpu_peak_memory_gb,
            "basis": "gpu_run"
            if self.gpu_peak_memory_gb is not None
            else "no_gpu_not_a_measurement",
        }
