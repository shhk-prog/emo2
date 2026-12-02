"""E2（状態数を絞った感度分析）の純関数。CPU のみ・モデル不要。

- 125・27 状態は、729 状態の格子の**部分集合への制限**（再測定ではない。U1）。
  token 平均 LL を再計算せず、部分集合の中で Softmax を割り直す。
- 識別性は H（正規化エントロピー）ではなく D = 1 − H で書く。
  閾値は D の帰無分布の 95 パーセンタイル。
  H の分位点は使わない（U3）。
- 相関の頑健性は、差の 95% 区間の全体が [−δ, +δ] に収まるかで判定する（同値性。U5）。
- G1 の保存値は、6 項目がすべて一致するときだけ再利用する。1 つでも違えば停止する（U11）。
"""

from __future__ import annotations

import csv
import itertools
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

LABEL_CONSISTENT = "基準の範囲で矛盾なし"
LABEL_UNCONFIRMED = "未確認"
JUDGMENT_LABELS = (LABEL_CONSISTENT, LABEL_UNCONFIRMED)

# 制限した格子（元の 1〜9 の値のまま使う。1〜5 や 1〜3 に付け替えない）
RESTRICTED_LEVELS: dict[str, tuple[int, ...]] = {
    "vad125_restricted": (1, 3, 5, 7, 9),
    "vad27_restricted": (1, 5, 9),
}
SPACES = ("va81", "vad729", "vad125_restricted", "vad27_restricted")
SPACE_SIZE = {"va81": 81, "vad729": 729, "vad125_restricted": 125, "vad27_restricted": 27}


class ReuseRefusedError(RuntimeError):
    """G1 の保存値が再利用の条件を満たさない。GPU での再計算はせず停止する。"""


# --------------------------------------------------------------------------- 候補
def _json(v: int, a: int, d: int | None = None) -> str:
    obj = (
        {"valence": v, "arousal": a} if d is None else {"valence": v, "arousal": a, "dominance": d}
    )
    return json.dumps(obj, separators=(",", ":"))


def va_candidates() -> list[dict[str, Any]]:
    """81 通り（`likelihood.build_va_candidates` と同じ順序）。"""
    return [
        {"valence": v, "arousal": a, "json_str": _json(v, a)}
        for v, a in itertools.product(range(1, 10), range(1, 10))
    ]


def vad_candidates() -> list[dict[str, Any]]:
    """729 通り（`likelihood.build_vad_candidates` と同じ順序）。"""
    return [
        {"valence": v, "arousal": a, "dominance": d, "json_str": _json(v, a, d)}
        for v, a, d in itertools.product(range(1, 10), range(1, 10), range(1, 10))
    ]


def restricted_index(space: str, candidates: list[dict[str, Any]] | None = None) -> np.ndarray:
    """制限した格子に入る 729 状態の添字（元の順序のまま）。"""
    if space not in RESTRICTED_LEVELS:
        raise ValueError(f"制限の定義がない空間: {space}")
    cands = candidates if candidates is not None else vad_candidates()
    lv = set(RESTRICTED_LEVELS[space])
    idx = [
        i
        for i, c in enumerate(cands)
        if c["valence"] in lv and c["arousal"] in lv and c["dominance"] in lv
    ]
    return np.asarray(idx, dtype=np.int64)


# --------------------------------------------------------------------------- 確率・期待値
def softmax_over(mean_ll: np.ndarray, idx: np.ndarray | None = None) -> np.ndarray:
    """token 平均 LL の Softmax（温度 1.0）。``idx`` があれば、その部分集合の中で割り直す。

    p_S(c) = exp(m_c − max_S m) / Σ_{c'∈S} exp(m_c' − max_S m)。729 の Softmax 確率を S に限って
    足し合わせた値で割り直すことと数学的に同一（m_c は 729 の採点のものをそのまま使う）。
    """
    m = np.asarray(mean_ll, dtype=np.float64)
    if idx is not None:
        m = m[..., idx]
    z = m - np.max(m, axis=-1, keepdims=True)
    p = np.exp(z)
    return p / np.sum(p, axis=-1, keepdims=True)


def expected_axis(p: np.ndarray, values: np.ndarray) -> np.ndarray:
    """E[軸] = Σ p·value（元の 1〜9 の値）。"""
    return np.sum(np.asarray(p) * np.asarray(values, dtype=np.float64), axis=-1)


def axis_values(
    candidates: list[dict[str, Any]], key: str, idx: np.ndarray | None = None
) -> np.ndarray:
    vals = np.asarray([c[key] for c in candidates], dtype=np.float64)
    return vals if idx is None else vals[idx]


