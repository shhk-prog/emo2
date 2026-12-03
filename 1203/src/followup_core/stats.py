"""統計モジュール：post_iclr/scripts/rebuttal/u0_stats.py を再利用した β・転移率 ρ・同等性判定。

仕様（実装計画書 §2・研究計画書 §4・レビュー修正 4）:
- slope_beta: 自然変化 n への回帰傾き β = (s·n)/(n·n) とペア単位ブートストラップ CI (B=1000)
- ratio_ci: 転移率 ρ_X = β_X / β_Self（または β_Self / β_Full）のペア単位ブートストラップ CI
- ratio_diff_ci: 同一ブートストラップ標本添字による ρ_A − ρ_B の 95% CI（課題非特異の判定用）
- equivalence_test: マージン [low, high]（既定 [0.8, 1.2]）に対する TOST 相当の同等性判定
- classify_transfer_hypothesis:
    H-shared / H-partial / H-distinct / self_subspace_insufficient /
    undecided_boundary / inconclusive_wide_ci / not_evaluable の厳密分類
"""

from __future__ import annotations

from typing import Any

import numpy as np

from followup_core.paths import ensure_post_iclr_imports

ensure_post_iclr_imports()
import u0_stats


def slope_beta(
    shifts: Any,
    natural_diff: Any,
    *,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
    indices: np.ndarray | None = None,
) -> dict[str, Any]:
    """自然変化 natural_diff への介入変位 shifts の回帰傾き β とペア単位 bootstrap CI を返す。"""
    s = np.asarray(shifts, dtype=np.float64)
    n = np.asarray(natural_diff, dtype=np.float64)
    if s.shape != n.shape or s.ndim != 1:
        raise ValueError(
            f"shifts と natural_diff は同長の 1 次元配列である必要がある: {s.shape} vs {n.shape}"
        )
    if float(np.dot(n, n)) <= 0.0:
        return {
            "point": None,
            "ci_lower": None,
            "ci_upper": None,
            "ci_level": float(level),
            "n_pairs": len(n),
            "n_boot": int(n_boot),
            "evaluable": False,
            "reason": "degenerate_natural_diff",
        }
    res = u0_stats.bootstrap_many(
        {"beta": lambda s, n: u0_stats.beta(s, n)},
        {"s": s, "n": n},
        indices=indices,
        n_boot=int(n_boot),
        seed=int(seed),
        level=float(level),
    )["beta"]
    return {
        "point": float(res["estimate"]),
        "ci_lower": float(res["ci_lower"]),
        "ci_upper": float(res["ci_upper"]),
        "ci_level": float(level),
        "n_pairs": len(n),
        "n_boot": int(n_boot),
        "evaluable": True,
        "reason": None,
    }


def ratio_ci(
    shifts_x: Any,
    shifts_denom: Any,
    natural_diff: Any,
    *,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
    min_denom_beta: float = 1e-6,
    indices: np.ndarray | None = None,
) -> dict[str, Any]:
    """転移率 ρ_X = β(X) / β(denom) の点推定値とペア単位 bootstrap CI を返す。"""
    sx = np.asarray(shifts_x, dtype=np.float64)
    sd = np.asarray(shifts_denom, dtype=np.float64)
    n = np.asarray(natural_diff, dtype=np.float64)
    if not (sx.shape == sd.shape == n.shape and n.ndim == 1):
        raise ValueError(
            "shifts_x, shifts_denom, natural_diff は同長の 1 次元配列である必要がある"
        )
    if float(np.dot(n, n)) <= 0.0:
        return {
            "point": None,
            "ci_lower": None,
            "ci_upper": None,
            "beta_x": None,
            "beta_denom": None,
            "ci_level": float(level),
            "n_pairs": len(n),
            "evaluable": False,
            "reason": "degenerate_natural_diff",
        }

    def _ratio_fn(sx, sd, n):
        b_den = u0_stats.beta(sd, n)
        if abs(b_den) < min_denom_beta:
            return None
        return float(u0_stats.beta(sx, n) / b_den)

    idx = (
        indices
        if indices is not None
        else u0_stats.make_bootstrap_indices(len(n), int(n_boot), int(seed))
    )
    out = u0_stats.bootstrap_many(
        {
            "rho": _ratio_fn,
            "beta_x": lambda sx, sd, n: u0_stats.beta(sx, n),
            "beta_denom": lambda sx, sd, n: u0_stats.beta(sd, n),
        },
        {"sx": sx, "sd": sd, "n": n},
        indices=idx,
        n_boot=int(n_boot),
        seed=int(seed),
        level=float(level),
    )
    rho = out["rho"]
    est = rho.get("estimate")
    evaluable = (
        est is not None and rho["ci_lower"] is not None and rho["ci_upper"] is not None
    )
    return {
        "point": None if est is None else float(est),
        "ci_lower": None if rho["ci_lower"] is None else float(rho["ci_lower"]),
        "ci_upper": None if rho["ci_upper"] is None else float(rho["ci_upper"]),
        "beta_x": out["beta_x"],
        "beta_denom": out["beta_denom"],
        "ci_level": float(level),
        "n_pairs": len(n),
        "evaluable": bool(evaluable),
        "reason": None if evaluable else "near_zero_beta_denom",
    }


