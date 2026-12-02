"""偏相関の 95% 信頼区間（ペア単位ブートストラップのパーセンタイル）を、生出力 CSV から独立に近似再計算する
（2026-11-15、numpy のみ、GPU 不使用）。乱数のため保存値とは一致せず、『下限が 0 を超える』かどうかと概略の一致を見る。"""
import numpy as np, pandas as pd
R="results/rebuttal/r2_behavioral_coupling/20261112T083127Z_bb1560c_b9bc01dc_96110ab5/r2_long.csv"
st=pd.read_csv(R); M=["qwen_base","qwen_instruct","llama_base","llama_instruct","gemma_base","gemma_instruct","olmo_base","olmo_instruct"]
def corr(a,b): return float(np.corrcoef(a,b)[0,1])
def resid(y,X):
    X=np.column_stack([np.ones(len(y)),X]); b,*_=np.linalg.lstsq(X,y,rcond=None); return y-X@b
def dum(v):
    u=sorted(set(v)); return np.column_stack([(np.array(v)==k).astype(float) for k in u[1:]])
rng=np.random.default_rng(7); NB=1000; out=[]
for m in M:
    df=pd.read_csv(f"behavioral/results/raw/aipsy_4split/behavioral_aipsy_{m}_4split.csv")
    c=df[df.split=="clinical"].set_index("pair_id"); n=df[df.split=="neutral"].set_index("pair_id")
    ids=sorted(set(c.index)&set(n.index)); c=c.loc[ids]; n=n.loc[ids]; N=len(ids)
    emo=c.target_emotion.astype(str).values; cell=(c.target_emotion.astype(str)+"|"+c.domain.astype(str)).values
    for ax,d in (("V","v"),("A","a")):
        dr=(c[f"r_e{d}"]-n[f"r_e{d}"]).to_numpy(float); ds=(c[f"s_e{d}"]-n[f"s_e{d}"]).to_numpy(float)
        for name,lab in (("partial_emotion",emo),("partial_emotion_x_domain_cells",cell)):
            vals=[]
            for _ in range(NB):
                i=rng.integers(0,N,N); l=lab[i]
                if len(set(l))<2: continue
                X=dum(l); vals.append(corr(resid(dr[i],X),resid(ds[i],X)))
            lo,hi=np.percentile(vals,[2.5,97.5])
            s=st[(st.model==m)&(st.axis==ax)&(st.analysis==name)].iloc[0]
            out.append((name,m,ax,lo,hi,s.ci_low,s.ci_high))
d=pd.DataFrame(out,columns=["analysis","model","axis","lo","hi","stored_lo","stored_hi"])
for a,g in d.groupby("analysis"):
    print(a,"再計算の下限の最小",round(g.lo.min(),3),"／保存の下限の最小",round(g.stored_lo.min(),3),"／全 16 条件で下限>0:",bool((g.lo>0).all()),
          "／下限の最大差",round((g.lo-g.stored_lo).abs().max(),3),"／上限の最大差",round((g.hi-g.stored_hi).abs().max(),3))
