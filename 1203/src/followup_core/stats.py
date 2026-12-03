"""統計モジュール：post_iclr/scripts/rebuttal/u0_stats.py を再利用した β・転移率 ρ・同等性判定。

仕様（実装計画書 §2・研究計画書 §4）:
- slope_beta: 自然変化 n への回帰傾き β = (s·n)/(n·n) とペア単位ブートストラップ CI (B=1000)
- ratio_ci: 転移率 ρ_X = β_X / β_Self のペア単位ブートストラップ CI
- equivalence_test: マージン [low, high]（既定 [0.8, 1.2]）に対する TOST 相当の同等性判定
- classify_transfer_hypothesis: H-shared / H-partial / H-distinct / not_evaluable の事前登録判定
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
    shifts_self: Any,
    natural_diff: Any,
    *,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
    min_denom_beta: float = 1e-6,
    indices: np.ndarray | None = None,
) -> dict[str, Any]:
    """転移率 ρ_X = β(X) / β(Self) の点推定値とペア単位 bootstrap CI を返す。"""
    sx = np.asarray(shifts_x, dtype=np.float64)
    ss = np.asarray(shifts_self, dtype=np.float64)
    n = np.asarray(natural_diff, dtype=np.float64)
    if not (sx.shape == ss.shape == n.shape and n.ndim == 1):
        raise ValueError(
            "shifts_x, shifts_self, natural_diff は同長の 1 次元配列である必要がある"
        )
    if float(np.dot(n, n)) <= 0.0:
        return {
            "point": None,
            "ci_lower": None,
            "ci_upper": None,
            "beta_x": None,
            "beta_self": None,
            "ci_level": float(level),
            "n_pairs": len(n),
            "evaluable": False,
            "reason": "degenerate_natural_diff",
        }

    def _ratio_fn(sx, ss, n):
        b_self = u0_stats.beta(ss, n)
        if abs(b_self) < min_denom_beta:
            return None
        return float(u0_stats.beta(sx, n) / b_self)

    idx = (
        indices
        if indices is not None
        else u0_stats.make_bootstrap_indices(len(n), int(n_boot), int(seed))
    )
    out = u0_stats.bootstrap_many(
        {
            "rho": _ratio_fn,
            "beta_x": lambda sx, ss, n: u0_stats.beta(sx, n),
            "beta_self": lambda sx, ss, n: u0_stats.beta(ss, n),
        },
        {"sx": sx, "ss": ss, "n": n},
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
        "beta_self": out["beta_self"],
        "ci_level": float(level),
        "n_pairs": len(n),
        "evaluable": bool(evaluable),
        "reason": None if evaluable else "near_zero_beta_self",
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
    rho_writer: dict[str, Any] | None = None,
    margin_low: float = 0.8,
    margin_high: float = 1.2,
) -> dict[str, Any]:
    """研究計画書 §4 の事前登録ルールに従って H-shared / H-partial / H-distinct / 判定せず を分類する。"""
    if not a1_passed:
        return {
            "hypothesis": "not_evaluable",
            "reason": "a1_self_sufficiency_not_established",
            "task_nonspecific_flag": False,
        }
    if not rho_reader.get("evaluable") or not rho_random.get("evaluable"):
        return {
            "hypothesis": "not_evaluable",
            "reason": "ratio_ci_not_evaluable",
            "task_nonspecific_flag": False,
        }

    r_lo = float(rho_reader["ci_lower"])
    r_hi = float(rho_reader["ci_upper"])
    rand_hi = float(rho_random["ci_upper"])

    eq = equivalence_test(r_lo, r_hi, margin_low=margin_low, margin_high=margin_high)
    if eq["equivalent"]:
        hyp = "H-shared"
        reason = f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] inside [{margin_low}, {margin_high}]"
    elif r_lo > rand_hi and r_hi < margin_low:
        hyp = "H-partial"
        reason = f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] > rho_random upper ({rand_hi:.3f}) and < {margin_low}"
    elif r_lo <= rand_hi:
        hyp = "H-distinct"
        reason = (
            f"rho_reader CI lower ({r_lo:.3f}) <= rho_random CI upper ({rand_hi:.3f})"
        )
    else:
        hyp = "H-partial"
        reason = f"rho_reader CI [{r_lo:.3f}, {r_hi:.3f}] exceeds random upper ({rand_hi:.3f}) but crosses equivalence boundary"

    nonspecific = False
    if rho_writer is not None and rho_writer.get("evaluable"):
        w_lo = float(rho_writer["ci_lower"])
        w_hi = float(rho_writer["ci_upper"])
        # Reader と Writer の CI が重なる場合は「課題非特異」フラグを立てる
        nonspecific = not (r_hi < w_lo or w_hi < r_lo)

    return {
        "hypothesis": hyp,
        "reason": reason,
        "equivalence": eq,
        "task_nonspecific_flag": bool(nonspecific),
    }
