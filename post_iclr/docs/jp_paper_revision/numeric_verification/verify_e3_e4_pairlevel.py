"""E3/E4 を、ペア単位の派生CSV(V1の最も生に近い保存物。V1の生ログ・隠れ状態は未保存)から再計算し、集約CSVと照合する
(2026-11-15、読み取りのみ、GPU不使用)。モデル推論の再実行ではない。"""
import numpy as np, pandas as pd, glob, os
base="v1/results/derived/v1_phase_c_prompt_end"; worst=0; n=0
for m in sorted(os.listdir(base)):
    d=f"{base}/{m}"
    if not os.path.exists(f"{d}/e3_causal_map_pair_level.csv"): continue
    pl=pd.read_csv(f"{d}/e3_causal_map_pair_level.csv"); ag=pd.read_csv(f"{d}/e3_causal_map.csv").sort_values("layer")
    best=None
    for name,sub in (("all",pl),("conf",pl[pl.eval_split=="confirmation"]),("disc",pl[pl.eval_split=="discovery"])):
        g=sub.groupby("layer")
        for how in ("mean_of_mag","mag_of_mean_shift"):
            if how=="mean_of_mag": r=g.magnitude_reader.mean().values; s=g.magnitude_self.mean().values
            else:
                r=np.sqrt(g.shift_V_reader.mean()**2+g.shift_A_reader.mean()**2).values; s=np.sqrt(g.shift_V_self.mean()**2+g.shift_A_self.mean()**2).values
            if len(r)!=len(ag): continue
            e=max(np.abs(r-ag.magnitude_reader.values).max(),np.abs(s-ag.magnitude_self.values).max())
            if best is None or e<best[0]: best=(e,name,how)
    print(f"E3 {m:16s} 最良一致: 集計={best[1]:5s} 方式={best[2]:18s} 最大絶対差={best[0]:.3g}"); worst=max(worst,best[0]); n+=1
print("E3 最大差(全モデル)",worst,"件",n)

# ---- E4: ペア単位 → (layer, alpha) 平均 を集約CSVと照合 ----
cols=["aligned_matched_shift_V","aligned_matched_shift_A","aligned_random_shift_V","aligned_random_shift_A",
      "aligned_self_self_shift_V","aligned_self_self_shift_A","aligned_reader_reader_shift_V","aligned_reader_reader_shift_A",
      "aligned_specificity_V","aligned_specificity_A"]
w4=0; k=0
for m in sorted(os.listdir(base)):
    f=f"{base}/{m}/e4_interchangeability_pair_level.csv"
    if not os.path.exists(f): continue
    pl=pd.read_csv(f); ag=pd.read_csv(f"{base}/{m}/e4_interchangeability_results.csv")
    mean=pl.groupby(["layer","alpha"])[cols].mean().reset_index()
    mg=ag.merge(mean,on=["layer","alpha"],suffixes=("_agg","_pl"))
    e=max(np.abs(mg[c+"_agg"]-mg[c+"_pl"]).max() for c in cols)
    print(f"E4 {m:16s} 行(layer×alpha)={len(mg)}/{len(ag)} 最大絶対差={e:.3g}"); w4=max(w4,e); k+=1
print("E4 最大差(全モデル)",w4,"件",k)
