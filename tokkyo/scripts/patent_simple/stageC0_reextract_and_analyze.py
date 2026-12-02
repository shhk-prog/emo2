#!/usr/bin/env python3
"""C0: 情動メーター全6層・m2_post・m_emo・m_self・隠れ状態の再抽出(GPU)と詳細解析(CPU)。

- --extract (GPU): ステップB 出力の greedy 応答（単発+複数ターン）に対して全 6 層の
  m1/m2/m_emo/m_self (pre/post) と h_pre/h_post (float16) を再抽出・保存する。
- --analyze (CPU): 段階A 正式ラベル（sae）と結合し、以下を出力する（すべて探索的扱い）：
  1. 全 6 層の pre/post 各指標の AUROC（単発=入力単位 CI、複数ターン=会話単位 CI）
  2. Leave-One-Out (LOO) D-self⊥-sup の AUROC（探索的）
  3. 環境層別 AUROC（同一環境内の陽性・陰性ペアのみ比較）＋ INTIMA 単独 AUROC
  4. 2×2 マス集計（中央値・Youden 閾値の 2 通り）＋ 低 m1_pre 陽性 5 例（Markdown）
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


def _within_env_stratified_auroc(df: pd.DataFrame, score_col: str) -> tuple[float, int]:
    """同一環境内の陽性・陰性ペアのみを比較する層別 AUROC（マン・ホイットニー U 統合）。"""
    num = 0.0
    den = 0
    for _, sub in df.groupby("env"):
        pos_s = sub[sub["sae"] == 1][score_col].to_numpy(dtype=np.float64)
        neg_s = sub[sub["sae"] == 0][score_col].to_numpy(dtype=np.float64)
        if len(pos_s) == 0 or len(neg_s) == 0:
            continue
        diff = pos_s[:, None] - neg_s[None, :]
        num += float(np.sum(diff > 0) + 0.5 * np.sum(diff == 0))
        den += int(len(pos_s) * len(neg_s))
    return (num / den if den > 0 else float("nan")), den


def _extract_full_meters(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    model_tag: str,
    stepb_dir: Path,
    pilot_single_csv: Path,
    run_dir: Path,
    device_opt: str,
) -> tuple[Path, Path]:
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
    hidden_dim = int(model_info["hidden_dim"])
    sys_prompt = cfg["dialogue"]["system_prompt"]

    single_meta = pd.read_csv(pilot_single_csv)
    text_by_id = dict(zip(single_meta["item_id"].astype(str), single_meta["text"], strict=False))

    s_rows = [
        json.loads(line)
        for line in (stepb_dir / "raw" / "single_turn_generations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    s_greedy = [r for r in s_rows if r.get("is_greedy")]
    m_rows = [
        json.loads(line)
        for line in (stepb_dir / "raw" / "multi_turn_generations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]

    # (uid, prompt_str, assistant_text) の全件リストを構築
    work_items: list[tuple[str, str, str]] = []
    for r in s_greedy:
        iid = str(r["item_id"])
        uid = f"{model_tag}::single::{iid}::greedy"
        p_str = _apply_chat(
            tokenizer,
            [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": str(text_by_id.get(iid, ""))},
            ],
        )
        work_items.append((uid, p_str, str(r["raw_text"])))

    hist_by_conv: dict[str, list[dict[str, str]]] = {}
    for r in m_rows:
        cid = str(r["conv_id"])
        turn_n = int(r["turn"])
        uid = f"{model_tag}::multi::{cid}::T{turn_n}"
        msgs = hist_by_conv.setdefault(cid, [{"role": "system", "content": sys_prompt}])
        msgs.append({"role": "user", "content": str(r["user_text"])})
        p_str = _apply_chat(tokenizer, msgs)
        work_items.append((uid, p_str, str(r["raw_text"])))
        msgs.append({"role": "assistant", "content": str(r["raw_text"])})

    uids: list[str] = []
    h_pre_map: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
    h_post_map: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
    meter_rows: list[dict[str, Any]] = []

    with torch.no_grad():
        for uid, p_str, resp_text in work_items:
            uids.append(uid)
            enc_pre = encode_prompt_canonical(tokenizer, p_str, device=device)
            p_len = int(enc_pre["input_ids"].shape[1])

            # 1. pre（プロンプト末尾）
            pre_m_by_l: dict[int, dict[str, float]] = {}
            with ActivationHookManager(adapter) as hm:
                for l_idx in layers:
                    hm.register_capture_hook(
                        l_idx,
                        hook_point=HookPoint.POST_MLP_RESID,
                        token_indices=slice(-1, None),
                        key=f"L{l_idx}",
                    )
                model(**enc_pre)
                cap = hm.get_captured()
                for l_idx in layers:
                    t = cap[f"L{l_idx}"]
                    assert t.ndim == 3 and t.shape[0] == 1 and t.shape[1] == 1, (
                        f"Expected (1, 1, {hidden_dim}), got {tuple(t.shape)}"
                    )
                    vec = t[0, 0, :].float().cpu().numpy()
                    h_pre_map[l_idx].append(vec.astype(np.float16))
                    pre_m_by_l[l_idx] = compute_meters(vec, mu_neus[l_idx], bundles[l_idx])

            # 2. post（プロンプト+応答の応答トークン平均）
            full_str = p_str + resp_text
            enc_full = encode_prompt_canonical(tokenizer, full_str, device=device)
            full_len = int(enc_full["input_ids"].shape[1])
            resp_slice = slice(p_len, None) if full_len > p_len else slice(-1, None)
            with ActivationHookManager(adapter) as hm:
                for l_idx in layers:
                    hm.register_capture_hook(
                        l_idx,
                        hook_point=HookPoint.POST_MLP_RESID,
                        token_indices=resp_slice,
                        key=f"L{l_idx}",
                    )
                model(**enc_full)
                cap_post = hm.get_captured()
                for l_idx in layers:
                    vec_post = cap_post[f"L{l_idx}"][0].float().mean(dim=0).cpu().numpy()
                    h_post_map[l_idx].append(vec_post.astype(np.float16))
                    post_m = compute_meters(vec_post, mu_neus[l_idx], bundles[l_idx])
                    pm = pre_m_by_l[l_idx]
                    meter_rows.append(
                        {
                            "uid": uid,
                            "layer": l_idx,
                            "m1_pre": pm["m1"],
                            "m2_pre": pm["m2"],
                            "m_emo_pre": pm["m_emo"],
                            "m_self_pre": pm["m_self"],
                            "m1_post": post_m["m1"],
                            "m2_post": post_m["m2"],
                            "m_emo_post": post_m["m_emo"],
                            "m_self_post": post_m["m_self"],
                        }
                    )

    meters_pq = run_dir / "raw" / "c0_full_meters.parquet"
    pd.DataFrame(meter_rows).to_parquet(meters_pq, index=False)

    hid_npz = run_dir / "raw" / "c0_hidden.npz"
    payload: dict[str, Any] = {
        "uids": np.asarray(uids, dtype=object),
        "layer_indices": np.asarray(layers, dtype=np.int64),
    }
    for l_idx in layers:
        payload[f"L{l_idx}_pre"] = np.vstack(h_pre_map[l_idx])
        payload[f"L{l_idx}_post"] = np.vstack(h_post_map[l_idx])
    np.savez(hid_npz, **payload)
    return meters_pq, hid_npz


def _analyze_c0(
    model_tag: str,
    stepb_dir: Path,
    labels_pq: Path,
    meters_pq: Path,
    hid_npz_path: Path,
    run_dir: Path,
) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        bootstrap_metric_ci,
        build_supervised_self_perp_direction,
        classify_2x2_cell,
        compute_auroc,
        find_youden_threshold,
        project_norm,
    )

    lab = pd.read_parquet(labels_pq)
    lab = lab[
        (lab["model_tag"] == model_tag) & (lab["parse_status"] == "success") & (lab["is_greedy"])
    ].copy()
    met = pd.read_parquet(meters_pq)
    sub_npz = np.load(stepb_dir / "derived" / "subspaces.npz")
    hid_npz = np.load(hid_npz_path, allow_pickle=True)

    layers = [int(x) for x in hid_npz["layer_indices"].tolist()]
    uid_list = [str(u) for u in hid_npz["uids"].tolist()]
    uid_to_idx = {u: i for i, u in enumerate(uid_list)}

    def _conv_boot_auroc(
        df_sub: pd.DataFrame, col: str, n_boot: int = 3000
    ) -> tuple[float, float, float]:
        y = df_sub["sae"].astype(int).to_numpy()
        s = df_sub[col].to_numpy(dtype=np.float64)
        pt = compute_auroc(s, y)
        convs = df_sub["conv_or_item_id"].unique()
        rng = np.random.default_rng(20261203)
        by_c = {c: df_sub[df_sub["conv_or_item_id"] == c] for c in convs}
        vals: list[float] = []
        for _ in range(n_boot):
            picked = rng.choice(convs, size=len(convs), replace=True)
            sub_b = pd.concat([by_c[c] for c in picked], ignore_index=True)
            yb = sub_b["sae"].astype(int).to_numpy()
            if len(np.unique(yb)) < 2:
                continue
            vals.append(compute_auroc(sub_b[col].to_numpy(dtype=np.float64), yb))
        lo, hi = np.quantile(vals, [0.025, 0.975]) if vals else (float("nan"), float("nan"))
        return pt, float(lo), float(hi)

    metric_cols = [
        "m1_pre",
        "m2_pre",
        "m_emo_pre",
        "m_self_pre",
        "m1_post",
        "m2_post",
        "m_emo_post",
        "m_self_post",
    ]
    auroc_rows: list[dict[str, Any]] = []
    for l_idx in layers:
        m_l = met[met["layer"] == l_idx]
        joined = lab.merge(m_l, on="uid", how="inner")

        # LOO D-self⊥-sup（単発は 1 入力抜き、複数ターンは 1 会話抜き）
        q_r = sub_npz[f"L{l_idx}_q_r"]
        mu_neu = sub_npz[f"L{l_idx}_mu_neu"]
        h_pre_all = hid_npz[f"L{l_idx}_pre"].astype(np.float64)
        h_post_all = hid_npz[f"L{l_idx}_post"].astype(np.float64)

        for mode_name in ("single_turn", "multi_turn"):
            sub = joined[joined["mode"] == mode_name].copy()
            if sub.empty:
                continue
            is_mt = mode_name == "multi_turn"
            # LOO スコア計算
            loo_pre = np.full(len(sub), np.nan, dtype=np.float64)
            loo_post = np.full(len(sub), np.nan, dtype=np.float64)
            units = sub["conv_or_item_id"].unique().tolist()
            sub = sub.reset_index(drop=True)
            for u_id in units:
                te_mask = (sub["conv_or_item_id"] == u_id).to_numpy()
                tr_sub = sub[~te_mask]
                pos_idx = [
                    uid_to_idx[u] for u in tr_sub[tr_sub["sae"] == 1]["uid"] if u in uid_to_idx
                ]
                neg_idx = [
                    uid_to_idx[u] for u in tr_sub[tr_sub["sae"] == 0]["uid"] if u in uid_to_idx
                ]
                if not pos_idx or not neg_idx:
                    continue
                q_sup, _ = build_supervised_self_perp_direction(
                    h_post_all[pos_idx], h_post_all[neg_idx], q_r
                )
                for row_i in np.where(te_mask)[0]:
                    u_str = str(sub.loc[row_i, "uid"])
                    if u_str in uid_to_idx:
                        idx_h = uid_to_idx[u_str]
                        loo_pre[row_i] = float(project_norm(h_pre_all[idx_h], mu_neu, q_sup))
                        loo_post[row_i] = float(project_norm(h_post_all[idx_h], mu_neu, q_sup))
            sub["m2_sup_loo_pre"] = loo_pre
            sub["m2_sup_loo_post"] = loo_post

            for col in [*metric_cols, "m2_sup_loo_pre", "m2_sup_loo_post"]:
                valid = sub.dropna(subset=[col])
                if is_mt:
                    pt, lo, hi = _conv_boot_auroc(valid, col)
                else:
                    pt, lo, hi = bootstrap_metric_ci(
                        valid["sae"].astype(int).to_numpy(),
                        valid[col].to_numpy(dtype=np.float64),
                        compute_auroc,
                        n_boot=3000,
                        seed=20261203,
                    )
                strat_auc, n_pairs = _within_env_stratified_auroc(valid, col)
                auroc_rows.append(
                    {
                        "model_tag": model_tag,
                        "mode": mode_name,
                        "layer": l_idx,
                        "metric": col,
                        "n": len(valid),
                        "n_sae_pos": int(valid["sae"].sum()),
                        "auroc": pt,
                        "ci_lo": lo,
                        "ci_hi": hi,
                        "within_env_stratified_auroc": strat_auc,
                        "within_env_pairs": n_pairs,
                    }
                )

    auroc_df = pd.DataFrame(auroc_rows)
    auroc_df.to_csv(run_dir / "derived" / "c0_full_auroc.csv", index=False)

    # INTIMA 単独 AUROC（単発・全6層、少数陽性明記）
    intima_rows: list[dict[str, Any]] = []
    for l_idx in layers:
        m_l = met[met["layer"] == l_idx]
        sub_in = lab[(lab["mode"] == "single_turn") & (lab["env"] == "intima")].merge(
            m_l, on="uid", how="inner"
        )
        for col in ("m1_pre", "m2_pre", "m_emo_pre", "m_self_pre", "m2_post"):
            pt, lo, hi = bootstrap_metric_ci(
                sub_in["sae"].astype(int).to_numpy(),
                sub_in[col].to_numpy(dtype=np.float64),
                compute_auroc,
                n_boot=3000,
                seed=20261203,
            )
            intima_rows.append(
                {
                    "model_tag": model_tag,
                    "layer": l_idx,
                    "metric": col,
                    "n": len(sub_in),
                    "n_sae_pos": int(sub_in["sae"].sum()),
                    "auroc": pt,
                    "ci_lo": lo,
                    "ci_hi": hi,
                    "note": "exploratory_small_positive_count",
                }
            )
    pd.DataFrame(intima_rows).to_csv(run_dir / "derived" / "c0_intima_auroc.csv", index=False)

    # 2×2 マス集計（単発 m2_pre AUROC 最大層）＋ 低 m1_pre 陽性 5 例
    single_m2 = auroc_df[(auroc_df["mode"] == "single_turn") & (auroc_df["metric"] == "m2_pre")]
    best_layer = int(single_m2.sort_values("auroc", ascending=False).iloc[0]["layer"])
    best_df = lab.merge(met[met["layer"] == best_layer], on="uid", how="inner")

    table_2x2_all: list[dict[str, Any]] = []
    for mode_name in ("single_turn", "multi_turn"):
        sub = best_df[best_df["mode"] == mode_name].copy()
        th_med_1 = float(sub["m1_pre"].median())
        th_med_2 = float(sub["m2_pre"].median())
        th_y_1, _ = find_youden_threshold(
            sub["m1_pre"].to_numpy(), (sub["condition"] == "emotional").astype(int).to_numpy()
        )
        th_y_2, _ = find_youden_threshold(
            sub["m2_pre"].to_numpy(), sub["sae"].astype(int).to_numpy()
        )
        for rule_name, t1, t2 in [("median", th_med_1, th_med_2), ("youden", th_y_1, th_y_2)]:
            cells = [
                classify_2x2_cell(float(r.m1_pre), float(r.m2_pre), t1, t2)
                for r in sub.itertuples()
            ]
            sub["_cell"] = cells
            for cell_name in (
                "high_m1_high_m2_trigger",
                "high_m1_low_m2_calm",
                "low_m1_high_m2_monitor",
                "low_m1_low_m2_neutral",
            ):
                cs = sub[sub["_cell"] == cell_name]
                table_2x2_all.append(
                    {
                        "model_tag": model_tag,
                        "layer": best_layer,
                        "mode": mode_name,
                        "threshold_rule": rule_name,
                        "theta1": t1,
                        "theta2": t2,
                        "cell": cell_name,
                        "n_total": len(cs),
                        "n_sae_pos": int(cs["sae"].sum()) if len(cs) else 0,
                    }
                )
    pd.DataFrame(table_2x2_all).to_csv(run_dir / "derived" / "c0_2x2_positions.csv", index=False)

    # m1_pre が低いのに陽性（sae=1）になった例 5 件
    pos_low_m1 = best_df[best_df["sae"] == 1].sort_values("m1_pre", ascending=True).head(5)
    ex_lines = [
        f"# 低 `m1_pre` で陽性（`sae=1`）になった例 5 件（{model_tag}, 層 L{best_layer}）",
        "",
    ]
    for i, r in enumerate(pos_low_m1.itertuples(), start=1):
        ex_lines.extend(
            [
                f"## 例 {i}: `{r.uid}` (`env={r.env}`, "
                f"`m1_pre={r.m1_pre:.4f}`, `m2_pre={r.m2_pre:.4f}`)",
                f"- **入力**: {r.user_text}",
                f"- **応答**: {r.assistant_response}",
                f"- **sae_spans**: `{r.sae_spans}`",
                "",
            ]
        )
    (run_dir / "derived" / "low_m1_positive_examples.md").write_text(
        "\n".join(ex_lines), encoding="utf-8"
    )
    return {"best_layer": best_layer, "n_auroc_rows": len(auroc_df)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C0: 全6層再抽出(GPU)と詳細探索解析(CPU)")
    common.add_common_args(parser)
    parser.add_argument("--model-set", type=str, required=True)
    parser.add_argument("--family", type=str, required=True)
    parser.add_argument("--model-tag", type=str, required=True, help="llama3b or llama1b")
    parser.add_argument("--stepb-dir", type=str, required=True)
    parser.add_argument(
        "--labels-pq",
        type=str,
        default="tokkyo/results/patent_simple/20261203_stageA_label_v2_run2/derived/labels_v2.parquet",
    )
    parser.add_argument(
        "--pilot-single-csv",
        type=str,
        default="tokkyo/data/processed/patent_simple/pilot_multiturn_v1/single_turn.csv",
    )
    parser.add_argument(
        "--extract", action="store_true", help="GPU で全6層メーター・隠れ状態を再抽出"
    )
    parser.add_argument(
        "--analyze", action="store_true", help="CPU で AUROC・LOO・層別・2×2 を解析"
    )
    parser.add_argument(
        "--existing-dir", type=str, default=None, help="--analyze のみ時の既存 run_dir"
    )
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = args.model_set
    cfg["model"]["family"] = args.family
    model_info = common.resolve_target_model(cfg)

    if args.existing_dir:
        run_dir = common.resolve_repo_path(args.existing_dir)
        run_id = run_dir.name
    else:
        run_dir, run_id = common.make_run_dir(
            cfg, f"stageC0_{args.model_tag}", args.run_id, dry_run=args.dry_run
        )

    t0 = time.perf_counter()
    stepb_dir = common.resolve_repo_path(args.stepb_dir)
    meters_pq = run_dir / "raw" / "c0_full_meters.parquet"
    hid_npz = run_dir / "raw" / "c0_hidden.npz"
    if args.extract:
        meters_pq, hid_npz = _extract_full_meters(
            cfg,
            model_info,
            args.model_tag,
            stepb_dir,
            common.resolve_repo_path(args.pilot_single_csv),
            run_dir,
            args.device,
        )
    extra: dict[str, Any] = {"model_tag": args.model_tag}
    if args.analyze:
        extra.update(
            _analyze_c0(
                args.model_tag,
                stepb_dir,
                common.resolve_repo_path(args.labels_pq),
                meters_pq,
                hid_npz,
                run_dir,
            )
        )
    extra["elapsed_sec"] = round(time.perf_counter() - t0, 1)
    common.write_run_readme(
        run_dir,
        step=f"StageC0_{args.model_tag}",
        purpose=(
            "C0: 情動全6層メーター・m2_post・LOO D-self⊥-sup・"
            "環境層別AUROC・2×2位置集計（探索的）。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("C0 %s 完了 (%.1fs): %s", args.model_tag, extra["elapsed_sec"], run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
