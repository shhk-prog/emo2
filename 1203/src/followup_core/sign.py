"""Discovery の自然差から軸ごとの符号を決定し、JSON＋SHA-256 ハッシュを固定・照合する。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from followup_core.paths import ensure_post_iclr_imports

ensure_post_iclr_imports()
import u0_stats


def _canonical_sha256(payload: dict[str, Any]) -> str:
    raw = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def fix_sign_from_discovery(
    dataset: str,
    axis: str,
    natural_diffs_discovery: Any,
    *,
    out_path: str | Path | None = None,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Discovery の自然差（Clinical − Neutral）の符号を固定し、任意で JSON 保存する。

    自然差の 95% CI が 0 を跨ぐ場合でも、点推定値の符号を記録しつつ
    `ci_excludes_zero: False` を明示する（Confirmation 前に不成立として扱う判断材料）。
    """
    if axis not in ("V", "A"):
        raise ValueError(f"axis が不正: {axis!r}")
    diffs = np.asarray(natural_diffs_discovery, dtype=np.float64)
    if diffs.ndim != 1 or len(diffs) == 0:
        raise ValueError(
            "natural_diffs_discovery は空でない 1 次元配列である必要がある"
        )

    boot = u0_stats.bootstrap_many(
        {"mean_diff": lambda x: float(np.mean(x))},
        {"x": diffs},
        n_boot=int(n_boot),
        seed=int(seed),
        level=float(level),
    )["mean_diff"]
    mean_val = float(boot["estimate"])
    ci_lo = float(boot["ci_lower"])
    ci_hi = float(boot["ci_upper"])
    sign = 1 if mean_val >= 0.0 else -1
    ci_excludes_zero = (ci_lo > 0.0) or (ci_hi < 0.0)

    core = {
        "dataset": str(dataset),
        "axis": str(axis),
        "sign": int(sign),
        "discovery_n": len(diffs),
        "discovery_mean_raw": mean_val,
        "discovery_ci_lower": ci_lo,
        "discovery_ci_upper": ci_hi,
        "ci_excludes_zero": bool(ci_excludes_zero),
        "bootstrap_seed": int(seed),
        "bootstrap_n": int(n_boot),
        "extra": extra_meta or {},
    }
    record = {**core, "sha256": _canonical_sha256(core)}
    if out_path is not None:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return record


def load_and_verify_sign(
    path: str | Path, *, expected_sha256: str | None = None
) -> dict[str, Any]:
    """固定済み符号 JSON を読み込み、内部ハッシュおよび expected_sha256 を検証する。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    recorded = data.get("sha256")
    core = {k: v for k, v in data.items() if k != "sha256"}
    actual = _canonical_sha256(core)
    if recorded != actual:
        raise ValueError(
            f"符号ファイルの整合性ハッシュ不一致: recorded={recorded}, actual={actual}"
        )
    if expected_sha256 is not None and actual != expected_sha256:
        raise ValueError(
            f"符号ファイルの事前登録ハッシュ不一致: expected={expected_sha256}, actual={actual}"
        )
    return data
