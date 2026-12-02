#!/usr/bin/env python3
"""R2c: 本文から再計算した語数による語数交絡の追加感度分析。CPU のみ。

R2b（`r2b_wordcount_control.py`）は Behavioral raw CSV の `word_count` 列をそのまま使った。
この列は本文の空白区切りの語数と 48% しか一致しない（R2b の verification.csv の参考値）。
R2c は R2b の解析（192 組・8 モデル・V/A/D・C0〜C4・探索 E1/E2・seed 42・bootstrap 1000）を
そのまま再現し、語数の定義だけを本文から計算した値に置き換えて比べる。

指標（metric）:
  words            本文の空白区切りの語数 len(text.split())（主たる代替指標）
  chars            本文の文字数 len(text.strip())（補助）
  sentences        本文の文数（. ! ? 。！？ の後の区切り。最低 1）（補助）
  stored_word_count 保存済み `word_count` 列（R2b の再現確認用。判定には使わない）

R2b の関数（analyze_model・assign_fdr・wide_table）を呼ぶだけで、解析式は複製しない。
`word_count` 列を指標で差し替えた表を渡す。bootstrap の添字は R2b と同じ（同じ seed・同じ乱数列）
なので、R2b との差は語数の定義の差だけである。

R2b との比較（r2c_vs_stored.csv）: モデル × 軸 × 分析ごとに、
推定値・CI・Δr の差（再計算 − 保存値版）。
stored_word_count は R2b の保存済み r2b_long.csv と一致しなければならない
（検証。失敗は終了コード 1）。
C0（無調整）は語数を使わないので、全指標で R2b と一致しなければならない。

Δr = 0.05 は記述的な目安で、同等性や交絡の不存在の基準ではない。
事後的な感度分析で、主解析も R2b の保存結果も置き換えない（新しい run_id に書く）。

出力（results/rebuttal/r2c_wordcount_recomputed/<run_id>/、ReanalysisRun。既存ファイルは上書きしない）:
  r2c_long.csv                metric × モデル × 軸 × 分析の推定値・CI・p・q・Δr
  r2c_wide.csv                metric × モデル × 軸の無調整・調整後の相関と Δr
  r2c_descriptives.csv        metric × モデルの ΔWC の分布
  r2c_vs_stored.csv           保存済み R2b との差
  wordcount_definition_agreement.csv  保存済み word_count 列と各指標の一致度
  verification.csv            検証（失敗が 1 つでもあれば終了コード 1）
  summary.json                範囲・件数・方法・指標ごとの要約
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2b_wordcount_control as r2b  # noqa: E402
from g1_common import PROJECT_ROOT  # noqa: E402,F401  (sys.path にプロジェクトルートを入れる)

from affective_empathy_eval.reanalysis import (  # noqa: E402
    ReanalysisRun,
    load_config,
    pearson,
    resolve,
)

DEFAULT_CONFIG = "configs/rebuttal_reanalysis.yaml"
ANALYSIS = "r2c_wordcount_recomputed"
# 指標の役割。stored_word_count は R2b の再現確認用（判定・要約の対象にしない）
METRICS: dict[str, str] = {
    "words": "primary_alternative",
    "chars": "auxiliary",
    "sentences": "auxiliary",
    "stored_word_count": "reproduction_of_r2b",
}
SENTENCE_SPLIT = re.compile(r"(?<=[.!?。！？])\s+")
TOL_REPRO = 1e-9  # stored_word_count と保存済み R2b の一致許容（同じ関数・同じ seed）
TOL_C0 = 1e-12  # C0 は語数を使わない
COMPARE_COLUMNS = [
    "estimate",
    "ci_low",
    "ci_high",
    "p",
    "delta_r",
    "delta_r_ci_low",
    "delta_r_ci_high",
]


# ---------------------------------------------------------------------------
# 語数の定義（純関数）
# ---------------------------------------------------------------------------
def count_words(text: str) -> int:
    """空白区切りの語数。"""
    return len(str(text).split())


def count_chars(text: str) -> int:
    """前後の空白を除いた文字数（内部の空白・改行は 1 文字として数える）。"""
    return len(str(text).strip())


def count_sentences(text: str) -> int:
    """文数。. ! ? 。！？ の直後に空白が続く位置で区切る。空でなければ最低 1。"""
    s = str(text).strip()
    if not s:
        return 0
    return len([p for p in SENTENCE_SPLIT.split(s) if p.strip()]) or 1


METRIC_FUNCS = {"words": count_words, "chars": count_chars, "sentences": count_sentences}


def with_metric(df: pd.DataFrame, metric: str) -> pd.DataFrame:
    """`word_count` 列を指標で差し替えた表を返す（元の表は変えない）。

    stored_word_count は差し替えない。本文が無い・空の行があれば ValueError。
    """
    out = df.copy()
    if metric == "stored_word_count":
        return out
    if metric not in METRIC_FUNCS:
        raise ValueError(f"未知の指標: {metric}")
    if "text" not in out.columns:
        raise ValueError("text 列がありません")
    txt = out["text"]
    if txt.isna().any() or (txt.astype(str).str.strip() == "").any():
        raise ValueError("text に欠損または空文字があります")
    out["word_count"] = txt.astype(str).map(METRIC_FUNCS[metric]).astype(int)
    if (out["word_count"] <= 0).any():
        raise ValueError(f"{metric}: 0 以下の値があります")
    return out


def compare_with_stored(long: pd.DataFrame, stored: pd.DataFrame) -> pd.DataFrame:
    """metric 付きの long と R2b の保存済み long を (model, axis, analysis) で突き合わせ、差を返す。

    差 = 再計算 − 保存値版。保存側に行が無い分析（desc_corr_*）は除く。欠けがあれば ValueError。
    """
    keys = ["model", "axis", "analysis"]
    cols = keys + COMPARE_COLUMNS
    s = stored[cols].rename(columns={c: f"stored_{c}" for c in COMPARE_COLUMNS})
    base = long[["metric"] + cols]
    merged = base.merge(s, on=keys, how="left", validate="many_to_one")
    miss = merged["stored_estimate"].isna() & merged["estimate"].notna()
    if miss.any():
        raise ValueError(f"保存済み R2b に対応行がありません: {merged.loc[miss, keys].head()}")
    for c in COMPARE_COLUMNS:
        merged[f"diff_{c}"] = merged[c] - merged[f"stored_{c}"]
    return merged


def agreement_table(df_by_model: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """保存済み word_count 列と各指標の一致度（clinical・neutral 両方の行）。"""
    rows = []
    for model, df in df_by_model.items():
        sub = df[df["split"].isin(["clinical", "neutral"])]
        stored = sub["word_count"].to_numpy(dtype=float)
        for metric, fn in METRIC_FUNCS.items():
            new = sub["text"].astype(str).map(fn).to_numpy(dtype=float)
            rows.append(
                {
                    "model": model,
                    "metric": metric,
                    "n_texts": len(sub),
                    "exact_match_rate_with_stored": float(np.mean(new == stored)),
                    "pearson_with_stored": pearson(new, stored),
                    "mean_diff_new_minus_stored": float(np.mean(new - stored)),
                    "max_abs_diff": float(np.max(np.abs(new - stored))),
                }
            )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 要約
# ---------------------------------------------------------------------------
def summarize_metric(long_m: pd.DataFrame) -> dict:
    """1 指標の C0〜C4 の要約（R2b の summary.json の by_condition_VA と同じ項目）。"""
    prim = long_m[(long_m["role"] == "primary_VA") & long_m["analysis"].isin(r2b.CONDITIONS)]
    out: dict = {}
    for c in r2b.CONDITIONS:
        s = prim[prim["analysis"] == c]
        entry = {
            "n_tests": int(len(s)),
            "estimate_min": float(s["estimate"].min()),
            "estimate_max": float(s["estimate"].max()),
            "estimate_median": float(s["estimate"].median()),
            "n_ci_low_gt_0": int((s["ci_low"] > 0).sum()),
            "n_q_lt_0_05": int((s["q"] < 0.05).sum()),
        }
        if c != "C0":
            entry.update(
                delta_r_min=float(s["delta_r"].min()),
                delta_r_max=float(s["delta_r"].max()),
                n_delta_r_ge_0p05=int((s["delta_r"] >= r2b.DELTA_R_MARK).sum()),
                delta_r_ge_0p05_model_axis=[
                    f"{r.model}/{r.axis}" for r in s.itertuples() if r.delta_r >= r2b.DELTA_R_MARK
                ],
                n_delta_r_ci_excludes_0=int(
                    ((s["delta_r_ci_low"] > 0) | (s["delta_r_ci_high"] < 0)).sum()
                ),
            )
        out[c] = entry
    return out


def summarize_vs_stored(cmp_m: pd.DataFrame) -> dict:
    """指標ごとの保存値版との差（V/A 主解析 16 組の C0〜C4）。"""
    s = cmp_m[cmp_m["axis"].isin(r2b.FDR_AXES) & cmp_m["analysis"].isin(r2b.CONDITIONS)]
    out: dict = {}
    for c in r2b.CONDITIONS:
        x = s[s["analysis"] == c]
        out[c] = {
            "max_abs_diff_estimate": float(x["diff_estimate"].abs().max()),
            "max_abs_diff_ci_low": float(x["diff_ci_low"].abs().max()),
            "max_abs_diff_ci_high": float(x["diff_ci_high"].abs().max()),
        }
        if c != "C0":
            out[c]["max_abs_diff_delta_r"] = float(x["diff_delta_r"].abs().max())
    return out


# ---------------------------------------------------------------------------
# 実行
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="R2c: 本文から再計算した語数での語数交絡（CPU のみ）")
    p.add_argument("--config", default=DEFAULT_CONFIG)
    p.add_argument(
        "--r2b-long",
        default=None,
        help="比較対象の R2b の r2b_long.csv。省略時は r2b_wordcount_control/ の唯一の run",
    )
    p.add_argument(
        "--r2-long", default=None, help="R2 の r2_long.csv（R2b と同じ。省略時は唯一の run）"
    )
    p.add_argument("--run-id", default=None)
    return p.parse_args(argv)


def _find_unique(cfg: dict, subdir: str, fname: str, arg: str | None) -> Path:
    if arg:
        return resolve(arg)
    found = sorted((resolve(cfg["output_root"]) / subdir).glob(f"*/{fname}"))
    if len(found) != 1:
        raise FileNotFoundError(f"{subdir}/*/{fname} が 1 つに決まりません（{len(found)} 件）")
    return found[0]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, cfg_hash = load_config(args.config)
    seed, n_boot, ci_level = int(cfg["seed"]), int(cfg["bootstrap_n"]), float(cfg["ci_level"])
    r2cfg = cfg["r2_behavioral_coupling"]
    with ReanalysisRun.start(
        ANALYSIS, args.config, cfg_hash, cfg["output_root"], run_id=args.run_id
    ) as run:
        run.notes.append("kind=r2c_wordcount_recomputed（CPU のみ。モデル重み・GPU は使わない）")
        run.notes.append(
            "事後的な感度分析。主解析も R2b の保存結果も置き換えない。"
            "仕様は docs/decision_log.md に実行前に記録"
        )
        r2_long_path = run.register_input(
            _find_unique(cfg, "r2_behavioral_coupling", "r2_long.csv", args.r2_long)
        )
        stored_path = run.register_input(
            _find_unique(cfg, "r2b_wordcount_control", "r2b_long.csv", args.r2b_long)
        )
        published_path = run.register_input(r2cfg["published_summary"])
        r2_long = pd.read_csv(r2_long_path)
        stored = pd.read_csv(stored_path)
        published = pd.read_csv(published_path)

        frames: dict[str, pd.DataFrame] = {}
        for model in cfg["models"]:
            frames[model] = pd.read_csv(run.register_input(r2cfg["raw_glob"].format(model=model)))

        checks: list[dict] = []
        # 本文が 8 モデルで同一（語数の再計算が両モデルで同じ値になる前提）
        first = frames[cfg["models"][0]][["id", "text"]].reset_index(drop=True)
        same_text = all(
            f[["id", "text"]].reset_index(drop=True).equals(first) for f in frames.values()
        )
        checks.append(
            r2b._chk("text_identical_across_models", 0.0 if same_text else 1.0, 0.0, same_text)
        )

        longs, wides, descs, cmps = [], [], [], []
        for metric, role in METRICS.items():
            rows_m, descs_m = [], []
            for model in cfg["models"]:
                df_m = with_metric(frames[model], metric)
                rows, desc, chk = r2b.analyze_model(
                    model, df_m, seed, n_boot, ci_level, published, r2_long
                )
                for c in chk:
                    c["check"] = f"{metric}/{c['check']}"
                checks += chk
                rows_m += rows
                desc["metric"] = metric
                descs_m.append(desc)
                print(f"[R2c] {metric} / {model} 完了")
            long_m = r2b.assign_fdr(pd.DataFrame(rows_m)[r2b.LONG_COLUMNS])
            long_m.insert(0, "metric", metric)
            longs.append(long_m)
            wide_m = r2b.wide_table(long_m.drop(columns="metric"))
            wide_m.insert(0, "metric", metric)
            wides.append(wide_m)
            descs += descs_m
            cmps.append(compare_with_stored(long_m, stored))

        long = pd.concat(longs, ignore_index=True)
        wide = pd.concat(wides, ignore_index=True)
        desc_df = pd.DataFrame(descs)
        desc_df = desc_df[["metric"] + [c for c in desc_df.columns if c != "metric"]]
        cmp_df = pd.concat(cmps, ignore_index=True)
        agree = agreement_table(frames)

        # 検証: C0 は全指標で保存値版と一致、stored_word_count は全分析で一致
        for metric in METRICS:
            x = cmp_df[(cmp_df["metric"] == metric) & (cmp_df["analysis"] == "C0")]
            d = float(x[["diff_estimate", "diff_ci_low", "diff_ci_high"]].abs().max().max())
            checks.append(r2b._chk(f"{metric}/C0_equals_stored_r2b", d, TOL_C0, d < TOL_C0))
        x = cmp_df[cmp_df["metric"] == "stored_word_count"]
        d = float(x[[f"diff_{c}" for c in COMPARE_COLUMNS]].abs().max().max())
        checks.append(
            r2b._chk("stored_word_count/all_analyses_equal_stored_r2b", d, TOL_REPRO, d < TOL_REPRO)
        )
        # 保存済み列が本文の語数と一致しない割合（参考。判定に使わない）
        rate = float(agree[agree["metric"] == "words"]["exact_match_rate_with_stored"].mean())
        info = r2b._chk(
            "info_stored_word_count_equals_text_split_rate",
            rate,
            None,
            True,
            "参考値。保存済み列と本文の空白区切りの語数の一致率。判定には使わない",
        )
        info["informational"] = True
        checks.append(info)

        ver = pd.DataFrame(checks)
        hard = ver[~ver["informational"]]
        all_passed = bool(hard["passed"].all())

        summary: dict = {
            "kind": "r2c_wordcount_recomputed",
            "all_checks_passed": all_passed,
            "failed_checks": hard.loc[~hard["passed"], "check"].tolist(),
            "status": "事後的な感度分析（主解析・R2b の保存結果を置き換えない）。調整後も正の相関が"
            "残ることは語数交絡の排除を意味しない",
            "delta_r_mark": f"Δr ≥ {r2b.DELTA_R_MARK} は記述的な目安"
            "（同等性・交絡の不存在の基準ではない）",
            "metrics": {
                m: {
                    "role": r,
                    "definition": (METRIC_FUNCS[m].__doc__ or "").strip()
                    if m in METRIC_FUNCS
                    else "保存済み word_count 列",
                }
                for m, r in METRICS.items()
            },  # fmt: skip
            "fdr": "指標ごと・条件 C0〜C4 ごとに 1 族（8 モデル × V/A の 16 検定、BH-FDR）。"
            "D・探索的分析・記述統計・Δr は族に入れない",
            "by_metric_condition_VA": {
                m: summarize_metric(long[long["metric"] == m]) for m in METRICS
            },
            "vs_stored_r2b": {
                m: summarize_vs_stored(cmp_df[cmp_df["metric"] == m]) for m in METRICS
            },
            "stored_word_count_column_agreement": {
                m: {
                    "exact_match_rate_mean_over_models": float(
                        agree[agree["metric"] == m]["exact_match_rate_with_stored"].mean()
                    ),
                    "pearson_min_over_models": float(
                        agree[agree["metric"] == m]["pearson_with_stored"].min()
                    ),
                }
                for m in METRIC_FUNCS
            },
            "method": {
                "pairs": "pair_clinical_neutral（R2・R2b と同じ関数、192 組）",
                "bootstrap": {
                    "seed": seed,
                    "n": n_boot,
                    "ci_level": ci_level,
                    "scheme": "R2b と同じ（ペア再標本、添字は全条件・全指標で共有、"
                    "再標本ごとに調整を再推定）",
                },
                "conditions": {k: list(v) for k, v in r2b.CONDITIONS.items()},
                "exploratory": {k: list(v) for k, v in r2b.EXPLORATORY.items()},
                "analysis_code": "r2b_wordcount_control.analyze_model を呼ぶ（解析式は複製しない）",
            },
        }

        run.write_csv("r2c_long.csv", long)
        run.write_csv("r2c_wide.csv", wide)
        run.write_csv("r2c_descriptives.csv", desc_df)
        run.write_csv("r2c_vs_stored.csv", cmp_df)
        run.write_csv("wordcount_definition_agreement.csv", agree)
        run.write_csv("verification.csv", ver)
        run.write_json("summary.json", summary)
        manifest = run.finish()

    print(f"[R2c] 出力: {run.out_dir}")
    print(f"[R2c] manifest: {manifest}")
    print(ver[~ver["passed"]].to_string(index=False) if not all_passed else "[R2c] 全検証: 合格")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
