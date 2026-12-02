"""G5 の数値規約(batch_aligned、vad729、pad_to=320)の CPU 検証(実モデル、bf16、CPU。GPU は使わない)。

リポジトリのコードは変更しない(読み取りと計算のみ)。1 ペア(V1 の Confirmation の先頭)で確認する。
 (A) pad_to=320 が、このペアの self・reader × vad729 に足りる
 (B) 整合パス(pad_to=None)が、従来の尤度計算と(置換なし・置換で)厳密に一致する(log-lik のビット一致)
 (C) 恒等置換 = clean: batch_aligned は 0(self・reader)。legacy_single は非 0
使い方: HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES= python -u verify_g5_numerics_real_cpu.py
"""

import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_config as cfgmod
import u0_model as um

import g5_e4_redesign as g5

cfg = cfgmod.load_config("configs/rebuttal_g5.yaml")[0]
spec = cfg["spec"]
numerics = um.Numerics.from_spec(spec)
pairs = g5.load_v1_pairs(spec)
conf = pairs[pairs["eval_split"] == "confirmation"].reset_index(drop=True)
row = conf.iloc[:1]
print("numerics:", numerics, "| pair:", row["pair_id"].iloc[0], flush=True)

rt = {"device": "cpu", "batch_size": 81}
bundle = um.load_pinned_model(
    "Qwen/Qwen2.5-1.5B-Instruct", "cpu", models_config=spec["model"]["models_config"]
)
bundle.model.to(torch.bfloat16)
layer = int(spec["site"]["layer"])
legacy = um.HFEngine(bundle, layer=layer, space="vad729", batch_size=81)
aligned = um.HFEngine(bundle, layer=layer, space="vad729", batch_size=81, numerics=numerics)

# (A)
r = row.iloc[0]
items = [
    (r["text_neu"], "self"),
    (r["text_aff"], "self"),
    (r["text_neu"], "reader"),
    (r["text_aff"], "reader"),
]
print("(A) validate_numerics:", aligned.validate_numerics(items), flush=True)

# (B) 整合パス(pad_to=None)と従来の経路の log-lik
prep = legacy.prepare(r["text_neu"], "self")
h = legacy.capture(prep, layer=layer)
worst = 0.0
for name, kw in (("clean", {}), ("patch", {"patch": h + 0.5})):
    ref = legacy.expected(prep, layer=layer, **kw)
    ll, _ = legacy._run_aligned(prep, legacy.candidates, layer, kw.get("patch"), None, None)
    d = float(np.abs(ref.log_lik - ll).max())
    worst = max(worst, d)
    print(f"(B) {name}: 従来の経路との log-lik 最大差 {d:.3e}", flush=True)
print("(B) 最大差:", worst, flush=True)

# (C) 恒等置換
for tag, eng in (("aligned", aligned), ("legacy", legacy)):
    rep = g5.identity_precheck(eng, row, layer, 0.0)
    print(
        f"(C) {tag}: 恒等置換・再計算の最大差 {rep['max_abs_diff']:.3e} "
        f"(self {rep['identity_max_abs_diff_by_task']['self']:.3e}、"
        f"reader {rep['identity_max_abs_diff_by_task']['reader']:.3e}) "
        f"許容 0.0 を満たす: {rep['within_tolerance']}",
        flush=True,
    )
print("capture の行間の差:", aligned.numerics_stats, flush=True)
