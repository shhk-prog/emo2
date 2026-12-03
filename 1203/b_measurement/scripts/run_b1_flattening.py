#!/usr/bin/env python3
"""B1：候補列平均対数尤度 softmax による平坦化の定量化（CPU のみ）。

入力（読み取り専用）:
- post_iclr/results/rebuttal/r3_mode_flatness/*/r3_candidate_token_lengths.csv
- post_iclr/results/rebuttal/r3_mode_flatness/*/r3_flatness.csv
- iclr2027_submitted/behavioral/results/raw/aipsy_4split/*.csv（実測エントロピー補助）
- post_iclr/configs/models.yaml（V1 候補長未検証モデルを含むトークナイザ確認）

出力（1203/b_measurement/results/<run_id>/）:
- b1_flattening.csv
- b1_summary.json
- fig1_flattening.png / fig1_flattening.pdf
- manifest.json（protection.unchanged = True）
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.paths import (
    FOLLOWUP_ROOT,
    ICLR_SUBMITTED_ROOT,
    POST_ICLR_ROOT,
    ensure_post_iclr_imports,
)
from followup_core.runner import FollowupRun, make_run_id

ensure_post_iclr_imports()
from affective_empathy_eval.likelihood import (
    build_va_candidates,
    build_vad_candidates,
)


def _latest_file(root: Path, pattern: str) -> Path:
    matches = sorted(root.rglob(pattern))
    if not matches:
        raise FileNotFoundError(f"{root} に {pattern} が見つかりません")
    return matches[-1]


def _check_v1_candidate_lengths() -> list[dict[str, Any]]:
    """ローカルキャッシュ済みのトークナイザで V1/Behavioral の候補長 m を実測検証する。"""
    try:
        from transformers import AutoTokenizer
    except ImportError:
        return []

    models_cfg = yaml.safe_load(
        (POST_ICLR_ROOT / "configs" / "models.yaml").read_text(encoding="utf-8")
    )
    sets = models_cfg.get("model_sets", models_cfg)
    va81 = [c["json_str"] for c in build_va_candidates()]
    vad729 = [c["json_str"] for c in build_vad_candidates()]

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for set_name, fam_map in sets.items():
        if not isinstance(fam_map, dict):
            continue
        for fam, cfg in fam_map.items():
            if not isinstance(cfg, dict):
                continue
            for role in ("base", "instruct"):
                mid_val = cfg.get(role)
                if not isinstance(mid_val, str) or not mid_val:
                    continue
                mid = str(mid_val)
                rev = cfg.get(f"{role}_revision")
                if (mid, str(rev)) in seen:
                    continue
                seen.add((mid, str(rev)))
                try:
                    tok = AutoTokenizer.from_pretrained(
                        mid, revision=rev, local_files_only=True
                    )
                except (OSError, ValueError):
                    continue
                for cname, cands in (("VA_81", va81), ("VAD_729", vad729)):
                    lens = [len(tok.encode(s, add_special_tokens=False)) for s in cands]
                    m_min, m_max = min(lens), max(lens)
                    rows.append(
                        {
                            "model_set": set_name,
                            "model_tag": f"{fam}_{role}",
                            "model_id": mid,
                            "revision": str(rev),
                            "candidate_set": cname,
                            "n_candidates": len(cands),
                            "min_tokens_m": m_min,
                            "max_tokens_m": m_max,
                            "all_equal_length": bool(m_min == m_max),
                            "effective_temperature": float(m_min)
                            if m_min == m_max
                            else float(np.mean(lens)),
                            "uniform_entropy_nat": float(math.log(len(cands))),
                        }
                    )
    return rows


def _entropy_from_p555_lower_bound(p_max: float, k: int) -> float:
    """単一候補確率 p_max と残り (k-1) 個の一様配分によるエントロピー参考値（上限近似）。"""
    p = min(max(float(p_max), 1e-12), 1.0 - 1e-12)
    q = (1.0 - p) / max(k - 1, 1)
    return float(-p * math.log(p) - (k - 1) * q * math.log(max(q, 1e-30)))


def _measure_exact_entropy_from_raw(raw_dir: Path) -> dict[tuple[str, str], float]:
    """保存済み生 CSV（もし確率列があれば）または p555 列から実測エントロピーを取得する。"""
    out: dict[tuple[str, str], float] = {}
    if not raw_dir.exists():
        return out
    for csv_p in sorted(raw_dir.glob("behavioral_aipsy_*_4split.csv")):
        try:
            df = pd.read_csv(csv_p)
        except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError):
            continue
        stem = csv_p.stem.replace("behavioral_aipsy_", "").replace("_4split", "")
        for task_col, task_name in (
            ("r_entropy", "reader"),
            ("s_entropy", "self"),
            ("w_entropy", "writer"),
        ):
            if task_col in df.columns:
                out[(stem, task_name)] = float(df[task_col].mean())
    return out


def build_b1_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    r3_root = POST_ICLR_ROOT / "results" / "rebuttal" / "r3_mode_flatness"
    df_len = pd.read_csv(_latest_file(r3_root, "r3_candidate_token_lengths.csv"))
    df_flat = pd.read_csv(_latest_file(r3_root, "r3_flatness.csv"))
    exact_ent = _measure_exact_entropy_from_raw(
        ICLR_SUBMITTED_ROOT / "behavioral" / "results" / "raw" / "aipsy_4split"
    )

    # 候補長（R3 実測）をモデル×候補空間ごとに集約
    len_agg = df_len.groupby(
        ["model", "model_id", "candidate_set", "n_candidates"], as_index=False
    ).agg(
        min_tokens_m=("min_tokens", "min"),
        max_tokens_m=("max_tokens", "max"),
        all_equal_length=("all_equal_length", "all"),
    )
    len_agg["effective_temperature"] = (
        len_agg["min_tokens_m"] + len_agg["max_tokens_m"]
    ) / 2.0
    len_agg["uniform_entropy_nat"] = np.log(len_agg["n_candidates"].astype(float))

    # Flatness（VAD_729 実測）を結合
    flat_self = df_flat.copy()
    flat_self["candidate_set"] = "VAD_729"
    flat_self["n_candidates"] = 729
    flat_self["uniform_entropy_nat"] = math.log(729.0)
    flat_self["entropy_approx_nat"] = [
        exact_ent.get(
            (str(r["model"]), str(r["task"])),
            _entropy_from_p555_lower_bound(r["mean_p555"], 729),
        )
        for _, r in flat_self.iterrows()
    ]
    flat_self["entropy_ratio_to_uniform"] = (
        flat_self["entropy_approx_nat"] / flat_self["uniform_entropy_nat"]
    )

    merged = flat_self.merge(
        len_agg[
            [
                "model",
                "model_id",
                "candidate_set",
                "min_tokens_m",
                "max_tokens_m",
                "all_equal_length",
                "effective_temperature",
            ]
        ],
        on=["model", "candidate_set"],
        how="left",
    )

    # ローカルキャッシュ済み全モデル（1B〜8B）のトークナイザ候補長テーブル（V1 未検証分の補完）
    tok_rows = _check_v1_candidate_lengths()
    df_tok = pd.DataFrame(tok_rows)
    return merged, df_tok


def plot_fig1(
    df_flat: pd.DataFrame, df_tok: pd.DataFrame, out_png: Path, out_pdf: Path
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))

    # Left: Effective temperature m across candidate spaces & models
    ax = axes[0]
    if not df_tok.empty:
        piv = (
            df_tok.groupby(["model_tag", "candidate_set"], as_index=False)[
                "effective_temperature"
            ]
            .mean()
            .pivot(
                index="model_tag",
                columns="candidate_set",
                values="effective_temperature",
            )
        )
        piv.plot(kind="bar", ax=ax, width=0.75)
        ax.axhline(
            1.0,
            color="black",
            linestyle="--",
            linewidth=1.0,
            label="Single-token (T_eff = 1)",
        )
        ax.set_ylabel("Effective Softmax Temperature (m tokens)")
        ax.set_title("A. Length-Normalized Softmax Effective Temperature")
        ax.tick_params(axis="x", rotation=35, labelsize=8)
        ax.legend(fontsize=8)
    else:
        ax.text(0.5, 0.5, "No cached tokenizers", ha="center", va="center")

    # Right: Observed p(5,5,5) / uniform and SD(E[V]) in VAD_729 (Self task)
    ax2 = axes[1]
    sub = df_flat[df_flat["task"] == "self"].sort_values("mean_p555_over_uniform")
    y_pos = np.arange(len(sub))
    ax2.barh(y_pos, sub["mean_p555_over_uniform"], color="#4C78A8", alpha=0.85)
    ax2.axvline(
        1.0,
        color="crimson",
        linestyle="--",
        linewidth=1.2,
        label="Exact uniform (1.0x)",
    )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(sub["model"], fontsize=8)
    ax2.set_xlabel("Mean p(5,5,5) / Uniform (1/729)")
    ax2.set_title("B. Distribution Flatness in VAD_729 (Self Task)")
    ax2.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(out_png, dpi=180)
    fig.savefig(out_pdf)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B1: Flattening quantification (CPU only)"
    )
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--seq", type=int, default=1)
    args = parser.parse_args()

    run_id = args.run_id or make_run_id("B1", "allmodels", "iclr_r3", "all", args.seq)
    with FollowupRun(args.out_root, run_id, "B1", extra_meta={"phase": "B"}) as run:
        df_flat, df_tok = build_b1_tables()
        df_flat.to_csv(run.path("b1_flattening.csv"), index=False)
        df_tok.to_csv(
            run.path("b1_candidate_token_lengths_all_models.csv"), index=False
        )
        plot_fig1(
            df_flat,
            df_tok,
            run.path("fig1_flattening.png"),
            run.path("fig1_flattening.pdf"),
        )

        summary = {
            "n_flatness_rows": len(df_flat),
            "n_tokenizer_checks": len(df_tok),
            "all_equal_length_rate": float(df_tok["all_equal_length"].mean())
            if len(df_tok)
            else None,
            "qwen_base_self_vad729": df_flat[
                (df_flat["model"] == "qwen_base") & (df_flat["task"] == "self")
            ][
                [
                    "mean_p555",
                    "mean_p555_over_uniform",
                    "sd_EV",
                    "entropy_approx_nat",
                    "uniform_entropy_nat",
                    "effective_temperature",
                ]
            ].to_dict("records"),
            "min_effective_temp_vad729": float(
                df_tok[df_tok["candidate_set"] == "VAD_729"][
                    "effective_temperature"
                ].min()
            )
            if len(df_tok)
            else None,
            "max_effective_temp_vad729": float(
                df_tok[df_tok["candidate_set"] == "VAD_729"][
                    "effective_temperature"
                ].max()
            )
            if len(df_tok)
            else None,
            "min_effective_temp_va81": float(
                df_tok[df_tok["candidate_set"] == "VA_81"][
                    "effective_temperature"
                ].min()
            )
            if len(df_tok)
            else None,
            "max_effective_temp_va81": float(
                df_tok[df_tok["candidate_set"] == "VA_81"][
                    "effective_temperature"
                ].max()
            )
            if len(df_tok)
            else None,
        }
        run.write_json("b1_summary.json", summary)
        print(f"[B1 OK] {run.out_dir}")


if __name__ == "__main__":
    main()
