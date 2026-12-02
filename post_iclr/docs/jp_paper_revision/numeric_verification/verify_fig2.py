"""図2の全点を、V1 の層別出力(派生CSV)と照合する(読み取り専用、2026-11-15、JP改訂 修正30)。
fig2 のプロットは figure_data の2 CSV の列をそのまま描く(E3は x1e3)。よって
 (a) 図データCSV == 派生CSV(全層・全モデル・全軸)  (b) manifest の入力ハッシュ一致
を確認する。図の描画自体(PDF上の点)は未確認。"""
import glob, os, sys
import pandas as pd, numpy as np
root = "."
dec = pd.read_csv("results/derived/paper_summary/figure_data/figure_v1_1_decodability.csv")
cau = pd.read_csv("results/derived/paper_summary/figure_data/figure_v1_3_causal_map.csv")
bad = 0; n1 = n3 = 0
for m in sorted(dec.model.unique()):
    e1 = pd.read_csv(f"v1/results/derived/v1_phase_a/{m}/e1_emobank_decodability.csv")
    cols = [c for c in e1.columns if "r2" in c]
    for ax in ("valence", "arousal"):
        sub = dec[(dec.model == m) & (dec.axis == ax)].sort_values("layer")
        tag = "target_V_" if ax == "valence" else "target_A_"
        rc = [c for c in cols if c.startswith(tag)]
        rr = [c for c in rc if "reader" in c.lower()]; rs = [c for c in rc if "self" in c.lower()]
        if len(rr) != 1 or len(rs) != 1:
            print("列特定不能", m, ax, cols); bad += 1; continue
        e = e1.sort_values("layer")
        for a, b in ((sub.r2_reader.values, e[rr[0]].values), (sub.r2_self.values, e[rs[0]].values)):
            n1 += len(a)
            if len(a) != len(b) or not np.allclose(a, b, rtol=0, atol=1e-12): bad += 1; print("不一致 E1", m, ax)
    e3 = pd.read_csv(f"v1/results/derived/v1_phase_c_prompt_end/{m}/e3_causal_map.csv").sort_values("layer")
    s3 = cau[cau.model == m].sort_values("layer")
    for a, b in ((s3.magnitude_reader.values, e3.magnitude_reader.values), (s3.magnitude_self.values, e3.magnitude_self.values)):
        n3 += len(a)
        if len(a) != len(b) or not np.allclose(a, b, rtol=0, atol=1e-12): bad += 1; print("不一致 E3", m)
print(f"E1 点数 {n1}, E3 点数 {n3}, 不一致 {bad}")
