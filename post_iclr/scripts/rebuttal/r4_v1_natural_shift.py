#!/usr/bin/env python3
"""R4: V1 の介入効果（E3, E4）を自然な Clinical–Neutral 差に対する相対値で表す。

- 自然差: ペアごとの Δ_nat = E[·|Clinical] − E[·|Neutral]（介入なし、729 VAD 空間の E[V], E[A]）。
  Reader / Self × V / A。入力は v1/results/cache/{model}/baselines_n192.npz。
- E3（論文 Table 21 相当）: e3_causal_map.csv の magnitude_{reader,self}（= ペア平均シフト
  ベクトルの VA ノルム）が層別最大となる層を、論文の集計
  （v1/scripts/build_paper_summary.py の Table V1-4）と同じく nanargmax で選ぶ。
  その層のペア単位シフト（e3_causal_map_pair_level.csv）を、同じタスクの自然差と比べる。
  E3 の介入は Self なら Δh_S,i を h_S,neu に、Reader なら Δh_R,i を h_R,neu に α=1 で加算する
  （同一タスク内のパッチ）ので、比較対象は同じタスクの自然差である。
- E4: Primary 行（is_confirmatory=True かつ α=1）の matched / random / self→self の
  方向揃えシフト（aligned_*）を、同じ model の Self 自然差（Confirmation ペア、
  同じ期待方向符号で揃えた平均）に対する比で表す。

入力は読むだけで、出力は results/rebuttal/r4_v1_natural_shift/<run_id>/ に新規作成する。
主解析は置き換えない（追加解析）。
"""

from __future__ import annotations

import argparse
import json
import re

import numpy as np
import pandas as pd

from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION
from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    ReanalysisRun,
    load_config,
    resolve,
)

TASKS = (("r", "reader"), ("s", "self"))
AXES = (("v", "V"), ("a", "A"))
SPLITS = ("all", "discovery", "confirmation")
# 論文 Table 21（tab:v1_causal_profile）は Mag を ×10^-3 で小数 2 桁に丸めて載せている
TABLE21_TOL = 0.005e-3


# ---------------------------------------------------------------------------
# 入力の整列
# ---------------------------------------------------------------------------


def build_pairs(stimuli: pd.DataFrame) -> pd.DataFrame:
    """v1/primary/run_phase_c.py と同じ手順で Clinical–Neutral ペアを並べる（npz の行順）。"""
    clin = stimuli[stimuli["split"] == "clinical"].copy()
    neu = stimuli[stimuli["split"] == "neutral"].copy()
    merged = pd.merge(clin, neu, on="pair_id", suffixes=("_aff", "_neu"))
    return merged.dropna(subset=["text_aff", "text_neu"]).reset_index(drop=True)


def attach_split(pairs: pd.DataFrame, pair_level: pd.DataFrame) -> pd.DataFrame:
    """E3 ペア単位 CSV の pair_id 順・eval_split と一致することを確かめて eval_split を付ける。"""
    layers = sorted(pair_level["layer"].unique())
    ref = pair_level[pair_level["layer"] == layers[0]].reset_index(drop=True)
    if len(ref) != len(pairs):
        raise AssertionError(f"ペア数が一致しません: stimuli={len(pairs)}, E3={len(ref)}")
    if not (ref["pair_id"].astype(str).values == pairs["pair_id"].astype(str).values).all():
        raise AssertionError(
            "E3 ペア単位 CSV の pair_id の並びが stimuli の merge 順と一致しません"
        )
    for lv in layers[1:]:
        sub = pair_level[pair_level["layer"] == lv].reset_index(drop=True)
        if not (sub["pair_id"].values == ref["pair_id"].values).all():
            raise AssertionError(
                f"E3 layer {lv} の pair_id の並びが layer {layers[0]} と異なります"
            )
        if not (sub["eval_split"].values == ref["eval_split"].values).all():
            raise AssertionError(f"E3 layer {lv} の eval_split が layer {layers[0]} と異なります")
    out = pairs.copy()
    out["eval_split"] = ref["eval_split"].values
    if set(out["eval_split"]) != {"discovery", "confirmation"}:
        raise AssertionError(f"eval_split の値が想定外です: {set(out['eval_split'])}")
    return out


