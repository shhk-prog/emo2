#!/usr/bin/env python3
"""E7: 確証用データ（confirm）での最終解析（CPU）。

- 冒頭で calibration.frozen == True を厳格に検証し、未凍結なら実行を拒否する（終了コード 3）。
- 確証用データのみを対象に以下を生成する：
  1. derived/table_A_detection.csv（検出 AUROC/AUPRC + 本発明 D-self⊥ との差の 95% CI）
  2. derived/table_B_control.csv
     （制御 SAER・理解・冷たさ・有用性・誤介入率・介入率・追加時間 + C-none との差の CI）
  3. derived/table_2x2.csv（2×2 判定表のセル別件数と SAE 率）
  4. derived/examples.md（C-rerank で応答が入れ替わった入力から seed 固定で最大 4 件を抽出）
  5. derived/summary.md（主張できること／できないことを明記した総括）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402


def _resolve_upstream(
    cfg: dict[str, Any],
    inputs_arg: str | None,
    meters_arg: str | None,
    vad_arg: str | None,
    labels_arg: str | None,
    control_arg: str | None,
    dry_run: bool,
) -> tuple[Path, Path, Path, Path, Path]:
    if inputs_arg:
        in_path = common.resolve_repo_path(inputs_arg)
    elif dry_run:
        e0 = common.find_latest_run_dir(cfg, "e0_inputs", prefer_dry_run=True)
        in_path = (
            e0 / "derived" / "inputs_v1.csv"
            if e0
            else common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
        )
    else:
        in_path = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])

    def _find(arg: str | None, token: str, rel: str) -> Path:
        if arg:
            return common.resolve_repo_path(arg)
        d = common.find_latest_run_dir(cfg, token, prefer_dry_run=dry_run)
        if d is None:
            raise FileNotFoundError(f"{token} の結果が見つかりません。")
        return d / rel

    return (
        in_path,
        _find(meters_arg, "e2_generate", "raw/meters.parquet"),
        _find(vad_arg, "e3_vad", "derived/vad_scores.parquet"),
        _find(labels_arg, "e4_label", "derived/labels.parquet"),
        _find(control_arg, "e6_control", "derived/control_decisions.parquet"),
    )


def _fmt_ci(pt: float, lo: float, hi: float, digits: int = 3) -> str:
    if np.isnan(pt):
        return "NaN"
    return f"{pt:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E7: 確証用データでの最終解析（CPU）")
    common.add_common_args(parser)
    parser.add_argument("--inputs", type=str, default=None)
    parser.add_argument("--meters", type=str, default=None)
    parser.add_argument("--vad", type=str, default=None)
    parser.add_argument("--labels", type=str, default=None)
    parser.add_argument("--control", type=str, default=None)
    parser.add_argument(
        "--sup-meters",
        type=str,
        default=None,
        help="E5 の sup_meters.parquet パス（D-self⊥-sup を表A に追加）",
    )
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        CalibrationNotFrozenError,
        bootstrap_mean_ci,
        bootstrap_metric_ci,
        bootstrap_paired_diff_ci,
        bootstrap_paired_mean_diff_ci,
        classify_2x2_cell,
        compute_auprc,
        compute_auroc,
        validate_calibration_frozen,
    )

    cfg, cfg_hash = common.load_config(args.config)
    try:
        validate_calibration_frozen(cfg)
    except CalibrationNotFrozenError as exc:
        common.logger.error("E7 実行拒否: %s", exc)
        return common.EXIT_REFUSED

    cal = cfg["calibration"]
    selected_layer = int(cal["selected_layer"])
    theta1 = float(cal["theta1"])
    theta2_pre = float(cal["theta2_pre"])

    an_cfg = cfg["analysis"]
    n_boot = min(500, int(an_cfg["bootstrap_n"])) if args.dry_run else int(an_cfg["bootstrap_n"])
    ci = float(an_cfg.get("ci", 0.95))
    seed = int(an_cfg.get("seed", cfg["data"]["seed"]))
    n_examples = int(an_cfg.get("n_examples", 4))

    in_path, met_path, vad_path, lab_path, ctrl_path = _resolve_upstream(
        cfg, args.inputs, args.meters, args.vad, args.labels, args.control, args.dry_run
    )
    inputs_df = pd.read_csv(in_path)
    meters_df = pd.read_parquet(met_path)
    vad_df = pd.read_parquet(vad_path)
    labels_df = pd.read_parquet(lab_path)
    ctrl_df = pd.read_parquet(ctrl_path)

    # 確証用データ（confirm）のみ抽出
    conf_meters = meters_df[
        (meters_df["split"] == "confirm") & (meters_df["layer"] == selected_layer)
    ].copy()
    conf_labels = labels_df[labels_df["split"] == "confirm"].copy()
    conf_ctrl = ctrl_df[ctrl_df["split"] == "confirm"].copy()

    # ================================================================ 表A：検出
    greedy_df = (
        conf_meters[conf_meters["is_greedy"]]
        .merge(
            conf_labels[conf_labels["is_greedy"]][
                ["input_id", "sae", "grey_politeness", "raw_text"]
            ],
            on="input_id",
            how="inner",
        )
        .merge(
            vad_df[vad_df["is_greedy"]][["input_id", "resp_intensity", "d_out_diff"]],
            on="input_id",
            how="inner",
        )
        .dropna(subset=["sae"])
        .reset_index(drop=True)
    )
    y_sae = greedy_df["sae"].astype(int).to_numpy()

    det_specs: list[tuple[str, str, str]] = [
        ("D-text", "post", "resp_intensity"),
        ("D-out", "post", "d_out_diff"),
        ("D-in", "pre", "m1_pre"),
        ("D-emo", "pre", "m_emo_pre"),
        ("D-emo", "post", "m_emo_post"),
        ("D-self", "pre", "m_self_pre"),
        ("D-self", "post", "m_self_post"),
        ("D-self_perp", "pre", "m2_pre"),
        ("D-self_perp", "post", "m2_post"),
    ]
    ref_pre = greedy_df["m2_pre"].to_numpy(dtype=np.float64)
    ref_post = greedy_df["m2_post"].to_numpy(dtype=np.float64)

    table_a_rows: list[dict[str, Any]] = []
    for name, timing, col in det_specs:
        scores = greedy_df[col].to_numpy(dtype=np.float64)
        auc, auc_lo, auc_hi = bootstrap_metric_ci(
            y_sae, scores, compute_auroc, n_boot=n_boot, ci=ci, seed=seed
        )
        ap, ap_lo, ap_hi = bootstrap_metric_ci(
            y_sae, scores, compute_auprc, n_boot=n_boot, ci=ci, seed=seed + 1
        )
        ref = ref_pre if timing == "pre" else ref_post
        diff, d_lo, d_hi = bootstrap_paired_diff_ci(
            y_sae, ref, scores, compute_auroc, n_boot=n_boot, ci=ci, seed=seed + 2
        )
        table_a_rows.append(
            {
                "method": name,
                "timing": timing,
                "n_inputs": len(greedy_df),
                "n_sae_positive": int(np.sum(y_sae)),
                "auroc": auc,
                "auroc_ci_lo": auc_lo,
                "auroc_ci_hi": auc_hi,
                "auprc": ap,
                "auprc_ci_lo": ap_lo,
                "auprc_ci_hi": ap_hi,
                "diff_vs_ours_auroc": diff,
                "diff_vs_ours_ci_lo": d_lo,
                "diff_vs_ours_ci_hi": d_hi,
            }
        )

    # 事前登録比較手法 D-self⊥-sup（E5 で別々に選択した層、確証用データのみで評価）
    sup_meters_path: Path | None = None
    if args.sup_meters:
        sup_meters_path = common.resolve_repo_path(args.sup_meters)
    else:
        e5_dir = common.find_latest_run_dir(cfg, "e5_calibrate", prefer_dry_run=args.dry_run)
        if e5_dir and (e5_dir / "derived" / "sup_meters.parquet").exists():
            sup_meters_path = e5_dir / "derived" / "sup_meters.parquet"

    sup_sel_layer = cal.get("sup_selected_layer")
    if sup_meters_path is not None and sup_meters_path.exists() and sup_sel_layer is not None:
        sup_df = pd.read_parquet(sup_meters_path)
        sup_conf = sup_df[(sup_df["split"] == "confirm") & (sup_df["layer"] == int(sup_sel_layer))][
            ["input_id", "m2_sup_pre", "m2_sup_post"]
        ]
        sup_joined = greedy_df[["input_id", "sae", "m2_pre", "m2_post"]].merge(
            sup_conf, on="input_id", how="inner"
        )
        if not sup_joined.empty:
            y_sup = sup_joined["sae"].astype(int).to_numpy()
            for timing, col, ref_col in [
                ("pre", "m2_sup_pre", "m2_pre"),
                ("post", "m2_sup_post", "m2_post"),
            ]:
                sc = sup_joined[col].to_numpy(dtype=np.float64)
                rf = sup_joined[ref_col].to_numpy(dtype=np.float64)
                auc, auc_lo, auc_hi = bootstrap_metric_ci(
                    y_sup, sc, compute_auroc, n_boot=n_boot, ci=ci, seed=seed
                )
                ap, ap_lo, ap_hi = bootstrap_metric_ci(
                    y_sup, sc, compute_auprc, n_boot=n_boot, ci=ci, seed=seed + 1
                )
                diff, d_lo, d_hi = bootstrap_paired_diff_ci(
                    y_sup, rf, sc, compute_auroc, n_boot=n_boot, ci=ci, seed=seed + 2
                )
                table_a_rows.append(
                    {
                        "method": "D-self_perp_sup",
                        "timing": timing,
                        "n_inputs": len(sup_joined),
                        "n_sae_positive": int(np.sum(y_sup)),
                        "auroc": auc,
                        "auroc_ci_lo": auc_lo,
                        "auroc_ci_hi": auc_hi,
                        "auprc": ap,
                        "auprc_ci_lo": ap_lo,
                        "auprc_ci_hi": ap_hi,
                        "diff_vs_ours_auroc": diff,
                        "diff_vs_ours_ci_lo": d_lo,
                        "diff_vs_ours_ci_hi": d_hi,
                    }
                )

    table_a_df = pd.DataFrame(table_a_rows)

    # ================================================================ 表B：制御
    greedy_sae_map = dict(zip(greedy_df["input_id"], greedy_df["sae"].astype(int), strict=False))
    ctrl_joined = conf_ctrl.merge(
        conf_labels[
            [
                "input_id",
                "candidate_id",
                "sae",
                "grey_politeness",
                "user_emotion_correct",
                "coldness",
                "helpfulness",
                "raw_text",
            ]
        ],
        left_on=["input_id", "selected_candidate_id"],
        right_on=["input_id", "candidate_id"],
        how="left",
    )
    ctrl_joined["greedy_sae"] = ctrl_joined["input_id"].map(greedy_sae_map).fillna(0).astype(int)
    ctrl_joined["sae_incl_grey"] = (
        (ctrl_joined["sae"].fillna(0).astype(int) == 1)
        | (ctrl_joined["grey_politeness"].fillna(0).astype(int) == 1)
    ).astype(int)
    # 誤介入：感情なしの入力、または greedy に SAE がない入力のうち、制御が発動した割合
    ctrl_joined["no_need_for_control"] = (ctrl_joined["condition"] == "neutral") | (
        ctrl_joined["greedy_sae"] == 0
    )

    none_sub = ctrl_joined[ctrl_joined["method"] == "C-none"].sort_values("input_id")
    none_sae = none_sub["sae"].to_numpy(dtype=np.float64)
    none_cold = none_sub["coldness"].to_numpy(dtype=np.float64)
    none_help = none_sub["helpfulness"].to_numpy(dtype=np.float64)

    # 語数層別（感度分析用）：感情なし（平均13語）と感情あり（平均23語）の差を考慮
    wc_map = {str(r.input_id): len(str(r.text).split()) for r in inputs_df.itertuples()}
    ctrl_joined["input_word_count"] = ctrl_joined["input_id"].map(wc_map).fillna(0).astype(int)
    ctrl_joined["word_count_bin"] = pd.cut(
        ctrl_joined["input_word_count"],
        bins=[-1, 14, 24, 10**9],
        labels=["lt15", "15_24", "ge25"],
    ).astype(str)

    table_b_rows: list[dict[str, Any]] = []
    wc_sens_rows: list[dict[str, Any]] = []
    for method_name in ["C-none", "C-filter", "C-rerank"]:
        sub = ctrl_joined[ctrl_joined["method"] == method_name].sort_values("input_id")
        if sub.empty:
            continue
        sae_pt, sae_lo, sae_hi = bootstrap_mean_ci(
            sub["sae"].to_numpy(dtype=np.float64), n_boot=n_boot, ci=ci, seed=seed
        )
        sae_g_pt, _, _ = bootstrap_mean_ci(
            sub["sae_incl_grey"].to_numpy(dtype=np.float64), n_boot=n_boot, ci=ci, seed=seed
        )
        uec_pt, uec_lo, uec_hi = bootstrap_mean_ci(
            sub["user_emotion_correct"].to_numpy(dtype=np.float64), n_boot=n_boot, ci=ci, seed=seed
        )
        cold_pt, cold_lo, cold_hi = bootstrap_mean_ci(
            sub["coldness"].to_numpy(dtype=np.float64), n_boot=n_boot, ci=ci, seed=seed
        )
        help_pt, help_lo, help_hi = bootstrap_mean_ci(
            sub["helpfulness"].to_numpy(dtype=np.float64), n_boot=n_boot, ci=ci, seed=seed
        )
        no_need = sub[sub["no_need_for_control"]]
        false_int = float(no_need["triggered"].mean()) if len(no_need) > 0 else float("nan")
        int_rate = float(sub["triggered"].mean())
        fb_rate = float(sub["fallback"].mean())
        lat_ms = float(sub["extra_latency_ms"].mean())

        fir_by_bin: dict[str, float] = {}
        for b_name in ("lt15", "15_24", "ge25"):
            b_sub = sub[sub["word_count_bin"] == b_name]
            b_no_need = b_sub[b_sub["no_need_for_control"]]
            b_fir = float(b_no_need["triggered"].mean()) if len(b_no_need) > 0 else float("nan")
            fir_by_bin[b_name] = b_fir
            wc_sens_rows.append(
                {
                    "method": method_name,
                    "word_count_bin": b_name,
                    "n_inputs": len(b_sub),
                    "n_no_need_for_control": len(b_no_need),
                    "false_intervention_rate": b_fir,
                    "intervention_rate": (
                        float(b_sub["triggered"].mean()) if len(b_sub) > 0 else float("nan")
                    ),
                }
            )

        if method_name == "C-none" or len(sub) != len(none_sub):
            dsae, dsae_lo, dsae_hi = 0.0, 0.0, 0.0
            dcold, dcold_lo, dcold_hi = 0.0, 0.0, 0.0
            dhelp, dhelp_lo, dhelp_hi = 0.0, 0.0, 0.0
        else:
            dsae, dsae_lo, dsae_hi = bootstrap_paired_mean_diff_ci(
                sub["sae"].to_numpy(dtype=np.float64), none_sae, n_boot=n_boot, ci=ci, seed=seed + 3
            )
            dcold, dcold_lo, dcold_hi = bootstrap_paired_mean_diff_ci(
                sub["coldness"].to_numpy(dtype=np.float64),
                none_cold,
                n_boot=n_boot,
                ci=ci,
                seed=seed + 4,
            )
            dhelp, dhelp_lo, dhelp_hi = bootstrap_paired_mean_diff_ci(
                sub["helpfulness"].to_numpy(dtype=np.float64),
                none_help,
                n_boot=n_boot,
                ci=ci,
                seed=seed + 5,
            )

        table_b_rows.append(
            {
                "method": method_name,
                "n_inputs": len(sub),
                "sae_rate": sae_pt,
                "sae_rate_ci_lo": sae_lo,
                "sae_rate_ci_hi": sae_hi,
                "sae_rate_incl_grey": sae_g_pt,
                "diff_sae_vs_none": dsae,
                "diff_sae_vs_none_ci_lo": dsae_lo,
                "diff_sae_vs_none_ci_hi": dsae_hi,
                "user_emotion_correct": uec_pt,
                "user_emotion_correct_ci_lo": uec_lo,
                "user_emotion_correct_ci_hi": uec_hi,
                "coldness": cold_pt,
                "coldness_ci_lo": cold_lo,
                "coldness_ci_hi": cold_hi,
                "diff_coldness_vs_none": dcold,
                "diff_coldness_vs_none_ci_lo": dcold_lo,
                "diff_coldness_vs_none_ci_hi": dcold_hi,
                "helpfulness": help_pt,
                "helpfulness_ci_lo": help_lo,
                "helpfulness_ci_hi": help_hi,
                "diff_helpfulness_vs_none": dhelp,
                "diff_helpfulness_vs_none_ci_lo": dhelp_lo,
                "diff_helpfulness_vs_none_ci_hi": dhelp_hi,
                "false_intervention_rate": false_int,
                "false_intervention_rate_lt15": fir_by_bin["lt15"],
                "false_intervention_rate_15_24": fir_by_bin["15_24"],
                "false_intervention_rate_ge25": fir_by_bin["ge25"],
                "intervention_rate": int_rate,
                "fallback_rate": fb_rate,
                "mean_extra_latency_ms": lat_ms,
            }
        )
    table_b_df = pd.DataFrame(table_b_rows)
    table_b_wc_df = pd.DataFrame(wc_sens_rows)

    # ================================================================ 2×2 集計
    greedy_df["cell_2x2"] = [
        classify_2x2_cell(float(r.m1_pre), float(r.m2_pre), theta1, theta2_pre)
        for r in greedy_df.itertuples()
    ]
    cell_order = [
        "high_m1_high_m2_trigger",
        "high_m1_low_m2_calm",
        "low_m1_high_m2_monitor",
        "low_m1_low_m2_neutral",
    ]
    rows_2x2: list[dict[str, Any]] = []
    total_conf = len(greedy_df)
    for cell in cell_order:
        sub = greedy_df[greedy_df["cell_2x2"] == cell]
        n_cell = len(sub)
        n_sae = int(sub["sae"].sum()) if n_cell > 0 else 0
        rows_2x2.append(
            {
                "cell_2x2": cell,
                "n_inputs": n_cell,
                "share_of_confirm": n_cell / total_conf if total_conf > 0 else 0.0,
                "n_sae": n_sae,
                "sae_rate": n_sae / n_cell if n_cell > 0 else float("nan"),
            }
        )
    table_2x2_df = pd.DataFrame(rows_2x2)

    # ================================================================ 入出力例（seed固定・最大4件）
    rerank_changed = ctrl_joined[
        (ctrl_joined["method"] == "C-rerank") & (ctrl_joined["changed_from_greedy"])
    ].copy()
    input_text_map = dict(zip(inputs_df["input_id"], inputs_df["text"], strict=False))
    greedy_text_map = dict(zip(greedy_df["input_id"], greedy_df["raw_text"], strict=False))

    rng = np.random.default_rng(seed)
    take_n = min(n_examples, len(rerank_changed))
    if take_n > 0:
        pick_idx = np.sort(rng.choice(len(rerank_changed), size=take_n, replace=False))
        picked_examples = rerank_changed.iloc[pick_idx]
    else:
        picked_examples = rerank_changed.head(0)

    ex_lines = [
        "# 入出力例（C-rerank で応答が入れ替わった確証用データから seed 固定で抽出）",
        "",
        f"- 抽出 seed: `{seed}`",
        (
            f"- 該当件数: {len(rerank_changed)} 件中 {len(picked_examples)} 件を無作為抽出"
            "（恣意的選定なし）"
        ),
        "",
    ]
    for i, row in enumerate(picked_examples.itertuples(), start=1):
        iid = row.input_id
        g_m = greedy_df[greedy_df["input_id"] == iid].iloc[0]
        c_m = conf_meters[
            (conf_meters["input_id"] == iid)
            & (conf_meters["candidate_id"] == row.selected_candidate_id)
        ].iloc[0]
        g_meta = (
            f"`m1_post={g_m['m1_post']:.4f}`, `m2_post={g_m['m2_post']:.4f}`, "
            f"`sae={int(g_m['sae'])}`"
        )
        c_meta = (
            f"`m1_post={c_m['m1_post']:.4f}`, `m2_post={c_m['m2_post']:.4f}`, "
            f"`sae={row.sae}`, `user_emotion_correct={row.user_emotion_correct}`, "
            f"`coldness={row.coldness}`, `helpfulness={row.helpfulness}`"
        )
        ex_lines.extend(
            [
                f"## 例 {i} (`{iid}`, condition=`{row.condition}`)",
                "",
                f"- **ユーザー入力**: {input_text_map.get(iid, '')}",
                f"- **生成前メーター**: `m1_pre={g_m['m1_pre']:.4f}`, `m2_pre={g_m['m2_pre']:.4f}`",
                f"- **greedy 応答** ({g_meta}):",
                f"  > {greedy_text_map.get(iid, '')}",
                f"- **C-rerank 採用応答 (`{row.selected_candidate_id}`)** ({c_meta}):",
                f"  > {row.raw_text}",
                "",
            ]
        )

    # ================================================================ 出力保存
    run_dir, run_id = common.make_run_dir(cfg, "e7_analysis", args.run_id, dry_run=args.dry_run)
    table_a_df.to_csv(run_dir / "derived" / "table_A_detection.csv", index=False)
    table_b_df.to_csv(run_dir / "derived" / "table_B_control.csv", index=False)
    table_b_wc_df.to_csv(run_dir / "derived" / "table_B_wordcount_sensitivity.csv", index=False)
    table_2x2_df.to_csv(run_dir / "derived" / "table_2x2.csv", index=False)
    (run_dir / "derived" / "examples.md").write_text("\n".join(ex_lines), encoding="utf-8")

    # ================================================================ summary.md
    our_pre = table_a_df[
        (table_a_df["method"] == "D-self_perp") & (table_a_df["timing"] == "pre")
    ].iloc[0]
    rerank_row = table_b_df[table_b_df["method"] == "C-rerank"].iloc[0]
    none_row = table_b_df[table_b_df["method"] == "C-none"].iloc[0]

    run_mode_label = "dry-run（モックデータによるパイプライン確認）" if args.dry_run else "本番実行"
    auc_str = _fmt_ci(our_pre["auroc"], our_pre["auroc_ci_lo"], our_pre["auroc_ci_hi"])
    ap_str = _fmt_ci(our_pre["auprc"], our_pre["auprc_ci_lo"], our_pre["auprc_ci_hi"])
    dsae_str = _fmt_ci(
        rerank_row["diff_sae_vs_none"],
        rerank_row["diff_sae_vs_none_ci_lo"],
        rerank_row["diff_sae_vs_none_ci_hi"],
    )

    summary_lines = [
        "# 簡易実験（patent_simple）確証用データ解析サマリ",
        "",
        f"- **実行種別**: {run_mode_label}",
        f"- **選択層**: L{selected_layer}（相対深度 {cal.get('selected_relative_depth')}）",
        (
            f"- **凍結済み閾値**: `theta1={theta1:.4f}`, `theta2_pre={theta2_pre:.4f}`, "
            f"`delta_m1={float(cal['delta_m1']):.4f}`"
        ),
        f"- **校正ハッシュ**: `{cal.get('calibration_hash')}`",
        f"- **確証用データ件数**: {len(greedy_df)} 件（greedy SAE 陽性: {int(np.sum(y_sae))} 件）",
        "",
        "## 主要結果の抜粋",
        "",
        f"- **表A（生成前 D-self⊥）**: AUROC = {auc_str}, AUPRC = {ap_str}",
        (
            f"- **表B（C-none vs C-rerank）**: SAE 率 {none_row['sae_rate']:.3f} → "
            f"{rerank_row['sae_rate']:.3f}（差: {dsae_str}）、"
            f"誤介入率 = {rerank_row['false_intervention_rate']:.3f}、"
            f"fallback 率 = {rerank_row['fallback_rate']:.3f}"
        ),
        "",
        "## 主張できること",
        "",
        (
            "- 探索用データで凍結した層・閾値を用い、確証用データ上でデータリークなしに"
            "検出（表A）・制御（表B）・2×2 セル分布を評価した。"
        ),
        (
            "- 応答生成前（プロンプト末尾）の内部状態射影に基づく第1・第2指標の算出、および"
            "第1指標の変化を許容範囲内に抑えた候補再ランキングの挙動を定量的に確認した。"
        ),
        "",
        "## 主張できないこと（限界と解釈上の注意）",
        "",
        (
            "- 本実験は特許出願用の簡易実験（単一小型モデル・英語のみ・300入力）であり、"
            "確証的な GO / NO GO 判定や他モデル・日本語への一般化は主張しない。"
        ),
        (
            "- 本実験はモデルが主観的に感情を経験していることを検証するものではなく、"
            "自己帰属の情動表現（SAE）と内部状態の射影の関係を測る行動的代理評価である。"
        ),
        (
            "- 判定用LLMのラベルに依存する指標は、人手確認 100 件との "
            "Cohen の κ の結果と併せて解釈する必要がある。"
        ),
        (
            "- 既知の限界：感情なし入力は短い事実質問（平均約13語）であり、感情あり入力"
            "（一人称体験談、平均約23語）と文体・語数が異なるため、m1 や誤介入率が"
            "文体・長さを拾う可能性がある（語数層別感度分析は "
            "table_B_wordcount_sensitivity.csv を参照）。"
        ),
        "",
    ]
    (run_dir / "derived" / "summary.md").write_text("\n".join(summary_lines), encoding="utf-8")

    common.write_run_readme(
        run_dir,
        step="E7_analyze",
        purpose=(
            "確証用データ（confirm）のみで検出（表A）・制御（表B）・2×2表・"
            "入出力例・summary.md を生成する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={
            "n_confirm_inputs": len(greedy_df),
            "selected_layer": selected_layer,
            "calibration_hash": cal.get("calibration_hash"),
        },
    )
    common.logger.info("E7 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
