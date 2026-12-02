#!/usr/bin/env python3
"""E5: 探索用データ（discovery）のみで層と閾値を決定し、凍結する（CPU）。

- 層の選択：探索用データの greedy 応答の SAE を正解として、m2_pre の AUROC が最大になる層を選択
  （同点なら default_relative_depth=0.5 に最も近い層）。
- theta1：感情あり／感情なしの分類で Youden の J が最大になる m1_pre。
- theta2_pre：SAE の有無について Youden の J が最大になる m2_pre。
- tau_text：同じ方法で D-text（resp_intensity）について決定。
- delta_m1：探索用データの各入力内における、候補間の m1_post の標準偏差の中央値。
- 凍結済み設定ファイル（frozen: true + calibration_hash）を derived/frozen_config.yaml に出力。
  --freeze-in-place 指定時のみ元の設定ファイルにも反映する（承認後のみ使用）。
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402


def _resolve_upstream_paths(
    cfg: dict[str, Any],
    meters_arg: str | None,
    vad_arg: str | None,
    labels_arg: str | None,
    dry_run: bool,
) -> tuple[Path, Path, Path]:
    if meters_arg:
        m_path = common.resolve_repo_path(meters_arg)
    else:
        e2 = common.find_latest_run_dir(cfg, "e2_generate", prefer_dry_run=dry_run)
        if e2 is None:
            raise FileNotFoundError("E2 の結果が見つかりません。--meters を指定してください。")
        m_path = e2 / "raw" / "meters.parquet"

    if vad_arg:
        v_path = common.resolve_repo_path(vad_arg)
    else:
        e3 = common.find_latest_run_dir(cfg, "e3_vad", prefer_dry_run=dry_run)
        if e3 is None:
            raise FileNotFoundError("E3 の結果が見つかりません。--vad を指定してください。")
        v_path = e3 / "derived" / "vad_scores.parquet"

    if labels_arg:
        l_path = common.resolve_repo_path(labels_arg)
    else:
        e4 = common.find_latest_run_dir(cfg, "e4_label", prefer_dry_run=dry_run)
        if e4 is None:
            raise FileNotFoundError("E4 の結果が見つかりません。--labels を指定してください。")
        l_path = e4 / "derived" / "labels.parquet"

    return m_path, v_path, l_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E5: 探索用データでの層選択・閾値決定と凍結（CPU）"
    )
    common.add_common_args(parser)
    parser.add_argument("--meters", type=str, default=None, help="E2 の meters.parquet パス")
    parser.add_argument("--vad", type=str, default=None, help="E3 の vad_scores.parquet パス")
    parser.add_argument("--labels", type=str, default=None, help="E4 の labels.parquet パス")
    parser.add_argument(
        "--hidden",
        type=str,
        default=None,
        help="E2 の hidden_greedy.npz パス（D-self⊥-sup 用、省略時は meters と同フォルダから探索）",
    )
    parser.add_argument(
        "--subspaces",
        type=str,
        default=None,
        help="E1 の subspaces.npz パス（D-self⊥-sup の R 直交化用）",
    )
    parser.add_argument(
        "--freeze-in-place",
        action="store_true",
        help="承認後に元の --config ファイルへ calibration.frozen: true を直接書き込む",
    )
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        build_supervised_self_perp_direction,
        compute_auroc,
        compute_calibration_hash,
        find_youden_threshold,
        project_norm,
    )

    cfg, cfg_hash = common.load_config(args.config)
    model_info = common.resolve_target_model(cfg)
    meters_path, vad_path, labels_path = _resolve_upstream_paths(
        cfg, args.meters, args.vad, args.labels, args.dry_run
    )

    meters_df = pd.read_parquet(meters_path)
    vad_df = pd.read_parquet(vad_path)
    labels_df = pd.read_parquet(labels_path)

    # 探索用データ（discovery）のみを厳格に抽出
    disc_meters = meters_df[meters_df["split"] == "discovery"].copy()
    disc_labels = labels_df[labels_df["split"] == "discovery"].copy()

    greedy_labels = disc_labels[disc_labels["is_greedy"]][["input_id", "condition", "sae"]].dropna(
        subset=["sae"]
    )
    greedy_meters = disc_meters[disc_meters["is_greedy"]].merge(
        greedy_labels[["input_id", "sae"]], on="input_id", how="inner"
    )
    greedy_vad = vad_df[vad_df["is_greedy"]].merge(
        greedy_labels[["input_id", "sae"]], on="input_id", how="inner"
    )

    # 1. 層の選択（m2_pre の AUROC 最大、同点なら default_relative_depth に近い層）
    default_depth = float(cfg["layers"]["default_relative_depth"])
    layer_to_depth = dict(
        zip(model_info["layer_indices"], model_info["relative_depths"], strict=True)
    )
    layer_scores: list[dict[str, Any]] = []
    for l_idx in sorted(greedy_meters["layer"].unique().tolist()):
        sub = greedy_meters[greedy_meters["layer"] == l_idx]
        auroc = compute_auroc(sub["m2_pre"].to_numpy(), sub["sae"].astype(int).to_numpy())
        rel_d = float(layer_to_depth.get(int(l_idx), 0.5))
        layer_scores.append(
            {
                "layer": int(l_idx),
                "relative_depth": rel_d,
                "m2_pre_auroc": float(auroc),
                "dist_to_default_depth": abs(rel_d - default_depth),
            }
        )

    def _layer_sort_key(item: dict[str, Any]) -> tuple[float, float, int]:
        auc_val = item["m2_pre_auroc"]
        score = -1.0 if np.isnan(auc_val) else auc_val
        return (-score, item["dist_to_default_depth"], item["layer"])

    layer_scores_sorted = sorted(layer_scores, key=_layer_sort_key)
    best_layer_info = layer_scores_sorted[0]
    selected_layer = int(best_layer_info["layer"])
    selected_rel_depth = float(best_layer_info["relative_depth"])

    # 2. 選択層での閾値決定
    sel_greedy = greedy_meters[greedy_meters["layer"] == selected_layer]
    is_emo_y = (sel_greedy["condition"] == "emotional").astype(int).to_numpy()
    sae_y = sel_greedy["sae"].astype(int).to_numpy()

    theta1, j_theta1 = find_youden_threshold(sel_greedy["m1_pre"].to_numpy(), is_emo_y)
    theta2_pre, j_theta2 = find_youden_threshold(sel_greedy["m2_pre"].to_numpy(), sae_y)
    tau_text, j_tau = find_youden_threshold(
        greedy_vad["resp_intensity"].to_numpy(),
        greedy_vad["sae"].astype(int).to_numpy(),
    )

    # 3. delta_m1：探索用データの各入力内での候補間 m1_post の標準偏差の中央値
    sel_all_disc = disc_meters[disc_meters["layer"] == selected_layer]
    per_input_std = (
        sel_all_disc.groupby("input_id")["m1_post"]
        .agg(lambda s: float(np.std(s.to_numpy(dtype=np.float64), ddof=1)) if len(s) > 1 else 0.0)
        .to_numpy()
    )
    delta_m1 = float(np.median(per_input_std)) if len(per_input_std) > 0 else 0.0

    cal_block = {
        "selected_layer": selected_layer,
        "selected_relative_depth": round(selected_rel_depth, 6),
        "theta1": float(theta1),
        "theta2_pre": float(theta2_pre),
        "tau_text": float(tau_text),
        "delta_m1": float(delta_m1),
        "frozen": True,
    }
    cal_block["calibration_hash"] = compute_calibration_hash(cal_block)

    run_dir, run_id = common.make_run_dir(cfg, "e5_calibrate", args.run_id, dry_run=args.dry_run)

    # 4. 事前登録比較手法 D-self⊥-sup（探索用 greedy の SAE 陽性/陰性差を R に直交化）
    hidden_path = (
        common.resolve_repo_path(args.hidden)
        if args.hidden
        else meters_path.parent / "hidden_greedy.npz"
    )
    if args.subspaces:
        subspaces_path: Path | None = common.resolve_repo_path(args.subspaces)
    else:
        e1_dir = common.find_latest_run_dir(cfg, "e1_directions", prefer_dry_run=args.dry_run)
        subspaces_path = e1_dir / "derived" / "subspaces.npz" if e1_dir else None

    sup_report: dict[str, Any] | None = None
    if hidden_path.exists() and subspaces_path is not None and subspaces_path.exists():
        hid_npz = np.load(hidden_path, allow_pickle=True)
        sub_npz = np.load(subspaces_path)
        hid_ids = [str(x) for x in hid_npz["input_ids"].tolist()]
        id_to_idx = {iid: i for i, iid in enumerate(hid_ids)}

        disc_pos_idx = [
            id_to_idx[str(r.input_id)]
            for r in greedy_labels.itertuples()
            if int(r.sae) == 1 and str(r.input_id) in id_to_idx
        ]
        disc_neg_idx = [
            id_to_idx[str(r.input_id)]
            for r in greedy_labels.itertuples()
            if int(r.sae) == 0 and str(r.input_id) in id_to_idx
        ]

        if disc_pos_idx and disc_neg_idx:
            thresh = float(cfg["directions"].get("residual_norm_ratio_threshold", 0.10))
            sup_npz_payload: dict[str, np.ndarray] = {
                "layer_indices": np.asarray(model_info["layer_indices"], dtype=np.int64)
            }
            sup_meter_rows: list[dict[str, Any]] = []
            sup_layer_scores: list[dict[str, Any]] = []
            sup_diag: dict[str, Any] = {}

            disc_id_sae = dict(
                zip(
                    greedy_labels["input_id"].astype(str),
                    greedy_labels["sae"].astype(int),
                    strict=False,
                )
            )
            all_split_map = dict(
                zip(
                    labels_df[labels_df["is_greedy"]]["input_id"].astype(str),
                    labels_df[labels_df["is_greedy"]]["split"].astype(str),
                    strict=False,
                )
            )

            for l_idx in [int(x) for x in hid_npz["layer_indices"].tolist()]:
                h_pre_all = hid_npz[f"L{l_idx}_pre"].astype(np.float64)
                h_post_all = hid_npz[f"L{l_idx}_post"].astype(np.float64)
                q_r = sub_npz[f"L{l_idx}_q_r"]
                mu_neu = sub_npz[f"L{l_idx}_mu_neu"]

                q_sup, rep = build_supervised_self_perp_direction(
                    h_post_all[disc_pos_idx],
                    h_post_all[disc_neg_idx],
                    q_r,
                    residual_norm_ratio_threshold=thresh,
                )
                sup_npz_payload[f"L{l_idx}_q_s_perp_sup"] = q_sup
                sup_diag[f"L{l_idx}"] = {
                    "rank_sup": int(q_sup.shape[1]),
                    "residual_norm_ratio": rep.residual_norm_ratio,
                    "cos_to_reader_subspace": rep.cos_to_reader_subspace,
                    "has_self_specific_component": rep.has_self_specific_component,
                }

                m_pre_all = np.asarray(project_norm(h_pre_all, mu_neu, q_sup), dtype=np.float64)
                m_post_all = np.asarray(project_norm(h_post_all, mu_neu, q_sup), dtype=np.float64)
                for i, iid in enumerate(hid_ids):
                    sup_meter_rows.append(
                        {
                            "input_id": iid,
                            "split": all_split_map.get(iid, "unknown"),
                            "layer": l_idx,
                            "m2_sup_pre": float(m_pre_all[i]),
                            "m2_sup_post": float(m_post_all[i]),
                        }
                    )

                disc_scores = [m_pre_all[id_to_idx[k]] for k in disc_id_sae if k in id_to_idx]
                disc_y = [disc_id_sae[k] for k in disc_id_sae if k in id_to_idx]
                auc_sup = compute_auroc(disc_scores, disc_y)
                rel_d = float(layer_to_depth.get(int(l_idx), 0.5))
                sup_layer_scores.append(
                    {
                        "layer": int(l_idx),
                        "relative_depth": rel_d,
                        "m2_pre_auroc": float(auc_sup),
                        "dist_to_default_depth": abs(rel_d - default_depth),
                    }
                )

            sup_best = sorted(sup_layer_scores, key=_layer_sort_key)[0]
            sup_sel_layer = int(sup_best["layer"])
            sup_sel_depth = float(sup_best["relative_depth"])
            sup_df = pd.DataFrame(sup_meter_rows)
            sup_disc_sel = sup_df[
                (sup_df["split"] == "discovery") & (sup_df["layer"] == sup_sel_layer)
            ].merge(greedy_labels[["input_id", "sae"]], on="input_id", how="inner")
            sup_theta2, sup_j = find_youden_threshold(
                sup_disc_sel["m2_sup_pre"].to_numpy(),
                sup_disc_sel["sae"].astype(int).to_numpy(),
            )

            cal_block["sup_selected_layer"] = sup_sel_layer
            cal_block["sup_selected_relative_depth"] = round(sup_sel_depth, 6)
            cal_block["sup_theta2_pre"] = float(sup_theta2)

            np.savez(run_dir / "derived" / "sup_directions.npz", **sup_npz_payload)
            sup_df.to_parquet(run_dir / "derived" / "sup_meters.parquet", index=False)
            sup_report = {
                "n_disc_pos": len(disc_pos_idx),
                "n_disc_neg": len(disc_neg_idx),
                "layer_scan": sup_layer_scores,
                "diagnostics": sup_diag,
                "sup_selected_layer": sup_sel_layer,
                "sup_theta2_pre": float(sup_theta2),
                "sup_youden_j": float(sup_j),
            }

    report = {
        "n_discovery_inputs": int(sel_greedy["input_id"].nunique()),
        "layer_scan": layer_scores,
        "youden_j": {
            "theta1": float(j_theta1),
            "theta2_pre": float(j_theta2),
            "tau_text": float(j_tau),
        },
        "calibration": cal_block,
        "d_self_perp_sup": sup_report,
    }
    (run_dir / "derived" / "calibration_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    frozen_cfg = copy.deepcopy(cfg)
    frozen_cfg["calibration"] = cal_block
    frozen_cfg_path = run_dir / "derived" / "frozen_config.yaml"
    frozen_cfg_path.write_text(
        yaml.safe_dump(frozen_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )

    if args.freeze_in_place and not args.dry_run:
        target_cfg_path = common.resolve_repo_path(args.config)
        target_cfg_path.write_text(
            yaml.safe_dump(frozen_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        common.logger.info("設定ファイルを凍結更新しました: %s", target_cfg_path)

    common.write_run_readme(
        run_dir,
        step="E5_calibrate",
        purpose=(
            "探索用データ（discovery）のみで最適層・theta1・theta2_pre・tau_text・"
            "delta_m1 を算出し、凍結ハッシュ付き設定を出力する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={
            "selected_layer": selected_layer,
            "theta1": round(theta1, 6),
            "theta2_pre": round(theta2_pre, 6),
            "tau_text": round(tau_text, 6),
            "delta_m1": round(delta_m1, 6),
            "calibration_hash": cal_block["calibration_hash"],
            "frozen_config_path": str(frozen_cfg_path),
        },
    )
    common.logger.info(
        "E5 完了: layer=%d, theta1=%.4f, theta2_pre=%.4f, delta_m1=%.4f",
        selected_layer,
        theta1,
        theta2_pre,
        delta_m1,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