def ratio_diff_ci(
    shifts_a: Any,
    shifts_b: Any,
    shifts_denom: Any,
    natural_diff: Any,
    *,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
    min_denom_beta: float = 1e-6,
    indices: np.ndarray | None = None,
) -> dict[str, Any]:
    """同一ブートストラップ標本添字による差 ρ_A − ρ_B = (β_A − β_B) / β_denom の 95% CI を返す。"""
    sa = np.asarray(shifts_a, dtype=np.float64)
    sb = np.asarray(shifts_b, dtype=np.float64)
    sd = np.asarray(shifts_denom, dtype=np.float64)
    n = np.asarray(natural_diff, dtype=np.float64)
    if not (sa.shape == sb.shape == sd.shape == n.shape and n.ndim == 1):
        raise ValueError(
            "shifts_a, shifts_b, shifts_denom, natural_diff は同長の 1 次元配列である必要がある"
        )
    if float(np.dot(n, n)) <= 0.0:
        return {
            "point": None,
            "ci_lower": None,
            "ci_upper": None,
            "ci_level": float(level),
            "n_pairs": len(n),
            "evaluable": False,
            "reason": "degenerate_natural_diff",
        }

    def _diff_fn(sa, sb, sd, n):
        b_den = u0_stats.beta(sd, n)
        if abs(b_den) < min_denom_beta:
            return None
        return float((u0_stats.beta(sa, n) - u0_stats.beta(sb, n)) / b_den)

    idx = (
        indices
        if indices is not None
        else u0_stats.make_bootstrap_indices(len(n), int(n_boot), int(seed))
    )
    res = u0_stats.bootstrap_many(
        {"diff": _diff_fn},
        {"sa": sa, "sb": sb, "sd": sd, "n": n},
        indices=idx,
        n_boot=int(n_boot),
        seed=int(seed),
        level=float(level),
    )["diff"]
    est = res.get("estimate")
    evaluable = (
        est is not None and res["ci_lower"] is not None and res["ci_upper"] is not None
    )
    return {
        "point": None if est is None else float(est),
        "ci_lower": None if res["ci_lower"] is None else float(res["ci_lower"]),
        "ci_upper": None if res["ci_upper"] is None else float(res["ci_upper"]),
        "ci_level": float(level),
        "n_pairs": len(n),
        "evaluable": bool(evaluable),
        "reason": None if evaluable else "near_zero_beta_denom",
    }


def equivalence_test(
    ci_lower: float | None,
    ci_upper: float | None,
    *,
    margin_low: float = 0.8,
    margin_high: float = 1.2,
) -> dict[str, Any]:
    """TOST 相当の同等性判定：95% CI 全体が [margin_low, margin_high] に収まるかを返す。"""
    if ci_lower is None or ci_upper is None:
        return {
            "equivalent": False,
            "evaluable": False,
            "margin": [float(margin_low), float(margin_high)],
            "reason": "missing_ci",
        }
    lo, hi = float(ci_lower), float(ci_upper)
    eq = (lo >= float(margin_low)) and (hi <= float(margin_high))
    return {
        "equivalent": bool(eq),
        "evaluable": True,
        "ci_lower": lo,
        "ci_upper": hi,
        "margin": [float(margin_low), float(margin_high)],
        "below_margin": bool(hi < float(margin_low)),
        "above_margin": bool(lo > float(margin_high)),
    }


