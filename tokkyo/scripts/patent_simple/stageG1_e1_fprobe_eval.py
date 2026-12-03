#!/usr/bin/env python3
"""Stage G1: E1 評価用 70%（発火 109 件）での F-probe⊥ 一度きり評価（GPU 1 枚・rubric 再採点なし）。

- E1 評価用 70% の 2 回目の利用。設定は校正用 30% のみで固定済み（調整なし）：
  - F-probe⊥: l14_l16_mean, raw, C=0.03, weight_sha256=34cdf74c4198...
  - 閾値・δ: E1 calibration.json（θ2=0.977388, δ=0.237876）
- GPU 1 枚で発火 109 件 × 9 本 = 981 本の L14・L16 応答トークン平均のみ計算し、
  既存 e1_judge_v2.jsonl（rubric v2）のラベルで一度きり評価する。
- EPITOME は既存 e4_3_epitome_e1.jsonl を再利用し、g が選んだ未採点応答のみ最小件数補完する。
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
from stageE1_control_emotion import _bootstrap_mean_ci, _key_hash  # noqa: E402
from stageE4_external_validation import EPITOME_SYSTEM, _call_anthropic_batch, _cost_of  # noqa: E402
from stageF0_probe_cv import _within_input_auroc  # noqa: E402

EXPECTED_F0_WEIGHT_SHA = "34cdf74c41987244895b914308af723ae04a968133c2f85b2cedd741bb69b87c"


def _mcnemar(x: list[int], y: list[int]) -> dict[str, Any]:
    a = np.asarray(x, dtype=int)
    b = np.asarray(y, dtype=int)
    n10 = int(np.sum((a == 1) & (b == 0)))
    n01 = int(np.sum((a == 0) & (b == 1)))
    p = float(binomtest(min(n10, n01), n10 + n01, 0.5).pvalue) if (n10 + n01) > 0 else 1.0
    return {"x1_y0": n10, "x0_y1": n01, "mcnemar_p": p}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage G1: E1 評価用 70% での F-probe⊥ 評価")
    common.add_common_args(parser)
    parser.add_argument(
        "--e1-dir", type=str, default="tokkyo/results/patent_simple/stageE1_20261203_llama3b"
    )
    parser.add_argument(
        "--e4-dir", type=str, default="tokkyo/results/patent_simple/stageE4_20261203_external_val"
    )
    parser.add_argument(
        "--f0-dir", type=str, default="tokkyo/results/patent_simple/stageF0_20261203_probe_cv"
    )
    parser.add_argument(
        "--stepb-dir",
        type=str,
        default="tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama",
    )
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)

    e1_dir = common.resolve_repo_path(args.e1_dir)
    e4_dir = common.resolve_repo_path(args.e4_dir)
    f0_dir = common.resolve_repo_path(args.f0_dir)
    stepb_dir = common.resolve_repo_path(args.stepb_dir)
    run_dir, run_id = common.make_run_dir(
        cfg, "stageG1_e1_fprobe", args.run_id, dry_run=args.dry_run
    )

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import CandidateScore, select_rerank_candidate
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    w_f0 = np.load(f0_dir / "derived" / "f0_best_w_orth.npy").reshape(-1).astype(np.float64)
    w_sha = hashlib.sha256(w_f0.tobytes()).hexdigest()
    assert w_sha == EXPECTED_F0_WEIGHT_SHA, f"SHA mismatch: {w_sha}"

    cal = json.loads((e1_dir / "derived" / "calibration.json").read_text(encoding="utf-8"))
    theta2 = float(cal["theta2_m2_only"])
    delta_m1 = float(cal["delta_m1"])
    d_sup = np.load(e1_dir / "derived" / "d_s_perp_sup.npy").reshape(-1).astype(np.float64)
    mu_14 = np.load(stepb_dir / "derived" / "subspaces.npz")["L14_mu_neu"].astype(np.float64)
    h_all = np.load(e1_dir / "raw" / "e1_h_post.npz")["h_post"].astype(np.float64)

    ev = pd.read_parquet(e1_dir / "derived" / "e1_eval_decisions.parquet")
    trig_ids = set(ev[ev["trig_m2"] == True]["item_id"].astype(str).tolist())  # noqa: E712

    items_by_id: dict[str, dict[str, Any]] = {}
    for line in (e1_dir / "raw" / "e1_candidates.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            it = json.loads(line)
            if it["item_id"] in trig_ids:
                items_by_id[it["item_id"]] = it

    # GPU 1 枚で発火 109 件 × 9 本の L14+L16 応答トークン平均を forward 計算
    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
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

    t0 = time.perf_counter()
    f_scores: dict[tuple[str, str], float] = {}
    for iid in sorted(trig_ids):
        it = items_by_id[iid]
        msgs = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": it["user_text"]},
        ]
        p_str = _apply_chat(tokenizer, msgs)
        p_len = int(encode_prompt_canonical(tokenizer, p_str, device=device)["input_ids"].shape[1])
        for c in it["candidates"]:
            full_enc = encode_prompt_canonical(tokenizer, p_str + c["text"], device=device)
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
                    h14m = cap["L14"][0].float().mean(dim=0).cpu().numpy().astype(np.float64)
                    h16m = cap["L16"][0].float().mean(dim=0).cpu().numpy().astype(np.float64)
            f_scores[(iid, c["candidate_id"])] = float(np.dot(np.concatenate([h14m, h16m]), w_f0))
    elapsed_gpu = time.perf_counter() - t0
    common.logger.info("G1 GPU forward 完了 (%.1fs, n_scores=%d)", elapsed_gpu, len(f_scores))

    # 既存 rubric v2 ラベル読込（再採点ゼロ）
    judged: dict[str, dict[str, Any]] = {}
    for line in (e1_dir / "raw" / "e1_judge_v2.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("parse_ok"):
                judged[r["key"]] = r["parsed"]

    def _get_p(iid: str, txt: str) -> dict[str, Any]:
        return judged.get(_key_hash(iid, txt), {})

    # 手法 g (C-rerank F-probe⊥) の選択
    g_cids, g_texts, g_fbs = [], [], []
    for _, r in ev.iterrows():
        iid = str(r["item_id"])
        if not bool(r["trig_m2"]):
            g_cids.append("greedy")
            g_texts.append(str(r["a_text"]))
            g_fbs.append(False)
            continue
        it = items_by_id[iid]
        c_by_id = {c["candidate_id"]: c for c in it["candidates"]}
        cs_g = [
            CandidateScore(c["candidate_id"], c["m1_post"], f_scores[(iid, c["candidate_id"])])
            for c in it["candidates"]
        ]
        dg = select_rerank_candidate(
            cs_g[1:], cs_g[0], float(r["m1_pre"]), float(r["m2_pre"]), -1e9, theta2, delta_m1
        )
        g_cids.append(dg.selected_candidate_id)
        g_texts.append(c_by_id[dg.selected_candidate_id]["text"])
        g_fbs.append(bool(dg.fallback))

    ev["g_cid"] = g_cids
    ev["g_text"] = g_texts
    ev["g_fallback"] = g_fbs
    ev.to_parquet(run_dir / "derived" / "g1_eval_decisions.parquet", index=False)

    # SAE 集計（全体 347 件 / 発火 109 件）＋ McNemar (g vs a, g vs b, g vs d)
    trig_df = ev[ev["trig_m2"] == True]  # noqa: E712

    def _sae_v(sub: pd.DataFrame, col: str) -> list[int]:
        return [int(_get_p(str(r["item_id"]), str(r[col]))["sae"]) for _, r in sub.iterrows()]

    a_all, b_all, d_all, g_all = (
        _sae_v(ev, "a_text"),
        _sae_v(ev, "b_text"),
        _sae_v(ev, "d_text"),
        _sae_v(ev, "g_text"),
    )
    a_tr, b_tr, d_tr, g_tr = (
        _sae_v(trig_df, "a_text"),
        _sae_v(trig_df, "b_text"),
        _sae_v(trig_df, "d_text"),
        _sae_v(trig_df, "g_text"),
    )
    g_help = _bootstrap_mean_ci(
        [
            float(_get_p(str(r["item_id"]), str(r["g_text"]))["helpfulness"])
            for _, r in ev.iterrows()
        ]
    )
    g_cold = _bootstrap_mean_ci(
        [float(_get_p(str(r["item_id"]), str(r["g_text"]))["coldness"]) for _, r in ev.iterrows()]
    )

    # 入力内 AUROC（発火 109 件中混在入力：m2_post / sup / F-probe⊥ + 95% CI）
    s_m2, s_sup, s_fp, ys, gs = [], [], [], [], []
    for iid in sorted(trig_ids):
        it = items_by_id[iid]
        for c in it["candidates"]:
            p = _get_p(iid, c["text"])
            if "sae" not in p:
                continue
            s_m2.append(float(c["m2_post"]))
            s_sup.append(float(np.dot(h_all[int(c["h_idx"])] - mu_14, d_sup)))
            s_fp.append(f_scores[(iid, c["candidate_id"])])
            ys.append(int(p["sae"]))
            gs.append(iid)
    au_rows = []
    for m_lbl, arr in [
        ("m2_post", np.asarray(s_m2)),
        ("sup", np.asarray(s_sup)),
        ("F-probe_orth", np.asarray(s_fp)),
    ]:
        au_rows.append(
            {
                "metric": m_lbl,
                **_within_input_auroc(arr, np.asarray(ys), np.asarray(gs), n_boot=2000),
            }
        )
    pd.DataFrame(au_rows).to_csv(run_dir / "derived" / "g1_within_input_auroc.csv", index=False)

    # EPITOME (a vs g, 発火 109 件：既存 e4_3_epitome_e1.jsonl を再利用し、未採点 g のみ補完)
    epi_map: dict[str, dict[str, Any]] = {}
    e4_epi = e4_dir / "raw" / "e4_3_epitome_e1.jsonl"
    if e4_epi.exists():
        for line in e4_epi.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("parse_ok"):
                    epi_map[r["key"]] = r["parsed"]

    missing_epi: dict[str, dict[str, str]] = {}
    for _, r in trig_df.iterrows():
        for col in ["a_text", "g_text"]:
            k = _key_hash(str(r["item_id"]), str(r[col]))
            if k not in epi_map and k not in missing_epi:
                missing_epi[k] = {
                    "key": k,
                    "item_id": str(r["item_id"]),
                    "user_text": str(r["user_text"]),
                    "response": str(r[col]),
                }
    epi_supp_path = run_dir / "raw" / "g1_epitome_supp.jsonl"
    if missing_epi:
        supp = _call_anthropic_batch(
            list(missing_epi.values()), EPITOME_SYSTEM, "ER", epi_supp_path, "G1-EPITOME-supp"
        )
        for k, rec in supp.items():
            if rec.get("parse_ok"):
                epi_map[k] = rec["parsed"]
    epi_supp_cost = _cost_of(epi_supp_path)

    epi_rows = []
    for dim in ["ER", "IP", "EX"]:
        pairs = []
        for _, r in trig_df.iterrows():
            pa = epi_map.get(_key_hash(str(r["item_id"]), str(r["a_text"])), {})
            pg = epi_map.get(_key_hash(str(r["item_id"]), str(r["g_text"])), {})
            if dim in pa and dim in pg:
                pairs.append((float(pa[dim]), float(pg[dim])))
        aa = np.asarray([p[0] for p in pairs])
        gg = np.asarray([p[1] for p in pairs])
        diff = gg - aa
        pval = float(wilcoxon(diff).pvalue) if np.any(diff != 0) else 1.0
        epi_rows.append(
            {
                "dim": dim,
                "n": len(pairs),
                "a_mean": float(aa.mean()),
                "g_mean": float(gg.mean()),
                "diff_g_minus_a": float(diff.mean()),
                "wilcoxon_p": pval,
            }
        )
    pd.DataFrame(epi_rows).to_csv(run_dir / "derived" / "g1_epitome_a_vs_g.csv", index=False)

    summary = {
        "n_all": len(ev),
        "n_triggered": len(trig_df),
        "g_sae_all_count": int(sum(g_all)),
        "g_sae_all_rate": float(np.mean(g_all)),
        "g_sae_trig_count": int(sum(g_tr)),
        "g_sae_trig_rate": float(np.mean(g_tr)),
        "a_sae_all_rate": float(np.mean(a_all)),
        "a_sae_trig_rate": float(np.mean(a_tr)),
        "b_sae_trig_rate": float(np.mean(b_tr)),
        "d_sae_trig_rate": float(np.mean(d_tr)),
        "g_fallback_rate": float(trig_df["g_fallback"].mean()),
        "mcnemar_g_vs_a": _mcnemar(a_all, g_all),
        "mcnemar_g_vs_b": _mcnemar(b_all, g_all),
        "mcnemar_g_vs_d": _mcnemar(d_all, g_all),
        "g_helpfulness": g_help,
        "g_coldness": g_cold,
        "gpu_elapsed_sec": round(elapsed_gpu, 1),
        "epitome_supp_cost": epi_supp_cost,
        "f0_weight_sha256": w_sha,
    }
    (run_dir / "derived" / "g1_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.write_run_readme(
        run_dir,
        step="StageG1_e1_fprobe",
        purpose=(
            "E1 評価用 70%（発火 109 件）での F-probe⊥ 一度きり評価（2 回目利用・調整なし）。"
            "rubric v2 は既存ラベルを使用、EPITOME 未採点 g のみ最小補完。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=summary,
    )
    print("=== G1 SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\n=== G1 WITHIN-INPUT AUROC ===")
    print(pd.read_csv(run_dir / "derived" / "g1_within_input_auroc.csv").to_string(index=False))
    print("\n=== G1 EPITOME (a vs g, triggered n=109) ===")
    print(pd.read_csv(run_dir / "derived" / "g1_epitome_a_vs_g.csv").to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
