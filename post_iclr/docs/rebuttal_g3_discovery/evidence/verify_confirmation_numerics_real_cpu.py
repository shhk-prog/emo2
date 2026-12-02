"""G3 Confirmation の数値規約(batch_aligned)の CPU 検証(実モデル Qwen2.5-1.5B-Instruct、bf16、CPU)。

GPU は使わない。リポジトリのコードは変更しない(読み取りと計算のみ)。確認項目:
 (A) pad_to=320 が、Confirmation の全 96 ペア × self・topic で足りる(tokenizer のみ。全 192 ペアも)
 (B) 生成段階(pre_V、pre_A)の整合パス(pad_to=None)が、従来の generation_patch の経路と
     (置換なし・置換・注入で)厳密に一致する(log-lik のビット一致)
 (C) 自己活性の置換 = clean: batch_aligned は 3 位置で 0(prompt_end・pre_V は全 81 候補、pre_A は
     テンプレートの行)。legacy_single は非 0(GPU で観測した現象と同じ種類)
 (D) pre_A の全候補の差(設計の性質)と、capture の行間の差
 (E) pre_A のバッチ内 capture が、従来のテンプレートの単独 capture と同じ量であること(数値誤差の範囲)
使い方: HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES= python -u verify_confirmation_numerics_real_cpu.py [N_PAIRS]
"""

import json
import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_model as um
import yaml
from affective_empathy_eval.data import load_v3_matched_pair_table
from affective_empathy_eval.models.registry import get_registry

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
cfg = yaml.safe_load(open("configs/rebuttal_g3.yaml"))
spec = cfg["spec"]
numerics = um.Numerics.from_spec(spec)
reg = get_registry(spec["model"]["models_config"], spec["model"]["model_set"])
mid = reg.get_family(spec["model"]["family"]).get_model_spec(spec["model"]["variant"]).model_id
df = load_v3_matched_pair_table(spec["data"]["dataset_path"])
R = "results/rebuttal/g3_independent_gate/g3_disc_prod_001/"
sel = json.load(open(R + "selected_config.json"))["sites"]
split = json.load(open(R + "split.json"))
conf_ids = split["confirmation_pair_ids"]
layers = {"prompt_end": sel["prompt_end:V"]["layer"], "pre_V": sel["pre_V:V"]["layer"], "pre_A": sel["pre_A:A"]["layer"]}
print("numerics:", numerics, "層:", layers, flush=True)

bundle = um.load_pinned_model(mid, "cpu", models_config=spec["model"]["models_config"])
bundle.model.to(torch.bfloat16)
legacy = um.HFEngine(bundle, layer=0, batch_size=81)
aligned = um.HFEngine(bundle, layer=0, batch_size=81, numerics=numerics)

# (A) pad_to の全件検査(tokenizer のみ)
rows_all = {str(r["pair_id"]): r for _, r in df.iterrows()}
items = []
for pid in conf_ids:
    aff, neu = um.pair_texts(rows_all[pid], df)
    items += [(neu, "self"), (aff, "self"), (neu, "topic")]
rep = aligned.validate_numerics(items)
print("(A) Confirmation 96 ペア:", rep, flush=True)
items = []
for pid, r in rows_all.items():
    aff, neu = um.pair_texts(r, df)
    items += [(neu, "self"), (aff, "self"), (aff, "reader"), (neu, "topic")]
print("(A) 全 192 ペア:", aligned.validate_numerics(items), flush=True)

# (B) 生成段階: 整合パス(pad_to=None) vs 従来の generation_patch の経路
pids = conf_ids[:N]
pid0 = pids[0]
aff0, neu0 = um.pair_texts(rows_all[pid0], df)
tmpl = um.TEMPLATE_CANDIDATE_INDEX
no_pad = um.HFEngine(bundle, layer=0, batch_size=81, numerics=um.Numerics())  # 従来(pad_to なし)
worst_b = 0.0
for stage in ("pre_V", "pre_A"):
    prep = legacy.prepare(neu0, "self", stage)
    h = legacy.capture(prep, layer=layers[stage])
    d = np.random.default_rng(0).normal(size=h.shape)
    cases = {
        "clean": dict(),
        "patch": dict(patch=h + 0.5),
        "inject": dict(inject={"direction": d, "alpha": 0.5, "hidden_std": 2.0}),
    }
    for name, kw in cases.items():
        ref = legacy.expected(prep, layer=layers[stage], **kw)  # 従来の generation_patch 経路
        ll, _ = no_pad._run_aligned(
            prep, legacy.candidates, layers[stage], kw.get("patch"), kw.get("inject"), None
        )
        diff = float(np.abs(ref.log_lik - ll).max())
        worst_b = max(worst_b, diff)
        print(f"(B) {stage} {name}: 従来の経路との log-lik 最大差 {diff:.3e}", flush=True)
print("(B) 最大差:", worst_b, flush=True)

# (C)(D)(E)
print("\n(C) 自己活性の置換 = clean(バッチ内 capture vs 従来の単独 capture)", flush=True)
for pid in pids:
    aff, neu = um.pair_texts(rows_all[pid], df)
    for which, text in (("aff", aff), ("neu", neu)):
        for pos in ("prompt_end", "pre_V", "pre_A"):
            L = layers[pos]
            res = {}
            for tag, eng in (("aligned", aligned), ("legacy", legacy)):
                prep = eng.prepare(text, "self", pos)
                clean = eng.expected(prep, layer=L)
                h = eng.capture_for_patch(prep, layer=L)
                s2 = eng.expected(prep, layer=L, patch=h)
                dd = np.abs(s2.log_lik - clean.log_lik)
                res[tag] = {
                    "gated": float(dd[tmpl]) if pos == "pre_A" else float(dd.max()),
                    "all": float(dd.max()),
                    "dV": abs(s2.ev - clean.ev),
                    "dA": abs(s2.ea - clean.ea),
                }
            basis = "テンプレート行" if pos == "pre_A" else "全候補"
            print(
                f"{pid} {which:3s} {pos:10s} 層{L:2d} [{basis}] aligned: 判定対象の差 {res['aligned']['gated']:.3e}"
                f"(全候補 {res['aligned']['all']:.3e}、E[V] {res['aligned']['dV']:.2e}、E[A] {res['aligned']['dA']:.2e})"
                f" | legacy: 判定対象の差 {res['legacy']['gated']:.3e}(E[V] {res['legacy']['dV']:.2e}、E[A] {res['legacy']['dA']:.2e})",
                flush=True,
            )
# (E) pre_A のバッチ内 capture vs 従来のテンプレート単独 capture
prep = aligned.prepare(neu0, "self", "pre_A")
hb = aligned.capture_for_patch(prep, layer=layers["pre_A"])
hs = legacy.capture(legacy.prepare(neu0, "self", "pre_A"), layer=layers["pre_A"])
print(f"(E) pre_A: |バッチ内(テンプレート行) − 従来の単独 capture| max = {np.abs(hb - hs).max():.3e}(活性のスケール {np.abs(hs).max():.1f})", flush=True)
print("(D) capture の行間の差:", aligned.numerics_stats, flush=True)
