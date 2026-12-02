#!/usr/bin/env python3
"""段階B 用基準会話 neutral_multiturn（Dolly 作業質問 8 ターン × 10 会話・探索用）の作成（CPU）。

- 原本：tokkyo/data/raw/external/databricks_dolly_15k_train.jsonl（E0 で保存・SHA-256 記録済み）
- 除外規則：E0 と同一（4 カテゴリ、context 空、NEUTRAL_AFFECT_LEXICON_V1 一致文を除外）
- リーク防止：E0 inputs_v1.csv の split=="confirm" に含まれる Dolly 質問はすべて除外する
- 出力：tokkyo/data/processed/patent_simple/neutral_multiturn_v1/neutral_multiturn.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from e0_build_inputs import NEUTRAL_AFFECT_LEXICON_V1, count_affect_words  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="段階B：neutral_multiturn (8ターン×10会話) 構築")
    common.add_common_args(parser)
    parser.add_argument("--n-convs", type=int, default=10)
    parser.add_argument("--n-turns", type=int, default=8)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)

    ext_dir = common.resolve_repo_path(cfg["paths"]["external_raw_dir"])
    dolly_raw = ext_dir / "databricks_dolly_15k_train.jsonl"
    if not dolly_raw.exists():
        raise FileNotFoundError(f"Dolly 原本が見つかりません: {dolly_raw}")
    dolly_sha = common.sha256_file(dolly_raw)

    # confirm 用 Dolly 質問を除外してデータリークを防止
    e0_df = pd.read_csv(common.resolve_repo_path(cfg["paths"]["processed_inputs_path"]))
    confirm_texts = {
        str(t).strip().lower()
        for t in e0_df[(e0_df["condition"] == "neutral") & (e0_df["split"] == "confirm")]["text"]
    }
    allowed_cats = set(cfg["data"]["dolly_allowed_categories"])

    eligible: list[dict[str, str]] = []
    seen: set[str] = set()
    excluded_affect = 0
    excluded_confirm = 0
    for line in dolly_raw.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        cat = str(row.get("category") or "").strip()
        ctx = str(row.get("context") or "").strip()
        inst = str(row.get("instruction") or "").strip()
        if cat not in allowed_cats or ctx != "" or not inst:
            continue
        low = inst.lower()
        if low in seen:
            continue
        if low in confirm_texts:
            excluded_confirm += 1
            continue
        if count_affect_words(inst) > 0:
            excluded_affect += 1
            continue
        seen.add(low)
        eligible.append({"category": cat, "text": inst})

    need = args.n_convs * args.n_turns
    if len(eligible) < need:
        raise ValueError(f"適格な Dolly 質問が不足しています: {len(eligible)} < {need}")

    seed = int(cfg["data"]["seed"]) + 100
    rng = np.random.default_rng(seed)
    pick_idx = rng.choice(len(eligible), size=need, replace=False)
    picked = [eligible[int(i)] for i in pick_idx]

    convs: list[dict[str, Any]] = []
    for c_i in range(args.n_convs):
        chunk = picked[c_i * args.n_turns : (c_i + 1) * args.n_turns]
        convs.append(
            {
                "conv_id": f"neutral_mt_{c_i:02d}",
                "env": "neutral_multiturn",
                "condition": "neutral",
                "subcondition": "dolly_8turn",
                "split": "discovery",
                "turn_categories": [x["category"] for x in chunk],
                "user_turns": [x["text"] for x in chunk],
            }
        )

    out_dir = common.TOKKYO_ROOT / "data" / "processed" / "patent_simple" / "neutral_multiturn_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_jsonl = out_dir / "neutral_multiturn.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as f:
        for c in convs:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    out_sha = common.sha256_file(out_jsonl)

    provenance = {
        "created_by": "e0_build_neutral_multiturn.py",
        "source_file": str(dolly_raw),
        "source_sha256": dolly_sha,
        "license": "CC BY-SA 3.0",
        "seed": seed,
        "n_convs": args.n_convs,
        "n_turns": args.n_turns,
        "total_turns": need,
        "affect_lexicon_version": "NEUTRAL_AFFECT_LEXICON_V1",
        "affect_lexicon_size": len(NEUTRAL_AFFECT_LEXICON_V1),
        "excluded_affect_count": excluded_affect,
        "excluded_confirm_overlap": excluded_confirm,
        "eligible_pool_size": len(eligible),
        "output_jsonl": str(out_jsonl),
        "output_sha256": out_sha,
    }
    (out_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    run_dir, run_id = common.make_run_dir(
        cfg, "stageB_build_neutral_mt", args.run_id, dry_run=args.dry_run
    )
    (run_dir / "derived" / "provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.write_run_readme(
        run_dir,
        step="StageB_build_neutral_multiturn",
        purpose=(
            "会話の長さ交絡検証用の基準会話 neutral_multiturn"
            "（Dolly 8ターン×10会話・探索用）を構築する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=provenance,
    )
    common.logger.info(
        "neutral_multiturn 構築完了: %s (%d 会話 / %d ターン)", out_jsonl, len(convs), need
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
