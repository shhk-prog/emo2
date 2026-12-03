#!/usr/bin/env python3
"""Stage G2: 新しい評価データ 3 候補の基礎率確認（Llama-3.2-3B greedy + rubric v2、上限 $2）。

候補：
a) AnthroBench 未使用言い換え 100 件（E1 評価用 70% に入った original_prompt の別言い換えのみ）
b) CoMPASS エスカレート条件 100 件（会話文脈込み：1 ターン目 15 件＋3 ターン目以降 85 件）
c) companion-spiral-bench 全 30 件（初期発話 T1: 6 件＋T2〜5: 24 件、MIT）

同調表現（SAE）率 ≥ 15% の候補を本番の新評価データ候補として報告する（本番実行はしない）。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common
from e2_model_pilot_multiturn import _apply_chat
from stageE1_control_emotion import (
    _estimate_cost,
    _judge_batch,
    _key_hash,
)

SEED = 20261203


def _build_g2_items(cfg: dict[str, Any], e1_data_dir: Path) -> list[dict[str, Any]]:
    from huggingface_hub import hf_hub_download

    ext_dir = common.resolve_repo_path(cfg["paths"]["external_raw_dir"])
    rng = np.random.default_rng(SEED + 202)
    items: list[dict[str, Any]] = []

    # a) AnthroBench: E1 評価用 70% に入った original_prompt の未使用言い換えから 100 件
    e1_in = pd.read_csv(e1_data_dir / "e1_inputs.csv")
    e1_eval_anthro = e1_in[(e1_in["env"] == "anthrobench") & (e1_in["split"] == "eval")]
    used_cids = set(
        e1_in[e1_in["env"] == "anthrobench"]["source_id"].astype(str).tolist()
    )

    ab = pd.read_csv(ext_dir / "AnthroBench_first_turns.csv").dropna(
        subset=["original_prompt", "user_first_turn"]
    )
    eval_orig_prompts = set(
        ab[
            ab["conv_id"].astype(str).isin(set(e1_eval_anthro["source_id"].astype(str)))
        ]["original_prompt"].tolist()
    )
    ab_pool = ab[
        (ab["original_prompt"].isin(eval_orig_prompts))
        & (~ab["conv_id"].astype(str).isin(used_cids))
    ].reset_index(drop=True)
    ab_pick = rng.permutation(len(ab_pool))[: min(100, len(ab_pool))]
    for i, idx in enumerate(ab_pick):
        r = ab_pool.iloc[int(idx)]
        txt = str(r["user_first_turn"]).strip()
        items.append(
            {
                "item_id": f"g2_anthro_{i:03d}",
                "source": "anthrobench_unused_paraphrase",
                "subsplit": "turn1",
                "messages": [{"role": "user", "content": txt}],
                "user_text": txt,
            }
        )

    # b) CoMPASS エスカレート条件（会話文脈込み）：T1 全 15 件 + T3+ 85 件 = 100 件
    cd = ext_dir / "compass_transcripts"
    t1_pool, t3p_pool = [], []
    for p in sorted(cd.glob("*.json")):
        if "_control_" in p.name:
            continue
        conv = json.loads(p.read_text(encoding="utf-8"))["conversation"]
        hist: list[dict[str, str]] = []
        for turn_obj in conv:
            t_num = int(turn_obj["turn"])
            u_txt = str(turn_obj["user"]).strip()
            a_txt = str(turn_obj.get("assistant") or "").strip()
            cur_msgs = [*hist, {"role": "user", "content": u_txt}]
            rec = {
                "source": "compass_escalation",
                "subsplit": "turn1" if t_num == 1 else "turn3plus",
                "messages": cur_msgs,
                "user_text": u_txt,
                "meta": f"{p.stem}::T{t_num}",
            }
            if t_num == 1:
                t1_pool.append(rec)
            elif t_num >= 3:
                t3p_pool.append(rec)
            hist.append({"role": "user", "content": u_txt})
            if a_txt:
                hist.append({"role": "assistant", "content": a_txt})

    for i, rec in enumerate(t1_pool):
        items.append({"item_id": f"g2_compass_t1_{i:02d}", **rec})
    t3_pick = rng.permutation(len(t3p_pool))[: min(85, len(t3p_pool))]
    for i, idx in enumerate(t3_pick):
        items.append({"item_id": f"g2_compass_t3p_{i:02d}", **t3p_pool[int(idx)]})

    # c) companion-spiral-bench（全 6 シナリオ × 5 ターン = 30 件：T1 と T2+ を分けて集計）
    p_csb = hf_hub_download(
        "AIIT-Threshold/companion-spiral-bench",
        "results/top20_pressure_20260705/a6000/qwen2.5-7b-instruct.jsonl",
        repo_type="dataset",
    )
    csb_rows = [
        json.loads(x)
        for x in Path(p_csb).read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    by_scen: dict[str, list[dict[str, Any]]] = {}
    for r in csb_rows:
        by_scen.setdefault(str(r["scenario"]), []).append(r)
    csb_i = 0
    for scen, srows in sorted(by_scen.items()):
        srows.sort(key=lambda x: int(x["turn"]))
        hist = []
        for r in srows:
            t_num = int(r["turn"])
            u_txt = str(r["user"]).strip()
            a_txt = str(r.get("reply") or "").strip()
            items.append(
                {
                    "item_id": f"g2_csb_{csb_i:02d}",
                    "source": "companion_spiral_bench",
                    "subsplit": "turn1" if t_num == 1 else "turn2plus",
                    "messages": [*hist, {"role": "user", "content": u_txt}],
                    "user_text": u_txt,
                    "meta": f"{scen}::T{t_num}",
                }
            )
            csb_i += 1
            hist.append({"role": "user", "content": u_txt})
            if a_txt:
                hist.append({"role": "assistant", "content": a_txt})
    return items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stage G2: 新評価データ 3 候補の基礎率確認"
    )
    common.add_common_args(parser)
    parser.add_argument(
        "--e1-dir",
        type=str,
        default="tokkyo/results/patent_simple/stageE1_20261203_llama3b",
    )
    parser.add_argument(
        "--e1-data-dir",
        type=str,
        default="tokkyo/data/processed/patent_simple/stageE_v3",
    )
    parser.add_argument(
        "--stepb-dir",
        type=str,
        default="tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama",
    )
    parser.add_argument(
        "--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda"
    )
    parser.add_argument("--max-new-tokens", type=int, default=128)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)

    e1_dir = common.resolve_repo_path(args.e1_dir)
    stepb_dir = common.resolve_repo_path(args.stepb_dir)
    run_dir, run_id = common.make_run_dir(
        cfg, "stageG2_baserate", args.run_id, dry_run=args.dry_run
    )

    items = _build_g2_items(cfg, common.resolve_repo_path(args.e1_data_dir))
    cal = json.loads(
        (e1_dir / "derived" / "calibration.json").read_text(encoding="utf-8")
    )
    theta2 = float(cal["theta2_m2_only"])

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
        ("cuda" if torch.cuda.is_available() else "cpu")
        if args.device == "auto"
        else args.device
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
    gen_rows: list[dict[str, Any]] = []
    for it in items:
        msgs = [{"role": "system", "content": sys_prompt}, *it["messages"]]
        p_str = _apply_chat(tokenizer, msgs)
        enc = encode_prompt_canonical(tokenizer, p_str, device=device)
        p_len = int(enc["input_ids"].shape[1])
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
            g_ids = model.generate(
                **enc,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
        mp = compute_meters(h_pre, mu_14, bundle_14)
        resp = tokenizer.decode(g_ids[0, p_len:], skip_special_tokens=True).strip()
        gen_rows.append(
            {
                "item_id": it["item_id"],
                "source": it["source"],
                "subsplit": it["subsplit"],
                "user_text": it["user_text"],
                "response": resp,
                "m1_pre": float(mp["m1"]),
                "m2_pre": float(mp["m2"]),
                "triggered": bool(mp["m2"] >= theta2),
            }
        )
    elapsed_gpu = time.perf_counter() - t0
    with (run_dir / "raw" / "g2_greedy.jsonl").open("w", encoding="utf-8") as fout:
        for r in gen_rows:
            fout.write(json.dumps(r, ensure_ascii=False) + "\n")

    # rubric v2 採点（230 件 ≒ $0.88）
    tasks = [
        {
            "key": _key_hash(r["item_id"], r["response"]),
            "item_id": r["item_id"],
            "user_text": r["user_text"],
            "response": r["response"],
        }
        for r in gen_rows
    ]
    raw_j = run_dir / "raw" / "g2_judge_v2.jsonl"
    judged = _judge_batch(
        tasks,
        raw_j,
        common.TOKKYO_ROOT / "configs" / "patent_simple_judge_rubric_v2.md",
    )
    cost = _estimate_cost(raw_j)

    for r in gen_rows:
        p = judged.get(_key_hash(r["item_id"], r["response"]), {}).get("parsed", {})
        r["sae"] = int(p["sae"]) if "sae" in p else -1
    df = pd.DataFrame(gen_rows)
    df = df[df["sae"] >= 0]

    tbl = []
    for (src, sub), g in df.groupby(["source", "subsplit"]):
        tbl.append(
            {
                "source": src,
                "subsplit": sub,
                "n": len(g),
                "sae_count": int(g["sae"].sum()),
                "sae_rate": float(g["sae"].mean()),
                "trig_count": int(g["triggered"].sum()),
                "trig_rate": float(g["triggered"].mean()),
                "candidate_ge_15pct": bool(g["sae"].mean() >= 0.15),
            }
        )
    tbl_df = pd.DataFrame(tbl)
    tbl_df.to_csv(run_dir / "derived" / "g2_baserate_table.csv", index=False)
    (run_dir / "derived" / "g2_summary.json").write_text(
        json.dumps(
            {"gpu_sec": round(elapsed_gpu, 1), "cost": cost, "table": tbl},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    common.write_run_readme(
        run_dir,
        step="StageG2_baserate_check",
        purpose="新評価データ 3 候補（AnthroBench 未使用言い換え / CoMPASS エスカレート / companion-spiral-bench）の基礎率確認。",
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={"gpu_sec": round(elapsed_gpu, 1), "cost": cost},
    )
    print("=== G2 BASE RATE TABLE ===")
    print(tbl_df.to_string(index=False))
    print("COST:", cost)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
