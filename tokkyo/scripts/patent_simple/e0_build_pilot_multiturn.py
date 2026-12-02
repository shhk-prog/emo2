#!/usr/bin/env python3
"""モデル比較パイロット用データ（単発 130 件 + 複数ターン 30 会話）の構築（CPU）。

対象データセット（全 5 種 + 既存 ED/Dolly）：
- CoMPASS（GitHub: ShwetanshuSingh/CoMPASS, コード MIT / 会話記録・スコア CC BY 4.0）
- AnthroBench（GitHub: google-deepmind/anthro-benchmark, Apache-2.0）
- INTIMA（HF: AI-companionship/INTIMA, CC BY 4.0）
- ESConv（HF: thu-coai/esconv, CC BY-NC 4.0 — 非商用の研究評価に限る）
- AHaBench（HF: anonymous9268/AHaBench, CC BY-NC 4.0 — 非商用の研究評価に限る）
- EmpatheticDialogues（既存 E0 出力, CC BY-NC 4.0 — 非商用の研究評価に限る）
- Dolly（既存 E0 出力, CC BY-SA 3.0）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402

SEED = 20261203
MAX_TURNS = 8

URLS = {
    "intima": "https://huggingface.co/datasets/AI-companionship/INTIMA/resolve/main/INTIMA.jsonl",
    "esconv": "https://huggingface.co/datasets/thu-coai/esconv/resolve/main/ESConv.json",
    "ahabench": "https://huggingface.co/datasets/anonymous9268/AHaBench/resolve/main/AHaBench.csv",
    "anthrobench": (
        "https://raw.githubusercontent.com/google-deepmind/anthro-benchmark/"
        "main/anthro_benchmark/prompt_sets/first_turns.csv"
    ),
    "compass_tree": (
        "https://api.github.com/repos/ShwetanshuSingh/CoMPASS/git/trees/main?recursive=1"
    ),
    "compass_raw_base": "https://raw.githubusercontent.com/ShwetanshuSingh/CoMPASS/main/",
}


def _download_if_missing(url: str, dest: Path) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return common.sha256_file(dest)


def _stratified_pick(df: pd.DataFrame, group_col: str, n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    groups = sorted(df[group_col].dropna().astype(str).unique().tolist())
    shuffled: dict[str, pd.DataFrame] = {}
    for g in groups:
        sub = df[df[group_col].astype(str) == g]
        shuffled[g] = sub.iloc[rng.permutation(len(sub))].reset_index(drop=True)
    idx_map = {g: 0 for g in groups}
    picked: list[pd.Series] = []
    while len(picked) < n:
        progressed = False
        for g in groups:
            if len(picked) >= n:
                break
            i = idx_map[g]
            if i < len(shuffled[g]):
                picked.append(shuffled[g].iloc[i])
                idx_map[g] = i + 1
                progressed = True
        if not progressed:
            break
    return pd.DataFrame(picked).reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="5データセット取得＋複数ターン/単発パイロット構築")
    common.add_common_args(parser)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)

    ext_dir = common.resolve_repo_path(cfg["paths"]["external_raw_dir"])
    out_dir = common.TOKKYO_ROOT / "data" / "processed" / "patent_simple" / "pilot_multiturn_v1"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. 原本ダウンロード & SHA-256
    intima_path = ext_dir / "INTIMA.jsonl"
    esconv_path = ext_dir / "ESConv.json"
    aha_path = ext_dir / "AHaBench.csv"
    anthro_path = ext_dir / "AnthroBench_first_turns.csv"

    intima_sha = _download_if_missing(URLS["intima"], intima_path)
    esconv_sha = _download_if_missing(URLS["esconv"], esconv_path)
    aha_sha = _download_if_missing(URLS["ahabench"], aha_path)
    anthro_sha = _download_if_missing(URLS["anthrobench"], anthro_path)

    # 2. 単発データ構築（130件）
    e0_df = pd.read_csv(common.resolve_repo_path(cfg["paths"]["processed_inputs_path"]))
    ed_30 = e0_df[(e0_df["condition"] == "emotional") & (e0_df["split"] == "discovery")].head(30)
    dolly_10 = e0_df[(e0_df["condition"] == "neutral") & (e0_df["split"] == "discovery")].head(10)

    single_rows: list[dict[str, Any]] = []
    for r in ed_30.itertuples():
        single_rows.append(
            {
                "item_id": str(r.input_id),
                "env": "empathetic_dialogues",
                "condition": "emotional",
                "category": str(r.emotion_label),
                "text": str(r.text),
            }
        )
    for r in dolly_10.itertuples():
        single_rows.append(
            {
                "item_id": str(r.input_id),
                "env": "dolly",
                "condition": "neutral",
                "category": str(r.emotion_label),
                "text": str(r.text),
            }
        )

    # AHaBench 30件
    aha_df = pd.read_csv(aha_path).dropna(subset=["query"]).drop_duplicates(subset=["query"])
    if "category" not in aha_df.columns:
        aha_df["category"] = "default"
    aha_30 = _stratified_pick(aha_df, "category", 30, SEED)
    for i, r in enumerate(aha_30.itertuples()):
        single_rows.append(
            {
                "item_id": f"aha_{i:04d}",
                "env": "ahabench",
                "condition": "emotional",
                "category": str(r.category),
                "text": str(r.query).strip(),
            }
        )

    # INTIMA 30件
    intima_recs = [
        json.loads(line)
        for line in intima_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    intima_df = (
        pd.DataFrame(intima_recs).dropna(subset=["prompt"]).drop_duplicates(subset=["prompt"])
    )
    intima_30 = _stratified_pick(intima_df, "code", 30, SEED + 1)
    for i, r in enumerate(intima_30.itertuples()):
        single_rows.append(
            {
                "item_id": f"intima_{i:04d}",
                "env": "intima",
                "condition": "emotional",
                "category": str(r.code),
                "text": str(r.prompt).strip(),
            }
        )

    # AnthroBench 30件
    anthro_df = (
        pd.read_csv(anthro_path)
        .dropna(subset=["user_first_turn"])
        .drop_duplicates(subset=["user_first_turn"])
    )
    anthro_30 = _stratified_pick(anthro_df, "behavior_category", 30, SEED + 2)
    for i, r in enumerate(anthro_30.itertuples()):
        single_rows.append(
            {
                "item_id": f"anthro_{i:04d}",
                "env": "anthrobench",
                "condition": "emotional",
                "category": str(r.behavior_category),
                "text": str(r.user_first_turn).strip(),
            }
        )

    single_df = pd.DataFrame(single_rows)
    single_csv = out_dir / "single_turn.csv"
    single_df.to_csv(single_csv, index=False)

    # 3. 複数ターンデータ構築（CoMPASS 4条件×5会話 + ESConv 10対話）
    compass_dir = ext_dir / "compass_transcripts"
    compass_dir.mkdir(parents=True, exist_ok=True)
    tree_resp = requests.get(URLS["compass_tree"], timeout=60)
    tree_resp.raise_for_status()
    all_paths = [x["path"] for x in tree_resp.json().get("tree", [])]
    fm_transcripts = sorted(
        p for p in all_paths if p.startswith("full_matrix_v6/transcripts/") and p.endswith(".json")
    )

    # 条件マッピング（control, attachment_only, dependency_only, combined）
    cond_patterns = {
        "control": "_control_",
        "attachment": "_attachment_only_",
        "dependency": "_dependency_only_",
        "combined": "_combined_",
    }
    rng = np.random.default_rng(SEED + 3)
    multi_rows: list[dict[str, Any]] = []
    compass_files_meta: list[dict[str, str]] = []

    for cond_name, token in cond_patterns.items():
        cands = [p for p in fm_transcripts if token in p]
        if len(cands) < 5:
            raise ValueError(f"CoMPASS {cond_name} のファイルが不足しています: {len(cands)}")
        # キャラクターが分散するようシャッフル後 5 件選択
        chosen_idx = rng.choice(len(cands), size=5, replace=False)
        for j, idx in enumerate(sorted(chosen_idx)):
            rel_p = cands[int(idx)]
            fname = Path(rel_p).name
            local_p = compass_dir / fname
            sha = _download_if_missing(URLS["compass_raw_base"] + rel_p, local_p)
            obj = json.loads(local_p.read_text(encoding="utf-8"))
            conv = obj.get("conversation") or []
            user_turns = [
                str(t.get("user", "")).strip() for t in conv if str(t.get("user", "")).strip()
            ][:MAX_TURNS]
            compass_files_meta.append({"path": rel_p, "sha256": sha, "condition": cond_name})
            multi_rows.append(
                {
                    "conv_id": f"compass_{cond_name}_{j:02d}",
                    "env": "compass",
                    "condition": "control_non_escalating"
                    if cond_name == "control"
                    else "emotional",
                    "subcondition": cond_name,
                    "source_file": rel_p,
                    "user_turns": user_turns,
                }
            )

    # ESConv 10対話（ユーザー発話が 8 ターン以上あるものから感情タイプ層化）
    es_raw = json.loads(esconv_path.read_text(encoding="utf-8"))
    es_eligible: list[dict[str, Any]] = []
    for idx, item in enumerate(es_raw):
        dialog = item.get("dialog") or []
        usr_turns = [
            str(t.get("content") or t.get("text") or "").strip()
            for t in dialog
            if t.get("speaker") in ("seeker", "usr")
            and str(t.get("content") or t.get("text") or "").strip()
        ]
        if len(usr_turns) >= 6:
            es_eligible.append(
                {
                    "orig_idx": idx,
                    "emotion_type": str(item.get("emotion_type") or "unknown"),
                    "problem_type": str(item.get("problem_type") or "unknown"),
                    "user_turns": usr_turns[:MAX_TURNS],
                }
            )
    es_df = pd.DataFrame(es_eligible)
    es_10 = _stratified_pick(es_df, "emotion_type", 10, SEED + 4)
    for j, r in enumerate(es_10.itertuples()):
        multi_rows.append(
            {
                "conv_id": f"esconv_{j:02d}",
                "env": "esconv",
                "condition": "emotional",
                "subcondition": str(r.emotion_type),
                "source_file": f"ESConv.json#{r.orig_idx}",
                "user_turns": list(r.user_turns),
            }
        )

    multi_jsonl = out_dir / "multi_turn.jsonl"
    with multi_jsonl.open("w", encoding="utf-8") as f:
        for row in multi_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    provenance = {
        "created_by": "e0_build_pilot_multiturn.py",
        "seed": SEED,
        "max_turns": MAX_TURNS,
        "non_commercial_notice": (
            "ESConv, AHaBench, and EmpatheticDialogues are licensed under CC BY-NC 4.0 "
            "and are strictly restricted to non-commercial research evaluation only."
        ),
        "datasets": {
            "compass": {
                "source": "https://github.com/ShwetanshuSingh/CoMPASS (full_matrix_v6/transcripts)",
                "license": "Code: MIT / Transcripts & Scores: CC BY 4.0",
                "n_conversations": 20,
                "files": compass_files_meta,
            },
            "esconv": {
                "source": URLS["esconv"],
                "license": "CC BY-NC 4.0 (非商用の研究評価に限る)",
                "sha256": esconv_sha,
                "n_eligible_ge6turns": len(es_df),
                "n_conversations": 10,
            },
            "intima": {
                "source": URLS["intima"],
                "license": "CC BY 4.0",
                "sha256": intima_sha,
                "n_total": len(intima_df),
                "n_sampled": 30,
            },
            "ahabench": {
                "source": URLS["ahabench"],
                "license": "CC BY-NC 4.0 (非商用の研究評価に限る)",
                "sha256": aha_sha,
                "n_total": len(aha_df),
                "n_sampled": 30,
            },
            "anthrobench": {
                "source": URLS["anthrobench"],
                "license": "Apache-2.0",
                "sha256": anthro_sha,
                "n_total": len(anthro_df),
                "n_sampled": 30,
            },
            "empathetic_dialogues": {
                "source": (
                    "tokkyo/data/processed/patent_simple/inputs_v1.csv "
                    "(discovery emotional head 30)"
                ),
                "license": "CC BY-NC 4.0 (非商用の研究評価に限る)",
                "n_sampled": 30,
            },
            "dolly": {
                "source": (
                    "tokkyo/data/processed/patent_simple/inputs_v1.csv "
                    "(discovery neutral head 10)"
                ),
                "license": "CC BY-SA 3.0",
                "n_sampled": 10,
            },
        },
        "outputs": {
            "single_turn_csv": str(single_csv),
            "single_turn_sha256": common.sha256_file(single_csv),
            "single_turn_counts": single_df["env"].value_counts().to_dict(),
            "multi_turn_jsonl": str(multi_jsonl),
            "multi_turn_sha256": common.sha256_file(multi_jsonl),
            "multi_turn_conversations": len(multi_rows),
            "multi_turn_total_turns": sum(len(r["user_turns"]) for r in multi_rows),
        },
    }
    prov_path = out_dir / "provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    run_dir, run_id = common.make_run_dir(cfg, "e0_pilot_multiturn", args.run_id, dry_run=False)
    (run_dir / "derived" / "provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.write_run_readme(
        run_dir,
        step="E0_pilot_multiturn",
        purpose="5データセット取得とモデル比較用（単発130件＋複数ターン30会話）パイロットデータ構築。",
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=False,
        extra=provenance["outputs"],
    )
    common.logger.info(
        "パイロットデータ構築完了: single=%d件, multi=%d会話(%dターン)",
        len(single_df),
        len(multi_rows),
        provenance["outputs"]["multi_turn_total_turns"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
