"""行動 Stage の統制解析（偏相関・入れ替え対照）を、生出力 CSV（behavioral/results/raw/aipsy_4split）から独立に再計算する
（2026-11-15、読み取りのみ、GPU 不使用）。r2_behavioral_coupling.py / reanalysis.py のコードは使わず、numpy で実装した。
比較対象: results/rebuttal/r2_behavioral_coupling/<run>/r2_long.csv（r2 の集計）。
入れ替え対照は乱数なので、点推定は一致せず近似になる（n_shuffle=20000、固定 seed）。"""
import numpy as np, pandas as pd
R="results/rebuttal/r2_behavioral_coupling/20261112T083127Z_bb1560c_b9bc01dc_96110ab5/r2_long.csv"
st=pd.read_csv(R); MODELS=["qwen_base","qwen_instruct","llama_base","llama_instruct","gemma_base","gemma_instruct","olmo_base","olmo_instruct"]
AX={"V":"v","A":"a","D":"d"}
def corr(a,b): return float(np.corrcoef(a,b)[0,1])
def resid(y,X):
    X=np.column_stack([np.ones(len(y)),X]) if X is not None and X.size else np.ones((len(y),1))
    b,*_=np.linalg.lstsq(X,y,rcond=None); return y-X@b
def dummies(v):
    u=sorted(set(v)); return np.column_stack([(np.array(v)==k).astype(float) for k in u[1:]])
rng=np.random.default_rng(20261115)
maxd={}; rows=[]; sh=[]
for m in MODELS:
    df=pd.read_csv(f"behavioral/results/raw/aipsy_4split/behavioral_aipsy_{m}_4split.csv")
    c=df[df.split=="clinical"].set_index("pair_id"); n=df[df.split=="neutral"].set_index("pair_id")
    ids=sorted(set(c.index)&set(n.index)); c=c.loc[ids]; n=n.loc[ids]
    emo=c.target_emotion.astype(str).values; cell=(c.target_emotion.astype(str)+"|"+c.domain.astype(str)).values; dl=c.domain_label.astype(str).values
    for ax,d in AX.items():
        dr=(c[f"r_e{d}"]-n[f"r_e{d}"]).to_numpy(float); ds=(c[f"s_e{d}"]-n[f"s_e{d}"]).to_numpy(float); dw=(c[f"w_e{d}"]-n[f"w_e{d}"]).to_numpy(float)
        E=dummies(emo); C=dummies(cell); ED=np.column_stack([E,dummies(dl)])
        mine={"delta_coupling":corr(dr,ds),
              "partial_emotion":corr(resid(dr,E),resid(ds,E)),
              "partial_emotion_x_domain_cells":corr(resid(dr,C),resid(ds,C)),
              "partial_emotion_plus_domain_label":corr(resid(dr,ED),resid(ds,ED)),
              "partial_dW":corr(resid(dr,dw[:,None]),resid(ds,dw[:,None])),
              "partial_dW_plus_emotion":corr(resid(dr,np.column_stack([dw,E])),resid(ds,np.column_stack([dw,E])))}
        # 入れ替え対照: Reader と Self に同じ置換を使い、Neutral の相手を無作為に入れ替える
        cr,nr,cs,ns=c[f"r_e{d}"].to_numpy(float),n[f"r_e{d}"].to_numpy(float),c[f"s_e{d}"].to_numpy(float),n[f"s_e{d}"].to_numpy(float)
        rs=np.empty(20000)
        for k in range(20000):
            p=rng.permutation(len(ids)); rs[k]=corr(cr-nr[p],cs-ns[p])
        mine["shuffle_null_mean"]=float(rs.mean())
        mine["matched_minus_shuffle_null_mean"]=mine["delta_coupling"]-mine["shuffle_null_mean"]
        for a,v in mine.items():
            s=st[(st.model==m)&(st.axis==ax)&(st.analysis==a)]
            assert len(s)==1,(m,ax,a)
            e=float(s.estimate.iloc[0]); rows.append((m,ax,a,v,e,abs(v-e)))
d=pd.DataFrame(rows,columns=["model","axis","analysis","recomputed","stored","absdiff"])
print(d.groupby("analysis").absdiff.agg(["max","mean"]).to_string(float_format=lambda x:f"{x:.2e}"))
v=d[(d.analysis=="matched_minus_shuffle_null_mean")&(d.axis.isin(["V","A"]))]
print("入れ替え対照 V・A 16 条件: 差(対応あり−入れ替え後平均) 再計算の範囲",round(v.recomputed.min(),3),round(v.recomputed.max(),3),"／保存",round(v.stored.min(),3),round(v.stored.max(),3),
      "／差>0 の条件数 再計算",int((v.recomputed>0).sum()),"保存",int((v.stored>0).sum()))
s=d[(d.analysis=="shuffle_null_mean")&(d.axis.isin(["V","A"]))]
print("入れ替え後の相関(平均) V・A: 再計算",round(s.recomputed.min(),3),round(s.recomputed.max(),3),"／保存",round(s.stored.min(),3),round(s.stored.max(),3))
for a in ("partial_emotion","partial_emotion_x_domain_cells","partial_dW"):
    q=d[(d.analysis==a)&(d.axis.isin(["V","A"]))]
    print(a,"V・A 16 条件 再計算",round(q.recomputed.min(),3),round(q.recomputed.max(),3),"／保存",round(q.stored.min(),3),round(q.stored.max(),3))
