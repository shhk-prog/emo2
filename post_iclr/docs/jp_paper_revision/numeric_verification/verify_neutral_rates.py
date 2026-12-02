"""EmoBank の Self 評定が (5,5,5) に集中する割合（原稿: Qwen Instruct 41.4%、OLMo Instruct 76.9%、Base 約 0〜1.5%、Llama・Gemma Instruct 0%）を、
生出力 CSV（behavioral/results/raw/emobank_3way）から独立に再計算する（2026-11-15、numpy/pandas のみ）。
定義は summarize_behavioral_emobank.py と同じ: 最頻値（g 列）が V・A・D すべて 5 の行の割合。"""
import pandas as pd
M=["qwen_base","qwen_instruct","llama_base","llama_instruct","gemma_base","gemma_instruct","olmo_base","olmo_instruct"]
for m in M:
    df=pd.read_csv(f"behavioral/results/raw/emobank_3way/behavioral_emobank_{m}_3way_vad.csv")
    out=[]
    for t in "wrs":
        mode555=((df[f"{t}_gv"]==5)&(df[f"{t}_ga"]==5)&(df[f"{t}_gd"]==5)).mean()*100
        out.append(f"{t}: 最頻値(5,5,5)={mode555:5.1f}%  P(5,5,5)平均={df[f'{t}_p555'].mean()*100:5.2f}%")
    print(f"{m:16s} n={len(df)}  "+"  |  ".join(out))

# ---- AIPsy 4-split（rebuttal_draft.md §5・§7 の ncUV W3 草案: OLMo Instruct 26.9–42.1%、30.2%）----
print("\n[AIPsy 4-split、最頻値(5,5,5)の割合（全 480 刺激）]")
for m in ("olmo_instruct","qwen_instruct"):
    d=pd.read_csv(f"behavioral/results/raw/aipsy_4split/behavioral_aipsy_{m}_4split.csv")
    print(m,{t:round(((d[f"{t}_gv"]==5)&(d[f"{t}_ga"]==5)&(d[f"{t}_gd"]==5)).mean()*100,1) for t in "wrs"},"(w=Writer, r=Reader, s=Self)")
