#!/usr/bin/env python3
"""R1: V3 State Induction Gate の結果表（Appendix Q 復元）と閾値の感度分析。

- 事前指定の 4 基準（Sufficiency / Specificity / Endogenous relevance / Topic control）について、
  点推定・95% CI・閾値・判定を、本番 run と同設定の再実行 run の両方から表にする。
- Mediated attenuation（RQ3 Confirmation）の自然変位 T・遮断後 R・M・AR を表にする。
- 感度分析: Sufficiency と Specificity の閾値を、同じスコア空間での自然な
  Clinical–Neutral の Self 変位（RQ3 Confirmation の total_affective_shift）の
  割合として置き換えたときの判定。Attenuation ratio は無次元なので絶対値の格子で見る。
  感度分析は事後的なもので、事前指定の判定（NO_GO）を置き換えない。

入力は読むだけで、出力は results/rebuttal/r1_v3_gate/<run_id>/ に新規作成する。
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
import yaml

from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    ReanalysisRun,
    ci_passes,
    ci_upper_passes,
    gate_axis_decision,
    load_config,
)

AXES = (("v", "valence"), ("a", "arousal"))


def normalize_payload(payload: dict) -> dict:
    """archive の run は {results: {..., results: {...}, gate_decision: {...}}} と 1 段深い。"""
    inner = payload.get("results", {})
    if "slope_v_ci" not in inner and isinstance(inner.get("results"), dict):
        return {
            "results": inner["results"],
            "gate_decision": inner.get("gate_decision", payload.get("gate_decision", {})),
            "target_layer": inner.get("target_layer"),
            "completed_at": payload.get("completed_at"),
        }
    return {
        "results": inner,
        "gate_decision": payload.get("gate_decision", {}),
        "target_layer": payload.get("target_layer"),
        "completed_at": payload.get("completed_at"),
    }


def _ci(res: dict, key: str) -> tuple[float, float, float]:
    c = res[key]
    return float(c["point"]), float(c["ci_lower"]), float(c["ci_upper"])


def gate_rows(run_label: str, payload: dict, crit: dict) -> list[dict]:
    res = payload["results"]
    rows = []
    for ax, axis in AXES:
        specs = [
            ("sufficiency_slope", f"slope_{ax}_ci", "lower", crit["min_sufficiency_slope"]),
            ("specificity", f"specificity_{ax}_ci", "lower", crit["min_specificity_diff"]),
            (
                "endogenous_attenuation_ratio",
                f"attenuation_ratio_{ax}_ci",
                "lower",
                crit["min_necessity_attenuation"],
            ),
            ("topic_tvd", f"topic_tvd_{ax}_ci", "upper", crit["max_topic_tvd"]),
        ]
        for name, key, side, thr in specs:
            point, lo, hi = _ci(res, key)
            ok = ci_passes(lo, thr) if side == "lower" else ci_upper_passes(hi, thr)
            rows.append(
                {
                    "run": run_label,
                    "axis": axis,
                    "criterion": name,
                    "point": point,
                    "ci_low": lo,
                    "ci_high": hi,
                    "rule": f"CI_{side} {'>' if side == 'lower' else '<'} {thr}",
                    "threshold": thr,
                    "pass": ok,
                }
            )
    if "specificity_vs_random_ci" in res:  # 副次指標（保存は Valence のみ）
        for key, name in (
            ("specificity_vs_random_ci", "specificity_vs_random_valence_only"),
            ("specificity_vs_orthogonal_ci", "specificity_vs_orthogonal_valence_only"),
        ):
            point, lo, hi = _ci(res, key)
            rows.append(
                {
                    "run": run_label,
                    "axis": "valence",
                    "criterion": name,
                    "point": point,
                    "ci_low": lo,
                    "ci_high": hi,
                    "rule": "secondary (not a gate criterion)",
                    "threshold": np.nan,
                    "pass": np.nan,
                }
            )
    return rows


def recomputed_decision(rows: pd.DataFrame) -> dict[str, str]:
    out = {}
    for axis in ("valence", "arousal"):
        sub = rows[(rows["axis"] == axis) & rows["threshold"].notna()]
        out[axis] = gate_axis_decision(dict(zip(sub["criterion"], sub["pass"].astype(bool))))
    out["overall"] = "GO" if all(v == "GO" for v in out.values()) else "NO_GO"
    return out


def mediation_rows(med: dict) -> list[dict]:
    conf = med["confirmation"]
    rows = []
    for axis in ("valence", "arousal"):
        for key in (
            "total_affective_shift",
            "residual_shift_after_blocking",
            "mediated_attenuation",
            "attenuation_ratio",
        ):
            c = conf[axis][key]
            rows.append(
                {
                    "axis": axis,
                    "quantity": key,
                    "mean": float(c["mean"]),
                    "ci_low": float(c["ci_lower"]),
                    "ci_high": float(c["ci_upper"]),
                }
            )
    rows.append(
        {
            "axis": "both",
            "quantity": "meta",
            "mean": np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "mediator_layer": conf.get("mediator_layer"),
            "mediator_relative_depth": conf.get("mediator_relative_depth"),
            "n_total": conf.get("n_total"),
            "n_valid_ratio_v": conf.get("n_valid_ratio_v"),
            "n_valid_ratio_a": conf.get("n_valid_ratio_a"),
        }
    )
    return rows


def sensitivity_rows(
    run_label: str, payload: dict, natural: dict[str, float], r1cfg: dict, crit: dict
) -> list[dict]:
    res = payload["results"]
    rows = []
    for ax, axis in AXES:
        _, suf_lo, _ = _ci(res, f"slope_{ax}_ci")
        _, spe_lo, _ = _ci(res, f"specificity_{ax}_ci")
        _, ar_lo, _ = _ci(res, f"attenuation_ratio_{ax}_ci")
        _, _, tvd_hi = _ci(res, f"topic_tvd_{ax}_ci")
        topic_ok = ci_upper_passes(tvd_hi, crit["max_topic_tvd"])
        for frac in r1cfg["natural_shift_fractions"]:
            thr = frac * natural[axis]
            for ar_thr in r1cfg["attenuation_thresholds"]:
                passes = {
                    "sufficiency": ci_passes(suf_lo, thr),
                    "specificity": ci_passes(spe_lo, thr),
                    "endogenous": ci_passes(ar_lo, ar_thr),
                    "topic": topic_ok,
                }
                rows.append(
                    {
                        "run": run_label,
                        "axis": axis,
                        "natural_shift": natural[axis],
                        "fraction_of_natural_shift": frac,
                        "sufficiency_specificity_threshold": thr,
                        "attenuation_threshold": ar_thr,
                        "sufficiency_ci_low": suf_lo,
                        "specificity_ci_low": spe_lo,
                        "attenuation_ci_low": ar_lo,
                        **{f"pass_{k}": v for k, v in passes.items()},
                        "decision": gate_axis_decision(passes),
                    }
                )
    return rows


def _f(x: float) -> str:
    return f"{x:.5f}" if abs(x) < 0.01 else f"{x:.4f}"


def _rule_tex(rule: str) -> str:
    return (
        rule.replace("CI_lower", r"CI$_{\mathrm{low}}$")
        .replace("CI_upper", r"CI$_{\mathrm{high}}$")
        .replace(" > ", " $>$ ")
        .replace(" < ", " $<$ ")
    )


def gate_latex(df: pd.DataFrame) -> str:
    names = {
        "sufficiency_slope": "Sufficiency slope $\\gamma$",
        "specificity": "Specificity $S$",
        "endogenous_attenuation_ratio": "Endogenous relevance (AR)",
        "topic_tvd": "Topic control (TVD)",
    }
    prim = df[(df["run"] == "primary") & df["threshold"].notna()]
    lines = [
        "% R1 で生成。Qwen2.5-1.5B-Instruct, layer 14 (d = 0.519), prompt end, n_test = 58.",
        r"\begin{tabular}{lllll}",
        r"\toprule",
        r"Criterion & Valence [95\% CI] & Arousal [95\% CI] & Rule & Pass (V / A) \\",
        r"\midrule",
    ]
    for crit, label in names.items():
        v = prim[(prim["criterion"] == crit) & (prim["axis"] == "valence")].iloc[0]
        a = prim[(prim["criterion"] == crit) & (prim["axis"] == "arousal")].iloc[0]
        mark = {True: r"\checkmark", False: r"$\times$"}
        lines.append(
            f"{label} & {_f(v['point'])} [{_f(v['ci_low'])}, {_f(v['ci_high'])}] & "
            f"{_f(a['point'])} [{_f(a['ci_low'])}, {_f(a['ci_high'])}] & "
            f"{_rule_tex(v['rule'])}"
            f" & {mark[bool(v['pass'])]} / {mark[bool(a['pass'])]} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    with ReanalysisRun.start("r1_v3_gate", args.config, cfg_hash, cfg["output_root"]) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    r1 = cfg["r1_v3_gate"]
    run.register_input(args.config)

    v3cfg = yaml.safe_load(open(run.register_input(r1["v3_config"])))
    crit = v3cfg["gate_criteria"]

    payloads = {
        "primary": normalize_payload(json.load(open(run.register_input(r1["primary_run"]))))
    }
    for i, p in enumerate(r1["replicate_runs"], start=1):
        payloads[f"replicate_{i}"] = normalize_payload(json.load(open(run.register_input(p))))
    med = json.load(open(run.register_input(r1["mediation_run"])))
    natural = {
        axis: float(med["confirmation"][axis]["total_affective_shift"]["mean"])
        for axis in ("valence", "arousal")
    }

    gate = pd.DataFrame([r for label, pl in payloads.items() for r in gate_rows(label, pl, crit)])
    checks = {}
    for label, pl in payloads.items():
        mine = recomputed_decision(gate[gate["run"] == label])
        saved = pl["gate_decision"]
        checks[label] = {
            "recomputed": mine,
            "saved": {
                "valence": saved.get("decision_valence"),
                "arousal": saved.get("decision_arousal"),
                "overall": saved.get("decision"),
            },
            "match": mine["valence"] == saved.get("decision_valence")
            and mine["arousal"] == saved.get("decision_arousal")
            and mine["overall"] == saved.get("decision"),
            "target_layer": pl.get("target_layer"),
            "completed_at": pl.get("completed_at"),
        }

    sens = pd.DataFrame(
        [
            r
            for label, pl in payloads.items()
            for r in sensitivity_rows(label, pl, natural, r1, crit)
        ]
    )
    any_go = sens[sens["decision"] == "GO"]

    prim_res = payloads["primary"]["results"]
    relative = {
        axis: {
            "sufficiency_point_over_natural_shift": float(prim_res[f"slope_{ax}"]) / natural[axis],
            "prespecified_sufficiency_threshold_over_natural_shift": crit["min_sufficiency_slope"]
            / natural[axis],
        }
        for ax, axis in AXES
    }

    run.write_csv("gate_criteria_all_runs.csv", gate)
    run.write_text("gate_table_appendix_q.tex", gate_latex(gate))
    run.write_csv("mediated_attenuation_confirmation.csv", pd.DataFrame(mediation_rows(med)))
    run.write_csv("threshold_sensitivity.csv", sens)
    summary = {
        "prespecified_criteria": crit,
        "decision_checks": checks,
        "natural_self_shift_confirmation": natural,
        "relative_to_natural_shift": relative,
        "sensitivity": {
            "n_settings": len(sens),
            "n_settings_GO": len(any_go),
            "GO_settings": any_go[
                ["run", "axis", "fraction_of_natural_shift", "attenuation_threshold"]
            ].to_dict("records"),
            "note": "post-hoc sensitivity analysis; the pre-specified decision is unchanged",
        },
        "alpha_grid": prim_res.get("alpha_grid"),
        "dose_response_v": prim_res.get("dose_response_v"),
        "dose_response_a": prim_res.get("dose_response_a"),
        "reader_vs_self_direction_cosine": prim_res.get("alignment_reader_vs_self_directions"),
    }
    run.write_json("summary.json", summary)
    if not all(c["match"] for c in checks.values()):
        run.notes.append("再計算した判定が保存値と一致しない run があります（summary.json 参照）")
    manifest = run.finish()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
