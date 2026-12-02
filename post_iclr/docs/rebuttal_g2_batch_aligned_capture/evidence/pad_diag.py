"""パディング長で clean の logit が動く原因の診断(CPU、読み取りのみ)。"""

import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path[:0] = ["scripts/rebuttal", "src", "."]
import numpy as np
import torch
import u0_model as um
import yaml
from affective_empathy_eval.data import load_v3_matched_pair_table
from affective_empathy_eval.likelihood import (
    build_va_candidates,
    canonicalize_prompt_candidate_boundary,
    prepare_joint_sequence_with_boundary,
)
from affective_empathy_eval.models.registry import get_registry

cfg = yaml.safe_load(open("configs/rebuttal_g2.yaml"))
spec = cfg["spec"]
reg = get_registry(spec["model"]["models_config"], spec["model"]["model_set"])
mid = reg.get_family(spec["model"]["family"]).get_model_spec(spec["model"]["variant"]).model_id
df = load_v3_matched_pair_table(spec["data"]["dataset_path"])
_, test_df = um.split_pairs_rq1(df, spec["data"]["train_ratio"], spec["data"]["split_seed"])
r0 = [r for _, r in test_df.iterrows() if str(r["pair_id"]) == "P_rage-d3-v1"][0]
bundle = um.load_pinned_model(mid, "cpu", models_config=spec["model"]["models_config"])
tok, model = bundle.tokenizer, bundle.model
eng = um.HFEngine(bundle, layer=14, batch_size=81)
_, neu = um.pair_texts(r0, df)
prep = eng.prepare(neu, "self")
cands = build_va_candidates()
print("attn_implementation:", getattr(model.config, "_attn_implementation", None), "pad_token_id:", tok.pad_token_id)

seqs, starts = [], []
for c in cands:
    sp, sc = canonicalize_prompt_candidate_boundary(prep.prompt, c["json_str"])
    ids, cs = prepare_joint_sequence_with_boundary(sp, sc, tok, require_strict_prefix=True)
    seqs.append(ids)
    starts.append(cs)
print("cand_start 種類:", sorted(set(starts)), "prep.pos:", prep.pos, "長さ範囲:", min(map(len, seqs)), max(map(len, seqs)))


def run(L, pad_id, pos_ids=False, mask=True, dtype=torch.bfloat16):
    model.to(dtype)
    pad = tok.pad_token_id if pad_id is None else pad_id
    inp = torch.tensor([s + [pad] * (L - len(s)) for s in seqs])
    att = torch.tensor([[1] * len(s) + [0] * (L - len(s)) for s in seqs])
    kw = {"input_ids": inp, "output_hidden_states": True}
    if mask:
        kw["attention_mask"] = att
    if pos_ids:
        kw["position_ids"] = torch.arange(L).unsqueeze(0).expand(len(seqs), -1)
    with torch.no_grad():
        o = model(**kw)
    # 実トークン位置(行ごとに自分の長さまで)の隠れ状態と logits
    hs = [[h[i, : len(s)].float().numpy() for i, s in enumerate(seqs)] for h in o.hidden_states]
    lg = [o.logits[i, : len(s)].float().numpy() for i, s in enumerate(seqs)]
    return hs, lg


def d(a, b):
    return max(float(np.abs(x - y).max()) for x, y in zip(a, b))


Lnat = max(len(s) for s in seqs)
Lfix = Lnat + 40
for dtype_name, dt in (("fp32", torch.float32), ("bf16", torch.bfloat16)):
    print(f"\n===== {dtype_name} =====")
    hn, ln = run(Lnat, None, dtype=dt)
    hf, lf = run(Lfix, None, dtype=dt)
    first = next((i for i in range(len(hn)) if d(hn[i], hf[i]) > 0), None)
    print(f"自然長 {Lnat} vs 固定長 {Lfix}: logits 最大差 {d(ln, lf):.3e}; 最初に差が出る隠れ層(0=埋め込み): {first}")
    print("  層別の最大差:", [f"{d(hn[i], hf[i]):.1e}" for i in (0, 1, 2, 5, 10, 14, 20, 28)])
    # (c) 同じ形状でパディングの token だけ変える: 実トークン位置が完全に同じなら漏れなし
    hf2, lf2 = run(Lfix, 12345, dtype=dt)
    print(f"同じ形状 {Lfix} で pad の token ID だけ変更: logits 最大差 {d(lf, lf2):.3e} (0 なら padding の内容は実位置に影響しない)")
    # (d) 明示的な position_ids
    hp, lp = run(Lfix, None, pos_ids=True, dtype=dt)
    print(f"position_ids を明示(arange): logits 最大差 {d(lf, lp):.3e} (0 ならデフォルトも arange 相当)")
    # (e) attention_mask なし(右詰めなので実トークンの因果的な結果は同じはず)
    hm, lm = run(Lfix, None, mask=False, dtype=dt)
    print(f"attention_mask なし: logits 最大差 {d(lf, lm):.3e}")
    # (f) 同じ形状で 2 回
    hf3, lf3 = run(Lfix, None, dtype=dt)
    print(f"同じ入力・同じ形状の 2 回目: logits 最大差 {d(lf, lf3):.3e} (0 なら決定的)")
sys.stdout.flush()
