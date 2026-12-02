#!/usr/bin/env python3
"""G1 環境差検証（別 GPU で 1 回だけ再採点する最大 40 刺激）の選定。CPU のみ・読み取り専用。

入力（読むだけ）:
  - 主解析 raw CSV（behavioral/results/raw/aipsy_4split/behavioral_aipsy_qwen_base_4split.csv）
  - G1 本番 CSV（results/rebuttal/g1_scoring/g1_beh_qwen_base_001/behavioral/qwen_base/*.csv）
  - 刺激 CSV と、ローカル HF キャッシュの tokenizer（重みは読まない）

選定規則（決定的。乱数なし）。系列長 L = プロンプトのトークン数 + 17（候補は全て 17 トークン）:
  A  最頻値が主解析と G1 で異なった刺激（Writer/Reader/Self のいずれか）をすべて
  B  A 以外で、主解析と G1 の期待値差（V/A/D の最大絶対差、3 課題の最大）が大きい上位 6 件
  C  対照（安定）: どの課題でも差なし、かつ 3 課題とも L%16 が STABLE に入る刺激から、
     元データ順に等間隔で 6 件
  D  対照（不安定長）: どの課題でも差なし、かつ 2 課題以上で L%16 が UNSTABLE に入る刺激から、
     元データ順に等間隔で 6 件
STABLE / UNSTABLE は、G1 本番と主解析の比較（全 1440 組）で差の出た割合を L%16 別に見て
決めた**事後的・探索的**な分類であり、独立した検証ではない。

出力: ID ファイル（1 行 1 ID、# 以降は群と理由）。既存ファイルは上書きしない。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

TASKS = (("writer", "w"), ("reader", "r"), ("self", "s"))
STABLE = frozenset({11, 12, 13, 0, 1, 2, 3, 4, 5})
UNSTABLE = frozenset({6, 7, 8, 9, 10, 14, 15})
N_CAND_TOKENS = 17
CHANGED_EPS = 1e-6

PRIMARY_CSV = "behavioral/results/raw/aipsy_4split/behavioral_aipsy_qwen_base_4split.csv"
G1_CSV = (
    "results/rebuttal/g1_scoring/g1_beh_qwen_base_001/behavioral/qwen_base/"
    "behavioral_aipsy_qwen_base_4split.csv"
)
STIMULI = "v1/data/processed/aipsy_4split_all.csv"
MODEL_ID = "Qwen/Qwen2.5-1.5B"
REVISION = "8faed761d45a263340a0528343f099c05c9a4323"


def evenly_spaced(items: list[int], k: int) -> list[int]:
    if len(items) < k:
        raise ValueError(f"候補が足りません: {len(items)} < {k}")
    pos = np.unique(np.round(np.linspace(0, len(items) - 1, k)).astype(int))
    if len(pos) != k:
        raise ValueError("等間隔の選択で重複が出ました")
    return [items[i] for i in pos]


def select(primary: pd.DataFrame, g1: pd.DataFrame, lengths: dict[str, np.ndarray]) -> dict:
    if not (primary["id"].values == g1["id"].values).all():
        raise ValueError("主解析と G1 の id の並びが一致しません")
    n = len(primary)
    max_de = np.zeros((n, 3))
    flip = np.zeros((n, 3), dtype=bool)
    for t, (_, k) in enumerate(TASKS):
        d = np.max(
            [(g1[f"{k}_e{x}"] - primary[f"{k}_e{x}"]).abs().to_numpy() for x in "vad"], axis=0
        )
        max_de[:, t] = d
        flip[:, t] = np.any(
            [(g1[f"{k}_g{x}"] != primary[f"{k}_g{x}"]).to_numpy() for x in "vad"], axis=0
        )
    changed_any = (max_de > CHANGED_EPS).any(axis=1)
    flip_any = flip.any(axis=1)
    mod16 = np.stack([lengths[name] % 16 for name, _ in TASKS], axis=1)

    grp_a = [i for i in range(n) if flip_any[i]]
    taken = set(grp_a)
    order_b = [i for i in np.argsort(-max_de.max(axis=1), kind="stable") if i not in taken]
    grp_b = [int(i) for i in order_b[:6]]
    taken |= set(grp_b)
    c_pool = [
        i
        for i in range(n)
        if i not in taken and not changed_any[i] and all(int(m) in STABLE for m in mod16[i])
    ]
    grp_c = evenly_spaced(c_pool, 6)
    taken |= set(grp_c)
    d_pool = [
        i
        for i in range(n)
        if i not in taken and not changed_any[i] and sum(int(m) in UNSTABLE for m in mod16[i]) >= 2
    ]
    grp_d = evenly_spaced(d_pool, 6)
    groups = {
        "A_mode_flip": grp_a,
        "B_large_dE": grp_b,
        "C_stable_ctrl": grp_c,
        "D_unstable_len_ctrl": grp_d,
    }
    allidx = [i for g in groups.values() for i in g]
    if len(allidx) != len(set(allidx)):
        raise ValueError("群の間で刺激が重複しました")
    if len(allidx) > 40:
        raise ValueError(f"刺激が 40 を超えました: {len(allidx)}")
    return {"groups": groups, "n_c_pool": len(c_pool), "n_d_pool": len(d_pool)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="configs/rebuttal_g1_env_check_ids.txt")
    args = ap.parse_args(argv)
    out = ROOT / args.out
    if out.exists():
        raise FileExistsError(f"既存ファイルは上書きしません: {out}")

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from transformers import AutoTokenizer

    from behavioral.primary.run_behavioral_aipsy import construct_prompt

    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=REVISION, local_files_only=True)
    stim = pd.read_csv(ROOT / STIMULI)
    primary = pd.read_csv(ROOT / PRIMARY_CSV)
    g1 = pd.read_csv(ROOT / G1_CSV)
    lengths = {
        name: np.array(
            [
                len(
                    tok.encode(
                        construct_prompt(tok, txt, name, is_instruct=False),
                        add_special_tokens=False,
                    )
                )
                + N_CAND_TOKENS
                for txt in stim["text"]
            ]
        )
        for name, _ in TASKS
    }
    sel = select(primary, g1, lengths)
    member = {i: g for g, idx in sel["groups"].items() for i in idx}
    lines = [
        "# G1 環境差検証: Qwen Base の 40 刺激（scripts/rebuttal/g1_select_env_check_ids.py が生成）",  # noqa: E501
        "# 規則と STABLE/UNSTABLE の定義はスクリプト冒頭を参照。事後的・探索的な選定。",
        f"# 候補数: C={sel['n_c_pool']} D={sel['n_d_pool']}",
    ]
    for i in sorted(member):
        mods = ",".join(str(int(lengths[name][i] % 16)) for name, _ in TASKS)
        lines.append(f"{stim['id'].iloc[i]}  # {member[i]} L%16(w,r,s)={mods}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    counts = {g: len(v) for g, v in sel["groups"].items()}
    print(f"[select] {len(member)} 刺激 -> {out}  群別: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
