#!/usr/bin/env python3
"""G1-b 後処理（CPU のみ）: 保存済み summed LL から V3 RQ1 Gate 指標を代替スコアで再計算する。

入力は G1-b 本番 run（`g1_rescore_v3_gate.py`）が保存した
`v3_gate/<family>/{records.csv, raw_va.npz, raw_topic.npz, model_info.json}` と、
同じ run の `rq1_results.json`（再現確認用）、V3 設定（閾値）だけである。
モデル重みは読まず、GPU も使わない。測定プロトコル（トークン平均 LL の softmax, T=1）は
変えない。ここで作る指標はすべて**事後的な感度分析**で、主解析の Gate 判定を置き換えない。

固定する制約（出力の summary.json にも記録する）:
  方向 d_V・d_A、h_std、mu_neu、train/test 分割、対照方向、介入位置・強度は、G1-b 本番 run が
  主解析（mean-softmax の Reader 予測を目標に推定）で作ったものに固定されている。後処理は
  各尤度計算の「結果側の採点」だけを変えるので、スコア方式を変えたときに方向を推定し直した
  場合の結果は分からない。

計算するスコア変換（configs/rebuttal_g1_scoring.yaml の `scoring` と同じ定義 ＋ 下の追加分）:
  mean_softmax        softmax(L/m, T=1)   主解析の再現（検証用）
  sum_softmax         softmax(L, T=1)     候補集合に制限した完全 JSON の条件付き確率
  mode                argmax(L)           summed LL の最頻値（同点は先頭）
  sum_softmax_T<温度> softmax(L, T)       温度スイープ
  追加（このスクリプトで定義）:
  mode_mean           argmax(L/m)         トークン平均の最頻値。Topic は候補長が 6〜7 で異なるため
                                          mode（summed）と一致しない場合がある
  sum_softmax_T<m>    softmax(L, T=m)     VA 候補の長さ m が全候補で同じとき主解析と同じ分布になる
                                          （実測 m を自動で追加。検証に使う）
Topic 候補は長さが違うので、平均・合計・argmax の違いを Topic の空間ごとに別々に扱う
（変換は VA 空間と Topic 空間のそれぞれの n_candidate_tokens で行う）。T=m の対応は VA だけにある。

Gate 指標の計算は v3/primary/run_rq1_state_induction.py と同じ式・同じ関数を使う:
  サンプル単位の量（傾き・特異性・減衰率・Topic TVD）は `estimate_interventional_slope` の式と
  `run_real_state_induction` の定義どおりに保存値から組み直し、CI は `compute_bootstrap_ci`
  （既定 seed・回数）、判定は `evaluate_go_no_go_gate` をそのまま呼ぶ。

閾値の扱い（混同しない）:
  gate_decisions.csv / gate_quantities.csv は事前指定の**絶対閾値**（configs/v3_experiments.yaml の
  gate_criteria と自然変位フィルタ 0.05）をスコア方式によらず維持した判定である。
  recalibration_descriptive.csv はスコア方式ごとの**閾値再較正**の記述的な表で、別ファイル・別列名
  （*_recal）にあり、Gate 判定（GO / NO_GO）としては出さない。再較正は VA 単位の閾値
  （傾き・特異性・自然変位フィルタ）を、各方式の自然変位の大きさ / mean_softmax の自然変位の
  大きさ で比例させるだけ（Topic TVD と減衰率の閾値は無次元なので再較正しない）。

出力（results/rebuttal/g1_scoring/<run_id>/、ReanalysisRun。既存ファイルは上書きしない）:
  gate_decisions.csv            スコア方式ごとの判定（絶対閾値）と mean_softmax との一致
  gate_quantities.csv           スコア方式 x 指標の点推定・95% CI・判定基準・合否（絶対閾値）
  variant_effects.csv           スコア方式ごとの自然変位・分布の平坦さなど
  recalibration_descriptive.csv 再較正した閾値での各基準の合否（記述的。判定ではない）
  verification.csv              必須検証（失敗が 1 つでもあれば終了コード 1）
  summary.json                  検証の合否・固定した制約・未確認事項・方法
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import (  # noqa: E402
    PROJECT_ROOT,  # noqa: F401  (sys.path にプロジェクトルートを入れる)
    v3_gate_structure_checks,
)

from affective_empathy_eval.interventions import estimate_interventional_slope  # noqa: E402
from affective_empathy_eval.likelihood import build_va_candidates  # noqa: E402
from affective_empathy_eval.prompts import TOPIC_OPTIONS  # noqa: E402
from affective_empathy_eval.reanalysis import ReanalysisRun, load_config, resolve  # noqa: E402
from affective_empathy_eval.scoring_variants import (  # noqa: E402
    ScoreVariant,
    base_scores,
    candidate_value_matrix,
    flatness_diagnostics,
    variant_probs,
    variants_from_config,
)
from affective_empathy_eval.statistics import compute_bootstrap_ci  # noqa: E402

DEFAULT_G1_CONFIG = "configs/rebuttal_g1_scoring.yaml"
ALLOWED_FAMILIES = ("qwen",)  # G1-b の承認範囲は Qwen のみ
REFERENCE_VARIANT = "mean_softmax"
AXES = ("v", "a")  # 値行列の列順（valence, arousal）
TOL_RECONSTRUCT = 1e-6  # mean_softmax の再構成と rq1_results.json の許容（float32 / float64 の差）
TOL_PROB = 1e-9
# 比較に使う RQ1 結果のキー（g1_rescore_v3_gate.GATE_RESULT_KEYS と同じ 8 個）
GATE_RESULT_KEYS = [
    "slope_v_ci",
    "slope_a_ci",
    "specificity_v_ci",
    "specificity_a_ci",
    "attenuation_ratio_v_ci",
    "attenuation_ratio_a_ci",
    "topic_tvd_v_ci",
    "topic_tvd_a_ci",
]
# 指標 -> (評価に使う CI の端, gate_criteria のキー, evaluate_go_no_go_gate の合否キー)
QUANTITY_CRITERIA = {
    "slope_v_ci": ("ci_lower", "min_sufficiency_slope", "dose_response_v_pass"),
    "slope_a_ci": ("ci_lower", "min_sufficiency_slope", "dose_response_a_pass"),
    "specificity_v_ci": ("ci_lower", "min_specificity_diff", "specificity_v_pass"),
    "specificity_a_ci": ("ci_lower", "min_specificity_diff", "specificity_a_pass"),
    "attenuation_ratio_v_ci": (
        "ci_lower",
        "min_necessity_attenuation",
        "endogenous_relevance_v_pass",
    ),
    "attenuation_ratio_a_ci": (
        "ci_lower",
        "min_necessity_attenuation",
        "endogenous_relevance_a_pass",
    ),
    "topic_tvd_v_ci": ("ci_upper", "max_topic_tvd", "topic_v_pass"),
    "topic_tvd_a_ci": ("ci_upper", "max_topic_tvd", "topic_a_pass"),
}
DECISION_KEYS = [
    "dose_response_v_pass",
    "dose_response_a_pass",
    "specificity_v_pass",
    "specificity_a_pass",
    "endogenous_relevance_v_pass",
    "endogenous_relevance_a_pass",
    "topic_v_pass",
    "topic_a_pass",
    "decision_valence",
    "decision_arousal",
    "decision",
]


# ---------------------------------------------------------------------------
# 入力の読み込みと構造の検証
# ---------------------------------------------------------------------------
def load_g1b_inputs(run_dir: Path, family: str) -> dict[str, Any]:
    """G1-b run の v3_gate/<family>/ を読む。必要なファイルが無ければ例外。"""
    base = run_dir / "v3_gate" / family
    need = ["records.csv", "raw_va.npz", "raw_topic.npz", "model_info.json"]
    missing = [f for f in need if not (base / f).is_file()]
    if missing:
        raise FileNotFoundError(f"{base} に必要なファイルがありません: {missing}")
    tags = pd.read_csv(base / "records.csv")
    va = np.load(base / "raw_va.npz")
    topic = np.load(base / "raw_topic.npz")
    out = {
        "base": base,
        "tags": tags,
        "va": {k: np.asarray(va[k]) for k in ("sum_log_likelihood", "n_candidate_tokens")},
        "topic": {k: np.asarray(topic[k]) for k in ("sum_log_likelihood", "n_candidate_tokens")},
        "info": json.loads((base / "model_info.json").read_text(encoding="utf-8")),
        "rq1_path": (base / "rq1_results.json") if (base / "rq1_results.json").is_file() else None,
    }
    for space, key in (("VA_81", "va"), ("TOPIC", "topic")):
        n_rec = int((tags["candidate_space"] == space).sum())
        if out[key]["sum_log_likelihood"].shape[0] != n_rec:
            raise ValueError(
                f"{space}: records.csv の行数 {n_rec} と npz の行数 "
                f"{out[key]['sum_log_likelihood'].shape[0]} が一致しません"
            )
        if out[key]["n_candidate_tokens"].shape != out[key]["sum_log_likelihood"].shape:
            raise ValueError(f"{space}: sum_log_likelihood と n_candidate_tokens の形状が違います")
    return out


class TestIndex:
    """テスト分割の各条件が、空間内のどの行（space_index）にあるかの索引。"""

    __test__ = False  # pytest にテストクラスと誤認させない

    def __init__(self) -> None:
        self.row_ids: list = []
        self.clean_neu: np.ndarray
        self.clean_aff: np.ndarray
        self.ablate: np.ndarray
        self.inject: dict[tuple[str, int], np.ndarray] = {}
        self.rand: dict[tuple[str, int], np.ndarray] = {}
        self.perp: dict[tuple[str, int], np.ndarray] = {}
        self.topic_clean: np.ndarray
        self.topic_inject: dict[str, np.ndarray] = {}


def build_test_index(tags: pd.DataFrame, alpha_grid: list[float], num_controls: int) -> TestIndex:
    """テスト行ごとに必要な条件が過不足なく揃っているかを検証しながら索引を作る。違反は ValueError。

    期待する記録（1 テスト刺激あたり）: clean_neu 1・clean_aff 1・ablate_subspace 1・
    inject_affect 2 軸 x |alpha 格子|・inject_random / inject_orthogonal 各 2 軸 x K・
    topic_clean 1・topic_inject_affect 2 軸。
    """
    test = tags[tags["phase"] == "test"]
    if test.empty:
        raise ValueError("phase=test の記録がありません")
    row_ids = list(pd.unique(test["row_id"]))  # 出現順 = run_real_state_induction の test_df の順
    n = len(row_ids)
    pos = {rid: i for i, rid in enumerate(row_ids)}
    idx = TestIndex()
    idx.row_ids = row_ids

    def blank() -> np.ndarray:
        return np.full(n, -1, dtype=np.int64)

    def put(arr: np.ndarray, rid: Any, space_index: int, what: str) -> None:
        i = pos[rid]
        if arr[i] != -1:
            raise ValueError(f"{what}: row_id={rid} の記録が重複しています")
        arr[i] = int(space_index)

    idx.clean_neu, idx.clean_aff, idx.ablate = blank(), blank(), blank()
    idx.topic_clean = blank()
    for ax in AXES:
        for a in range(len(alpha_grid)):
            idx.inject[(ax, a)] = blank()
        for k in range(num_controls):
            idx.rand[(ax, k)] = blank()
            idx.perp[(ax, k)] = blank()
        idx.topic_inject[ax] = blank()

    for r in test.itertuples(index=False):
        cond = r.condition
        ax = str(r.axis) if isinstance(r.axis, str) else ""
        if cond == "clean_neu":
            put(idx.clean_neu, r.row_id, r.space_index, cond)
        elif cond == "clean_aff":
            put(idx.clean_aff, r.row_id, r.space_index, cond)
        elif cond == "ablate_subspace":
            put(idx.ablate, r.row_id, r.space_index, cond)
        elif cond == "topic_clean":
            put(idx.topic_clean, r.row_id, r.space_index, cond)
        elif cond == "topic_inject_affect":
            put(idx.topic_inject[ax], r.row_id, r.space_index, f"{cond}/{ax}")
        elif cond == "inject_affect":
            hits = [i for i, a in enumerate(alpha_grid) if np.isclose(a, float(r.alpha))]
            if len(hits) != 1:
                raise ValueError(
                    f"alpha={r.alpha} が alpha 格子 {alpha_grid} に 1 つに決まりません"
                )
            put(idx.inject[(ax, hits[0])], r.row_id, r.space_index, f"{cond}/{ax}/{r.alpha}")
        elif cond in ("inject_random", "inject_orthogonal"):
            store = idx.rand if cond == "inject_random" else idx.perp
            k = int(r.control_k)
            if (ax, k) not in store:
                raise ValueError(f"{cond}: 想定外の軸・control_k = ({ax}, {k})")
            put(store[(ax, k)], r.row_id, r.space_index, f"{cond}/{ax}/{k}")
        else:
            raise ValueError(f"想定外の条件: {cond}")

    arrays = {
        "clean_neu": idx.clean_neu,
        "clean_aff": idx.clean_aff,
        "ablate_subspace": idx.ablate,
        "topic_clean": idx.topic_clean,
    }
    for name, d in (("inject", idx.inject), ("rand", idx.rand), ("perp", idx.perp),
                    ("topic_inject", idx.topic_inject)):  # fmt: skip
        for key, arr in d.items():
            arrays[f"{name}{key}"] = arr
    for name, arr in arrays.items():
        if (arr == -1).any():
            raise ValueError(
                f"{name}: 記録が欠けているテスト刺激があります（{int((arr == -1).sum())} 件）"
            )
    return idx


# ---------------------------------------------------------------------------
# スコア変換と Gate 指標（純関数）
# ---------------------------------------------------------------------------
def va_value_matrix() -> np.ndarray:
    """81 VA 候補の (valence, arousal) 値行列。主解析と同じ build_va_candidates の順序。"""
    return candidate_value_matrix(build_va_candidates(), ("valence", "arousal"))


def _mean_control_effect(
    e_va: np.ndarray,
    clean: np.ndarray,
    col: int,
    controls: dict[tuple[str, int], np.ndarray],
    axis: str,
) -> np.ndarray:
    """軸 axis の対照 K 本の |E - clean| の平均（k の昇順。run_real_state_induction と同じ）。"""
    ks = sorted(k for a, k in controls if a == axis)
    return np.mean([np.abs(e_va[controls[(axis, k)]][:, col] - clean) for k in ks], axis=0)


def sample_metrics(
    e_va: np.ndarray,
    p_topic: np.ndarray,
    idx: TestIndex,
    alpha_grid: list[float],
    ref_alpha: float,
    min_natural_shift: dict[str, float],
) -> dict[str, Any]:
    """保存値から組み直したサンプル単位の Gate 量。定義は run_real_state_induction と同じ。

    e_va: (VA 記録数, 2) の期待値（V, A）。p_topic: (Topic 記録数, 候補数) の確率。
    min_natural_shift: 軸ごとの自然変位フィルタ（減衰率に入れる行の条件 natural > この値）。
    """
    ref_hits = [i for i, a in enumerate(alpha_grid) if np.isclose(a, ref_alpha)]
    if len(ref_hits) != 1:
        raise ValueError(f"specificity 基準 alpha={ref_alpha} が格子 {alpha_grid} にありません")
    ref_i = ref_hits[0]
    neu, aff, abl = e_va[idx.clean_neu], e_va[idx.clean_aff], e_va[idx.ablate]
    out: dict[str, Any] = {}
    for col, ax in enumerate(AXES):
        shifts = np.stack(
            [e_va[idx.inject[(ax, a)]][:, col] - neu[:, col] for a in range(len(alpha_grid))],
            axis=1,
        )
        out[f"slope_{ax}"] = np.array(
            [estimate_interventional_slope(alpha_grid, shifts[i]) for i in range(len(shifts))]
        )
        eff_aff = np.abs(shifts[:, ref_i])
        rand = _mean_control_effect(e_va, neu[:, col], col, idx.rand, ax)
        perp = _mean_control_effect(e_va, neu[:, col], col, idx.perp, ax)
        out[f"spec_{ax}"] = eff_aff - np.maximum(rand, perp)
        natural = np.abs(aff[:, col] - neu[:, col])
        residual = np.abs(abl[:, col] - neu[:, col])
        keep = natural > float(min_natural_shift[ax])
        out[f"att_{ax}"] = ((natural - residual)[keep]) / natural[keep]
        out[f"natural_{ax}"] = natural
        out[f"eff_ref_{ax}"] = eff_aff
        tvd = 0.5 * np.sum(
            np.abs(p_topic[idx.topic_inject[ax]] - p_topic[idx.topic_clean]), axis=-1
        )
        out[f"topic_{ax}"] = tvd
    return out


def _ci(values: np.ndarray) -> dict[str, float]:
    p, lo, hi = compute_bootstrap_ci(values)
    return {"point": p, "ci_lower": lo, "ci_upper": hi}


def _ci_att(values: np.ndarray) -> dict[str, float]:
    """減衰率の CI。run_real_state_induction と同じ場合分け（2 件以上 / 1 件 / 0 件）。"""
    if len(values) >= 2:
        return _ci(values)
    if len(values) == 1:
        v = float(values[0])
        return {"point": v, "ci_lower": v, "ci_upper": v}
    return {"point": np.nan, "ci_lower": np.nan, "ci_upper": np.nan}


def gate_results_from_samples(s: dict[str, Any]) -> dict[str, Any]:
    """サンプル単位の量から evaluate_go_no_go_gate が読む形の results を作る。"""
    res: dict[str, Any] = {}
    for ax in AXES:
        res[f"slope_{ax}_ci"] = _ci(s[f"slope_{ax}"])
        res[f"specificity_{ax}_ci"] = _ci(s[f"spec_{ax}"])
        res[f"attenuation_ratio_{ax}_ci"] = _ci_att(s[f"att_{ax}"])
        res[f"topic_tvd_{ax}_ci"] = _ci(s[f"topic_{ax}"])
    return res


def probs_for_variant(
    inputs: dict[str, Any], variant: ScoreVariant
) -> tuple[np.ndarray, np.ndarray]:
    """VA 空間と Topic 空間の候補確率。変換はそれぞれの空間の n_candidate_tokens で行う。"""
    p_va = variant_probs(
        inputs["va"]["sum_log_likelihood"], inputs["va"]["n_candidate_tokens"], variant
    )
    p_tp = variant_probs(
        inputs["topic"]["sum_log_likelihood"], inputs["topic"]["n_candidate_tokens"], variant
    )
    return p_va, p_tp


def build_variants(g1_cfg: dict[str, Any], va_ntok: np.ndarray) -> list[ScoreVariant]:
    """config の変換 ＋ mode_mean ＋（VA 候補長が一定なら）T=m の等価確認用変換。"""
    variants = variants_from_config(g1_cfg["scoring"])
    names = {v.name for v in variants}
    if REFERENCE_VARIANT not in names:
        raise ValueError(f"{REFERENCE_VARIANT} が scoring.variants にありません")
    extra = [ScoreVariant(name="mode_mean", base="mean", mode=True, role="sensitivity")]
    lens = np.unique(va_ntok)
    if lens.size == 1:
        t = float(lens[0])
        eq_name = f"sum_softmax_T{t:g}"
        if eq_name not in names:
            extra.append(
                ScoreVariant(
                    name=eq_name, base="sum", temperature=t, role="primary_equivalent_check"
                )
            )
    out = variants + [v for v in extra if v.name not in names]
    dup = sorted({v.name for v in out if [x.name for x in out].count(v.name) > 1})
    if dup:
        raise ValueError(f"スコア変換の名前が重複しています: {dup}")
    return out


def flatten_checklist(variant: str, role: str, gate: dict[str, Any]) -> dict[str, Any]:
    row = {"variant": variant, "role": role}
    row.update({k: gate[k] for k in DECISION_KEYS})
    return row


def quantity_rows(
    variant: str, role: str, res: dict[str, Any], gate: dict[str, Any], criteria: dict[str, Any]
) -> list[dict[str, Any]]:
    rows = []
    for key, (edge, ckey, pass_key) in QUANTITY_CRITERIA.items():
        c = res[key]
        rows.append(
            {
                "variant": variant,
                "role": role,
                "quantity": key,
                "point": float(c["point"]),
                "ci_lower": float(c["ci_lower"]),
                "ci_upper": float(c["ci_upper"]),
                "criterion_edge": edge,
                "threshold_absolute": float(criteria[ckey]),
                "pass_absolute": bool(gate[pass_key]),
            }
        )
    return rows


def recalibration_rows(
    variant: str,
    role: str,
    scale: dict[str, float],
    res: dict[str, Any],
    n_att: dict[str, int],
    criteria: dict[str, Any],
    min_natural_shift: float,
) -> list[dict[str, Any]]:
    """再較正した閾値での合否（記述的）。scale は軸ごとの自然変位比（variant / mean_softmax）。"""
    rows = []
    for ax in AXES:
        s = scale[ax]
        thr_slope = float(criteria["min_sufficiency_slope"]) * s
        thr_spec = float(criteria["min_specificity_diff"]) * s
        slope_lo = res[f"slope_{ax}_ci"]["ci_lower"]
        spec_lo = res[f"specificity_{ax}_ci"]["ci_lower"]
        att_lo = res[f"attenuation_ratio_{ax}_ci"]["ci_lower"]
        rows.append(
            {
                "variant": variant,
                "role": role,
                "axis": ax,
                "scale_factor_natural_shift_ratio": s,
                "slope_ci_lower": slope_lo,
                "slope_threshold_recal": thr_slope,
                "slope_pass_recal": bool(np.isfinite(thr_slope) and slope_lo > thr_slope),
                "specificity_ci_lower": spec_lo,
                "specificity_threshold_recal": thr_spec,
                "specificity_pass_recal": bool(np.isfinite(thr_spec) and spec_lo > thr_spec),
                "necessity_ci_lower": att_lo,
                "necessity_threshold_unscaled": float(criteria["min_necessity_attenuation"]),
                "necessity_natural_shift_filter_recal": float(min_natural_shift * s),
                "necessity_n_samples": int(n_att[ax]),
                "necessity_pass_recal": bool(
                    np.isfinite(att_lo) and att_lo > float(criteria["min_necessity_attenuation"])
                ),
                "topic_tvd_recalibrated": False,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# 検証
# ---------------------------------------------------------------------------
def _chk(name: str, value: float, tol: float | None, passed: bool, note: str = "") -> dict:
    return {
        "check": name,
        "value": float(value),
        "tolerance": tol,
        "passed": bool(passed),
        "informational": False,
        "note": note,
    }


def _info(name: str, value: float, note: str) -> dict:
    d = _chk(name, value, None, True, note)
    d["informational"] = True
    return d


def input_integrity_checks(
    inputs: dict[str, Any],
    gcfg: dict[str, Any],
    criteria: dict[str, Any],
    alpha_grid: list[float],
    n_controls: int,
    dry: bool,
) -> list[dict]:
    """G1-b run の記録の構造・設定・環境記録の確認（不合格は合格扱いにしない）。

    - VA 2182・Topic 174 などの構造（設定の固定値と式の両方）
    - Gate 閾値が V3 設定と同じであること（結果に合わせて変えていない）
    - 本番 run は、rescore 側の構造チェックの合格・実行環境・実際の dtype・コードの SHA-256 の記録
    """
    out: list[dict] = []
    info = inputs["info"]
    rows = v3_gate_structure_checks(
        inputs["tags"],
        inputs["va"]["sum_log_likelihood"].shape,
        inputs["topic"]["sum_log_likelihood"].shape,
        gcfg["expected_records"],
        n_alpha=len(alpha_grid),
        n_controls=n_controls,
        n_topic_candidates=len(TOPIC_OPTIONS),
    )
    for r in rows:
        out.append(
            _chk(
                f"structure/{r['check']}", 0.0, 0.0, r["passed"], f"{r['value']} vs {r['expected']}"
            )
        )
    same = info.get("gate_criteria") == criteria
    out.append(
        _chk("gate_criteria_equal_v3_config", 0.0 if same else 1.0, 0.0, same,
             "model_info の gate_criteria と V3 設定が同じ（閾値を結果に合わせて変えていない）")
    )  # fmt: skip
    if not dry:
        sc = info.get("structure_check") or {}
        out.append(
            _chk("rescore_structure_check_passed", 0.0 if sc.get("passed") else 1.0, 0.0,
                 bool(sc.get("passed")), f"failed={sc.get('failed')}")
        )  # fmt: skip
        env = info.get("runtime_environment") or {}
        have_env = bool(env.get("host") and env.get("torch") and env.get("torch_device_name"))
        out.append(_chk("runtime_environment_recorded", 0.0 if have_env else 1.0, 0.0, have_env))
        dtype_ok = info.get("actual_dtype") == "torch.bfloat16"
        out.append(
            _chk("actual_dtype_is_bfloat16", 0.0 if dtype_ok else 1.0, 0.0, dtype_ok,
                 f"actual_dtype={info.get('actual_dtype')}")
        )  # fmt: skip
        code = info.get("code_sha256") or {}
        have_code = bool(code) and all(len(v) == 64 for v in code.values())
        out.append(_chk("code_sha256_recorded", float(len(code)), None, have_code))
    return out


def compare_to_rq1(
    res: dict[str, Any], gate: dict[str, Any], payload: dict[str, Any], tag: str
) -> tuple[list[dict], pd.DataFrame]:
    """mean_softmax で組み直した結果と、保存済み rq1_results.json の結果を比べる。"""
    prim = payload.get("results", {})
    prim_gate = payload.get("gate_decision", {})
    checks, rows = [], []
    for key in GATE_RESULT_KEYS:
        for f in ("point", "ci_lower", "ci_upper"):
            a = float(res[key][f])
            b = float(prim.get(key, {}).get(f, np.nan))
            d = (
                abs(a - b)
                if np.isfinite(a) and np.isfinite(b)
                else (0.0 if a == b or (np.isnan(a) and np.isnan(b)) else np.inf)
            )
            rows.append(
                {"quantity": key, "field": f, "reconstructed": a, "stored": b, "abs_diff": d}
            )
    df = pd.DataFrame(rows)
    mx = float(df["abs_diff"].max())
    checks.append(
        _chk(f"{tag}/gate_quantities_max_abs_diff", mx, TOL_RECONSTRUCT, mx < TOL_RECONSTRUCT)
    )
    for k in ("decision_valence", "decision_arousal", "decision"):
        same = gate[k] == prim_gate.get(k)
        checks.append(
            _chk(
                f"{tag}/{k}_equal",
                0.0 if same else 1.0,
                0.0,
                same,
                f"{gate[k]} vs {prim_gate.get(k)}",
            )
        )
    pass_keys = [k for k in DECISION_KEYS if k.endswith("_pass")]
    bad = [k for k in pass_keys if gate[k] != prim_gate.get(k)]
    checks.append(
        _chk(f"{tag}/criteria_pass_flags_equal", float(len(bad)), 0.0, not bad, ",".join(bad))
    )
    return checks, df


def va_length_equivalence(inputs: dict[str, Any], variants: list[ScoreVariant]) -> list[dict]:
    """VA 候補の長さが一定なら、mode = mode_mean、T=m の sum softmax = mean softmax。"""
    checks = []
    ntok = inputs["va"]["n_candidate_tokens"]
    const = np.unique(ntok).size == 1
    checks.append(
        _info(
            "va_candidate_length_is_constant",
            float(const),
            f"長さの種類={np.unique(ntok).tolist()}",
        )
    )
    if not const:
        return checks
    by = {v.name: v for v in variants}
    s, n = inputs["va"]["sum_log_likelihood"], ntok
    m = float(np.unique(ntok)[0])
    p_ref = variant_probs(s, n, by[REFERENCE_VARIANT])
    eq = by.get(f"sum_softmax_T{m:g}")
    if eq is not None:
        d = float(np.max(np.abs(variant_probs(s, n, eq) - p_ref)))
        checks.append(_chk("va_sum_softmax_T_m_equals_mean_softmax", d, TOL_PROB, d < TOL_PROB))
    if "mode" in by and "mode_mean" in by:
        same = bool(
            np.array_equal(variant_probs(s, n, by["mode"]), variant_probs(s, n, by["mode_mean"]))
        )
        checks.append(_chk("va_mode_equals_mode_mean", 0.0 if same else 1.0, 0.0, same))
    return checks


def topic_length_report(inputs: dict[str, Any]) -> list[dict]:
    """Topic 候補の長さの違いが変換にどう効くか（参考値。判定には使わない）。"""
    s, n = inputs["topic"]["sum_log_likelihood"], inputs["topic"]["n_candidate_tokens"]
    lens = np.unique(n)
    mean_mode = np.argmax(base_scores(s, n, "mean"), axis=-1)
    sum_mode = np.argmax(base_scores(s, n, "sum"), axis=-1)
    return [
        _info("topic_candidate_length_distinct_values", float(lens.size), f"長さ={lens.tolist()}"),
        _info(
            "topic_argmax_sum_differs_from_argmax_mean_rate",
            float(np.mean(mean_mode != sum_mode)),
            "Topic の mode（summed）と mode_mean（token 平均）が違う記録の割合。長さが同じなら 0",
        ),
    ]


# ---------------------------------------------------------------------------
# 実行
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="G1-b 後処理: V3 Gate の代替スコア再計算（CPU のみ）")
    p.add_argument("--config", default=DEFAULT_G1_CONFIG, help="スコア変換・Gate 設定（G1 設定）")
    p.add_argument("--g1b-run", required=True, help="G1-b 本番 run のディレクトリ（読むだけ）")
    p.add_argument("--family", default=None, help="既定は config の v3_gate.family")
    p.add_argument("--run-id", default=None)
    p.add_argument("--output-root", default=None, help="既定は config の output_root")
    p.add_argument(
        "--allow-dry-run",
        action="store_true",
        help="dry_run の合成記録も処理する（パイプラインの確認用。数値は解釈しない）",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, cfg_hash = load_config(args.config)
    gcfg = cfg["v3_gate"]
    family = (args.family or gcfg["family"]).lower()
    if family not in ALLOWED_FAMILIES:
        raise ValueError(f"今回の承認範囲は {ALLOWED_FAMILIES} のみ: {family}")
    v3_cfg_path = resolve(gcfg["v3_config"])
    v3_cfg = yaml.safe_load(v3_cfg_path.read_text(encoding="utf-8"))
    criteria = v3_cfg["gate_criteria"]
    iv = v3_cfg["interventions"]
    alpha_grid = [float(a) for a in iv["alpha_grid"]]
    ref_alpha = float(iv.get("specificity_reference_alpha", 1.0))
    n_controls = max(1, int(iv.get("num_random_controls", 5)))
    min_nat = float(gcfg["attenuation_min_natural_shift"])
    if (
        int(criteria.get("bootstrap_n", 1000)) != 1000
        or float(criteria.get("ci_level", 0.95)) != 0.95
    ):
        raise ValueError("compute_bootstrap_ci の既定（1000 回・95%）と gate_criteria が違います")

    run_dir = resolve(args.g1b_run)
    inputs = load_g1b_inputs(run_dir, family)
    info = inputs["info"]
    dry = bool(info.get("dry_run", False))
    if dry and not args.allow_dry_run:
        raise ValueError("dry_run の合成記録です。確認用に処理するなら --allow-dry-run を付ける")
    if [float(a) for a in info["alpha_grid"]] != alpha_grid:
        raise ValueError("model_info の alpha_grid が V3 設定と違います")
    if (
        int(info["num_random_controls"]) != n_controls
        or float(info["specificity_reference_alpha"]) != ref_alpha
    ):
        raise ValueError("model_info の対照本数・基準 alpha が V3 設定と違います")

    idx = build_test_index(inputs["tags"], alpha_grid, n_controls)
    variants = build_variants(cfg, inputs["va"]["n_candidate_tokens"])
    values = va_value_matrix()

    from v3.primary.run_rq1_state_induction import evaluate_go_no_go_gate  # noqa: E402

    output_root = args.output_root or cfg["output_root"]
    with ReanalysisRun.start(
        cfg["analysis"], args.config, cfg_hash, output_root, run_id=args.run_id
    ) as run:
        run.notes.append("kind=g1b_postprocess_v3_gate（CPU のみ。モデル重み・GPU は使わない）")
        run.notes.append(
            "事後的な感度分析。主解析の Gate 判定を置き換えない。"
            "方向 d_V・d_A 等は主解析（mean-softmax）で作ったものに固定"
        )
        if dry:
            run.notes.append("dry_run の合成記録を処理した。数値は解釈しない（構造確認のみ）")
        for name in ("records.csv", "raw_va.npz", "raw_topic.npz", "model_info.json"):
            run.register_input(inputs["base"] / name)
        run.register_input(v3_cfg_path)
        if inputs["rq1_path"] is not None:
            run.register_input(inputs["rq1_path"])
        primary_path = resolve(gcfg["primary_results"])
        if primary_path.is_file():
            run.register_input(primary_path)

        checks: list[dict] = []
        decision_rows, quantity_all, effect_rows, recal_rows = [], [], [], []
        results_by_variant: dict[str, dict] = {}
        gate_by_variant: dict[str, dict] = {}
        natural_ref: dict[str, float] = {}
        # mean_softmax を先に計算して自然変位の基準を作る
        ordered = sorted(variants, key=lambda v: v.name != REFERENCE_VARIANT)
        for v in ordered:
            p_va, p_tp = probs_for_variant(inputs, v)
            bad = max(
                float(np.max(np.abs(p_va.sum(axis=-1) - 1.0))),
                float(np.max(np.abs(p_tp.sum(axis=-1) - 1.0))),
            )
            checks.append(_chk(f"{v.name}/probabilities_sum_to_one", bad, TOL_PROB, bad < TOL_PROB))
            e_va = p_va @ values
            s = sample_metrics(e_va, p_tp, idx, alpha_grid, ref_alpha, {"v": min_nat, "a": min_nat})
            res = gate_results_from_samples(s)
            gate = evaluate_go_no_go_gate(res, criteria)
            results_by_variant[v.name], gate_by_variant[v.name] = res, gate
            if v.name == REFERENCE_VARIANT:
                natural_ref = {ax: float(np.mean(s[f"natural_{ax}"])) for ax in AXES}
            scale = {
                ax: (float(np.mean(s[f"natural_{ax}"])) / natural_ref[ax]
                     if natural_ref.get(ax, 0.0) > 0 else float("nan"))
                for ax in AXES
            }  # fmt: skip
            decision_rows.append(flatten_checklist(v.name, v.role, gate))
            quantity_all += quantity_rows(v.name, v.role, res, gate, criteria)
            fd_va = flatness_diagnostics(p_va[idx.clean_neu])
            fd_tp = flatness_diagnostics(p_tp[idx.topic_clean])
            effect_rows.append(
                {
                    "variant": v.name,
                    "role": v.role,
                    "base": v.base,
                    "temperature": v.temperature if not v.mode else np.nan,
                    "mode": v.mode,
                    "natural_shift_mean_v": float(np.mean(s["natural_v"])),
                    "natural_shift_mean_a": float(np.mean(s["natural_a"])),
                    "inject_ref_shift_mean_v": float(np.mean(s["eff_ref_v"])),
                    "inject_ref_shift_mean_a": float(np.mean(s["eff_ref_a"])),
                    "n_attenuation_samples_v": int(len(s["att_v"])),
                    "n_attenuation_samples_a": int(len(s["att_a"])),
                    "va_clean_neu_mean_max_prob": fd_va["mean_max_prob"],
                    "va_clean_neu_mean_normalized_entropy": fd_va["mean_normalized_entropy"],
                    "topic_clean_mean_max_prob": fd_tp["mean_max_prob"],
                    "topic_clean_mean_normalized_entropy": fd_tp["mean_normalized_entropy"],
                }
            )
            # 閾値の再較正（記述的）。自然変位フィルタも比例させて減衰率を組み直す
            min_nat_recal = {
                ax: (min_nat * scale[ax]) if np.isfinite(scale[ax]) else np.inf for ax in AXES
            }
            s_recal = sample_metrics(e_va, p_tp, idx, alpha_grid, ref_alpha, min_nat_recal)
            res_recal = gate_results_from_samples(s_recal)
            recal_rows += recalibration_rows(
                v.name,
                v.role,
                scale,
                res_recal,
                {ax: len(s_recal[f"att_{ax}"]) for ax in AXES},
                criteria,
                min_nat,
            )

        ref_gate = gate_by_variant[REFERENCE_VARIANT]
        for row in decision_rows:
            row["decision_matches_mean_softmax"] = bool(row["decision"] == ref_gate["decision"])
            row["all_criteria_flags_match_mean_softmax"] = bool(
                all(row[k] == ref_gate[k] for k in DECISION_KEYS)
            )

        # --- 検証 ---------------------------------------------------------
        checks += va_length_equivalence(inputs, variants)
        checks += topic_length_report(inputs)
        n_rows = len(idx.row_ids)
        checks.append(_chk("test_rows_complete_all_conditions", float(n_rows), None, n_rows > 0))
        checks += input_integrity_checks(inputs, gcfg, criteria, alpha_grid, n_controls, dry=dry)
        reproducibility_verified = False
        repro_df = None
        if inputs["rq1_path"] is not None:
            payload = json.loads(inputs["rq1_path"].read_text(encoding="utf-8"))
            c, repro_df = compare_to_rq1(
                results_by_variant[REFERENCE_VARIANT],
                ref_gate,
                payload,
                "mean_softmax_vs_same_run_rq1_results",
            )
            checks += c
            reproducibility_verified = all(x["passed"] for x in c)
        else:
            checks.append(
                _info(
                    "mean_softmax_vs_same_run_rq1_results",
                    float("nan"),
                    "rq1_results.json が無い（dry-run）ため再構成の一致は検証していない",
                )
            )
        primary_cmp = None
        if primary_path.is_file() and inputs["rq1_path"] is not None:
            prim_payload = json.loads(primary_path.read_text(encoding="utf-8"))
            _, primary_cmp = compare_to_rq1(
                results_by_variant[REFERENCE_VARIANT], ref_gate, prim_payload, "x"
            )
            same_dec = ref_gate["decision"] == prim_payload.get("gate_decision", {}).get("decision")
            checks.append(
                _info(
                    "mean_softmax_decision_equals_primary_v3_rq1_results",
                    float(same_dec),
                    "主解析 run（別 GPU・別時刻）との比較。数値は GPU・環境で動くので参考値",
                )
            )

        ver = pd.DataFrame(checks)
        hard = ver[~ver["informational"]]
        all_passed = bool(hard["passed"].all())
        primary_repro: dict[str, Any] = {"status": "not_available"}
        if primary_path.is_file() and inputs["rq1_path"] is not None:
            prim_dec = json.loads(primary_path.read_text(encoding="utf-8")).get("gate_decision", {})
            same_dec = ref_gate["decision"] == prim_dec.get("decision")
            primary_repro = {
                "status": "reproduced" if same_dec else "non_reproduction",
                "decision_primary": prim_dec.get("decision"),
                "decision_rerun_mean_softmax": ref_gate["decision"],
                "note": "判定が違っても閾値は変えず、そのまま報告する（隠さない）",
            }
            if not same_dec:
                run.notes.append(
                    "非再現: mean_softmax の判定が主解析と異なる"
                    f"（主解析={prim_dec.get('decision')}、今回={ref_gate['decision']}）。"
                    "閾値は変えず結果をそのまま保存した"
                )
        if not all_passed:
            run.notes.append(
                f"検証不合格: {hard.loc[~hard['passed'], 'check'].tolist()}。結果は保存したが"
                "合格扱いにしない"
            )

        dec = pd.DataFrame(decision_rows)
        run.write_csv("gate_decisions.csv", dec)
        run.write_csv("gate_quantities.csv", pd.DataFrame(quantity_all))
        run.write_csv("variant_effects.csv", pd.DataFrame(effect_rows))
        run.write_csv("recalibration_descriptive.csv", pd.DataFrame(recal_rows))
        if repro_df is not None:
            run.write_csv("reconstruction_vs_rq1_results.csv", repro_df)
        run.write_csv("verification.csv", ver)
        summary = {
            "kind": "g1b_postprocess_v3_gate",
            "family": family,
            "dry_run_input": dry,
            "n_test_rows": n_rows,
            "all_checks_passed": all_passed,
            "failed_checks": hard.loc[~hard["passed"], "check"].tolist(),
            "reproducibility_verified_against_same_run_rq1_results": reproducibility_verified,
            "primary_reproduction": primary_repro,
            "status": "事後的な感度分析（主解析の Gate 判定を置き換えない）",
            "fixed_constraints": {
                "directions": "d_V・d_A は主解析（mean-softmax の Reader 予測を目標とした "
                "ridge）で推定済み。後処理では推定し直さない",
                "other_fixed": [
                    "h_std",
                    "mu_neu",
                    "train/test 分割",
                    "対照方向",
                    "介入位置・強度・層",
                ],
                "consequence": "スコア方式を変えたときに方向を推定し直した場合の結果は分からない",
            },
            "thresholds": {
                "absolute_gate_criteria": criteria,
                "attenuation_min_natural_shift": min_nat,
                "note": "gate_decisions.csv / gate_quantities.csv は絶対閾値を全スコア方式で維持。"
                "recalibration_descriptive.csv は別の記述的な表で、Gate 判定としては出さない",
            },
            "variants": [
                {
                    "name": v.name,
                    "role": v.role,
                    "base": v.base,
                    "temperature": None if v.mode else v.temperature,
                    "mode": v.mode,
                }
                for v in variants
            ],  # fmt: skip
            "decisions": {
                r["variant"]: {
                    "decision": r["decision"],
                    "matches_mean_softmax": r["decision_matches_mean_softmax"],
                }
                for r in decision_rows
            },  # fmt: skip
            "not_verified": [
                "実データでの再現性（dry-run の合成記録では証明できない。GPU 本番 run の "
                "rq1_results.json との一致で初めて検証される）",
                "方向を各スコア方式で推定し直した場合の結果",
                "Topic の長さ違いの扱いが他の Topic 候補集合・他モデルでも同じ結論になるか",
            ],
        }
        if primary_cmp is not None:
            summary["max_abs_diff_vs_primary_v3_rq1_results"] = float(primary_cmp["abs_diff"].max())
        run.write_json("summary.json", summary)
        manifest = run.finish(
            status="completed" if all_passed else "verification_failed",
            error=None
            if all_passed
            else f"検証不合格: {hard.loc[~hard['passed'], 'check'].tolist()}",
        )

    print(f"[G1-b post] 出力: {run.out_dir}")
    print(f"[G1-b post] manifest: {manifest}")
    print(
        ver[~ver["passed"]].to_string(index=False) if not all_passed else "[G1-b post] 全検証: 合格"
    )
    if not all_passed:
        return 1
    if primary_repro["status"] == "non_reproduction":
        print(
            "[G1-b post] 非再現: mean_softmax の判定が主解析と異なる "
            f"(主解析={primary_repro['decision_primary']}, "
            f"今回={primary_repro['decision_rerun_mean_softmax']})。閾値は変えず報告すること"
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
