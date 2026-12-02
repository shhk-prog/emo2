#!/usr/bin/env python3
"""R5: V1 E2（Reader↔Self 幾何）の分解と、E4 注入ベクトルの診断。

1. E2 分解（保存済み CSV の列だけを使う）
   - (a) 論文 Table 19（tab:v1_shared_geometry）と同じ選び方: model × target ごとに
     alignment_gain 最大の層（scripts/summarize_v1_internal_sharing.py の事後選択）。
   - (b) alignment_gain を見ない層: E1（e1_emobank_decodability.csv）の Reader の
     GroupKFold held-out R²（target_{V,A}_human_r2_reader）が最大の層。副次として Self の
     R² 最大層も並べる。E1 のピークも同じ EmoBank データで選んでいるので、
     「E2 の指標とは独立に決めた層」であって、データから独立な事前登録ではない。
   - 全層の alignment_gain の中央値と gain>0 の割合。Table 19 の値の再現チェック。
2. E4 注入ベクトルの診断（hidden_states_n192.npz、E4 Primary 層、CPU の numpy/sklearn のみ）
   - cos(Δh_R,i, Δh_S,i)（matched）と、random donor（E4 と同じく Confirmation 内の
     derangement で別ペア j の Δh_R,j）の cos 分布。
   - Discovery ペアで Reader→Self の PCA-Procrustes（v2/primary/run_rq4_recovery_patching.py
     と同じ手順）を学習し、Confirmation で整列後の差分 Δ_aligned と Δh_S の相対誤差を raw と比較。
     平均オフセット μ_S − μ_R が差分では相殺されることを数値で確認する。
   - on-manifold 診断: Discovery の Self 状態（aff, neu）で Ledoit-Wolf 共分散を推定し、
     Confirmation の実在 Self 状態と注入後状態の Mahalanobis 距離を比べる。

入力は読むだけで、出力は results/rebuttal/r5_v1_alignment/<run_id>/ に新規作成する。
主解析は置き換えない（追加解析）。
"""

from __future__ import annotations

import argparse
import re

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

from affective_empathy_eval.reanalysis import (
    DEFAULT_CONFIG,
    ReanalysisRun,
    load_config,
    resolve,
)
from affective_empathy_eval.statistics import generate_derangement

E2_COLS = [
    "r2_cross_r_to_s",
    "r2_cross_s_to_r",
    "r2_cross_r_to_s_task_scaled",
    "r2_cross_s_to_r_task_scaled",
    "r2_pca_direct",
    "r2_aligned_transfer",
    "alignment_gain",
    "r2_within_r",
    "r2_within_s",
    "rsa_correlation",
]
TARGETS = (("V", "Valence_human", "valence"), ("A", "Arousal_human", "arousal"))
# 論文 Table 19 は小数 3 桁で丸めて載せている
TABLE19_TOL = 5e-4
# run_phase_c.py の E4 は derangement k の乱数を split_seed + 100 + k で作る
DERANGEMENT_SEED_OFFSET = 100


# ---------------------------------------------------------------------------
# 入力の整列（r4 と同じ手順。スクリプト間 import を避けて再掲）
# ---------------------------------------------------------------------------


def build_pairs(stimuli: pd.DataFrame) -> pd.DataFrame:
    """v1/primary/run_phase_c.py と同じ手順で Clinical–Neutral ペアを並べる（npz の行順）。"""
    clin = stimuli[stimuli["split"] == "clinical"].copy()
    neu = stimuli[stimuli["split"] == "neutral"].copy()
    merged = pd.merge(clin, neu, on="pair_id", suffixes=("_aff", "_neu"))
    return merged.dropna(subset=["text_aff", "text_neu"]).reset_index(drop=True)


def split_from_pair_level(pairs: pd.DataFrame, pair_level: pd.DataFrame) -> np.ndarray:
    """E3 ペア単位 CSV の pair_id 順と一致することを確かめ、eval_split を返す。"""
    layers = sorted(pair_level["layer"].unique())
    ref = pair_level[pair_level["layer"] == layers[0]].reset_index(drop=True)
    if (
        len(ref) != len(pairs)
        or not (ref["pair_id"].astype(str).values == pairs["pair_id"].astype(str).values).all()
    ):
        raise AssertionError(
            "E3 ペア単位 CSV の pair_id の並びが stimuli の merge 順と一致しません"
        )
    for lv in layers[1:]:
        sub = pair_level[pair_level["layer"] == lv].reset_index(drop=True)
        if not (sub["eval_split"].values == ref["eval_split"].values).all():
            raise AssertionError(f"E3 layer {lv} の eval_split が一致しません")
    split = ref["eval_split"].astype(str).values
    if set(split) != {"discovery", "confirmation"}:
        raise AssertionError(f"eval_split の値が想定外です: {set(split)}")
    return split


