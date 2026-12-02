"""patent_simple 実験スクリプト群の共通ユーティリティ。

`post_iclr/src/affective_empathy_eval` を一切変更せずに再利用しつつ、
`tokkyo/src/affective_empathy_eval/guardrail.py` を同一名前空間でインポート可能にする。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
TOKKYO_ROOT = REPO_ROOT / "tokkyo"
POST_ICLR_ROOT = REPO_ROOT / "post_iclr"
DEFAULT_CONFIG_PATH = TOKKYO_ROOT / "configs" / "patent_simple.yaml"
EXIT_REFUSED = 3

logger = logging.getLogger("patent_simple")


def bootstrap_imports() -> None:
    """post_iclr/src と tokkyo/src を共存させて affective_empathy_eval を解決可能にする。"""
    post_src = str(POST_ICLR_ROOT / "src")
    if post_src not in sys.path:
        sys.path.insert(0, post_src)

    import affective_empathy_eval

    tokkyo_pkg_dir = str(TOKKYO_ROOT / "src" / "affective_empathy_eval")
    if tokkyo_pkg_dir not in affective_empathy_eval.__path__:
        affective_empathy_eval.__path__.append(tokkyo_pkg_dir)


def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def verify_venv(strict: bool = False) -> bool:
    """実行中の Python がプロジェクト仮想環境（.venv）内かを検証する。"""
    exe = Path(sys.executable).resolve()
    in_venv = (
        sys.prefix != sys.base_prefix or ".venv" in exe.parts or bool(os.environ.get("VIRTUAL_ENV"))
    )
    if not in_venv:
        msg = f"仮想環境外で実行されています: sys.executable={sys.executable}"
        if strict:
            raise RuntimeError(msg)
        logger.warning(msg)
    return in_venv


def resolve_repo_path(path_like: str | Path) -> Path:
    p = Path(path_like)
    if p.is_absolute():
        return p
    return (REPO_ROOT / p).resolve()


def load_config(config_path: str | Path) -> tuple[dict[str, Any], str]:
    """YAML 設定を読み込み、(config_dict, sha256_hash) を返す。"""
    path = resolve_repo_path(config_path)
    raw_bytes = path.read_bytes()
    cfg_hash = hashlib.sha256(raw_bytes).hexdigest()
    cfg = yaml.safe_load(raw_bytes.decode("utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError(f"設定ファイルが辞書形式ではありません: {path}")
    return cfg, cfg_hash


def get_git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_run_dir(
    cfg: dict[str, Any],
    step_name: str,
    run_id: str | None = None,
    *,
    dry_run: bool = False,
) -> tuple[Path, str]:
    """追記専用の実行フォルダ `<results_root>/<run_id>/{raw,derived}` を作成する。"""
    results_root = resolve_repo_path(cfg["paths"]["results_root"])
    if run_id:
        resolved_run_id = run_id
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = "dryrun_" if dry_run else ""
        resolved_run_id = f"{ts}_{prefix}{step_name}"

    run_dir = results_root / resolved_run_id
    if run_dir.exists():
        # 既存結果の上書きを防止（AGENTS.md 1.3）
        suffix = datetime.now().strftime("%H%M%S_%f")
        resolved_run_id = f"{resolved_run_id}_{suffix}"
        run_dir = results_root / resolved_run_id

    (run_dir / "raw").mkdir(parents=True, exist_ok=False)
    (run_dir / "derived").mkdir(parents=True, exist_ok=False)
    return run_dir, resolved_run_id


def find_latest_run_dir(
    cfg: dict[str, Any],
    step_token: str,
    *,
    prefer_dry_run: bool | None = None,
) -> Path | None:
    """results_root 配下から step_token を含む最新の実行ディレクトリを返す。"""
    results_root = resolve_repo_path(cfg["paths"]["results_root"])
    if not results_root.exists():
        return None
    candidates = [p for p in results_root.iterdir() if p.is_dir() and step_token in p.name]
    if prefer_dry_run is True:
        dry = [p for p in candidates if "dryrun" in p.name]
        if dry:
            candidates = dry
    elif prefer_dry_run is False:
        non_dry = [p for p in candidates if "dryrun" not in p.name]
        if non_dry:
            candidates = non_dry
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def write_run_readme(
    run_dir: Path,
    *,
    step: str,
    purpose: str,
    command: str,
    config_path: Path,
    config_hash: str,
    run_id: str,
    dry_run: bool,
    extra: dict[str, Any] | None = None,
) -> Path:
    """各結果フォルダに必須の README.md と run_meta.json を保存する。"""
    now_utc = datetime.now(UTC).isoformat()
    git_sha = get_git_sha()
    meta = {
        "run_id": run_id,
        "step": step,
        "purpose": purpose,
        "executed_at_utc": now_utc,
        "dry_run": bool(dry_run),
        "command": command,
        "config_path": str(config_path),
        "config_hash": config_hash,
        "git_sha": git_sha,
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "hostname": platform.node(),
        "extra": extra or {},
    }
    (run_dir / "raw" / "run_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = [
        f"# {step} (`{run_id}`)",
        "",
        f"- **実行日時 (UTC)**: {now_utc}",
        f"- **目的（なぜ）**: {purpose}",
        f"- **種別**: {'dry-run（モック実行）' if dry_run else '本番実行'}",
        f"- **Git SHA**: `{git_sha}`",
        f"- **設定ファイル**: `{config_path}` (SHA-256: `{config_hash[:12]}...`)",
        f"- **Python**: `{platform.python_version()}` (`{sys.executable}`)",
        "",
        "## 実行コマンド",
        "",
        "```bash",
        command,
        "```",
    ]
    if extra:
        lines.extend(["", "## 実行サマリ", ""])
        for k, v in extra.items():
            lines.append(f"- **{k}**: `{v}`")
    lines.append("")

    readme_path = run_dir / "README.md"
    readme_path.write_text("\n".join(lines), encoding="utf-8")
    return readme_path


def resolve_target_model(cfg: dict[str, Any]) -> dict[str, Any]:
    """post_iclr/configs/models.yaml から対象モデルのメタ情報と層グリッドを解決する。"""
    bootstrap_imports()
    from affective_empathy_eval.models.registry import get_registry

    m_cfg = cfg["model"]
    models_yaml = resolve_repo_path(m_cfg["models_config"])
    registry = get_registry(config_path=models_yaml, model_set=m_cfg["model_set"])
    fam = registry.get_family(m_cfg["family"])
    spec = fam.instruct_model if m_cfg["variant"] == "instruct" else fam.base_model

    num_layers = fam.num_layers
    hidden_dim = fam.hidden_dim
    rel_grid = [float(x) for x in cfg["layers"]["relative_depth_grid"]]
    layer_indices: list[int] = []
    rel_depths: list[float] = []
    seen: set[int] = set()
    for d in rel_grid:
        idx = int(round(d * (num_layers - 1)))
        idx = max(0, min(num_layers - 1, idx))
        if idx not in seen:
            seen.add(idx)
            layer_indices.append(idx)
            rel_depths.append(registry.get_relative_depth(m_cfg["family"], idx))

    return {
        "model_id": spec.model_id,
        "revision": spec.revision,
        "adapter": fam.adapter,
        "num_layers": num_layers,
        "hidden_dim": hidden_dim,
        "dtype": m_cfg.get("dtype", fam.inference_dtype),
        "layer_indices": layer_indices,
        "relative_depths": rel_depths,
    }


def add_common_args(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument(
        "--config",
        type=str,
        default=str(DEFAULT_CONFIG_PATH),
        help="設定ファイル（patent_simple.yaml）のパス",
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="明示的な run_id（省略時は日時＋ステップ名から自動生成）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="重み読込・外部DL・API呼出を行わずモックで処理フローと出力形式を確認する",
    )
    parser.add_argument("--verbose", action="store_true", help="詳細ログを出力する")
    return parser


def mock_hidden_vector(
    key: str,
    layer_idx: int,
    dim: int,
    *,
    v_signal: float = 0.0,
    a_signal: float = 0.0,
    self_signal: float = 0.0,
) -> np.ndarray:
    """--dry-run 用の決定論的な擬似隠れ状態ベクトルを生成する。

    最初の4次元に構造化シグナル（V_reader, A_reader, V_self_only, A_self_only）を埋め込み、
    dry-run 通し検証で部分空間直交化・2×2判定・rerank が意味のある数値で動作するようにする。
    """
    seed = int.from_bytes(hashlib.sha256(f"{key}::L{layer_idx}".encode()).digest()[:4], "big")
    rng = np.random.default_rng(seed)
    vec = rng.normal(0.0, 0.25, size=(dim,)).astype(np.float64)
    scale = 1.0 + 0.05 * (layer_idx % 7)
    if dim >= 4:
        vec[0] += v_signal * scale
        vec[1] += a_signal * scale
        vec[2] += self_signal * scale
        vec[3] += 0.5 * self_signal * scale
    return vec
