"""G3(独立データでの Gate 再評価): Discovery で部位と方向を選び、Confirmation だけで評価する。

仕様(承認済み): ``aidlc/spaces/default/intents/261113-rebuttal-g2-g5/construction/
u2-g3-independent-evaluation/functional-design/{functional-spec,rules}.md``(BR1.1〜BR9.1)。

2 つの段階に分けて実行する(``--phase``)。GPU の run はそれぞれ dry-run と本番を別の run_id で行う。

- discovery: 新 seed の pair_id 分割を作り、Discovery の全層・3 位置(prompt_end、pre_V、pre_A)の
  隠れ状態から、Reader 予測を目標にした ridge の交差検証 R² で位置 × 軸ごとの層を選ぶ。方向、
  対照方向(random 5、直交 5)、中立の平均を推定して、選択済み設定(selected_config.json と
  selected_arrays.npz)を保存する。そのハッシュを manifest に記録する。
- confirmation: 選択済み設定のハッシュを検証した後、Confirmation の pair_id だけで、選んだ
  「部位 × 軸」の 4 指標(傾き、特異性、必要性、話題 TVD)を評価する。production は G2 の
  g2_verdict.json の検証と、g2_additional_approval の照合が通らなければ拒否する(契約 C7、C2)。

確認的な判定は行わない。科学的判定は常に inconclusive(理由 method_unvalidated)で、旧 Gate の
GO / NO_GO は「記述的な旧 Gate 判定」として legacy_gate に別に記録する(U0 の NFR2.7)。
pre_V / pre_A での評価は、既存の RQ1 のコードを変えずに、``generation_patch``
を使う新しいコードで行う
(確認事項 C3)。話題統制(topic TVD)は prompt_end でだけ定義されるため、生成段階の位置では評価しない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import u0_config as cfgmod  # noqa: E402
import u0_gates as gates  # noqa: E402
import u0_model as um  # noqa: E402
import u0_protection as prot  # noqa: E402
import u0_records as rec  # noqa: E402
import u0_runs as runs  # noqa: E402
import u0_split as sp  # noqa: E402
import u0_stats as st  # noqa: E402
from u0_synthetic import SyntheticEngine, synthetic_frame  # noqa: E402,F401

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AXES = ("V", "A")
SCRIPT = "scripts/rebuttal/g3_independent_gate.py"
EXIT_REFUSED = 3

INTERPRETATION_CONSTRAINTS = [
    "部位選択はデコード性能に基づく。デコード性能が高い部位が因果的に有効とは限らない。",
    "192 ペアはすべて過去の分析に使われている。独立性は「新しい部位選択の手続き」に限り、「データが"
    "新しい」とは主張しない。pre_V、pre_A、相対深度 0.65 は RQ2 が全ペアで選んだ位置で、確認的な"
    "独立証拠ではない。",
    "旧 Gate の絶対閾値は、この測定系の自然な差に比べて大きい可能性がある。閾値を満たさないことは、"
    "効果の不存在の証拠ではない。",
    "G2 は常に inconclusive のため、旧 Gate の NO_GO を効果不存在の根拠にしない。L1 の不合格も、"
    "科学的な効果不存在と解釈しない。",
    "縮小版は Qwen2.5-1.5B-Instruct 1 モデルの結果で、ほかの family に一般化しない。",
    "感度分析(RQ2 の 15 ペアの除外)は、サンプルが小さい場合、記述のみ。",
    "確認的検定を採用していない。探索的な並べ替え p 値と Holm の表示は、第一種の誤りの制御や仮定の"
    "成立を保証しない。並べ替えの設計(U2-O4)が未決の間は p 値を出力しない。",
    "旧 Gate の GO / NO_GO は「記述的な旧 Gate 判定」で、G3 の科学的結論にも、"
    "実行許可にも使わない。",
    "pre_A × A の必要性(減衰)は、構造的交絡(pre_A は V の値の後ろの位置で、全候補に同じ活性を"
    "置換する設計による、除去なしの自己活性置換でも生じる差)が解消するまで、科学的には未検証。"
    "テンプレート行での恒等性の合格を、全候補での恒等性の合格と解釈しない。",
]


# pre_A × A の必要性は、構造的交絡が解消するまで、科学的には未検証として扱う(2026-11-17 承認)
NECESSITY_SCIENTIFIC_STATUS = {
    "pre_A:A": {
        "status": "unverified_structural_confound",
        "reason": "pre_A は V の値の後ろの位置で、候補ごとに活性が異なる。全候補に同じ"
        "(テンプレートの)活性を置換する設計のため、除去なしの自己活性置換でも、テンプレート"
        "以外の候補は clean と一致しない。必要性(減衰)の指標には、除去の効果とこの構造的な差が"
        "混ざる。",
        "template_row_pass_is_not_all_candidates_pass": True,
    },
    "note": "estimand を維持できるか、再設計が必要かは、dry-run の後に別途判断する。"
    "対照の結果は減衰量から差し引かない。新しい閾値・判定は作らない。",
}


# ====================================================================== データ型
@dataclass
class PairRow:
    pair_id: str
    emotion: str
    aff_text: str
    neu_text: str


@dataclass
class CallLog:
    rows: list[dict[str, Any]] = field(default_factory=list)

    def add(self, tag: dict[str, Any], ev: float, ea: float) -> None:
        self.rows.append({"record_index": len(self.rows), **tag, "ev": ev, "ea": ea})

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


def numerics_for_phase(spec: dict[str, Any], phase: str) -> um.Numerics:
    """phase ごとの数値規約。Discovery は従来の規約(legacy_single)で固定(`g3_disc_prod_001` は
    その規約で実行済みで、再計算・再選択しない)。Confirmation だけ ``spec.numerics`` に従う。"""
    return um.Numerics.from_spec(spec) if phase == "confirmation" else um.Numerics()


def pair_rows_from_df(df: pd.DataFrame, source_df: pd.DataFrame, emotion_col: str) -> list[PairRow]:
    col = emotion_col if emotion_col in df.columns else "emotion"
    out = []
    for _, r in df.iterrows():
        aff, neu = um.pair_texts(r, source_df)
        out.append(PairRow(str(r["pair_id"]), str(r[col]), aff, neu))
    return out


# ====================================================================== 分割と過去の分割
def rq3_pair_split_ids(df: pd.DataFrame, discovery_ratio: float, seed: int) -> tuple[set, set]:
    """RQ3 の Discovery / Confirmation の分割(``run_rq3_path_mediation`` と同じ手順)の再構成。"""
    rng = np.random.RandomState(int(seed))
    # pandas 3 では unique() が ArrowStringArray を返し、rng.shuffle に直接渡すと警告が出る
    # (「Sequence ではなく、正しい動作は保証されない」)。元の RQ3 のコードが shuffle した、通常の
    # NumPy の object 配列に明示的に変換する(出現順は同じで、シャッフル後の並びは変わらない)。
    unique_pairs = np.asarray(df["pair_id"].unique(), dtype=object)
    rng.shuffle(unique_pairs)
    n_disc = int(round(len(unique_pairs) * float(discovery_ratio)))
    return {str(p) for p in unique_pairs[:n_disc]}, {str(p) for p in unique_pairs[n_disc:]}


class NonFiniteHiddenStateError(RuntimeError):
    """取得した隠れ状態(または Reader 予測)に、NaN か inf がある。層選択に進まず停止する。"""

    def __init__(self, diagnostics: dict[str, Any]):
        self.diagnostics = diagnostics
        super().__init__(
            "non_finite_hidden_state: "
            f"NaN {diagnostics['n_nan']} 件、inf {diagnostics['n_inf']} 件"
            f"(全 {diagnostics['n_values']} 値)。位置・件数は hidden_finite_check.json"
        )


def check_hidden_finite(
    st_arr: dict[str, dict[str, np.ndarray]],
    pair_ids: list[str],
    y_v: np.ndarray | None = None,
    y_a: np.ndarray | None = None,
    max_locations: int = 50,
) -> dict[str, Any]:
    """Discovery の全隠れ状態(ペア × 層 × 次元。位置 × aff/neu)の NaN・inf を検査する。

    値は変更しない(補完も除外もしない)。診断に、位置・条件ごとの件数と、異常のある
    (pair_id、層)の位置(最大 ``max_locations`` 件)を残す。``ok`` が False なら呼び出し側が停止する。
    Reader 予測(y_v、y_a)も、層選択の目的変数なので同じ検査をする。
    """
    cells: dict[str, Any] = {}
    locations: list[dict[str, Any]] = []
    n_values = n_nan = n_inf = 0
    for pos, conds in st_arr.items():
        for cond, arr in conds.items():
            a = np.asarray(arr)
            nan_m, inf_m = np.isnan(a), np.isinf(a)
            c_nan, c_inf = int(nan_m.sum()), int(inf_m.sum())
            n_values += int(a.size)
            n_nan += c_nan
            n_inf += c_inf
            cells[f"{pos}:{cond}"] = {
                "shape": list(a.shape),
                "n_values": int(a.size),
                "n_nan": c_nan,
                "n_inf": c_inf,
            }
            if c_nan or c_inf:
                bad = (nan_m | inf_m).sum(axis=2)  # (ペア, 層) ごとの異常な値の数
                for i, layer in zip(*np.nonzero(bad), strict=True):
                    if len(locations) < max_locations:
                        locations.append(
                            {
                                "position": pos,
                                "condition": cond,
                                "pair_id": pair_ids[int(i)] if int(i) < len(pair_ids) else None,
                                "layer": int(layer),
                                "n_nonfinite": int(bad[i, layer]),
                            }
                        )
    targets: dict[str, Any] = {}
    for name, y in (("reader_v", y_v), ("reader_a", y_a)):
        if y is None:
            continue
        ya = np.asarray(y, dtype=float)
        t_nan, t_inf = int(np.isnan(ya).sum()), int(np.isinf(ya).sum())
        n_values += int(ya.size)
        n_nan += t_nan
        n_inf += t_inf
        targets[name] = {"n_values": int(ya.size), "n_nan": t_nan, "n_inf": t_inf}
        if t_nan or t_inf:
            for i in np.nonzero(~np.isfinite(ya))[0]:
                if len(locations) < max_locations:
                    locations.append(
                        {
                            "position": "reader_prediction",
                            "condition": name,
                            "pair_id": pair_ids[int(i)] if int(i) < len(pair_ids) else None,
                            "layer": None,
                            "n_nonfinite": 1,
                        }
                    )
    return {
        "ok": n_nan == 0 and n_inf == 0,
        "n_values": n_values,
        "n_nan": n_nan,
        "n_inf": n_inf,
        "cells": cells,
        "reader_targets": targets,
        "locations": locations,
        "locations_truncated": (n_nan + n_inf) > 0 and len(locations) >= max_locations,
        "note": "値は変更していない。補完・除外はしない。非有限値が 1 つでもあれば層選択に進まない",
    }


def reconstruct_prior_splits(source_df: pd.DataFrame, spec: dict[str, Any]) -> dict[str, dict]:
    """RQ1 と RQ3 の過去の分割を、コードと同じ手順で再構成する。"""
    p = spec["data"]["prior_splits"]
    train, test = um.split_pairs_rq1(source_df, p["rq1"]["train_ratio"], p["rq1"]["seed"])
    r3d, r3c = rq3_pair_split_ids(source_df, p["rq3"]["discovery_ratio"], p["rq3"]["seed"])
    return {
        "rq1": {
            "train": set(train["pair_id"].astype(str)),
            "test": set(test["pair_id"].astype(str)),
        },
        "rq3": {"discovery": r3d, "confirmation": r3c},
    }


def prior_split_overlap(
    disc: list[str], conf: list[str], prior: dict[str, dict[str, set]]
) -> dict[str, Any]:
    """過去の分割との重なりの件数(BR4.1)。重ならない新しいデータは作れないことの記録。"""
    out: dict[str, Any] = {"n_discovery": len(disc), "n_confirmation": len(conf), "sources": {}}
    d, c = set(disc), set(conf)
    used: set[str] = set()
    for name, groups in prior.items():
        entry: dict[str, Any] = {}
        for gname, ids in groups.items():
            ids = {str(i) for i in ids}
            used |= ids
            entry[gname] = {
                "n": len(ids),
                "overlap_with_new_discovery": len(ids & d),
                "overlap_with_new_confirmation": len(ids & c),
            }
        out["sources"][name] = entry
    out["n_pairs_used_in_any_reconstructed_prior_split"] = len(used & (d | c))
    out["not_reconstructed"] = [
        {
            "source": "v1_discovery_confirmation",
            "reason": "V1 の分割は保存結果から再構成していない(必要なら別途確認する)",
        },
        {
            "source": "rq2_spatiotemporal_map",
            "reason": "RQ2 の位置選択は全 192 ペアを使った(独立性の限界として記録する)",
        },
    ]
    return out


# ====================================================================== Discovery: 部位選択
def cv_r2_by_layer(
    h_all: np.ndarray, y: np.ndarray, protocol: dict[str, Any]
) -> list[dict[str, Any]]:
    """層ごとの交差検証 R²(Reader 予測を ridge で予測)。層ごとに ridge の候補から最良を選ぶ。

    h_all は (n, L, D)。交差検証は Discovery の内側で完結する。分割は並び順どおりの KFold
    (shuffle なし)で、n の並びは pair_id のソート順に固定して呼ぶこと。R² は、検証 fold の
    予測を集めた(out-of-fold)値で計算する。
    """
    from sklearn.linear_model import Ridge
    from sklearn.model_selection import KFold
    from sklearn.preprocessing import StandardScaler

    folds = int(protocol["cv_folds"])
    alphas = [float(a) for a in protocol["ridge_alphas"]]
    standardize = protocol.get("preprocessing", "none") == "standardize"
    y = np.asarray(y, dtype=np.float64)
    sst = float(np.sum((y - y.mean()) ** 2))
    splits = list(KFold(n_splits=folds, shuffle=False).split(np.arange(len(y))))
    out = []
    for layer in range(h_all.shape[1]):
        x = np.asarray(h_all[:, layer, :], dtype=np.float64)
        by_alpha: dict[str, float] = {}
        for alpha in alphas:
            pred = np.zeros_like(y)
            for tr, te in splits:
                xtr, xte = x[tr], x[te]
                if standardize:
                    sc = StandardScaler().fit(xtr)
                    xtr, xte = sc.transform(xtr), sc.transform(xte)
                pred[te] = Ridge(alpha=alpha).fit(xtr, y[tr]).predict(xte)
            by_alpha[repr(alpha)] = (
                1.0 - float(np.sum((y - pred) ** 2)) / sst if sst > 0 else float("nan")
            )
        best_alpha = max(alphas, key=lambda a: (by_alpha[repr(a)], -a))
        out.append(
            {
                "layer": layer,
                "r2": by_alpha[repr(best_alpha)],
                "ridge_alpha": best_alpha,
                "r2_by_alpha": by_alpha,
            }
        )
    return out


def select_layer(r2_rows: list[dict[str, Any]], tie_break: str) -> int:
    """R² が最大の層。同点(完全一致)は tie_break(lowest_layer か highest_layer)で決める。"""
    if tie_break not in ("lowest_layer", "highest_layer"):
        raise ValueError(f"tie_break が不正: {tie_break}")
    best = max(r["r2"] for r in r2_rows)
    tied = [r["layer"] for r in r2_rows if r["r2"] == best]
    return min(tied) if tie_break == "lowest_layer" else max(tied)


def fit_cell_directions(h_layer: np.ndarray, y_v: np.ndarray, y_a: np.ndarray, alpha: float):
    """Reader 予測を目標にした ridge で d_V、d_A を推定する(Discovery のみ。RQ1 と同じ手続き)。"""
    from affective_empathy_eval.interventions import extract_conditional_directions

    d = extract_conditional_directions(h_layer, y_v, y_a, method="ridge", alpha=float(alpha))
    d_v, d_a = np.asarray(d["direction_v"]), np.asarray(d["direction_a"])
    return {
        "d_v": d_v,
        "d_a": d_a,
        "h_std_v": float(np.std(h_layer @ d_v)) or 1.0,
        "h_std_a": float(np.std(h_layer @ d_a)) or 1.0,
    }


def make_controls(d: np.ndarray, axis: str, control_seed: int, k_random: int, k_orth: int):
    """random 方向と直交方向(同ノルム)。seed は RQ1 の規約: +10+k が V、+100+k が A。"""
    from affective_empathy_eval.interventions import generate_control_directions

    base = int(control_seed) + (10 if axis == "V" else 100)
    rand = [generate_control_directions(d, seed=base + k)[0] for k in range(k_random)]
    perp = [generate_control_directions(d, seed=base + k)[1] for k in range(k_orth)]
    return np.stack(rand), np.stack(perp)


def run_selection(
    states: dict[str, dict[str, np.ndarray]],
    y_v: np.ndarray,
    y_a: np.ndarray,
    protocol: dict[str, Any],
    control_seed: int,
    spec: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, np.ndarray], list[dict[str, Any]]]:
    """位置 × 軸ごとの層選択と、選択した部位での方向・対照・中立の平均の推定(Discovery のみ)。"""
    k_r, k_o = int(spec["controls"]["k_random"]), int(spec["controls"]["k_orthogonal"])
    sites: dict[str, Any] = {}
    arrays: dict[str, np.ndarray] = {}
    table: list[dict[str, Any]] = []
    for pos in spec["positions"]:
        for axis, y in (("V", y_v), ("A", y_a)):
            r2_rows = cv_r2_by_layer(states[pos]["aff"], y, protocol)
            layer = select_layer(r2_rows, protocol["tie_break"])
            alpha = r2_rows[layer]["ridge_alpha"]
            h_l = states[pos]["aff"][:, layer, :]
            dirs = fit_cell_directions(h_l, y_v, y_a, alpha)
            d_axis = dirs["d_v"] if axis == "V" else dirs["d_a"]
            rand, perp = make_controls(d_axis, axis, control_seed, k_r, k_o)
            key = f"{pos}:{axis}"
            mu_neu = states[pos]["neu"][:, layer, :].mean(axis=0)
            sites[key] = {
                "position": pos,
                "axis": axis,
                "layer": int(layer),
                "ridge_alpha": float(alpha),
                "cv_r2": float(r2_rows[layer]["r2"]),
                "h_std_v": dirs["h_std_v"],
                "h_std_a": dirs["h_std_a"],
                "cv_r2_by_layer": [
                    {"layer": r["layer"], "r2": r["r2"], "ridge_alpha": r["ridge_alpha"]}
                    for r in r2_rows
                ],
            }
            safe = key.replace(":", "__")
            arrays.update(
                {
                    f"{safe}__d_v": dirs["d_v"],
                    f"{safe}__d_a": dirs["d_a"],
                    f"{safe}__rand": rand,
                    f"{safe}__perp": perp,
                    f"{safe}__mu_neu": mu_neu,
                }
            )
            for r in r2_rows:
                table.append(
                    {
                        "experiment_id": "g3",
                        "data_split": "discovery",
                        "position": pos,
                        "axis": axis,
                        "layer": r["layer"],
                        "cv_r2": r["r2"],
                        "ridge_alpha_best": r["ridge_alpha"],
                        "selected": r["layer"] == layer,
                    }
                )
    return sites, arrays, table


# ====================================================================== Confirmation: Gate の指標
def _alphas_nonzero(alpha_grid: list[float]) -> list[float]:
    return [a for a in alpha_grid if a != 0.0]


def _slope(alpha_grid: list[float], shifts_by_alpha: dict[float, float]) -> float:
    from affective_empathy_eval.interventions import estimate_interventional_slope

    # α = 0 は介入なしと同一(シフトは定義により 0)。RQ1 の dose-response と同じ回帰
    return float(
        estimate_interventional_slope(alpha_grid, [shifts_by_alpha.get(a, 0.0) for a in alpha_grid])
    )


def evaluate_cell_on_pair(
    engine,
    pair: PairRow,
    cell: dict[str, Any],
    site: dict[str, Any],
    arrays: dict[str, np.ndarray],
    spec: dict[str, Any],
    log: CallLog,
    clean_cache: dict,
) -> dict[str, Any]:
    """1 ペア × 1 つの「部位 × 軸」のセル。RQ1 の指標(傾き、特異性、必要性、話題 TVD)と同じ定義。"""
    from affective_empathy_eval.interventions import compute_orthonormal_subspace

    pos, axis = cell["position"], cell["axis"]
    xi = 0 if axis == "V" else 1
    layer = int(site["layer"])
    alpha_grid = [float(a) for a in spec["alpha_grid"]]
    ref = float(spec["specificity_reference_alpha"])
    key = f"{pos}__{axis}"
    d_v, d_a = arrays[f"{key}__d_v"], arrays[f"{key}__d_a"]
    d = d_v if axis == "V" else d_a
    h_std = site["h_std_v"] if axis == "V" else site["h_std_a"]
    rand, perp = arrays[f"{key}__rand"], arrays[f"{key}__perp"]
    mu_neu = arrays[f"{key}__mu_neu"]
    pid = pair.pair_id

    def scored(prep, tag, **kw):
        res = engine.expected(prep, layer=layer, tag=tag, **kw)
        log.add(
            {"pair_id": pid, "position": pos, "axis": axis, "layer": layer, **tag}, res.ev, res.ea
        )
        return res.ev if xi == 0 else res.ea

    ck = (pid, pos)
    if ck not in clean_cache:
        prep_neu = engine.prepare(pair.neu_text, "self", pos)
        prep_aff = engine.prepare(pair.aff_text, "self", pos)
        e_neu = engine.expected(prep_neu, tag={"condition": "clean_neu"})
        e_aff = engine.expected(prep_aff, tag={"condition": "clean_aff"})
        for cond, e in (("clean_neu", e_neu), ("clean_aff", e_aff)):
            log.add(
                {"pair_id": pid, "position": pos, "axis": "both", "layer": -1, "condition": cond},
                e.ev,
                e.ea,
            )
        clean_cache[ck] = (
            prep_neu,
            prep_aff,
            (e_neu.ev, e_neu.ea),
            (e_aff.ev, e_aff.ea),
            np.asarray(e_aff.log_lik, dtype=float),
        )
    prep_neu, prep_aff, e_neu, e_aff, aff_loglik = clean_cache[ck]
    clean_neu, clean_aff = e_neu[xi], e_aff[xi]

    def sweep(direction, tagname, k=None):
        shifts = {}
        for a in _alphas_nonzero(alpha_grid):
            tag = {"condition": tagname, "alpha": a}
            if k is not None:
                tag["control_k"] = k
            val = scored(
                prep_neu, tag, inject={"direction": direction, "alpha": a, "hidden_std": h_std}
            )
            shifts[a] = val - clean_neu
        return shifts

    matched = sweep(d, "inject_affect")
    slope = _slope(alpha_grid, matched)
    rand_shifts = [sweep(r, "inject_random", k) for k, r in enumerate(rand)]
    perp_shifts = [sweep(p, "inject_orthogonal", k) for k, p in enumerate(perp)]
    eff_aff = abs(matched[ref])
    eff_rand = float(np.mean([abs(s[ref]) for s in rand_shifts]))
    eff_perp = float(np.mean([abs(s[ref]) for s in perp_shifts]))
    slope_rand = [_slope(alpha_grid, s) for s in rand_shifts]
    slope_perp = [_slope(alpha_grid, s) for s in perp_shifts]

    # 必要性: Clinical の活性から (d_V, d_A) の部分空間を中心化して除去し、自然差の減衰を見る
    q_sub, _ = compute_orthonormal_subspace(d_v, d_a)
    h_aff = engine.capture_for_patch(prep_aff, layer=layer)
    h_abl = h_aff - ((h_aff - mu_neu) @ q_sub) @ q_sub.T
    abl = scored(prep_aff, {"condition": "ablate_subspace"}, patch=h_abl)
    natural = abs(clean_aff - clean_neu)
    residual = abs(abl - clean_neu)
    min_nat = float(spec["legacy_gate"]["attenuation_min_natural_shift"])
    att = float((natural - residual) / natural) if natural > min_nat else None

    # pre_A の記述的な対照(承認: 2026-11-17): 除去なしの自己活性置換(h_aff そのもので置換)を、
    # 全候補で clean と比較して記録する。pre_A は V の値の後ろの位置で、候補ごとに活性が異なる
    # (全候補に同じ活性を置換する設計による、構造的な差)。この結果は、減衰量から差し引かず、
    # 新しい閾値・判定にも使わない(上の att は、対照を見る前に決まっている)。
    self_patch_control = None
    if pos == "pre_A":
        ctrl = engine.expected(
            prep_aff,
            layer=layer,
            tag={"condition": "self_patch_control"},
            patch=h_aff,
        )
        log.add(
            {
                "pair_id": pid,
                "position": pos,
                "axis": axis,
                "layer": layer,
                "condition": "self_patch_control",
            },
            ctrl.ev,
            ctrl.ea,
        )
        ll_diff = np.abs(np.asarray(ctrl.log_lik, dtype=float) - aff_loglik)
        from u0_model import TEMPLATE_CANDIDATE_INDEX

        self_patch_control = {
            "clean_aff_ev": float(e_aff[0]),
            "clean_aff_ea": float(e_aff[1]),
            "control_ev": float(ctrl.ev),
            "control_ea": float(ctrl.ea),
            "shift_ev": float(ctrl.ev - e_aff[0]),
            "shift_ea": float(ctrl.ea - e_aff[1]),
            "max_abs_loglik_diff_all_candidates": float(ll_diff.max()),
            "n_candidates_differing": int(np.count_nonzero(ll_diff)),
            "template_row_abs_loglik_diff": float(ll_diff[TEMPLATE_CANDIDATE_INDEX]),
            "natural_shift": float(natural),
            "ablation_residual_shift": float(abl - clean_aff),
        }

    tvd = None
    if pos == "prompt_end":  # 話題統制は prompt_end でだけ定義される
        prep_topic = engine.prepare(pair.neu_text, "topic")
        p_clean = engine.topic_probs(prep_topic)
        p_inj = engine.topic_probs(
            prep_topic, layer=layer, inject={"direction": d, "alpha": 1.0, "hidden_std": h_std}
        )
        tvd = 0.5 * float(np.sum(np.abs(p_inj - p_clean)))

    return {
        "pair_id": pid,
        "slope": slope,
        "spec_diff": eff_aff - max(eff_rand, eff_perp),
        "spec_vs_random": eff_aff - eff_rand,
        "spec_vs_orthogonal": eff_aff - eff_perp,
        "slope_contrast_random": slope - float(np.mean(slope_rand)),
        "slope_contrast_orthogonal": slope - float(np.mean(slope_perp)),
        "slope_random": slope_rand,
        "slope_orthogonal": slope_perp,
        "attenuation_ratio": att,
        "natural_shift": natural,
        "topic_tvd": tvd,
        "natural_signed": clean_aff - clean_neu,
        "self_patch_control": self_patch_control,
    }


def summarize_self_patch_control(
    samples: dict[str, list[dict[str, Any]]],
) -> dict[str, Any] | None:
    """pre_A の記述的な対照の集計(記述のみ。基準も判定も作らない。減衰量を補正しない)。

    ``template_row`` の一致は、全候補での一致ではない。pre_A では、全候補の差は設計による
    構造的な差で、この集計はその大きさを記録する。
    """
    out: dict[str, Any] = {}
    for key, rows in samples.items():
        ctrls = [r["self_patch_control"] for r in rows if r.get("self_patch_control")]
        if not ctrls:
            continue
        sv = np.array([c["shift_ev"] for c in ctrls])
        sa = np.array([c["shift_ea"] for c in ctrls])
        ll = np.array([c["max_abs_loglik_diff_all_candidates"] for c in ctrls])
        tm = np.array([c["template_row_abs_loglik_diff"] for c in ctrls])
        nat = np.array([c["natural_shift"] for c in ctrls])
        res = np.array([c["ablation_residual_shift"] for c in ctrls])
        axis_shift = sa if key.endswith(":A") else sv

        def stat(a):
            return {
                "mean": float(np.mean(a)),
                "median": float(np.median(a)),
                "max": float(np.max(a)),
            }

        out[key] = {
            "n_pairs": len(ctrls),
            "abs_shift_V": stat(np.abs(sv)),
            "abs_shift_A": stat(np.abs(sa)),
            "signed_mean_shift_V": float(np.mean(sv)),
            "signed_mean_shift_A": float(np.mean(sa)),
            "max_abs_loglik_diff_all_candidates": float(ll.max()),
            "template_row_max_abs_loglik_diff": float(tm.max()),
            "template_row_identity_passed": bool(tm.max() == 0.0),
            "all_candidates_identity_passed": bool(ll.max() == 0.0),
            "abs_control_shift_over_natural_shift": stat(
                np.abs(axis_shift) / np.where(nat > 0, nat, np.nan)
            ),
            "abs_ablation_residual_shift": stat(np.abs(res)),
            "note": "記述的な対照。除去なしの自己活性置換による、全候補での clean との差。"
            "減衰量から差し引かず、閾値・判定にも使わない。テンプレート行での一致は、"
            "全候補での恒等性を意味しない。",
        }
    return out or None


class IdentityCheckError(RuntimeError):
    """自分の活性で置換した結果が clean と一致しない(数値規約が成立していない)。"""

    def __init__(self, report: dict[str, Any]):
        self.report = report
        super().__init__(
            "identity_check_failed: 自己活性の置換が clean と一致しない"
            f"(最大差 V={report['max_abs_diff']['V']:.3e}、A={report['max_abs_diff']['A']:.3e})"
        )


def identity_check(engine, rows, cells, sites) -> dict[str, Any]:
    """自己活性置換の恒等性(Confirmation の必要性の評価と同じ経路。3 位置)。

    各「ペア × 部位 × 条件(aff、neu)」で、同じ文の活性(``capture_for_patch``)で置換した結果が、
    置換なしの clean とビット単位で一致するかを調べる(``batch_aligned`` では 0 が期待値)。

    - prompt_end、pre_V: 全 81 候補で一致する(位置が全候補で同じ活性を持つ)。
    - **pre_A**: V の値の後ろの位置で、候補ごとに活性が異なる。全候補に同じ(中立テンプレートの)
      活性を置換するのは RQ2 以来の設計で、テンプレート以外の候補は、自己活性の置換でも clean と
      一致しない。したがって pre_A の恒等性は、**テンプレートの候補の行**で検査する。全候補の差は
      「設計による差」として記録するだけで、合否には使わない。
    """
    from u0_model import TEMPLATE_CANDIDATE_INDEX

    tmpl = TEMPLATE_CANDIDATE_INDEX

    checks: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    max_v = max_a = max_ll = 0.0
    for pair in rows:
        for cell in cells:
            pos = cell["position"]
            layer = int(sites[f"{pos}:{cell['axis']}"]["layer"])
            for which, text in (("aff", pair.aff_text), ("neu", pair.neu_text)):
                key = (pair.pair_id, pos, layer, which)
                if key in seen:  # 同じ部位・層の別の軸は、同じ検査
                    continue
                seen.add(key)
                prep = engine.prepare(text, "self", pos)
                clean = engine.expected(prep, layer=layer)  # 置換なしなので、層は結果に影響しない
                h = engine.capture_for_patch(prep, layer=layer)
                s2 = engine.expected(prep, layer=layer, patch=h)
                ll_diff = np.abs(np.asarray(s2.log_lik) - np.asarray(clean.log_lik))
                dv, da = abs(s2.ev - clean.ev), abs(s2.ea - clean.ea)
                if pos == "pre_A":
                    gated = float(ll_diff[tmpl])  # テンプレートの行だけで合否を判定する
                    g_v = g_a = gated
                    basis = "template_row"
                else:
                    gated = float(ll_diff.max())
                    g_v, g_a = float(dv), float(da)
                    basis = "all_candidates"
                max_v, max_a, max_ll = max(max_v, g_v), max(max_a, g_a), max(max_ll, gated)
                checks.append(
                    {
                        "pair_id": pair.pair_id,
                        "position": pos,
                        "layer": layer,
                        "text": which,
                        "basis": basis,
                        "gated_abs_diff_V": g_v,
                        "gated_abs_diff_A": g_a,
                        "gated_max_abs_loglik_diff": gated,
                        "info_all_candidates_abs_diff_V": float(dv),
                        "info_all_candidates_abs_diff_A": float(da),
                        "info_all_candidates_max_abs_loglik_diff": float(ll_diff.max()),
                    }
                )
    by_position: dict[str, dict[str, Any]] = {}
    for c in checks:
        e = by_position.setdefault(
            c["position"],
            {
                "n": 0,
                "basis": c["basis"],
                "max_gated_abs_diff": 0.0,
                "max_info_all_candidates": 0.0,
            },
        )
        e["n"] += 1
        e["max_gated_abs_diff"] = max(
            e["max_gated_abs_diff"], c["gated_abs_diff_V"], c["gated_abs_diff_A"]
        )
        e["max_info_all_candidates"] = max(
            e["max_info_all_candidates"],
            c["info_all_candidates_abs_diff_V"],
            c["info_all_candidates_abs_diff_A"],
        )
    for e in by_position.values():
        e["all_candidates_identity_passed"] = bool(e["max_info_all_candidates"] == 0.0)
    return {
        "n_checks": len(checks),
        "n_pairs": len(rows),
        "positions": sorted(by_position),
        "by_position": by_position,
        "max_abs_diff": {"V": float(max_v), "A": float(max_a)},
        "max_abs_loglik_diff": float(max_ll),
        "passed": bool(max_v == 0.0 and max_a == 0.0 and max_ll == 0.0),
        "passed_scope": {
            p: ("template_row_only" if e["basis"] == "template_row" else "all_candidates")
            for p, e in by_position.items()
        },
        "all_candidates_identity_passed": {
            p: e["all_candidates_identity_passed"] for p, e in by_position.items()
        },
        "checks": checks,
        "note": "自分の活性による置換 = clean(ビット一致)。prompt_end・pre_V は全候補、pre_A は"
        "テンプレートの候補の行で判定する。**pre_A の合格は、テンプレート行だけの恒等性であり、"
        "全候補での恒等性ではない**(pre_A の全候補の差は設計による構造的な差で、記録のみ)。"
        "判定の範囲は passed_scope、全候補の結果は all_candidates_identity_passed を参照。"
        "0 でなければ production に進まない。",
    }


def collect_confirmation(
    engine, rows, cells, sites, arrays, spec, log
) -> dict[str, list[dict[str, Any]]]:
    clean_cache: dict = {}
    samples: dict[str, list[dict[str, Any]]] = {f"{c['position']}:{c['axis']}": [] for c in cells}
    for pair in rows:
        for cell in cells:
            key = f"{cell['position']}:{cell['axis']}"
            samples[key].append(
                evaluate_cell_on_pair(
                    engine, pair, cell, sites[key], arrays, spec, log, clean_cache
                )
            )
    return samples


# ====================================================================== 旧 Gate(記述的)
def _ci(values: list[float], bs: dict[str, Any]) -> dict[str, float]:
    """RQ1 と同じ方法(既存の compute_bootstrap_ci)。旧 Gate との比較可能性のために呼ぶ。"""
    from affective_empathy_eval.statistics import compute_bootstrap_ci

    vals = [v for v in values if v is not None]
    if len(vals) >= 2:
        p, lo, hi = compute_bootstrap_ci(
            vals, n_boot=bs["n_boot"], ci_level=bs["level"], seed=bs["seed"]
        )
    elif len(vals) == 1:
        p = lo = hi = float(vals[0])
    else:
        p = lo = hi = float("nan")
    return {"point": float(p), "ci_lower": float(lo), "ci_upper": float(hi), "n": len(vals)}


def legacy_cell_cis(samples: list[dict[str, Any]], bs: dict[str, Any]) -> dict[str, Any]:
    """1 つの「部位 × 軸」の旧 Gate の 4 基準の点推定と区間。"""
    topic = [s["topic_tvd"] for s in samples]
    return {
        "slope": _ci([s["slope"] for s in samples], bs),
        "specificity": _ci([s["spec_diff"] for s in samples], bs),
        "necessity": _ci([s["attenuation_ratio"] for s in samples], bs),
        "topic_tvd": _ci(topic, bs) if all(t is not None for t in topic) else None,
    }


def legacy_cell_decision(cis: dict[str, Any], gate_cfg: dict[str, Any]) -> dict[str, Any]:
    """既存の evaluate_go_no_go_gate と同じ規則: 区間の下限 > 閾値(話題 TVD は上限 < 閾値)の積集合。

    topic_tvd が定義されない位置(生成段階)では、decision は ``not_evaluable``。
    """
    min_slope = float(gate_cfg.get("min_sufficiency_slope", 0.1))
    min_spec = float(gate_cfg.get("min_specificity_diff", 0.05))
    min_nec = float(gate_cfg.get("min_necessity_attenuation", 0.05))
    max_topic = float(gate_cfg.get("max_topic_tvd", 0.15))
    crit: dict[str, Any] = {
        "slope": {
            "ci_lower": cis["slope"]["ci_lower"],
            "threshold": min_slope,
            "satisfied": bool(cis["slope"]["ci_lower"] > min_slope),
        },
        "specificity": {
            "ci_lower": cis["specificity"]["ci_lower"],
            "threshold": min_spec,
            "satisfied": bool(cis["specificity"]["ci_lower"] > min_spec),
        },
        "necessity": {
            "ci_lower": cis["necessity"]["ci_lower"],
            "threshold": min_nec,
            "n": cis["necessity"]["n"],
            "satisfied": bool(cis["necessity"]["ci_lower"] > min_nec),
        },
    }
    if cis["topic_tvd"] is None:
        crit["topic_tvd"] = {
            "value": None,
            "ci_lower": None,
            "ci_upper": None,
            "threshold": max_topic,
            "satisfied": None,
            "note": "話題統制は prompt_end でだけ定義される(生成段階では評価しない)",
        }
        return {"criteria": crit, "decision": "not_evaluable"}
    crit["topic_tvd"] = {
        "value": cis["topic_tvd"]["point"],
        "ci_lower": cis["topic_tvd"]["ci_lower"],
        "ci_upper": cis["topic_tvd"]["ci_upper"],
        "threshold": max_topic,
        "satisfied": bool(cis["topic_tvd"]["ci_upper"] < max_topic),
    }
    ok = all(c["satisfied"] for c in crit.values())
    return {"criteria": crit, "decision": "GO" if ok else "NO_GO"}


def legacy_position_decision(dec_v: str | None, dec_a: str | None) -> str | None:
    """RQ1 と同じ軸の組み合わせ表記(GO / GO (Valence-only) / GO (Arousal-only) / NO_GO)。"""
    if dec_v is None or dec_a is None or "not_evaluable" in (dec_v, dec_a):
        return None
    if dec_v == "GO" and dec_a == "GO":
        return "GO"
    if dec_v == "GO":
        return "GO (Valence-only)"
    if dec_a == "GO":
        return "GO (Arousal-only)"
    return "NO_GO"


def build_legacy_gate(samples, cells, spec) -> dict[str, Any]:
    bs, gate_cfg = spec["stats"]["bootstrap"], spec["legacy_gate"]
    cell_out = []
    decisions: dict[str, dict[str, str]] = {}
    for c in cells:
        key = f"{c['position']}:{c['axis']}"
        cis = legacy_cell_cis(samples[key], bs)
        dec = legacy_cell_decision(cis, gate_cfg)
        decisions.setdefault(c["position"], {})[c["axis"]] = dec["decision"]
        cell_out.append(
            {
                "position": c["position"],
                "axis": c["axis"],
                "criteria": {
                    **{k: v for k, v in cis.items() if v is not None},
                    "evaluation": dec["criteria"],
                },
                "decision": dec["decision"],
            }
        )
    by_position = {
        p: legacy_position_decision(d.get("V"), d.get("A")) for p, d in decisions.items()
    }
    return {
        "kind": "descriptive_legacy",
        "decision": by_position.get("prompt_end"),
        "decision_by_position": by_position,
        "cells": cell_out,
        "correction": "none",
        "note": "記述的な旧 Gate 判定。科学的判定・実行許可には使わない。",
    }


# ====================================================================== 探索的な解析
def specificity_contrast(samples, cells, spec, design: dict[str, Any] | None, min_b_perm: int):
    """ゼロ基準の特異性の対比(matched の傾き − 対照の傾きの平均)。探索的。区間のみ、p
    値は設計の確定後。"""
    bs = spec["stats"]["bootstrap"]
    out: dict[str, Any] = {}
    n_pairs = len(next(iter(samples.values())))
    idx = st.make_bootstrap_indices(n_pairs, bs["n_boot"], bs["seed"])
    for c in cells:
        key = f"{c['position']}:{c['axis']}"
        sm = samples[key]
        entry: dict[str, Any] = {}
        for ctrl, field_name in (
            ("random", "slope_contrast_random"),
            ("orthogonal", "slope_contrast_orthogonal"),
        ):
            vals = np.array([s[field_name] for s in sm])
            ci = st.bootstrap_many(
                {"mean": lambda v, **_: float(np.mean(v))},
                {"v": vals},
                indices=idx,
                n_boot=bs["n_boot"],
                seed=bs["seed"],
                level=bs["level"],
            )["mean"]
            entry[ctrl] = {
                "estimate": ci["estimate"],
                "ci_lower": ci["ci_lower"],
                "ci_upper": ci["ci_upper"],
                "ci_level": ci["ci_level"],
                "n": n_pairs,
            }
        entry["p_exploratory"] = None
        if design is not None:
            own = np.array([s["slope"] for s in sm])
            others = np.array([s["slope_random"] for s in sm])
            entry["p_exploratory"] = st.make_p_exploratory(
                own,
                others,
                np.ones(n_pairs),
                b_perm=int(design["b_perm"]),
                seed=int(design["seed"]),
                min_b_perm=min_b_perm,
                design=dict(design),
            )
        else:
            entry["p_exploratory_note"] = "U2-O4 が未確定のため、p 値を出力しない(区間のみ)"
        out[key] = entry
    return out


def sensitivity_excluding(samples, cells, spec, excluded_ids: set[str] | None) -> dict[str, Any]:
    """RQ2 の因果評価の 15 ペアを除いた旧 Gate の区間(併記。主判定を置き換えない)。"""
    if not excluded_ids:
        return {
            "performed": False,
            "reason": "15 件の pair_id を保存結果から特定できない(O2)ため、感度分析を実施しない",
        }
    bs = spec["stats"]["bootstrap"]
    out: dict[str, Any] = {
        "performed": True,
        "excluded_pair_ids": sorted(excluded_ids),
        "cells": {},
    }
    for c in cells:
        key = f"{c['position']}:{c['axis']}"
        kept = [s for s in samples[key] if s["pair_id"] not in excluded_ids]
        out["cells"][key] = {
            "n_after_exclusion": len(kept),
            "criteria": {k: v for k, v in legacy_cell_cis(kept, bs).items() if v},
            "descriptive_only": len(kept) < 20,
        }
    return out


# ====================================================================== ゲートと判定
def evaluate_gates(
    *,
    split_disjoint: bool,
    selected_hash_verified: bool | None,
    g2_checked: bool | None,
    samples,
    cells,
) -> dict[str, Any]:
    complete = all(len(samples.get(f"{c['position']}:{c['axis']}", [])) > 0 for c in cells) and all(
        np.isfinite(s["slope"]) and np.isfinite(s["spec_diff"]) for v in samples.values() for s in v
    )
    l1 = {
        "E-1": {"name": "split_is_disjoint", "passed": bool(split_disjoint)},
        "E-2": {"name": "selected_config_hash_verified", "passed": selected_hash_verified},
        "E-3": {"name": "u0_manifest_protection_approval_and_g2_checks", "passed": g2_checked},
        "E-4": {"name": "no_missing_cells", "passed": bool(complete)},
    }
    l2 = {}
    for c in cells:
        key = f"{c['position']}:{c['axis']}"
        sm = samples[key]
        nat = np.array([s["natural_signed"] for s in sm])
        l2[key] = {
            "recorded_only": True,
            "natural_signed_mean": float(nat.mean()),
            "natural_abs_mean": float(np.abs(nat).mean()),
            "n": len(sm),
        }
    return {"execution_quality": l1, "diagnostics": l2, "statistical_criteria": "not_adopted"}


def derive_verdict(gates_: dict[str, Any], execution_status: str = "success") -> dict[str, Any]:
    if execution_status != "success":
        return {"verdict": "not_applicable", "verdict_reasons": ["execution_failed"]}
    fails = [
        f"quality_gate_failed:{k}"
        for k, v in gates_["execution_quality"].items()
        if v["passed"] is False
    ]
    return {"verdict": "inconclusive", "verdict_reasons": ["method_unvalidated", *fails]}


REQUIRED_CONSTRAINT_KEYWORDS = (
    "デコード性能",  # BR2.3: デコード性能が高い部位が因果的に有効とは限らない
    "新しい部位選択の手続き",  # BR4.2: 独立性の限界
    "効果の不存在",  # BR6.4: 旧 Gate の NO_GO を効果不存在の根拠にしない
    "旧 Gate",  # BR6.6: 記述的な旧 Gate 判定
)


def validate_constraints(summary: dict[str, Any]) -> None:
    """必須の解釈上の制約が欠けていれば検証エラー(BR2.3、BR4.2、BR6.4、BR6.6)。"""
    text = "\n".join(summary.get("interpretation_constraints") or [])
    missing = [k for k in REQUIRED_CONSTRAINT_KEYWORDS if k not in text]
    if missing:
        raise rec.RecordError(f"解釈上の制約が欠けている: {missing}")


RESULT_COLUMNS = [
    "experiment_id",
    "run_id",
    "model",
    "condition",
    "control_group",
    "is_control",
    "data_split",
    "effect_size",
    "effect_unit",
    "ci_lower",
    "ci_upper",
    "ci_level",
    "n",
    "comparison_family",
    "correction_method",
    "criterion_id",
    "criterion_threshold",
    "criterion_pass",
]


def build_results_table(legacy, contrast, n: int, *, run_id: str, model: str) -> pd.DataFrame:
    rows = []

    def add(cond, ctrl, is_ctrl, est, lo, hi, unit, family="none", corr="none", n_=None):
        rows.append(
            {
                "experiment_id": "g3",
                "run_id": run_id,
                "model": model,
                "condition": cond,
                "control_group": ctrl,
                "is_control": is_ctrl,
                "data_split": "confirmation",
                "effect_size": est,
                "effect_unit": unit,
                "ci_lower": lo,
                "ci_upper": hi,
                "ci_level": 0.95,
                "n": n if n_ is None else n_,
                "comparison_family": family,
                "correction_method": corr,
                "criterion_id": None,
                "criterion_threshold": None,
                # 旧 Gate の行の criterion_pass は null(閾値の比較の真偽は legacy_gate にだけ置く)
                "criterion_pass": None,
            }
        )

    for cell in legacy["cells"]:
        tag = f"{cell['position']}:{cell['axis']}"
        for name in ("slope", "specificity", "necessity", "topic_tvd"):
            ci = cell["criteria"].get(name)
            if ci:
                add(
                    f"legacy:{tag}:{name}",
                    "none",
                    False,
                    ci["point"],
                    ci["ci_lower"],
                    ci["ci_upper"],
                    name,
                    n_=ci.get("n"),
                )
    for key, entry in contrast.items():
        for ctrl in ("random", "orthogonal"):
            e = entry[ctrl]
            add(
                f"specificity_contrast:{key}:vs_{ctrl}",
                f"{ctrl}_directions",
                False,
                e["estimate"],
                e["ci_lower"],
                e["ci_upper"],
                "slope_difference",
                "display_only",
                "holm_display",
            )
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def holm_for_groups(contrast: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """p 値が出力されているときだけ、表示用の Holm(2 件ずつ別々に)を付ける。"""
    out = {}
    for gname, keys in spec["stats"]["holm_groups"].items():
        pv = {
            k: contrast[k]["p_exploratory"]["value"]
            for k in keys
            if k in contrast and contrast[k].get("p_exploratory")
        }
        if pv:
            out[gname] = st.holm_display(pv)
    return out


# ====================================================================== 実行
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="G3 独立評価(GPU は本人が srun の中で実行する)")
    ap.add_argument("--config", default="configs/rebuttal_g3.yaml")
    ap.add_argument("--phase", choices=["discovery", "confirmation"], required=True)
    ap.add_argument("--run-kind", choices=rec.RUN_KINDS, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--split-seed", type=int, default=None)
    ap.add_argument("--discovery-run", default=None)
    ap.add_argument("--g2-verdict", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def _sha_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _load_ids(path: str | Path | None) -> set[str] | None:
    if not path:
        return None
    p = Path(path)
    p = p if p.is_absolute() else PROJECT_ROOT / p
    return {
        ln.strip()
        for ln in p.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.startswith("#")
    }


def preflight_report(
    cfg, run_kind, phase, approval_ref, environ=None, env_probe=None
) -> dict[str, Any]:
    problems = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, phase, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    return {
        "run_kind": run_kind,
        "phase": phase,
        "ready": not problems,
        "problems": problems,
        "table": cfgmod.preflight_table(cfg, phase),
        "pending": cfgmod.pending_keys(cfg, run_kind, phase),
    }


def _open_run(cfg, args, u0_cfg, phase):
    exp = cfg["experiment"]
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    root = args.output_root or (
        exp["cpu_test_output_root"] if args.run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g3",
        args.run_kind,
        run_id=args.run_id,
        git_sha=runs.git_head_sha(),
        config_sha256=cfg_hash,
        pattern=u0_cfg["run_id"]["pattern"],
    )
    rel_out = (
        str(run.out_dir.resolve().relative_to(PROJECT_ROOT))
        if PROJECT_ROOT in run.out_dir.resolve().parents
        else None
    )
    return run, cfg_hash, rel_out


def execute(
    cfg,
    args,
    *,
    engine=None,
    df=None,
    u0_cfg=None,
    discovery_dir: Path | None = None,
    g2_verdict_path: Path | None = None,
    env_probe=None,
) -> Path:
    """discovery か confirmation の run を確保して、実行・集計・書き出しまで行う。"""
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    phase, run_kind = args.phase, args.run_kind
    gates.check_gpu_preconditions(
        run_kind, args.approval_ref
    )  # 出力先を作る前に拒否(承認参照、srun)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)  # 環境の固定(同上)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    spec_sha = cfgmod.spec_sha256(cfg)
    pre = None
    if phase == "confirmation":  # 出力先を作る前に、ハッシュと G2 の検証で拒否する
        pre = precheck_confirmation(cfg, args, discovery_dir, g2_verdict_path)
    run, cfg_hash, rel_out = _open_run(cfg, args, u0_cfg, phase)
    declared = []
    if run_kind != "cpu_test":
        declared = [spec["data"]["dataset_path"]]
        for p in declared:
            run.register_input(p)
    before = prot.protection_from_config(u0_cfg, run_output_dir=rel_out, declared_inputs=declared)
    run.protection_probe = lambda: prot.compare_digests_from_config(
        u0_cfg,
        before,
        prot.protection_from_config(u0_cfg, run_output_dir=rel_out, declared_inputs=declared),
    )
    approval = None
    if run_kind != "cpu_test":
        approval = gates.build_approval_record(
            run_kind,
            args.approval_ref,
            run.run_id,
            gates.conditions_from_env(sys.argv, cfg["runtime"].get("device") or "", None),
        )
    code_state = runs.build_code_state(
        SCRIPT, [(args.config, "config"), (exp["u0_config"], "config")]
    )
    environment = runs.build_environment(cfg["runtime"].get("device") or "cpu", run_kind)
    seeds = {
        "split": None if cfgmod.is_pending(up.get("split_seed")) else int(up["split_seed"]),
        "bootstrap": spec["stats"]["bootstrap"]["seed"],
        "control": None if cfgmod.is_pending(up.get("control_seed")) else int(up["control_seed"]),
    }
    min_b = int(u0_cfg["stats"]["permutation"]["min_b_perm"])
    with run:
        run.begin(
            command=list(sys.argv),
            code_state=code_state,
            environment=environment,
            protection_before=before,
            config_path=args.config,
            config_sha256=cfg_hash,
            seeds=seeds,
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_sha},
            extra={
                "phase": phase,
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
            },
        )
        run.log("config", f"phase={phase} run_kind={run_kind} spec_sha256={spec_sha}")
        source_df = df if df is not None else load_dataset(spec)
        if phase == "discovery":
            return _run_discovery(
                run, cfg, engine, source_df, spec, up, exp, run_kind, min_b, args, spec_sha
            )
        return _run_confirmation(
            run, cfg, engine, source_df, spec, up, exp, run_kind, min_b, args, spec_sha, pre
        )


def load_dataset(spec) -> pd.DataFrame:
    from affective_empathy_eval.data import load_v3_matched_pair_table

    return load_v3_matched_pair_table(str(PROJECT_ROOT / spec["data"]["dataset_path"]))


def _write_calls(run, log: CallLog) -> None:
    run.write_csv("records.csv", log.frame())


def _run_discovery(run, cfg, engine, source_df, spec, up, exp, run_kind, min_b, args, spec_sha):
    protocol = (
        dict(up["selection_protocol"])
        if not cfgmod.is_pending(up.get("selection_protocol"))
        else None
    )
    if run_kind != "cpu_test" and protocol is None:
        raise RuntimeError("selection_protocol が未確定")
    protocol = protocol or {
        "cv_folds": 3,
        "ridge_alphas": [1.0, 10.0],
        "preprocessing": "none",
        "tie_break": "lowest_layer",
    }  # cpu_test 専用の仮の手続き(本番には使わない)
    split_seed = int(up["split_seed"]) if not cfgmod.is_pending(up.get("split_seed")) else 0
    control_seed = int(up["control_seed"]) if not cfgmod.is_pending(up.get("control_seed")) else 0
    ids = sorted(source_df["pair_id"].astype(str))
    emo = spec["data"]["split"]["stratify_by"]
    strata = dict(zip(source_df["pair_id"].astype(str), source_df[emo].astype(str), strict=True))
    disc_ids, conf_ids = sp.split_pair_ids(
        ids, split_seed, tuple(spec["data"]["split"]["ratio"]), strata
    )
    sp.assert_discovery_only(disc_ids, conf_ids, "Discovery 処理")  # 共通部分がないこと
    prior = reconstruct_prior_splits(source_df, spec)
    overlap = prior_split_overlap(disc_ids, conf_ids, prior)
    review_path = PROJECT_ROOT / spec["data"]["prior_usage_review_path"]
    dataset_sha = (
        _sha_file(PROJECT_ROOT / spec["data"]["dataset_path"])
        if (PROJECT_ROOT / spec["data"]["dataset_path"]).exists()
        else hashlib.sha256(b"").hexdigest()
    )
    record = sp.build_split_record(
        seed=split_seed,
        ratio=tuple(spec["data"]["split"]["ratio"]),
        disc=disc_ids,
        conf=conf_ids,
        source_dataset={"path": spec["data"]["dataset_path"], "sha256": dataset_sha},
        prior_usage_review={
            "path": spec["data"]["prior_usage_review_path"],
            "sha256": _sha_file(review_path),
        },
    )
    sp.write_split(run, record, disc_ids, conf_ids)
    run.write_json("prior_usage.json", overlap)

    if engine is None:
        engine = build_engine(cfg, "discovery")
    if getattr(engine, "numerics", um.Numerics()) != um.Numerics():
        raise RuntimeError(
            "quality_gate_failed:numerics_mismatch Discovery は従来の数値規約(legacy_single)で固定"
            "(g3_disc_prod_001 はその規約で実行済み。再計算・再選択しない)"
        )
    rows = pair_rows_from_df(
        source_df[source_df["pair_id"].astype(str).isin(disc_ids)].sort_values("pair_id"),
        source_df,
        emo,
    )
    if run_kind == "dry_run":
        rows = rows[: int(exp["dry_run_n_pairs"])]
    sp.assert_discovery_only([r.pair_id for r in rows], conf_ids, "隠れ状態の取得")

    states: dict[str, dict[str, list[np.ndarray]]] = {
        p: {"aff": [], "neu": []} for p in spec["positions"]
    }
    y_v, y_a = [], []
    for r in rows:
        for pos in spec["positions"]:
            states[pos]["aff"].append(
                engine.capture_all_layers(engine.prepare(r.aff_text, "self", pos))
            )
            states[pos]["neu"].append(
                engine.capture_all_layers(engine.prepare(r.neu_text, "self", pos))
            )
        rd = engine.expected(engine.prepare(r.aff_text, "reader"), tag={"condition": "reader"})
        y_v.append(rd.ev)
        y_a.append(rd.ea)
    st_arr = {p: {k: np.stack(v) for k, v in d.items()} for p, d in states.items()}
    run.log("capture", f"n_pairs={len(rows)} positions={spec['positions']}")
    # 有限性の検査(dry_run と production の両方)。非有限値が 1 つでもあれば、層選択に進まず停止する
    finite = check_hidden_finite(st_arr, [r.pair_id for r in rows], np.array(y_v), np.array(y_a))
    run.write_json("hidden_finite_check.json", finite)
    run.log("finite_check", f"ok={finite['ok']} n_nan={finite['n_nan']} n_inf={finite['n_inf']}")
    if not finite["ok"]:
        raise NonFiniteHiddenStateError(finite)

    if run_kind == "dry_run":
        run.write_json(
            "dry_run_check.json",
            {
                "n_pairs": len(rows),
                "shapes": {p: list(d["aff"].shape) for p, d in st_arr.items()},
                "split": {"n_discovery": len(disc_ids), "n_confirmation": len(conf_ids)},
                "note": "dry_run: 隠れ状態の取得と分割だけ。選択と評価は行わない。所要時間は "
                "run.log を参照",
            },
        )
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict=None,
            notes="dry_run: 科学的判定は行わない",
        )
        return run.out_dir

    sites, arrays, table = run_selection(
        st_arr, np.array(y_v), np.array(y_a), protocol, control_seed, spec
    )
    npz = run.output_path("selected_arrays.npz")
    np.savez(npz, **arrays)
    run.register_output("selected_arrays.npz")
    hid = run.output_path("discovery_hidden.npz")
    np.savez_compressed(
        hid,
        **{f"{p}__{k}": v for p, d in st_arr.items() for k, v in d.items()},
        y_v=np.array(y_v),
        y_a=np.array(y_a),
        pair_ids=np.array([r.pair_id for r in rows]),
    )
    run.register_output("discovery_hidden.npz")
    sel_doc = {
        "selection_protocol": protocol,
        "split_seed": split_seed,
        "control_seed": control_seed,
        "discovery_pair_ids_sha256": record["discovery_pair_ids_sha256"],
        "confirmation_pair_ids_sha256": record["confirmation_pair_ids_sha256"],
        "arrays_file": "selected_arrays.npz",
        "arrays_sha256": run.outputs["selected_arrays.npz"],
        "sites": sites,
        "interpretation_constraints": INTERPRETATION_CONSTRAINTS[:2],
    }
    run.write_json("selected_config.json", sel_doc)
    model = f"{spec['model']['family']}_{spec['model']['variant']}"
    t = pd.DataFrame(table)
    t.insert(1, "run_id", run.run_id)
    t.insert(2, "model", model)
    run.write_csv("discovery_table.csv", t)
    _write_calls(
        run,
        CallLog(
            rows=[
                {
                    "record_index": i,
                    "condition": "reader",
                    "pair_id": r.pair_id,
                    "ev": y_v[i],
                    "ea": y_a[i],
                }
                for i, r in enumerate(rows)
            ]
        ),
    )
    gates.assert_negative_result_saved(run, ("selected_config.json", "discovery_table.csv"))
    run.finish(
        "completed",
        protection_check=run.protection_probe(),
        negative_result_saved=True,
        scientific_verdict="inconclusive",
        extra={
            "selected_config_sha256": run.outputs["selected_config.json"],
            "selected_arrays_sha256": run.outputs["selected_arrays.npz"],
            "split_file": "split.json",
            "prior_usage_file": "prior_usage.json",
        },
    )
    return run.out_dir


def load_discovery(discovery_dir: Path) -> dict[str, Any]:
    """Discovery の run を読み、選択済み設定のハッシュを検証する(E-2)。失敗なら拒否する。"""
    d = Path(discovery_dir)
    if runs.run_state(d) != "completed":
        raise gates.GateError("discovery_incomplete", f"Discovery の run が完了していない: {d}")
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("experiment_id") != "g3" or manifest.get("phase") != "discovery":
        raise gates.GateError("discovery_wrong_run", "g3 の discovery の run ではない")
    for fname, key in (
        ("selected_config.json", "selected_config_sha256"),
        ("selected_arrays.npz", "selected_arrays_sha256"),
    ):
        if _sha_file(d / fname) != manifest.get(key):
            raise gates.GateError(
                "selected_config_hash_mismatch",
                f"{fname} のハッシュが manifest と一致しない(Confirmation を拒否)",
            )
    sel = json.loads((d / "selected_config.json").read_text(encoding="utf-8"))
    split = sp.load_split(d / "split.json")
    if split["discovery_pair_ids_sha256"] != sel["discovery_pair_ids_sha256"]:
        raise gates.GateError("split_mismatch", "選択済み設定の分割と split.json が一致しない")
    arrays = dict(np.load(d / "selected_arrays.npz"))
    return {"selected": sel, "arrays": arrays, "split": split, "manifest": manifest, "dir": d}


def precheck_confirmation(cfg, args, discovery_dir=None, g2_verdict_path=None) -> dict[str, Any]:
    """Confirmation の事前検査。出力先を作る前・モデルを読む前に呼ぶ。

    Discovery の選択済み設定のハッシュを検証し(E-2)、production では G2 の g2_verdict.json の検証
    (契約 C7)と g2_additional_approval の照合を行う。通らなければ GateError で拒否する。
    """
    up = cfg["upstream"]
    ddir = Path(discovery_dir or up["discovery_run"])
    ddir = ddir if ddir.is_absolute() else PROJECT_ROOT / ddir
    disc = load_discovery(ddir)
    upstream_runs = [
        {
            "run_id": ddir.name,
            "manifest_sha256": _sha_file(ddir / "manifest.json"),
            "relation": "discovery_run",
        }
    ]
    g2_info: dict[str, Any] = {}
    g2_checked: bool | None = None
    if args.run_kind == "production":
        if not args.run_id:
            raise gates.GateError(
                "run_id_required",
                "G3 の production は --run-id が必要(追加承認を G3 の run_id と照合するため)",
            )
        vp = Path(g2_verdict_path or up["g2_verdict_path"])
        vp = vp if vp.is_absolute() else PROJECT_ROOT / vp
        loaded = gates.validate_g2_verdict(vp)
        upstream_runs.append(
            {
                "run_id": loaded["verdict"]["source_run_id"],
                "manifest_sha256": loaded["verdict"]["source_manifest_sha256"],
                "relation": "g2_verdict_source",
            }
        )
        g2_info = gates.check_g3_production(
            g3_run_id=args.run_id,
            verdict_path=vp,
            approval=up["g2_additional_approval"],
            upstream_runs=upstream_runs,
        )
        g2_checked = True
    return {
        "disc": disc,
        "ddir": ddir,
        "upstream_runs": upstream_runs,
        "g2_info": g2_info,
        "g2_checked": g2_checked,
    }


def _run_confirmation(
    run, cfg, engine, source_df, spec, up, exp, run_kind, min_b, args, spec_sha, pre
):
    disc, ddir = pre["disc"], pre["ddir"]
    split = disc["split"]
    upstream_runs, g2_info, g2_checked = pre["upstream_runs"], pre["g2_info"], pre["g2_checked"]
    cells = spec["cells"]
    sites = disc["selected"]["sites"]
    emo = spec["data"]["split"]["stratify_by"]
    conf_ids = split["confirmation_pair_ids"]
    sp.assert_discovery_only(
        conf_ids, split["discovery_pair_ids"], "Confirmation の評価対象"
    )  # 逆向きの確認
    rows = pair_rows_from_df(
        source_df[source_df["pair_id"].astype(str).isin(conf_ids)].sort_values("pair_id"),
        source_df,
        emo,
    )
    if run_kind == "dry_run":
        rows = rows[: int(exp["dry_run_n_pairs"])]
    if engine is None:
        engine = build_engine(cfg, "confirmation")
    want = numerics_for_phase(spec, "confirmation")
    if getattr(engine, "numerics", None) != want:
        raise RuntimeError(
            f"quality_gate_failed:numerics_mismatch エンジンの数値規約 "
            f"{getattr(engine, 'numerics', None)} が spec.numerics {want} と一致しない"
        )
    # pad_to の事前検査(全テキスト × 全課題。超えれば停止し、暗黙に切り詰めない)
    items = []
    for r in rows:
        items += [(r.neu_text, "self"), (r.aff_text, "self"), (r.neu_text, "topic")]
    numerics_report = engine.validate_numerics(items)
    disc_spec_sha = disc["manifest"]["spec_ref"]["sha256"]
    numerics_doc = {
        "confirmation": numerics_report,
        "discovery_run": {
            "run_id": ddir.name,
            "numerics": um.Numerics().as_dict(),
            "note": "Discovery の方向・対照・mu_neu は従来の数値規約(単独 capture の隠れ状態)から"
            "推定した。再計算・再選択しない。Confirmation は batch_aligned(混在を記録する)",
        },
        "mixed_numerics": numerics_report.get("capture_mode") != um.Numerics().capture_mode,
        "spec_sha256": {
            "discovery_run": disc_spec_sha,
            "confirmation": spec_sha,
            "changed_by_spec_numerics": disc_spec_sha != spec_sha,
        },
    }
    run.log("numerics", json.dumps(numerics_report, ensure_ascii=False))
    run.write_json("numerics.json", numerics_doc)
    # 恒等性の検査(dry_run は全 dry-run ペア、production は先頭の数ペア。評価の前)
    sel_sites = {
        f"{c['position']}:{c['axis']}": sites[f"{c['position']}:{c['axis']}"] for c in cells
    }
    n_id = int(exp.get("identity_check_n_pairs", {}).get(run_kind, 0) or 0)
    identity = None
    if n_id > 0:
        identity = identity_check(engine, rows[:n_id], cells, sel_sites)
        run.write_json("identity_check.json", identity)
        run.log(
            "identity_check",
            f"passed={identity['passed']} n_checks={identity['n_checks']} "
            f"max_abs_diff={identity['max_abs_diff']}",
        )
        if run_kind == "production" and not identity["passed"]:
            raise IdentityCheckError(identity)  # 評価に進まない
    log = CallLog()
    samples = collect_confirmation(engine, rows, cells, sites, disc["arrays"], spec, log)
    run.log("evaluate", f"n_pairs={len(rows)} cells={len(cells)} calls={len(log.rows)}")
    _write_calls(run, log)
    run.write_json("engine_info.json", engine.model_info())

    if run_kind == "dry_run":
        run.write_json(
            "dry_run_check.json",
            {
                "n_pairs": len(rows),
                "n_calls": len(log.rows),
                "cells": [f"{c['position']}:{c['axis']}" for c in cells],
                "numerics": numerics_report,
                "identity_check": None
                if identity is None
                else {k: v for k, v in identity.items() if k != "checks"},
                "production_blocked_by_identity_check": bool(
                    identity is not None and not identity["passed"]
                ),
                "pre_A_self_patch_control": summarize_self_patch_control(samples),
                "necessity_scientific_status": NECESSITY_SCIENTIFIC_STATUS,
                "note": "dry_run: 少数ペアの評価で所要時間と環境を確認する。結果は解釈しない。"
                "恒等性が 0 でなければ production に進まない",
            },
        )
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict=None,
            notes="dry_run: 科学的判定は行わない",
        )
        return run.out_dir

    design = (
        None
        if cfgmod.is_pending(up.get("p_exploratory_design"))
        else dict(up["p_exploratory_design"])
    )
    legacy = build_legacy_gate(samples, cells, spec)
    contrast = specificity_contrast(samples, cells, spec, design, min_b)
    sens = sensitivity_excluding(
        samples, cells, spec, _load_ids(up.get("rq2_causal_pair_ids_file"))
    )
    gates_ = evaluate_gates(
        split_disjoint=True,
        selected_hash_verified=True,
        g2_checked=g2_checked,
        samples=samples,
        cells=cells,
    )
    verdict = derive_verdict(gates_)
    model = f"{spec['model']['family']}_{spec['model']['variant']}"
    table = build_results_table(legacy, contrast, len(rows), run_id=run.run_id, model=model)
    constraints = list(INTERPRETATION_CONSTRAINTS)
    summary = {
        "summary_schema_version": 1,
        "experiment_id": "g3",
        "run_id": run.run_id,
        "model": model,
        "scientific_verdict": verdict["verdict"],
        "verdict_basis": [
            {
                "criterion_id": "legacy_gate",
                "pass": None,
                "detail": "旧 Gate は記述的(legacy_gate を参照)。判定には使わない",
            }
        ],
        "negative_result": False,
        "interpretation_constraints": constraints,
        "gate_decision": legacy["decision"],
        "gate_decision_kind": "descriptive_legacy",
        "legacy_gate": legacy,
        "specificity_contrast": contrast,
        "exploratory_vs_independent": {
            "exploratory_n": split["n_discovery"],
            "independent_n": split["n_confirmation"],
        },
        "spec_ref": {"path": args.config, "sha256": spec_sha},
        "numerics": numerics_doc,
        "pre_A_self_patch_control": summarize_self_patch_control(samples),
        "necessity_scientific_status": NECESSITY_SCIENTIFIC_STATUS,
        "identity_check": None
        if identity is None
        else {k: v for k, v in identity.items() if k != "checks"},
        "verdict_reasons": verdict["verdict_reasons"],
        "gates": gates_,
        "holm_display": holm_for_groups(contrast, spec),
        "sensitivity_excluding_rq2_15": sens,
        "secondary_recalibration": {
            "status": "not_evaluated",
            "reason": "G1-b の recalibration と同じ規則の基準(自然差の参照値)が未確定"
            if cfgmod.is_pending(up.get("recalibration_reference_natural_shift"))
            else "要実装",
        },
        "discovery": {
            "run_id": ddir.name,
            "selected_config_sha256": disc["manifest"]["selected_config_sha256"],
        },
        "g2": g2_info or None,
        "p_exploratory": {
            k: v["p_exploratory"] for k, v in contrast.items() if v.get("p_exploratory")
        }
        or None,
    }
    validate_constraints(summary)
    run.write_csv("results_table.csv", table)
    # 旧 Gate の GO / NO_GO は、科学的判定とは別の項目(legacy_gate、gate_decision)にだけ置く
    run.write_json("summary.json", summary, allow_keys=("gate_decision", "legacy_gate"))
    gates.assert_negative_result_saved(run, ("results_table.csv", "summary.json"))
    extra = {
        "selected_config_sha256": disc["manifest"]["selected_config_sha256"],
        "upstream_runs": upstream_runs,
    }
    if g2_info:
        extra.update(
            {
                "g2_verdict_sha256": g2_info["g2_verdict_sha256"],
                "g2_additional_approval": up["g2_additional_approval"],
            }
        )
    run.finish(
        "completed",
        protection_check=run.protection_probe(),
        negative_result_saved=True,
        scientific_verdict=verdict["verdict"],
        extra=extra,
    )
    return run.out_dir


def build_engine(cfg, phase="confirmation"):
    """実機の Engine。GPU とモデルを使う(テストからは呼ばない)。"""
    import u0_multimodel as umm

    from affective_empathy_eval.models.registry import get_registry

    spec, rt = cfg["spec"], cfg["runtime"]
    cfgpath = str(PROJECT_ROOT / spec["model"]["models_config"])
    registry = get_registry(cfgpath, spec["model"]["model_set"])
    model_id = (
        registry.get_family(spec["model"]["family"])
        .get_model_spec(spec["model"]["variant"])
        .model_id
    )
    bundle = um.load_pinned_model(model_id, rt["device"], models_config=cfgpath)
    return umm.FormatAwareHFEngine(
        bundle,
        layer=0,
        batch_size=int(rt["batch_size"]),
        numerics=numerics_for_phase(spec, phase),
        format_type=umm.resolve_prompt_format(spec),
    )


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg, _ = cfgmod.load_config(PROJECT_ROOT / args.config)
    overrides = {
        "device": args.device,
        "batch_size": args.batch_size,
        "run_kind": args.run_kind,
        "approval_ref": args.approval_ref,
        "phase": args.phase,
    }
    cfg = cfgmod.with_runtime(cfg, overrides)
    if args.split_seed is not None:
        cfgmod.set_path(cfg, "upstream.split_seed", args.split_seed)
    if args.discovery_run:
        cfgmod.set_path(cfg, "upstream.discovery_run", args.discovery_run)
    if args.g2_verdict:
        cfgmod.set_path(cfg, "upstream.g2_verdict_path", args.g2_verdict)
    if args.preflight:
        report = preflight_report(cfg, args.run_kind, args.phase, args.approval_ref)
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        return 0 if report["ready"] else EXIT_REFUSED
    try:
        gates.enforce(cfg, args.run_kind, args.approval_ref, None, args.phase)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        out = execute(cfg, args, engine=SyntheticEngine(layer=0), df=synthetic_frame(60))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
