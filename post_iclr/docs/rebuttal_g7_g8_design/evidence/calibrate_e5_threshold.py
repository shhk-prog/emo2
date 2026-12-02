"""重複検査の閾値の較正(CPU、オフライン)。既存の独立したシナリオ(G6・G7 の Clinical 192 本)だけを使う。
G8 の新規データは、まだ存在しない(使っていない)。モデルの評価ではない。

目的: 著者の決定の閾値 cosine ≥ 0.85 が、このモデル(multilingual-e5-base、設定どおりの前処理)で、
「意味が似ている」をどれだけ選別できるかを、データの評価の前に確認する。
"""

import os
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import g8_data_tools as g8
import numpy as np

cfg = g8.load_cfg()
ex = g8.load_existing(cfg)
embed = g8.make_e5_embedder(cfg)
Ec = embed(ex["text_aff"].astype(str).tolist())
En = embed(ex["text_neu"].astype(str).tolist())
emo = ex["emotion"].astype(str).to_numpy()
dom = ex["domain"].to_numpy(dtype=float)
S = Ec @ Ec.T
iu = np.triu_indices(len(ex), 1)
s = S[iu]
same_e = (emo[:, None] == emo[None, :])[iu]
same_c = same_e & (dom[:, None] == dom[None, :])[iu]


def q(a):
    return np.round(np.percentile(a, [0, 5, 50, 95, 100]), 3).tolist()


print("model:", cfg["dedup"]["embedding"]["model"], cfg["dedup"]["embedding"]["model_revision"])
for name, m in [
    ("全ペア", np.ones_like(s, bool)),
    ("異なる感情", ~same_e),
    ("同じ感情・異なるドメイン", same_e & ~same_c),
    ("同じ感情・同じドメイン", same_c),
]:
    print(f"{name}: n={int(m.sum())} pct[0,5,50,95,100]={q(s[m])} 0.85 以上の割合={float((s[m] >= 0.85).mean()):.3f}")
mp = np.einsum("ij,ij->i", Ec, En)
print("対応する Clinical-Neutral(意図的にほぼ言い換え):", q(mp), "0.85 以上の割合", float((mp >= 0.85).mean()))
np.fill_diagonal(S, -1)
nn = S.max(1)
for t in cfg["dedup"]["report_thresholds"]:
    print(f"各シナリオの最近傍の cosine ≥ {t}: {float((nn >= t).mean()):.3f}(既存の独立なシナリオ)")