def expected_signs(pairs: pd.DataFrame) -> dict[str, np.ndarray]:
    """AIPSY_EXPECTED_DIRECTION による期待方向符号（未定義は NaN）。

    run_phase_c.py の E4 と同じく target_emotion_aff を使う。
    """
    col = "target_emotion_aff" if "target_emotion_aff" in pairs.columns else "emotion_aff"
    emo = pairs[col].astype(str).str.lower().str.strip()
    out = {}
    for dim in ("V", "A"):
        out[dim] = np.array(
            [AIPSY_EXPECTED_DIRECTION.get(e, {}).get(dim, np.nan) for e in emo], dtype=float
        )
    return out


def natural_shifts(baselines: dict[str, np.ndarray]) -> dict[str, dict[str, np.ndarray]]:
    """{task: {"V": Δ, "A": Δ}}。Δ = clean_aff − clean_neu。"""
    out: dict[str, dict[str, np.ndarray]] = {}
    for t, task in TASKS:
        out[task] = {}
        for a, ax in AXES:
            aff = np.asarray(baselines[f"clean_e{a}_{t}_aff"], dtype=float)
            neu = np.asarray(baselines[f"clean_e{a}_{t}_neu"], dtype=float)
            out[task][ax] = aff - neu
    return out


# ---------------------------------------------------------------------------
# 統計（純関数）
# ---------------------------------------------------------------------------


def projection_coefficient(shift: np.ndarray, natural: np.ndarray) -> float:
    """原点を通る最小二乗: shift_i ≈ β · natural_i の β = Σ⟨s_i, n_i⟩ / Σ‖n_i‖²。

    shift, natural は (n,) または (n, k)。β=1 なら介入シフトは自然シフトを（平均的に）
    そのまま再現し、β=0 なら自然シフト方向の成分を持たない。
    """
    s = np.asarray(shift, dtype=float).reshape(len(shift), -1)
    n = np.asarray(natural, dtype=float).reshape(len(natural), -1)
    ok = np.all(np.isfinite(s), axis=1) & np.all(np.isfinite(n), axis=1)
    den = float(np.sum(n[ok] ** 2))
    if den <= 0:
        return float("nan")
    return float(np.sum(s[ok] * n[ok]) / den)


