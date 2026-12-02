"""S2 恒等置換の誤差の原因切り分け(CPU、読み取りのみ。リポジトリのコードは変更しない)。"""

import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_model as um
import yaml
from affective_empathy_eval.likelihood import (
    build_va_candidates,
    compute_sequence_likelihoods_for_candidates,
    prepare_joint_sequence_with_boundary,
)
from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
from affective_empathy_eval.models.registry import get_registry

cfg = yaml.safe_load(open("configs/rebuttal_g2.yaml"))
spec = cfg["spec"]
reg = get_registry(spec["model"]["models_config"], spec["model"]["model_set"])
model_id = reg.get_family(spec["model"]["family"]).get_model_spec(spec["model"]["variant"]).model_id
from affective_empathy_eval.data import load_v3_matched_pair_table

df = load_v3_matched_pair_table(spec["data"]["dataset_path"])
_, test_df = um.split_pairs_rq1(df, spec["data"]["train_ratio"], spec["data"]["split_seed"])
ids_big = ["P_rage-d3-v1", "P_admiration-d4-v1", "P_rage-d1-v2"]
rows = [r for _, r in test_df.iterrows()]
by_id = {str(r["pair_id"]): r for r in rows}

bundle = um.load_pinned_model(model_id, "cpu", models_config=spec["model"]["models_config"])
tok = bundle.tokenizer
eng = um.HFEngine(bundle, layer=spec["site"]["layer"], batch_size=81)
cands = build_va_candidates()

# ---- A. トークン位置の整合(全 58 ペア。tokenizer のみ)
bad = 0
for r in rows:
    _, neu = um.pair_texts(r, df)
    prep = eng.prepare(neu, "self")
    ids = prep.enc["input_ids"][0].tolist()
    for c in (cands[0], cands[40], cands[80]):
        full, cs = prepare_joint_sequence_with_boundary(prep.prompt, c["json_str"], tok)
        if not (full[:cs] == ids and prep.pos == cs - 1 or full[prep.pos] == ids[prep.pos]):
            bad += 1
        if full[: prep.pos + 1] != ids[: prep.pos + 1]:
            bad += 1
print("A. 位置の不整合:", bad, "件(0 なら、prompt の token 列と prompt_end の位置は結合列で一致)")


def batch_hidden(prep, layer):
    """尤度計算と同じ 81 候補のバッチ前向き計算の中で、prompt_end の活性を取る。"""
    hs = []
    seqs = []
    for c in cands:
        full, _ = prepare_joint_sequence_with_boundary(prep.prompt, c["json_str"], tok)
        seqs.append(full)
    m = max(len(s) for s in seqs)
    pad = tok.pad_token_id
    inp = torch.tensor([s + [pad] * (m - len(s)) for s in seqs])
    att = torch.tensor([[1] * len(s) + [0] * (m - len(s)) for s in seqs])
    with torch.no_grad(), ActivationHookManager(bundle.adapter) as hm:
        hm.register_capture_hook(
            layer_idx=layer, hook_point=HookPoint.POST_MLP_RESID, token_indices=prep.pos, key="h"
        )
        bundle.model(input_ids=inp, attention_mask=att)
        h = hm.captured_activations["h"].float().numpy()
    return h.reshape(len(cands), -1)


def run(dtype_name):
    dt = torch.float32 if dtype_name == "fp32" else torch.bfloat16
    bundle.model.to(dt)
    print(f"\n=== CPU {dtype_name} ===")
    for pid in ids_big + [str(rows[0]["pair_id"])]:
        _, neu = um.pair_texts(by_id[pid], df)
        prep = eng.prepare(neu, "self")
        h1 = eng.capture(prep)
        hb = batch_hidden(prep, eng.layer)
        d_rows = np.abs(hb - h1[None, :]).max(axis=1)
        d_within = np.abs(hb - hb[0][None, :]).max()
        clean = eng.expected(prep)
        s2 = eng.expected(prep, patch=h1)
        print(
            f"{pid}: |h_single-h_batch| max={d_rows.max():.3e} (rows differ among themselves: "
            f"{d_within:.3e}); E[V] clean={clean.ev:.6f} S2={s2.ev:.6f} diff={abs(s2.ev-clean.ev):.3e}"
            f"; E[A] diff={abs(s2.ea-clean.ea):.3e}"
        )
        # バッチ内の活性そのものを置換(厳密な恒等置換): 結果が clean と一致するか
        s2b = eng.expected(prep, patch=hb[0])
        print(f"    batch-own-activation patch: E[V] diff={abs(s2b.ev-clean.ev):.3e}")


run("fp32")
run("bf16")
