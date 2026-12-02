#!/usr/bin/env python3
"""Future E1・E2 本番実行用の凍結入力データを決定論的に生成する（CPU のみ）。

1. E1 用独立刺激（非 EmoBank、AIPsy 重複 0）:
   - 既に凍結済みの GoEmotions-192（`g8/data/goemotions_192/g8_pairs.csv`、Apache-2.0）を
     `e1_stimulus_split.py` 形式（`pair_id,text_neu,text_aff,emotion,role`）へ変換し、
     `future/data/e1_goemotions_192.csv` と出所 JSON
     `future/data/e1_goemotions_192_provenance.json` を出力する。
   - `discovery` -> `calibration`（96 ペア）、`confirmation` -> `evaluation`（96 ペア）。

2. E2 用帰無対照テキストプール（非 EmoBank、Apache-2.0、AIPsy 重複 0）:
   - ローカルキャッシュ済み `google-research-datasets/go_emotions` (`simplified`, `train`) から、
     `g8/data/goemotions_192` および `v1/data/processed/aipsy_4split_all.csv` のどちらとも
     完全一致・5-gram 近似重複が 0 の文を `seed=42` で 1,000 文抽出し、
     `future/data/e2_goemotions_null_pool.csv` とメタデータ JSON を出力する。
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from datasets import load_dataset

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from affective_empathy_eval.future_prereg import (  # noqa: E402
    normalize_text,
    sha256_file,
    text_overlap,
)

OUT_DIR = ROOT / "future" / "data"
G8_GOEMOTIONS_CSV = ROOT / "g8" / "data" / "goemotions_192" / "g8_pairs.csv"
AIPSY_CSV = ROOT / "v1" / "data" / "processed" / "aipsy_4split_all.csv"


def load_aipsy_texts() -> list[str]:
    with AIPSY_CSV.open(newline="", encoding="utf-8") as f:
        return [r["text"] for r in csv.DictReader(f) if r.get("text")]


def build_e1_stimuli(aipsy_texts: list[str]) -> dict[str, object]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    e1_csv = OUT_DIR / "e1_goemotions_192.csv"
    e1_prov = OUT_DIR / "e1_goemotions_192_provenance.json"

    role_map = {"discovery": "calibration", "confirmation": "evaluation"}
    out_rows: list[dict[str, str]] = []
    with G8_GOEMOTIONS_CSV.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            role = role_map[r["eval_split"]]
            out_rows.append(
                {
                    "pair_id": r["pair_id"],
                    "text_neu": r["text_neu"],
                    "text_aff": r["text_aff"],
                    "emotion": r["emotion"],
                    "role": role,
                }
            )

    with e1_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["pair_id", "text_neu", "text_aff", "emotion", "role"],
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(out_rows)

    all_texts = [r["text_neu"] for r in out_rows] + [r["text_aff"] for r in out_rows]
    ov = text_overlap(all_texts, aipsy_texts, shingle_n=5, jaccard_ge=0.5)
    if ov["exact"] != 0 or ov["near_duplicate"] != 0:
        raise RuntimeError(f"E1 GoEmotions 刺激が AIPsy と重複: {ov}")

    csv_sha = sha256_file(e1_csv)
    prov = {
        "creator": (
            "hiromi (deterministic extraction from Google GoEmotions simplified, Apache-2.0)"
        ),
        "created_on": "2026-11-24",
        "method": (
            "Converted from frozen g8/data/goemotions_192/g8_pairs.csv "
            "(google-research-datasets/go_emotions:simplified, word-count-matched pairs, "
            "discovery->calibration 96, confirmation->evaluation 96, non-EmoBank)"
        ),
        "derived_from_existing": False,
        "source_license": "Apache-2.0",
        "source_csv": str(G8_GOEMOTIONS_CSV.relative_to(ROOT)),
        "source_csv_sha256": sha256_file(G8_GOEMOTIONS_CSV),
        "text_sha256": csv_sha,
        "n_pairs": len(out_rows),
        "overlap_vs_aipsy": ov,
    }
    e1_prov.write_text(json.dumps(prov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "e1_csv": str(e1_csv.relative_to(ROOT)),
        "e1_csv_sha256": csv_sha,
        "e1_prov": str(e1_prov.relative_to(ROOT)),
        "n_pairs": len(out_rows),
        "overlap_vs_aipsy": ov,
    }


def build_e2_null_pool(
    aipsy_texts: list[str], n_texts: int = 1000, seed: int = 42
) -> dict[str, object]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pool_csv = OUT_DIR / "e2_goemotions_null_pool.csv"
    pool_meta = OUT_DIR / "e2_goemotions_null_pool_meta.json"

    g8_norm: set[str] = set()
    with G8_GOEMOTIONS_CSV.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g8_norm.add(normalize_text(r["text_neu"]))
            g8_norm.add(normalize_text(r["text_aff"]))
    aipsy_norm = {normalize_text(t) for t in aipsy_texts}

    ds = load_dataset("google-research-datasets/go_emotions", "simplified", split="train")
    candidates: list[dict[str, str]] = []
    seen_norm: set[str] = set()
    for row in ds:
        txt = " ".join(str(row["text"]).split())
        words = txt.split()
        if len(words) < 8 or len(words) > 40:
            continue
        if "http://" in txt or "https://" in txt or "[NAME]" in txt or "[RELIGION]" in txt:
            continue
        nt = normalize_text(txt)
        if nt in seen_norm or nt in g8_norm or nt in aipsy_norm:
            continue
        seen_norm.add(nt)
        candidates.append({"source_id": f"train:{row['id']}", "text": txt})

    candidates.sort(key=lambda x: x["source_id"])
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(candidates), size=min(len(candidates), n_texts * 2), replace=False)

    # Filter out any 5-gram near-duplicate vs AIPsy and select exactly n_texts
    selected: list[dict[str, str]] = []
    for i in idx:
        c = candidates[int(i)]
        ov = text_overlap([c["text"]], aipsy_texts, shingle_n=5, jaccard_ge=0.5)
        if ov["exact"] == 0 and ov["near_duplicate"] == 0:
            selected.append(c)
            if len(selected) == n_texts:
                break

    if len(selected) < n_texts:
        raise RuntimeError(f"候補不足: {len(selected)} < {n_texts}")

    with pool_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source_id", "text"], lineterminator="\n")
        w.writeheader()
        w.writerows(selected)

    ov_all = text_overlap([r["text"] for r in selected], aipsy_texts, shingle_n=5, jaccard_ge=0.5)
    pool_sha = sha256_file(pool_csv)
    meta = {
        "source_dataset": "google-research-datasets/go_emotions:simplified (train split)",
        "license": "Apache-2.0",
        "non_emobank": True,
        "seed": seed,
        "n_texts": len(selected),
        "sha256": pool_sha,
        "overlap_vs_aipsy": ov_all,
        "created_on": "2026-11-24",
    }
    pool_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "pool_csv": str(pool_csv.relative_to(ROOT)),
        "pool_csv_sha256": pool_sha,
        "n_texts": len(selected),
        "overlap_vs_aipsy": ov_all,
    }


def main() -> int:
    aipsy_texts = load_aipsy_texts()
    e1 = build_e1_stimuli(aipsy_texts)
    e2 = build_e2_null_pool(aipsy_texts)
    out = {"e1": e1, "e2": e2}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