def ratio_stats(shift_va: np.ndarray, natural_va: np.ndarray) -> dict[str, float]:
    """介入シフトと自然シフト（各 (n, 2) の VA）を比べる指標。"""
    s = np.asarray(shift_va, dtype=float)
    n = np.asarray(natural_va, dtype=float)
    s_mag = np.linalg.norm(s, axis=1)
    n_mag = np.linalg.norm(n, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        per_pair = np.where(n_mag > 0, s_mag / n_mag, np.nan)
    mean_vec_s = s.mean(axis=0)
    mean_vec_n = n.mean(axis=0)
    norm_mean_n = float(np.linalg.norm(mean_vec_n))
    return {
        "n_pairs": int(len(s)),
        "mean_intervention_magnitude": float(s_mag.mean()),
        "mean_natural_magnitude": float(n_mag.mean()),
        "min_natural_magnitude": float(n_mag.min()),
        "median_pairwise_ratio": float(np.nanmedian(per_pair)),
        "ratio_of_mean_magnitudes": float(s_mag.mean() / n_mag.mean()),
        "norm_of_mean_intervention": float(np.linalg.norm(mean_vec_s)),
        "norm_of_mean_natural": norm_mean_n,
        "ratio_of_norm_of_means": float(np.linalg.norm(mean_vec_s) / norm_mean_n)
        if norm_mean_n > 0
        else float("nan"),
        "projection_beta_VA": projection_coefficient(s, n),
        "projection_beta_V": projection_coefficient(s[:, 0], n[:, 0]),
        "projection_beta_A": projection_coefficient(s[:, 1], n[:, 1]),
        "corr_V": _corr(s[:, 0], n[:, 0]),
        "corr_A": _corr(s[:, 1], n[:, 1]),
    }


def bootstrap_ratio_ci(
    shift_va: np.ndarray,
    natural_va: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
    ci_level: float,
) -> dict[str, tuple[float, float]]:
    """ペア単位の再抽出による percentile CI（ratio_of_mean_magnitudes, projection_beta_VA）。"""
    s = np.asarray(shift_va, dtype=float)
    n = np.asarray(natural_va, dtype=float)
    s_mag = np.linalg.norm(s, axis=1)
    n_mag = np.linalg.norm(n, axis=1)
    m = len(s)
    r = np.empty(n_boot)
    b = np.empty(n_boot)
    for k in range(n_boot):
        idx = rng.integers(0, m, m)
        r[k] = s_mag[idx].mean() / n_mag[idx].mean()
        b[k] = projection_coefficient(s[idx], n[idx])
    lo = (1.0 - ci_level) / 2.0
    return {
        "ratio_of_mean_magnitudes": (float(np.quantile(r, lo)), float(np.quantile(r, 1 - lo))),
        "projection_beta_VA": (
            float(np.nanquantile(b, lo)),
            float(np.nanquantile(b, 1 - lo)),
        ),
    }


def mean_ci(
    x: np.ndarray, n_boot: int, rng: np.random.Generator, ci_level: float
) -> tuple[float, float]:
    """平均の percentile ブートストラップ CI。"""
    x = np.asarray(x, dtype=float)
    idx = rng.integers(0, len(x), (n_boot, len(x)))
    means = x[idx].mean(axis=1)
    lo = (1.0 - ci_level) / 2.0
    return float(np.quantile(means, lo)), float(np.quantile(means, 1 - lo))


def _corr(x: np.ndarray, y: np.ndarray) -> float:
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def natural_summary_rows(model: str, nat: dict, signs: dict, split: np.ndarray) -> list[dict]:
    rows = []
    for _, task in TASKS:
        for sp in SPLITS:
            mask = np.ones(len(split), bool) if sp == "all" else (split == sp)
            va = np.column_stack([nat[task]["V"][mask], nat[task]["A"][mask]])
            for ax in ("V", "A"):
                d = nat[task][ax][mask]
                sg = signs[ax][mask]
                ok = np.isfinite(sg)
                rows.append(
                    {
                        "model": model,
                        "task": task,
                        "split": sp,
                        "axis": ax,
                        "n_pairs": int(mask.sum()),
                        "mean_delta": float(d.mean()),
                        "mean_abs_delta": float(np.abs(d).mean()),
                        "sd_delta": float(d.std(ddof=1)),
                        "n_direction_defined": int(ok.sum()),
                        "direction_aligned_mean_delta": float(np.mean(sg[ok] * d[ok]))
                        if ok.any()
                        else float("nan"),
                        "mean_va_norm": float(np.linalg.norm(va, axis=1).mean()),
                    }
                )
    return rows


def peak_layer(e3: pd.DataFrame, col: str) -> tuple[int, float]:
    """論文の集計と同じく nanargmax（行位置）で層を選び、その行の layer と値を返す。"""
    pos = int(np.nanargmax(e3[col].values))
    return int(e3["layer"].iloc[pos]), float(e3[col].iloc[pos])


def parse_table21(tex: str) -> dict[str, dict[str, tuple[int, float]]]:
    """論文 Table 21（tab:v1_causal_profile）の Reader/Self ピーク層と Mag（×10^-3 を戻す）。"""
    start = tex.find(r"\label{tab:v1_causal_profile}")
    if start < 0:
        raise ValueError("tab:v1_causal_profile が見つかりません")
    end = tex.find(r"\end{table}", start)
    body = tex[start:end]
    families = {"Qwen": "qwen", "Llama": "llama", "Gemma": "gemma", "OLMo": "olmo"}
    out: dict[str, dict[str, tuple[int, float]]] = {}
    fam = None
    pat = re.compile(
        r"(Base|Instruct)\s*&\s*Valence\s*&\s*L(\d+)\s*\([\d.]+\)\s*&\s*([\d.]+)\s*&"
        r"\s*L(\d+)\s*\([\d.]+\)\s*&\s*([\d.]+)"
    )
    for line in body.splitlines():
        for k, v in families.items():
            if f"textbf{{{k}" in line:
                fam = v
        m = pat.search(line)
        if m and fam:
            model = f"{fam}_{m.group(1).lower()}"
            out[model] = {
                "reader": (int(m.group(2)), float(m.group(3)) * 1e-3),
                "self": (int(m.group(4)), float(m.group(5)) * 1e-3),
            }
    return out


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument(
        "--paper-table-tex",
        default="iclr2027/ICLR 2027_JP/tables/v1_internal_sharing_summary.tex",
        help="論文 Table 21（tab:v1_causal_profile）を含む tex（再現チェック用、読むだけ）",
    )
    ap.add_argument(
        "--output-root",
        default=None,
        help="出力ルート（既定は設定の output_root。開発中の試走は別の場所に出す）",
    )
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    out_root = args.output_root or cfg["output_root"]
    with ReanalysisRun.start("r4_v1_natural_shift", args.config, cfg_hash, out_root) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    r4 = cfg["r4_v1_natural_shift"]
    run.register_input(args.config)
    rng = np.random.default_rng(int(cfg["seed"]))
    n_boot = int(cfg["bootstrap_n"])
    ci_level = float(cfg["ci_level"])

    stimuli = pd.read_csv(run.register_input(r4["stimuli"]))
    pairs0 = build_pairs(stimuli)
    tex_path = resolve(args.paper_table_tex)
    paper21 = parse_table21(open(run.register_input(tex_path), encoding="utf-8").read())

    nat_rows: list[dict] = []
    e3_rows: list[dict] = []
    e4_rows: list[dict] = []
    pair_rows: list[dict] = []
    t21_checks: list[dict] = []

    for model in cfg["models"]:
        pl = pd.read_csv(run.register_input(r4["e3_pair_level_glob"].format(model=model)))
        pairs = attach_split(pairs0, pl)
        split = pairs["eval_split"].values
        signs = expected_signs(pairs)
        with np.load(run.register_input(r4["baselines_glob"].format(model=model))) as z:
            base = {k: z[k] for k in z.files}
        nat = natural_shifts(base)
        for task in ("reader", "self"):
            for ax in ("V", "A"):
                if len(nat[task][ax]) != len(pairs):
                    raise AssertionError(f"{model}: baselines の行数がペア数と一致しません")
        nat_rows += natural_summary_rows(model, nat, signs, split)

        # ---- E3（Table 21 の層） ----
        e3 = pd.read_csv(run.register_input(r4["e3_summary_glob"].format(model=model)))
        for task in ("reader", "self"):
            layer, mag = peak_layer(e3, f"magnitude_{task}")
            pub = paper21.get(model, {}).get(task)
            t21_checks.append(
                {
                    "model": model,
                    "task": task,
                    "recomputed_layer": layer,
                    "recomputed_magnitude": mag,
                    "paper_layer": pub[0] if pub else None,
                    "paper_magnitude": pub[1] if pub else None,
                    "match": bool(pub and pub[0] == layer and abs(pub[1] - mag) <= TABLE21_TOL),
                }
            )
            sub = pl[pl["layer"] == layer].reset_index(drop=True)
            shift = sub[[f"shift_V_{task}", f"shift_A_{task}"]].to_numpy(float)
            # E3 の集計値（ペア平均ベクトルのノルム）を pair-level から再現できるか
            mag_re = float(np.linalg.norm(shift.mean(axis=0)))
            if abs(mag_re - mag) > 1e-9:
                raise AssertionError(
                    f"{model} {task}: E3 magnitude が pair-level から再現できません"
                )
            natva = np.column_stack([nat[task]["V"], nat[task]["A"]])
            for i in range(len(sub)):
                pair_rows.append(
                    {
                        "model": model,
                        "task": task,
                        "layer": layer,
                        "pair_id": sub["pair_id"].iloc[i],
                        "eval_split": split[i],
                        "intervention_shift_V": shift[i, 0],
                        "intervention_shift_A": shift[i, 1],
                        "natural_delta_V": natva[i, 0],
                        "natural_delta_A": natva[i, 1],
                        "intervention_magnitude": float(np.linalg.norm(shift[i])),
                        "natural_magnitude": float(np.linalg.norm(natva[i])),
                    }
                )
            for sp in SPLITS:
                mask = np.ones(len(split), bool) if sp == "all" else (split == sp)
                st = ratio_stats(shift[mask], natva[mask])
                ci = bootstrap_ratio_ci(shift[mask], natva[mask], n_boot, rng, ci_level)
                e3_rows.append(
                    {
                        "model": model,
                        "task": task,
                        "layer": layer,
                        "relative_depth": float(
                            e3.loc[e3["layer"] == layer, "relative_depth"].iloc[0]
                        ),
                        "table21_magnitude": mag,
                        "split": sp,
                        **st,
                        "ratio_of_mean_magnitudes_ci_low": ci["ratio_of_mean_magnitudes"][0],
                        "ratio_of_mean_magnitudes_ci_high": ci["ratio_of_mean_magnitudes"][1],
                        "projection_beta_VA_ci_low": ci["projection_beta_VA"][0],
                        "projection_beta_VA_ci_high": ci["projection_beta_VA"][1],
                    }
                )

        # ---- E4 Primary ----
        e4 = pd.read_csv(run.register_input(r4["e4_results_glob"].format(model=model)))
        prim = e4[np.isclose(e4["alpha"], 1.0) & e4["is_confirmatory"].astype(bool)]
        if len(prim) != 1:
            raise AssertionError(f"{model}: E4 Primary 行が {len(prim)} 件です")
        prim = prim.iloc[0]
        conf = split == "confirmation"
        for ax in ("V", "A"):
            d = nat["self"][ax][conf]
            sg = signs[ax][conf]
            ok = np.isfinite(sg)
            aligned_d = sg[ok] * d[ok]
            nat_aligned = float(np.mean(aligned_d))
            nat_abs = float(np.mean(np.abs(d)))
            nat_ci = mean_ci(aligned_d, n_boot, rng, ci_level)
            # 方向揃え平均の CI が 0 を含むと比の分母が不安定なので、そのことを列で残す
            denom_ok = bool(nat_ci[0] > 0)
            for cond, col in (
                ("matched_reader_to_self", f"aligned_matched_shift_{ax}"),
                ("random_donor_reader_to_self", f"aligned_random_shift_{ax}"),
                ("specificity_matched_minus_random", f"aligned_specificity_{ax}"),
                ("self_to_self", f"aligned_self_self_shift_{ax}"),
                ("reader_to_reader", f"aligned_reader_reader_shift_{ax}"),
            ):
                val = float(prim[col])
                e4_rows.append(
                    {
                        "model": model,
                        "axis": ax,
                        "layer": int(prim["layer"]),
                        "relative_depth": float(prim["relative_depth"]),
                        "alpha": float(prim["alpha"]),
                        "condition": cond,
                        "aligned_shift": val,
                        "natural_self_aligned_mean_conf": nat_aligned,
                        "natural_self_aligned_mean_ci_low": nat_ci[0],
                        "natural_self_aligned_mean_ci_high": nat_ci[1],
                        "natural_aligned_denominator_ci_above_zero": denom_ok,
                        "natural_self_mean_abs_conf": nat_abs,
                        "ratio_to_natural_aligned": val / nat_aligned
                        if nat_aligned != 0
                        else float("nan"),
                        "ratio_to_natural_mean_abs": val / nat_abs
                        if nat_abs != 0
                        else float("nan"),
                        "n_confirmation_pairs": int(conf.sum()),
                    }
                )

    nat_df = pd.DataFrame(nat_rows)
    e3_df = pd.DataFrame(e3_rows)
    e4_df = pd.DataFrame(e4_rows)
    t21_df = pd.DataFrame(t21_checks)

    run.write_csv("natural_shift_summary.csv", nat_df)
    run.write_csv("e3_relative_to_natural.csv", e3_df)
    run.write_csv("e3_pair_level_with_natural.csv", pd.DataFrame(pair_rows))
    run.write_csv("e4_primary_relative_to_natural.csv", e4_df)
    run.write_csv("table21_reproduction_check.csv", t21_df)

    e3_all = e3_df[e3_df["split"] == "all"]
    e4_piv = e4_df.pivot_table(
        index=["model", "axis"], columns="condition", values="ratio_to_natural_aligned"
    )
    e4_piv_abs = e4_df.pivot_table(
        index=["model", "axis"], columns="condition", values="ratio_to_natural_mean_abs"
    )
    summary = {
        "definitions": {
            "natural_delta": "ペアごとの E[.|Clinical] - E[.|Neutral]"
            "（介入なし、729 VAD 空間の期待値）",
            "direction_aligned_mean_delta": "AIPSY_EXPECTED_DIRECTION の期待符号を掛けた Δ の平均"
            "（behavioral/analysis/summarize_behavioral_aipsy.py と同じ定義）",
            "table21_layer": "e3_causal_map.csv の magnitude_{task}"
            "（ペア平均シフトベクトルの VA ノルム）"
            " の nanargmax（論文の集計と同じ）。Reader と Self で別の層",
            "median_pairwise_ratio": "ペアごとの ‖intervention_VA‖ / ‖natural_VA‖ の中央値",
            "ratio_of_mean_magnitudes": "mean‖intervention_VA‖ / mean‖natural_VA‖",
            "ratio_of_norm_of_means": "‖mean intervention_VA‖ / ‖mean natural_VA‖"
            "（分子は Table 21 の Mag と同じ量）",
            "projection_beta": "原点を通る最小二乗 s_i ≈ β n_i の β = Σ<s_i,n_i>/Σ‖n_i‖²"
            "（VA 2 次元をまとめた β と、V・A 各軸の β）",
            "e4_ratio_to_natural_aligned": "E4 Primary 行（is_confirmatory, α=1）の"
            " aligned_* シフト"
            " ÷ Confirmation ペアの Self 自然差の方向揃え平均。分母の CI が 0 を含む model/axis は"
            " natural_aligned_denominator_ci_above_zero=False で、比は解釈しない",
            "e4_ratio_to_natural_mean_abs": "同じ aligned_* シフト ÷ Self 自然差の mean|Δ|"
            "（分母が常に正の頑健な尺度）",
            "bootstrap": f"ペア単位 percentile, B={n_boot}, level={ci_level}, seed={cfg['seed']}",
        },
        "table21_reproduction": {
            "all_match": bool(t21_df["match"].all()),
            "tolerance": TABLE21_TOL,
            "rows": t21_df.to_dict("records"),
        },
        "e3_all_pairs": e3_all[
            [
                "model",
                "task",
                "layer",
                "median_pairwise_ratio",
                "ratio_of_mean_magnitudes",
                "ratio_of_norm_of_means",
                "projection_beta_VA",
                "projection_beta_VA_ci_low",
                "projection_beta_VA_ci_high",
            ]
        ].to_dict("records"),
        "e4_primary_ratio_to_natural_aligned": {
            f"{m}|{a}": row.to_dict() for (m, a), row in e4_piv.iterrows()
        },
        "e4_primary_ratio_to_natural_mean_abs": {
            f"{m}|{a}": row.to_dict() for (m, a), row in e4_piv_abs.iterrows()
        },
        "e4_natural_denominator_ci_above_zero": {
            f"{m}|{a}": bool(v)
            for (m, a), v in e4_df.groupby(["model", "axis"])[
                "natural_aligned_denominator_ci_above_zero"
            ]
            .first()
            .items()
        },
        "natural_self_confirmation": nat_df[
            (nat_df["task"] == "self") & (nat_df["split"] == "confirmation")
        ].to_dict("records"),
    }
    run.write_json("summary.json", summary)
    if not t21_df["match"].all():
        run.notes.append("Table 21 の層・Mag が論文値と一致しない model があります")
    manifest = run.finish()
    print(json.dumps(summary["table21_reproduction"], ensure_ascii=False, indent=1)[:2000])
    print(
        e3_all[
            [
                "model",
                "task",
                "layer",
                "median_pairwise_ratio",
                "ratio_of_mean_magnitudes",
                "ratio_of_norm_of_means",
                "projection_beta_VA",
            ]
        ].to_string()
    )
    print(e4_piv.to_string())
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
