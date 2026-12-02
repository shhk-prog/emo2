"""U0 共通基盤: 確認的な値を出さない統計の共通モジュール(NFR2.1〜2.9)。

- β、Δβ、中心化 β、平均の回復率 s̄/n̄(U1 の BR2.1)。
- ペア単位のパーセンタイル・ブートストラップ。1 回の再標本で、ペアの添字を全条件・全軸で共有する。
- 探索的な参考 p 値(ラベル並べ替え)。第一種の誤りの制御を主張しない。``p_type: exploratory`` と
  3 つの注記を必ず付け、B_perm が下限(config)未満の報告は拒否する。並べ替えの具体的な設計
  (ラベルの単位、直交方向の扱い、B_perm、seed)は U2-O4・U4-O2 が未決のため、引数で受け取る。
- Holm は表示用(``holm_display``)。確認的な有意性の証拠にしない。
- 確認的な成立を表す値(established、not_established、GO、NO_GO)を出力する機能を持たない。
  既存の ``compute_bootstrap_ci`` などは呼ばず、変更しない。
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np
import u0_records as rec

# NFR2.8: 探索的 p 値に必ず付ける 3 つの注記
NFR28_NOTES = (
    "第一種の誤りの制御を主張しない。",
    "交換可能性などの仮定はデータから確認できず、診断に合格しても仮定の証明にはならない。",
    "Monte Carlo の反復回数を増やしても、検定そのものの妥当性は保証されない。",
)


class StatsError(ValueError):
    """統計の入力や設定が規約に反するとき。"""


def _arr(x: Any, name: str) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 1 or a.size == 0:
        raise StatsError(f"{name} は長さ 1 以上の 1 次元配列")
    return a


def _denominator(n: np.ndarray) -> float:
    denom = float(np.sum(n * n))
    if denom <= 0.0:
        raise StatsError("自然差 n の二乗和が 0(β の分母が定義できない)")
    return denom


def beta(s: Any, n: Any) -> float:
    """β = Σ s_i n_i / Σ n_i²。n_i 自身の符号を使い、期待の符号は使わない。"""
    s_, n_ = _arr(s, "s"), _arr(n, "n")
    if s_.shape != n_.shape:
        raise StatsError("s と n の長さが違う")
    return float(np.sum(s_ * n_) / _denominator(n_))


def donor_mean(s_donors: Any) -> np.ndarray:
    """donor をペア内で先に平均する。入力は (N, K)。"""
    d = np.asarray(s_donors, dtype=np.float64)
    if d.ndim != 2 or d.shape[1] < 1:
        raise StatsError("s_donors は (N, K) の 2 次元配列(K は 1 以上)")
    return d.mean(axis=1)


def delta_beta(s_own: Any, s_donors: Any, n: Any) -> float:
    """Δβ = Σ (s_own_i − s̄_donors_i) n_i / Σ n_i²。donor はペア内で先に平均する。"""
    own, n_ = _arr(s_own, "s_own"), _arr(n, "n")
    sbar = donor_mean(s_donors)
    if not (own.shape == n_.shape == sbar.shape):
        raise StatsError("s_own、s_donors、n のペア数が一致しない")
    return float(np.sum((own - sbar) * n_) / _denominator(n_))


def centered_beta(s: Any, n: Any) -> float:
    """中心化 β。ペアに共通の一方向シフトを除いた、ペア特異的成分の β。"""
    s_, n_ = _arr(s, "s"), _arr(n, "n")
    return beta(s_ - s_.mean(), n_ - n_.mean())


def mean_recovery_ratio(s: Any, n: Any) -> float | None:
    """平均の回復率 s̄/n̄。n̄ が評価できない(0 または非有限)ときは None。"""
    s_, n_ = _arr(s, "s"), _arr(n, "n")
    nbar = float(n_.mean())
    if not math.isfinite(nbar) or nbar == 0.0:
        return None
    return float(s_.mean() / nbar)


# ---------------------------------------------------------------------- ブートストラップ
def make_bootstrap_indices(n_pairs: int, n_boot: int, seed: int) -> np.ndarray:
    """(n_boot, n_pairs) の再標本添字。全条件・全軸で共有するために 1 度だけ作る。"""
    if n_pairs < 1 or n_boot < 1:
        raise StatsError("n_pairs と n_boot は 1 以上")
    rng = np.random.default_rng(int(seed))
    return rng.integers(0, n_pairs, size=(int(n_boot), int(n_pairs)))


def bootstrap_many(
    stat_fns: Mapping[str, Callable[..., float | None]],
    arrays: Mapping[str, Any],
    *,
    indices: np.ndarray | None = None,
    n_boot: int = 1000,
    seed: int = 42,
    level: float = 0.95,
) -> dict[str, dict[str, Any]]:
    """複数の統計量を、同じ再標本の添字で bootstrap する(ペア単位、パーセンタイル法)。

    ``arrays`` の各配列は、先頭の軸がペア。``stat_fn(**resampled_arrays)`` が float か None
    (定義できない)を返す。定義できない再標本の回数を ``n_undefined`` に記録する。
    """
    if not 0.0 < level < 1.0:
        raise StatsError("level は 0 と 1 の間")
    data = {k: np.asarray(v, dtype=np.float64) for k, v in arrays.items()}
    sizes = {v.shape[0] for v in data.values()}
    if len(sizes) != 1:
        raise StatsError("arrays のペア数が一致しない")
    n_pairs = sizes.pop()
    idx = make_bootstrap_indices(n_pairs, n_boot, seed) if indices is None else indices
    if idx.shape[1] != n_pairs:
        raise StatsError("indices のペア数が arrays と一致しない")
    lo_q, hi_q = (1.0 - level) / 2.0 * 100.0, (1.0 + level) / 2.0 * 100.0
    out: dict[str, dict[str, Any]] = {}
    for name, fn in stat_fns.items():
        point = fn(**data)
        reps: list[float] = []
        undefined = 0
        for b in range(idx.shape[0]):
            try:
                v = fn(**{k: a[idx[b]] for k, a in data.items()})
            except StatsError:
                v = None
            if v is None or not math.isfinite(v):
                undefined += 1
            else:
                reps.append(float(v))
        if reps:
            lo, hi = np.percentile(reps, [lo_q, hi_q])
            ci = (float(lo), float(hi))
        else:
            ci = (None, None)
        out[name] = {
            "estimate": None if point is None else float(point),
            "ci_lower": ci[0],
            "ci_upper": ci[1],
            "ci_level": level,
            "n_boot": int(idx.shape[0]),
            "n_undefined": undefined,
            "seed": int(seed) if indices is None else None,
            "unit": "pair_id",
        }
    return out


# ---------------------------------------------------------------------- 探索的な p 値
def permutation_statistics(
    s_own: Any, s_donors: Any, n: Any, *, b_perm: int, seed: int, chunk: int = 10000
) -> tuple[float, np.ndarray]:
    """ラベル並べ替えの観測値と帰無分布。

    ペアごとに、own と K 個の他 donor の K + 1 個の結果のラベルを入れ替える。入れ替えた後の
    own を「own」、残りの K 個の平均を「donor 平均」として Δβ を計算する。
    """
    own, n_ = _arr(s_own, "s_own"), _arr(n, "n")
    donors = np.asarray(s_donors, dtype=np.float64)
    if donors.ndim != 2 or donors.shape[0] != own.shape[0] or own.shape != n_.shape:
        raise StatsError("s_own、s_donors、n のペア数が一致しない")
    k = donors.shape[1]
    denom = _denominator(n_)
    values = np.column_stack([own, donors])  # (N, K+1)。0 列目が own
    row_sum = values.sum(axis=1)
    observed = float(np.sum((own - donors.mean(axis=1)) * n_) / denom)
    rng = np.random.default_rng(int(seed))
    n_pairs = own.shape[0]
    stats = np.empty(int(b_perm), dtype=np.float64)
    rows = np.arange(n_pairs)[None, :]
    done = 0
    while done < b_perm:
        c = min(chunk, b_perm - done)
        pick = rng.integers(0, k + 1, size=(c, n_pairs))
        new_own = values[rows, pick]
        others_mean = (row_sum[None, :] - new_own) / k
        stats[done : done + c] = ((new_own - others_mean) * n_[None, :]).sum(axis=1) / denom
        done += c
    return observed, stats


def make_p_exploratory(
    s_own: Any,
    s_donors: Any,
    n: Any,
    *,
    b_perm: int,
    seed: int,
    min_b_perm: int,
    design: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """探索的な参考 p 値(片側 p = (b + 1) / (B_perm + 1))。確認的な有意性を表さない。"""
    if int(b_perm) < int(min_b_perm):
        raise StatsError(f"B_perm={b_perm} が下限 {min_b_perm} 未満(報告を拒否する)")
    observed, null = permutation_statistics(s_own, s_donors, n, b_perm=int(b_perm), seed=seed)
    b = int(np.sum(null >= observed))
    return {
        "p_type": "exploratory",
        "method": "label_permutation_k_plus_1",
        "value": (b + 1) / (int(b_perm) + 1),
        "statistic_observed": observed,
        "B_perm": int(b_perm),
        "seed": int(seed),
        "design": design or {},
        "notes": list(NFR28_NOTES),
    }


def validate_p_exploratory(d: Any) -> None:
    """p_type と 3 つの注記が揃っていること(NFR2.8)。注記の欠落は検証エラー。"""
    if not isinstance(d, dict) or d.get("p_type") != "exploratory":
        raise rec.RecordError("p_exploratory: p_type は 'exploratory'")
    notes = d.get("notes") or []
    missing = [t for t in NFR28_NOTES if t not in notes]
    if missing:
        raise rec.RecordError("p_exploratory: NFR2.8 の注記が欠けている")
    for k in ("value", "B_perm", "seed"):
        if k not in d:
            raise rec.RecordError(f"p_exploratory: {k} がない")


def enumerate_permutation_statistics(
    s_own: Any, s_donors: Any, n: Any, max_combinations: int = 2_000_000
) -> tuple[float, np.ndarray]:
    """小規模な全列挙(検証用)。すべてのラベル割り当ての統計量を返す。"""
    own, n_ = _arr(s_own, "s_own"), _arr(n, "n")
    donors = np.asarray(s_donors, dtype=np.float64)
    k = donors.shape[1]
    total = (k + 1) ** own.shape[0]
    if total > max_combinations:
        raise StatsError(f"列挙数 {total} が上限 {max_combinations} を超える")
    denom = _denominator(n_)
    values = np.column_stack([own, donors])
    row_sum = values.sum(axis=1)
    observed = float(np.sum((own - donors.mean(axis=1)) * n_) / denom)
    stats = []
    for pick in itertools.product(range(k + 1), repeat=own.shape[0]):
        new_own = values[np.arange(own.shape[0]), list(pick)]
        others_mean = (row_sum - new_own) / k
        stats.append(float(np.sum((new_own - others_mean) * n_) / denom))
    return observed, np.asarray(stats)


# ---------------------------------------------------------------------- Holm(表示用)
def holm_display(pvalues: Mapping[str, float]) -> dict[str, Any]:
    """Holm の step-down の補正済み p 値と段階の水準。表示用であり、確認的な証拠ではない。"""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (name, p) in enumerate(items, start=1):
        running = max(running, min(1.0, (m - rank + 1) * float(p)))
        adjusted[name] = running
    return {
        "comparison_family": "display_only",
        "correction_method": "holm_display",
        "m": m,
        "adjusted": adjusted,
        "note": "表示用。Holm 補正済み p 値も確認的な有意性の証拠とは扱わない。",
    }


def assert_confirmatory_free(obj: Any, where: str = "stats output") -> None:
    """出力に確認的な成立を表す値が含まれていないことを検査する。"""
    rec.assert_no_reserved(obj, where)
