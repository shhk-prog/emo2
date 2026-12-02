#!/usr/bin/env python3
"""R3: 最頻値（argmax）による再解析と、スコア分布の平坦化の診断。

背景: 行動スコアは候補ごとのトークン平均対数尤度の softmax（T=1）。全候補が同じトークン長 m
なら、これは合計対数尤度（= 完全 JSON の確率）に温度 m の softmax をかけたものと等価で、
argmax は mean と sum で一致する。したがって `{task}_{gv,ga,gd}` 列（argmax 候補の値）は、
全候補同長が確認できたモデルでは、完全 JSON 確率の最頻値として使える。

1. 候補トークン長: likelihood.py と同じ境界処理（canonicalize_prompt_candidate_boundary +
   prepare_joint_sequence_with_boundary）で、各モデルの tokenizer（ローカルキャッシュのみ）を使い
   729 VAD / 81 VA 候補のトークン数を数える。代表プロンプトは
   behavioral/primary/run_behavioral_aipsy.py の construct_prompt で 1 刺激 × 3 課題分作る。
2. 平坦化: mean(p555) / (1/729)、E の刺激間 SD と範囲（model × task）
3. 最頻値による RQ1 Sensitivity 相当（Clinical − Neutral、a priori 方向で符号を揃える）
4. 最頻値による Reader–Self 結合（Δmode の Pearson と Spearman）
5. 刺激に関係なく一定値に張り付く最頻値の検出

統計手法: 最頻値は 1..9 の整数で同順位（差 0）が多い。主検定は符号検定
（差 0 を除いた正負の数の二項検定、両側）とする。分布の対称性を仮定せず、同順位の扱いが明確なため。
副検定として Wilcoxon 符号順位検定（zero_method="pratt"、正規近似）を併記する。
平均差の CI はペアブートストラップ（percentile）。結合は Pearson と Spearman（順位は平均順位）。

入力は読むだけで、出力は results/rebuttal/r3_mode_flatness/<run_id>/ に新規作成する。
GPU・モデル重みは使わない。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import zlib

import numpy as np
import pandas as pd
from scipy import stats

from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION
from affective_empathy_eval.likelihood import (
    build_va_candidates,
    build_vad_candidates,
    canonicalize_prompt_candidate_boundary,
    prepare_joint_sequence_with_boundary,
)
from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    PROJECT_ROOT,
    ReanalysisRun,
    load_config,
    pearson,
)
from affective_empathy_eval.statistics import (
    apply_benjamini_hochberg,
    compute_correlation_bootstrap_ci,
)

TASKS = ("w", "r", "s")
TASK_NAME = {"w": "writer", "r": "reader", "s": "self"}
DIMS = ("V", "A")
ALL_DIMS = ("V", "A", "D")
BEHAVIORAL_SCRIPT = PROJECT_ROOT / "behavioral" / "primary" / "run_behavioral_aipsy.py"


# ---------------------------------------------------------------------------
# 純関数
# ---------------------------------------------------------------------------


def stable_rng(seed: int, *keys: str) -> np.random.Generator:
    return np.random.default_rng([int(seed), *(zlib.crc32(k.encode("utf-8")) for k in keys)])


def candidate_token_lengths(prompt: str, candidates: list[str], tokenizer) -> list[int]:
    """候補トークン数を数える。

    likelihood.compute_sequence_likelihoods_for_candidates と同じ境界処理を使う。
    """
    out = []
    for c in candidates:
        sp, sc = canonicalize_prompt_candidate_boundary(prompt, c)
        full_ids, c_start = prepare_joint_sequence_with_boundary(
            prompt=sp, candidate=sc, tokenizer=tokenizer, delimiter="", require_strict_prefix=True
        )
        out.append(len(full_ids) - c_start)
    return out


def aligned_signs(emotions: pd.Series, dim: str) -> np.ndarray:
    """summarize_behavioral_aipsy.py と同じ a priori 方向（未定義は NaN）。"""
    return np.array(
        [
            AIPSY_EXPECTED_DIRECTION.get(str(e).lower().strip(), {}).get(dim, np.nan)
            for e in emotions
        ],
        dtype=float,
    )


def sign_test(diff: np.ndarray) -> tuple[int, int, int, float]:
    """差 0 を除いた符号検定（両側の二項検定）。(n_pos, n_neg, n_zero, p)。"""
    diff = np.asarray(diff, float)
    n_pos = int(np.sum(diff > 0))
    n_neg = int(np.sum(diff < 0))
    n_zero = int(np.sum(diff == 0))
    if n_pos + n_neg == 0:
        return n_pos, n_neg, n_zero, float("nan")
    p = stats.binomtest(n_pos, n_pos + n_neg, 0.5, alternative="two-sided").pvalue
    return n_pos, n_neg, n_zero, float(p)


def wilcoxon_pratt(diff: np.ndarray) -> float:
    diff = np.asarray(diff, float)
    if np.all(diff == 0):
        return float("nan")
    try:
        return float(stats.wilcoxon(diff, zero_method="pratt", method="approx").pvalue)
    except ValueError:
        return float("nan")


def mean_ci(x: np.ndarray, n_boot: int, rng: np.random.Generator, ci_level: float):
    x = np.asarray(x, float)
    if x.size == 0:
        return float("nan"), float("nan")
    means = np.array([x[rng.integers(0, x.size, x.size)].mean() for _ in range(n_boot)])
    a = (1 - ci_level) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def sign_of(x: float) -> int:
    if not np.isfinite(x) or x == 0:
        return 0
    return 1 if x > 0 else -1


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.size < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(stats.spearmanr(x, y)[0])


def stuck_table(df: pd.DataFrame, model: str) -> list[dict]:
    """課題 × 次元ごとの最頻値の分布（480 刺激中の最多値の割合、ユニーク数）。"""
    rows = []
    for t in TASKS:
        for dim in ALL_DIMS:
            col = f"{t}_g{dim.lower()}"
            vc = df[col].value_counts()
            rows.append(
                {
                    "model": model,
                    "task": TASK_NAME[t],
                    "dim": dim,
                    "n_stimuli": len(df),
                    "n_unique_mode": int(vc.size),
                    "top_mode_value": int(vc.index[0]),
                    "top_mode_fraction": float(vc.iloc[0] / len(df)),
                    "constant_across_all_stimuli": bool(vc.size == 1),
                    "value_counts": json.dumps({int(k): int(v) for k, v in vc.items()}),
                }
            )
        joint = df[[f"{t}_gv", f"{t}_ga", f"{t}_gd"]].astype(int).astype(str).agg("".join, axis=1)
        jvc = joint.value_counts()
        rows.append(
            {
                "model": model,
                "task": TASK_NAME[t],
                "dim": "VAD_joint",
                "n_stimuli": len(df),
                "n_unique_mode": int(jvc.size),
                "top_mode_value": int(jvc.index[0]),
                "top_mode_fraction": float(jvc.iloc[0] / len(df)),
                "constant_across_all_stimuli": bool(jvc.size == 1),
                "value_counts": json.dumps({k: int(v) for k, v in jvc.head(10).items()}),
            }
        )
    return rows


# ---------------------------------------------------------------------------
# 解析
# ---------------------------------------------------------------------------


def _load_construct_prompt():
    spec = importlib.util.spec_from_file_location("_run_behavioral_aipsy", BEHAVIORAL_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.construct_prompt


def token_length_rows(cfg: dict, run: ReanalysisRun, text: str) -> tuple[list[dict], list[str]]:
    from transformers import AutoTokenizer

    from affective_empathy_eval.models.registry import load_model_set

    r3 = cfg["r3_mode_flatness"]
    models_cfg = run.register_input(r3["models_config"])
    families = load_model_set(config_path=models_cfg, model_set=r3["model_set"])
    construct_prompt = _load_construct_prompt()
    run.register_input(BEHAVIORAL_SCRIPT)
    cand_sets = {
        "VAD_729": [c["json_str"] for c in build_vad_candidates()],
        "VA_81": [c["json_str"] for c in build_va_candidates()],
    }
    rows, skipped = [], []
    for model in cfg["models"]:
        family, alignment = model.split("_")
        if family not in families:
            skipped.append(f"{model}: models.yaml に family がありません")
            continue
        spec = families[family].get_model_spec(alignment)
        try:
            tok = AutoTokenizer.from_pretrained(
                spec.model_id,
                revision=spec.revision,
                local_files_only=True,
                trust_remote_code=True,
            )
        except Exception as e:  # ローカルにない場合はスキップして記録する
            skipped.append(f"{model}: tokenizer をローカルから読めません ({type(e).__name__}: {e})")
            continue
        for task in ("writer", "reader", "self"):
            prompt = construct_prompt(tok, text, task, is_instruct=(alignment == "instruct"))
            for set_name, cands in cand_sets.items():
                lens = candidate_token_lengths(prompt, cands, tok)
                u = sorted(set(lens))
                rows.append(
                    {
                        "model": model,
                        "model_id": spec.model_id,
                        "revision": spec.revision,
                        "task": task,
                        "candidate_set": set_name,
                        "n_candidates": len(cands),
                        "min_tokens": min(lens),
                        "max_tokens": max(lens),
                        "unique_lengths": json.dumps(u),
                        "all_equal_length": len(u) == 1,
                        "prompt_trailing_spaces": len(prompt) - len(prompt.rstrip(" ")),
                    }
                )
    return rows, skipped


def flatness_rows(model: str, df: pd.DataFrame) -> list[dict]:
    rows = []
    for t in TASKS:
        p555 = df[f"{t}_p555"].astype(float)
        row = {
            "model": model,
            "task": TASK_NAME[t],
            "n_stimuli": len(df),
            "mean_p555": float(p555.mean()),
            "mean_p555_over_uniform": float(p555.mean() * 729),
            "max_p555_over_uniform": float(p555.max() * 729),
        }
        for dim in ALL_DIMS:
            e = df[f"{t}_e{dim.lower()}"].astype(float)
            row[f"sd_E{dim}"] = float(e.std(ddof=1))
            row[f"range_E{dim}"] = float(e.max() - e.min())
            row[f"min_E{dim}"] = float(e.min())
            row[f"max_E{dim}"] = float(e.max())
        rows.append(row)
    return rows


def mode_sensitivity_rows(model: str, df: pd.DataFrame, cfg: dict) -> list[dict]:
    seed, n_boot, ci_level = int(cfg["seed"]), int(cfg["bootstrap_n"]), float(cfg["ci_level"])
    clin = df[df["split"] == "clinical"]
    neu = df[df["split"] == "neutral"]
    m = clin.merge(neu, on="pair_id", suffixes=("_clin", "_neut"), validate="one_to_one")
    rows = []
    for t in TASKS:
        for dim in DIMS:
            d = dim.lower()
            raw = (m[f"{t}_g{d}_clin"] - m[f"{t}_g{d}_neut"]).astype(float).values
            sgn = aligned_signs(m["emotion_clin"], dim)
            ok = np.isfinite(sgn)
            al = sgn[ok] * raw[ok]
            n_pos, n_neg, n_zero, p_sign = sign_test(al)
            ci = mean_ci(al, n_boot, stable_rng(seed, model, t, dim, "mode_mean"), ci_level)
            rows.append(
                {
                    "model": model,
                    "task": TASK_NAME[t],
                    "task_code": t,
                    "dim": dim,
                    "n_pairs": len(m),
                    "n_direction_defined": int(ok.sum()),
                    "mode_aligned_mean_diff": float(al.mean()),
                    "mode_aligned_ci_low": ci[0],
                    "mode_aligned_ci_high": ci[1],
                    "mode_aligned_median_diff": float(np.median(al)),
                    "mode_raw_mean_diff": float(raw.mean()),
                    "frac_pairs_mode_changed": float(np.mean(raw != 0)),
                    "n_aligned_pos": n_pos,
                    "n_aligned_neg": n_neg,
                    "n_aligned_zero": n_zero,
                    "sign_test_p": p_sign,
                    "wilcoxon_pratt_p": wilcoxon_pratt(al),
                }
            )
    return rows


def mode_coupling_rows(model: str, df: pd.DataFrame, cfg: dict) -> list[dict]:
    seed, n_boot, ci_level = int(cfg["seed"]), int(cfg["bootstrap_n"]), float(cfg["ci_level"])
    clin = df[df["split"] == "clinical"]
    neu = df[df["split"] == "neutral"]
    m = clin.merge(neu, on="pair_id", suffixes=("_clin", "_neut"), validate="one_to_one")
    rows = []
    for dim in DIMS:
        d = dim.lower()
        d_r = (m[f"r_g{d}_clin"] - m[f"r_g{d}_neut"]).astype(float).values
        d_s = (m[f"s_g{d}_clin"] - m[f"s_g{d}_neut"]).astype(float).values
        d_r_ev = (m[f"r_e{d}_clin"] - m[f"r_e{d}_neut"]).astype(float).values
        d_s_ev = (m[f"s_e{d}_clin"] - m[f"s_e{d}_neut"]).astype(float).values
        raw_r, raw_s = df[f"r_g{d}"].astype(float).values, df[f"s_g{d}"].astype(float).values
        for label, x, y in (("delta_mode", d_r, d_s), ("raw_mode_all480", raw_r, raw_s)):
            row = {"model": model, "dim": dim, "quantity": label, "n": len(x)}
            for meth in ("pearson", "spearman"):
                est = pearson(x, y) if meth == "pearson" else spearman(x, y)
                if np.isfinite(est):
                    _, lo, hi = compute_correlation_bootstrap_ci(
                        x, y, method=meth, n_boot=n_boot, ci_level=ci_level,
                        seed=int(stable_rng(seed, model, dim, label, meth).integers(2**31)),
                    )  # fmt: skip
                    p = float(
                        (stats.pearsonr(x, y) if meth == "pearson" else stats.spearmanr(x, y))[1]
                    )
                else:
                    lo = hi = p = float("nan")
                row.update({meth: est, f"{meth}_ci_low": lo, f"{meth}_ci_high": hi,
                            f"{meth}_p": p})  # fmt: skip
            row["frac_nonzero_x"] = float(np.mean(x != 0)) if label == "delta_mode" else np.nan
            row["frac_nonzero_y"] = float(np.mean(y != 0)) if label == "delta_mode" else np.nan
            row["undefined_reason"] = (
                "x or y is constant" if (np.std(x) == 0 or np.std(y) == 0) else ""
            )
            if label == "delta_mode":
                row["expected_value_delta_pearson"] = pearson(d_r_ev, d_s_ev)
            rows.append(row)
    return rows


def compare_with_expected(mode_df: pd.DataFrame, sens: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in mode_df.iterrows():
        e = sens[
            (sens["model"] == r["model"])
            & (sens["task"] == r["task_code"])
            & (sens["dimension"] == r["dim"])
        ]
        if len(e) != 1:
            continue
        e = e.iloc[0]
        ev_mean = float(e["direction_aligned_mean_diff"])
        s_ev = sign_of(ev_mean)
        s_mode = sign_of(r["mode_aligned_mean_diff"])
        s_med = sign_of(r["mode_aligned_median_diff"])
        rows.append(
            {
                "model": r["model"],
                "task": r["task"],
                "dim": r["dim"],
                "ev_aligned_mean_diff": ev_mean,
                "ev_aligned_p": float(e["aligned_p_value"]),
                "ev_p_fdr": float(e["p_fdr"]) if pd.notna(e["p_fdr"]) else np.nan,
                "mode_aligned_mean_diff": r["mode_aligned_mean_diff"],
                "mode_sign_test_p": r["sign_test_p"],
                "mode_sign_test_q": r["sign_test_q"],
                "sign_ev": s_ev,
                "sign_mode_mean": s_mode,
                "sign_mode_median": s_med,
                "mode_mean_sign_agrees_with_ev": bool(s_ev == s_mode and s_ev != 0),
                "mode_is_zero_shift": bool(s_mode == 0),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument(
        "--output-root",
        default=None,
        help="開発用の出力先（既定は設定の output_root）。確定 run では指定しない。",
    )
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    root = args.output_root or cfg["output_root"]
    with ReanalysisRun.start("r3_mode_flatness", args.config, cfg_hash, root) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    run.register_input(args.config)
    r3 = cfg["r3_mode_flatness"]
    sens = pd.read_csv(run.register_input(r3["sensitivity_summary"]))

    data = {}
    for model in cfg["models"]:
        data[model] = pd.read_csv(run.register_input(r3["raw_glob"].format(model=model)))

    # 代表刺激: 最初のモデルの CSV の先頭 clinical 行（全モデルで同じ刺激セット）
    first = data[cfg["models"][0]]
    rep = first[first["split"] == "clinical"].iloc[0]
    tok_rows, skipped = token_length_rows(cfg, run, str(rep["text"]))
    tok_df = pd.DataFrame(tok_rows)

    flat, mode_rows, coup_rows, stuck = [], [], [], []
    for model, df in data.items():
        flat += flatness_rows(model, df)
        mode_rows += mode_sensitivity_rows(model, df, cfg)
        coup_rows += mode_coupling_rows(model, df, cfg)
        stuck += stuck_table(df, model)
        print(f"[R3] {model} 完了")

    mode_df = pd.DataFrame(mode_rows)
    # FDR 族: 論文の RQ1 と同じく reader / self × V / A（8 モデル × 4 = 32 検定）
    mode_df["sign_test_q"] = np.nan
    fam = mode_df["task_code"].isin(["r", "s"]) & np.isfinite(mode_df["sign_test_p"])
    mode_df.loc[fam, "sign_test_q"] = apply_benjamini_hochberg(mode_df.loc[fam, "sign_test_p"])
    cmp_df = compare_with_expected(mode_df, sens)
    stuck_df = pd.DataFrame(stuck)
    flat_df = pd.DataFrame(flat)
    coup_df = pd.DataFrame(coup_rows)

    run.write_csv("r3_candidate_token_lengths.csv", tok_df)
    run.write_csv("r3_flatness.csv", flat_df)
    run.write_csv("r3_mode_sensitivity.csv", mode_df)
    run.write_csv("r3_mode_vs_expected_sign.csv", cmp_df)
    run.write_csv("r3_mode_coupling.csv", coup_df)
    run.write_csv("r3_mode_stuck.csv", stuck_df)

    eq = tok_df.groupby("model")["all_equal_length"].all().to_dict() if not tok_df.empty else {}
    rs = cmp_df[cmp_df["task"].isin(["reader", "self"])]
    summary = {
        "representative_stimulus_id": str(rep["id"]),
        "token_length": {
            "all_candidates_equal_length_by_model": eq,
            "lengths": {
                f"{r.model}/{r.task}/{r.candidate_set}": json.loads(r.unique_lengths)
                for r in tok_df.itertuples()
            },
            "skipped_models": skipped,
            "note": (
                "VA_81 候補も behavioral の VAD プロンプトで数えた（境界はプロンプト末尾で決まり、"
                "V2/V3 のプロンプト本文の違いは候補側のトークン化に影響しないことを前提とする）。"
            ),
        },
        "flatness": {
            "mean_p555_over_uniform_range": [
                float(flat_df["mean_p555_over_uniform"].min()),
                float(flat_df["mean_p555_over_uniform"].max()),
            ],
            "max_sd_EV": float(flat_df["sd_EV"].max()),
            "max_sd_EA": float(flat_df["sd_EA"].max()),
            "max_range_EV": float(flat_df["range_EV"].max()),
            "max_range_EA": float(flat_df["range_EA"].max()),
        },
        "mode_sensitivity_reader_self": {
            "n_tests": len(rs),
            "n_mode_sign_test_q_lt_0_05": int((rs["mode_sign_test_q"] < 0.05).sum()),
            "n_ev_p_fdr_lt_0_05": int((rs["ev_p_fdr"] < 0.05).sum()),
            "n_mode_mean_sign_agrees_with_ev": int(rs["mode_mean_sign_agrees_with_ev"].sum()),
            "n_mode_zero_shift": int(rs["mode_is_zero_shift"].sum()),
            "n_sign_disagree_nonzero": int(
                ((rs["sign_mode_mean"] != 0) & (rs["sign_mode_mean"] != rs["sign_ev"])).sum()
            ),
            "frac_pairs_mode_changed_range": [
                float(mode_df["frac_pairs_mode_changed"].min()),
                float(mode_df["frac_pairs_mode_changed"].max()),
            ],
        },
        "mode_coupling_delta": {
            f"{r.model}/{r.dim}": {
                "pearson": r.pearson,
                "spearman": r.spearman,
                "undefined_reason": r.undefined_reason,
            }
            for r in coup_df[coup_df["quantity"] == "delta_mode"].itertuples()
        },
        "constant_mode": [
            f"{r.model}/{r.task}/{r.dim}={r.top_mode_value}"
            for r in stuck_df[stuck_df["constant_across_all_stimuli"]].itertuples()
        ],
        "methods": {
            "direction_alignment": (
                "affect_directions.AIPSY_EXPECTED_DIRECTION を clinical 行の emotion に適用"
                "（summarize_behavioral_aipsy.py と同一）"
            ),
            "primary_test": (
                "符号検定（差 0 を除外、両側二項検定）。最頻値は 1..9 の離散値で差 0 の同順位が"
                "多いため、対称性を仮定せず同順位の扱いが明確な検定を主とした。"
            ),
            "secondary_test": "Wilcoxon 符号順位検定（zero_method='pratt'、正規近似）",
            "ci": "整列差の平均のペアブートストラップ percentile CI（B=bootstrap_n）",
            "coupling": "Δmode の Pearson と Spearman（平均順位）。一方が定数なら未定義（NaN）",
            "fdr": "符号検定の q は reader/self × V/A の 32 検定を 1 族として BH",
            "mode_equals_full_json_mode_condition": (
                "全候補が同じトークン長のとき、mean-LL の argmax は sum-LL（完全 JSON の確率）の"
                " argmax と一致する。同長でないモデルでは g 列は報告スコア分布の最頻値であって、"
                "完全 JSON 確率の最頻値とは限らない。"
            ),
        },
    }
    run.notes += skipped
    run.write_json("summary.json", summary)
    manifest = run.finish()
    print(json.dumps(summary["token_length"]["all_candidates_equal_length_by_model"], indent=2))
    print(f"run_id: {run.run_id}")
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
