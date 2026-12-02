"""図1/表の Δ結合 r を、行動 Stage の保存済み生出力CSV(behavioral/results/raw)から numpy で独立に再計算する
(2026-11-15、読み取り専用)。r7_figures.py の pearson ヘルパーを使わず、fig1_values.csv と突き合わせる。
モデル推論の再実行ではない(生出力 CSV が一次データ)。"""
import numpy as np, pandas as pd
F="results/rebuttal/r7_figures/20261112T082528Z_bb1560c_b9bc01dc_7db77b3b/fig1_values.csv"
ref=pd.read_csv(F); mx=0.0
for _,r in ref.iterrows():
    df=pd.read_csv(f"behavioral/results/raw/aipsy_4split/behavioral_aipsy_{r.model}_4split.csv")
    k="ev" if r.axis=="valence" else "ea"
    c=df[df.split=="clinical"].set_index("pair_id"); n=df[df.split=="neutral"].set_index("pair_id")
    ids=sorted(set(c.index)&set(n.index))
    dr=(c.loc[ids,f"r_{k}"]-n.loc[ids,f"r_{k}"]).to_numpy(float); ds=(c.loc[ids,f"s_{k}"]-n.loc[ids,f"s_{k}"]).to_numpy(float)
    rr=np.corrcoef(dr,ds)[0,1]; mx=max(mx,abs(rr-r.r_delta)); assert len(ids)==r.n
    print(f"{r.model:16s}{r.axis:8s}n={len(ids)} r={rr:.4f} 図={r.r_delta:.4f}")
print("最大差",mx)