def h_norm(p: np.ndarray) -> np.ndarray:
    """正規化エントロピー H = H(p)/log K。一様で 1。"""
    p = np.asarray(p, dtype=np.float64)
    k = p.shape[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        ent = -np.sum(np.where(p > 0, p * np.log(p), 0.0), axis=-1)
    return ent / math.log(k)


def discriminability(p: np.ndarray) -> np.ndarray:
    """識別性 D = 1 − H。一様で 0、尖るほど大きい。

    **判定は D だけで書く**（H の分位点は使わない）。
    """
    return 1.0 - h_norm(p)


# --------------------------------------------------------------------------- ブートストラップ
def _percentile_ci(boot: np.ndarray, level: float) -> tuple[float, float]:
    alpha = 1.0 - level
    return float(np.percentile(boot, 100 * alpha / 2)), float(
        np.percentile(boot, 100 * (1 - alpha / 2))
    )


def bootstrap_median_ci(
    values: np.ndarray, *, n_boot: int, seed: int, level: float
) -> tuple[float, float, float]:
    """中央値と、ペア（要素）単位の復元抽出のパーセンタイル区間。

    回数・seed・水準は既定値を持たない（設定ファイルの値を呼び出し側が必ず渡す。R-07）。
    """
    v = np.asarray(values, dtype=np.float64)
    rng = np.random.default_rng(seed)
    n = len(v)
    meds = np.empty(n_boot)
    for b in range(n_boot):
        meds[b] = np.median(v[rng.integers(0, n, size=n)])
    lo, hi = _percentile_ci(meds, level)
    return float(np.median(v)), lo, hi


def null_threshold_d(d_null: np.ndarray) -> float:
    """帰無分布の D の 95 パーセンタイル（片側 5%）。"""
    return float(np.percentile(np.asarray(d_null, dtype=np.float64), 95))


def identifiability_verdict(
    d_null: np.ndarray,
    d_pair: np.ndarray,
    *,
    n_boot: int,
    seed: int,
    level: float,
    one_sided_percentile: float,
) -> dict[str, Any]:
    """識別性（必要条件）。評価側の D_pair の中央値の区間の**下限 > τ_D** のとき満たす。

    帰無分布の D が退化（標準偏差 0）なら not_evaluable。
    """
    d_null = np.asarray(d_null, dtype=np.float64)
    if (
        d_null.size < 2 or float(np.ptp(d_null)) <= 1e-12
    ):  # 定数の分布は標準偏差が浮動小数の誤差で 0 にならない
        return {"not_evaluable": True, "satisfied": None, "reason": "degenerate_null"}
    tau = float(np.percentile(d_null, one_sided_percentile))
    med, lo, hi = bootstrap_median_ci(d_pair, n_boot=n_boot, seed=seed, level=level)
    return {
        "not_evaluable": False,
        "tau_d": tau,
        "median_d": med,
        "ci_lower": lo,
        "ci_upper": hi,
        "satisfied": bool(lo > tau),
        "n_null": int(d_null.size),
    }


# --------------------------------------------------------------------------- 相関の頑健性
def delta_coupling(delta_reader: np.ndarray, delta_self: np.ndarray) -> tuple[float, float, float]:
    """主解析の `delta_coupling`: Pearson r と、`compute_correlation_bootstrap_ci` による区間。"""
    from affective_empathy_eval.statistics import compute_correlation_bootstrap_ci

    return compute_correlation_bootstrap_ci(delta_reader, delta_self, method="pearson")


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    xs, ys = x - x.mean(), y - y.mean()
    den = math.sqrt(float(np.sum(xs**2) * np.sum(ys**2)))
    return float(np.sum(xs * ys) / den) if den > 0 else float("nan")


def paired_corr_diff_ci(
    x_a: np.ndarray,
    y_a: np.ndarray,
    x_b: np.ndarray,
    y_b: np.ndarray,
    *,
    n_boot: int,
    seed: int,
    level: float,
) -> dict[str, float]:
    """r_a − r_b のペア対応ブートストラップ。**同じ復元抽出の添字を a と b で共有する**。"""
    xa, ya, xb, yb = (np.asarray(v, dtype=np.float64) for v in (x_a, y_a, x_b, y_b))
    if not (len(xa) == len(ya) == len(xb) == len(yb)):
        raise ValueError("ペア数が揃っていない")
    n = len(xa)
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        i = rng.integers(0, n, size=n)
        ra, rb = _pearson(xa[i], ya[i]), _pearson(xb[i], yb[i])
        if not (math.isnan(ra) or math.isnan(rb)):
            diffs.append(ra - rb)
    if len(diffs) < 10:
        return {"diff": float("nan"), "ci_lower": float("nan"), "ci_upper": float("nan")}
    lo, hi = _percentile_ci(np.asarray(diffs), level)
    return {"diff": _pearson(xa, ya) - _pearson(xb, yb), "ci_lower": lo, "ci_upper": hi}


def equivalence_verdict(
    diff_ci: dict[str, float],
    delta: float,
    *,
    r_ref_ci: tuple[float, float] | None = None,
    r_s: float | None = None,
    r_ref: float | None = None,
) -> dict[str, Any]:
    """頑健性。**差の 95% 区間の全体が [−δ, +δ] に収まる**ときだけ頑健。

    0 を含むだけでは判定しない。

    ② r_ref の区間が 0 を含まないときだけ、符号の一致も要求する。
    """
    lo, hi = diff_ci["ci_lower"], diff_ci["ci_upper"]
    if math.isnan(lo) or math.isnan(hi):
        return {"robust": False, "reason": "ci_undefined"}
    within = bool(lo >= -delta and hi <= delta)
    sign_required = bool(r_ref_ci is not None and not (r_ref_ci[0] <= 0.0 <= r_ref_ci[1]))
    sign_ok = True
    if sign_required:
        # 符号の条件が必要なのに r_s・r_ref が渡されていない場合は、頑健と判定しない（R-05）
        if r_s is None or r_ref is None:
            return {
                "robust": False,
                "not_evaluable": True,
                "reason": "sign_required_but_r_missing",
                "within_delta": within,
                "sign_required": True,
                "sign_ok": None,
                "delta": float(delta),
                "ci_lower": float(lo),
                "ci_upper": float(hi),
            }
        sign_ok = bool(np.sign(r_s) == np.sign(r_ref))
    return {
        "robust": bool(within and sign_ok),
        "within_delta": within,
        "sign_required": sign_required,
        "sign_ok": sign_ok,
        "delta": float(delta),
        "ci_lower": float(lo),
        "ci_upper": float(hi),
    }


def overall_judgment(robust_all: bool, identifiable_all: bool) -> str:
    """(a)(b) を両方満たすとき「基準の範囲で矛盾なし」、それ以外は「未確認」。

    妥当性の証明とは書かない。
    """
    return LABEL_CONSISTENT if (robust_all and identifiable_all) else LABEL_UNCONFIRMED


# --------------------------------------------------------------------------- 帰無の対照
def build_control_texts(
    pool_sentences: list[str], target_word_counts: list[int], m: int, *, seed: int
) -> list[str]:
    """帰無分布用の対照テキスト（決定論的。LLM を使わない）。

    各対照: 目標語数を語数の経験分布から seed 固定で引き、プールの文を seed 固定で連結して目標語数に
    合わせ、単語順を seed 固定で無作為に並べ替える（語の集合と長さは保つ）。
    """
    if not pool_sentences or not target_word_counts:
        raise ValueError("素材と目標語数が必要")
    rng = np.random.default_rng(seed)
    out: list[str] = []
    for _ in range(m):
        target = int(rng.choice(target_word_counts))
        words: list[str] = []
        while len(words) < target:
            words.extend(pool_sentences[int(rng.integers(0, len(pool_sentences)))].split())
        words = words[:target]
        perm = rng.permutation(len(words))
        out.append(" ".join(words[i] for i in perm))
    return out


# --------------------------------------------------------------------------- G1 の再利用（U11）
G1_MIN_FILES = ("raw_scores.npz", "model_info.json")


def check_g1_reusable(
    g1_dir: str | Path,
    *,
    expected_model_id: str,
    expected_revision: str,
    expected_pair_ids: set[str],
    expected_prompts_sha256: str | None,
    required_tasks: tuple[str, ...] = ("reader", "self"),
    stimuli_csv: str | Path | None = None,
) -> dict[str, Any]:
    """G1 の保存値（729 状態）が、E2 の評価に再利用できるかの検査（読み取り専用）。

    次の 6 項目がすべて一致するときだけ ``reusable=True``:
    (1) pair_id、(2) モデルの revision、(3) プロンプト、(4) 採点方式、(5) 候補順序、(6) 配列形状。
    スコアの値そのもの（相関など）は読まない。
    """
    d = Path(g1_dir)
    mismatches: list[str] = []
    detail: dict[str, Any] = {"g1_dir": str(d)}
    for fn in G1_MIN_FILES:
        if not (d / fn).is_file():
            mismatches.append(f"missing_file:{fn}")
    if mismatches:
        return {"reusable": False, "mismatches": mismatches, "detail": detail}

    info = json.loads((d / "model_info.json").read_text(encoding="utf-8"))
    z = np.load(d / "raw_scores.npz", allow_pickle=False)

    # (2) モデルの revision
    if info.get("model_id") != expected_model_id:
        mismatches.append(f"model_id:{info.get('model_id')}!={expected_model_id}")
    if info.get("model_revision") != expected_revision:
        mismatches.append(f"model_revision:{info.get('model_revision')}!={expected_revision}")
    # (4) 採点方式
    if info.get("sequence_likelihood_normalization") != "token_mean":
        mismatches.append("normalization!=token_mean")
    if float(info.get("temperature", float("nan"))) != 1.0:
        mismatches.append("temperature!=1.0")
    if info.get("candidate_space") != "VAD_729":
        mismatches.append(f"candidate_space:{info.get('candidate_space')}")
    # (3) プロンプト
    if expected_prompts_sha256 is None:
        mismatches.append("prompts_sha256:unverifiable")
    elif info.get("prompts_sha256") != expected_prompts_sha256:
        mismatches.append("prompts_sha256:mismatch")
    # (5) 候補順序
    exp_cands = [c["json_str"] for c in vad_candidates()]
    got_cands = [str(s) for s in z["candidate_json"]] if "candidate_json" in z.files else []
    if got_cands != exp_cands:
        mismatches.append("candidate_order:mismatch")
    # (6) 配列形状・課題
    tasks = [str(t) for t in z["tasks"]] if "tasks" in z.files else []
    for t in required_tasks:
        if t not in tasks:
            mismatches.append(f"task_missing:{t}")
    s_shape = tuple(z["sum_log_likelihood"].shape) if "sum_log_likelihood" in z.files else ()
    n_shape = tuple(z["n_candidate_tokens"].shape) if "n_candidate_tokens" in z.files else ()
    n_stim = int(len(z["stimulus_id"])) if "stimulus_id" in z.files else -1
    if s_shape != (n_stim, len(tasks), 729) or n_shape != s_shape:
        mismatches.append(f"shape:{s_shape}/{n_shape} vs ({n_stim},{len(tasks)},729)")
    elif int(np.min(z["n_candidate_tokens"])) <= 0:
        mismatches.append("n_candidate_tokens<=0")
    detail.update(shape=list(s_shape), tasks=tasks, n_stimuli=n_stim)
    # (1) pair_id: 刺激 CSV（id → pair_id・intensity）で、期待の pair の Clinical・Neutral が揃うか
    if stimuli_csv is None:
        cands = sorted(d.glob("*_4split.csv"))
        stimuli_csv = cands[0] if cands else None
    if stimuli_csv is None or not Path(stimuli_csv).is_file():
        mismatches.append("pair_id:stimulus_csv_missing")
    else:
        with open(stimuli_csv, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        sid = {str(s) for s in z["stimulus_id"]}
        have: dict[str, set[str]] = {}
        for r in rows:
            if str(r.get("id")) in sid:
                kind = (
                    "neu"
                    if str(r.get("intensity", "")).lower() == "none"
                    else (
                        "clin"
                        if str(r.get("intensity", "")).lower() in ("peak", "clinical")
                        else "other"
                    )
                )
                have.setdefault(str(r.get("pair_id")), set()).add(kind)
        missing = sorted(p for p in expected_pair_ids if have.get(p, set()) < {"neu", "clin"})
        if missing:
            mismatches.append(f"pair_id:missing_{len(missing)}")
        detail["n_pairs_found"] = sum(1 for v in have.values() if {"neu", "clin"} <= v)
    return {"reusable": not mismatches, "mismatches": mismatches, "detail": detail}


def require_g1_reusable(result: dict[str, Any]) -> None:
    """再利用できなければ停止する（静かに別のスコアへ切り替えない。GPU 再計算もしない）。"""
    if not result["reusable"]:
        raise ReuseRefusedError(
            "reuse_refused: G1 の保存値は再利用できない（"
            + ", ".join(result["mismatches"])
            + "）。"
            "729 状態の追加の GPU 実行が必要なら、著者の承認を求める（自動では実行しない）"
        )


def mean_ll_from_g1(g1_dir: str | Path) -> np.ndarray:
    """token 平均 LL = 合計 LL ÷ 候補トークン数。形 (刺激, 課題, 729)。"""
    z = np.load(Path(g1_dir) / "raw_scores.npz", allow_pickle=False)
    return z["sum_log_likelihood"].astype(np.float64) / z["n_candidate_tokens"].astype(np.float64)
