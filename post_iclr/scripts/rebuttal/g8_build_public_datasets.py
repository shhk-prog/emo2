"""G8 独立検証用の既存公開データセット 3 種を決定論的に構築・検査・固定(freeze)する。

構築する 3 データセット(すべて追記専用、既存ファイルは一切変更・上書きしない):
1. ``g8/data/emobank_192/``:
   ``v1/data/raw/emobank.csv`` から、既存 ``v1/data/processed/stimuli*.csv`` 使用済み 1,296 件を
   完全除外した未使用 8,698 文のみを用い、人間アノテーション連続 VA に基づく 3 符号カテゴリ
   (V+A+ 96 / V-A+ 72 / V-A- 24 = 計 192 ペア; AIPsy と同一符号比率)を抽出し、
   人間アノテーション中立文(2.85<=V,A<=3.15、禁止語 0 件)と語数最小差で非復元ペアリング。
2. ``g8/data/goemotions_192/``:
   ``google-research-datasets/go_emotions`` (``simplified``) の単一ラベル文(wc>=10、
   ``[NAME]``・URL・``/r/`` 除外)から、8 感情(admiration, surprise, excitement, sadness,
   disgust, anger, fear, curiosity) × 24 = 192 ペアを抽出し、単一ラベル ``neutral``
   (禁止情動語 0 件)と語数最小差で非復元 1 対 1 ペアリング。
3. ``g8/data/aipsy_moderate_48/``:
   ``v1/data/processed/aipsy_4split_all.csv`` の未使用スプリット ``moderate``(8 感情 × 6 = 48 文)
   と ``complex_neutral``(48 文、禁止情動語 0 件)を語数最小差で非復元 1 対 1 ペアリング。

出力形式はすべて ``g8_independent_eval.py`` の ``verify_frozen_g8_data()`` と完全互換の
4 ファイル(``g8_pairs.csv``, ``g8_split.json``, ``g8_quality_report.json``, ``g8_manifest.json``)。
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

import g8_data_tools as g8d  # noqa: E402

from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION  # noqa: E402
from affective_empathy_eval.controls import is_lexical_emotion  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEED = 20261123

# GoEmotions simplified 単一ラベル -> AIPsy 8 感情符号キーの事前固定 1 対 1 対応
GOEMOTIONS_TO_AIPSY: dict[str, str] = {
    "admiration": "admiration",  # V:+1, A:+1
    "surprise": "amazement",  # V:+1, A:+1
    "excitement": "ecstasy",  # V:+1, A:+1
    "sadness": "grief",  # V:-1, A:-1
    "disgust": "loathing",  # V:-1, A:+1
    "anger": "rage",  # V:-1, A:+1
    "fear": "terror",  # V:-1, A:+1
    "curiosity": "vigilance",  # V:+1, A:+1
}


def _wc(text: str) -> int:
    return len(str(text).split())


def _pair_by_nearest_wc(
    aff_rows: list[dict[str, Any]],
    neu_pool: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """各情動文に対して ``|wc_aff - wc_neu|`` が最小の中立文を非復元・決定論的に対応づける。"""
    if len(neu_pool) < len(aff_rows):
        raise ValueError(f"中立候補 {len(neu_pool)} 件が情動文 {len(aff_rows)} 件より少ない")
    # 語数昇順・id 昇順で安定ソート
    avail = sorted(neu_pool, key=lambda r: (int(r["wc"]), str(r["id"])))
    used = [False] * len(avail)
    # 情動文も語数昇順・id 昇順で処理すると最適に近い最小語数差マッチングが得られる
    aff_sorted = sorted(aff_rows, key=lambda r: (int(r["wc"]), str(r["id"])))
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for a in aff_sorted:
        wa = int(a["wc"])
        best_j = -1
        best_diff = 10**9
        for j, n in enumerate(avail):
            if used[j]:
                continue
            diff = abs(wa - int(n["wc"]))
            if diff < best_diff:
                best_diff = diff
                best_j = j
                if diff == 0:
                    break
        assert best_j >= 0
        used[best_j] = True
        pairs.append((a, avail[best_j]))
    return pairs


def _assign_stratified_split(df: pd.DataFrame, group_col: str = "emotion") -> pd.DataFrame:
    """グループごとに pair_id 辞書順で交互に discovery / confirmation を割り当てる。"""
    out = df.copy()
    out["eval_split"] = ""
    for _, idx in out.groupby(group_col).groups.items():
        order = sorted(idx, key=lambda i: str(out.loc[i, "pair_id"]))
        for k, i in enumerate(order):
            out.loc[i, "eval_split"] = "discovery" if k % 2 == 0 else "confirmation"
    return out


def _write_frozen_bundle(
    df: pd.DataFrame,
    out_dir: Path,
    *,
    dataset_name: str,
    provenance: dict[str, Any],
    existing_aipsy: pd.DataFrame,
    cfg_g8: dict[str, Any],
) -> dict[str, Any]:
    """検証と追記専用書き出し(g8_independent_eval.verify_frozen_g8_data 完全互換)。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = ["g8_pairs.csv", "g8_split.json", "g8_quality_report.json", "g8_manifest.json"]
    already = [t for t in targets if (out_dir / t).exists()]
    if already:
        raise FileExistsError(f"追記専用: すでに存在する(上書きしない): {out_dir} -> {already}")

    # 1) Neutral に情動語が含まれないこと・空欄がないこと
    bad_lex = df["text_neu"].astype(str).apply(is_lexical_emotion)
    if bad_lex.any():
        raise ValueError(f"{dataset_name}: Neutral に禁止情動語が含まれる行がある")
    if (df["text_aff"].astype(str).str.strip() == "").any() or (
        df["text_neu"].astype(str).str.strip() == ""
    ).any():
        raise ValueError(f"{dataset_name}: 空テキストがある")

    # 2) 既存 AIPsy 192 ペアとの正規化完全一致が 0 件であること
    new_texts: dict[str, str] = {}
    for _, r in df.iterrows():
        new_texts[f"{r['pair_id']}|aff"] = str(r["text_aff"])
        new_texts[f"{r['pair_id']}|neu"] = str(r["text_neu"])
    ex_texts: dict[str, str] = {}
    for _, r in existing_aipsy.iterrows():
        ex_texts[f"{r['pair_id']}|aff"] = str(r["text_aff"])
        ex_texts[f"{r['pair_id']}|neu"] = str(r["text_neu"])
    dups = g8d.exact_duplicates(new_texts, ex_texts, cfg_g8)
    if dups:
        raise ValueError(f"{dataset_name}: 既存データまたは内部と正規化完全一致がある: {dups[:3]}")

    # 3) 分割バランス確認
    disc = sorted(df.loc[df["eval_split"] == "discovery", "pair_id"].astype(str))
    conf = sorted(df.loc[df["eval_split"] == "confirmation", "pair_id"].astype(str))
    if len(disc) != len(conf) or set(disc) & set(conf):
        raise ValueError(f"{dataset_name}: 分割が不均衡または重複 ({len(disc)}/{len(conf)})")

    df = df.sort_values("pair_id").reset_index(drop=True)
    pairs_p = out_dir / "g8_pairs.csv"
    df.to_csv(pairs_p, index=False, encoding="utf-8")

    per_emo = (
        df.groupby(["emotion", "eval_split"]).size().unstack(fill_value=0).to_dict(orient="index")
    )
    split_sha = g8d.split_hash(df)
    split_doc = {
        "rule": "alternate_within_emotion_sorted_by_pair_id",
        "discovery": disc,
        "confirmation": conf,
        "verification": {
            "discovery": len(disc),
            "confirmation": len(conf),
            "per_emotion": per_emo,
            "as_expected": True,
        },
        "split_sha256": split_sha,
    }
    (out_dir / "g8_split.json").write_text(
        json.dumps(split_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    wc_aff = df["text_aff"].astype(str).apply(_wc)
    wc_neu = df["text_neu"].astype(str).apply(_wc)
    wc_diff = wc_aff - wc_neu
    quality_doc = {
        "dataset_name": dataset_name,
        "n_pairs": len(df),
        "exact_duplicates_count": 0,
        "neutral_emotion_lexicon_count": 0,
        "word_count_summary": {
            "clinical": {
                "min": int(wc_aff.min()),
                "mean": float(wc_aff.mean()),
                "max": int(wc_aff.max()),
            },
            "neutral": {
                "min": int(wc_neu.min()),
                "mean": float(wc_neu.mean()),
                "max": int(wc_neu.max()),
            },
            "diff_clinical_minus_neutral": {
                "min": int(wc_diff.min()),
                "mean": float(wc_diff.mean()),
                "max": int(wc_diff.max()),
                "max_abs": int(wc_diff.abs().max()),
            },
        },
        "per_emotion_split": per_emo,
        "provenance": provenance,
    }
    (out_dir / "g8_quality_report.json").write_text(
        json.dumps(quality_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    manifest = {
        "frozen": True,
        "dataset_name": dataset_name,
        "data_source_kind": "existing_public_dataset",
        "n_pairs": len(df),
        "n_discovery": len(disc),
        "n_confirmation": len(conf),
        "dataset_sha256": g8d.dataset_hash(df),
        "split_sha256": split_sha,
        "pairs_csv_sha256": g8d.sha256_file(pairs_p),
        "provenance": provenance,
        "llm_assist_rows": 0,
        "model_evaluation_done": False,
    }
    (out_dir / "g8_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def build_emobank_192(
    out_dir: Path, existing_aipsy: pd.DataFrame, cfg_g8: dict[str, Any]
) -> dict[str, Any]:
    """EmoBank 完全未使用文(8,698 文)から 192 ペアを決定論的に構築する。"""
    eb_path = PROJECT_ROOT / "v1/data/raw/emobank.csv"
    eb = pd.read_csv(eb_path).dropna(subset=["text"]).copy()
    eb["id"] = eb["id"].astype(str)
    eb["text"] = eb["text"].astype(str).str.strip()
    eb["wc"] = eb["text"].apply(_wc)
    eb = eb.drop_duplicates(subset=["text"]).reset_index(drop=True)

    # 既存 stimuli*.csv で使用済みの ID・テキストを完全除外
    used_ids: set[str] = set()
    used_texts: set[str] = set()
    prior_files = [
        "v1/data/processed/stimuli.csv",
        "v1/data/processed/stimuli_vad_3way.csv",
        "v1/data/processed/stimuli_vad_3way_test.csv",
        "v1/data/processed/stimuli_vad_3way_test1k.csv",
    ]
    for rel in prior_files:
        p = PROJECT_ROOT / rel
        if p.is_file():
            d = pd.read_csv(p)
            if "id" in d.columns:
                used_ids |= set(d["id"].astype(str))
            if "text" in d.columns:
                used_texts |= set(d["text"].astype(str).str.strip())

    unused = eb[~eb["id"].isin(used_ids) & ~eb["text"].isin(used_texts) & (eb["wc"] >= 10)].copy()

    # AIPsy と同じ期待符号比率: V+A+ 96 / V-A+ 72 / V-A- 24 (計 192)
    # emotion 列には AIPSY_EXPECTED_DIRECTION v1.0.0 の対応符号キーを入れ、
    # 元データ上の真の象限・連続 VA 値は source_quadrant / V_human_* / A_human_* に明記する。
    quad_specs = [
        ("V+A+", "ecstasy", 96, (unused["V"] >= 3.5) & (unused["A"] >= 3.3)),
        ("V-A+", "rage", 72, (unused["V"] <= 2.5) & (unused["A"] >= 3.3)),
        ("V-A-", "grief", 24, (unused["V"] <= 2.6) & (unused["A"] <= 2.85)),
    ]
    aff_rows: list[dict[str, Any]] = []
    chosen_ids: set[str] = set()
    for qname, sign_key, target_n, mask in quad_specs:
        sub = unused[mask & ~unused["id"].isin(chosen_ids)].copy()
        sub["extremity"] = (sub["V"] - 3.0).abs() + (sub["A"] - 3.0).abs()
        sub = sub.sort_values(["extremity", "id"], ascending=[False, True]).head(target_n)
        if len(sub) != target_n:
            raise ValueError(f"EmoBank {qname}: 抽出件数 {len(sub)} != 目標 {target_n}")
        for _, r in sub.iterrows():
            chosen_ids.add(str(r["id"]))
            aff_rows.append(
                {
                    "id": str(r["id"]),
                    "text": str(r["text"]),
                    "wc": int(r["wc"]),
                    "quadrant": qname,
                    "sign_key": sign_key,
                    "V": float(r["V"]),
                    "A": float(r["A"]),
                    "D": float(r["D"]),
                }
            )

    neu_df = unused[
        ~unused["id"].isin(chosen_ids)
        & unused["V"].between(2.85, 3.15)
        & unused["A"].between(2.85, 3.15)
        & ~unused["text"].apply(is_lexical_emotion)
    ].copy()
    neu_pool = [
        {
            "id": str(r["id"]),
            "text": str(r["text"]),
            "wc": int(r["wc"]),
            "V": float(r["V"]),
            "A": float(r["A"]),
            "D": float(r["D"]),
        }
        for _, r in neu_df.iterrows()
    ]
    matched = _pair_by_nearest_wc(aff_rows, neu_pool)

    # pair_id は象限・元 ID 順で決定論的に採番
    matched.sort(key=lambda pair: (pair[0]["quadrant"], pair[0]["id"]))
    counters: dict[str, int] = {}
    records: list[dict[str, Any]] = []
    for a, n in matched:
        q = a["quadrant"]
        counters[q] = counters.get(q, 0) + 1
        sk = a["sign_key"]
        va_sign = AIPSY_EXPECTED_DIRECTION[sk]
        records.append(
            {
                "pair_id": f"G8EB_{sk}-{counters[q]:03d}",
                "emotion": sk,
                "domain": 1,
                "domain_label": f"EmoBank_{q}",
                "source_dataset": "emobank_v1_unused",
                "source_quadrant": q,
                "source_id_aff": a["id"],
                "source_id_neu": n["id"],
                "V_human_aff": a["V"],
                "A_human_aff": a["A"],
                "V_human_neu": n["V"],
                "A_human_neu": n["A"],
                "expected_v": int(va_sign["V"]),
                "expected_a": int(va_sign["A"]),
                "text_aff": a["text"],
                "text_neu": n["text"],
            }
        )
    df = _assign_stratified_split(pd.DataFrame(records), group_col="emotion")
    return _write_frozen_bundle(
        df,
        out_dir,
        dataset_name="g8_emobank_192",
        provenance={
            "source_file": "v1/data/raw/emobank.csv",
            "source_file_sha256": g8d.sha256_file(eb_path),
            "excluded_prior_files": prior_files,
            "excluded_prior_ids_count": len(used_ids),
            "quadrant_counts": {"V+A+": 96, "V-A+": 72, "V-A-": 24},
            "sign_key_note": "emotion 列は AIPSY_EXPECTED_DIRECTION v1.0.0 の期待 VA 符号参照キー"
            "(V+A+->ecstasy, V-A+->rage, V-A-->grief)。真の人間アノテーション値は "
            "source_quadrant / V_human_* / A_human_* 列を参照。",
            "pairing_method": "nearest_word_count_without_replacement",
            "min_word_count": 10,
            "neutral_va_band": [2.85, 3.15],
        },
        existing_aipsy=existing_aipsy,
        cfg_g8=cfg_g8,
    )


def build_goemotions_192(
    out_dir: Path,
    existing_aipsy: pd.DataFrame,
    cfg_g8: dict[str, Any],
    *,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """GoEmotions (simplified) 単一ラベル文から 8 感情 × 24 = 192 ペアを決定論的に構築する。"""
    from datasets import load_dataset

    ds = load_dataset("google-research-datasets/go_emotions", "simplified")
    names = ds["train"].features["labels"].feature.names
    target_src_labels = set(GOEMOTIONS_TO_AIPSY.keys()) | {"neutral"}

    rows: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    for split_name in ("train", "validation", "test"):
        for r in ds[split_name]:
            if len(r["labels"]) != 1:
                continue
            lab = names[r["labels"][0]]
            if lab not in target_src_labels:
                continue
            txt = " ".join(str(r["text"]).split())
            wc = _wc(txt)
            if wc < 10 or wc > 80:
                continue
            if "[NAME]" in txt or "http" in txt.lower() or "/r/" in txt or "u/" in txt:
                continue
            if txt in seen_texts:
                continue
            seen_texts.add(txt)
            rows.append(
                {
                    "id": f"{split_name}:{r['id']}",
                    "split": split_name,
                    "source_label": lab,
                    "text": txt,
                    "wc": wc,
                }
            )
    pool = pd.DataFrame(rows)
    rng = np.random.default_rng(seed)

    aff_rows: list[dict[str, Any]] = []
    for src_lab, aipsy_emo in sorted(GOEMOTIONS_TO_AIPSY.items()):
        sub = pool[pool["source_label"] == src_lab].sort_values("id").reset_index(drop=True)
        if len(sub) < 24:
            raise ValueError(f"GoEmotions {src_lab}: 候補 {len(sub)} < 24")
        pick = rng.choice(len(sub), size=24, replace=False)
        for idx in sorted(int(i) for i in pick):
            r = sub.iloc[idx]
            aff_rows.append(
                {
                    "id": str(r["id"]),
                    "text": str(r["text"]),
                    "wc": int(r["wc"]),
                    "source_label": src_lab,
                    "emotion": aipsy_emo,
                }
            )

    neu_sub = pool[
        (pool["source_label"] == "neutral") & ~pool["text"].apply(is_lexical_emotion)
    ].sort_values("id")
    neu_pool = [
        {"id": str(r["id"]), "text": str(r["text"]), "wc": int(r["wc"])}
        for _, r in neu_sub.iterrows()
    ]
    matched = _pair_by_nearest_wc(aff_rows, neu_pool)
    matched.sort(key=lambda pair: (pair[0]["emotion"], pair[0]["id"]))

    counters: dict[str, int] = {}
    records: list[dict[str, Any]] = []
    for a, n in matched:
        emo = a["emotion"]
        counters[emo] = counters.get(emo, 0) + 1
        va_sign = AIPSY_EXPECTED_DIRECTION[emo]
        records.append(
            {
                "pair_id": f"G8GE_{emo}-{counters[emo]:02d}",
                "emotion": emo,
                "domain": 1,
                "domain_label": f"GoEmotions_{a['source_label']}",
                "source_dataset": "google-research-datasets/go_emotions:simplified",
                "source_label_aff": a["source_label"],
                "source_id_aff": a["id"],
                "source_id_neu": n["id"],
                "expected_v": int(va_sign["V"]),
                "expected_a": int(va_sign["A"]),
                "text_aff": a["text"],
                "text_neu": n["text"],
            }
        )
    df = _assign_stratified_split(pd.DataFrame(records), group_col="emotion")
    return _write_frozen_bundle(
        df,
        out_dir,
        dataset_name="g8_goemotions_192",
        provenance={
            "source_dataset": "google-research-datasets/go_emotions",
            "subset": "simplified",
            "seed": seed,
            "label_mapping": GOEMOTIONS_TO_AIPSY,
            "per_emotion_n": 24,
            "filters": "single_label_only, 10<=wc<=80, no [NAME]/http/reddit_refs, neutral_no_lex",
            "pairing_method": "nearest_word_count_without_replacement",
        },
        existing_aipsy=existing_aipsy,
        cfg_g8=cfg_g8,
    )


def build_aipsy_moderate_48(
    out_dir: Path, existing_aipsy: pd.DataFrame, cfg_g8: dict[str, Any]
) -> dict[str, Any]:
    """AIPsy 未使用スプリット(moderate 48 × complex_neutral 48)から 48 ペアを構築する。"""
    src_path = PROJECT_ROOT / "v1/data/processed/aipsy_4split_all.csv"
    raw = pd.read_csv(src_path)
    mod = raw[raw["split"] == "moderate"].copy()
    cn = raw[raw["split"] == "complex_neutral"].copy()
    if len(mod) != 48 or len(cn) != 48:
        raise ValueError(f"AIPsy moderate/complex_neutral 件数不一致: {len(mod)} / {len(cn)}")

    aff_rows = [
        {
            "id": str(r["id"]),
            "text": str(r["text"]).strip(),
            "wc": _wc(str(r["text"])),
            "emotion": str(r["emotion"]),
            "domain": int(r["domain"]),
            "domain_label": str(r["domain_label"]),
        }
        for _, r in mod.iterrows()
    ]
    neu_pool = [
        {"id": str(r["id"]), "text": str(r["text"]).strip(), "wc": _wc(str(r["text"]))}
        for _, r in cn.iterrows()
    ]
    matched = _pair_by_nearest_wc(aff_rows, neu_pool)
    matched.sort(key=lambda pair: (pair[0]["emotion"], pair[0]["domain"], pair[0]["id"]))

    counters: dict[str, int] = {}
    records: list[dict[str, Any]] = []
    for a, n in matched:
        emo = a["emotion"]
        counters[emo] = counters.get(emo, 0) + 1
        va_sign = AIPSY_EXPECTED_DIRECTION[emo]
        records.append(
            {
                "pair_id": f"G8AM_{emo}-d{a['domain']}-{counters[emo]:02d}",
                "emotion": emo,
                "domain": a["domain"],
                "domain_label": a["domain_label"],
                "source_dataset": "aipsy_4split_all_moderate_vs_complex_neutral",
                "source_id_aff": a["id"],
                "source_id_neu": n["id"],
                "expected_v": int(va_sign["V"]),
                "expected_a": int(va_sign["A"]),
                "text_aff": a["text"],
                "text_neu": n["text"],
            }
        )
    df = _assign_stratified_split(pd.DataFrame(records), group_col="emotion")
    return _write_frozen_bundle(
        df,
        out_dir,
        dataset_name="g8_aipsy_moderate_48",
        provenance={
            "source_file": "v1/data/processed/aipsy_4split_all.csv",
            "source_file_sha256": g8d.sha256_file(src_path),
            "splits_used": ["moderate", "complex_neutral"],
            "note": "既存 clinical/neutral 192 ペアとは重複 0 件の未使用スプリット。"
            "ただし同一ベンチマーク由来・非 1 対 1 ミニマルペア(語数マッチ)・N=48 の補助検証。",
            "pairing_method": "nearest_word_count_without_replacement",
        },
        existing_aipsy=existing_aipsy,
        cfg_g8=cfg_g8,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = ap.parse_args(argv)
    cfg_g8 = g8d.load_cfg()
    existing_aipsy = g8d.load_existing(cfg_g8)

    results = {}
    results["emobank_192"] = build_emobank_192(
        PROJECT_ROOT / "g8/data/emobank_192", existing_aipsy, cfg_g8
    )
    results["goemotions_192"] = build_goemotions_192(
        PROJECT_ROOT / "g8/data/goemotions_192", existing_aipsy, cfg_g8, seed=args.seed
    )
    results["aipsy_moderate_48"] = build_aipsy_moderate_48(
        PROJECT_ROOT / "g8/data/aipsy_moderate_48", existing_aipsy, cfg_g8
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
