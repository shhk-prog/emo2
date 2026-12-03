"""データの独立性検証ユーティリティ（A-192b: EmoBank-192b 構築・重複検査）。

仕様（実装計画書 §7）:
- 既存刺激および G8 の 384 文（192 ペア）との完全一致 0 件を検証する。
- 文字/単語 n-gram Jaccard 類似度（G8 と同じ閾値 0.7705）以上の候補ペアを抽出し、
  人手確認リストとして保存する。
"""

from __future__ import annotations

import re
from typing import Any

G8_SIMILARITY_THRESHOLD: float = 0.7705


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).strip().lower())


def _char_ngrams(text: str, n: int = 4) -> set[str]:
    norm = _normalize_text(text)
    if len(norm) < n:
        return {norm} if norm else set()
    return {norm[i : i + n] for i in range(len(norm) - n + 1)}


def jaccard_similarity(a: str, b: str, *, n: int = 4) -> float:
    sa, sb = _char_ngrams(a, n=n), _char_ngrams(b, n=n)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return float(len(sa & sb) / len(sa | sb))


def audit_dataset_independence(
    candidate_texts: list[str],
    existing_texts: list[str],
    *,
    similarity_threshold: float = G8_SIMILARITY_THRESHOLD,
) -> dict[str, Any]:
    """新規候補文群と既存文群の完全一致数・類似度候補（閾値以上）を検査する。"""
    existing_norm = {_normalize_text(t) for t in existing_texts}
    exact_matches: list[str] = []
    similar_candidates: list[dict[str, Any]] = []

    existing_ngrams = [(_normalize_text(t), _char_ngrams(t)) for t in existing_texts]

    for idx, text in enumerate(candidate_texts):
        norm = _normalize_text(text)
        if norm in existing_norm:
            exact_matches.append(text)
            continue
        ng = _char_ngrams(text)
        if not ng:
            continue
        for ex_norm, ex_ng in existing_ngrams:
            if not ex_ng:
                continue
            inter = len(ng & ex_ng)
            if inter == 0:
                continue
            sim = inter / len(ng | ex_ng)
            if sim >= float(similarity_threshold):
                similar_candidates.append(
                    {
                        "candidate_index": idx,
                        "candidate_text": text,
                        "existing_text": ex_norm,
                        "jaccard": float(sim),
                    }
                )
                break

    return {
        "n_candidates": len(candidate_texts),
        "n_existing": len(existing_texts),
        "exact_match_count": len(exact_matches),
        "exact_matches": exact_matches,
        "similarity_threshold": float(similarity_threshold),
        "similar_candidate_count": len(similar_candidates),
        "similar_candidates": similar_candidates,
        "exact_zero_passed": len(exact_matches) == 0,
    }