# ---------------------------------------------------------------------------
# E2 分解
# ---------------------------------------------------------------------------


def e1_peak_layer(e1: pd.DataFrame, axis: str, task: str) -> int:
    """E1 の held-out R²（target_{axis}_human_r2_{task}）が最大の層。"""
    col = f"target_{axis}_human_r2_{task}"
    return int(e1["layer"].iloc[int(np.nanargmax(e1[col].values))])


def e1_r2(e1: pd.DataFrame, axis: str, task: str, layer: int) -> float:
    row = e1[e1["layer"] == layer]
    if len(row) != 1:
        raise AssertionError(f"E1 に layer {layer} の行が {len(row)} 件あります")
    return float(row[f"target_{axis}_human_r2_{task}"].iloc[0])


def e2_rows_for_model(model: str, e1: pd.DataFrame, e2: pd.DataFrame) -> list[dict]:
    rows = []
    if not e2["is_held_out"].astype(bool).all():
        raise AssertionError(f"{model}: is_held_out=False の E2 行があります")
    for ax, target, axis in TARGETS:
        sub = e2[e2["target"] == target].reset_index(drop=True)
        if sub.empty:
            raise AssertionError(f"{model}: E2 に {target} がありません")
        selections = {
            "table19_max_alignment_gain": int(
                sub["layer"].iloc[int(np.nanargmax(sub["alignment_gain"]))]
            ),
            "e1_reader_peak": e1_peak_layer(e1, ax, "reader"),
            "e1_self_peak": e1_peak_layer(e1, ax, "self"),
        }
        for sel, layer in selections.items():
            row = sub[sub["layer"] == layer]
            if len(row) != 1:
                raise AssertionError(f"{model} {target}: layer {layer} の E2 行が {len(row)} 件")
            row = row.iloc[0]
            rows.append(
                {
                    "model": model,
                    "axis": axis,
                    "selection": sel,
                    "layer": layer,
                    "relative_depth": float(row["relative_depth"]),
                    **{c: float(row[c]) for c in E2_COLS},
                    # 同じ層の E1（PCA→Ridge）の within-task held-out R²。E2 の r2_within_*
                    # （全次元 Ridge）とはパイプラインが違うので、参考として並べる
                    "e1_r2_reader_same_layer": e1_r2(e1, ax, "reader", layer),
                    "e1_r2_self_same_layer": e1_r2(e1, ax, "self", layer),
                    "aligned_minus_raw_r_to_s": float(
                        row["r2_aligned_transfer"] - row["r2_cross_r_to_s"]
                    ),
                }
            )
        g = sub["alignment_gain"].to_numpy(float)
        rows.append(
            {
                "model": model,
                "axis": axis,
                "selection": "all_layers_summary",
                "layer": np.nan,
                "n_layers": int(len(g)),
                "alignment_gain_median": float(np.median(g)),
                "alignment_gain_frac_positive": float(np.mean(g > 0)),
                "alignment_gain_max": float(np.max(g)),
                "r2_aligned_transfer_median": float(np.median(sub["r2_aligned_transfer"])),
                "r2_aligned_transfer_max": float(np.max(sub["r2_aligned_transfer"])),
                "r2_pca_direct_median": float(np.median(sub["r2_pca_direct"])),
                "r2_cross_r_to_s_median": float(np.median(sub["r2_cross_r_to_s"])),
                "r2_within_s_median": float(np.median(sub["r2_within_s"])),
            }
        )
    return rows


def _num(s: str) -> float:
    return float(s.replace("$-$", "-").replace("$", "").strip())


