"""実行管理・保護検査（u0_protection 再利用）・manifest.json 生成モジュール。

運用ルール（実装計画書 §1）:
- 実験 ID は B1〜、A1〜、C1〜とし、run_id は <実験ID>_<モデル>_<データ>_<disc|conf>_<連番>。
- 実行ごとに manifest.json を作り、protection.unchanged = True
  （ICLR・post_iclr の結果が変わっていないこと）を記録する。
- 既存の run_id ディレクトリを上書きしない（追記専用）。
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Self

from followup_core.paths import (
    DEFAULT_PROTECT_ROOTS,
    EMO2_ROOT,
    ensure_post_iclr_imports,
)

ensure_post_iclr_imports()
import u0_protection


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_run_id(
    experiment_id: str,
    model: str,
    dataset: str,
    phase: str,
    seq: int = 1,
) -> str:
    """<実験ID>_<モデル>_<データ>_<disc|conf|all>_<連番> 形式の run_id を生成する。"""
    clean = lambda s: str(s).strip().replace("/", "-").replace(" ", "_")
    return f"{clean(experiment_id)}_{clean(model)}_{clean(dataset)}_{clean(phase)}_{int(seq):03d}"


def file_sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_prereg_hash(prereg_path: str | Path, expected_sha256: str) -> str:
    """事前登録ファイル（a_prereg.yaml 等）の SHA-256 を検証し、不一致なら即停止する。"""
    actual = file_sha256(prereg_path)
    if actual != expected_sha256:
        raise ValueError(
            f"事前登録ファイルの SHA-256 不一致 ({prereg_path}): "
            f"expected={expected_sha256}, actual={actual}"
        )
    return actual


def _git_sha() -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(EMO2_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def take_followup_protection_digest(
    protect_roots: list[Path] | tuple[Path, ...] | None = None,
) -> dict[str, Any]:
    """u0_protection.take_digest を再利用して ICLR 原本・post_iclr 結果の保護ダイジェストを取得する。"""
    import os

    roots = list(protect_roots if protect_roots is not None else DEFAULT_PROTECT_ROOTS)
    existing = [Path(r).resolve() for r in roots if Path(r).exists()]
    if not existing:
        return u0_protection.take_digest([], base=EMO2_ROOT)
    emo2_res = EMO2_ROOT.resolve()
    if all(p.is_relative_to(emo2_res) for p in existing):
        base = emo2_res
    else:
        common = Path(os.path.commonpath([str(p) for p in existing]))
        base = common.parent if common in existing else common
    rel_roots = [str(p.relative_to(base)) for p in existing]
    return u0_protection.take_digest(rel_roots, base=base)


class FollowupRun:
    """追記専用ディレクトリ管理＋前後保護検査＋manifest.json 自動保存を行う実行コンテキスト。"""

    def __init__(
        self,
        out_root: str | Path,
        run_id: str,
        experiment_id: str,
        *,
        protect_roots: list[Path] | tuple[Path, ...] | None = None,
        allow_existing: bool = False,
        extra_meta: dict[str, Any] | None = None,
    ):
        self.out_dir = Path(out_root) / run_id
        if self.out_dir.exists() and not allow_existing:
            raise FileExistsError(
                f"既存 run_id ディレクトリは上書き禁止: {self.out_dir}"
            )
        self.run_id = run_id
        self.experiment_id = experiment_id
        self.protect_roots = protect_roots
        self.extra_meta = dict(extra_meta or {})
        self.started_at: str | None = None
        self._digest_before: dict[str, Any] | None = None
        self.outputs: list[str] = []

    def __enter__(self) -> Self:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.started_at = now_utc()
        self._digest_before = take_followup_protection_digest(self.protect_roots)
        start_doc = {
            "run_id": self.run_id,
            "experiment_id": self.experiment_id,
            "started_at": self.started_at,
            "status": "running",
            "command": list(sys.argv),
            "git_sha": _git_sha(),
            "python_version": platform.python_version(),
            "host": platform.node(),
            "protection_before_digest": self._digest_before.get("listing_digest"),
            "extra": self.extra_meta,
        }
        (self.out_dir / "manifest.start.json").write_text(
            json.dumps(start_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return self

    def path(self, rel_name: str) -> Path:
        p = self.out_dir / rel_name
        p.parent.mkdir(parents=True, exist_ok=True)
        if rel_name not in self.outputs:
            self.outputs.append(rel_name)
        return p

    def write_json(self, rel_name: str, obj: Any) -> Path:
        p = self.path(rel_name)
        p.write_text(
            json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return p

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        digest_after = take_followup_protection_digest(self.protect_roots)
        prot_check = u0_protection.compare_digests(self._digest_before, digest_after)
        status = (
            "completed"
            if exc_type is None and prot_check.get("unchanged", False)
            else "failed"
        )
        err_msg = None if exc_type is None else f"{exc_type.__name__}: {exc_val}"
        if exc_type is None and not prot_check.get("unchanged", False):
            err_msg = "protection_violation: protected ICLR/post_iclr roots changed during run"

        manifest = {
            "run_id": self.run_id,
            "experiment_id": self.experiment_id,
            "status": status,
            "error": err_msg,
            "started_at": self.started_at,
            "finished_at": now_utc(),
            "command": list(sys.argv),
            "git_sha": _git_sha(),
            "python_version": platform.python_version(),
            "host": platform.node(),
            "outputs": sorted(self.outputs),
            "protection": prot_check,
            "extra": self.extra_meta,
        }
        (self.out_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
