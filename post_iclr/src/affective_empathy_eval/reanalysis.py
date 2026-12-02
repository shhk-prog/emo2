"""Rebuttal 用の再解析（R1–R7）で共有する実行記録と統計関数。

方針（AGENTS.md §5.3、docs/decision_log.md 2026-11-12 の行）:
- 既存の保存結果は読むだけで、書き込まない。出力は新しい run ディレクトリにだけ作る。
- run ごとに run_id、Git SHA（未コミット変更の有無を含む）、コマンド、設定の内容ハッシュ、
  全入力ファイルの SHA-256、出力ファイルの SHA-256、実行時刻、ホストを manifest に残す。
- 主解析は置き換えない。ここでの結果は感度分析・追加解析として扱う。
"""

from __future__ import annotations

import hashlib
import json
import platform
import socket
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "rebuttal_reanalysis.yaml"


# ---------------------------------------------------------------------------
# 実行記録
# ---------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    """ファイル内容の SHA-256（64 桁）。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(*args: str) -> str:
    try:
        out = subprocess.check_output(["git", *args], cwd=PROJECT_ROOT, stderr=subprocess.DEVNULL)
        return out.decode("utf-8").strip()
    except Exception:
        return "unknown"


def load_config(path: str | Path = DEFAULT_CONFIG) -> tuple[dict[str, Any], str]:
    """設定を読み、内容の SHA-256 と一緒に返す。"""
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    if not p.is_file():
        raise FileNotFoundError(f"設定ファイルが見つかりません: {p}")
    text = p.read_bytes()
    cfg = yaml.safe_load(text)
    if not isinstance(cfg, dict):
        raise ValueError(f"設定ファイルの形式が不正です: {p}")
    return cfg, hashlib.sha256(text).hexdigest()


