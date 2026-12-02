"""G7(行ごとの射影除去)の実モデル CPU 検証(bf16、CPU。GPU は使わない)。

Discovery の先頭 5 ペアだけを使う(先頭 4 ペア = fit、5 つ目 = eval。Confirmation は使わない)。
リポジトリのコードは変更しない。確認する項目(効果量は表示しない。構成・基準の選択に使わない):
 (1) pre_A の 4 構成: λ=0 の除去が全 81 候補で clean とビット一致
 (2) λ=1 の行ごとの除去(フック内で float32 計算)が、同じ Q・μ から numpy(float32)で計算した
     行ごとの置換(capture_site_rows → patch)と一致するか(最大差を記録)
 (3) λ=1 の除去が出力を動かす(非退化)こと
 (4) 部分空間の階数、ランダム対照の次元の一致
"""

import os
import sys
import time

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_config as cfgmod
import u0_model as um

import g5_e4_redesign as g5
import g7_necessity as g7

assert not torch.cuda.is_available(), "GPU が見えている。CPU 検証なので中止する"
cfg = cfgmod.load_config("configs/rebuttal_g7.yaml")[0]
spec = cfg["spec"]
print("spec_sha256:", cfgmod.spec_sha256(cfg), flush=True)
pairs = g5.load_v1_pairs({"data": spec["data"]})
rows = pairs[pairs["eval_split"] == "discovery"].reset_index(drop=True).iloc[:5]
assert (rows["eval_split"] == "discovery").all()
bundle = um.load_pinned_model(
    "Qwen/Qwen2.5-1.5B-Instruct", "cpu", models_config=spec["model"]["models_config"]
)
bundle.model.to(torch.bfloat16)
eng = g7.AblationHFEngine(
    bundle, layer=20, space="va81", batch_size=81, numerics=um.Numerics.from_spec(spec)
)
t0 = time.time()
configs = g7.build_configs(spec)
inputs = g7.collect_inputs(eng, rows, configs, int(spec["sites"]["span_len"]))
print(f"入力の収集 {time.time() - t0:.0f}s", flush=True)
fit_inputs, eval_input = inputs[:4], inputs[4]
sub = g7.fit_subspaces(fit_inputs, spec)
print("(4) 階数:", {li: v["rank"] for li, v in sub["diag"].items()}, flush=True)
print(
    "(4) ランダム対照の次元一致:",
    all(r[li].shape == sub["Q"][li].shape for r in sub["rand"] for li in sub["Q"]),
    flush=True,
)
d = eval_input
clean = np.asarray(d["clean_aff"].log_lik)
for cfg_ in configs:
    layers = cfg_["layers"]
    pos = g7._positions(cfg_, d)
    q = {li: sub["Q"][li] for li in layers}
    mu = {li: sub["mu"][li] for li in layers}
    e0 = eng.expected_ablate(
        d["p_aff"], layers=layers, positions=pos, ablate={"Q": q, "mu": mu, "rate": 0.0}
    )
    ident = float(np.abs(np.asarray(e0.log_lik) - clean).max())
    e1 = eng.expected_ablate(
        d["p_aff"], layers=layers, positions=pos, ablate={"Q": q, "mu": mu, "rate": 1.0}
    )
    moved = float(np.abs(np.asarray(e1.log_lik) - clean).max())
    rows_ = eng.capture_site_rows(d["p_aff"], layers, pos)  # (81, L, T, D) float32
    new = rows_.astype(np.float32).copy()
    for i, li in enumerate(layers):
        h = rows_[:, i].astype(np.float32)
        new[:, i] = h - ((h - mu[li]) @ q[li]) @ q[li].T
    ep = eng.expected_site(d["p_aff"], layers=layers, positions=pos, patch=new)
    eq = float(np.abs(np.asarray(e1.log_lik) - np.asarray(ep.log_lik)).max())
    print(
        f"{cfg_['config_id']}: (1) λ=0 の全候補 log-lik 最大差 {ident:.3e}"
        f" | (2) フック除去と numpy 置換の最大差 {eq:.3e}"
        f" | (3) λ=1 で clean から動いた最大 log-lik {moved:.3e}",
        flush=True,
    )
    print(f"    経過 {time.time() - t0:.0f}s", flush=True)
print("capture の行間の差:", eng.numerics_stats, flush=True)
print(f"総時間 {time.time() - t0:.0f}s", flush=True)
