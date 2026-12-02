"""V1 の『自然変位に対する相対効果』の範囲(原稿 0.039–0.328、査読回答案 0.039–0.329)を、ペア単位の保存結果から独立に再計算する
(2026-11-15、読み取りのみ、GPU不使用)。集計は r4 の e3_relative_to_natural.csv と同じ定義: split=all(192ペア)、
Table 21 のピーク層、ペアごとの比 intervention_magnitude / natural_magnitude の中央値。"""
import numpy as np, pandas as pd
D="results/rebuttal/r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953"
agg=pd.read_csv(f"{D}/e3_relative_to_natural.csv"); pl=pd.read_csv(f"{D}/e3_pair_level_with_natural.csv")
a=agg[agg.split=="all"]
rows=[]
for _,r in a.iterrows():
    s=pl[(pl.model==r.model)&(pl.task==r.task)&(pl.layer==r.layer)]
    ratio=(s.intervention_magnitude/s.natural_magnitude).to_numpy(float)
    rows.append((r.model,r.task,len(s),float(np.median(ratio)),float(r.median_pairwise_ratio),
                 float(s.intervention_magnitude.mean()/s.natural_magnitude.mean()),float(r.ratio_of_mean_magnitudes)))
d=pd.DataFrame(rows,columns=["model","task","n","median_ratio_recomputed","median_ratio_stored","ratio_of_means_recomputed","ratio_of_means_stored"])
print(d.to_string(index=False,float_format=lambda x:f"{x:.5f}"))
print("n の範囲",d.n.min(),d.n.max())
print("中央値の比 再計算:",round(d.median_ratio_recomputed.min(),5),round(d.median_ratio_recomputed.max(),5),
      "保存値との最大差",float((d.median_ratio_recomputed-d.median_ratio_stored).abs().max()))
print("平均の比 再計算:",round(d.ratio_of_means_recomputed.min(),5),round(d.ratio_of_means_recomputed.max(),5),
      "保存値との最大差",float((d.ratio_of_means_recomputed-d.ratio_of_means_stored).abs().max()))
mx=d.median_ratio_recomputed.max(); mn=d.median_ratio_recomputed.min()
print(f"3桁: 四捨五入 {round(mn,3)}–{round(mx,3)} / 下限切り捨て・上限切り上げ(外側丸め) {np.floor(mn*1000)/1000}–{np.ceil(mx*1000)/1000}")
