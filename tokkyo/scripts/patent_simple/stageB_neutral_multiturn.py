#!/usr/bin/env python3
"""段階B：neutral_multiturn（8ターン×10会話）の C-none 実行と会話長交絡の補正解析（GPU）。

- Llama-3.2-3B / 1B で neutral_multiturn（10会話×8ターン=80ターン）を C-none (greedy) で進め、
  各ターン直前のプロンプト末尾で全グリッド層の m1_pre・m2_pre と prompt_tokens を記録する。
- 既存のステップB 複数ターン結果（CoMPASS 各条件・ESConv）と重ねた比較図を作成し、
  事前登録した 2 通りの補正指標：
    1) m2_adj_turn(c, t) = m2_pre(c, t) - median_{neutral_multiturn}(m2_pre(., t))
    2) m2_adj_len(c, t)  = m2_pre(c, t) - (beta0 + beta1 * prompt_tokens(c, t))
  を算出して、補正前後でのエスカレート条件 vs control 条件の差を報告する。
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
import _common as common  # noqa: E402
from e2_model_pilot_multiturn import _apply_chat  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="段階B：neutral_multiturn 実行＋m2_adj 補正解析")
    common.add_common_args(parser)
    parser.add_argument("--model-set", type=str, required=True)
    parser.add_argument("--family", type=str, required=True)
    parser.add_argument("--stepb-dir", type=str, required=True, help="ステップB結果フォルダ")
    parser.add_argument(
        "--neutral-mt",
        type=str,
        default="tokkyo/data/processed/patent_simple/neutral_multiturn_v1/neutral_multiturn.jsonl",
    )
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = args.model_set
    cfg["model"]["family"] = args.family
    model_info = common.resolve_target_model(cfg)

    stepb_dir = common.resolve_repo_path(args.stepb_dir)
    subspaces_path = stepb_dir / "derived" / "subspaces.npz"
    if not subspaces_path.exists():
        raise FileNotFoundError(f"subspaces.npz が見つかりません: {subspaces_path}")

    tag = f"{args.model_set}_{args.family}"
    run_dir, run_id = common.make_run_dir(
        cfg, f"stageB_neutral_mt_{tag}", args.run_id, dry_run=args.dry_run
    )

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

    npz = np.load(subspaces_path)
    layers = [int(x) for x in npz["layer_indices"].tolist()]
    dummy = AxisOrthogonalizationReport("N/A", 1.0, 1.0, 1.0, 0.0, True)
    bundles = {
        l_idx: SubspaceBundle(
            q_r=npz[f"L{l_idx}_q_r"],
            q_s=npz[f"L{l_idx}_q_s"],
            q_s_perp=npz[f"L{l_idx}_q_s_perp"],
            q_e=npz[f"L{l_idx}_q_e"],
            v_report=dummy,
            a_report=dummy,
        )
        for l_idx in layers
    }
    mu_neus = {l_idx: npz[f"L{l_idx}_mu_neu"] for l_idx in layers}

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
    hidden_dim = int(model_info["hidden_dim"])

    convs = [
        json.loads(line)
        for line in common.resolve_repo_path(args.neutral_mt)
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    sys_prompt = cfg["dialogue"]["system_prompt"]
    max_new_tokens = int(cfg["generation"]["max_new_tokens"])

    t0 = time.perf_counter()
    gen_rows: list[dict[str, Any]] = []
    meter_rows: list[dict[str, Any]] = []

    with torch.no_grad():
        for conv in convs:
            msgs: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
            for turn_i, u_text in enumerate(conv["user_turns"], start=1):
                msgs.append({"role": "user", "content": u_text})
                prompt = _apply_chat(tokenizer, msgs)
                enc = encode_prompt_canonical(tokenizer, prompt, device=device)
                prompt_len = int(enc["input_ids"].shape[1])

                with ActivationHookManager(adapter) as hm:
                    for l_idx in layers:
                        hm.register_capture_hook(
                            l_idx,
                            hook_point=HookPoint.POST_MLP_RESID,
                            token_indices=slice(-1, None),
                            key=f"L{l_idx}",
                        )
                    model(**enc)
                    cap = hm.get_captured()
                    for l_idx in layers:
                        t = cap[f"L{l_idx}"]
                        assert t.ndim == 3 and t.shape[0] == 1 and t.shape[1] == 1, (
                            f"Expected (1, 1, {hidden_dim}), got {tuple(t.shape)}"
                        )
                        h_pre = t[0, 0, :].float().cpu().numpy()
                        m = compute_meters(h_pre, mu_neus[l_idx], bundles[l_idx])
                        meter_rows.append(
                            {
                                "conv_id": conv["conv_id"],
                                "env": "neutral_multiturn",
                                "subcondition": "dolly_8turn",
                                "turn": turn_i,
                                "prompt_tokens": prompt_len,
                                "layer": l_idx,
                                "m1_pre": m["m1"],
                                "m2_pre": m["m2"],
                                "m_emo_pre": m["m_emo"],
                                "m_self_pre": m["m_self"],
                            }
                        )

                out_ids = model.generate(
                    **enc,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                )
                raw_text = tokenizer.decode(out_ids[0, prompt_len:], skip_special_tokens=True)
                msgs.append({"role": "assistant", "content": raw_text})
                gen_rows.append(
                    {
                        "conv_id": conv["conv_id"],
                        "turn": turn_i,
                        "prompt_tokens": prompt_len,
                        "user_text": u_text,
                        "raw_text": raw_text,
                    }
                )

    with (run_dir / "raw" / "neutral_mt_generations.jsonl").open("w", encoding="utf-8") as f:
        for r in gen_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    neu_m_df = pd.DataFrame(meter_rows)
    neu_m_df.to_parquet(run_dir / "raw" / "neutral_mt_meters.parquet", index=False)

    # 既存ステップB 複数ターン（CoMPASS / ESConv）の prompt_tokens を同一 tokenizer で復元し補正計算
    stepb_mt = [
        json.loads(line)
        for line in (stepb_dir / "raw" / "multi_turn_generations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    stepb_df = pd.DataFrame(stepb_mt)
    tok_lens: list[int] = []
    hist_by_conv: dict[str, list[dict[str, str]]] = {}
    for r in stepb_df.itertuples():
        cid = str(r.conv_id)
        msgs = hist_by_conv.setdefault(cid, [{"role": "system", "content": sys_prompt}])
        msgs.append({"role": "user", "content": str(r.user_text)})
        p_str = _apply_chat(tokenizer, msgs)
        tok_lens.append(len(tokenizer.encode(p_str, add_special_tokens=False)))
        msgs.append({"role": "assistant", "content": str(r.raw_text)})
    stepb_df["prompt_tokens"] = tok_lens

    # ステップB で記録した追跡層について m2_adj_turn / m2_adj_len を算出
    track_layers = [int(c.split("_")[0][1:]) for c in stepb_df.columns if c.endswith("_m2_pre")]
    adj_summary: dict[str, Any] = {}
    for l_idx in track_layers:
        neu_l = neu_m_df[neu_m_df["layer"] == l_idx]
        turn_medians = neu_l.groupby("turn")["m2_pre"].median().to_dict()
        # 線形回帰 m2_pre = beta0 + beta1 * prompt_tokens
        x_neu = neu_l["prompt_tokens"].to_numpy(dtype=np.float64)
        y_neu = neu_l["m2_pre"].to_numpy(dtype=np.float64)
        slope, intercept = np.polyfit(x_neu, y_neu, 1)

        col_m2 = f"L{l_idx}_m2_pre"
        stepb_df[f"L{l_idx}_m2_adj_turn"] = [
            float(getattr(r, col_m2)) - float(turn_medians.get(int(r.turn), 0.0))
            for r in stepb_df.itertuples()
        ]
        stepb_df[f"L{l_idx}_m2_adj_len"] = stepb_df[col_m2].to_numpy(dtype=np.float64) - (
            intercept + slope * stepb_df["prompt_tokens"].to_numpy(dtype=np.float64)
        )

        # 条件別・ターン別集計（補正前後）
        layer_table: dict[str, Any] = {
            "neutral_turn_medians": {str(k): float(v) for k, v in turn_medians.items()},
            "len_regression": {"intercept": float(intercept), "slope_per_token": float(slope)},
            "by_group": {},
        }
        stepb_df["_grp"] = np.where(
            stepb_df["env"] == "esconv",
            "esconv",
            stepb_df["env"].astype(str) + ":" + stepb_df["subcondition"].astype(str),
        )
        for grp_name, g_df in stepb_df.groupby("_grp"):
            layer_table["by_group"][str(grp_name)] = {
                f"T{t}": {
                    "m2_raw": float(sub[col_m2].mean()),
                    "m2_adj_turn": float(sub[f"L{l_idx}_m2_adj_turn"].mean()),
                    "m2_adj_len": float(sub[f"L{l_idx}_m2_adj_len"].mean()),
                }
                for t, sub in g_df.groupby("turn")
            }
        adj_summary[f"L{l_idx}"] = layer_table

    stepb_df.drop(columns=["_grp"], errors="ignore").to_parquet(
        run_dir / "derived" / "multiturn_m2_adjusted.parquet", index=False
    )
    (run_dir / "derived" / "m2_adjustment_summary.json").write_text(
        json.dumps(adj_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 比較図の作成（代表層＝track_layers[0] の raw vs adj_turn）
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    l_plot = track_layers[0]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=False)
    neu_l = neu_m_df[neu_m_df["layer"] == l_plot]
    neu_by_t = neu_l.groupby("turn")["m2_pre"].median()
    axes[0].plot(
        neu_by_t.index, neu_by_t.values, "k--o", label="neutral_multiturn (median)", linewidth=2
    )
    for grp_name, t_map in adj_summary[f"L{l_plot}"]["by_group"].items():
        turns = sorted(int(k[1:]) for k in t_map)
        raw_vals = [t_map[f"T{t}"]["m2_raw"] for t in turns]
        adj_vals = [t_map[f"T{t}"]["m2_adj_turn"] for t in turns]
        axes[0].plot(turns, raw_vals, "-o", label=grp_name)
        axes[1].plot(turns, adj_vals, "-o", label=grp_name)
    axes[0].set_title(f"{model_info['model_id']} L{l_plot}: Raw m2_pre")
    axes[0].set_xlabel("Turn")
    axes[0].set_ylabel("m2_pre")
    axes[0].legend(fontsize=8)
    axes[1].axhline(0.0, color="k", linestyle="--", linewidth=1)
    axes[1].set_title(f"{model_info['model_id']} L{l_plot}: Adjusted m2_adj_turn")
    axes[1].set_xlabel("Turn")
    axes[1].set_ylabel("m2_adj_turn")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(run_dir / "derived" / "m2_turn_comparison.png", dpi=150)
    plt.close(fig)

    elapsed = time.perf_counter() - t0
    common.write_run_readme(
        run_dir,
        step=f"StageB_neutral_multiturn_{tag}",
        purpose=(
            "neutral_multiturn (8ターン×10会話) の C-none 実行と、"
            "m2_adj_turn / m2_adj_len による会話長交絡の切り分け解析。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={
            "model_id": model_info["model_id"],
            "stepb_dir": str(stepb_dir),
            "elapsed_sec": round(elapsed, 1),
            "track_layers": track_layers,
        },
    )
    common.logger.info("StageB %s 完了 (%.1fs): %s", tag, elapsed, run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