def parse_table19(tex: str) -> dict[tuple[str, str], dict[str, float]]:
    """論文 Table 19（tab:v1_shared_geometry）の行を {(model, axis): 値} にする。"""
    start = tex.find(r"\label{tab:v1_shared_geometry}")
    if start < 0:
        raise ValueError("tab:v1_shared_geometry が見つかりません")
    body = tex[start : tex.find(r"\end{table}", start)]
    families = {"Qwen": "qwen", "Llama": "llama", "Gemma": "gemma", "OLMo": "olmo"}
    num = r"(\$-\$)?[\d.]+"
    pat = re.compile(
        rf"(Valence|Arousal)\s*&\s*({num})\s*&\s*({num})\s*&\s*({num})\s*&\s*({num})\s*&\s*({num})"
    )
    fam = variant = None
    out = {}
    for line in body.splitlines():
        for k, v in families.items():
            if f"textbf{{{k}" in line:
                fam = v
        if "{Base}" in line:
            variant = "base"
        elif "{Instruct}" in line:
            variant = "instruct"
        m = pat.search(line)
        if m and fam and variant:
            vals = [m.group(i) for i in (2, 4, 6, 8, 10)]
            out[(f"{fam}_{variant}", m.group(1).lower())] = dict(
                zip(
                    [
                        "r2_cross_r_to_s",
                        "r2_cross_s_to_r",
                        "rsa_correlation",
                        "r2_aligned_transfer",
                        "alignment_gain",
                    ],
                    [_num(v) for v in vals],
                    strict=True,
                )
            )
    return out


# ---------------------------------------------------------------------------
# 注入ベクトル診断（純関数）
# ---------------------------------------------------------------------------


