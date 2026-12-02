#!/usr/bin/env python3
"""E2: δ・片側有意水準・M を事前固定する前の確認（CPU のみ。GPU・評価データを使わない）。

出力して `docs/decision_log.md` に残す根拠（U14）:
1. δ の根拠: 公表値 `behavioral_aipsy_coupling_rq4.csv` の `delta_coupling` の r の 95% 区間の半幅
   （公表済みの値。E2 の評価結果ではない）と、δ の位置。
2. 同値性の検出可能性: n=192 を仮定したシミュレーションで、差の 95% 区間の半幅の分布と、
   真の差が 0 のとき
   区間が [−δ, +δ] に収まる確率。収まる確率が低ければ、δ を黙って広げず、著者に再検討を求める。
3. 閾値 τ_D（帰無の D の 95 パーセンタイル）の推定精度: M 件の対照の復元抽出で標準誤差を出す。
   較正データが無い間は、パラメトリックなシミュレーション（明示）で M の影響だけを見る。
このスクリプトは評価用の採点結果（npz）を読まない。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from affective_empathy_eval import state_space as ss  # noqa: E402
from affective_empathy_eval.future_runs import FutureRun  # noqa: E402


def published_halfwidths(path: str | Path) -> dict[str, Any]:
    """公表値の delta_coupling（V・A）の 95% 区間の半幅。"""
    hw = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["correlation_type"] == "delta_coupling" and r["dimension"] in ("V", "A"):
                hw.append((float(r["ci_high"]) - float(r["ci_low"])) / 2.0)
    a = np.asarray(hw)
    return {
        "n": int(a.size),
        "min": float(a.min()),
        "median": float(np.median(a)),
        "max": float(a.max()),
    }


def delta_position(delta: float, hw: dict[str, Any]) -> dict[str, Any]:
    return {
        "delta": delta,
        "vs_min_halfwidth": delta - hw["min"],
        "vs_median_halfwidth": delta - hw["median"],
        "stricter_than_primary_uncertainty": bool(delta < hw["min"]),
    }


def simulate_equivalence(
    n: int,
    r_ref: float,
    noise_sd: float,
    delta: float,
    *,
    level: float,
    trials: int = 100,
    n_boot: int = 200,
    seed: int = 42,
) -> dict[str, Any]:
    """空間 s の Δ = 参照の Δ + 独立ノイズ のシナリオでの、差の区間の半幅と、[−δ, +δ] に収まる確率。

    ノイズの大きさ ``noise_sd``（参照の Δ の標準偏差を 1 とした値）は仮定で、実測ではない。
    **ノイズが大きいと空間 s の相関が減衰し、真の差は 0 でなくなる**ので、noise_sd が大きい行の
    確率は「差がないときの検出力」ではなく、そのシナリオでの結果にすぎない。
    noise_sd が小さい行（推定が強く相関する場面）が、区間の半幅の下限の目安になる。
    """
    rng = np.random.default_rng(seed)
    cov = np.array([[1, r_ref], [r_ref, 1]])
    halfs, inside = [], 0
    for _ in range(trials):
        base = rng.multivariate_normal([0, 0], cov, size=n)
        noisy = base + noise_sd * rng.standard_normal(base.shape)
        d = ss.paired_corr_diff_ci(
            noisy[:, 0],
            noisy[:, 1],
            base[:, 0],
            base[:, 1],
            n_boot=n_boot,
            seed=int(rng.integers(1_000_000)),
            level=level,
        )
        halfs.append((d["ci_upper"] - d["ci_lower"]) / 2.0)
        inside += int(ss.equivalence_verdict(d, delta)["robust"])
    return {
        "n": n,
        "r_ref": r_ref,
        "assumed_noise_sd": noise_sd,
        "halfwidth_median": float(np.median(halfs)),
        "halfwidth_p90": float(np.percentile(halfs, 90)),
        "p_inside_delta": inside / trials,
        "trials": trials,
        "basis": "simulation (assumption, not data)",
    }


def tau_precision(d_null: np.ndarray, *, n_boot: int = 1000, seed: int = 42) -> dict[str, Any]:
    """τ_D（D の 95 パーセンタイル）の標準誤差（対照の復元抽出）。"""
    rng = np.random.default_rng(seed)
    taus = [
        ss.null_threshold_d(rng.choice(d_null, size=len(d_null), replace=True))
        for _ in range(n_boot)
    ]
    return {
        "m": int(len(d_null)),
        "tau_d": ss.null_threshold_d(d_null),
        "se": float(np.std(taus)),
        "ci95": [float(np.percentile(taus, 2.5)), float(np.percentile(taus, 97.5))],
    }


def simulated_null_d(m: int, seed: int = 42) -> np.ndarray:
    """較正データが無い間の、M の影響だけを見るための仮の D の分布。

    G1 の観測域に合わせた小さな値（シミュレーション。実測ではない）。
    """
    rng = np.random.default_rng(seed)
    return np.abs(rng.normal(0.005, 0.003, size=m))


def precheck(cfg: dict[str, Any], *, null_d: np.ndarray | None = None) -> dict[str, Any]:
    e2 = cfg["spec"]
    cmp_, nc = e2["comparison"], e2["null_controls"]
    hw = published_halfwidths(ROOT / cmp_["published_csv"])
    delta = float(cmp_["delta"])
    sims = [
        simulate_equivalence(
            int(cmp_.get("n_pairs_expected", 192)),
            r,
            ns,
            delta,
            level=float(cmp_["difference_ci"]["level"]),
        )
        for r in (0.3, 0.6, 0.85)
        for ns in (0.1, 0.3)
    ]
    ms = {}
    for m in sorted({50, 100, int(nc["m"]), 400}):
        d = null_d[:m] if (null_d is not None and len(null_d) >= m) else simulated_null_d(m)
        ms[str(m)] = {
            **tau_precision(d),
            "basis": "calibration" if null_d is not None else "simulation",
        }
    return {
        "delta_basis": {
            "published_delta_coupling_ci_halfwidth": hw,
            "position": delta_position(delta, hw),
        },
        "equivalence_detectability": sims,
        "tau_precision_by_m": ms,
        "one_sided_percentile": e2["identifiability"]["null_percentile"],
        "multiplicity": {
            "n_model_space_task_cells": len(e2["model"]["variants"]) * len(e2["spaces"]) * 2,
            "correction": (
                "none（識別性は必要条件の確認。(モデル×空間×課題) のすべてで満たすことを要求する）"
            ),
        },
        "provisional_values": {
            "delta": delta,
            "m": nc["m"],
            "null_percentile": e2["identifiability"]["null_percentile"],
        },
        "reads_evaluation_scores": False,
        "note": "固定の判断は著者。結果と採用値の根拠を決定ログに登録してから、評価データを見る",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e2_state_space.yaml")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--null-d-npy", help="較正データの D の配列（あれば使う）")
    ap.add_argument("--run-kind", default="cpu_analysis", choices=["cpu_test", "cpu_analysis"])
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    exp = cfg["experiment"]
    root = exp["cpu_test_output_root"] if args.run_kind == "cpu_test" else exp["output_root"]
    run = FutureRun(root, "e2_precheck", args.run_id, experiment_id="e2", run_kind=args.run_kind)
    run.start(spec_hash="precheck", protect_roots=exp["protect_roots"], code_files=[__file__])
    try:
        null_d = np.load(args.null_d_npy) if args.null_d_npy else None
        res = precheck(cfg, null_d=null_d)
        run.write_json("precheck.json", res)
        run.finish("completed")
    except Exception:
        run.finish("failed")
        raise
    print(json.dumps({"out": str(run.out_dir)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
