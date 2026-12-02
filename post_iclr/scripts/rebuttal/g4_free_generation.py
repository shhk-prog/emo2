"""G4(自由生成と固定候補の比較): greedy の自由生成の JSON を、固定候補の期待値と比べる。

仕様(承認済み。実装と GPU 実行は個別承認): ``aidlc/spaces/default/intents/261113-rebuttal-g2-g5/
construction/u3-g4-free-generation/functional-design/{functional-spec,rules}.md``(BR1.1〜BR8.2)、
契約 C8。

- 対象は Qwen2.5-1.5B-Instruct の Self 課題、192 ペアの Neutral と Clinical の 384 入力、介入なし。
- 生成は greedy、max_new_tokens=50、1 入力ずつ、1 入力 1 回、再試行なし。raw_text は加工しない。
- 抽出は strict_v1(最初の完全な JSON オブジェクト、valence と arousal が必須、1〜9 の整数のみ)。
- パース失敗は除外しない。全件数を分母にした失敗率、成功例、欠測の感度分析、
  保守的評価を必ず併記する。
- 数値の成功閾値は置かない。確認的な判定をしない。科学的判定は inconclusive、GO / NO_GO や
  「一致した」の宣言を持たない。Holm は適用しない。
- 未確定の値(代入シナリオ、argmax の同点規則、対応規則、承認済みの抽出規則のハッシュ)が null の間は
  dry-run と本番を拒否する。実行は本人が srun の中で行う。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from scipy.stats import pearsonr, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))

import u0_config as cfgmod  # noqa: E402
import u0_gates as gates  # noqa: E402
import u0_model as um  # noqa: E402
import u0_protection as prot  # noqa: E402
import u0_records as rec  # noqa: E402
import u0_runs as runs  # noqa: E402
import u0_stats as st  # noqa: E402
from u0_synthetic import SyntheticEngine, synthetic_frame  # noqa: E402,F401

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AXES = ("V", "A")
SCRIPT = "scripts/rebuttal/g4_free_generation.py"
EXIT_REFUSED = 3
FAILURE_REASONS = (
    "no_json",
    "invalid_json",
    "missing_key",
    "non_integer",
    "bool_value",
    "out_of_range",
)
IMPUTATION_RULES = ("min_value", "max_value", "midpoint", "fixed_mirror")
ARGMAX_DEFINITIONS = ("marginal", "joint")
ARGMAX_TIES = ("first", "last", "any_match")

INTERPRETATION_CONSTRAINTS = [
    "Qwen2.5-1.5B-Instruct、Self 課題、clean 条件のみの結果で、ほかのモデル・課題・介入条件には"
    "一般化しない。",
    "固定候補の期待値はほぼ平坦な分布の期待値で、条件間の差が小さい。自由生成は 1〜9 の整数で、"
    "粒度が大きく異なる。一致率や相関の大きさは、この粒度の違いに強く影響される。",
    "探索的な記述で、確認的な判定ではない。数値の基準に基づく「一致した / しなかった」"
    "の宣言はしない。",
    "パース失敗を除外せず、4 つの報告(失敗率、成功例、感度分析、保守的評価)を併記する。",
    "介入効果が自由生成にも現れるかは検証していない(一般化は主張しない)。",
    "固定候補の既存の保存結果は参考値で、比較には使わない(環境差のため)。",
    "argmax の同点は any_match(同点のどれかと一致すれば一致)で数える。同点の入力数は argmax_ties に"
    "記録した。同点があるとき、完全一致率・±1 一致率は、その分だけ(最大でも、記録した件数を全件数で"
    "割った値)緩い。",
    "代入シナリオ(worst_low、worst_high、midpoint、mirror_fixed)は、すべての結果を併記する。"
    "どれも主結果ではなく、都合のよいシナリオだけを選ばない。数学的な上下限ではない。",
]
REQUIRED_CONSTRAINT_KEYWORDS = (
    "clean 条件のみ",
    "粒度",
    "確認的な判定ではない",
    "4 つの報告",
    "一般化",
)


# ====================================================================== 抽出(strict_v1)
def extract_strict_v1(raw_text: str) -> dict[str, Any]:
    """出力の最初の完全な JSON オブジェクトから valence と arousal を取り出す(再試行・修正なし)。

    失敗の理由: no_json(``{`` がない)、invalid_json(完全な JSON オブジェクトがない)、missing_key、
    bool_value、non_integer(小数、文字列などを含む)、out_of_range(1〜9 の外)。
    """
    decoder = json.JSONDecoder()
    obj: dict[str, Any] | None = None
    positions = [i for i, ch in enumerate(raw_text) if ch == "{"]
    if not positions:
        return _fail("no_json")
    for i in positions:
        try:
            value, _end = decoder.raw_decode(raw_text[i:])
        except ValueError:
            continue
        if isinstance(value, dict):
            obj = value
            break
    if obj is None:
        return _fail("invalid_json")
    if "valence" not in obj or "arousal" not in obj:
        return _fail("missing_key")
    parsed: dict[str, int] = {}
    for key in ("valence", "arousal"):
        v = obj[key]
        if isinstance(v, bool):
            return _fail("bool_value")
        if not isinstance(v, int):
            return _fail("non_integer")
        if not 1 <= v <= 9:
            return _fail("out_of_range")
        parsed[key] = v
    return {
        "parse_status": "success",
        "failure_reason": None,
        "parsed_V": parsed["valence"],
        "parsed_A": parsed["arousal"],
    }


def _fail(reason: str) -> dict[str, Any]:
    return {"parse_status": "failure", "failure_reason": reason, "parsed_V": None, "parsed_A": None}


def extraction_spec_sha256(spec: dict[str, Any]) -> str:
    """抽出規則(識別子、規則の文面、再試行なし、評価方法)の SHA-256。生成の前に固定する(BR3.2)。"""
    text = json.dumps(spec["extraction"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_extraction_spec(cfg: dict[str, Any], run_kind: str) -> str:
    """承認済みのハッシュと実行時の規則が一致しなければ拒否する。cpu_test は照合しない。"""
    actual = extraction_spec_sha256(cfg["spec"])
    approved = cfg["upstream"].get("extraction_spec_sha256_approved")
    if run_kind != "cpu_test" and not cfgmod.is_pending(approved) and approved != actual:
        raise gates.GateError(
            "extraction_spec_mismatch",
            "抽出規則が承認済みのハッシュと一致しない(実行を拒否。変更は仕様の変更として再承認)",
            {"approved": approved, "actual": actual},
        )
    return actual


# ====================================================================== 固定候補
def _grid() -> tuple[np.ndarray, np.ndarray]:
    gv, ga = np.meshgrid(np.arange(1, 10), np.arange(1, 10), indexing="ij")
    return gv.ravel(), ga.ravel()  # 候補の並び(v が外側、a が内側)


def fixed_candidate_summary(log_lik: np.ndarray) -> dict[str, Any]:
    """81 候補の平均対数尤度の softmax(T = 1)から、期待値と argmax(同点は全部)を作る。"""
    ll = np.asarray(log_lik, dtype=np.float64)
    p = np.exp(ll - ll.max())
    p /= p.sum()
    gv, ga = _grid()
    pmax = p.max()
    tied = np.flatnonzero(np.isclose(p, pmax, rtol=0.0, atol=1e-12))
    marg = {
        ax: np.array([p[g == k].sum() for k in range(1, 10)]) for ax, g in (("V", gv), ("A", ga))
    }
    out = {
        "E_V": float((p * gv).sum()),
        "E_A": float((p * ga).sum()),
        "joint_argmax": {
            "V": sorted({int(gv[i]) for i in tied}),
            "A": sorted({int(ga[i]) for i in tied}),
        },
    }
    for ax in AXES:
        m = marg[ax]
        tied_vals = np.flatnonzero(np.isclose(m, m.max(), rtol=0.0, atol=1e-12)) + 1
        out[f"marginal_argmax_{ax}"] = [int(v) for v in tied_vals]
    return out


def argmax_targets(summary: dict[str, Any], axis: str, rule: dict[str, str]) -> list[int]:
    """argmax の定義(marginal か joint)と同点規則(first、last、any_match)に従う、一致の対象の値。"""
    if rule["definition"] not in ARGMAX_DEFINITIONS or rule["ties"] not in ARGMAX_TIES:
        raise ValueError(f"argmax の規則が不正: {rule}")
    vals = (
        summary[f"marginal_argmax_{axis}"]
        if rule["definition"] == "marginal"
        else summary["joint_argmax"][axis]
    )
    vals = sorted(vals)
    if rule["ties"] == "first":
        return [vals[0]]
    if rule["ties"] == "last":
        return [vals[-1]]
    return vals


def argmax_tie_report(
    gen: pd.DataFrame, fixed: pd.DataFrame, rule: dict[str, str]
) -> dict[str, Any]:
    """argmax の同点の発生数と、any_match が一致率を緩くする最大の件数(軸別、条件別)。

    同点: 固定候補の分布の最大値が複数の値で(1e-12 以内で)等しい入力。``any_match`` は、生成の値が
    同点のどれかと一致すれば一致とする。``first``(同点のうち最小の値だけを対象)との差
    (``n_matches_gained_by_any_match``)が、同点による一致率の緩みの最大(完全一致)。
    """
    f = fixed.set_index(["pair_id", "condition"])
    g = gen.set_index(["pair_id", "condition"])
    out: dict[str, Any] = {"rule": dict(rule), "by_axis": {}}
    n_total = len(gen)
    for ax in AXES:
        n_marg = n_joint = n_used = gained = 0
        by_cond: dict[str, int] = {}
        for (pid, cond), row in f.iterrows():
            summ = json.loads(row["summary_json"])
            marg_tied = len(summ[f"marginal_argmax_{ax}"]) > 1
            joint_tied = len(summ["joint_argmax"][ax]) > 1
            used = len(argmax_targets(summ, ax, {**rule, "ties": "any_match"})) > 1
            n_marg += int(marg_tied)
            n_joint += int(joint_tied)
            n_used += int(used)
            by_cond[cond] = by_cond.get(cond, 0) + int(used)
            parsed = g.loc[(pid, cond), f"parsed_{ax}"]
            if used and not pd.isna(parsed):
                anym = argmax_targets(summ, ax, {**rule, "ties": "any_match"})
                first = argmax_targets(summ, ax, {**rule, "ties": "first"})
                gained += int(float(parsed) in anym and float(parsed) not in first)
        out["by_axis"][ax] = {
            "n_inputs": len(f),
            "n_tied_marginal": n_marg,
            "n_tied_joint": n_joint,
            "n_tied_under_rule": n_used,
            "n_tied_under_rule_by_condition": by_cond,
            "n_matches_gained_by_any_match": gained,
            "max_effect_on_exact_agreement_rate": gained / n_total if n_total else None,
        }
    out["note"] = (
        "同点の入力数と、any_match が first に比べて増やした一致の件数。同点が 0 なら、"
        "同点規則は結果に影響しない。一致率の解釈では、この件数を全件数で割った値までの緩みがある。"
    )
    return out


# ====================================================================== 指標
def _corr(x: np.ndarray, y: np.ndarray, kind: str) -> float | None:
    """相関。定義できない(3 件未満、どちらかが一定)ときは 0 にせず None(undefined)を返す。"""
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    fn = spearmanr if kind == "spearman" else pearsonr
    r = fn(x, y)[0]
    return None if not math.isfinite(r) else float(r)


def impute(gen: np.ndarray, fixed_e: np.ndarray, rule: str) -> np.ndarray:
    """代入シナリオ(事前固定): 失敗した生成の値を規則で置き換える。数学的な上下限ではない。"""
    if rule not in IMPUTATION_RULES:
        raise ValueError(f"代入シナリオの規則が不正: {rule}")
    out = gen.copy()
    miss = np.isnan(out)
    if rule == "min_value":
        out[miss] = 1.0
    elif rule == "max_value":
        out[miss] = 9.0
    elif rule == "midpoint":
        out[miss] = 5.0
    else:  # fixed_mirror: 固定候補の期待値の鏡像(10 − 丸めた期待値)
        out[miss] = 10.0 - np.clip(np.round(fixed_e[miss]), 1, 9)
    return out


def _stack(a_neu, a_clin):
    return np.concatenate([np.asarray(a_neu, float), np.asarray(a_clin, float)])


def metric_functions(axis: str, scenarios: list[dict[str, str]]) -> dict[str, Any]:
    """bootstrap_many に渡す統計量の一覧。キーは ``<指標>|<評価の集合>``。

    すべての関数は pair 単位に再標本された配列(gen_n、gen_c、e_n、e_c、ex_n、ex_c、w1_n、w1_c)を
    受け取る。nan は生成の失敗。
    """
    fns: dict[str, Any] = {}

    def spearman_parsed(gen_n, gen_c, e_n, e_c, **_):
        g, e = _stack(gen_n, gen_c), _stack(e_n, e_c)
        ok = ~np.isnan(g)
        return _corr(g[ok], e[ok], "spearman")

    fns["spearman|parsed_only"] = spearman_parsed
    for sc in scenarios:

        def spearman_imp(gen_n, gen_c, e_n, e_c, _rule=sc["rule"], **_):
            e = _stack(e_n, e_c)
            return _corr(impute(_stack(gen_n, gen_c), e, _rule), e, "spearman")

        fns[f"spearman|imputed:{sc['name']}"] = spearman_imp

    for name, kn, kc in (("exact", "ex_n", "ex_c"), ("within1", "w1_n", "w1_c")):

        def rate_parsed(_kn=kn, _kc=kc, **arrs):
            v = _stack(arrs[_kn], arrs[_kc])
            ok = ~np.isnan(v)
            return float(v[ok].mean()) if ok.any() else None

        def rate_lower(_kn=kn, _kc=kc, **arrs):  # 失敗をすべて不一致(= 保守的評価)
            v = _stack(arrs[_kn], arrs[_kc])
            return float(np.nansum(v) / len(v))

        def rate_upper(_kn=kn, _kc=kc, **arrs):  # 失敗をすべて一致
            v = _stack(arrs[_kn], arrs[_kc])
            return float((np.nansum(v) + np.isnan(v).sum()) / len(v))

        fns[f"{name}|parsed_only"] = rate_parsed
        fns[f"{name}|conservative"] = rate_lower
        fns[f"{name}|bound_upper"] = rate_upper

    def delta_arrays(gen_n, gen_c, e_n, e_c):
        return np.asarray(gen_c, float) - np.asarray(gen_n, float), np.asarray(e_c) - np.asarray(
            e_n
        )

    def dsign_parsed(gen_n, gen_c, e_n, e_c, **_):
        dg, df = delta_arrays(gen_n, gen_c, e_n, e_c)
        ok = ~np.isnan(dg)
        return float((np.sign(dg[ok]) == np.sign(df[ok])).mean()) if ok.any() else None

    def dsign_lower(gen_n, gen_c, e_n, e_c, **_):
        dg, df = delta_arrays(gen_n, gen_c, e_n, e_c)
        ok = ~np.isnan(dg)
        return float((np.sign(dg[ok]) == np.sign(df[ok])).sum() / len(dg))

    def dsign_upper(gen_n, gen_c, e_n, e_c, **_):
        dg, df = delta_arrays(gen_n, gen_c, e_n, e_c)
        ok = ~np.isnan(dg)
        return float(((np.sign(dg[ok]) == np.sign(df[ok])).sum() + (~ok).sum()) / len(dg))

    fns["delta_sign|parsed_only"] = dsign_parsed
    fns["delta_sign|conservative"] = dsign_lower
    fns["delta_sign|bound_upper"] = dsign_upper
    for kind in ("pearson", "spearman"):

        def dcorr_parsed(gen_n, gen_c, e_n, e_c, _k=kind, **_):
            dg, df = delta_arrays(gen_n, gen_c, e_n, e_c)
            ok = ~np.isnan(dg)
            return _corr(dg[ok], df[ok], _k)

        fns[f"delta_corr_{kind}|parsed_only"] = dcorr_parsed
        for sc in scenarios:

            def dcorr_imp(gen_n, gen_c, e_n, e_c, _k=kind, _rule=sc["rule"], **_):
                gn, gc = (
                    impute(np.asarray(gen_n, float), e_n, _rule),
                    impute(np.asarray(gen_c, float), e_c, _rule),
                )
                return _corr(gc - gn, np.asarray(e_c) - np.asarray(e_n), _k)

            fns[f"delta_corr_{kind}|imputed:{sc['name']}"] = dcorr_imp
    return fns


def build_axis_arrays(gen: pd.DataFrame, fixed: pd.DataFrame, axis: str, rule: dict[str, str]):
    """pair 単位の配列(pair_id のソート順)。

    一致の指標は入力ごとに先に計算する(再標本に依存しない)。
    """
    pids = sorted(set(gen["pair_id"]))
    g = gen.set_index(["pair_id", "condition"])
    f = fixed.set_index(["pair_id", "condition"])
    arrays: dict[str, list[float]] = {
        k: [] for k in ("gen_n", "gen_c", "e_n", "e_c", "ex_n", "ex_c", "w1_n", "w1_c")
    }
    for pid in pids:
        for cond, suffix in (("neutral", "n"), ("clinical", "c")):
            parsed = g.loc[(pid, cond), f"parsed_{axis}"]
            summ = json.loads(f.loc[(pid, cond), "summary_json"])
            targets = argmax_targets(summ, axis, rule)
            if pd.isna(parsed):
                gen_v, ex, w1 = np.nan, np.nan, np.nan
            else:
                gen_v = float(parsed)
                ex = float(gen_v in targets)
                w1 = float(any(abs(gen_v - t) <= 1 for t in targets))
            arrays[f"gen_{suffix}"].append(gen_v)
            arrays[f"e_{suffix}"].append(summ[f"E_{axis}"])
            arrays[f"ex_{suffix}"].append(ex)
            arrays[f"w1_{suffix}"].append(w1)
    return pids, {k: np.array(v) for k, v in arrays.items()}


def analyze(
    gen: pd.DataFrame, fixed: pd.DataFrame, spec: dict[str, Any], upstream: dict[str, Any]
) -> dict[str, Any]:
    """全件数を分母にした失敗率と、4 つの報告(失敗率、成功例、感度分析、保守的評価)を計算する。"""
    scenarios = list(upstream["imputation_scenarios"])
    rule = dict(upstream["argmax_tie_rule"])
    bs = spec["stats"]["bootstrap"]
    n_total = len(gen)
    n_parsed = int((gen["parse_status"] == "success").sum())
    by_reason = {r: int((gen["failure_reason"] == r).sum()) for r in FAILURE_REASONS}
    by_cond = {
        c: int(((gen["condition"] == c) & (gen["parse_status"] == "failure")).sum())
        for c in spec["data"]["conditions"]
    }
    wide = gen.pivot(index="pair_id", columns="condition", values="parse_status")
    n_pairs_with_failure = int(((wide == "failure").any(axis=1)).sum())
    parse_summary = {
        "n_total": n_total,
        "n_parsed": n_parsed,
        "failure_rate": (n_total - n_parsed) / n_total,
        "failure_by_reason": by_reason,
        "failure_by_condition": by_cond,
        "n_pairs_with_failure": n_pairs_with_failure,
        "evaluated_on_parsed": "parsed_only",
        "sensitivity_exclude": "bound/imputed",
        "sensitivity_worst_case": "conservative",
    }
    metrics: dict[str, Any] = {}
    idx = None
    for ax in AXES:
        pids, arrays = build_axis_arrays(gen, fixed, ax, rule)
        if idx is None:
            idx = st.make_bootstrap_indices(
                len(pids), bs["n_boot"], bs["seed"]
            )  # 全指標・全軸で共有
        res = st.bootstrap_many(
            metric_functions(ax, scenarios),
            arrays,
            indices=idx,
            n_boot=bs["n_boot"],
            seed=bs["seed"],
            level=bs["level"],
        )
        for key, r in res.items():
            if r["estimate"] is None:
                r["undefined_reason"] = "定義できない(3 件未満、または一定の入力)。0 には置換しない"
        metrics[ax] = res
    return {"parse_summary": parse_summary, "metrics": metrics, "n_pairs": len(wide)}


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


def build_comparison_table(result: dict[str, Any], *, run_id: str, model: str) -> pd.DataFrame:
    rows = []
    for ax, res in result["metrics"].items():
        for key, r in res.items():
            metric, eval_set = key.split("|")
            rows.append(
                {
                    "experiment_id": "g4",
                    "run_id": run_id,
                    "model": model,
                    "condition": f"free_generation_vs_fixed_candidate:{ax}:{metric}:{eval_set}",
                    "control_group": "fixed_candidate",
                    "is_control": False,
                    "data_split": "not_applicable",
                    "effect_size": r["estimate"],
                    "effect_unit": metric,
                    "ci_lower": r["ci_lower"],
                    "ci_upper": r["ci_upper"],
                    "ci_level": r["ci_level"],
                    "n": result["n_pairs"],
                    "comparison_family": "none",
                    "correction_method": "none",  # Holm は適用しない
                    "criterion_id": None,
                    "criterion_threshold": None,
                    "criterion_pass": None,
                }
            )
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def validate_constraints(summary: dict[str, Any]) -> None:
    text = "\n".join(summary.get("interpretation_constraints") or [])
    missing = [k for k in REQUIRED_CONSTRAINT_KEYWORDS if k not in text]
    if missing:
        raise rec.RecordError(f"解釈上の制約が欠けている: {missing}")


def validate_four_reports(summary: dict[str, Any]) -> None:
    """4 つの報告(失敗率、成功例、感度分析、保守的評価)が揃っていること(BR4.2)。"""
    ps = summary.get("parse_summary") or {}
    if "failure_rate" not in ps or ps.get("n_total") != summary.get("n_total_expected"):
        raise rec.RecordError(
            "全件数を分母にした失敗率がない、または n_total が全生成件数と一致しない"
        )
    keys = {k for res in summary["metrics"].values() for k in res}
    for need in ("parsed_only", "conservative", "bound_upper", "imputed:"):
        if not any(need in k for k in keys):
            raise rec.RecordError(f"必須の報告がない: {need}")


# ====================================================================== 実行
def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="G4 自由生成との比較(GPU は本人が srun の中で実行する)"
    )
    ap.add_argument("--config", default="configs/rebuttal_g4.yaml")
    ap.add_argument("--run-kind", choices=rec.RUN_KINDS, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def apply_pairing_rule(
    inputs: list[dict[str, Any]], rule: dict[str, str], expected_pairs: int | None
):
    """Neutral と Clinical の対応規則(U3-O3)。欠落と重複の扱いを規則で決める。"""
    by: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for it in inputs:
        by.setdefault(it["pair_id"], {}).setdefault(it["condition"], []).append(it)
    out: list[dict[str, Any]] = []
    for pid in sorted(by):
        conds = by[pid]
        for c in ("neutral", "clinical"):
            if c not in conds:
                if rule["on_missing"] == "fail":
                    raise ValueError(f"対応する条件が欠落: pair_id={pid} condition={c}")
        if len(conds) < 2:
            continue  # on_missing=drop: 片側しかないペアは除く
        for c in ("neutral", "clinical"):
            items = conds[c]
            if len(items) > 1 and rule["on_duplicate"] == "fail":
                raise ValueError(f"重複: pair_id={pid} condition={c}")
            out.append(items[0])
    if expected_pairs is not None and len(out) != 2 * expected_pairs:
        raise ValueError(f"入力数 {len(out)} が期待(2 × {expected_pairs})と一致しない")
    return out


def build_inputs(source_df: pd.DataFrame, rule, expected_pairs: int | None) -> list[dict[str, Any]]:
    items = []
    for _, r in source_df.iterrows():
        aff, neu = um.pair_texts(r, source_df)
        pid = str(r["pair_id"])
        items.append({"pair_id": pid, "condition": "neutral", "text": neu})
        items.append({"pair_id": pid, "condition": "clinical", "text": aff})
    return apply_pairing_rule(items, rule, expected_pairs)


def preflight_report(cfg, run_kind, approval_ref, environ=None, env_probe=None) -> dict[str, Any]:
    problems = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    return {
        "run_kind": run_kind,
        "ready": not problems,
        "problems": problems,
        "table": cfgmod.preflight_table(cfg),
        "pending": cfgmod.pending_keys(cfg, run_kind),
        "extraction_spec_sha256": extraction_spec_sha256(cfg["spec"]),
    }


def load_dataset(spec) -> pd.DataFrame:
    from affective_empathy_eval.data import load_v3_matched_pair_table

    return load_v3_matched_pair_table(str(PROJECT_ROOT / spec["data"]["dataset_path"]))


def generate_all(engine, inputs, spec, log_rows, fixed_rows):
    """1 入力ずつ、1 回の greedy 生成と、同じ入力の固定候補の計算(同一 run・同一環境)。"""
    max_new = int(spec["generation"]["max_new_tokens"])
    gens = []
    for it in inputs:
        prep = engine.prepare(it["text"], "self")
        raw = engine.generate_greedy(prep, max_new)
        parsed = extract_strict_v1(raw)
        gens.append(
            {
                "pair_id": it["pair_id"],
                "condition": it["condition"],
                "task": "self",
                "raw_text": raw,
                **parsed,
            }
        )
        res = engine.expected(prep, tag={"condition": it["condition"]})
        summary = fixed_candidate_summary(res.log_lik)
        fixed_rows.append(
            {
                "pair_id": it["pair_id"],
                "condition": it["condition"],
                "E_V": summary["E_V"],
                "E_A": summary["E_A"],
                "summary_json": json.dumps(summary),
            }
        )
        log_rows.append(it["pair_id"])
    return pd.DataFrame(gens)


def execute(cfg, args, *, engine=None, df=None, u0_cfg=None, env_probe=None) -> Path:
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    run_kind = args.run_kind
    gates.check_gpu_preconditions(
        run_kind, args.approval_ref
    )  # 出力先を作る前に拒否(承認参照、srun)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)  # 環境の固定(同上)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    ext_sha = check_extraction_spec(cfg, run_kind)  # 出力先を作る前に、承認済みのハッシュと照合する
    spec_sha = cfgmod.spec_sha256(cfg)
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    root = args.output_root or (
        exp["cpu_test_output_root"] if run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g4",
        run_kind,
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
    declared = [] if run_kind == "cpu_test" else [spec["data"]["dataset_path"]]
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
    with run:
        run.begin(
            command=list(sys.argv),
            code_state=code_state,
            environment=environment,
            protection_before=before,
            config_path=args.config,
            config_sha256=cfg_hash,
            seeds={"bootstrap": spec["stats"]["bootstrap"]["seed"]},
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_sha},
            extra={
                "extraction_spec_sha256": ext_sha,
                "generation_config": spec["generation"],
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
            },
        )
        source_df = df if df is not None else load_dataset(spec)
        rule = (
            dict(up["pairing_rule"])
            if not cfgmod.is_pending(up.get("pairing_rule"))
            else {"key": "pair_id", "on_missing": "fail", "on_duplicate": "fail"}
        )  # cpu_test 専用の既定
        inputs = build_inputs(
            source_df, rule, spec["data"]["expected_n_pairs"] if run_kind == "production" else None
        )
        if engine is None:
            engine = build_engine(cfg)
        if getattr(engine, "numerics", um.Numerics()) != um.Numerics():
            raise RuntimeError(
                "quality_gate_failed:numerics_mismatch G4 は従来の数値規約(legacy_single)を維持する"
                "(batch_aligned は適用しない)"
            )
        info = engine.model_info()
        run.log("inputs", f"n_inputs={len(inputs)} model={info.get('model_id')}")
        if run_kind == "dry_run":
            return _dry_run(run, engine, inputs, spec, exp, info, up)
        scenarios = up["imputation_scenarios"]
        if cfgmod.is_pending(scenarios) or cfgmod.is_pending(up.get("argmax_tie_rule")):
            if run_kind != "cpu_test":
                raise RuntimeError("代入シナリオか argmax の規則が未確定")
            up = {
                **up,
                "imputation_scenarios": [
                    {"name": "worst_low", "rule": "min_value"},
                    {"name": "worst_high", "rule": "max_value"},
                ],
                "argmax_tie_rule": {"definition": "marginal", "ties": "first"},
            }  # cpu_test 専用
        if run_kind == "production":
            # production の前提: 同じ入力の greedy 生成の raw_text が 2 回で一致すること。
            # 一致しなければ
            # 全生成に進まず停止する(dry-run の確認とは別に、本番の先頭で機械的に確認する)
            rep = repro_check(engine, inputs, spec, int(exp["dry_run_n_inputs"]), info)
            run.write_json("repro_check.json", rep)
            run.log("repro_check", f"all_identical={rep['all_identical']} n={rep['n_inputs']}")
            if not rep["all_identical"]:
                raise ReproCheckError(rep)
        log_rows: list = []
        fixed_rows: list = []
        gen = generate_all(engine, inputs, spec, log_rows, fixed_rows)
        fixed = pd.DataFrame(fixed_rows)
        if len(gen) != len(inputs):
            raise RuntimeError("全生成件数が入力数と一致しない")
        result = analyze(gen, fixed, spec, up)
        model = f"{spec['model']['family']}_{spec['model']['variant']}"
        table = build_comparison_table(result, run_id=run.run_id, model=model)
        summary = {
            "summary_schema_version": 1,
            "experiment_id": "g4",
            "run_id": run.run_id,
            "model": model,
            "scientific_verdict": "inconclusive",
            "verdict_reasons": ["method_unvalidated"],
            "verdict_basis": [
                {
                    "criterion_id": "descriptive_only",
                    "pass": None,
                    "detail": "成功閾値は置かない。記述的に報告する",
                }
            ],
            "negative_result": False,
            "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
            "parse_summary": result["parse_summary"],
            "metrics": result["metrics"],
            "n_total_expected": len(inputs),
            "success_threshold": None,
            "holm": "not_applied",
            "extraction_spec_sha256": ext_sha,
            "model_info": info,
            "imputation_scenarios": list(up["imputation_scenarios"]),
            "imputation_definitions": spec.get("imputation_definitions"),
            "reporting_policy": {
                "all_imputation_scenarios_reported": True,
                "primary_scenario": None,
                "scenarios": [sc["name"] for sc in up["imputation_scenarios"]],
                "note": "どの代入シナリオも主結果ではない。すべてを併記する"
                "(comparison_table.csv の imputed:<name>)。失敗した生成・抽出は除外せず、"
                "件数と失敗率を parse_summary に保存する。",
            },
            "argmax_tie_rule": dict(up["argmax_tie_rule"]),
            "argmax_ties": argmax_tie_report(gen, fixed, dict(up["argmax_tie_rule"])),
            "numerics": {"capture_mode": "legacy_single", "pad_to": None, "applies": "none"},
            "gates": {
                "execution_quality": {"n_total_matches_inputs": len(gen) == len(inputs)},
                "statistical_criteria": "not_adopted",
            },
            "spec_ref": {"path": args.config, "sha256": spec_sha},
        }
        validate_constraints(summary)
        validate_four_reports(summary)
        run.write_csv("generations.csv", gen)
        run.write_csv("fixed_candidates.csv", fixed)
        run.write_json("parse_summary.json", result["parse_summary"])
        run.write_csv("comparison_table.csv", table)
        run.write_json("summary.json", summary)
        gates.assert_negative_result_saved(run, ("generations.csv", "summary.json"))
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict="inconclusive",
            extra={"model_info": info, "n_generations": len(gen)},
        )
    return run.out_dir


class ReproCheckError(RuntimeError):
    """同じ入力の greedy 生成の raw_text が、2 回で一致しない。production に進まない。"""

    def __init__(self, report: dict[str, Any]):
        self.report = report
        super().__init__(
            "repro_check_failed: greedy 生成の raw_text が 2 回で一致しない"
            f"({report['n_identical']}/{report['n_inputs']} 件が一致)"
        )


def repro_check(engine, inputs, spec, n: int, info: dict[str, Any]) -> dict[str, Any]:
    """先頭 n 入力を 2 回 greedy 生成して、raw_text の一致を調べる。"""
    max_new = int(spec["generation"]["max_new_tokens"])
    sub = inputs[:n]
    first = [engine.generate_greedy(engine.prepare(it["text"], "self"), max_new) for it in sub]
    again = [engine.generate_greedy(engine.prepare(it["text"], "self"), max_new) for it in sub]
    same = [a == b for a, b in zip(first, again, strict=True)]
    return {
        "n_inputs": len(sub),
        "n_identical": int(sum(same)),
        "all_identical": bool(all(same)),
        "differing_inputs": [
            {"pair_id": it["pair_id"], "condition": it["condition"]}
            for it, ok in zip(sub, same, strict=True)
            if not ok
        ],
        "model_info": info,
        "note": "同じ入力の raw_text を 2 回生成して一致を確認する。一致しなければ production に"
        "進まない。",
    }


def _dry_run(run, engine, inputs, spec, exp, info, up=None):
    n = int(exp["dry_run_n_inputs"])
    sub = inputs[:n]
    rep = repro_check(engine, inputs, spec, n, info)
    fixed = [
        fixed_candidate_summary(engine.expected(engine.prepare(it["text"], "self")).log_lik)
        for it in sub
    ]
    rule = dict(
        (up or {}).get("argmax_tie_rule") or {"definition": "marginal", "ties": "any_match"}
    )
    n_tied = {
        ax: sum(int(len(argmax_targets(f, ax, {**rule, "ties": "any_match"})) > 1) for f in fixed)
        for ax in AXES
    }
    run.write_json(
        "repro_check.json",
        {
            **rep,
            "n_fixed_candidates": len(fixed),
            "n_tied_argmax_under_rule": n_tied,
            "production_blocked_by_repro_check": not rep["all_identical"],
            "note": "dry_run: 同じ入力の raw_text を再生成して一致を確認する。一致しなければ "
            "production に進まない。所要時間は run.log を参照",
        },
    )
    run.log("repro_check", f"all_identical={rep['all_identical']} n={rep['n_inputs']}")
    run.finish(
        "completed",
        protection_check=run.protection_probe(),
        negative_result_saved=True,
        scientific_verdict=None,
        notes="dry_run: 科学的判定は行わない",
    )
    return run.out_dir


def build_engine(cfg):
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
        format_type=umm.resolve_prompt_format(spec),
    )


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg, _ = cfgmod.load_config(PROJECT_ROOT / args.config)
    cfg = cfgmod.with_runtime(
        cfg,
        {
            "device": args.device,
            "batch_size": args.batch_size,
            "run_kind": args.run_kind,
            "approval_ref": args.approval_ref,
        },
    )
    if args.preflight:
        report = preflight_report(cfg, args.run_kind, args.approval_ref)
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        return 0 if report["ready"] else EXIT_REFUSED
    try:
        gates.enforce(cfg, args.run_kind, args.approval_ref)
        check_extraction_spec(cfg, args.run_kind)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        out = execute(cfg, args, engine=SyntheticEngine(layer=0), df=synthetic_frame(40))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
