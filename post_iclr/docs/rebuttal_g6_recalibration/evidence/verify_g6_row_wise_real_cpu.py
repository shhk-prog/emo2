"""案 A(pre_A の row-wise 置換)の実モデル CPU 検証(bf16、CPU。GPU は使わない)。

Discovery の先頭 2 ペア(recipient=1 つ目、donor=2 つ目)で次を確認する。リポジトリのコードは変更しない。
 (1) pre_A の 4 構成: 自己置換が全 81 候補で clean とビット一致(row-wise)
 (2) prompt_end・pre_V: row-wise の置換が、従来のテンプレート行の置換と(単一トークン・窓×スパンで)ビット一致
 (3) pre_A: row-wise の置換は、テンプレート行を複製する旧方式と結果が異なる(推定対象が違うこと)
効果量の評価ではない(構成の選択に使わない)。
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
print("spec_sha256:", cfgmod.spec_sha256(cfg), "pre_A_state:", spec["sites"]["pre_A_state"], flush=True)
pairs = g5.load_v1_pairs({"data": spec["data"]})
rows = pairs[pairs["eval_split"] == "discovery"].reset_index(drop=True).iloc[:2]
bundle = um.load_pinned_model(
    "Qwen/Qwen2.5-1.5B-Instruct", "cpu", models_config=spec["model"]["models_config"]
)
bundle.model.to(torch.bfloat16)
eng = um.HFEngine(bundle, layer=20, space="va81", batch_size=81, numerics=um.Numerics.from_spec(spec))
t0 = time.time()
r_neu, d_neu = rows["text_neu"].iloc[0], rows["text_neu"].iloc[1]
d_aff = rows["text_aff"].iloc[1]
LAYERS = [18, 19, 20, 21, 22]

# (1) pre_A の 4 構成の自己置換(全候補)
configs = [c for c in g6.build_configs(spec) if c["position"] == "pre_A"]
inputs, _ = g6.collect_pair_inputs(eng, rows.iloc[:1], configs, eng.n_layers, 8, pre_a_state="row_wise")
pi = inputs[0]
e = pi["pre_A"]
clean = {"pre_A": eng.expected_site(e["p_neu"], layers=[0], positions=e["positions_neu"][-1:])}
chk = g6.identity_precheck(eng, inputs, configs, [{"neu": clean}], 0.0)
print("(1) pre_A の 4 構成の恒等差(全候補):", chk["by_config"], flush=True)
print("(1) 全候補の恒等性:", chk["all_candidates_identity_passed"], "basis:", {x["basis"] for x in chk["checks"]}, flush=True)
print(f"    経過 {time.time() - t0:.0f}s", flush=True)

# (2) prompt_end・pre_V: row-wise = テンプレート行の置換
for stage in ("prompt_end", "pre_V"):
    rec_p = eng.prepare(r_neu, "self", stage)
    don_p = eng.prepare(d_aff, "self", stage)
    for name, layers, span in (("single-token", [20], 1), ("window-window", LAYERS, 8)):
        pos_r = eng.site_positions(rec_p, span)
        pos_d = eng.site_positions(don_p, span)
        tmpl = eng.expected_site(rec_p, layers=layers, positions=pos_r, patch=eng.capture_site(don_p, layers, pos_d))
        rw = eng.expected_site(rec_p, layers=layers, positions=pos_r, patch=eng.capture_site_rows(don_p, layers, pos_d))
        print(f"(2) {stage} {name}: テンプレート行の置換との log-lik 最大差 {float(np.abs(tmpl.log_lik - rw.log_lik).max()):.3e}", flush=True)
    print(f"    経過 {time.time() - t0:.0f}s", flush=True)

# (3) pre_A: row-wise と、テンプレート行の複製(旧方式)の違い
rec_p = eng.prepare(r_neu, "self", "pre_A")
don_p = eng.prepare(d_aff, "self", "pre_A")
pos_r, pos_d = eng.site_positions(rec_p, 1), eng.site_positions(don_p, 1)
base = eng.expected_site(rec_p, layers=[20], positions=pos_r)
old = eng.expected_site(rec_p, layers=[20], positions=pos_r, patch=eng.capture_site(don_p, [20], pos_d))
new = eng.expected_site(rec_p, layers=[20], positions=pos_r, patch=eng.capture_site_rows(don_p, [20], pos_d))
print("(3) pre_A single-token matched 変位(ΔV, ΔA): 旧(テンプレート複製)",
      (old.ev - base.ev, old.ea - base.ea), " 新(row-wise)", (new.ev - base.ev, new.ea - base.ea), flush=True)
print("    旧と新の log-lik 最大差:", float(np.abs(old.log_lik - new.log_lik).max()), flush=True)
print("    capture の行間の差:", eng.numerics_stats, flush=True)
print(f"総時間 {time.time() - t0:.0f}s", flush=True)