def classify_transfer_hypothesis(
    *,
    a1_passed: bool,
    rho_reader: dict[str, Any],
    rho_random: dict[str, Any],
    rho_reader_minus_writer: dict[str, Any] | None = None,
    margin_low: float = 0.8,
    margin_high: float = 1.2,
    distinct_upper_bound: float = 0.2,
    task_diff_margin: float = 0.2,
) -> dict[str, Any]:
    """事前登録ルールに従って転移仮説および課題特異性を厳密に分類する（レビュー修正 4）。

    分類カテゴリ:
    - not_evaluable             : A1 不成立または CI 計算不能
    - self_subspace_insufficient: ρ_Reader の CI 下限 > margin_high（例 [1.3, 1.6]）
    - H-shared                  : ρ_Reader の CI 全体が [margin_low, margin_high] に収まる
    - H-partial                 : ρ_Reader の CI 下限 > ρ_Random CI 上限 かつ CI 上限 < margin_low
    - H-distinct                : ρ_Reader の CI 下限 <= ρ_Random CI 上限 かつ CI 上限 <= distinct_upper_bound
    - inconclusive_wide_ci      : ρ_Reader の CI 下限 <= ρ_Random CI 上限 だが CI 上限 > distinct_upper_bound（例 [-0.1, 0.9]）
    - undecided_boundary        : ρ_Reader の CI 下限 > ρ_Random CI 上限 だが margin_low/margin_high を跨ぐ（例 [0.6, 1.0]）
    """
    if not a1_passed:
        return {
            "hypothesis": "not_evaluable",
            "reason": "a1_self_sufficiency_not_established",
            "task_specificity": "not_evaluable",
            "task_nonspecific_flag": False,
        }
    if not rho_reader.get("evaluable") or not rho_random.get("evaluable"):
        return {
            "hypothesis": "not_evaluable",
            "reason": "ratio_ci_not_evaluable",
            "task_specificity": "not_evaluable",
            "task_nonspecific_flag": False,
        }

    r_lo = float(rho_reader["ci_lower"])
    r_hi = float(rho_reader["ci_upper"])
    rand_hi = float(rho_random["ci_upper"])
    eq = equivalence_test(r_lo, r_hi, margin_low=margin_low, margin_high=margin_high)

    if r_lo > float(margin_high):
        hyp = "self_subspace_insufficient"
        reason = (
            f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] exceeds upper equivalence margin "
            f"({margin_high}); Self subspace estimation is likely insufficient"
        )
    elif eq["equivalent"]:
        hyp = "H-shared"
        reason = f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] inside [{margin_low}, {margin_high}]"
    elif r_lo > rand_hi and r_hi < float(margin_low):
        hyp = "H-partial"
        reason = (
            f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] > rho_random upper ({rand_hi:.3f}) "
            f"and < {margin_low}"
        )
    elif r_lo <= rand_hi:
        if r_hi <= float(distinct_upper_bound):
            hyp = "H-distinct"
            reason = (
                f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] overlaps random (<= {rand_hi:.3f}) "
                f"and CI upper <= distinct_upper_bound ({distinct_upper_bound})"
            )
        else:
            hyp = "inconclusive_wide_ci"
            reason = (
                f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] overlaps random (<= {rand_hi:.3f}) "
                f"but CI upper > distinct_upper_bound ({distinct_upper_bound}); too wide to claim H-distinct"
            )
    else:
        hyp = "undecided_boundary"
        reason = (
            f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] exceeds random upper ({rand_hi:.3f}) "
            f"but straddles equivalence boundary [{margin_low}, {margin_high}]"
        )

    # 課題非特異判定：ρ_Reader − ρ_Writer のペア単位 bootstrap CI で判定
    task_spec = "not_tested"
    nonspecific_flag = False
    if rho_reader_minus_writer is not None:
        if not rho_reader_minus_writer.get("evaluable"):
            task_spec = "not_evaluable"
        else:
            d_lo = float(rho_reader_minus_writer["ci_lower"])
            d_hi = float(rho_reader_minus_writer["ci_upper"])
            if d_lo >= -float(task_diff_margin) and d_hi <= float(task_diff_margin):
                task_spec = "task_nonspecific"
                nonspecific_flag = True
            elif d_lo > 0.0:
                task_spec = "reader_greater_than_writer"
            elif d_hi < 0.0:
                task_spec = "writer_greater_than_reader"
            else:
                task_spec = "undecided"

    return {
        "hypothesis": hyp,
        "reason": reason,
        "equivalence": eq,
        "task_specificity": task_spec,
        "task_nonspecific_flag": bool(nonspecific_flag),
    }
