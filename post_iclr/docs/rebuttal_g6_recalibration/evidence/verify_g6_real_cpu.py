"""G6 の実モデル CPU 検証(bf16、CPU。GPU は使わない。リポジトリのコードは変更しない)。

先頭の Discovery の 1 ペアで、12 構成の (A) スパン境界(Neutral と Clinical で長さ一致、トークンの内容)、
(B) 恒等置換と clean の差(P-0b。pre_A はテンプレート行、他は全候補)、(C) pad_to=320 の余裕、
(D) 単一トークンの部位の経路が、既存の単一部位の経路とビット一致することを確認する。
使い方: HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES= python -u verify_g6_real_cpu.py
"""

import os
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_config as cfgmod
import u0_model as um

import g5_e4_redesign as g5
import g6_sensitivity as g6

cfg = cfgmod.load_config("configs/rebuttal_g6.yaml")[0]
spec = cfg["spec"]
pairs = g5.load_v1_pairs({"data": spec["data"]})
disc = pairs[pairs["eval_split"] == "discovery"].reset_index(drop=True)
row = disc.iloc[:1]
print("pair:", row["pair_id"].iloc[0], flush=True)
bundle = um.load_pinned_model(
    "Qwen/Qwen2.5-1.5B-Instruct", "cpu", models_config=spec["model"]["models_config"]
)
bundle.model.to(torch.bfloat16)
eng = um.HFEngine(
    bundle, layer=20, space="va81", batch_size=81, numerics=um.Numerics.from_spec(spec)
)
configs = g6.build_configs(spec)
print("n_layers:", eng.n_layers, flush=True)
t0 = time.time()
items = [(row["text_neu"].iloc[0], "self"), (row["text_aff"].iloc[0], "self")]
print("(C) validate_numerics:", eng.validate_numerics(items), flush=True)
inputs, positions = g6.collect_pair_inputs(eng, row, configs, eng.n_layers, 8)
print(f"capture 完了 {time.time() - t0:.0f}s", flush=True)
tok = bundle.tokenizer
for pos in positions:
    e = inputs[0][pos]
    ids_n = e["p_neu"].enc["input_ids"][0].tolist()
    ids_a = e["p_aff"].enc["input_ids"][0].tolist()
    print(
        f"(A) {pos}: Neutral の位置 {e['positions_neu']} / Clinical の位置 {e['positions_aff']} "
        f"→ 長さ {len(e['positions_neu'])} = {len(e['positions_aff'])}",
        flush=True,
    )
    print("    Neutral のトークン:", [tok.decode([ids_n[i]]) for i in e["positions_neu"]], flush=True)
    print("    Clinical のトークン:", [tok.decode([ids_a[i]]) for i in e["positions_aff"]], flush=True)
# (B) 恒等性: clean を位置ごとに 1 回、構成ごとに恒等置換 1 回
clean = {"neu": {}}
for pos in positions:
    e = inputs[0][pos]
    clean["neu"][pos] = eng.expected_site(e["p_neu"], layers=[0], positions=e["positions_neu"][-1:])
chk = g6.identity_precheck(eng, inputs, configs, [clean], 0.0)
print("(B) 全 12 構成の恒等差(判定の基準):", chk["by_config"], flush=True)
print("(B) within_tolerance:", chk["within_tolerance"], "max:", chk["max_gated_abs_diff"], flush=True)
print("(B) 全候補での恒等性:", chk["all_candidates_identity_passed"], flush=True)
print("    capture の行間の差:", eng.numerics_stats, flush=True)
# (D) 単一トークンの部位の経路 = 既存の単一部位の経路
e = inputs[0]["prompt_end"]
donor = e["h_aff"][[20], -1:, :]
old = eng.expected(e["p_neu"], layer=20, patch=e["h_aff"][20, -1])
new = eng.expected_site(e["p_neu"], layers=[20], positions=e["positions_neu"][-1:], patch=donor)
print("(D) 単一トークン: 既存の経路との log-lik 最大差:", float(np.abs(old.log_lik - new.log_lik).max()), flush=True)
# 複数層・スパンの置換は、clean から動く(置換が効いていること)
m = eng.expected_site(
    e["p_neu"],
    layers=[18, 19, 20, 21, 22],
    positions=e["positions_neu"],
    patch=e["h_aff"][[18, 19, 20, 21, 22]][:, -8:, :],
)
print("(E) window-window prompt_end の matched 変位 (ΔV, ΔA):", m.ev - clean["neu"]["prompt_end"].ev, m.ea - clean["neu"]["prompt_end"].ea, flush=True)
print(f"総時間 {time.time() - t0:.0f}s", flush=True)
