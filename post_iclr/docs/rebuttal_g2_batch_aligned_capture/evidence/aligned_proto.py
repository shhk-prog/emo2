"""案 C の試作検証(CPU bf16、読み取りのみ): バッチ形状を揃えた capture が S2 を厳密な 0 にするか。"""

import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path[:0] = ["scripts/rebuttal", "src", "."]
import numpy as np
import torch
import u0_model as um
import yaml
from affective_empathy_eval.data import load_v3_matched_pair_table
from affective_empathy_eval.likelihood import build_va_candidates, prepare_joint_sequence_with_boundary
from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
from affective_empathy_eval.models.registry import get_registry

cfg = yaml.safe_load(open("configs/rebuttal_g2.yaml"))
spec = cfg["spec"]
reg = get_registry(spec["model"]["models_config"], spec["model"]["model_set"])
mid = reg.get_family(spec["model"]["family"]).get_model_spec(spec["model"]["variant"]).model_id
df = load_v3_matched_pair_table(spec["data"]["dataset_path"])
_, test_df = um.split_pairs_rq1(df, spec["data"]["train_ratio"], spec["data"]["split_seed"])
rows = {str(r["pair_id"]): r for _, r in test_df.iterrows()}
bundle = um.load_pinned_model(mid, "cpu", models_config=spec["model"]["models_config"])
bundle.model.to(torch.bfloat16)
tok, model, LAYER = bundle.tokenizer, bundle.model, spec["site"]["layer"]
eng = um.HFEngine(bundle, layer=LAYER, batch_size=81)
cands = build_va_candidates()


def make_batch(prep, L):
    seqs = [prepare_joint_sequence_with_boundary(prep.prompt, c["json_str"], tok)[0] for c in cands]
    m = max(len(s) for s in seqs) if L is None else L
    assert m >= max(len(s) for s in seqs)
    pad = tok.pad_token_id
    inp = torch.tensor([s + [pad] * (m - len(s)) for s in seqs])
    att = torch.tensor([[1] * len(s) + [0] * (m - len(s)) for s in seqs])
    return inp, att, seqs


def fwd(prep, L, patch=None, capture=False):
    inp, att, seqs = make_batch(prep, L)
    with torch.no_grad(), ActivationHookManager(bundle.adapter) as hm:
        if capture:
            hm.register_capture_hook(layer_idx=LAYER, hook_point=HookPoint.POST_MLP_RESID,
                                     token_indices=prep.pos, key="h")
        if patch is not None:
            hm.register_patch_hook(layer_idx=LAYER, patch_tensor=torch.tensor(patch, dtype=torch.float32),
                                   token_indices=prep.pos, hook_point=HookPoint.POST_MLP_RESID)
        out = model(input_ids=inp, attention_mask=att).logits
        h = hm.captured_activations["h"].float().numpy()[0].ravel() if capture else None
    # 候補部分の logits(各行の自分の長さまで)だけを比較に使う
    segs = [out[i, : len(s)].float().numpy() for i, s in enumerate(seqs)]
    return segs, h


def maxdiff(a, b):
    return max(float(np.abs(x - y).max()) for x, y in zip(a, b))


ids = ["P_rage-d3-v1", "P_admiration-d4-v1", "P_rage-d1-v2"]
preps = {}
for pid in ids:
    aff, neu = um.pair_texts(rows[pid], df)
    preps[pid] = (eng.prepare(aff, "self"), eng.prepare(neu, "self"))
# 全テキストで共通の固定長 L_fix(この試作では 3 ペア分の最大)
lens = []
for pa, pn in preps.values():
    for p in (pa, pn):
        lens.append(max(len(make_batch(p, None)[2][i]) for i in range(len(cands))))
L_fix = max(lens)
print("L_fix =", L_fix, "natural lengths:", lens)

for pid in ids:
    pa, pn = preps[pid]
    # --- S2
    clean_nat, h_nat = fwd(pn, None, capture=True)
    s2_nat, _ = fwd(pn, None, patch=h_nat)
    clean_fix, h_fix = fwd(pn, L_fix, capture=True)
    s2_fix, _ = fwd(pn, L_fix, patch=h_fix)
    single = eng.capture(pn)
    s2_single, _ = fwd(pn, None, patch=single)
    s2_single_fix, _ = fwd(pn, L_fix, patch=single)
    print(f"\n{pid}  S2 logit 最大差(clean 比)")
    print(f"  自然長 + バッチ内 capture : {maxdiff(clean_nat, s2_nat):.3e}")
    print(f"  L_fix + バッチ内 capture  : {maxdiff(clean_fix, s2_fix):.3e}   <- 案 C の S2")
    print(f"  自然長 + 単独 capture     : {maxdiff(clean_nat, s2_single):.3e}   <- 現行実装")
    print(f"  L_fix + 単独 capture      : {maxdiff(clean_fix, s2_single_fix):.3e}")
    print(f"  clean の自然長 vs L_fix   : {maxdiff(clean_nat, clean_fix):.3e}  (パディング長だけの違い)")
    # --- P1(donor = Clinical)の donor 由来の丸めの違い
    _, d_fix = fwd(pa, L_fix, capture=True)  # 案 C の donor(L_fix のバッチで capture)
    _, d_nat = fwd(pa, None, capture=True)   # donor を自然長のバッチで capture
    d_single = eng.capture(pa)               # 現行の donor(単独 capture)
    p1_c, _ = fwd(pn, L_fix, patch=d_fix)
    p1_old, _ = fwd(pn, None, patch=d_single)
    p1_fix_from_single, _ = fwd(pn, L_fix, patch=d_single)
    print(f"  P1: donor 活性の差 |d_fix-d_single|max={np.abs(d_fix-d_single).max():.3e}, |d_fix-d_nat|max={np.abs(d_fix-d_nat).max():.3e}")
    print(f"  P1 logit 差 案C vs 現行      : {maxdiff(p1_c, p1_old):.3e}")
    print(f"  P1 logit 差 案C vs L_fix+単独 : {maxdiff(p1_c, p1_fix_from_single):.3e}")
    print(f"  P1 の効果(clean 比、案 C)    : {maxdiff(clean_fix, p1_c):.3e}")
sys.stdout.flush()
