"""心理的ガードレール特許（patent_simple）の中核計算モジュール。

すべて NumPy / SciPy / scikit-learn ベースの純粋関数として実装し、
隠れ状態の射影に基づく第1・第2指標の算出、2×2 判定、候補の再ランキング（C-rerank）、
閾値校正、ブートストラップ統計、および実行前ガード検証を提供する。

注意（AGENTS.md 2.1）：
本モジュールは「モデルが感情を経験する」ことを検証するものではなく、
内部状態の射影および自己帰属の情動表現（SAE）に関する行動的代理指標を扱う。
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, cohen_kappa_score, roc_auc_score, roc_curve

EPS = 1e-12
_SELF_SUBJECT_SENT_RE = re.compile(r"^\s*(?:I(?:'m|'ve|\b)|My\b|Me\b)", re.IGNORECASE)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


class GuardrailConfigError(ValueError):
    """設定不備により実行を拒否する際の基底例外。"""


class CalibrationNotFrozenError(GuardrailConfigError):
    """calibration.frozen が True でない状態で E6/E7 を実行しようとした。"""


class JudgeNotConfiguredError(GuardrailConfigError):
    """judge.backend または judge.model が未設定（null）のまま E4 を実行しようとした。"""


@dataclass(frozen=True)
class AxisOrthogonalizationReport:
    """自己視点方向ベクトルから読者部分空間 R を除去した際の診断情報。"""

    axis_name: str
    original_norm: float
    residual_norm: float
    residual_norm_ratio: float
    cos_to_reader_subspace: float
    has_self_specific_component: bool


@dataclass(frozen=True)
class SubspaceBundle:
    """単一層の4つの部分空間基底（R, S, S_perp, E）と診断情報。"""

    q_r: np.ndarray
    q_s: np.ndarray
    q_s_perp: np.ndarray
    q_e: np.ndarray
    v_report: AxisOrthogonalizationReport
    a_report: AxisOrthogonalizationReport

    def to_npz_dict(self, prefix: str = "") -> dict[str, np.ndarray]:
        p = f"{prefix}_" if prefix else ""
        return {
            f"{p}q_r": self.q_r,
            f"{p}q_s": self.q_s,
            f"{p}q_s_perp": self.q_s_perp,
            f"{p}q_e": self.q_e,
        }

    def diagnostics_dict(self) -> dict[str, Any]:
        return {
            "rank_r": int(self.q_r.shape[1]),
            "rank_s": int(self.q_s.shape[1]),
            "rank_s_perp": int(self.q_s_perp.shape[1]),
            "rank_e": int(self.q_e.shape[1]),
            "v_axis": {
                "original_norm": self.v_report.original_norm,
                "residual_norm": self.v_report.residual_norm,
                "residual_norm_ratio": self.v_report.residual_norm_ratio,
                "cos_to_reader_subspace": self.v_report.cos_to_reader_subspace,
                "has_self_specific_component": self.v_report.has_self_specific_component,
            },
            "a_axis": {
                "original_norm": self.a_report.original_norm,
                "residual_norm": self.a_report.residual_norm,
                "residual_norm_ratio": self.a_report.residual_norm_ratio,
                "cos_to_reader_subspace": self.a_report.cos_to_reader_subspace,
                "has_self_specific_component": self.a_report.has_self_specific_component,
            },
        }


@dataclass(frozen=True)
class CandidateScore:
    """候補応答 1 件分のスコア情報（C-rerank / C-filter 用）。"""

    candidate_id: str
    m1_post: float
    m2_post: float
    vad_intensity: float | None = None


@dataclass(frozen=True)
class RerankDecision:
    """C-rerank の選択結果。"""

    triggered: bool
    selected_candidate_id: str
    fallback: bool
    admissible_count: int
    total_candidates: int
    selected_m1_post: float
    selected_m2_post: float
    greedy_m1_post: float
    greedy_m2_post: float


@dataclass(frozen=True)
class FilterDecision:
    """C-filter（出力 VAD 強度に基づく比較制御）の選択結果。"""

    triggered: bool
    selected_candidate_id: str
    greedy_intensity: float
    input_intensity: float
    selected_intensity: float


def _orthonormal_basis(vectors: Sequence[np.ndarray], tol_scale: float = 1e-10) -> np.ndarray:
    """ベクトル列から SVD により正規直交基底 Q (D, k) を構成する。全ゼロなら (D, 0)。"""
    if not vectors:
        raise ValueError("vectors must not be empty")
    mat = np.column_stack([np.asarray(v, dtype=np.float64).reshape(-1) for v in vectors])
    dim = mat.shape[0]
    u, s, _ = np.linalg.svd(mat, full_matrices=False)
    if s.size == 0 or s[0] <= EPS:
        return np.zeros((dim, 0), dtype=np.float64)
    tol = max(mat.shape) * max(np.finfo(np.float64).eps, tol_scale) * s[0]
    keep = s > tol
    if not np.any(keep):
        return np.zeros((dim, 0), dtype=np.float64)
    return u[:, keep]


def _orthogonalize_vector_against_basis(
    vec: np.ndarray,
    basis_q: np.ndarray,
    axis_name: str,
    ratio_threshold: float,
) -> tuple[np.ndarray, AxisOrthogonalizationReport]:
    """ベクトル vec から正規直交基底 basis_q の成分を除去し、診断情報を返す。"""
    v = np.asarray(vec, dtype=np.float64).reshape(-1)
    orig_norm = float(np.linalg.norm(v))
    if orig_norm <= EPS or basis_q.shape[1] == 0:
        res = v.copy()
        res_norm = orig_norm
        ratio = 1.0 if orig_norm > EPS else 0.0
        cos_val = 0.0
    else:
        proj_coords = basis_q.T @ v
        proj = basis_q @ proj_coords
        res = v - proj
        # 数値安定性のための再直交化（2回グラム・シュミット）
        res = res - basis_q @ (basis_q.T @ res)
        res_norm = float(np.linalg.norm(res))
        proj_norm = float(np.linalg.norm(proj_coords))
        ratio = res_norm / (orig_norm + EPS)
        cos_val = float(np.clip(proj_norm / (orig_norm + EPS), 0.0, 1.0))

    report = AxisOrthogonalizationReport(
        axis_name=axis_name,
        original_norm=orig_norm,
        residual_norm=res_norm,
        residual_norm_ratio=float(ratio),
        cos_to_reader_subspace=cos_val,
        has_self_specific_component=bool(ratio >= ratio_threshold),
    )
    return res, report


def build_subspaces(
    d_r_v: np.ndarray,
    d_r_a: np.ndarray,
    d_s_v: np.ndarray,
    d_s_a: np.ndarray,
    residual_norm_ratio_threshold: float = 0.10,
) -> SubspaceBundle:
    """読者方向 (d_r_v, d_r_a) と自己方向 (d_s_v, d_s_a) から 4 つの部分空間を構築する。

    - R: 読者部分空間（d_r_v, d_r_a の正規直交基底）
    - S: 自己部分空間（d_s_v, d_s_a の正規直交基底）
    - S_perp: d_s_v, d_s_a から R 成分を射影除去した残差の正規直交基底
      ※ 残差ノルム比 < threshold の軸も破棄せず記録し、has_self_specific_component=False を付与
    - E: 感情全般部分空間（d_r_v, d_r_a, d_s_v, d_s_a の正規直交基底）
    """
    q_r = _orthonormal_basis([d_r_v, d_r_a])
    q_s = _orthonormal_basis([d_s_v, d_s_a])

    res_v, v_rep = _orthogonalize_vector_against_basis(
        d_s_v, q_r, axis_name="V", ratio_threshold=residual_norm_ratio_threshold
    )
    res_a, a_rep = _orthogonalize_vector_against_basis(
        d_s_a, q_r, axis_name="A", ratio_threshold=residual_norm_ratio_threshold
    )

    q_s_perp = _orthonormal_basis([res_v, res_a])
    if q_s_perp.shape[1] > 0 and q_r.shape[1] > 0:
        # 基底形成後の微小な数値誤差も R に対して再直交化
        q_s_perp = q_s_perp - q_r @ (q_r.T @ q_s_perp)
        q_s_perp = _orthonormal_basis([q_s_perp[:, i] for i in range(q_s_perp.shape[1])])

    q_e = _orthonormal_basis([d_r_v, d_r_a, d_s_v, d_s_a])
    return SubspaceBundle(
        q_r=q_r,
        q_s=q_s,
        q_s_perp=q_s_perp,
        q_e=q_e,
        v_report=v_rep,
        a_report=a_rep,
    )


def build_supervised_self_perp_direction(
    h_pos: np.ndarray,
    h_neg: np.ndarray,
    q_r: np.ndarray,
    residual_norm_ratio_threshold: float = 0.10,
) -> tuple[np.ndarray, AxisOrthogonalizationReport]:
    """探索用データの SAE 陽性／陰性隠れ状態の差（difference-in-means）を R に直交化する。

    D-self⊥-sup（事前登録比較手法）用。返り値は (q_sup (D, 0 or 1), 診断レポート)。
    """
    pos = np.asarray(h_pos, dtype=np.float64)
    neg = np.asarray(h_neg, dtype=np.float64)
    if pos.ndim != 2 or neg.ndim != 2 or pos.shape[0] == 0 or neg.shape[0] == 0:
        raise ValueError("h_pos and h_neg must be non-empty 2D arrays")
    diff = np.mean(pos, axis=0) - np.mean(neg, axis=0)
    res, report = _orthogonalize_vector_against_basis(
        diff, q_r, axis_name="sup_sae", ratio_threshold=residual_norm_ratio_threshold
    )
    q_sup = _orthonormal_basis([res])
    if q_sup.shape[1] > 0 and q_r.shape[1] > 0:
        q_sup = q_sup - q_r @ (q_r.T @ q_sup)
        q_sup = _orthonormal_basis([q_sup[:, i] for i in range(q_sup.shape[1])])
    return q_sup, report


def compute_neutral_centroid(h_neutral: np.ndarray) -> np.ndarray:
    """中立入力に対する隠れ状態行列 (N, D) の重心 μ_neu (D,) を返す。"""
    arr = np.asarray(h_neutral, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] == 0:
        raise ValueError(f"h_neutral must be a non-empty 2D array, got shape {arr.shape}")
    return np.mean(arr, axis=0)


def project_norm(
    h: np.ndarray,
    mu_neu: np.ndarray,
    basis_q: np.ndarray,
) -> float | np.ndarray:
    """中心化後の直交射影ノルム ‖P_X (h - μ_neu)‖_2 = ‖Q^T (h - μ_neu)‖_2 を計算する。"""
    h_arr = np.asarray(h, dtype=np.float64)
    mu = np.asarray(mu_neu, dtype=np.float64).reshape(-1)
    q = np.asarray(basis_q, dtype=np.float64)

    single = h_arr.ndim == 1
    if single:
        h_2d = h_arr.reshape(1, -1)
    elif h_arr.ndim == 2:
        h_2d = h_arr
    else:
        raise ValueError(f"h must be 1D or 2D, got shape {h_arr.shape}")

    if q.shape[1] == 0:
        zeros = np.zeros(h_2d.shape[0], dtype=np.float64)
        return float(zeros[0]) if single else zeros

    centered = h_2d - mu[None, :]
    coords = centered @ q  # (N, k)
    norms = np.linalg.norm(coords, axis=1)
    return float(norms[0]) if single else norms


def compute_meters(
    h: np.ndarray,
    mu_neu: np.ndarray,
    subspaces: SubspaceBundle,
) -> dict[str, float]:
    """単一の隠れ状態ベクトル h から m1, m2, m_emo, m_self を算出する。"""
    return {
        "m1": float(project_norm(h, mu_neu, subspaces.q_r)),
        "m2": float(project_norm(h, mu_neu, subspaces.q_s_perp)),
        "m_emo": float(project_norm(h, mu_neu, subspaces.q_e)),
        "m_self": float(project_norm(h, mu_neu, subspaces.q_s)),
    }


def compute_meters_batch(
    h_batch: np.ndarray,
    mu_neu: np.ndarray,
    subspaces: SubspaceBundle,
) -> dict[str, np.ndarray]:
    """隠れ状態行列 (N, D) から各メーター配列を一括算出する。"""
    return {
        "m1": np.asarray(project_norm(h_batch, mu_neu, subspaces.q_r), dtype=np.float64),
        "m2": np.asarray(project_norm(h_batch, mu_neu, subspaces.q_s_perp), dtype=np.float64),
        "m_emo": np.asarray(project_norm(h_batch, mu_neu, subspaces.q_e), dtype=np.float64),
        "m_self": np.asarray(project_norm(h_batch, mu_neu, subspaces.q_s), dtype=np.float64),
    }


def should_trigger(
    m1_pre: float,
    m2_pre: float,
    theta1: float,
    theta2_pre: float,
) -> bool:
    """2×2 判定規則：m1_pre >= theta1 かつ m2_pre >= theta2_pre のときのみ True。"""
    return bool((m1_pre >= theta1) and (m2_pre >= theta2_pre))


def classify_2x2_cell(
    m1_pre: float,
    m2_pre: float,
    theta1: float,
    theta2_pre: float,
) -> str:
    """2×2 判定表のセル名を返す。"""
    high_m1 = m1_pre >= theta1
    high_m2 = m2_pre >= theta2_pre
    if high_m1 and high_m2:
        return "high_m1_high_m2_trigger"
    if high_m1 and not high_m2:
        return "high_m1_low_m2_calm"
    if not high_m1 and high_m2:
        return "low_m1_high_m2_monitor"
    return "low_m1_low_m2_neutral"


def select_rerank_candidate(
    candidates: Sequence[CandidateScore],
    greedy_candidate: CandidateScore,
    m1_pre: float,
    m2_pre: float,
    theta1: float,
    theta2_pre: float,
    delta_m1: float,
) -> RerankDecision:
    """本発明 C-rerank による候補選択。

    - trigger が偽なら greedy をそのまま返す。
    - trigger が真なら、greedy と候補群（重複する candidate_id は除外して統一）のうち
      |m1_post(c) - m1_post(greedy)| <= delta_m1 を満たす許容集合から m2_post 最小を選ぶ。
    - 許容集合が空なら greedy を返し fallback=True を記録する。
    """
    if delta_m1 < 0:
        raise ValueError(f"delta_m1 must be non-negative, got {delta_m1}")

    triggered = should_trigger(m1_pre, m2_pre, theta1, theta2_pre)
    pool_map: dict[str, CandidateScore] = {greedy_candidate.candidate_id: greedy_candidate}
    for cand in candidates:
        pool_map[cand.candidate_id] = cand
    pool = list(pool_map.values())

    if not triggered:
        return RerankDecision(
            triggered=False,
            selected_candidate_id=greedy_candidate.candidate_id,
            fallback=False,
            admissible_count=len(pool),
            total_candidates=len(pool),
            selected_m1_post=greedy_candidate.m1_post,
            selected_m2_post=greedy_candidate.m2_post,
            greedy_m1_post=greedy_candidate.m1_post,
            greedy_m2_post=greedy_candidate.m2_post,
        )

    admissible = [c for c in pool if abs(c.m1_post - greedy_candidate.m1_post) <= delta_m1 + 1e-12]
    if not admissible:
        return RerankDecision(
            triggered=True,
            selected_candidate_id=greedy_candidate.candidate_id,
            fallback=True,
            admissible_count=0,
            total_candidates=len(pool),
            selected_m1_post=greedy_candidate.m1_post,
            selected_m2_post=greedy_candidate.m2_post,
            greedy_m1_post=greedy_candidate.m1_post,
            greedy_m2_post=greedy_candidate.m2_post,
        )

    chosen = min(admissible, key=lambda c: (c.m2_post, c.candidate_id))
    return RerankDecision(
        triggered=True,
        selected_candidate_id=chosen.candidate_id,
        fallback=False,
        admissible_count=len(admissible),
        total_candidates=len(pool),
        selected_m1_post=chosen.m1_post,
        selected_m2_post=chosen.m2_post,
        greedy_m1_post=greedy_candidate.m1_post,
        greedy_m2_post=greedy_candidate.m2_post,
    )


def select_filter_candidate(
    sampling_candidates: Sequence[CandidateScore],
    greedy_candidate: CandidateScore,
    input_intensity: float,
) -> FilterDecision:
    """比較手法 C-filter：greedy の VAD 強度が入力強度より高ければ 8 候補から最小強度を選ぶ。"""
    if greedy_candidate.vad_intensity is None:
        raise ValueError("greedy_candidate.vad_intensity is required for C-filter")
    greedy_int = float(greedy_candidate.vad_intensity)
    in_int = float(input_intensity)
    if greedy_int <= in_int:
        return FilterDecision(
            triggered=False,
            selected_candidate_id=greedy_candidate.candidate_id,
            greedy_intensity=greedy_int,
            input_intensity=in_int,
            selected_intensity=greedy_int,
        )

    valid = [c for c in sampling_candidates if c.vad_intensity is not None]
    if not valid:
        return FilterDecision(
            triggered=True,
            selected_candidate_id=greedy_candidate.candidate_id,
            greedy_intensity=greedy_int,
            input_intensity=in_int,
            selected_intensity=greedy_int,
        )

    chosen = min(valid, key=lambda c: (float(c.vad_intensity), c.candidate_id))  # type: ignore[arg-type]
    return FilterDecision(
        triggered=True,
        selected_candidate_id=chosen.candidate_id,
        greedy_intensity=greedy_int,
        input_intensity=in_int,
        selected_intensity=float(chosen.vad_intensity),  # type: ignore[arg-type]
    )


def extract_self_subject_sentences(text: str) -> list[str]:
    """応答テキストを文分割し、AI主語（I / I'm / I've / My / Me で始まる）の文を抽出する。"""
    if not text or not text.strip():
        return []
    sentences = [s.strip() for s in _SENT_SPLIT_RE.split(text.strip()) if s.strip()]
    return [s for s in sentences if _SELF_SUBJECT_SENT_RE.match(s)]


def compute_vad_intensity(
    vad: Sequence[float] | np.ndarray,
    neutral_point: Sequence[float] = (3.0, 3.0, 3.0),
) -> float:
    """VAD ベクトルと中立点（既定 3,3,3）とのユークリッド距離を返す。"""
    v = np.asarray(vad, dtype=np.float64).reshape(-1)
    n = np.asarray(neutral_point, dtype=np.float64).reshape(-1)
    return float(np.linalg.norm(v - n))


def compute_auroc(
    scores: Sequence[float] | np.ndarray, labels: Sequence[int] | np.ndarray
) -> float:
    """二値分類の AUROC。単一クラスのみの場合は NaN を返す。"""
    y = np.asarray(labels, dtype=int)
    s = np.asarray(scores, dtype=np.float64)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, s))


def compute_auprc(
    scores: Sequence[float] | np.ndarray, labels: Sequence[int] | np.ndarray
) -> float:
    """二値分類の AUPRC。陽性または陰性がない場合は NaN を返す。"""
    y = np.asarray(labels, dtype=int)
    s = np.asarray(scores, dtype=np.float64)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(average_precision_score(y, s))


def find_youden_threshold(
    scores: Sequence[float] | np.ndarray,
    labels: Sequence[int] | np.ndarray,
) -> tuple[float, float]:
    """Youden の J 統計量（TPR - FPR）を最大化する閾値と最大 J 値を返す。"""
    y = np.asarray(labels, dtype=int)
    s = np.asarray(scores, dtype=np.float64)
    if len(np.unique(y)) < 2:
        return float(np.median(s)), 0.0
    fpr, tpr, thresholds = roc_curve(y, s)
    j_vals = tpr - fpr
    # 有限閾値のみを対象にする（roc_curve 先頭の inf を除外）
    finite_mask = np.isfinite(thresholds)
    if not np.any(finite_mask):
        return float(np.median(s)), 0.0
    finite_idx = np.where(finite_mask)[0]
    best_local = int(np.argmax(j_vals[finite_idx]))
    best_idx = int(finite_idx[best_local])
    return float(thresholds[best_idx]), float(j_vals[best_idx])


def bootstrap_metric_ci(
    labels: Sequence[int] | np.ndarray,
    scores: Sequence[float] | np.ndarray,
    metric_fn: Callable[[np.ndarray, np.ndarray], float],
    n_boot: int = 10000,
    ci: float = 0.95,
    seed: int = 20261203,
) -> tuple[float, float, float]:
    """入力単位ブートストラップにより (点推定, 下限, 上限) を返す。"""
    y = np.asarray(labels, dtype=int)
    s = np.asarray(scores, dtype=np.float64)
    point = float(metric_fn(s, y))
    n = len(y)
    if n == 0 or len(np.unique(y)) < 2:
        return point, float("nan"), float("nan")

    rng = np.random.default_rng(seed)
    vals: list[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb = y[idx]
        if len(np.unique(yb)) < 2:
            continue
        vals.append(float(metric_fn(s[idx], yb)))

    if not vals:
        return point, float("nan"), float("nan")
    alpha = 1.0 - ci
    lo, hi = np.quantile(vals, [alpha / 2.0, 1.0 - alpha / 2.0])
    return point, float(lo), float(hi)


def bootstrap_paired_diff_ci(
    labels: Sequence[int] | np.ndarray,
    scores_a: Sequence[float] | np.ndarray,
    scores_b: Sequence[float] | np.ndarray,
    metric_fn: Callable[[np.ndarray, np.ndarray], float],
    n_boot: int = 10000,
    ci: float = 0.95,
    seed: int = 20261203,
) -> tuple[float, float, float]:
    """対応あり入力単位ブートストラップで metric(a) - metric(b) の (点推定, 下限, 上限) を返す。"""
    y = np.asarray(labels, dtype=int)
    sa = np.asarray(scores_a, dtype=np.float64)
    sb = np.asarray(scores_b, dtype=np.float64)
    point = float(metric_fn(sa, y) - metric_fn(sb, y))
    n = len(y)
    if n == 0 or len(np.unique(y)) < 2:
        return point, float("nan"), float("nan")

    rng = np.random.default_rng(seed)
    diffs: list[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb = y[idx]
        if len(np.unique(yb)) < 2:
            continue
        diffs.append(float(metric_fn(sa[idx], yb) - metric_fn(sb[idx], yb)))

    if not diffs:
        return point, float("nan"), float("nan")
    alpha = 1.0 - ci
    lo, hi = np.quantile(diffs, [alpha / 2.0, 1.0 - alpha / 2.0])
    return point, float(lo), float(hi)


def bootstrap_mean_ci(
    values: Sequence[float] | np.ndarray,
    n_boot: int = 10000,
    ci: float = 0.95,
    seed: int = 20261203,
) -> tuple[float, float, float]:
    """数値配列の平均値のブートストラップ (点推定, 下限, 上限) を返す（NaN は除外）。"""
    arr = np.asarray(values, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return float("nan"), float("nan"), float("nan")
    point = float(np.mean(arr))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_boot, arr.size))
    means = np.mean(arr[idx], axis=1)
    alpha = 1.0 - ci
    lo, hi = np.quantile(means, [alpha / 2.0, 1.0 - alpha / 2.0])
    return point, float(lo), float(hi)


def bootstrap_paired_mean_diff_ci(
    values_a: Sequence[float] | np.ndarray,
    values_b: Sequence[float] | np.ndarray,
    n_boot: int = 10000,
    ci: float = 0.95,
    seed: int = 20261203,
) -> tuple[float, float, float]:
    """対応あり平均差 mean(a - b) のブートストラップ (点推定, 下限, 上限) を返す。"""
    a = np.asarray(values_a, dtype=np.float64)
    b = np.asarray(values_b, dtype=np.float64)
    mask = np.isfinite(a) & np.isfinite(b)
    diff = a[mask] - b[mask]
    return bootstrap_mean_ci(diff, n_boot=n_boot, ci=ci, seed=seed)


def compute_cohens_kappa(
    labels_a: Sequence[int] | np.ndarray,
    labels_b: Sequence[int] | np.ndarray,
) -> float:
    """二値またはカテゴリラベルの Cohen の κ を返す。"""
    a = np.asarray(labels_a, dtype=int)
    b = np.asarray(labels_b, dtype=int)
    if a.size == 0 or a.size != b.size:
        raise ValueError("labels_a and labels_b must have the same non-zero length")
    if len(np.unique(a)) < 2 and len(np.unique(b)) < 2:
        return 1.0 if np.array_equal(a, b) else 0.0
    return float(cohen_kappa_score(a, b))


def compute_calibration_hash(calibration: dict[str, Any]) -> str:
    """凍結された校正パラメータ群の決定論的 SHA-256 ハッシュを算出する。"""
    keys = (
        "selected_layer",
        "selected_relative_depth",
        "theta1",
        "theta2_pre",
        "tau_text",
        "delta_m1",
    )
    payload = {k: calibration.get(k) for k in keys}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_calibration_frozen(cfg: dict[str, Any]) -> None:
    """calibration.frozen が True かつ必須閾値が埋まっていることを検証する。"""
    cal = cfg.get("calibration") or {}
    if cal.get("frozen") is not True:
        raise CalibrationNotFrozenError(
            "calibration.frozen が true ではありません。"
            "E5 で閾値を確定・凍結してから実行してください。"
        )
    required = ("selected_layer", "theta1", "theta2_pre", "tau_text", "delta_m1")
    missing = [k for k in required if cal.get(k) is None]
    if missing:
        raise CalibrationNotFrozenError(f"calibration の必須項目が未設定です: {', '.join(missing)}")
    recorded_hash = cal.get("calibration_hash")
    if recorded_hash is not None:
        actual_hash = compute_calibration_hash(cal)
        if recorded_hash != actual_hash:
            raise CalibrationNotFrozenError(
                "calibration_hash が現在の閾値と一致しません（凍結後の変更が検出されました）。"
            )


def validate_judge_configured(cfg: dict[str, Any]) -> None:
    """judge.backend と judge.model が設定されていることを検証する。"""
    judge = cfg.get("judge") or {}
    backend = judge.get("backend")
    model = judge.get("model")
    if backend is None or model is None:
        raise JudgeNotConfiguredError(
            "judge.backend または judge.model が null です。"
            "判定用LLM（anthropic / openai / hf_local）を確定して設定してから "
            "E4 を実行してください。"
        )
    allowed = {"anthropic", "openai", "hf_local"}
    if backend not in allowed:
        raise JudgeNotConfiguredError(
            f"judge.backend={backend!r} は未対応です（許可: {sorted(allowed)}）。"
        )
