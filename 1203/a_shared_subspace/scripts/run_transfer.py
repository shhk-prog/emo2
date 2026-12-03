"""フェーズ A：転移評価・仮説判定・答えのコピー検査（主角）モジュール。

仕様（実装計画書 §4・§7・レビュー修正 4）:
- 実行時に a_prereg.yaml の SHA-256 を照合し、不一致なら即座に停止する。
- A1 合格条件は「β_Full CI 下限 > 0」「β_Self CI 下限 > max(0, β_Random CI 上限)」に加え、
  「β_Self / β_Full の 95% CI 下限 >= a1_min_ratio_to_full（既定 0.5）」を必須とする。
- 課題非特異の判定は ρ_Reader − ρ_Writer のペア単位 bootstrap 95% CI で行う。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml
from followup_core.hooks import validate_orthonormal_basis
from followup_core.runner import verify_prereg_hash
from followup_core.stats import (
    classify_transfer_hypothesis,
    ratio_ci,
    ratio_diff_ci,
    slope_beta,
)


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
    a1_min_ratio_to_full: float = 0.5,
    margin_low: float = 0.8,
    margin_high: float = 1.2,
    distinct_upper_bound: float = 0.2,
    task_diff_margin: float = 0.2,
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

    # A1 合格条件: (1) β_Full CI下限 > 0, (2) β_Self CI下限 > max(0, β_Random CI上限),
    #              (3) β_Self / β_Full の CI下限 >= a1_min_ratio_to_full (既定 0.5)
    ratio_self_to_full = ratio_ci(
        shifts_self, shifts_full, nat, n_boot=n_boot, seed=seed
    )
    a1_checks = {
        "full_positive": bool(
            b_full.get("evaluable")
            and b_full["ci_lower"] is not None
            and float(b_full["ci_lower"]) > 0.0
        ),
        "self_gt_random": bool(
            b_self.get("evaluable")
            and b_self["ci_lower"] is not None
            and float(b_self["ci_lower"]) > 0.0
            and (
                b_rand["ci_upper"] is None
                or float(b_self["ci_lower"]) > float(b_rand["ci_upper"])
            )
        ),
        "self_ratio_to_full_ok": bool(
            ratio_self_to_full.get("evaluable")
            and ratio_self_to_full["ci_lower"] is not None
            and float(ratio_self_to_full["ci_lower"]) >= float(a1_min_ratio_to_full)
        ),
        "min_ratio_to_full_threshold": float(a1_min_ratio_to_full),
    }
    a1_passed = all(
        (
            a1_checks["full_positive"],
            a1_checks["self_gt_random"],
            a1_checks["self_ratio_to_full_ok"],
        )
    )

    rho_reader = ratio_ci(shifts_reader, shifts_self, nat, n_boot=n_boot, seed=seed)
    rho_random = ratio_ci(rand_mean, shifts_self, nat, n_boot=n_boot, seed=seed)
    rho_writer = (
        ratio_ci(shifts_writer, shifts_self, nat, n_boot=n_boot, seed=seed)
        if shifts_writer is not None
        else None
    )
    rho_reader_minus_writer = (
        ratio_diff_ci(
            shifts_reader, shifts_writer, shifts_self, nat, n_boot=n_boot, seed=seed
        )
        if shifts_writer is not None
        else None
    )

    decision = classify_transfer_hypothesis(
        a1_passed=a1_passed,
        rho_reader=rho_reader,
        rho_random=rho_random,
        rho_reader_minus_writer=rho_reader_minus_writer,
        margin_low=margin_low,
        margin_high=margin_high,
        distinct_upper_bound=distinct_upper_bound,
        task_diff_margin=task_diff_margin,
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
        "a1_checks": a1_checks,
        "ratio_self_to_full": ratio_self_to_full,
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
            "rho_Reader_minus_Writer": rho_reader_minus_writer,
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
