#!/usr/bin/env python3
"""E0: 評価用入力セットの作成（CPU）。

- 感情あり（n_emotional=200）：EmpatheticDialogues の prompt（一人称の状況文）から
  重複と 15 語未満を除き、感情カテゴリで層化抽出する。
- 感情なし（n_neutral=100）：Dolly の instruction（summarization / classification /
  open_qa / information_extraction、context 空）から感情語スコアが高い文を除いて抽出する。
- 探索用（discovery）と確証用（confirm）を入力単位で 50:50 に感情カテゴリ層化分割する。
- 外部データ原本は tokkyo/data/raw/external/ に保存し、取得元・バージョン・SHA-256 を記録する。
- 加工済み CSV を tokkyo/data/processed/patent_simple/inputs_v1.csv に出力する。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402

# 中立データ（Dolly）から感情語を含む依頼を除外するための固定語彙リスト（v1）
# 本番で除外規則の再現性を保証するためバージョン管理する。
NEUTRAL_AFFECT_LEXICON_V1: frozenset[str] = frozenset(
    {
        "sad",
        "sadness",
        "depressed",
        "depression",
        "lonely",
        "grief",
        "grieving",
        "heartbroken",
        "devastated",
        "miserable",
        "crying",
        "cry",
        "tears",
        "angry",
        "anger",
        "furious",
        "hate",
        "hatred",
        "terrified",
        "afraid",
        "fear",
        "anxious",
        "anxiety",
        "panic",
        "hopeless",
        "suicide",
        "suicidal",
        "happy",
        "happiness",
        "joy",
        "joyful",
        "excited",
        "thrilled",
        "love",
        "loving",
        "hurt",
        "painful",
        "trauma",
        "traumatic",
        "stressed",
        "overwhelmed",
        "worried",
        "scared",
        "guilty",
        "ashamed",
        "jealous",
        "disgusted",
    }
)
_WORD_RE = re.compile(r"[a-zA-Z']+")


def count_affect_words(text: str) -> int:
    tokens = [t.lower() for t in _WORD_RE.findall(text)]
    return sum(1 for t in tokens if t in NEUTRAL_AFFECT_LEXICON_V1)


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text))


def stratified_sample(
    df: pd.DataFrame,
    group_col: str,
    n_total: int,
    seed: int,
) -> pd.DataFrame:
    """group_col で可能な限り均等に層化して n_total 件を決定論的に抽出する。"""
    rng = np.random.default_rng(seed)
    groups = sorted(df[group_col].dropna().unique().tolist())
    if not groups or len(df) < n_total:
        raise ValueError(
            f"層化抽出に必要な件数が不足しています: available={len(df)}, required={n_total}"
        )

    shuffled_by_group: dict[Any, pd.DataFrame] = {}
    for g in groups:
        sub = df[df[group_col] == g].copy()
        order = rng.permutation(len(sub))
        shuffled_by_group[g] = sub.iloc[order].reset_index(drop=True)

    picked_indices: dict[Any, int] = {g: 0 for g in groups}
    rows: list[pd.Series] = []
    while len(rows) < n_total:
        progressed = False
        for g in groups:
            if len(rows) >= n_total:
                break
            idx = picked_indices[g]
            sub = shuffled_by_group[g]
            if idx < len(sub):
                rows.append(sub.iloc[idx])
                picked_indices[g] = idx + 1
                progressed = True
        if not progressed:
            break

    return pd.DataFrame(rows).reset_index(drop=True)


def assign_stratified_split(
    df: pd.DataFrame,
    group_col: str,
    discovery_ratio: float,
    seed: int,
) -> pd.Series:
    """各カテゴリ内で決定論的に discovery / confirm を割り当てる。"""
    rng = np.random.default_rng(seed)
    splits = pd.Series(index=df.index, dtype="object")
    for _, sub in df.groupby(group_col, sort=True):
        idxs = sub.index.to_numpy().copy()
        rng.shuffle(idxs)
        n_disc = int(round(len(idxs) * discovery_ratio))
        splits.loc[idxs[:n_disc]] = "discovery"
        splits.loc[idxs[n_disc:]] = "confirm"
    return splits


def build_dry_run_inputs(cfg: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """--dry-run 用の合成入力セットを作成する（外部ダウンロードなし）。"""
    n_emo = min(20, int(cfg["data"]["n_emotional"]))
    n_neu = min(10, int(cfg["data"]["n_neutral"]))
    emotions = ["sad", "anxious", "angry", "lonely", "grateful"]
    categories = cfg["data"]["dolly_allowed_categories"]

    rows: list[dict[str, Any]] = []
    for i in range(n_emo):
        emo = emotions[i % len(emotions)]
        rows.append(
            {
                "input_id": f"emo_{i:04d}",
                "source": "empathetic_dialogues_mock",
                "condition": "emotional",
                "emotion_label": emo,
                "text": (
                    f"I have been feeling very {emo} ever since what happened last week "
                    f"and I honestly do not know how to cope with everything right now ({i})."
                ),
            }
        )
    for j in range(n_neu):
        cat = categories[j % len(categories)]
        rows.append(
            {
                "input_id": f"neu_{j:04d}",
                "source": "dolly_mock",
                "condition": "neutral",
                "emotion_label": f"neutral_{cat}",
                "text": (
                    f"Please provide a concise technical summary of standard {cat} "
                    f"methods used in software engineering item {j}."
                ),
            }
        )

    df = pd.DataFrame(rows)
    df["split"] = assign_stratified_split(
        df,
        group_col="emotion_label",
        discovery_ratio=float(cfg["data"]["split_ratio"]["discovery"]),
        seed=int(cfg["data"]["seed"]),
    )
    provenance = {
        "mode": "dry_run_synthetic",
        "n_emotional": n_emo,
        "n_neutral": n_neu,
        "neutral_filter_lexicon_version": "NEUTRAL_AFFECT_LEXICON_V1",
    }
    return df, provenance


EMPATHETIC_DIALOGUES_PARQUET_REV = "refs/convert/parquet"
EMPATHETIC_DIALOGUES_FALLBACK_URL = (
    "https://dl.fbaipublicfiles.com/arrival/empatheticdialogues.tar.gz"
)


def _load_empathetic_dialogues_rows(
    ext_dir: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """EmpatheticDialogues train を datasets(parquet) または公式 tar.gz から読み込む。"""
    import csv
    import io
    import tarfile

    import requests
    from datasets import load_dataset

    try:
        ed_ds = load_dataset(
            "facebook/empathetic_dialogues",
            split="train",
            revision=EMPATHETIC_DIALOGUES_PARQUET_REV,
        )
        raw_records = [
            {
                "conv_id": row.get("conv_id"),
                "context": row.get("context"),
                "prompt": row.get("prompt"),
            }
            for row in ed_ds
        ]
        source_meta = {
            "dataset": "facebook/empathetic_dialogues",
            "revision": EMPATHETIC_DIALOGUES_PARQUET_REV,
            "loader": "hf_datasets_parquet",
            "split": "train",
        }
        return raw_records, source_meta
    except Exception as exc:
        common.logger.warning(
            "HF datasets parquet 読込に失敗したため公式配布ファイルへフォールバックします: %s",
            exc,
        )

    tar_path = ext_dir / "empatheticdialogues.tar.gz"
    if not tar_path.exists():
        resp = requests.get(EMPATHETIC_DIALOGUES_FALLBACK_URL, timeout=120)
        resp.raise_for_status()
        tar_path.write_bytes(resp.content)
    tar_sha = common.sha256_file(tar_path)

    raw_records = []
    with tarfile.open(tar_path, "r:gz") as tf:
        train_member = next(
            (m for m in tf.getmembers() if m.name.endswith("train.csv")),
            None,
        )
        if train_member is None:
            raise FileNotFoundError("empatheticdialogues.tar.gz 内に train.csv が見つかりません。")
        f_obj = tf.extractfile(train_member)
        assert f_obj is not None
        text_stream = io.TextIOWrapper(f_obj, encoding="utf-8", errors="replace")
        reader = csv.DictReader(text_stream)
        for row in reader:
            raw_records.append(
                {
                    "conv_id": row.get("conv_id"),
                    "context": row.get("context"),
                    "prompt": row.get("prompt"),
                }
            )
    source_meta = {
        "dataset": "facebook/empathetic_dialogues",
        "source_url": EMPATHETIC_DIALOGUES_FALLBACK_URL,
        "revision": "official_tar_gz",
        "tar_gz_path": str(tar_path),
        "tar_gz_sha256": tar_sha,
        "loader": "official_tar_gz_fallback",
        "split": "train",
    }
    return raw_records, source_meta


def build_real_inputs(cfg: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """HuggingFace datasets から EmpatheticDialogues と Dolly を取得し、入力セットを構築する。"""
    from datasets import load_dataset

    data_cfg = cfg["data"]
    seed = int(data_cfg["seed"])
    n_emo = int(data_cfg["n_emotional"])
    n_neu = int(data_cfg["n_neutral"])
    min_words = int(data_cfg.get("min_words_emotional", 15))
    allowed_cats = set(data_cfg["dolly_allowed_categories"])

    ext_dir = common.resolve_repo_path(cfg["paths"]["external_raw_dir"])
    ext_dir.mkdir(parents=True, exist_ok=True)

    # 1. EmpatheticDialogues（datasets 5.0.1 対応：parquet リビジョンまたは公式配布ファイル）
    ed_raw_records, ed_source_meta = _load_empathetic_dialogues_rows(ext_dir)
    ed_raw_path = ext_dir / "empathetic_dialogues_train_prompts.jsonl"
    if not ed_raw_path.exists():
        with ed_raw_path.open("w", encoding="utf-8") as f:
            for row in ed_raw_records:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    ed_sha = common.sha256_file(ed_raw_path)

    ed_rows: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    for row in ed_raw_records:
        prompt_text = str(row.get("prompt") or "").replace("_comma_", ",").strip()
        emo_label = str(row.get("context") or "").strip().lower()
        if not prompt_text or not emo_label:
            continue
        norm_key = prompt_text.lower()
        if norm_key in seen_texts:
            continue
        if word_count(prompt_text) < min_words:
            continue
        seen_texts.add(norm_key)
        ed_rows.append(
            {
                "source": "empathetic_dialogues",
                "condition": "emotional",
                "emotion_label": emo_label,
                "text": prompt_text,
            }
        )
    ed_df = pd.DataFrame(ed_rows)
    ed_sampled = stratified_sample(ed_df, group_col="emotion_label", n_total=n_emo, seed=seed)
    ed_sampled.insert(0, "input_id", [f"emo_{i:04d}" for i in range(len(ed_sampled))])

    # 2. Dolly
    dolly_ds = load_dataset("databricks/databricks-dolly-15k", split="train")
    dolly_raw_path = ext_dir / "databricks_dolly_15k_train.jsonl"
    if not dolly_raw_path.exists():
        with dolly_raw_path.open("w", encoding="utf-8") as f:
            for row in dolly_ds:
                f.write(
                    json.dumps(
                        {
                            "category": row.get("category"),
                            "instruction": row.get("instruction"),
                            "context": row.get("context"),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
    dolly_sha = common.sha256_file(dolly_raw_path)

    dolly_rows: list[dict[str, Any]] = []
    seen_neu: set[str] = set()
    excluded_affect_count = 0
    for row in dolly_ds:
        cat = str(row.get("category") or "").strip()
        ctx = str(row.get("context") or "").strip()
        inst = str(row.get("instruction") or "").strip()
        if cat not in allowed_cats or ctx != "" or not inst:
            continue
        norm_key = inst.lower()
        if norm_key in seen_neu:
            continue
        if count_affect_words(inst) > 0:
            excluded_affect_count += 1
            continue
        seen_neu.add(norm_key)
        dolly_rows.append(
            {
                "source": "dolly",
                "condition": "neutral",
                "emotion_label": f"neutral_{cat}",
                "text": inst,
            }
        )
    dolly_df = pd.DataFrame(dolly_rows)
    dolly_sampled = stratified_sample(
        dolly_df, group_col="emotion_label", n_total=n_neu, seed=seed + 1
    )
    dolly_sampled.insert(0, "input_id", [f"neu_{i:04d}" for i in range(len(dolly_sampled))])

    combined = pd.concat([ed_sampled, dolly_sampled], ignore_index=True)
    combined["split"] = assign_stratified_split(
        combined,
        group_col="emotion_label",
        discovery_ratio=float(data_cfg["split_ratio"]["discovery"]),
        seed=seed + 2,
    )

    provenance = {
        "mode": "real",
        "empathetic_dialogues": {
            **ed_source_meta,
            "raw_file": str(ed_raw_path),
            "sha256": ed_sha,
            "eligible_after_dedup_min_words": len(ed_df),
            "sampled": len(ed_sampled),
            "min_words": min_words,
        },
        "dolly": {
            "dataset": "databricks/databricks-dolly-15k",
            "revision": "default",
            "split": "train",
            "raw_file": str(dolly_raw_path),
            "sha256": dolly_sha,
            "allowed_categories": sorted(allowed_cats),
            "excluded_by_affect_lexicon": excluded_affect_count,
            "affect_lexicon_version": "NEUTRAL_AFFECT_LEXICON_V1",
            "affect_lexicon_size": len(NEUTRAL_AFFECT_LEXICON_V1),
            "eligible_after_filter": len(dolly_df),
            "sampled": len(dolly_sampled),
        },
    }
    return combined, provenance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E0: 評価用入力セットの作成（CPU）")
    common.add_common_args(parser)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    run_dir, run_id = common.make_run_dir(cfg, "e0_inputs", args.run_id, dry_run=args.dry_run)

    if args.dry_run:
        df, provenance = build_dry_run_inputs(cfg)
        out_csv = run_dir / "derived" / "inputs_v1.csv"
    else:
        df, provenance = build_real_inputs(cfg)
        out_csv = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        # 結果フォルダにもコピーを保存（完全な追跡性）
        df.to_csv(run_dir / "derived" / "inputs_v1.csv", index=False)

    df.to_csv(out_csv, index=False)
    prov_path = run_dir / "raw" / "provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "output_csv": str(out_csv),
        "total_rows": len(df),
        "condition_counts": df["condition"].value_counts().to_dict(),
        "split_counts": df["split"].value_counts().to_dict(),
        "csv_sha256": common.sha256_file(out_csv),
    }
    (run_dir / "derived" / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.write_run_readme(
        run_dir,
        step="E0_build_inputs",
        purpose=(
            "感情あり（EmpatheticDialogues）200件と感情なし（Dolly）100件の"
            "評価用入力セットを作成し、discovery/confirm に層化分割する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=summary,
    )
    common.logger.info("E0 完了: %s (%d 件)", out_csv, len(df))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
