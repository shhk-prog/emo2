#!/usr/bin/env python3
"""R6: V1 Table 22（E4）を Primary 行で作り直し、V3 H1 を 2 つの基準で集計する。

背景:
- 投稿版 Table 22 は v1/scripts/build_paper_summary.py の `df_a1.iloc[0]`
  （α=1 の先頭行 = 最小の候補層）を採っていた。論文は Primary を l = l_R*
  （CSV の is_confirmatory=True の行）と定義しているので、その行で表を作り直す。
- V3 H1 の再現判定は、実装では Qwen の符号で揃えた s·Δ の CI 下限 > 0 だった。
  この方向基準は replication の結果を算出した後（2026-09-25）に導入されたので、
  事前指定としては扱わない。論文 Appendix P.49 の字句どおりの基準（Δ の CI 下限 > 0）
  と並べて報告する。

入力は読むだけで、出力は results/rebuttal/r6_corrections/<run_id>/ に新規作成する。
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    ReanalysisRun,
    h1_criteria,
    load_config,
)

FAMILY_LABEL = {
    "qwen": "Qwen 2.5 1.5B",
    "llama": "Llama 3.2 1B",
    "gemma": "Gemma 3 1B",
    "olmo": "OLMo 2 1B",
}


def e4_rows(run: ReanalysisRun, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    rows = []
    problems: list[str] = []
    for model in cfg["models"]:
        path = run.register_input(cfg["r6_corrections"]["e4_results_glob"].format(model=model))
        df = pd.read_csv(path)
        a1 = df[np.isclose(df["alpha"], 1.0)]
        if a1.empty:
            problems.append(f"{model}: α=1 の行がありません")
            continue
        published = a1.iloc[0]  # 投稿版の表が採った行（同じ選び方を再現）
        primary = a1[a1["is_confirmatory"].astype(bool)]
        if len(primary) != 1:
            problems.append(f"{model}: is_confirmatory=True の α=1 行が {len(primary)} 件です")
            continue
        primary = primary.iloc[0]
        family, variant = model.split("_")
        for ax, axis in (("V", "valence"), ("A", "arousal")):
            rows.append(
                {
                    "model": model,
                    "family": family,
                    "variant": variant,
                    "axis": axis,
                    "primary_layer": int(primary["layer"]),
                    "primary_relative_depth": float(primary["relative_depth"]),
                    "published_layer": int(published["layer"]),
                    "published_row_is_primary": int(published["layer"]) == int(primary["layer"]),
                    "matched": float(primary[f"aligned_matched_shift_{ax}"]),
                    "random_mean": float(primary[f"aligned_random_shift_{ax}"]),
                    "specificity": float(primary[f"aligned_specificity_{ax}"]),
                    "ci_low": float(primary[f"aligned_ci_95_low_{ax}"]),
                    "ci_high": float(primary[f"aligned_ci_95_high_{ax}"]),
                    "p": float(primary[f"aligned_p_val_{ax}"]),
                    "q_fdr": float(primary[f"aligned_p_fdr_{ax}"]),
                    "permutation_p": float(primary[f"aligned_permutation_p_{ax}"]),
                    "transfer_ratio": float(primary[f"transfer_ratio_{ax}"]),
                    # 同じタスク内の陽性対照（h_S,neu に Self 自身の差分を加える）
                    "self_to_self": float(primary[f"aligned_self_self_shift_{ax}"]),
                    "reader_to_reader": float(primary[f"aligned_reader_reader_shift_{ax}"]),
                    "published_specificity": float(published[f"aligned_specificity_{ax}"]),
                    "published_p": float(published[f"aligned_p_val_{ax}"]),
                    "published_q_fdr": float(published[f"aligned_p_fdr_{ax}"]),
                }
            )
    return pd.DataFrame(rows), problems


def _fmt(x: float, scale: float = 1e3, nd: int = 3) -> str:
    return "---" if not np.isfinite(x) else f"{x * scale:.{nd}f}"


def e4_latex(df: pd.DataFrame) -> str:
    lines = [
        r"% R6 で生成。Primary 行（is_confirmatory=True, alpha=1）。値は x10^-3（p, q を除く）。",
        r"\begin{tabular}{lllrrrrrrl}",
        r"\toprule",
        r"Family & Variant & Axis & Layer & Matched & Random & Specificity & 95\% CI "
        r"& Self$\to$Self & $p$ / $q$ \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        lines.append(
            f"{FAMILY_LABEL[r['family']]} & {r['variant'].capitalize()} & "
            f"{r['axis'].capitalize()} & {r['primary_layer']} & {_fmt(r['matched'])} & "
            f"{_fmt(r['random_mean'])} & {_fmt(r['specificity'])} & "
            f"[{_fmt(r['ci_low'], nd=2)}, {_fmt(r['ci_high'], nd=2)}] & "
            f"{_fmt(r['self_to_self'])} & {r['p']:.3f} / {r['q_fdr']:.3f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def h1_rows(run: ReanalysisRun, cfg: dict) -> tuple[pd.DataFrame, dict, list[str]]:
    summary = json.load(open(run.register_input(cfg["r6_corrections"]["h1_replication_summary"])))
    frozen = json.load(open(run.register_input(cfg["r6_corrections"]["h1_frozen_direction"])))
    signs = frozen["h1_replication_direction"]
    rows = []
    problems: list[str] = []
    for family, res in summary["family_wise_results"].items():
        for axis in ("valence", "arousal"):
            h = res["h1_dissociation"][axis]
            s_peak = int(signs[axis]["peak"])
            s_com = int(signs[axis]["center_of_mass"])
            peak = h1_criteria(h["delta_d_peak_ci"], s_peak)
            com = h1_criteria(h["delta_d_center_ci"], s_com)
            literal = peak["literal_p49"] and com["literal_p49"]
            aligned = peak["sign_aligned_post_hoc"] and com["sign_aligned_post_hoc"]
            saved = bool(h.get("h1_replication_pass"))
            if aligned != saved:
                problems.append(
                    f"{family}/{axis}: 再計算した符号整列基準 {aligned} が保存値 {saved} と不一致"
                )
            rows.append(
                {
                    "family": family,
                    "axis": axis,
                    "d_peak_decodability": h["d_d_star"],
                    "d_peak_causal": h["d_c_star"],
                    "delta_peak": h["delta_d_peak"],
                    "delta_peak_ci_low": h["delta_d_peak_ci"][0],
                    "delta_peak_ci_high": h["delta_d_peak_ci"][1],
                    "delta_com": h["delta_d_center"],
                    "delta_com_ci_low": h["delta_d_center_ci"][0],
                    "delta_com_ci_high": h["delta_d_center_ci"][1],
                    "qwen_sign_peak": s_peak,
                    "qwen_sign_com": s_com,
                    "pass_literal_p49": literal,
                    "pass_sign_aligned_post_hoc": aligned,
                    "saved_h1_replication_pass": saved,
                    "causal_peak_at_layer0": float(h["d_c_star"]) == 0.0,
                }
            )
    qwen_ref = {
        "discovery_model": frozen.get("discovery_model"),
        "empirical_values": frozen.get("empirical_values"),
        "criterion_status": (
            "sign-aligned criterion introduced 2026-09-25 after replication outputs "
            "(completed 2026-09-21); not treated as pre-specified"
        ),
    }
    return pd.DataFrame(rows), qwen_ref, problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    with ReanalysisRun.start("r6_corrections", args.config, cfg_hash, cfg["output_root"]) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    run.register_input(args.config)

    e4, e4_problems = e4_rows(run, cfg)
    h1, qwen_ref, h1_problems = h1_rows(run, cfg)

    run.write_csv("table22_e4_primary.csv", e4)
    run.write_text("table22_e4_primary.tex", e4_latex(e4))
    run.write_csv("h1_replication_two_criteria.csv", h1)

    n_mismatch = int((~e4["published_row_is_primary"]).sum() // 2) if not e4.empty else 0
    summary = {
        "table22": {
            "n_models": int(e4["model"].nunique()) if not e4.empty else 0,
            "n_models_published_row_not_primary": n_mismatch,
            "min_q_fdr_primary": float(e4["q_fdr"].min()) if not e4.empty else None,
            "any_primary_significant_q_lt_0_05": bool((e4["q_fdr"] < 0.05).any()),
            "max_abs_self_to_self": float(e4["self_to_self"].abs().max()) if not e4.empty else None,
        },
        "h1": {
            "n_family_axis": len(h1),
            "n_pass_literal_p49": int(h1["pass_literal_p49"].sum()),
            "n_pass_sign_aligned_post_hoc": int(h1["pass_sign_aligned_post_hoc"].sum()),
            "passing_sign_aligned_with_causal_peak_at_layer0": int(
                (h1["pass_sign_aligned_post_hoc"] & h1["causal_peak_at_layer0"]).sum()
            ),
            "qwen_reference": qwen_ref,
        },
        "problems": e4_problems + h1_problems,
    }
    run.write_json("summary.json", summary)
    run.notes += summary["problems"]
    manifest = run.finish()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