def row_cos(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """行ごとの cos 類似度。"""
    na = np.linalg.norm(a, axis=1)
    nb = np.linalg.norm(b, axis=1)
    return np.sum(a * b, axis=1) / np.maximum(na * nb, 1e-12)


def rel_err(pred: np.ndarray, target: np.ndarray) -> np.ndarray:
    """行ごとの ‖pred − target‖ / ‖target‖。"""
    return np.linalg.norm(pred - target, axis=1) / np.maximum(np.linalg.norm(target, axis=1), 1e-12)


def fit_procrustes(x_src: np.ndarray, x_tgt: np.ndarray, k_max: int) -> dict[str, np.ndarray]:
    """v2/primary/run_rq4_recovery_patching.py と同じ PCA-Procrustes（src→tgt）。

    train 平均で中心化 → [X_src; X_tgt] の SVD で共通基底 V_k（k = min(k_max, n−1, D)）
    → 部分空間内で直交 Procrustes R_k（‖Z_src R − Z_tgt‖ 最小）→ 残差成分は恒等。
    """
    mu_s = x_src.mean(axis=0, keepdims=True)
    mu_t = x_tgt.mean(axis=0, keepdims=True)
    xs = x_src - mu_s
    xt = x_tgt - mu_t
    k = min(int(k_max), max(1, len(x_src) - 1), x_src.shape[1])
    _, _, vh = np.linalg.svd(np.vstack([xs, xt]), full_matrices=False)
    v_k = vh[:k].T
    u, _, vh_k = np.linalg.svd((xs @ v_k).T @ (xt @ v_k), full_matrices=False)
    return {"mu_src": mu_s, "mu_tgt": mu_t, "V": v_k, "R": u @ vh_k, "k": np.array(k)}


def apply_affine(p: dict[str, np.ndarray], h: np.ndarray) -> np.ndarray:
    """絶対状態の写像 f(h) = ((h−μ_src)V)R Vᵀ + 残差 + μ_tgt。"""
    x = h - p["mu_src"]
    z = x @ p["V"]
    return (z @ p["R"]) @ p["V"].T + (x - z @ p["V"].T) + p["mu_tgt"]


def apply_linear(p: dict[str, np.ndarray], d: np.ndarray) -> np.ndarray:
    """差分ベクトルへの写像（線形部分のみ。平均オフセットは入らない）。"""
    z = d @ p["V"]
    return (z @ p["R"]) @ p["V"].T + (d - z @ p["V"].T)


def mahalanobis(cov: LedoitWolf, x: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(cov.mahalanobis(x), 0.0))


def derangements(n: int, n_k: int, seed: int) -> list[np.ndarray]:
    """E4（run_phase_c.py）と同じ作り方の derangement（Confirmation 内の位置）。"""
    return [
        generate_derangement(n, np.random.default_rng(seed + DERANGEMENT_SEED_OFFSET + k))
        for k in range(n_k)
    ]


def _dist_stats(x: np.ndarray, prefix: str) -> dict[str, float]:
    x = np.asarray(x, dtype=float)
    return {
        f"{prefix}_mean": float(np.mean(x)),
        f"{prefix}_sd": float(np.std(x, ddof=1)),
        f"{prefix}_median": float(np.median(x)),
        f"{prefix}_q05": float(np.quantile(x, 0.05)),
        f"{prefix}_q95": float(np.quantile(x, 0.95)),
    }


def injection_diagnostics(
    h: dict[str, np.ndarray],
    split: np.ndarray,
    perms: list[np.ndarray],
    k_max: int,
    quantile: float,
    alphas: tuple[float, ...],
) -> tuple[dict, list[dict], list[dict]]:
    """1 model・1 層の診断。h は r_aff, r_neu, s_aff, s_neu（(n, D)、float64）。"""
    disc = split == "discovery"
    conf = split == "confirmation"
    d_r = h["r_aff"] - h["r_neu"]
    d_s = h["s_aff"] - h["s_neu"]
    dr_c, ds_c = d_r[conf], d_s[conf]
    n_c = int(conf.sum())

    # -- cos --
    cos_matched = row_cos(dr_c, ds_c)
    cos_random = np.stack([row_cos(dr_c[p], ds_c) for p in perms])  # (K, n_c)
    cos_rand_mean_per_pair = cos_random.mean(axis=0)

    # -- Procrustes（Discovery の aff と neu の状態を対応点として学習）--
    x_r = np.vstack([h["r_aff"][disc], h["r_neu"][disc]])
    x_s = np.vstack([h["s_aff"][disc], h["s_neu"][disc]])
    proc = fit_procrustes(x_r, x_s, k_max)
    d_al = apply_linear(proc, dr_c)
    d_al_via_states = apply_affine(proc, h["r_aff"][conf]) - apply_affine(proc, h["r_neu"][conf])
    offset = (proc["mu_tgt"] - proc["mu_src"]).ravel()
    err_raw = rel_err(dr_c, ds_c)
    err_al = rel_err(d_al, ds_c)
    err_rand_raw = np.stack([rel_err(dr_c[p], ds_c) for p in perms]).mean(axis=0)
    err_rand_al = np.stack([rel_err(d_al[p], ds_c) for p in perms]).mean(axis=0)
    cos_al = row_cos(d_al, ds_c)

    # 絶対状態（Clinical）の距離: raw / 平均オフセットだけ補正 / Procrustes 全体
    hs_c = h["s_aff"][conf]
    hr_c = h["r_aff"][conf]
    abs_raw = np.linalg.norm(hr_c - hs_c, axis=1)
    abs_off = np.linalg.norm(hr_c - proc["mu_src"] + proc["mu_tgt"] - hs_c, axis=1)
    abs_full = np.linalg.norm(apply_affine(proc, hr_c) - hs_c, axis=1)

    # -- on-manifold（Ledoit-Wolf, Discovery の Self 状態）--
    lw = LedoitWolf().fit(np.vstack([h["s_aff"][disc], h["s_neu"][disc]]))
    real = np.vstack([h["s_aff"][conf], h["s_neu"][conf]])
    d_real = mahalanobis(lw, real)
    thr = float(np.quantile(d_real, quantile))
    base = h["s_neu"][conf]
    maha_rows = [
        {"state": "real_self_confirmation_aff_and_neu", "alpha": np.nan, "distances": d_real},
        {
            "state": "real_self_confirmation_neu",
            "alpha": np.nan,
            "distances": mahalanobis(lw, base),
        },
        {
            "state": "real_self_confirmation_aff",
            "alpha": np.nan,
            "distances": mahalanobis(lw, hs_c),
        },
    ]
    for a in alphas:
        maha_rows += [
            {
                "state": "s_neu_plus_alpha_matched_reader_delta",
                "alpha": a,
                "distances": mahalanobis(lw, base + a * dr_c),
            },
            {
                "state": "s_neu_plus_alpha_random_donor_reader_delta",
                "alpha": a,
                "distances": np.concatenate([mahalanobis(lw, base + a * dr_c[p]) for p in perms]),
            },
            {
                "state": "s_neu_plus_alpha_procrustes_aligned_reader_delta",
                "alpha": a,
                "distances": mahalanobis(lw, base + a * d_al),
            },
            {
                "state": "s_neu_plus_alpha_self_delta",
                "alpha": a,
                "distances": mahalanobis(lw, base + a * ds_c),
            },
        ]
    maha_out = []
    for r in maha_rows:
        dd = r["distances"]
        maha_out.append(
            {
                "state": r["state"],
                "alpha": r["alpha"],
                "n": int(len(dd)),
                **_dist_stats(dd, "mahalanobis"),
                "threshold_real_quantile": thr,
                "exceed_rate": float(np.mean(dd > thr)),
            }
        )

    summary = {
        "n_discovery_pairs": int(disc.sum()),
        "n_confirmation_pairs": n_c,
        "hidden_dim": int(d_r.shape[1]),
        "procrustes_k": int(proc["k"]),
        "n_random_derangements": len(perms),
        **_dist_stats(cos_matched, "cos_matched"),
        **_dist_stats(cos_random.ravel(), "cos_random_donor"),
        "frac_pairs_matched_cos_gt_mean_random": float(
            np.mean(cos_matched > cos_rand_mean_per_pair)
        ),
        "mean_cos_matched_minus_random": float(np.mean(cos_matched - cos_rand_mean_per_pair)),
        **_dist_stats(cos_al, "cos_aligned_matched"),
        "rel_err_raw_matched_mean": float(np.mean(err_raw)),
        "rel_err_raw_matched_median": float(np.median(err_raw)),
        "rel_err_aligned_matched_mean": float(np.mean(err_al)),
        "rel_err_aligned_matched_median": float(np.median(err_al)),
        "rel_err_raw_random_mean": float(np.mean(err_rand_raw)),
        "rel_err_aligned_random_mean": float(np.mean(err_rand_al)),
        "frac_pairs_aligned_err_lt_raw": float(np.mean(err_al < err_raw)),
        "norm_delta_r_mean": float(np.linalg.norm(dr_c, axis=1).mean()),
        "norm_delta_s_mean": float(np.linalg.norm(ds_c, axis=1).mean()),
        "norm_aligned_delta_mean": float(np.linalg.norm(d_al, axis=1).mean()),
        "norm_mean_offset_mu_s_minus_mu_r": float(np.linalg.norm(offset)),
        "offset_over_mean_norm_delta_r": float(
            np.linalg.norm(offset) / np.linalg.norm(dr_c, axis=1).mean()
        ),
        # 差分注入ではオフセットが相殺される: f(h_aff) − f(h_neu) と線形部分だけの写像の差
        "max_abs_diff_affine_vs_linear_delta": float(np.max(np.abs(d_al_via_states - d_al))),
        "max_rel_diff_affine_vs_linear_delta": float(np.max(rel_err(d_al_via_states, d_al))),
        "abs_clin_dist_raw_mean": float(abs_raw.mean()),
        "abs_clin_dist_offset_corrected_mean": float(abs_off.mean()),
        "abs_clin_dist_procrustes_mean": float(abs_full.mean()),
        "abs_clin_norm_self_centered_mean": float(
            np.linalg.norm(hs_c - proc["mu_tgt"], axis=1).mean()
        ),
        "ledoit_wolf_shrinkage": float(lw.shrinkage_),
        "mahalanobis_threshold_quantile": quantile,
        "mahalanobis_threshold": thr,
    }
    pair_rows = [
        {
            "conf_pos": i,
            "cos_matched": float(cos_matched[i]),
            "cos_random_donor_mean": float(cos_rand_mean_per_pair[i]),
            "cos_aligned_matched": float(cos_al[i]),
            "rel_err_raw": float(err_raw[i]),
            "rel_err_aligned": float(err_al[i]),
            "rel_err_raw_random_mean": float(err_rand_raw[i]),
            "rel_err_aligned_random_mean": float(err_rand_al[i]),
            "abs_clin_dist_raw": float(abs_raw[i]),
            "abs_clin_dist_offset_corrected": float(abs_off[i]),
            "abs_clin_dist_procrustes": float(abs_full[i]),
        }
        for i in range(n_c)
    ]
    return summary, maha_out, pair_rows


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument(
        "--paper-table-tex",
        default="iclr2027/ICLR 2027_JP/tables/v1_internal_sharing_summary.tex",
        help="論文 Table 19（tab:v1_shared_geometry）を含む tex（再現チェック用、読むだけ）",
    )
    ap.add_argument(
        "--output-root",
        default=None,
        help="出力ルート（既定は設定の output_root。開発中の試走は別の場所に出す）",
    )
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    out_root = args.output_root or cfg["output_root"]
    with ReanalysisRun.start("r5_v1_alignment", args.config, cfg_hash, out_root) as run:
        _body(run, cfg, args)


def _body(run: ReanalysisRun, cfg: dict, args: argparse.Namespace) -> None:
    r5 = cfg["r5_v1_alignment"]
    run.register_input(args.config)
    seed = int(cfg["seed"])
    k_max = int(r5["procrustes_pca_dim"])
    quantile = float(r5["mahalanobis_quantile"])

    paper19 = parse_table19(
        open(run.register_input(resolve(args.paper_table_tex)), encoding="utf-8").read()
    )
    pairs = build_pairs(pd.read_csv(run.register_input(r5["stimuli"])))

    e2_rows: list[dict] = []
    t19_rows: list[dict] = []
    inj_rows: list[dict] = []
    maha_rows: list[dict] = []
    inj_pair_rows: list[dict] = []

    for model in cfg["models"]:
        # ---- E2 ----
        e1 = pd.read_csv(run.register_input(r5["e1_glob"].format(model=model)))
        e2 = pd.read_csv(run.register_input(r5["e2_glob"].format(model=model)))
        rows = e2_rows_for_model(model, e1, e2)
        e2_rows += rows
        for r in rows:
            if r["selection"] != "table19_max_alignment_gain":
                continue
            pub = paper19.get((model, r["axis"]))
            for col in (
                "r2_cross_r_to_s",
                "r2_cross_s_to_r",
                "rsa_correlation",
                "r2_aligned_transfer",
                "alignment_gain",
            ):
                t19_rows.append(
                    {
                        "model": model,
                        "axis": r["axis"],
                        "layer": r["layer"],
                        "column": col,
                        "recomputed": r[col],
                        "paper": pub[col] if pub else np.nan,
                        "match": bool(pub is not None and abs(pub[col] - r[col]) <= TABLE19_TOL),
                    }
                )

        # ---- E4 注入ベクトル ----
        pl = pd.read_csv(run.register_input(r5["e3_pair_level_glob"].format(model=model)))
        split = split_from_pair_level(pairs, pl)
        e4 = pd.read_csv(run.register_input(r5["e4_results_glob"].format(model=model)))
        prim = e4[np.isclose(e4["alpha"], 1.0) & e4["is_confirmatory"].astype(bool)]
        if len(prim) != 1:
            raise AssertionError(f"{model}: E4 Primary 行が {len(prim)} 件です")
        layer = int(prim["layer"].iloc[0])
        n_k = int(prim["n_random_derangements"].iloc[0])
        alphas = tuple(sorted(a for a in e4["alpha"].unique() if a >= 1.0))
        with np.load(run.register_input(r5["hidden_states_glob"].format(model=model))) as z:
            h = {
                k: z[f"{k}_{layer}"].astype(np.float64)
                for k in ("r_aff", "r_neu", "s_aff", "s_neu")
            }
        for k, v in h.items():
            if v.shape[0] != len(pairs) or not np.all(np.isfinite(v)):
                raise AssertionError(f"{model} {k}_{layer}: 行数不一致または非有限値")
        perms = derangements(int((split == "confirmation").sum()), n_k, seed)
        summ, maha, prow = injection_diagnostics(h, split, perms, k_max, quantile, alphas)
        meta = {
            "model": model,
            "layer": layer,
            "relative_depth": float(prim["relative_depth"].iloc[0]),
        }
        inj_rows.append({**meta, **summ})
        maha_rows += [{**meta, **m} for m in maha]
        conf_ids = pairs["pair_id"].values[split == "confirmation"]
        inj_pair_rows += [{**meta, "pair_id": conf_ids[r["conf_pos"]], **r} for r in prow]

    e2_df = pd.DataFrame(e2_rows)
    t19_df = pd.DataFrame(t19_rows)
    inj_df = pd.DataFrame(inj_rows)
    maha_df = pd.DataFrame(maha_rows)
    run.write_csv("e2_decomposition.csv", e2_df)
    run.write_csv("table19_reproduction_check.csv", t19_df)
    run.write_csv("e4_injection_vector_diagnostics.csv", inj_df)
    run.write_csv("e4_injection_mahalanobis.csv", maha_df)
    run.write_csv("e4_injection_pair_level.csv", pd.DataFrame(inj_pair_rows))

    sel = e2_df[e2_df["selection"] != "all_layers_summary"]
    summary = {
        "definitions": {
            "table19_selection": "model × target ごとに alignment_gain 最大の層"
            "（論文と同じ事後選択）",
            "e1_reader_peak": "E1 の Reader held-out R²"
            "（target_{V,A}_human_r2_reader）最大の層。"
            "alignment_gain を見ずに決めるが、同じ EmoBank データで選んだ層である",
            "alignment_gain": "r2_aligned_transfer − r2_pca_direct"
            "（同じ PCA 部分空間内での回転の寄与）。"
            "raw の Direct R→S（r2_cross_r_to_s）との差ではない",
            "random_donor": f"Confirmation 内の derangement（E4 と同じ generate_derangement、"
            f"rng seed = config seed + {DERANGEMENT_SEED_OFFSET} + k、K は E4 CSV の"
            " n_random_derangements）",
            "procrustes": "Discovery の (h_R,aff, h_S,aff) と (h_R,neu, h_S,neu) を対応点として、"
            "train 平均で中心化 → joint SVD で k 次元 → 部分空間内で直交 Procrustes → 残差は恒等"
            f"（k_max = {k_max}）",
            "r2_within_note": "E2 の r2_within_r / r2_within_s は全次元の StandardScaler→Ridge(α)"
            "（run_phase_a.py evaluate_cross_decoding_and_geometry）で、E1 の PCA→Ridge と異なる",
            "rel_err": "‖Δ_inj − Δh_S,i‖ / ‖Δh_S,i‖（Confirmation ペア）",
            "mahalanobis": "Discovery の Self 状態（aff, neu、2×96 点）で"
            " Ledoit-Wolf 共分散を推定。"
            f"閾値は Confirmation の実在 Self 状態（aff, neu）の距離の {quantile} 分位",
        },
        "limitations": [
            "hidden_dim D（1152–2048）が推定点数 n=192 より大きく、共分散は Ledoit-Wolf の"
            "縮小（スケールした単位行列への収縮）に強く依存する。"
            "Mahalanobis 距離は縮小の強さで変わり、"
            "真の多様体への距離ではなく、Discovery の Self 状態分布に対する"
            "相対的な外れ具合の目安に留まる",
            "on-manifold 診断は 1 層・prompt-end 1 トークンの状態だけを見ており、"
            "後続層での状態や出力分布の自然さは評価しない",
            "Procrustes は 192 点で学習し、k=min(k_max, n−1, D) 次元の部分空間外は恒等写像のまま",
            "E1 ピーク層も EmoBank で選ばれており、E2 と同じデータに依存する",
        ],
        "table19_reproduction": {
            "all_match": bool(t19_df["match"].all()),
            "tolerance": TABLE19_TOL,
            "n_mismatch": int((~t19_df["match"]).sum()),
            "mismatches": t19_df[~t19_df["match"]].to_dict("records"),
        },
        "e2_selected_rows": sel.drop(
            columns=[c for c in sel.columns if c.startswith(("n_layers", "alignment_gain_"))]
            + [c for c in sel.columns if c.endswith(("_median", "_max"))],
            errors="ignore",
        ).to_dict("records"),
        "e2_all_layers": e2_df[e2_df["selection"] == "all_layers_summary"]
        .dropna(axis=1, how="all")
        .to_dict("records"),
        "e4_injection": inj_df.to_dict("records"),
        "e4_mahalanobis": maha_df[
            ["model", "state", "alpha", "exceed_rate", "mahalanobis_mean", "mahalanobis_median"]
        ].to_dict("records"),
    }
    run.write_json("summary.json", summary)
    if not t19_df["match"].all():
        run.notes.append("Table 19 の値が論文と一致しない行があります（summary.json 参照）")
    manifest = run.finish()
    pd.set_option("display.width", 250)
    print(t19_df[~t19_df["match"]].to_string())
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main()
