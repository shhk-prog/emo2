"""フェーズ A：転移評価・仮説判定・答えのコピー検査（主角）モジュール。

仕様（実装計画書 §4・§7）:
- 実行時に a_prereg.yaml の SHA-256 を照合し、不一致なら即座に停止する。
- Self 全状態置換（上限）、Q_Self、Q_Reader、Q_Writer、ランダム部分空間×5 のシフトから
  β、転移率 ρ_X = β_X / β_Self、95% CI、仮説判定（H-shared / H-partial / H-distinct / not_evaluable）を算出する。
- A-format 用に部分空間 Q と出力層数字トークン埋め込み方向 W_digits の主角（度数）を計算する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml
from followup_core.hooks import validate_orthonormal_basis
from followup_core.runner import verify_prereg_hash
from followup_core.stats import classify_transfer_hypothesis, ratio_ci, slope_beta


def principal_angles_deg(q_a: np.ndarray, q_b: np.ndarray) -> dict[str, Any]:
    """2 つの部分空間（列張空間）の主角（度数）を計算する（A-format: Q vs 数字トークン埋め込み方向）。"""
    a = np.asarray(q_a, dtype=np.float64)
    b = np.asarray(q_b, dtype=np.float64)
    if a.ndim != 2 or b.ndim != 2 or a.shape[0] != b.shape[0]:
        raise ValueError(f"形状不一致: {a.shape} vs {b.shape}")
    if a.shape[1] == 0 or b.shape[1] == 0:
        return {
            "angles_deg": [],
            "min_angle_deg": None,
            "mean_angle_deg": None,
            "max_cos": None,
        }
    qa, _ = np.linalg.qr(a, mode="reduced")
    qb, _ = np.linalg.qr(b, mode="reduced")
    svals = np.linalg.svd(qa.T @ qb, compute_uv=False)
    svals = np.clip(svals, 0.0, 1.0)
    angles = np.degrees(np.arccos(svals))
    return {
        "angles_deg": [float(x) for x in angles],
        "min_angle_deg": float(np.min(angles)),
        "mean_angle_deg": float(np.mean(angles)),
        "max_cos": float(np.max(svals)),
    }


def load_verified_prereg(
    prereg_path: str | Path, expected_sha256: str
) -> dict[str, Any]:
    """a_prereg.yaml の SHA-256 を検証して読み込む（不一致時は ValueError で停止）。"""
    verify_prereg_hash(prereg_path, expected_sha256)
    return yaml.safe_load(Path(prereg_path).read_text(encoding="utf-8"))


def evaluate_transfer_summary(
    *,
    model: str,
    dataset: str,
    axis: str,
    natural_diff: np.ndarray,
    shifts_full: np.ndarray,
    shifts_self: np.ndarray,
    shifts_reader: np.ndarray,
    shifts_random_list: list[np.ndarray],
    shifts_writer: np.ndarray | None = None,
    ablate_reader: np.ndarray | None = None,
    ablate_self: np.ndarray | None = None,
    a1_min_beta_ci_lower: float = 0.0,
    margin_low: float = 0.8,
    margin_high: float = 1.2,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """ペアごとの介入変位配列から summary.json 用の全統計と事前登録仮説判定を生成する。"""
    nat = np.asarray(natural_diff, dtype=np.float64)
    rand_mean = np.mean(
        np.stack([np.asarray(x, dtype=np.float64) for x in shifts_random_list], axis=0),
        axis=0,
    )

    b_full = slope_beta(shifts_full, nat, n_boot=n_boot, seed=seed)
    b_self = slope_beta(shifts_self, nat, n_boot=n_boot, seed=seed)
    b_reader = slope_beta(shifts_reader, nat, n_boot=n_boot, seed=seed)
    b_rand = slope_beta(rand_mean, nat, n_boot=n_boot, seed=seed)
    b_writer = (
        slope_beta(shifts_writer, nat, n_boot=n_boot, seed=seed)
        if shifts_writer is not None
        else None
    )

    a1_passed = bool(
        b_self.get("evaluable")
        and b_self["ci_lower"] is not None
        and float(b_self["ci_lower"]) > float(a1_min_beta_ci_lower)
        and (
            b_rand["ci_upper"] is None
            or float(b_self["ci_lower"]) > float(b_rand["ci_upper"])
        )
    )

    rho_reader = ratio_ci(shifts_reader, shifts_self, nat, n_boot=n_boot, seed=seed)
    rho_random = ratio_ci(rand_mean, shifts_self, nat, n_boot=n_boot, seed=seed)
    rho_writer = (
        ratio_ci(shifts_writer, shifts_self, nat, n_boot=n_boot, seed=seed)
        if shifts_writer is not None
        else None
    )

    decision = classify_transfer_hypothesis(
        a1_passed=a1_passed,
        rho_reader=rho_reader,
        rho_random=rho_random,
        rho_writer=rho_writer,
        margin_low=margin_low,
        margin_high=margin_high,
    )

    a3_ablation: dict[str, Any] = {}
    if ablate_reader is not None:
        a3_ablation["reader_subspace_ablation"] = slope_beta(
            ablate_reader, nat, n_boot=n_boot, seed=seed
        )
    if ablate_self is not None:
        a3_ablation["self_subspace_ablation"] = slope_beta(
            ablate_self, nat, n_boot=n_boot, seed=seed
        )

    return {
        "model": model,
        "dataset": dataset,
        "axis": axis,
        "n_pairs": len(nat),
        "a1_passed": a1_passed,
        "betas": {
            "full_replace": b_full,
            "Q_Self": b_self,
            "Q_Reader": b_reader,
            "Q_Writer": b_writer,
            "Q_Random_mean": b_rand,
        },
        "ratios": {
            "rho_Reader": rho_reader,
            "rho_Writer": rho_writer,
            "rho_Random": rho_random,
        },
        "a3_ablation": a3_ablation,
        "decision": decision,
    }


__all__ = [
    "evaluate_transfer_summary",
    "load_verified_prereg",
    "principal_angles_deg",
    "validate_orthonormal_basis",
]
