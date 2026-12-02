"""実装後の CPU 検証(実モデル Qwen2.5-1.5B-Instruct、bf16、CPU。GPU は使わない)。

確認項目:
 (1) pad_to=None の新しい尤度計算 == likelihood.py(置換あり・なしの E[V], E[A], log-lik が厳密に一致)
 (2) batch_aligned の S2 == clean(厳密に 0)。legacy_single は非ゼロ(GPU の観測と同じ現象)
 (3) 81 行の capture の行間の差(row spread)
 (4) P1 のシフト(P1 − clean)が、旧実装と新実装でどれだけ違うか(estimand が変わらないことの確認)
 (5) clean の E[V], E[A] の、旧実装(自然長)と新実装(pad_to 固定)の差(直接プールしないための目安)
使い方: HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES= python -u verify_aligned_real_cpu.py [N_PAIRS]
"""

import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path[:0] = ["scripts/rebuttal", "src", "."]

import numpy as np
import torch
import u0_model as um
import yaml
from affective_empathy_eval.data import load_v3_matched_pair_table
from affective_empathy_eval.likelihood import compute_sequence_likelihoods_for_candidates
from affective_empathy_eval.models.registry import get_registry

N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
cfg = yaml.safe_load(open("configs/rebuttal_g2.yaml"))
spec = cfg["spec"]
numerics = um.Numerics.from_spec(spec)
reg = get_registry(spec["model"]["models_config"], spec["model"]["model_set"])
mid = reg.get_family(spec["model"]["family"]).get_model_spec(spec["model"]["variant"]).model_id
df = load_v3_matched_pair_table(spec["data"]["dataset_path"])
_, test_df = um.split_pairs_rq1(df, spec["data"]["train_ratio"], spec["data"]["split_seed"])
ids = ["P_rage-d3-v1", "P_admiration-d4-v1", "P_rage-d1-v2", "P_terror-d6-v4", "P_grief-d1-v2"][:N]
rows = {str(r["pair_id"]): r for _, r in test_df.iterrows()}

bundle = um.load_pinned_model(mid, "cpu", models_config=spec["model"]["models_config"])
bundle.model.to(torch.bfloat16)
legacy = um.HFEngine(bundle, layer=spec["site"]["layer"], batch_size=81)
aligned = um.HFEngine(bundle, layer=spec["site"]["layer"], batch_size=81, numerics=numerics)
print("numerics:", numerics, "attn:", aligned.model_info()["attn_implementation"], flush=True)

# 全対象テキストで pad_to が足りることを事前検査
items = []
for pid in ids:
    aff, neu = um.pair_texts(rows[pid], df)
    items += [(aff, "self"), (neu, "self")]
print("validate_numerics:", aligned.validate_numerics(items), flush=True)

worst_eq = 0.0
for pid in ids:
    aff, neu = um.pair_texts(rows[pid], df)
    pn_l, pa_l = legacy.prepare(neu, "self"), legacy.prepare(aff, "self")
    pn_a, pa_a = aligned.prepare(neu, "self"), aligned.prepare(aff, "self")

    # (1) pad_to=None の等価性(置換なし・置換あり)
    h = legacy.capture(pn_l)
    for patch in (None, h):
        legacy_res = legacy.expected(pn_l, patch=patch)
        # 新しい尤度計算を pad_to=None で使うには、同じ関数を直接呼ぶ(forward_ctx は置換用)
        from affective_empathy_eval.models.hooks import ActivationHookManager

        def ctx(patch=patch, prep=pn_l):
            hm = ActivationHookManager(bundle.adapter)
            if patch is not None:
                hm.register_patch_hook(
                    layer_idx=legacy.layer,
                    patch_tensor=torch.tensor(np.asarray(patch, dtype=np.float32)),
                    token_indices=prep.pos,
                    hook_point=legacy.hook_point,
                )
            return hm

        ll, _ = um.score_candidates_padded(
            bundle.model,
            bundle.tokenizer,
            pn_l.prompt,
            [c["json_str"] for c in legacy.candidates],
            batch_size=81,
            pad_to=None,
            forward_ctx=ctx if patch is not None else None,
        )
        worst_eq = max(worst_eq, float(np.abs(ll - legacy_res.log_lik).max()))

    # (2) S2
    clean_l = legacy.expected(pn_l)
    s2_l = legacy.expected(pn_l, patch=legacy.capture_for_patch(pn_l))
    clean_a = aligned.expected(pn_a)
    s2_a = aligned.expected(pn_a, patch=aligned.capture_for_patch(pn_a))
    # (4) P1
    p1_l = legacy.expected(pn_l, patch=legacy.capture_for_patch(pa_l))
    p1_a = aligned.expected(pn_a, patch=aligned.capture_for_patch(pa_a))
    shift_l = (p1_l.ev - clean_l.ev, p1_l.ea - clean_l.ea)
    shift_a = (p1_a.ev - clean_a.ev, p1_a.ea - clean_a.ea)
    print(
        f"{pid}: S2-clean legacy=({s2_l.ev - clean_l.ev:+.3e},{s2_l.ea - clean_l.ea:+.3e}) "
        f"aligned=({s2_a.ev - clean_a.ev:+.3e},{s2_a.ea - clean_a.ea:+.3e}) "
        f"[loglik max|diff| legacy={np.abs(s2_l.log_lik - clean_l.log_lik).max():.3e} "
        f"aligned={np.abs(s2_a.log_lik - clean_a.log_lik).max():.3e}]",
        flush=True,
    )
    print(
        f"   P1 shift(EV,EA) legacy=({shift_l[0]:+.4f},{shift_l[1]:+.4f}) "
        f"aligned=({shift_a[0]:+.4f},{shift_a[1]:+.4f}) | 差=({shift_a[0] - shift_l[0]:+.2e},"
        f"{shift_a[1] - shift_l[1]:+.2e})",
        flush=True,
    )
    print(
        f"   clean E[V],E[A] legacy=({clean_l.ev:.5f},{clean_l.ea:.5f}) "
        f"aligned=({clean_a.ev:.5f},{clean_a.ea:.5f}) 差=({clean_a.ev - clean_l.ev:+.2e},"
        f"{clean_a.ea - clean_l.ea:+.2e})",
        flush=True,
    )

print("(1) pad_to=None の尤度計算の likelihood.py との最大差(log-lik):", worst_eq, flush=True)
print("(3) row spread:", aligned.numerics_stats, flush=True)
