"""『各モデル・候補空間内で、全候補のトークン長 m が等しい』を、実際のプロンプト構成関数と全刺激で確認する
（2026-11-15、トークナイザのみ。モデルの推論・GPU は使わない。ローカルにキャッシュされた 8 モデルのトークナイザを使用）。
各（モデル × プロンプト族 × 課題 × 刺激）について、候補空間の全候補（81 または 729）の c_len = len(enc(prompt+cand)) − len(enc(prompt_trim)) を計算する
（likelihood.py の canonicalize_prompt_candidate_boundary と prepare_joint_sequence_with_boundary と同じ定義。strict prefix を検査）。
プロンプト族: 行動 EmoBank（run_behavioral_emobank.format_3way_prompt、VAD729、1000 刺激）、行動 AIPsy（run_behavioral_aipsy.construct_prompt、VAD729、480 刺激）、
build_prompt の VA81（V2/V3 型。plain と chat、Reader/Self、EmoBank 1000 と AIPsy 480）、build_*_prompt_vad の VAD729（plain と chat、AIPsy 480 と EmoBank 1000）。
V1 の個別スクリプトのプロンプトは対象外（別のプロンプト構成のため未確認）。"""
import os, sys, json, importlib.util, collections
os.environ["HF_HUB_OFFLINE"]="1"; os.environ["TRANSFORMERS_OFFLINE"]="1"
sys.path.insert(0,"src")
import pandas as pd
from multiprocessing import Pool
MODELS=[("qwen_base","Qwen/Qwen2.5-1.5B",False),("qwen_instruct","Qwen/Qwen2.5-1.5B-Instruct",True),("llama_base","meta-llama/Llama-3.2-1B",False),("llama_instruct","meta-llama/Llama-3.2-1B-Instruct",True),
        ("gemma_base","google/gemma-3-1b-pt",False),("gemma_instruct","google/gemma-3-1b-it",True),("olmo_base","allenai/OLMo-2-0425-1B",False),("olmo_instruct","allenai/OLMo-2-0425-1B-Instruct",True)]
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def lens_for(tok,prompt,cands):
    p_trim=prompt.rstrip(" ")
    suffix=prompt[len(p_trim):]
    pids=tok(p_trim,add_special_tokens=False)["input_ids"]
    fulls=tok([prompt+c for c in cands],add_special_tokens=False)["input_ids"]
    n=len(pids); bad=0; L=set()
    for f in fulls:
        if f[:n]!=pids: bad+=1
        L.add(len(f)-n)
    return L,bad
def work(args):
    key,mid,is_inst=args
    from transformers import AutoTokenizer
    from affective_empathy_eval.likelihood import build_va_candidates, build_vad_candidates
    from affective_empathy_eval.prompts import build_prompt, TaskType, build_reader_prompt_vad, build_self_prompt_vad
    tok=AutoTokenizer.from_pretrained(mid,local_files_only=True)
    va=[c["json_str"] for c in build_va_candidates()]; vad=[c["json_str"] for c in build_vad_candidates()]
    eb=pd.read_csv("v1/data/processed/stimuli_vad_3way_test1k.csv")["text"].tolist()
    ai=pd.read_csv("v1/data/processed/aipsy_4split_all.csv")["text"].tolist()
    emo=load("behavioral/primary/run_behavioral_emobank.py","rb_emo"); aip=load("behavioral/primary/run_behavioral_aipsy.py","rb_aip")
    res=collections.defaultdict(lambda: dict(n=0,bad=0,nonuniform=0,lengths=set()))
    def rec(fam,prompts,cands):
        for p in prompts:
            L,b=lens_for(tok,p,cands); r=res[fam]; r["n"]+=1; r["bad"]+=b; r["nonuniform"]+=(len(L)!=1); r["lengths"]|=L
    for t in ("writer","reader","self"):
        rec(f"行動EmoBank/{t}/VAD729",[emo.format_3way_prompt(tok,x,task_type=t,is_instruct=is_inst) for x in eb],vad)
        rec(f"行動AIPsy/{t}/VAD729",[aip.construct_prompt(tok,x,t,is_instruct=is_inst) for x in ai],vad)
    fmts=["plain"]+(["chat"] if is_inst else [])
    for f in fmts:
        for tt,name in ((TaskType.READER,"reader"),(TaskType.SELF,"self")):
            rec(f"build_prompt/{f}/{name}/VA81/EmoBank",[build_prompt(x,task=tt,format_type=f,tokenizer=tok) for x in eb],va)
            rec(f"build_prompt/{f}/{name}/VA81/AIPsy",[build_prompt(x,task=tt,format_type=f,tokenizer=tok) for x in ai],va)
        rec(f"build_*_prompt_vad/{f}/reader/VAD729/AIPsy",[build_reader_prompt_vad(x,format_type=f,tokenizer=tok) for x in ai],vad)
        rec(f"build_*_prompt_vad/{f}/self/VAD729/AIPsy",[build_self_prompt_vad(x,format_type=f,tokenizer=tok) for x in ai],vad)
        rec(f"build_*_prompt_vad/{f}/reader/VAD729/EmoBank",[build_reader_prompt_vad(x,format_type=f,tokenizer=tok) for x in eb],vad)
        rec(f"build_*_prompt_vad/{f}/self/VAD729/EmoBank",[build_self_prompt_vad(x,format_type=f,tokenizer=tok) for x in eb],vad)
    return key,{k:dict(n=v["n"],bad=v["bad"],nonuniform=v["nonuniform"],lengths=sorted(v["lengths"])) for k,v in res.items()}
if __name__=="__main__":
    with Pool(8) as p: out=dict(p.map(work,MODELS))
    json.dump(out,open("docs/jp_paper_revision/numeric_verification/verify_candidate_lengths_result.json","w"),ensure_ascii=False,indent=1)
    tot=0;nb=0;nn=0
    for m,fams in out.items():
        for f,v in fams.items(): tot+=v["n"]; nb+=v["bad"]; nn+=v["nonuniform"]
    print("確認したプロンプト数",tot,"/ strict prefix 違反の（プロンプト×候補）数",nb,"/ 候補長が一様でないプロンプト数",nn)
    for m,fams in out.items():
        ls={}
        for f,v in fams.items():
            sp="VAD729" if "VAD729" in f else "VA81"; ls.setdefault(sp,set()).update(v["lengths"])
        print(m,{k:sorted(v) for k,v in ls.items()})
