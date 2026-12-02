"""V3 の保存済み JSON（v3/results/raw）の整合を、配列から再計算して確認する（2026-11-15、読み取りのみ、GPU 不使用）。
(1) 図 4 の因果変位マップ C_V・C_A のピーク（層・段階・値）を、マップ配列から再計算する。
(2) H1: 保存された層別プロファイルから、デコードピーク深さ d_peak_D を再計算する（Llama / Gemma / OLMo）。
(3) 0.0055: v3_path_mediation_qwen.json の c_joint_profile の最大。
生ログ（標本ごとの出力）は保存されていないため、これは『保存済みの配列からの再計算』（水準 B）である。"""
import json, numpy as np
d=json.load(open("v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json"))
print("maps のキー", list(d["maps"].keys())); print("stages", d["semantic_stages"]); L=d["num_layers"]
for k,v in d["maps"].items():
    a=np.array(v if not isinstance(v,dict) else v.get("values",v.get("map")),dtype=float) if not isinstance(v,dict) or "values" in v or "map" in v else None
    if a is None: print(k,"形式",type(v).__name__,list(v.keys())[:6]); continue
    i=np.unravel_index(np.nanargmax(a),a.shape); print(k,"shape",a.shape,"max",round(float(a[i]),5),"層",i[0],"相対深度",round(i[0]/(L-1),3),"段階",d["semantic_stages"][i[1]])
p=json.load(open("v3/results/raw/v3_path_mediation_qwen.json"))["discovery"]["c_joint_profile"]
print("c_joint_profile 最大",round(max(p),6),"層",int(np.argmax(p)),"(0.0055 の根拠)")
for fam in ("llama","gemma","olmo"):
    c=json.load(open(f"v3/results/raw/v3_confirmatory_{fam}.json")); 
    for ax in ("valence","arousal"):
        h=c["h1_dissociation"][ax]; prof=h["d_profile_full_n"]; n=len(prof)
        print(fam,ax,"層数",n,"デコード側プロファイルの argmax 深さ",round(int(np.argmax(prof))/(n-1),4),"保存 d_peak_D",round(h["d_peak_D"],4))
