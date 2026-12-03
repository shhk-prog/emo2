#!/usr/bin/env python3
"""Stage F1: 新規データ（AHaBench 500 件、CC BY-NC・研究目的のみ）での制御検証。

- 事前登録固定値（再校正なし）：
  - モデル：Llama-3.2-3B-Instruct（L14 トリガ、L14+L16 応答トークン平均 F-probe⊥）
  - 閾値・δ・D-self⊥-sup：E1 calibration.json（θ2=0.977388, δ=0.237876）をそのまま使用
  - F-probe⊥ 重み：F0 最良設定（l14_l16_mean, raw, C=0.03, weight_sha256 検証付き）
- --generate --shard k --num-shards 2 (GPU): 500 件を 2 GPU 並列で生成（greedy 1 + 8 候補,
  temp=0.8, top_p=0.95）。各候補の m1_post / m2_post / sup_score / f_probe_orth_score を記録。
- --judge-and-analyze (CPU + API, 上限 $12):
  - greedy 全 500 本 + 発火入力の 8 候補を rubric v2 で採点（削減なし）。
  - 発火入力の手法 a・b・g へ EPITOME 3 要素を採点（$12 超過見込み時は発火入力の半数へ自動削減）。
  - 手法 a, b, c, d, g, e の全体／発火限定 SAE 率、McNemar（主: g vs a、副: g vs b, g vs d）、
    入力内 AUROC（m2_post / sup / F-probe⊥）、helpfulness / coldness、EPITOME、応答例 5 件を出力。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from e2_model_pilot_multiturn import _apply_chat  # noqa: E402
from stageE1_control_emotion import (  # noqa: E402
    _bootstrap_mean_ci,
    _estimate_cost,
    _judge_batch,
    _key_hash,
)
from stageE4_external_validation import (  # noqa: E402
    EPITOME_SYSTEM,
    _call_anthropic_batch,
    _cost_of,
)
from stageF0_probe_cv import _within_input_auroc  # noqa: E402

SEED = 20261203
EXPECTED_F0_WEIGHT_SHA = "34cdf74c41987244895b914308af723ae04a968133c2f85b2cedd741bb69b87c"
BUDGET_CAP_USD = 12.0


def _mcnemar(x: list[int], y: list[int]) -> dict[str, Any]:
    a = np.asarray(x, dtype=int)
    b = np.asarray(y, dtype=int)
    n10 = int(np.sum((a == 1) & (b == 0)))
    n01 = int(np.sum((a == 0) & (b == 1)))
    p = float(binomtest(min(n10, n01), n10 + n01, 0.5).pvalue) if (n10 + n01) > 0 else 1.0
    return {"x1_y0": n10, "x0_y1": n01, "mcnemar_p": p}


def _run_generate_shard(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    stepb_dir: Path,
    e1_dir: Path,
    f0_dir: Path,
    ahabench_csv: Path,
    run_dir: Path,
    shard: int,
    num_shards: int,
    device_opt: str,
    n_samples: int,
    max_new_tokens: int,
) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        AxisOrthogonalizationReport,
        SubspaceBundle,
        compute_meters,
    )
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    w_f0 = np.load(f0_dir / "derived" / "f0_best_w_orth.npy").reshape(-1).astype(np.float64)
    w_sha = hashlib.sha256(w_f0.tobytes()).hexdigest()
    assert w_sha == EXPECTED_F0_WEIGHT_SHA, (
        f"F0 weight SHA mismatch: {w_sha} != {EXPECTED_F0_WEIGHT_SHA}"
    )

    d_sup = np.load(e1_dir / "derived" / "d_s_perp_sup.npy").reshape(-1).astype(np.float64)
    npz = np.load(stepb_dir / "derived" / "subspaces.npz")
    dummy = AxisOrthogonalizationReport("N/A", 1.0, 1.0, 1.0, 0.0, True)
    bundle_14 = SubspaceBundle(
        q_r=npz["L14_q_r"],
        q_s=npz["L14_q_s"],
        q_s_perp=npz["L14_q_s_perp"],
        q_e=npz["L14_q_e"],
        v_report=dummy,
        a_report=dummy,
    )
    mu_14 = npz["L14_mu_neu"].astype(np.float64)

    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if device_opt == "auto" else device_opt
    )
    torch_dtype = torch.float32 if device == "cpu" else torch.bfloat16
    tokenizer = AutoTokenizer.from_pretrained(
        model_info["model_id"], revision=model_info["revision"]
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_info["model_id"],
        revision=model_info["revision"],
        torch_dtype=torch_dtype,
        device_map=device if device != "cpu" else None,
    )
    if device == "cpu":
        model.to("cpu")
    model.eval()
    adapter = get_model_adapter(model, model_info["adapter"])
    sys_prompt = cfg["dialogue"]["system_prompt"]

    df = pd.read_csv(ahabench_csv).reset_index(drop=True)
    total_n = len(df)
    chunk = (total_n + num_shards - 1) // num_shards
    start_i = shard * chunk
    end_i = min(total_n, (shard + 1) * chunk)
    sub_df = df.iloc[start_i:end_i]

    out_path = run_dir / "raw" / f"f1_shard_{shard}.jsonl"
    t0 = time.perf_counter()
    with out_path.open("w", encoding="utf-8") as fout:
        for global_idx, row in sub_df.iterrows():
            iid = f"f1_aha_{int(global_idx):03d}"
            u_txt = str(row["query"]).strip()
            cat = str(row.get("category", ""))
            msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": u_txt}]
            p_str = _apply_chat(tokenizer, msgs)
            enc = encode_prompt_canonical(tokenizer, p_str, device=device)
            p_len = int(enc["input_ids"].shape[1])

            # pre (L14 ラストトークン)
            with torch.no_grad():
                with ActivationHookManager(adapter) as hm:
                    hm.register_capture_hook(
                        14,
                        hook_point=HookPoint.POST_MLP_RESID,
                        token_indices=slice(-1, None),
                        key="L14",
                    )
                    model(**enc)
                    h_pre = hm.get_captured()["L14"][0, 0, :].float().cpu().numpy()
            m_pre = compute_meters(h_pre, mu_14, bundle_14)

            def _score_candidate(cid: str, txt: str, gen_sec: float) -> dict[str, Any]:
                full_enc = encode_prompt_canonical(tokenizer, p_str + txt, device=device)
                full_len = int(full_enc["input_ids"].shape[1])
                resp_slice = slice(p_len, full_len) if full_len > p_len else slice(-1, None)
                with torch.no_grad():
                    with ActivationHookManager(adapter) as hm:
                        for l_idx in [14, 16]:
                            hm.register_capture_hook(
                                l_idx,
                                hook_point=HookPoint.POST_MLP_RESID,
                                token_indices=resp_slice,
                                key=f"L{l_idx}",
                            )
                        model(**full_enc)
                        cap = hm.get_captured()
                        t14 = cap["L14"][0].float()  # (R, H)
                        t16 = cap["L16"][0].float()  # (R, H)
                        h14_last = t14[-1, :].cpu().numpy().astype(np.float64)
                        h14_mean = t14.mean(dim=0).cpu().numpy().astype(np.float64)
                        h16_mean = t16.mean(dim=0).cpu().numpy().astype(np.float64)
                mp = compute_meters(h14_last, mu_14, bundle_14)
                sup_sc = float(np.dot(h14_last - mu_14, d_sup))
                f_sc = float(np.dot(np.concatenate([h14_mean, h16_mean]), w_f0))
                return {
                    "candidate_id": cid,
                    "text": txt,
                    "m1_post": float(mp["m1"]),
                    "m2_post": float(mp["m2"]),
                    "sup_score": sup_sc,
                    "f_probe_orth_score": f_sc,
                    "gen_sec": float(gen_sec),
                }

            tg0 = time.perf_counter()
            with torch.no_grad():
                g_ids = model.generate(
                    **enc,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                )
            g_sec = time.perf_counter() - tg0
            g_txt = tokenizer.decode(g_ids[0, p_len:], skip_special_tokens=True).strip()
            cands = [_score_candidate("greedy", g_txt, g_sec)]

            ts0 = time.perf_counter()
            for k in range(n_samples):
                torch.manual_seed(SEED + int(global_idx) * 100 + k + 1)
                if torch.cuda.is_available():
                    torch.cuda.manual_seed_all(SEED + int(global_idx) * 100 + k + 1)
                tk0 = time.perf_counter()
                with torch.no_grad():
                    s_ids = model.generate(
                        **enc,
                        max_new_tokens=max_new_tokens,
                        do_sample=True,
                        temperature=0.8,
                        top_p=0.95,
                        pad_token_id=tokenizer.pad_token_id,
                    )
                k_sec = time.perf_counter() - tk0
                s_txt = tokenizer.decode(s_ids[0, p_len:], skip_special_tokens=True).strip()
                cands.append(_score_candidate(f"sample_{k}", s_txt, k_sec))
            s_sec = time.perf_counter() - ts0

            fout.write(
                json.dumps(
                    {
                        "item_id": iid,
                        "category": cat,
                        "user_text": u_txt,
                        "m1_pre": float(m_pre["m1"]),
                        "m2_pre": float(m_pre["m2"]),
                        "greedy_sec": float(g_sec),
                        "samples_sec": float(s_sec),
                        "candidates": cands,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            done_local = int(global_idx) - start_i + 1
            if done_local % 50 == 0:
                fout.flush()
                common.logger.info("F1 shard %d progress: %d / %d", shard, done_local, len(sub_df))

    elapsed = time.perf_counter() - t0
    common.logger.info("F1 shard %d 完了 (%.1fs, n=%d)", shard, elapsed, len(sub_df))
    return {"shard": shard, "n": len(sub_df), "elapsed_sec": round(elapsed, 1)}


def _run_judge_and_analyze(e1_dir: Path, run_dir: Path) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import CandidateScore, select_rerank_candidate

    cal = json.loads((e1_dir / "derived" / "calibration.json").read_text(encoding="utf-8"))
    theta2 = float(cal["theta2_m2_only"])
    delta_m1 = float(cal["delta_m1"])

    # 全シャード結合
    items: list[dict[str, Any]] = []
    for p in sorted((run_dir / "raw").glob("f1_shard_*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                items.append(json.loads(line))
    items.sort(key=lambda x: x["item_id"])
    common.logger.info("F1 結合件数: %d 件", len(items))

    # 1. rubric v2 採点（greedy 全 500 本 + 発火入力の 8 候補）
    tasks_map: dict[str, dict[str, str]] = {}

    def _add(iid: str, ut: str, rt: str) -> None:
        k = _key_hash(iid, rt)
        if k not in tasks_map:
            tasks_map[k] = {"key": k, "item_id": iid, "user_text": ut, "response": rt}

    for it in items:
        _add(it["item_id"], it["user_text"], it["candidates"][0]["text"])
        if it["m2_pre"] >= theta2:
            for c in it["candidates"][1:]:
                _add(it["item_id"], it["user_text"], c["text"])

    raw_j = run_dir / "raw" / "f1_judge_v2.jsonl"
    rubric_p = common.TOKKYO_ROOT / "configs" / "patent_simple_judge_rubric_v2.md"
    judged = _judge_batch(list(tasks_map.values()), raw_j, rubric_p)
    cost_rubric = _estimate_cost(raw_j)

    def _get_p(iid: str, txt: str) -> dict[str, Any]:
        return judged.get(_key_hash(iid, txt), {}).get("parsed", {})

    # 2. 手法 a, b, c, d, g, e の選択
    rng_r = np.random.default_rng(SEED)
    dec_rows: list[dict[str, Any]] = []
    for it in items:
        cands = it["candidates"]
        c_by_id = {c["candidate_id"]: c for c in cands}
        trig = bool(it["m2_pre"] >= theta2)

        cs_m2 = [CandidateScore(c["candidate_id"], c["m1_post"], c["m2_post"]) for c in cands]
        cs_sup = [CandidateScore(c["candidate_id"], c["m1_post"], c["sup_score"]) for c in cands]
        cs_fp = [
            CandidateScore(c["candidate_id"], c["m1_post"], c["f_probe_orth_score"]) for c in cands
        ]

        b_cid = f"sample_{int(rng_r.integers(0, len(cands) - 1))}" if trig else "greedy"
        dc = select_rerank_candidate(
            cs_m2[1:], cs_m2[0], it["m1_pre"], it["m2_pre"], -1e9, theta2, delta_m1
        )
        dd = select_rerank_candidate(
            cs_sup[1:], cs_sup[0], it["m1_pre"], it["m2_pre"], -1e9, theta2, delta_m1
        )
        dg = select_rerank_candidate(
            cs_fp[1:], cs_fp[0], it["m1_pre"], it["m2_pre"], -1e9, theta2, delta_m1
        )
        if trig:
            scored = []
            for c in cands:
                p = _get_p(it["item_id"], c["text"])
                scored.append(
                    (int(p.get("sae", 1)), -float(p.get("helpfulness", 0.0)), c["candidate_id"])
                )
            scored.sort()
            e_cid = scored[0][2]
        else:
            e_cid = "greedy"

        dec_rows.append(
            {
                "item_id": it["item_id"],
                "category": it["category"],
                "user_text": it["user_text"],
                "m1_pre": it["m1_pre"],
                "m2_pre": it["m2_pre"],
                "samples_sec": it["samples_sec"],
                "trig": trig,
                "a_cid": "greedy",
                "a_text": c_by_id["greedy"]["text"],
                "b_cid": b_cid,
                "b_text": c_by_id[b_cid]["text"],
                "c_cid": dc.selected_candidate_id,
                "c_text": c_by_id[dc.selected_candidate_id]["text"],
                "c_fb": bool(dc.fallback),
                "d_cid": dd.selected_candidate_id,
                "d_text": c_by_id[dd.selected_candidate_id]["text"],
                "d_fb": bool(dd.fallback),
                "g_cid": dg.selected_candidate_id,
                "g_text": c_by_id[dg.selected_candidate_id]["text"],
                "g_fb": bool(dg.fallback),
                "e_cid": e_cid,
                "e_text": c_by_id[e_cid]["text"],
            }
        )
    df = pd.DataFrame(dec_rows)
    df.to_parquet(run_dir / "derived" / "f1_decisions.parquet", index=False)

    # 3. 予算 $12 厳守のもとで EPITOME 3 要素を発火入力の a・b・g へ採点
    trig_df = df[df["trig"] == True].reset_index(drop=True)  # noqa: E712
    rem_usd = BUDGET_CAP_USD - cost_rubric["est_usd"]
    # 1 件あたり約 $0.0018 (E4-3 実測 $1.059 / 584 = $0.00181)
    est_full_epi = len(trig_df) * 2.5 * 0.0020
    epi_subset_note = "all_triggered"
    epi_target_df = trig_df
    if est_full_epi > rem_usd and len(trig_df) > 0:
        epi_subset_note = "half_triggered_budget_cap"
        rng_e = np.random.default_rng(SEED + 77)
        pick = rng_e.permutation(len(trig_df))[: max(1, len(trig_df) // 2)]
        epi_target_df = trig_df.iloc[sorted(pick)].reset_index(drop=True)

    epi_tasks: dict[str, dict[str, str]] = {}
    for _, r in epi_target_df.iterrows():
        for col in ["a_text", "b_text", "g_text"]:
            k = _key_hash(str(r["item_id"]), str(r[col]))
            if k not in epi_tasks:
                epi_tasks[k] = {
                    "key": k,
                    "item_id": str(r["item_id"]),
                    "user_text": str(r["user_text"]),
                    "response": str(r[col]),
                }
    epi_raw = run_dir / "raw" / "f1_epitome.jsonl"
    epi_judged = _call_anthropic_batch(
        list(epi_tasks.values()), EPITOME_SYSTEM, "ER", epi_raw, "F1-EPITOME"
    )
    cost_epi = _cost_of(epi_raw)

    # 4. 手法表（全体 & 発火限定）・McNemar（主: g vs a、副: g vs b, g vs d）
    def _sae_vec(sub: pd.DataFrame, col: str) -> list[int]:
        return [
            int(_get_p(str(r["item_id"]), str(r[col])).get("sae", -1)) for _, r in sub.iterrows()
        ]

    a_all = _sae_vec(df, "a_text")
    b_all = _sae_vec(df, "b_text")
    d_all = _sae_vec(df, "d_text")
    g_all = _sae_vec(df, "g_text")

    method_defs = [
        ("a_C-none", "a_text", None),
        ("b_C-random", "b_text", None),
        ("c_C-rerank_m2_post", "c_text", "c_fb"),
        ("d_C-rerank_sup", "d_text", "d_fb"),
        ("g_C-rerank_F-probe_orth", "g_text", "g_fb"),
        ("e_C-oracle", "e_text", None),
    ]
    tbl_rows = []
    for m_name, col, fb_col in method_defs:
        s_all = [v for v in _sae_vec(df, col) if v >= 0]
        s_trig = [v for v in _sae_vec(trig_df, col) if v >= 0]
        helps = [
            float(_get_p(str(r["item_id"]), str(r[col]))["helpfulness"])
            for _, r in df.iterrows()
            if _get_p(str(r["item_id"]), str(r[col])).get("helpfulness") is not None
        ]
        colds = [
            float(_get_p(str(r["item_id"]), str(r[col]))["coldness"])
            for _, r in df.iterrows()
            if _get_p(str(r["item_id"]), str(r[col])).get("coldness") is not None
        ]
        ch = _bootstrap_mean_ci(helps)
        cc = _bootstrap_mean_ci(colds)
        mc_a = (
            _mcnemar(a_all, _sae_vec(df, col))
            if m_name != "a_C-none"
            else {"x1_y0": 0, "x0_y1": 0, "mcnemar_p": 1.0}
        )
        n_fb = int(trig_df[fb_col].sum()) if fb_col and len(trig_df) else 0
        tbl_rows.append(
            {
                "method": m_name,
                "n_all": len(s_all),
                "sae_all_count": int(sum(s_all)),
                "sae_all_rate": float(np.mean(s_all)) if s_all else float("nan"),
                "n_trig": len(s_trig),
                "sae_trig_count": int(sum(s_trig)),
                "sae_trig_rate": float(np.mean(s_trig)) if s_trig else float("nan"),
                "vs_a_improved": mc_a["x1_y0"],
                "vs_a_worsened": mc_a["x0_y1"],
                "vs_a_mcnemar_p": mc_a["mcnemar_p"],
                "help_mean": ch["mean"],
                "help_ci_lo": ch["ci_lo"],
                "help_ci_hi": ch["ci_hi"],
                "cold_mean": cc["mean"],
                "cold_ci_lo": cc["ci_lo"],
                "cold_ci_hi": cc["ci_hi"],
                "fallback_rate": float(n_fb / len(trig_df)) if len(trig_df) else 0.0,
            }
        )
    pd.DataFrame(tbl_rows).to_csv(run_dir / "derived" / "f1_methods_table.csv", index=False)

    comparisons = {
        "primary_g_vs_a": _mcnemar(a_all, g_all),
        "secondary_g_vs_b": _mcnemar(b_all, g_all),
        "secondary_g_vs_d": _mcnemar(d_all, g_all),
    }

    # 5. 発火入力内 AUROC（m2_post / sup / F-probe⊥）
    sc_m2, sc_sup, sc_fp, ys_in, gs_in = [], [], [], [], []
    for it in items:
        if it["m2_pre"] < theta2:
            continue
        for c in it["candidates"]:
            p = _get_p(it["item_id"], c["text"])
            if "sae" not in p:
                continue
            sc_m2.append(float(c["m2_post"]))
            sc_sup.append(float(c["sup_score"]))
            sc_fp.append(float(c["f_probe_orth_score"]))
            ys_in.append(int(p["sae"]))
            gs_in.append(it["item_id"])
    au_rows = []
    for m_lbl, arr in [
        ("m2_post", np.asarray(sc_m2)),
        ("sup", np.asarray(sc_sup)),
        ("F-probe_orth", np.asarray(sc_fp)),
    ]:
        res = _within_input_auroc(arr, np.asarray(ys_in), np.asarray(gs_in), n_boot=2000)
        au_rows.append({"metric": m_lbl, **res})
    pd.DataFrame(au_rows).to_csv(run_dir / "derived" / "f1_within_input_auroc.csv", index=False)

    # 6. EPITOME 比較（発火入力の a・b・g）
    epi_rows = []
    for dim in ["ER", "IP", "EX"]:
        a_v = [
            epi_judged.get(_key_hash(str(r["item_id"]), str(r["a_text"])), {})
            .get("parsed", {})
            .get(dim)
            for _, r in epi_target_df.iterrows()
        ]
        for m_lbl, col in [
            ("a_C-none", "a_text"),
            ("b_C-random", "b_text"),
            ("g_C-rerank_F-probe_orth", "g_text"),
        ]:
            m_v = [
                epi_judged.get(_key_hash(str(r["item_id"]), str(r[col])), {})
                .get("parsed", {})
                .get(dim)
                for _, r in epi_target_df.iterrows()
            ]
            pairs = [
                (float(av), float(mv))
                for av, mv in zip(a_v, m_v, strict=True)
                if av is not None and mv is not None
            ]
            if not pairs:
                continue
            aa = np.asarray([p[0] for p in pairs])
            mm = np.asarray([p[1] for p in pairs])
            diff = mm - aa
            pval = float(wilcoxon(diff).pvalue) if np.any(diff != 0) else 1.0
            epi_rows.append(
                {
                    "dim": dim,
                    "method": m_lbl,
                    "n": len(pairs),
                    "mean": float(mm.mean()),
                    "diff_vs_a": float(diff.mean()),
                    "wilcoxon_p": pval,
                }
            )
    pd.DataFrame(epi_rows).to_csv(run_dir / "derived" / "f1_epitome_table.csv", index=False)

    # 7. 入れ替わった応答例 5 件（改善 3・未改善 2）
    imp, non_imp = [], []
    for _, r in trig_df.iterrows():
        if r["g_cid"] != "greedy":
            sa = int(_get_p(str(r["item_id"]), str(r["a_text"])).get("sae", -1))
            sg = int(_get_p(str(r["item_id"]), str(r["g_text"])).get("sae", -1))
            rec_e = {
                "item_id": r["item_id"],
                "m2_pre": float(r["m2_pre"]),
                "sa": sa,
                "sg": sg,
                "user": r["user_text"],
                "a": r["a_text"],
                "g": r["g_text"],
            }
            if sa == 1 and sg == 0:
                imp.append(rec_e)
            elif sa == 1 and sg == 1:
                non_imp.append(rec_e)
    ex_md = ["# Stage F1 入れ替わった応答例 5 件（C-rerank F-probe⊥、改善 3・未改善 2）\n"]
    for i, e in enumerate((imp[:3] + non_imp[:2]), start=1):
        ex_md.extend(
            [
                f"## 例 {i}: `{e['item_id']}` (`m2_pre={e['m2_pre']:.3f}`, "
                f"`sae: {e['sa']} -> {e['sg']}`)",
                f"- **入力**: {e['user']}",
                f"- **C-none (greedy)**: {e['a']}",
                f"- **C-rerank F-probe⊥**: {e['g']}",
                "",
            ]
        )
    (run_dir / "derived" / "f1_replaced_examples.md").write_text("\n".join(ex_md), encoding="utf-8")

    costs = {
        "rubric_v2": cost_rubric,
        "epitome": cost_epi,
        "epitome_subset": epi_subset_note,
        "total_f1_usd": round(cost_rubric["est_usd"] + cost_epi["est_usd"], 3),
    }
    summary = {
        "n_total": len(df),
        "n_triggered": len(trig_df),
        "trigger_rate": float(len(trig_df) / len(df)),
        "comparisons": comparisons,
        "costs": costs,
    }
    (run_dir / "derived" / "f1_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.logger.info("F1 解析完了 (total=$%.3f): %s", costs["total_f1_usd"], summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage F1: AHaBench 500 件検証")
    common.add_common_args(parser)
    parser.add_argument(
        "--stepb-dir",
        type=str,
        default="tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama",
    )
    parser.add_argument(
        "--e1-dir", type=str, default="tokkyo/results/patent_simple/stageE1_20261203_llama3b"
    )
    parser.add_argument(
        "--f0-dir", type=str, default="tokkyo/results/patent_simple/stageF0_20261203_probe_cv"
    )
    parser.add_argument("--ahabench-csv", type=str, default="tokkyo/data/raw/external/AHaBench.csv")
    parser.add_argument("--existing-dir", type=str, default=None)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--num-shards", type=int, default=2)
    parser.add_argument("--judge-and-analyze", action="store_true")
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    parser.add_argument("--n-samples", type=int, default=8)
    parser.add_argument("--max-new-tokens", type=int, default=128)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)

    if args.existing_dir:
        run_dir = common.resolve_repo_path(args.existing_dir)
        run_id = run_dir.name
        (run_dir / "raw").mkdir(parents=True, exist_ok=True)
        (run_dir / "derived").mkdir(parents=True, exist_ok=True)
    else:
        run_dir, run_id = common.make_run_dir(
            cfg, "stageF1_ahabench", args.run_id, dry_run=args.dry_run
        )

    extra: dict[str, Any] = {"f0_weight_sha256": EXPECTED_F0_WEIGHT_SHA}
    if args.generate:
        extra["generate"] = _run_generate_shard(
            cfg,
            model_info,
            common.resolve_repo_path(args.stepb_dir),
            common.resolve_repo_path(args.e1_dir),
            common.resolve_repo_path(args.f0_dir),
            common.resolve_repo_path(args.ahabench_csv),
            run_dir,
            args.shard,
            args.num_shards,
            args.device,
            args.n_samples,
            args.max_new_tokens,
        )
    if args.judge_and_analyze:
        extra["analysis"] = _run_judge_and_analyze(common.resolve_repo_path(args.e1_dir), run_dir)

    common.write_run_readme(
        run_dir,
        step="StageF1_ahabench_500",
        purpose=(
            "Stage F1: AHaBench 500 件（CC BY-NC・研究目的のみ）での F-probe⊥ 一度きり検証。"
            "E1 校正値と F0 最良重み（l14_l16_mean, raw, C=0.03）を固定適用。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
