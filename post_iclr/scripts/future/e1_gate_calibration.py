#!/usr/bin/env python3
"""E1: Gate 閾値 `min_sufficiency_slope` の探索的な較正（CPU のみ）。

位置づけ（U12・U9）: 自然差の向き u_i を使う**探索的な較正**。
得られた閾値を既存の Gate へ直接適用しない。
Gate の較正完了とも、Gate 全体の GO とも主張しない。出力は十分性の 1 項目の判定にとどまる。

効果量は Gate と同じ ``interventions.estimate_interventional_slope``（ペアごとの OLS の傾き）。
較正用と評価用で、α の格子・傾きの定義・符号・集計・集計単位を
``slope_spec`` に統一する（ハッシュ検査）。

閾値の式（軸 a ∈ {V, A}。**絶対値は取らない**）:
- m^a = 較正のブートストラップ分布 {Γ*_b} の中央値（B=1000、seed 42。
  事前固定した推定量。元データの点推定も併記）
- 規則 B（主）: θ_B = 0.5·m。m > 0 かつ 較正の区間下限 > 0 のときだけ定義。未定義は not_evaluable
- 規則 A（感度）: θ_A = 較正の区間下限（> 0 のときだけ定義）
- 規則 C（感度）: θ_C = c·n̄, n̄ = mean(σ·ΔE)（σ は事前固定の符号表。n̄ > 0 のときだけ定義）
- 判定: 評価の区間下限 > θ（厳密な `>`）。V・A の両方を満たしたとき met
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
sys.path[:0] = [str(ROOT / "src"), str(Path(__file__).resolve().parent)]

from affective_empathy_eval.future_prereg import (  # noqa: E402
    FROZEN_MARKER,
    PreregError,
    assert_no_reserved,
    spec_hash,
)
from affective_empathy_eval.interventions import estimate_interventional_slope  # noqa: E402

AXES = ("V", "A")


class SlopeSpecMismatchError(PreregError):
    """較正用と評価用の slope_spec が一致しない。"""


# --------------------------------------------------------------------------- 傾きと集計
def per_pair_slopes(alpha_grid: list[float], shifts: np.ndarray) -> np.ndarray:
    """ペアごとの傾き γ_i = Cov(α, shift_i)/Var(α)（Gate と同じ関数）。shifts: (ペア, α)。"""
    s = np.asarray(shifts, dtype=np.float64)
    return np.asarray([estimate_interventional_slope(alpha_grid, row) for row in s])


def bootstrap_mean(values: np.ndarray, *, n_boot: int, seed: int, level: float) -> dict[str, Any]:
    """ペア単位の復元抽出。``statistics.compute_bootstrap_ci`` と同じ手順（rng.choice）で、
    分布の中央値（事前固定の推定量）も返す。元データの点推定（平均）も併記する。

    回数・seed・水準は既定値を持たない（設定の ``slope_spec.bootstrap`` を呼び出し側が渡す）。
    """
    arr = np.asarray(values, dtype=np.float64)
    rng = np.random.default_rng(seed)
    n = len(arr)
    boots = np.asarray([np.mean(rng.choice(arr, size=n, replace=True)) for _ in range(n_boot)])
    a = 1.0 - level
    return {
        "point_estimate": float(np.mean(arr)),
        "bootstrap_median": float(np.median(boots)),
        "ci_lower": float(np.percentile(boots, 100 * a / 2)),
        "ci_upper": float(np.percentile(boots, 100 * (1 - a / 2))),
        "n": int(n),
    }


# --------------------------------------------------------------------------- 閾値
def thresholds_for_axis(
    cal: dict[str, Any], aligned_natural_mean: float | None, *, b_factor: float, c: float
) -> dict[str, Any]:
    """規則 A/B/C。未定義は None と理由を返す（絶対値・符号反転・床値は使わない）。"""
    m = cal["bootstrap_median"]
    lo = cal["ci_lower"]
    out: dict[str, Any] = {"B": None, "A": None, "C": None, "reasons": {}}
    if m > 0 and lo > 0:
        out["B"] = b_factor * m
    else:
        out["reasons"]["B"] = "undefined: median<=0 or calibration CI lower<=0"
    if lo > 0:
        out["A"] = lo
    else:
        out["reasons"]["A"] = "undefined: calibration CI lower<=0"
    if aligned_natural_mean is not None and aligned_natural_mean > 0:
        out["C"] = c * aligned_natural_mean
    else:
        out["reasons"]["C"] = "undefined: aligned natural displacement<=0"
    return out


def judge_axis(eval_stats: dict[str, Any], theta: float | None) -> dict[str, Any]:
    """区間下限 > θ（厳密な `>`。等しければ満たさない）。θ が未定義なら not_evaluable。"""
    if theta is None:
        return {"status": "not_evaluable", "pass": None, "theta": None}
    return {
        "status": "evaluated",
        "pass": bool(eval_stats["ci_lower"] > theta),
        "theta": float(theta),
        "ci_lower": eval_stats["ci_lower"],
    }


def required_n(gamma_cal: float, theta: float, s: float, z_alpha: float, z_power: float) -> float:
    """検出力の目標のための標本数 N ≥ ((z_α + z_power)·s / (Γ − θ))²。Γ ≤ θ なら inf。"""
    gap = gamma_cal - theta
    if gap <= 0 or s <= 0:
        return float("inf") if gap <= 0 else 0.0
    return float(((z_alpha + z_power) * s / gap) ** 2)


# --------------------------------------------------------------------------- ラベル
def decide_label(
    axis_results: dict[str, dict[str, Any]],
    *,
    labels: dict[str, str],
    strong_detected: bool,
    identity_ok: bool,
    independent: bool,
    allow_confirmatory: bool,
) -> dict[str, Any]:
    """出力のラベル。確証的になれる条件は、独立性を満たし、かつ設定が許す場合だけ（U4・U12）。

    not_evaluable: 恒等性の不成立、強い対照の未検出、いずれかの軸の θ が未定義。
    Gate 全体を示す語は出さない。
    """
    confirmatory = bool(independent and allow_confirmatory)
    undefined = any(r["status"] == "not_evaluable" for r in axis_results.values())
    if not identity_ok or not strong_detected or undefined:
        core = labels["not_evaluable"]
    elif all(r["pass"] for r in axis_results.values()):
        core = labels["met"]
    else:
        core = labels["not_met"]
    label = (
        core
        if (confirmatory or core == labels["not_evaluable"])
        else (labels["exploratory_prefix"] + core)
    )
    return {
        "label": label,
        "confirmatory": confirmatory,
        "calibration_status": "exploratory",
        "gate_claim": "none",
        "scope": "min_sufficiency_slope_only",
    }


# --------------------------------------------------------------------------- 入出力
def read_rows(path: str | Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def slopes_by_axis(rows: list[dict[str, str]]) -> dict[str, np.ndarray]:
    return {a: np.asarray([float(r["gamma"]) for r in rows if r["axis"] == a]) for a in AXES}


def identity_from_rows(rows: list[dict[str, str]], alpha0_column: str = "shift_alpha_+0.0") -> bool:
    """α=0 の shift がすべて厳密に 0.0 か（実データで確かめる）。

    列が無ければ確認できない（False）。
    """
    if not rows or alpha0_column not in rows[0]:
        return False
    return all(float(r[alpha0_column]) == 0.0 for r in rows)


def aligned_natural_by_axis(rows: list[dict[str, str]]) -> dict[str, float]:
    return {
        a: float(np.mean([float(r["aligned_natural"]) for r in rows if r["axis"] == a]))
        for a in AXES
    }


def strong_beta(rows: list[dict[str, str]], n_boot: int, seed: int) -> dict[str, Any]:
    """強い対照: β = Σ s·n / Σ n²（ペア単位の復元抽出の区間）。区間下限 > 0 で検出。"""
    s = np.asarray([float(r["strong_shift"]) for r in rows])
    n = np.asarray([float(r["natural_displacement"]) for r in rows])
    if len(s) == 0 or float(np.sum(n**2)) == 0.0:
        return {"detected": False, "reason": "degenerate"}
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        i = rng.integers(0, len(s), size=len(s))
        den = float(np.sum(n[i] ** 2))
        if den > 0:
            boots.append(float(np.sum(s[i] * n[i]) / den))
    lo = float(np.percentile(boots, 2.5))
    return {
        "beta": float(np.sum(s * n) / np.sum(n**2)),
        "ci_lower": lo,
        "detected": bool(lo > 0),
    }


def run_calibration(
    cfg: dict[str, Any],
    cal_rows: list[dict[str, str]],
    eval_rows: list[dict[str, str]],
    *,
    cal_slope_spec_hash: str,
    eval_slope_spec_hash: str,
    independence: dict[str, Any],
    identity_ok: bool,
) -> dict[str, Any]:
    """較正データから閾値を作り、評価データで十分性の 1 項目を判定する。

    ``identity_ok`` は必須（既定値なし）。呼び出し側が実データから確かめた結果を渡す（R-05）。
    ``independence`` は、入力ファイルから再検証した結果（``verified: true``）のときだけ
    独立と扱う。自己申告の JSON だけでは確証的ラベルにならない（R-02）。
    """
    spec = cfg["spec"]
    ss = spec["slope_spec"]
    expected = spec_hash(ss)
    if not (cal_slope_spec_hash == eval_slope_spec_hash == expected):
        raise SlopeSpecMismatchError(
            "較正用と評価用の slope_spec のハッシュが一致しない"
            "（α 格子・傾き・符号・集計・単位の統一）"
        )
    bs = ss["bootstrap"]
    th = spec["threshold"]
    pw = spec["power"]
    cal_slopes, ev_slopes = slopes_by_axis(cal_rows), slopes_by_axis(eval_rows)
    nat = aligned_natural_by_axis(cal_rows)
    axes_out: dict[str, Any] = {}
    judged: dict[str, dict[str, Any]] = {}
    for a in AXES:
        cal = bootstrap_mean(cal_slopes[a], n_boot=bs["n_boot"], seed=bs["seed"], level=bs["level"])
        ev = bootstrap_mean(ev_slopes[a], n_boot=bs["n_boot"], seed=bs["seed"], level=bs["level"])
        thr = thresholds_for_axis(cal, nat[a], b_factor=th["B_factor"], c=th["rule_C_c"])
        res = {r: judge_axis(ev, thr[r]) for r in ("B", "A", "C")}
        judged[a] = res["B"]  # 主は規則 B
        s = float(np.std(cal_slopes[a], ddof=1)) if len(cal_slopes[a]) > 1 else 0.0
        n_req = (
            required_n(cal["bootstrap_median"], thr["B"], s, pw["z_alpha"], pw["z_power"])
            if thr["B"] is not None
            else None
        )
        axes_out[a] = {
            "calibration": cal,
            "evaluation": ev,
            "thresholds": {k: thr[k] for k in ("B", "A", "C")},
            "threshold_undefined_reasons": thr["reasons"],
            "judgement": res,
            "primary_rule": "B",
            "required_n_for_power": n_req,
            "n_evaluation": ev["n"],
        }
    strong = {
        a: strong_beta(
            [r for r in cal_rows if r["axis"] == a and r.get("strong_shift") not in (None, "")],
            bs["n_boot"],
            bs["seed"],
        )
        for a in AXES
    }
    decision = decide_label(
        judged,
        labels=spec["labels"],
        strong_detected=all(bool(v.get("detected")) for v in strong.values()),
        identity_ok=identity_ok,
        independent=bool(independence.get("independent")) and independence.get("verified") is True,
        allow_confirmatory=bool(spec["allow_confirmatory_labels"]),
    )
    result = {
        "decision": decision,
        "axes": axes_out,
        "strong_control": strong,
        "slope_spec_hash": expected,
        "independence": independence,
        "note": (
            "探索的な較正。得られた θ を既存の Gate へ直接適用しない。Gate 全体の判定は行わない"
        ),
    }
    assert_no_reserved(result, "e1_result")
    return result


def reverify_from_files(
    cfg: dict[str, Any],
    claimed: dict[str, Any],
    cal_rows: list[dict[str, str]],
    eval_rows: list[dict[str, str]],
    *,
    stimuli_csv: str | None,
    ids_csv: str | None,
    provenance_json: str | None,
) -> dict[str, Any]:
    """独立性を実入力から再検証する（R-02）。入力が足りなければ確認できない扱い（独立と言わない）。

    実入力: 確定済みの刺激 CSV（本文）、ID ファイル（決定ログの登録ハッシュと照合）、
    出所の記録、既存の 192 ペア。申告 JSON（claimed）は照合の対象にすぎない。
    """
    from affective_empathy_eval.future_prereg import (
        decision_log_has,
        reverify_independence,
        sha256_file,
    )

    spec, exp = cfg["spec"], cfg["experiment"]
    st = spec["stimuli"]
    if not (stimuli_csv and ids_csv and provenance_json):
        # 独立性を確認できない: 申告が独立でも採用しない。確証的ラベルは出ない
        return {
            "independent": False,
            "verified": False,
            "verification_failures": ["stimuli_ids_or_provenance_not_provided"],
            "verified_from": "none",
            "claimed_independent_ignored": bool(claimed.get("independent")),
        }
    from e1_stimulus_split import read_existing, read_pairs  # noqa: PLC0415

    ids_rows = read_rows(ids_csv)
    ids_sha = sha256_file(ids_csv)
    frozen = ids_sha if decision_log_has(exp["decision_log"], FROZEN_MARKER, ids_sha) else None
    return reverify_independence(
        cal_pair_ids=[r["pair_id"] for r in cal_rows],
        eval_pair_ids=[r["pair_id"] for r in eval_rows],
        stimuli_rows=read_pairs(stimuli_csv),
        ids_rows=ids_rows,
        existing=read_existing(ROOT / st["existing_pairs_path"]),
        provenance=json.loads(Path(provenance_json).read_text(encoding="utf-8")),
        stimuli_file_sha256=sha256_file(stimuli_csv),
        frozen_ids_sha256=frozen,
        shingle_n=st["near_duplicate"]["shingle_n"],
        jaccard_ge=st["near_duplicate"]["jaccard_ge"],
        claimed=claimed,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e1_positive_control.yaml")
    ap.add_argument("--calibration-csv", required=True)
    ap.add_argument("--evaluation-csv", required=True)
    ap.add_argument("--independence-json", required=True)
    # 独立性の再検証に使う実入力（無ければ確認できない扱いで、確証的ラベルは出ない）
    ap.add_argument("--stimuli-csv", help="確定済みの新刺激集合（本文を含む）")
    ap.add_argument("--ids-csv", help="確定済みの ID ファイル（e1_stimulus_split の ids.csv）")
    ap.add_argument("--provenance-json", help="出所の記録")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--run-kind", default="cpu_analysis", choices=["cpu_test", "cpu_analysis"])
    args = ap.parse_args(argv)
    from affective_empathy_eval.future_prereg import require_prereg_row
    from affective_empathy_eval.future_runs import FutureRun, output_root_for

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    exp = cfg["experiment"]
    sh = spec_hash(cfg["spec"])
    if args.run_kind == "cpu_analysis":
        require_prereg_row(exp["decision_log"], "e1", sh)
    claimed = json.loads(Path(args.independence_json).read_text(encoding="utf-8"))
    cal_rows, eval_rows = read_rows(args.calibration_csv), read_rows(args.evaluation_csv)
    # 改ざん・取り違えは出力先を作る前に拒否する（PreregError）
    indep = reverify_from_files(
        cfg,
        claimed,
        cal_rows,
        eval_rows,
        stimuli_csv=args.stimuli_csv,
        ids_csv=args.ids_csv,
        provenance_json=args.provenance_json,
    )
    root = output_root_for(exp, args.run_kind)
    inputs = [args.calibration_csv, args.evaluation_csv, args.independence_json]
    inputs += [p for p in (args.stimuli_csv, args.ids_csv, args.provenance_json) if p]
    run = FutureRun(
        root,
        exp["analysis"],
        args.run_id,
        experiment_id="e1",
        run_kind=args.run_kind,
        inputs=inputs,
    )
    run.start(
        spec_hash=sh,
        protect_roots=exp["protect_roots"],
        independence=indep,
        code_files=[__file__],
        upstream_api=cfg["spec"]["upstream_api"],
        repo_root=ROOT,
    )
    try:
        ss_hash = spec_hash(cfg["spec"]["slope_spec"])
        res = run_calibration(
            cfg,
            cal_rows,
            eval_rows,
            cal_slope_spec_hash=ss_hash,
            eval_slope_spec_hash=ss_hash,
            independence=indep,
            identity_ok=identity_from_rows(cal_rows) and identity_from_rows(eval_rows),
        )
        run.write_json("e1_result.json", res)
        run.finish("completed", summary={"label": res["decision"]["label"]})
    except Exception:
        run.finish("failed")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
