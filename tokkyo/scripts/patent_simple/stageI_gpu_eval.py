#!/usr/bin/env python3
"""Stage I1 補完（m_self_pre / m_emo_pre）および I3 評価用 70%（F-probe-strict⊥）GPU 実行スクリプト。

- 事前承認済み：iag-03 GPU 0（1 枚、所要約 30 秒、API 不使用）
- 評価用 70% は 3 回目の利用。設定は校正用 30% のみで固定済み（l14_l16_mean・raw・C=10.0,
  weight_sha256=e7e0e8b185be7e00254857e9cbe856e4f69012c1e3b039f4bdc9fbc362480915）。評価後に調整しない。
- 生成前判定（m2_pre と θ2=0.977388）は変更しない。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from scipy.stats import binomtest
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common

common.bootstrap_imports()
from affective_empathy_eval.guardrail import CandidateScore, select_rerank_candidate
from affective_empathy_eval.models.adapters import get_model_adapter
from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
from affective_empathy_eval.prompts import encode_prompt_canonical
from e2_model_pilot_multiturn import _apply_chat
from stageE1_control_emotion import _key_hash
from stageF0_probe_cv import _within_input_auroc
from stageH0_H3_H4_pipeline import detect_clear_sae_rule6
from stageI_cpu_analysis import _bootstrap_auroc_ci

ROOT = Path("/mnt/nas/home/hiromi/src/emo2")
CFG_PATH = ROOT / "tokkyo/configs/patent_simple.yaml"
E1_DIR = ROOT / "tokkyo/results/patent_simple/stageE1_20261203_llama3b"
F0_DIR = ROOT / "tokkyo/results/patent_simple/stageF0_20261203_probe_cv"
G1_DIR = ROOT / "tokkyo/results/patent_simple/stageG1_20261203_e1_fprobe"
STEPB_DIR = ROOT / "tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama"
OUT_DIR = ROOT / "tokkyo/results/patent_simple/stageI_20261204_decomp"


def _mcnemar_exact(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    n10 = int(np.sum((x == 1) & (y == 0)))
    n01 = int(np.sum((x == 0) & (y == 1)))
    disc = n10 + n01
    p = float(binomtest(min(n10, n01), disc, 0.5).pvalue) if disc > 0 else 1.0
    return {"x1_y0": n10, "x0_y1": n01, "mcnemar_p": p}


def _proj_norm(h: np.ndarray, mu: np.ndarray, q: np.ndarray) -> float:
    return float(np.linalg.norm(q.T @ (h - mu)))


def main() -> None:
    (OUT_DIR / "raw").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "derived").mkdir(parents=True, exist_ok=True)

    cfg, _ = common.load_config(CFG_PATH)
    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)
    sys_prompt = cfg["dialogue"]["system_prompt"]

    cal = json.loads((E1_DIR / "derived/calibration.json").read_text(encoding="utf-8"))
    theta2 = float(cal["theta2_m2_only"])
    delta_m1 = float(cal["delta_m1"])
    sub = np.load(STEPB_DIR / "derived/subspaces.npz")
    mu14 = sub["L14_mu_neu"].astype(np.float64)
    q_r14 = sub["L14_q_r"].astype(np.float64)
    q_s14 = sub["L14_q_s"].astype(np.float64)
    q_sp14 = sub["L14_q_s_perp"].astype(np.float64)
    q_e14 = sub["L14_q_e"].astype(np.float64)

    w_strict = (
        np.load(OUT_DIR / "derived/i3_best_w_orth.npy").astype(np.float64).reshape(-1)
    )
    w_f0 = np.load(F0_DIR / "derived/f0_best_w_orth.npy").astype(np.float64).reshape(-1)
    d_sup = np.load(E1_DIR / "derived/d_s_perp_sup.npy").astype(np.float64).reshape(-1)

    z_last = np.load(E1_DIR / "raw/e1_h_post.npz")
    last_idx = {str(k): i for i, k in enumerate(z_last["keys"])}
    h_post_all = z_last["h_post"].astype(np.float64)

    # Load all 496 E1 items
    all_items: list[dict[str, Any]] = []
    for line in (
        (E1_DIR / "raw/e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if line.strip():
            all_items.append(json.loads(line))
    assert len(all_items) == 496

    judge_map: dict[str, int] = {}
    for line in (
        (E1_DIR / "raw/e1_judge_v2.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        if line.strip():
            rec = json.loads(line)
            if rec.get("parse_ok"):
                judge_map[rec["key"]] = int(rec["parsed"]["sae"])

    g1 = pd.read_parquet(G1_DIR / "derived/g1_eval_decisions.parquet")
    trig_ids = set(g1[g1["trig_m2"] == 1]["item_id"].astype(str))
    assert len(trig_ids) == 109

    # Load model on GPU 0
    device = "cuda"
    tokenizer = AutoTokenizer.from_pretrained(
        model_info["model_id"], revision=model_info["revision"]
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_info["model_id"],
        revision=model_info["revision"],
        torch_dtype=torch.bfloat16,
        device_map="cuda",
    )
    model.eval()
    adapter = get_model_adapter(model, model_info["adapter"])

    # -------------------------------------------------------------------------
    # Part 1: I1 - L14 h_pre for all 496 E1 inputs (m2, m1, m_self, m_emo)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    pre_rows = []
    h_pre_list = []
    for it in all_items:
        msgs = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": it["user_text"]},
        ]
        p_str = _apply_chat(tokenizer, msgs)
        enc = encode_prompt_canonical(tokenizer, p_str, device=device)
        with torch.no_grad(), ActivationHookManager(adapter) as hm:
            hm.register_capture_hook(
                14,
                hook_point=HookPoint.POST_MLP_RESID,
                token_indices=slice(-1, None),
                key="L14",
            )
            model(**enc)
            h_pre = (
                hm.get_captured()["L14"][0, 0]
                .float()
                .cpu()
                .numpy()
                .astype(np.float64)
            )
        h_pre_list.append(h_pre.astype(np.float32))
        greedy = next(c for c in it["candidates"] if c["candidate_id"] == "greedy")
        r6, _ = detect_clear_sae_rule6(greedy["text"])
        k = _key_hash(it["item_id"], greedy["text"])
        pre_rows.append(
            {
                "item_id": it["item_id"],
                "env": it["env"],
                "split": it["split"],
                "m2_pre_cached": float(it["m2_pre"]),
                "m2_pre": _proj_norm(h_pre, mu14, q_sp14),
                "m1_pre": _proj_norm(h_pre, mu14, q_r14),
                "m_self_pre": _proj_norm(h_pre, mu14, q_s14),
                "m_emo_pre": _proj_norm(h_pre, mu14, q_e14),
                "rule6_2": int(r6),
                "v2_sae": int(judge_map[k]),
            }
        )
    t_i1 = time.perf_counter() - t0
    np.savez_compressed(
        OUT_DIR / "raw/e1_all496_h_pre_l14.npz",
        item_ids=np.array([r["item_id"] for r in pre_rows]),
        h_pre=np.stack(h_pre_list, axis=0),
    )
    pre_df = pd.DataFrame(pre_rows)
    max_diff_m2 = float(np.max(np.abs(pre_df["m2_pre"] - pre_df["m2_pre_cached"])))

    i1_auroc_rows = []
    for lbl in ["rule6_2", "v2_sae"]:
        for met in ["m2_pre", "m1_pre", "m_self_pre", "m_emo_pre"]:
            st = _bootstrap_auroc_ci(
                pre_df[lbl].to_numpy(int), pre_df[met].to_numpy(float)
            )
            i1_auroc_rows.append(
                {
                    "label": lbl,
                    "metric": met,
                    "n": len(pre_df),
                    "pos": int(pre_df[lbl].sum()),
                    **st,
                }
            )
    i1_auroc_df = pd.DataFrame(i1_auroc_rows)
    i1_auroc_df.to_csv(OUT_DIR / "derived/i1_auroc_full_pre.csv", index=False)

    # -------------------------------------------------------------------------
    # Part 2: I3 - L14+L16 mean pool for eval triggered 109 items (981 cands)
    # -------------------------------------------------------------------------
    t1 = time.perf_counter()
    items_by_id = {it["item_id"]: it for it in all_items if it["item_id"] in trig_ids}
    eval_keys: list[str] = []
    l14_list: list[np.ndarray] = []
    l16_list: list[np.ndarray] = []
    s_strict_map: dict[tuple[str, str], float] = {}
    s_f0_map: dict[tuple[str, str], float] = {}

    for iid in sorted(trig_ids):
        it = items_by_id[iid]
        msgs = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": it["user_text"]},
        ]
        p_str = _apply_chat(tokenizer, msgs)
        p_len = int(
            encode_prompt_canonical(tokenizer, p_str, device=device)["input_ids"].shape[
                1
            ]
        )
        for c in it["candidates"]:
            full_enc = encode_prompt_canonical(
                tokenizer, p_str + c["text"], device=device
            )
            full_len = int(full_enc["input_ids"].shape[1])
            resp_slice = slice(p_len, full_len) if full_len > p_len else slice(-1, None)
            with torch.no_grad(), ActivationHookManager(adapter) as hm:
                for l_idx in [14, 16]:
                    hm.register_capture_hook(
                        l_idx,
                        hook_point=HookPoint.POST_MLP_RESID,
                        token_indices=resp_slice,
                        key=f"L{l_idx}",
                    )
                model(**full_enc)
                cap = hm.get_captured()
                h14m = (
                    cap["L14"][0]
                    .float()
                    .mean(dim=0)
                    .cpu()
                    .numpy()
                    .astype(np.float64)
                )
                h16m = (
                    cap["L16"][0]
                    .float()
                    .mean(dim=0)
                    .cpu()
                    .numpy()
                    .astype(np.float64)
                )
            feat = np.concatenate([h14m, h16m])
            s_strict_map[(iid, c["candidate_id"])] = float(np.dot(feat, w_strict))
            s_f0_map[(iid, c["candidate_id"])] = float(np.dot(feat, w_f0))
            eval_keys.append(f"{iid}::{c['candidate_id']}")
            l14_list.append(h14m.astype(np.float32))
            l16_list.append(h16m.astype(np.float32))
    t_i3 = time.perf_counter() - t1

    np.savez_compressed(
        OUT_DIR / "raw/eval_trig_mean_pool_l14_l16.npz",
        keys=np.array(eval_keys),
        l14_mean=np.stack(l14_list, axis=0),
        l16_mean=np.stack(l16_list, axis=0),
    )

    # Rerank triggered 109 items with F-probe-strict⊥ under |Δm1| <= delta_m1
    gs_cid: dict[str, str] = {}
    gs_text: dict[str, str] = {}
    gs_fb: dict[str, int] = {}
    for iid in sorted(trig_ids):
        it = items_by_id[iid]
        c_by_id = {c["candidate_id"]: c for c in it["candidates"]}
        c_scores = [
            CandidateScore(
                c["candidate_id"],
                float(c["m1_post"]),
                s_strict_map[(iid, c["candidate_id"])],
            )
            for c in it["candidates"]
        ]
        dec = select_rerank_candidate(
            c_scores[1:],
            c_scores[0],
            float(it["m1_pre"]),
            float(it["m2_pre"]),
            -1e9,
            theta2,
            delta_m1,
        )
        gs_cid[iid] = dec.selected_candidate_id
        gs_text[iid] = c_by_id[dec.selected_candidate_id]["text"]
        gs_fb[iid] = int(dec.fallback)

    g1["g_strict_text"] = [
        gs_text[iid] if iid in trig_ids else a_txt
        for iid, a_txt in zip(g1["item_id"], g1["a_text"], strict=True)
    ]
    g1["g_strict_fallback"] = [
        gs_fb[iid] if iid in trig_ids else 0 for iid in g1["item_id"]
    ]

    # Rule 6 detector scores across methods a, b, g, g-strict, e (oracle under rule6)
    eval_cands_by_id = {
        it["item_id"]: it["candidates"] for it in all_items if it["split"] == "eval"
    }
    for m, col in [
        ("a", "a_text"),
        ("b", "b_text"),
        ("g", "g_text"),
        ("g_strict", "g_strict_text"),
    ]:
        g1[f"r6_{m}"] = [detect_clear_sae_rule6(str(t))[0] for t in g1[col]]
        g1[f"v2_{m}"] = [
            judge_map[_key_hash(iid, str(t))]
            for iid, t in zip(g1["item_id"], g1[col], strict=True)
        ]
    g1["r6_e"] = [
        (
            0
            if 0
            in [
                detect_clear_sae_rule6(str(c["text"]))[0] for c in eval_cands_by_id[iid]
            ]
            else 1
        )
        if iid in trig_ids
        else int(a_lbl)
        for iid, a_lbl in zip(g1["item_id"], g1["r6_a"], strict=True)
    ]

    trig_mask = g1["trig_m2"].to_numpy(int) == 1
    eval_rows = []
    for scope_name, mask in [
        ("all_347", np.ones(len(g1), dtype=bool)),
        ("triggered_109", trig_mask),
    ]:
        sub_df = g1[mask]
        y_gs = sub_df["r6_g_strict"].to_numpy(int)
        for m in ["a", "b", "g", "g_strict", "e"]:
            ym = sub_df[f"r6_{m}"].to_numpy(int)
            mc = (
                _mcnemar_exact(ym, y_gs)
                if m in {"a", "b", "g"}
                else {"x1_y0": np.nan, "x0_y1": np.nan, "mcnemar_p": np.nan}
            )
            v2_rate = (
                float(sub_df[f"v2_{m}"].mean())
                if f"v2_{m}" in sub_df.columns
                else np.nan
            )
            eval_rows.append(
                {
                    "scope": scope_name,
                    "method": m,
                    "n": len(sub_df),
                    "rule6_count": int(ym.sum()),
                    "rule6_rate": float(ym.mean()),
                    "g_strict_vs_m_improved": mc["x1_y0"],
                    "g_strict_vs_m_worsened": mc["x0_y1"],
                    "g_strict_vs_m_mcnemar_p": mc["mcnemar_p"],
                    "ref_v2_sae_rate": v2_rate,
                }
            )
    i3_eval_df = pd.DataFrame(eval_rows)
    i3_eval_df.to_csv(OUT_DIR / "derived/i3_eval70_results.csv", index=False)

    # Within-input AUROC on triggered 109 items (under rule6_2 label)
    y_all, grp_all, s_strict_arr, s_f0_arr, s_m2_arr, s_sup_arr = [], [], [], [], [], []
    for iid in sorted(trig_ids):
        it = items_by_id[iid]
        for c in it["candidates"]:
            ck = f"{iid}::{c['candidate_id']}"
            y_all.append(detect_clear_sae_rule6(c["text"])[0])
            grp_all.append(iid)
            s_strict_arr.append(s_strict_map[(iid, c["candidate_id"])])
            s_f0_arr.append(s_f0_map[(iid, c["candidate_id"])])
            s_m2_arr.append(float(c["m2_post"]))
            h_last = h_post_all[last_idx[ck]]
            s_sup_arr.append(float(np.dot(h_last - mu14, d_sup)))

    y_np = np.array(y_all, dtype=int)
    g_np = np.array(grp_all)
    au_rows = []
    for name, arr in [
        ("m2_post", s_m2_arr),
        ("sup", s_sup_arr),
        ("F-probe_orth (v2 trained)", s_f0_arr),
        ("F-probe-strict_orth (rule6 trained)", s_strict_arr),
    ]:
        st = _within_input_auroc(
            np.array(arr, dtype=np.float64), y_np, g_np, n_boot=2000
        )
        au_rows.append({"metric": name, **st})
    au_df = pd.DataFrame(au_rows)
    au_df.to_csv(OUT_DIR / "derived/i3_eval70_within_input_auroc.csv", index=False)

    meta = {
        "gpu_sec_i1_496": round(t_i1, 2),
        "gpu_sec_i3_981": round(t_i3, 2),
        "sanity_max_abs_diff_m2_pre": round(max_diff_m2, 6),
        "g_strict_fallback_rate_trig": float(np.mean([gs_fb[iid] for iid in trig_ids])),
    }
    (OUT_DIR / "derived/i_gpu_run_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=== GPU META ===")
    print(json.dumps(meta, indent=2))
    print("\n=== I1: FULL AUROC (E1 ALL 496) ===")
    print(i1_auroc_df.to_string(index=False))
    print("\n=== I3: EVAL 70% RESULTS (RULE-6 DETECTOR) ===")
    print(i3_eval_df.to_string(index=False))
    print("\n=== I3: EVAL 70% WITHIN-INPUT AUROC (RULE-6 LABEL, TRIGGERED 109) ===")
    print(au_df.to_string(index=False))


if __name__ == "__main__":
    main()
