"""U0 共通基盤: 実験 config の読み込みと、未確定値(pending)の検査。

各実験の config は 4 つのセクションに分ける。

- ``spec``: 承認済みの科学的仕様(固定。ハッシュを ``spec_ref`` に記録する)
- ``experiment``: 実験ごとに変更できる設定
- ``upstream``: 前段の結果やユーザーの決定に依存する値(未確定は null または "pending")
- ``runtime``: 環境の設定(device、batch size など。実行時に与える)

``required`` セクションが、dry_run と production で必須のキー(``upstream.s2_tolerance`` の
ようなドット区切り)を列挙する。必須キーが未確定なら、モデルを読む前に拒否する。
``cpu_test`` は未確定値があっても実行できる(合成データのみ)。
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

PENDING = "pending"
SECTIONS = ("experiment_id", "spec", "experiment", "upstream", "runtime", "required")
RUN_KINDS = ("dry_run", "production", "cpu_test")


class ConfigError(ValueError):
    """config の構造が規約に反するとき。"""


class PendingConfigError(RuntimeError):
    """必須の設定が未確定のまま dry_run / production を起動しようとしたとき。"""

    def __init__(self, run_kind: str, keys: list[str]):
        self.run_kind = run_kind
        self.keys = list(keys)
        super().__init__(f"{run_kind} に必須の設定が未確定です: {', '.join(keys)}")


def is_pending(value: Any) -> bool:
    """None、または文字列 "pending" を未確定とみなす。0 や空リストは確定値として扱う。"""
    if value is None:
        return True
    return isinstance(value, str) and value.strip().lower() == PENDING


def load_config(path: str | Path) -> tuple[dict[str, Any], str]:
    """YAML を読み、(dict, ファイルバイト列の SHA-256) を返す。構造を検査する。"""
    p = Path(path)
    raw = p.read_bytes()
    cfg = yaml.safe_load(raw)
    validate_config(cfg, source=str(p))
    return cfg, hashlib.sha256(raw).hexdigest()


def validate_config(cfg: Any, source: str = "config") -> None:
    if not isinstance(cfg, dict):
        raise ConfigError(f"{source}: トップレベルは dict")
    missing = [k for k in SECTIONS if k not in cfg]
    if missing:
        raise ConfigError(f"{source}: セクションがない: {missing}")
    for k in ("spec", "experiment", "upstream", "runtime", "required"):
        if not isinstance(cfg[k], dict):
            raise ConfigError(f"{source}: {k} は dict")
    req = cfg["required"]
    for kind in ("dry_run", "production"):
        if kind not in req or not isinstance(req[kind], list):
            raise ConfigError(f"{source}: required.{kind} は list")
    for kind, keys in req.items():
        for key in keys:
            if "." not in key:
                raise ConfigError(f"{source}: required.{kind} のキー {key!r} はドット区切り")


def get_path(cfg: dict[str, Any], dotted: str, default: Any = None) -> Any:
    """``upstream.s2_tolerance`` のようなキーで値を取る。途中が欠けていれば default。"""
    cur: Any = cfg
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def set_path(cfg: dict[str, Any], dotted: str, value: Any) -> None:
    cur = cfg
    parts = dotted.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def with_runtime(cfg: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """runtime セクションにだけ値を重ねたコピーを返す(元の cfg は変更しない)。"""
    out = copy.deepcopy(cfg)
    for k, v in overrides.items():
        if v is not None:
            out["runtime"][k] = v
    return out


def required_keys(cfg: dict[str, Any], run_kind: str, phase: str | None = None) -> list[str]:
    """run_kind(と、あれば phase)で必須のキー。

    ``dry_run:discovery`` のような phase 別の列を足す。
    """
    keys = list(cfg["required"].get(run_kind, []))
    if phase:
        keys += [k for k in cfg["required"].get(f"{run_kind}:{phase}", []) if k not in keys]
    return keys


def pending_keys(cfg: dict[str, Any], run_kind: str, phase: str | None = None) -> list[str]:
    """run_kind で必須だが未確定のキー。cpu_test は常に空(合成データのみのため)。"""
    if run_kind not in RUN_KINDS:
        raise ConfigError(f"run_kind が不正: {run_kind}")
    if run_kind == "cpu_test":
        return []
    return [k for k in required_keys(cfg, run_kind, phase) if is_pending(get_path(cfg, k))]


def assert_ready(cfg: dict[str, Any], run_kind: str, phase: str | None = None) -> None:
    """未確定の必須設定が残っていれば PendingConfigError。モデルを読む前に呼ぶ。"""
    keys = pending_keys(cfg, run_kind, phase)
    if keys:
        raise PendingConfigError(run_kind, keys)


def spec_sha256(cfg: dict[str, Any]) -> str:
    """spec セクションの正規化 JSON の SHA-256(manifest の spec_ref に使う)。"""
    text = json.dumps(cfg["spec"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def preflight_table(cfg: dict[str, Any], phase: str | None = None) -> list[dict[str, Any]]:
    """--preflight 用: 必須キーごとの充足状況の一覧(dry_run と production)。"""
    rows: list[dict[str, Any]] = []
    for kind in ("dry_run", "production"):
        for key in required_keys(cfg, kind, phase):
            value = get_path(cfg, key)
            rows.append(
                {
                    "run_kind": kind,
                    "key": key,
                    "status": "pending" if is_pending(value) else "set",
                    "value": None if is_pending(value) else value,
                }
            )
    return rows