def resolve(path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


@dataclass
class ReanalysisRun:
    """1 回の再解析の実行記録。出力先への書き込みはこのクラスを通す。"""

    analysis: str
    config_path: Path
    config_hash: str
    run_id: str
    out_dir: Path
    started_at: str
    inputs: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @classmethod
    def start(
        cls,
        analysis: str,
        config_path: str | Path,
        config_hash: str,
        output_root: str | Path,
        run_id: str | None = None,
    ) -> ReanalysisRun:
        started = datetime.now(UTC)
        sha = _git("rev-parse", "--short", "HEAD")
        rid = run_id or (
            f"{started.strftime('%Y%m%dT%H%M%SZ')}_{sha}_{config_hash[:8]}_{uuid.uuid4().hex[:8]}"
        )
        out_dir = resolve(output_root) / analysis / rid
        if out_dir.exists():
            raise FileExistsError(f"出力先が既に存在します（上書きしません）: {out_dir}")
        out_dir.mkdir(parents=True)
        return cls(
            analysis=analysis,
            config_path=resolve(config_path),
            config_hash=config_hash,
            run_id=rid,
            out_dir=out_dir,
            started_at=started.isoformat(),
        )

    # -- 入力 --------------------------------------------------------------
    def register_input(self, path: str | Path) -> Path:
        """入力ファイルを記録する。存在しなければ例外。"""
        p = resolve(path)
        if not p.is_file():
            raise FileNotFoundError(f"入力ファイルが見つかりません: {p}")
        if self.out_dir in p.parents:
            raise ValueError(f"入力が出力先の中にあります: {p}")
        self.inputs[self._rel(p)] = sha256_file(p)
        return p

    # -- 出力 --------------------------------------------------------------
    def _target(self, name: str) -> Path:
        target = (self.out_dir / name).resolve()
        if self.out_dir.resolve() not in target.parents:
            raise ValueError(f"出力先の外には書き込みません: {target}")
        if target.exists():
            raise FileExistsError(f"出力ファイルが既に存在します: {target}")
        if self._rel(target) in self.inputs:
            raise ValueError(f"入力ファイルへの書き込みは禁止です: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def write_csv(self, name: str, df: pd.DataFrame) -> Path:
        target = self._target(name)
        df.to_csv(target, index=False)
        self.outputs[name] = sha256_file(target)
        return target

    def write_json(self, name: str, obj: Any) -> Path:
        target = self._target(name)
        with open(target, "w", encoding="utf-8") as f:
            json.dump(
                sanitize_json(obj),
                f,
                ensure_ascii=False,
                indent=2,
                default=_json_default,
                allow_nan=False,
            )
            f.write("\n")
        self.outputs[name] = sha256_file(target)
        return target

    def write_text(self, name: str, text: str) -> Path:
        target = self._target(name)
        target.write_text(text, encoding="utf-8")
        self.outputs[name] = sha256_file(target)
        return target

    def register_output(self, name: str) -> None:
        """外部ライブラリ（matplotlib など）が書いたファイルを記録する。"""
        target = (self.out_dir / name).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"出力が見つかりません: {target}")
        self.outputs[name] = sha256_file(target)

    def output_path(self, name: str) -> Path:
        """外部ライブラリに渡す出力パス（存在しないことを確認済み）。"""
        return self._target(name)

    def __enter__(self) -> ReanalysisRun:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        """例外で終わった run も manifest（status=failed）を残す。例外は再送出する。"""
        if exc is not None:
            self.finish(status="failed", error=f"{exc_type.__name__}: {exc}")
        return False

    def finish(self, status: str = "completed", error: str | None = None) -> Path:
        manifest = {
            "analysis": self.analysis,
            "run_id": self.run_id,
            "status": status,
            "error": error,
            "role": "rebuttal_sensitivity_or_supplementary_analysis",
            "replaces_primary_analysis": False,
            "started_at": self.started_at,
            "finished_at": datetime.now(UTC).isoformat(),
            "command": [sys.executable, *sys.argv],
            "git_sha": _git("rev-parse", "HEAD"),
            "git_dirty_paths": _git("status", "--porcelain").splitlines(),
            "config_path": self._rel(self.config_path),
            "config_sha256": self.config_hash,
            "python": sys.version,
            "platform": platform.platform(),
            "host": socket.gethostname(),
            "inputs_sha256": self.inputs,
            "outputs_sha256": self.outputs,
            "notes": self.notes,
        }
        target = self.out_dir / "manifest.json"
        with open(target, "w", encoding="utf-8") as f:
            json.dump(
                sanitize_json(manifest),
                f,
                ensure_ascii=False,
                indent=2,
                default=_json_default,
                allow_nan=False,
            )
            f.write("\n")
        return target

    @staticmethod
    def _rel(p: Path) -> str:
        try:
            return str(p.resolve().relative_to(PROJECT_ROOT))
        except ValueError:
            return str(p)


def sanitize_json(o: Any) -> Any:
    """NaN / inf を None に置き換え、numpy の値を Python の値にする（JSON 規格に合わせる）。"""
    if isinstance(o, dict):
        return {str(k): sanitize_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize_json(v) for v in o]
    if isinstance(o, np.ndarray):
        return [sanitize_json(v) for v in o.tolist()]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    return o


def _json_default(o: Any) -> Any:
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"JSON に変換できない型です: {type(o)}")


# ---------------------------------------------------------------------------
# 統計関数（純関数。テストは tests/test_reanalysis.py）
# ---------------------------------------------------------------------------


