"""候補ごとの summed log-likelihood から代替スコアの確率と期待値を求める純関数（rebuttal G1）。

主解析のスコア（`compute_sequence_likelihoods_for_candidates` の既定）は
    s_c = (1/m_c) * sum_t log P(token_t | prompt, cand_{<t}),   P(c) = softmax(s_c / 1.0)
である。全候補が同じトークン数 m なら、これは summed log-likelihood L_c に対する温度 m の
softmax と同じになる。本モジュールは保存した L_c と m_c から、次の変換を後処理で計算する。

- base="mean", temperature=T : softmax((L_c / m_c) / T)。T=1 が主解析（再現確認用）
- base="sum",  temperature=T : softmax(L_c / T)。T=1 は候補集合に制限した完全 JSON の条件付き確率
- mode=True                  : 最大スコアの候補に確率 1（同点は np.argmax と同じく先頭）

いずれも感度分析用であり、主解析の測定プロトコル（validate_sequence_likelihood_protocol）は
変えない。配列は末尾の軸を候補軸として扱い、先頭の軸（刺激・課題など）はそのまま保つ。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

VALID_BASES = ("mean", "sum")


@dataclass(frozen=True)
class ScoreVariant:
    """スコア変換 1 種の定義。"""

    name: str
    base: str = "mean"
    temperature: float = 1.0
    mode: bool = False
    role: str = "sensitivity"

    def __post_init__(self) -> None:
        if self.base not in VALID_BASES:
            raise ValueError(f"base は {VALID_BASES} のいずれか: {self.base!r}")
        if not self.mode and not (np.isfinite(self.temperature) and self.temperature > 0):
            raise ValueError(f"temperature は正の有限値: {self.temperature!r}")


def variants_from_config(scoring_cfg: dict[str, Any]) -> list[ScoreVariant]:
    """設定の `scoring` ブロックから ScoreVariant の一覧を作る。名前の重複は例外。"""
    out: list[ScoreVariant] = []
    for v in scoring_cfg.get("variants", []):
        out.append(
            ScoreVariant(
                name=str(v["name"]),
                base=str(v.get("base", "mean")),
                temperature=float(v.get("temperature", 1.0)),
                mode=bool(v.get("mode", False)),
                role=str(v.get("role", "sensitivity")),
            )
        )
    sweep = scoring_cfg.get("temperature_sweep")
    if sweep:
        base = str(sweep.get("base", "sum"))
        for t in sweep.get("temperatures", []):
            t = float(t)
            out.append(
                ScoreVariant(
                    name=f"{base}_softmax_T{t:g}",
                    base=base,
                    temperature=t,
                    role="temperature_sweep",
                )
            )
    names = [v.name for v in out]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError(f"スコア変換の名前が重複しています: {dup}")
    return out


def base_scores(
    sum_log_likelihood: np.ndarray,
    n_tokens: np.ndarray,
    base: str,
) -> np.ndarray:
    """base="sum" は L_c、base="mean" は L_c / m_c（m_c=0 の候補は既存実装どおり割らない）。"""
    sum_ll = np.asarray(sum_log_likelihood, dtype=np.float64)
    if base == "sum":
        return sum_ll.copy()
    if base == "mean":
        n = np.asarray(n_tokens)
        if n.shape != sum_ll.shape:
            raise ValueError(f"形状が一致しません: sum_ll={sum_ll.shape}, n_tokens={n.shape}")
        safe = np.where(n > 0, n, 1).astype(np.float64)
        return np.where(n > 0, sum_ll / safe, sum_ll)
    raise ValueError(f"base は {VALID_BASES} のいずれか: {base!r}")


def softmax_last_axis(scores: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    """末尾の軸での softmax（最大値を引いてから exp。compute_expected_va と同じ式）。"""
    s = np.asarray(scores, dtype=np.float64)
    t = max(float(temperature), 1e-6)
    z = np.exp((s - np.max(s, axis=-1, keepdims=True)) / t)
    return z / np.sum(z, axis=-1, keepdims=True)


def mode_onehot_last_axis(scores: np.ndarray) -> np.ndarray:
    """末尾の軸で最大スコアの候補を 1 とする one-hot（同点は先頭。np.argmax と同じ）。"""
    s = np.asarray(scores, dtype=np.float64)
    idx = np.argmax(s, axis=-1)
    out = np.zeros_like(s)
    np.put_along_axis(out, idx[..., None], 1.0, axis=-1)
    return out


def variant_probs(
    sum_log_likelihood: np.ndarray,
    n_tokens: np.ndarray,
    variant: ScoreVariant,
) -> np.ndarray:
    """保存値（L_c, m_c）からスコア変換 variant の候補確率を返す。形状は入力と同じ。"""
    scores = base_scores(sum_log_likelihood, n_tokens, variant.base)
    if variant.mode:
        return mode_onehot_last_axis(scores)
    return softmax_last_axis(scores, variant.temperature)


def candidate_value_matrix(candidates: list[dict[str, Any]], keys: tuple[str, ...]) -> np.ndarray:
    """候補 dict の一覧から (n_candidates, len(keys)) の値行列を作る。"""
    return np.asarray([[c[k] for k in keys] for c in candidates], dtype=np.float64)


def expected_values(probs: np.ndarray, values: np.ndarray) -> np.ndarray:
    """候補確率 (..., C) と値行列 (C, K) から期待値 (..., K)。"""
    p = np.asarray(probs, dtype=np.float64)
    v = np.asarray(values, dtype=np.float64)
    if p.shape[-1] != v.shape[0]:
        raise ValueError(f"候補数が一致しません: probs={p.shape}, values={v.shape}")
    return p @ v


def flatness_diagnostics(probs: np.ndarray) -> dict[str, float]:
    """分布の平坦さの要約（最大確率と正規化エントロピーの平均）。"""
    p = np.asarray(probs, dtype=np.float64)
    c = p.shape[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        ent = -np.sum(np.where(p > 0, p * np.log(p), 0.0), axis=-1)
    return {
        "mean_max_prob": float(np.mean(np.max(p, axis=-1))),
        "mean_normalized_entropy": float(np.mean(ent / np.log(c))) if c > 1 else float("nan"),
        "uniform_prob": float(1.0 / c),
    }
