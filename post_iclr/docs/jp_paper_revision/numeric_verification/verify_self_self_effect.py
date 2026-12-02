"""Self→Self 陽性対照の効果量（原稿: 絶対値の中央値 5.4e-4、16 条件の範囲 6e-5〜2.7e-3、Qwen Base は 1e-4 以下）を、
ペア単位の派生 CSV（v1/results/derived/v1_phase_c_prompt_end/<model>/e4_interchangeability_pair_level.csv）から再計算する
（2026-11-15、読み取りのみ）。primary 行は r6 の table22_e4_primary.csv の primary_layer（alpha=1）を使い、
その層のペア平均 aligned_self_self_shift_{V,A} を計算して、r6 の self_to_self と突き合わせる。"""
import numpy as np, pandas as pd
T=pd.read_csv("results/rebuttal/r6_corrections/20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0/table22_e4_primary.csv")
rows=[]
for _,r in T.iterrows():
    pl=pd.read_csv(f"v1/results/derived/v1_phase_c_prompt_end/{r.model}/e4_interchangeability_pair_level.csv")
    s=pl[(pl.layer==r.primary_layer)&np.isclose(pl.alpha,1.0)]
    ax="V" if r.axis=="valence" else "A"
    v=float(s[f"aligned_self_self_shift_{ax}"].mean()); rows.append((r.model,r.axis,len(s),v,float(r.self_to_self)))
d=pd.DataFrame(rows,columns=["model","axis","n_pairs","recomputed","stored"])
d["absdiff"]=(d.recomputed-d.stored).abs()
print(d.to_string(index=False,float_format=lambda x:f"{x:.3e}"))
a=d.recomputed.abs()
print("条件数",len(d),"n_pairs の範囲",d.n_pairs.min(),d.n_pairs.max(),"保存値との最大差",f"{d.absdiff.max():.2e}")
print("絶対値の中央値",f"{a.median():.2e}","範囲",f"{a.min():.1e}","〜",f"{a.max():.1e}")
print("Qwen Base の絶対値",[f"{x:.1e}" for x in a[d.model=='qwen_base']])