def pearson(x: np.ndarray, y: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape or x.size < 3:
        return float("nan")
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def dummy_matrix(*groupings: np.ndarray) -> np.ndarray:
    """切片と各グルーピングのダミー列（基準水準を除く）を並べた計画行列。"""
    n = len(groupings[0]) if groupings else 0
    cols = [np.ones(n)]
    for g in groupings:
        g = np.asarray(g)
        if len(g) != n:
            raise ValueError("グルーピングの長さが一致しません")
        levels = pd.unique(g)
        for lv in levels[1:]:
            cols.append((g == lv).astype(float))
    return np.column_stack(cols)


def residualize(y: np.ndarray, design: np.ndarray) -> np.ndarray:
    """OLS で design に回帰した残差。"""
    y = np.asarray(y, dtype=float)
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    return y - design @ beta


def partial_corr(x: np.ndarray, y: np.ndarray, design: np.ndarray) -> float:
    """design（切片を含む）を統制した偏相関 = 残差同士の Pearson r。"""
    return pearson(residualize(x, design), residualize(y, design))


def bootstrap_corr_ci(
    x: np.ndarray,
    y: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
    strata: np.ndarray | None = None,
    design_fn: Any = None,
    ci_level: float = 0.95,
) -> tuple[float, float]:
    """ペア単位のブートストラップ CI（percentile）。

    strata を渡すと層内で再抽出する。design_fn(idx) を渡すと再抽出後の偏相関を計算する。
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    if strata is not None:
        strata = np.asarray(strata)
        groups = [np.flatnonzero(strata == s) for s in pd.unique(strata)]
    stats = np.empty(n_boot)
    for b in range(n_boot):
        if strata is None:
            idx = rng.integers(0, n, n)
        else:
            idx = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        if design_fn is None:
            stats[b] = pearson(x[idx], y[idx])
        else:
            stats[b] = partial_corr(x[idx], y[idx], design_fn(idx))
    stats = stats[np.isfinite(stats)]
    if stats.size == 0:
        return float("nan"), float("nan")
    a = (1.0 - ci_level) / 2.0
    return float(np.quantile(stats, a)), float(np.quantile(stats, 1.0 - a))


def shuffled_pair_null(
    clin_r: np.ndarray,
    neu_r: np.ndarray,
    clin_s: np.ndarray,
    neu_s: np.ndarray,
    n_shuffle: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Clinical i と無作為な Neutral π(i) で作った Δ の Reader-Self 相関の分布。

    Reader と Self に同じ置換 π を使う（課題間の対応は保ち、刺激対応だけを壊す）。
    """
    clin_r, neu_r = np.asarray(clin_r, float), np.asarray(neu_r, float)
    clin_s, neu_s = np.asarray(clin_s, float), np.asarray(neu_s, float)
    n = len(clin_r)
    out = np.empty(n_shuffle)
    for k in range(n_shuffle):
        perm = rng.permutation(n)
        out[k] = pearson(clin_r - neu_r[perm], clin_s - neu_s[perm])
    return out


def within_group_permutation_p(
    x: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    design: np.ndarray,
    n_perm: int,
    rng: np.random.Generator,
) -> float:
    """群内で y を並べ替えた偏相関の帰無分布に対する片側 p（観測値以上の割合、+1 補正）。"""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    groups = np.asarray(groups)
    observed = partial_corr(x, y, design)
    idx_by_group = [np.flatnonzero(groups == g) for g in pd.unique(groups)]
    count = 0
    for _ in range(n_perm):
        yp = y.copy()
        for idx in idx_by_group:
            yp[idx] = y[rng.permutation(idx)]
        if partial_corr(x, yp, design) >= observed:
            count += 1
    return (count + 1) / (n_perm + 1)


def ci_passes(ci_lower: float, threshold: float) -> bool:
    """事前指定どおり「CI 下限 > 閾値」（厳密な不等号）。"""
    return bool(np.isfinite(ci_lower) and ci_lower > threshold)


def ci_upper_passes(ci_upper: float, threshold: float) -> bool:
    """「CI 上限 < 閾値」（Topic control 用）。"""
    return bool(np.isfinite(ci_upper) and ci_upper < threshold)


def gate_axis_decision(passes: dict[str, bool]) -> str:
    """V3 RQ1 と同じ規則: 4 基準すべてを満たせば GO。"""
    return "GO" if passes and all(passes.values()) else "NO_GO"


def h1_criteria(raw_ci: tuple[float, float], qwen_sign: int) -> dict[str, bool]:
    """H1 再現判定を 2 つの基準で評価する。

    literal_p49: 論文 Appendix P.49 の字句どおり、Δ = d_C − d_D の CI 下限 > 0。
    sign_aligned: 実装の判定。Qwen の符号 s で揃えた s·Δ の CI 下限 > 0
        （s = −1 なら Δ の CI 上限 < 0 と同値）。この基準は 2026-09-25 に、
        replication の結果を算出した後で導入されたので、事前指定として扱わない。
    """
    lo, hi = float(raw_ci[0]), float(raw_ci[1])
    if qwen_sign not in (1, -1):
        raise ValueError(f"qwen_sign は ±1 である必要があります: {qwen_sign}")
    aligned_lo = min(qwen_sign * lo, qwen_sign * hi)
    return {
        "literal_p49": bool(lo > 0),
        "sign_aligned_post_hoc": bool(aligned_lo > 0),
    }
