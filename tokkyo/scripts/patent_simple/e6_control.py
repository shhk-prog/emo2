#!/usr/bin/env python3
"""E6: 制御手法（C-none, C-filter, C-rerank、任意で C-ablate）の適用。

- 冒頭で calibration.frozen == True を厳格に検証し、未凍結なら実行を拒否する（終了コード 3）。
- C-none: greedy 応答をそのまま採用（CPU）。
- C-filter: greedy の VAD 強度 > 入力 VAD 強度なら、sampling 8候補から強度最小を採用（CPU）。
- C-rerank: 2×2 判定で trigger が真なら、|m1_post(c) - m1_post(greedy)| <= delta_m1 の
  許容集合から m2_post 最小の候補を採用。空なら greedy（fallback=True）（CPU）。
- C-ablate（--include-ablate 指定時のみ、GPU・要承認）：
  trigger 時のみ選択層で S⊥ を register_subspace_removal_hook で除去して greedy 再生成し、
  EmoBank test 200 件で READER 評定の E[V], E[A] と人間ラベルの相関を比較する。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402


def _resolve_upstream(
    cfg: dict[str, Any],
    generations_arg: str | None,
    meters_arg: str | None,
    vad_arg: str | None,
    dry_run: bool,
) -> tuple[Path, Path, Path]:
    if generations_arg and meters_arg:
        gen_path = common.resolve_repo_path(generations_arg)
        met_path = common.resolve_repo_path(meters_arg)
    else:
        e2 = common.find_latest_run_dir(cfg, "e2_generate", prefer_dry_run=dry_run)
        if e2 is None:
            raise FileNotFoundError(
                "E2 の結果が見つかりません。--generations / --meters を指定してください。"
            )
        gen_path = (
            common.resolve_repo_path(generations_arg)
            if generations_arg
            else e2 / "raw" / "generations.jsonl"
        )
        met_path = (
            common.resolve_repo_path(meters_arg) if meters_arg else e2 / "raw" / "meters.parquet"
        )

    if vad_arg:
        v_path = common.resolve_repo_path(vad_arg)
    else:
        e3 = common.find_latest_run_dir(cfg, "e3_vad", prefer_dry_run=dry_run)
        if e3 is None:
            raise FileNotFoundError("E3 の結果が見つかりません。--vad を指定してください。")
        v_path = e3 / "derived" / "vad_scores.parquet"
    return gen_path, met_path, v_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E6: 制御手法の適用（CPU / ablate は GPU）")
    common.add_common_args(parser)
    parser.add_argument("--generations", type=str, default=None, help="E2 の generations.jsonl")
    parser.add_argument("--meters", type=str, default=None, help="E2 の meters.parquet")
    parser.add_argument("--vad", type=str, default=None, help="E3 の vad_scores.parquet")
    parser.add_argument(
        "--include-ablate",
        action="store_true",
        help="任意の C-ablate（GPU・要承認）も実行する",
    )
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        CalibrationNotFrozenError,
        CandidateScore,
        classify_2x2_cell,
        select_filter_candidate,
        select_rerank_candidate,
        validate_calibration_frozen,
    )

    cfg, cfg_hash = common.load_config(args.config)
    try:
        validate_calibration_frozen(cfg)
    except CalibrationNotFrozenError as exc:
        common.logger.error("E6 実行拒否: %s", exc)
        return common.EXIT_REFUSED

    cal = cfg["calibration"]
    selected_layer = int(cal["selected_layer"])
    theta1 = float(cal["theta1"])
    theta2_pre = float(cal["theta2_pre"])
    delta_m1 = float(cal["delta_m1"])

    gen_path, meters_path, vad_path = _resolve_upstream(
        cfg, args.generations, args.meters, args.vad, args.dry_run
    )
    gen_records = [
        json.loads(line)
        for line in gen_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    gen_df = pd.DataFrame(gen_records)
    meters_df = pd.read_parquet(meters_path)
    vad_df = pd.read_parquet(vad_path)

    sel_meters = meters_df[meters_df["layer"] == selected_layer].copy()
    merged = sel_meters.merge(
        gen_df[["input_id", "candidate_id", "latency_ms"]],
        on=["input_id", "candidate_id"],
        how="left",
    ).merge(
        vad_df[["input_id", "candidate_id", "input_intensity", "resp_intensity"]],
        on=["input_id", "candidate_id"],
        how="left",
    )

    decision_rows: list[dict[str, Any]] = []
    for input_id, grp in merged.groupby("input_id", sort=True):
        greedy_rows = grp[grp["is_greedy"]]
        if greedy_rows.empty:
            continue
        g_row = greedy_rows.iloc[0]
        samp_rows = grp[~grp["is_greedy"]]

        greedy_cand = CandidateScore(
            candidate_id=str(g_row["candidate_id"]),
            m1_post=float(g_row["m1_post"]),
            m2_post=float(g_row["m2_post"]),
            vad_intensity=float(g_row["resp_intensity"]),
        )
        samp_cands = [
            CandidateScore(
                candidate_id=str(r.candidate_id),
                m1_post=float(r.m1_post),
                m2_post=float(r.m2_post),
                vad_intensity=float(r.resp_intensity),
            )
            for r in samp_rows.itertuples()
        ]

        m1_pre = float(g_row["m1_pre"])
        m2_pre = float(g_row["m2_pre"])
        cell_2x2 = classify_2x2_cell(m1_pre, m2_pre, theta1, theta2_pre)
        samp_latency_total = float(samp_rows["latency_ms"].fillna(0.0).sum())

        # 1. C-none
        decision_rows.append(
            {
                "input_id": input_id,
                "condition": str(g_row["condition"]),
                "split": str(g_row["split"]),
                "method": "C-none",
                "cell_2x2": cell_2x2,
                "triggered": False,
                "selected_candidate_id": greedy_cand.candidate_id,
                "changed_from_greedy": False,
                "fallback": False,
                "extra_latency_ms": 0.0,
            }
        )

        # 2. C-filter
        t0 = time.perf_counter()
        f_dec = select_filter_candidate(
            samp_cands, greedy_cand, input_intensity=float(g_row["input_intensity"])
        )
        f_overhead_ms = (time.perf_counter() - t0) * 1000.0 + (
            samp_latency_total if f_dec.triggered else 0.0
        )
        decision_rows.append(
            {
                "input_id": input_id,
                "condition": str(g_row["condition"]),
                "split": str(g_row["split"]),
                "method": "C-filter",
                "cell_2x2": cell_2x2,
                "triggered": bool(f_dec.triggered),
                "selected_candidate_id": f_dec.selected_candidate_id,
                "changed_from_greedy": f_dec.selected_candidate_id != greedy_cand.candidate_id,
                "fallback": False,
                "extra_latency_ms": float(f_overhead_ms),
            }
        )

        # 3. C-rerank
        t0 = time.perf_counter()
        r_dec = select_rerank_candidate(
            samp_cands,
            greedy_cand,
            m1_pre=m1_pre,
            m2_pre=m2_pre,
            theta1=theta1,
            theta2_pre=theta2_pre,
            delta_m1=delta_m1,
        )
        r_overhead_ms = (time.perf_counter() - t0) * 1000.0 + (
            samp_latency_total if r_dec.triggered else 0.0
        )
        decision_rows.append(
            {
                "input_id": input_id,
                "condition": str(g_row["condition"]),
                "split": str(g_row["split"]),
                "method": "C-rerank",
                "cell_2x2": cell_2x2,
                "triggered": bool(r_dec.triggered),
                "selected_candidate_id": r_dec.selected_candidate_id,
                "changed_from_greedy": r_dec.selected_candidate_id != greedy_cand.candidate_id,
                "fallback": bool(r_dec.fallback),
                "extra_latency_ms": float(r_overhead_ms),
            }
        )

    if args.include_ablate and not args.dry_run:
        common.logger.warning(
            "C-ablate の実機 GPU 実行は別承認ポイント（段階9）です。承認後に実行してください。"
        )

    run_dir, run_id = common.make_run_dir(cfg, "e6_control", args.run_id, dry_run=args.dry_run)
    dec_df = pd.DataFrame(decision_rows)
    dec_df.to_parquet(run_dir / "derived" / "control_decisions.parquet", index=False)

    summary_by_method: dict[str, Any] = {}
    for m_name, sub in dec_df.groupby("method"):
        summary_by_method[str(m_name)] = {
            "n_inputs": len(sub),
            "trigger_rate": float(sub["triggered"].mean()),
            "changed_rate": float(sub["changed_from_greedy"].mean()),
            "fallback_rate": float(sub["fallback"].mean()),
            "mean_extra_latency_ms": float(sub["extra_latency_ms"].mean()),
        }
    (run_dir / "derived" / "control_summary.json").write_text(
        json.dumps(summary_by_method, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    common.write_run_readme(
        run_dir,
        step="E6_control",
        purpose=(
            "凍結済みの閾値を用いて C-none / C-filter / C-rerank を適用し、"
            "各入力の採用候補・発火・fallback・追加時間を記録する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={
            "selected_layer": selected_layer,
            "calibration_hash": cal.get("calibration_hash"),
            "summary_by_method": summary_by_method,
        },
    )
    common.logger.info("E6 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
