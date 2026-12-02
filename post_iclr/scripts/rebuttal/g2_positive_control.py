"""G2(V3 陽性対照): Clinical の活性を Neutral へ置換して、測定系が変化を検出できるかを較正する。

仕様(承認済み): ``aidlc/spaces/default/intents/261113-rebuttal-g2-g5/construction/
u1-g2-positive-control/functional-design/{functional-spec,rules}.md``(BR1.1〜BR6.3)、契約 C6・C7。

- P1: Neutral の prompt_end(14 層、POST_MLP_RESID)の活性を、同じペアの Clinical の活性で置換する。
- S1: 別ペア(i 以外の 5 ペア)の Clinical の活性で置換する。S2: 自身の活性での恒等置換。
- P2: d_V、d_A の注入(α は ±{2, 4, 8, 16}、探索的)。S3: 同じノルムのランダム方向(各軸 5 本)。
- 主な効果量は Δβ = β(P1) − β(S1)。確認的な判定は行わない。科学的判定は常に inconclusive
  (理由 method_unvalidated)で、established と not_established は出力しない(U0 の NFR2.7)。

実行の種類(--run-kind):
- cpu_test: 合成データの偽の Engine で最後まで通す(GPU もモデルも使わない)。
- dry_run: GPU。S2 と clean の再計算だけを行い、τ(S2 の許容誤差)を測定する。
- production: GPU。全条件を計算する。τ と G-N2 の基準が確定していなければ拒否する。
GPU の run は --approval-ref と SLURM のジョブ ID が必須(契約 C4)。GPU は本人が srun
の中で実行する。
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
import u0_stats as st  # noqa: E402
from u0_synthetic import SyntheticEngine, synthetic_frame  # noqa: E402,F401

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AXES = ("V", "A")
SCRIPT = "scripts/rebuttal/g2_positive_control.py"
EXIT_REFUSED = 3

INTERPRETATION_CONSTRAINTS = [
    "介入は 14 層・prompt_end の 1 つの活性の置換で、ほかの層・位置・方法の結論は含まない。",
    "自然な差の符号が期待方向と一致するかを軸ごとに記録した(sign_agreement)。自然差の大半が"
    "感情によらない一方向のシフトの場合、β は n 自身の符号を使うため、期待どおりの感情方向の"
    "変化の再現とは別である。",
    "回復量の数値基準(θ)は置かない。有意差がない、または検出できないことを、効果不存在と"
    "解釈しない。",
    "|α| > 2 の値は探索的で、既存の結果で妥当性が確認された値ではない。",
    "Δβ > 0 は、このペアの donor が別ペアの donor より、このペアの自然差の方向に大きく動かす"
    "ことを意味する。臨床状態(感情の内容)の転移量が実質的に大きいことは保証せず、感情の内容と"
    "話題・文脈の転移を区別できない。",
    "確認的検定を採用していない(U0 の NFR2.3、NFR2.7)。探索的 p 値と Holm の表示は、第一種の"
    "誤りの制御や仮定の成立を保証しない。",
    "Δβ の完全転移での値(合成検証での参考値 0.4〜0.5)は合成条件の下での参考値で、一般的な"
    "理論上限として扱わない。",
    "G2 は常に inconclusive のため、G3 の NO_GO を効果不存在の証拠にしない。",
]


# ====================================================================== データの型
@dataclass
class PairRow:
    pair_id: str
    emotion: str
    aff_text: str
    neu_text: str


@dataclass
class CallLog:
    """尤度計算 1 回ごとの記録(records.csv と raw_va.npz の元)。"""

    rows: list[dict[str, Any]] = field(default_factory=list)
    log_liks: list[np.ndarray] = field(default_factory=list)

    def add(self, tag: dict[str, Any], res: um.ExpectedResult) -> None:
        self.rows.append({"record_index": len(self.rows), **tag, "ev": res.ev, "ea": res.ea})
        self.log_liks.append(np.asarray(res.log_lik, dtype=np.float32))

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)

    def array(self) -> np.ndarray:
        return np.stack(self.log_liks) if self.log_liks else np.zeros((0, 0), dtype=np.float32)


def _scored(engine, prep, log: CallLog, tag: dict[str, Any], **kw) -> np.ndarray:
    res = engine.expected(prep, tag=tag, **kw)
    log.add(tag, res)
    return np.array([res.ev, res.ea])


# ====================================================================== 仕様に基づく補助
def signed_alphas(spec: dict[str, Any]) -> list[float]:
    p2 = spec["conditions"]["p2"]
    return [float(s) * float(a) for s in p2["signs"] for a in p2["alphas"]]


def donor_assignment(pair_ids: list[str], k: int, seed: int) -> dict[str, list[str]]:
    """S1 の donor: ペア i ごとに i 以外から k 本を非復元抽出する。実行前に固定する(BR4.1)。"""
    ids = [str(p) for p in pair_ids]
    if len(ids) < k + 1:
        raise ValueError(f"donor を {k} 本取るには、ペアが {k + 1} 以上必要(実際: {len(ids)})")
    rng = np.random.default_rng(int(seed))
    out: dict[str, list[str]] = {}
    for p in ids:
        others = [q for q in ids if q != p]
        pick = rng.choice(len(others), size=k, replace=False)
        out[p] = [others[int(j)] for j in pick]
    return out


def expected_sign_arrays(emotions: list[str], spec: dict[str, Any]) -> dict[str, np.ndarray]:
    """AIPSY_EXPECTED_DIRECTION による期待符号(未定義は NaN)。version とハッシュを照合する。"""
    from affective_empathy_eval import affect_directions as ad

    ed = spec["expected_direction"]
    if ad.AIPSY_DIRECTION_VERSION != ed["version"] or ad.AIPSY_DIRECTION_HASH != ed["hash"]:
        raise ValueError("AIPSY_EXPECTED_DIRECTION の version かハッシュが仕様と一致しない")
    emo = [str(e).lower().strip() for e in emotions]
    return {
        dim: np.array(
            [ad.AIPSY_EXPECTED_DIRECTION.get(e, {}).get(dim, np.nan) for e in emo], dtype=float
        )
        for dim in AXES
    }


def pair_rows_from_df(
    df: pd.DataFrame, source_df: pd.DataFrame, spec: dict[str, Any]
) -> list[PairRow]:
    col = spec["expected_direction"]["emotion_column"]
    col = col if col in df.columns else "emotion"
    rows = []
    for _, r in df.iterrows():
        aff, neu = um.pair_texts(r, source_df)
        rows.append(PairRow(str(r["pair_id"]), str(r[col]), aff, neu))
    return rows


# ====================================================================== 計算: dry-run
def collect_dry_run(engine, rows: list[PairRow], log: CallLog) -> dict[str, Any]:
    """S2 と clean の再計算だけを行い、τ を測る材料にする(P1、P2、S1、S3 は計算しない)。"""
    clean, recomputed, s2 = [], [], []
    for r in rows:
        prep = engine.prepare(r.neu_text, "self")
        h_neu = engine.capture_for_patch(prep)
        clean.append(_scored(engine, prep, log, {"condition": "clean_neu", "pair_id": r.pair_id}))
        recomputed.append(
            _scored(engine, prep, log, {"condition": "clean_neu_recompute", "pair_id": r.pair_id})
        )
        s2.append(
            _scored(
                engine, prep, log, {"condition": "s2_identity", "pair_id": r.pair_id}, patch=h_neu
            )
        )
    clean, recomputed, s2 = np.array(clean), np.array(recomputed), np.array(s2)
    d_s2 = np.abs(s2 - clean)
    d_re = np.abs(recomputed - clean)
    return {
        "n_pairs": len(rows),
        "s2_max_abs_diff": {ax: float(d_s2[:, i].max()) for i, ax in enumerate(AXES)},
        "recompute_max_abs_diff": {ax: float(d_re[:, i].max()) for i, ax in enumerate(AXES)},
        "tau_measured": float(max(d_s2.max(), d_re.max())),
        "rule": "τ = 全ペア・全軸での max(|E[S2]−E[clean_neu]|, |E[clean_neu "
        "の再計算]−E[clean_neu]|)。"
        "安全係数は掛けない。τ は数値的再現性・恒等置換の検証にのみ使い、"
        "同等性の余白に流用しない。",
    }


# ====================================================================== 計算: 方向の推定(P2、S3)
def fit_directions(engine, train_rows: list[PairRow], train_df: pd.DataFrame, spec, log: CallLog):
    """RQ1 と同じ手順で、train の Reader 予測から d_V、d_A を推定する(P2、S3 用)。"""
    from affective_empathy_eval.interventions import (
        extract_conditional_directions,
        generate_control_directions,
    )

    hiddens, y_v, y_a = [], [], []
    for r in train_rows:
        prep_self = engine.prepare(r.aff_text, "self")
        hiddens.append(engine.capture_for_patch(prep_self))
        _scored(engine, prep_self, log, {"condition": "train_self", "pair_id": r.pair_id})
        prep_reader = engine.prepare(r.aff_text, "reader")
        rd = _scored(engine, prep_reader, log, {"condition": "train_reader", "pair_id": r.pair_id})
        y_v.append(rd[0])
        y_a.append(rd[1])
    h_train = np.array(hiddens)
    if "reader_V" in train_df.columns and "reader_A" in train_df.columns:
        y_v, y_a = train_df["reader_V"].to_numpy(), train_df["reader_A"].to_numpy()
    d = extract_conditional_directions(
        h_train, np.array(y_v), np.array(y_a), method="ridge", alpha=1.0
    )
    d_v, d_a = d["direction_v"], d["direction_a"]
    base = int(spec.get("control_seed_base", 42))
    k = int(spec["conditions"]["s3"]["k"])
    rand_v = [generate_control_directions(d_v, seed=base + 10 + j)[0] for j in range(k)]
    rand_a = [generate_control_directions(d_a, seed=base + 100 + j)[0] for j in range(k)]
    return {
        "d": {"V": d_v, "A": d_a},
        "h_std": {
            "V": float(np.std(h_train @ d_v)) or 1.0,
            "A": float(np.std(h_train @ d_a)) or 1.0,
        },
        "rand": {"V": rand_v, "A": rand_a},
        "n_train": len(train_rows),
    }


# ====================================================================== 計算: 全条件
def collect_full(engine, rows: list[PairRow], donors, dirs, spec, log: CallLog) -> dict[str, Any]:
    k1 = int(spec["conditions"]["s1"]["k"])
    k3 = int(spec["conditions"]["s3"]["k"])
    alphas = signed_alphas(spec)
    n = len(rows)
    by_id = {r.pair_id: i for i, r in enumerate(rows)}
    preps_aff = [engine.prepare(r.aff_text, "self") for r in rows]
    h_aff = [engine.capture_for_patch(p) for p in preps_aff]  # Clinical の活性(donor にも使う)

    raw = {
        "pair_ids": [r.pair_id for r in rows],
        "emotions": [r.emotion for r in rows],
        "alphas": alphas,
        "clean_neu": np.zeros((n, 2)),
        "clean_aff": np.zeros((n, 2)),
        "p1": np.zeros((n, 2)),
        "s1": np.zeros((n, k1, 2)),
        "s2": np.zeros((n, 2)),
        "p2": np.zeros((n, len(alphas), 2)),
        "s3": np.zeros((n, len(alphas), 2, k3)),
    }
    for i, r in enumerate(rows):
        prep_neu = engine.prepare(r.neu_text, "self")
        h_neu = engine.capture_for_patch(prep_neu)
        pid = r.pair_id
        raw["clean_neu"][i] = _scored(
            engine, prep_neu, log, {"condition": "clean_neu", "pair_id": pid}
        )
        raw["clean_aff"][i] = _scored(
            engine, preps_aff[i], log, {"condition": "clean_aff", "pair_id": pid}
        )
        raw["p1"][i] = _scored(
            engine, prep_neu, log, {"condition": "p1", "pair_id": pid}, patch=h_aff[i]
        )
        for j, donor in enumerate(donors[pid]):
            raw["s1"][i, j] = _scored(
                engine,
                prep_neu,
                log,
                {"condition": "s1", "pair_id": pid, "donor_pair_id": donor, "control_k": j},
                patch=h_aff[by_id[donor]],
            )
        raw["s2"][i] = _scored(
            engine, prep_neu, log, {"condition": "s2_identity", "pair_id": pid}, patch=h_neu
        )
        for ai, alpha in enumerate(alphas):
            for xi, ax in enumerate(AXES):
                inj = {"direction": dirs["d"][ax], "alpha": alpha, "hidden_std": dirs["h_std"][ax]}
                res = _scored(
                    engine,
                    prep_neu,
                    log,
                    {"condition": "p2", "pair_id": pid, "axis": ax, "alpha": alpha},
                    inject=inj,
                )
                raw["p2"][i, ai, xi] = res[xi]
                for j in range(k3):
                    inj_r = dict(inj, direction=dirs["rand"][ax][j])
                    res = _scored(
                        engine,
                        prep_neu,
                        log,
                        {
                            "condition": "s3",
                            "pair_id": pid,
                            "axis": ax,
                            "alpha": alpha,
                            "control_k": j,
                        },
                        inject=inj_r,
                    )
                    raw["s3"][i, ai, xi, j] = res[xi]
    return raw


# ====================================================================== 統計
def _fmt_alpha(a: float) -> str:
    return f"{a:+g}"


def compute_statistics(
    raw: dict[str, Any], spec: dict[str, Any], min_b_perm: int
) -> dict[str, Any]:
    """軸ごとの Δβ と記述的な副次指標、自然差の診断、P2 の探索的な結果を計算する。"""
    bs = spec["stats"]["bootstrap"]
    perm = spec["stats"]["permutation"]
    n_pairs = len(raw["pair_ids"])
    idx = st.make_bootstrap_indices(n_pairs, bs["n_boot"], bs["seed"])  # 全条件・全軸で共有
    sigma = expected_sign_arrays(raw["emotions"], spec)
    alphas = raw["alphas"]
    out: dict[str, Any] = {"axes": {}, "p2": {}, "n_pairs": n_pairs}
    p_values: dict[str, float] = {}

    def boot(fns, arrays):
        return st.bootstrap_many(
            fns, arrays, indices=idx, n_boot=bs["n_boot"], seed=bs["seed"], level=bs["level"]
        )

    for xi, ax in enumerate(AXES):
        n_i = raw["clean_aff"][:, xi] - raw["clean_neu"][:, xi]
        s_p1 = raw["p1"][:, xi] - raw["clean_neu"][:, xi]
        s_s1 = raw["s1"][:, :, xi] - raw["clean_neu"][:, xi][:, None]
        sg = sigma[ax]
        valid = ~np.isnan(sg)

        def aligned_ratio(s, n, sg, **_):
            ok = ~np.isnan(sg)
            nat = float(np.mean(sg[ok] * n[ok]))
            return None if nat == 0.0 else float(np.mean(sg[ok] * s[ok]) / nat)

        stats = boot(
            {
                "delta_beta": lambda s, d, n, **_: st.delta_beta(s, d, n),
                "beta_p1": lambda s, n, **_: st.beta(s, n),
                "beta_s1": lambda d, n, **_: st.beta(st.donor_mean(d), n),
                "centered_beta_p1": lambda s, n, **_: st.centered_beta(s, n),
                "mean_recovery_ratio_p1": lambda s, n, **_: st.mean_recovery_ratio(s, n),
                "aligned_effect_ratio_p1": aligned_ratio,
                "natural_mean": lambda n, **_: float(np.mean(n)),
                "aligned_natural": lambda n, sg, **_: float(np.nanmean(sg * n)),
                "aligned_effect_p1": lambda s, sg, **_: float(np.nanmean(sg * s)),
            },
            {"s": s_p1, "d": s_s1, "n": n_i, "sg": sg},
        )
        n2 = n_i * n_i
        denom_ratio = n2[idx].sum(axis=1) / float(n2.sum())
        q = np.percentile(denom_ratio, [2.5, 50.0, 97.5])
        diag = {
            "n_eff": float(n2.sum() ** 2 / np.sum(n_i**4)),
            "max_leverage": float(n2.max() / n2.sum()),
            "denominator_ratio_q025": float(q[0]),
            "denominator_ratio_q500": float(q[1]),
            "denominator_ratio_q975": float(q[2]),
            "sign_agreement": float(np.mean(np.sign(n_i[valid]) == sg[valid]))
            if valid.any()
            else None,
            "n_valid_sigma": int(valid.sum()),
        }
        p_exp = st.make_p_exploratory(
            s_p1,
            s_s1,
            n_i,
            b_perm=perm["b_perm"],
            seed=perm["seed"],
            min_b_perm=min_b_perm,
            design={"label_unit": "pair", "own": "p1", "others": "s1_donors", "k": s_s1.shape[1]},
        )
        p_values[f"p1_minus_s1:{ax}"] = p_exp["value"]
        out["axes"][ax] = {
            "natural": {"n_mean": stats["natural_mean"], "diagnostics": diag},
            "primary": stats["delta_beta"],
            "secondary": {
                k: v for k, v in stats.items() if k not in ("delta_beta", "natural_mean")
            },
            "p_exploratory": p_exp,
        }
        # P2 vs S3(探索的)
        for ai, alpha in enumerate(alphas):
            s_p2 = raw["p2"][:, ai, xi] - raw["clean_neu"][:, xi]
            s_s3 = raw["s3"][:, ai, xi, :] - raw["clean_neu"][:, xi][:, None]
            r2 = boot(
                {
                    "beta_p2": lambda s, n, **_: st.beta(s, n),
                    "beta_s3": lambda d, n, **_: st.beta(st.donor_mean(d), n),
                    "delta_beta_p2_minus_s3": lambda s, d, n, **_: st.delta_beta(s, d, n),
                },
                {"s": s_p2, "d": s_s3, "n": n_i},
            )
            pe = st.make_p_exploratory(
                s_p2,
                s_s3,
                n_i,
                b_perm=perm["b_perm"],
                seed=perm["seed"],
                min_b_perm=min_b_perm,
                design={
                    "label_unit": "pair",
                    "own": "p2",
                    "others": "s3_random_directions",
                    "k": s_s3.shape[1],
                },
            )
            key = f"p2_minus_s3:{ax}:alpha={_fmt_alpha(alpha)}"
            out["p2"][key] = {"axis": ax, "alpha": alpha, "stats": r2, "p_exploratory": pe}
            p_values[key] = pe["value"]
    out["holm_display"] = {
        "primary_p1_minus_s1": st.holm_display(
            {k: v for k, v in p_values.items() if k.startswith("p1_")}
        ),
        "p2_minus_s3": st.holm_display({k: v for k, v in p_values.items() if k.startswith("p2_")}),
    }
    return out


def s2_identity_check(raw: dict[str, Any], tolerance: float | None) -> dict[str, Any]:
    diff = np.abs(raw["s2"] - raw["clean_neu"])
    mx = float(diff.max())
    return {
        "max_abs_diff": {ax: float(diff[:, i].max()) for i, ax in enumerate(AXES)},
        "max_abs_diff_all": mx,
        "tolerance": tolerance,
        "passed": None if tolerance is None else bool(mx <= tolerance),
    }


def evaluate_gates(
    stats: dict[str, Any],
    raw: dict[str, Any],
    *,
    tolerance: float | None,
    gn2_criteria: dict[str, float] | None,
    split_matches_reference: bool | None,
) -> dict[str, Any]:
    """L1(実行・品質)、L2(自然差の評価可能性)、L3(採用なし)を別の項目で記録する。"""
    s2 = s2_identity_check(raw, tolerance)
    complete = all(
        np.isfinite(raw[k]).all() for k in ("clean_neu", "clean_aff", "p1", "s1", "s2", "p2", "s3")
    )
    l1 = {
        "E-1": {"name": "split_matches_reference", "passed": split_matches_reference},
        "E-2": {"name": "s2_identity_within_tolerance", "passed": s2["passed"], "detail": s2},
        "E-3": {
            "name": "u0_manifest_protection_approval",
            "passed": True,
            "note": "開始記録の検証に通っている。保護の前後比較は manifest.protection に記録する。",
        },
        "E-4": {"name": "no_missing_results", "passed": bool(complete)},
    }
    l2: dict[str, Any] = {}
    for ax in AXES:
        nat = stats["axes"][ax]["natural"]
        diag = nat["diagnostics"]
        # G-N1: n̄ の 95% 区間が 0 を含まない
        # n̄ の区間は secondary の natural_mean ではなく natural の n_mean に入っている
        ci_lo, ci_hi = nat["n_mean"]["ci_lower"], nat["n_mean"]["ci_upper"]
        gn1 = None if ci_lo is None else bool(ci_lo > 0 or ci_hi < 0)
        if gn2_criteria is None:
            gn2: dict[str, Any] = {
                "status": "not_evaluated",
                "passed": None,
                "note": "基準は未決(U1-O1)。満たしたと宣言しない。",
            }
        else:
            checks = {}
            if "min_n_eff" in gn2_criteria:
                checks["n_eff"] = diag["n_eff"] >= gn2_criteria["min_n_eff"]
            if "max_leverage" in gn2_criteria:
                checks["max_leverage"] = diag["max_leverage"] <= gn2_criteria["max_leverage"]
            if "min_denominator_ratio_q025" in gn2_criteria:
                checks["denominator_ratio_q025"] = (
                    diag["denominator_ratio_q025"] >= gn2_criteria["min_denominator_ratio_q025"]
                )
            gn2 = {
                "status": "evaluated",
                "passed": all(checks.values()) if checks else None,
                "checks": checks,
                "criteria": gn2_criteria,
            }
        l2[ax] = {
            "G-N1": {"passed": gn1, "n_mean_ci": [ci_lo, ci_hi]},
            "G-N2": {
                **gn2,
                "values": {
                    k: diag[k]
                    for k in (
                        "n_eff",
                        "max_leverage",
                        "denominator_ratio_q025",
                        "denominator_ratio_q500",
                        "denominator_ratio_q975",
                    )
                },
            },
            "G-N3": {"recorded_only": True, "sign_agreement": diag["sign_agreement"]},
        }
    return {"execution_quality": l1, "evaluability": l2, "statistical_criteria": "not_adopted"}


def derive_verdict(gates_: dict[str, Any], execution_status: str = "success") -> dict[str, Any]:
    """判定の導出。常に inconclusive(理由に method_unvalidated)。失敗 run は not_applicable。"""
    if execution_status != "success":
        return {"verdict": "not_applicable", "verdict_reasons": ["execution_failed"], "axes": {}}
    base = ["method_unvalidated"]
    l1_fail = [
        f"quality_gate_failed:{k}"
        for k, v in gates_["execution_quality"].items()
        if v["passed"] is False
    ]
    axes: dict[str, Any] = {}
    l2_fail_all: list[str] = []
    for ax, g in gates_["evaluability"].items():
        fails = []
        if g["G-N1"]["passed"] is False:
            fails.append("evaluability_gate_failed:G-N1")
        if g["G-N2"]["passed"] is False:
            fails.append("evaluability_gate_failed:G-N2")
        axes[ax] = {"verdict": "inconclusive", "verdict_reasons": base + l1_fail + fails}
        l2_fail_all += [f for f in fails if f not in l2_fail_all]
    return {
        "verdict": "inconclusive",
        "verdict_reasons": base + l1_fail + l2_fail_all,
        "axes": axes,
    }


# ====================================================================== 出力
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


def build_results_table(stats: dict[str, Any], *, run_id: str, model: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    n = stats["n_pairs"]

    def add(condition, control_group, is_control, s, unit, family="none", corr="none"):
        rows.append(
            {
                "experiment_id": "g2",
                "run_id": run_id,
                "model": model,
                "condition": condition,
                "control_group": control_group,
                "is_control": is_control,
                "data_split": "not_applicable",
                "effect_size": s["estimate"],
                "effect_unit": unit,
                "ci_lower": s["ci_lower"],
                "ci_upper": s["ci_upper"],
                "ci_level": s["ci_level"],
                "n": n,
                "comparison_family": family,
                "correction_method": corr,
                "criterion_id": None,
                "criterion_threshold": None,
                "criterion_pass": None,
            }
        )

    for ax, a in stats["axes"].items():
        add(
            f"p1_minus_s1:{ax}",
            "s1_other_pair_donors",
            False,
            a["primary"],
            "delta_beta",
            "display_only",
            "holm_display",
        )
        sec = a["secondary"]
        add(f"p1:{ax}:beta", "none", False, sec["beta_p1"], "beta")
        add(f"s1:{ax}:beta", "s1_other_pair_donors", True, sec["beta_s1"], "beta")
        add(f"p1:{ax}:centered_beta", "none", False, sec["centered_beta_p1"], "beta")
        add(f"p1:{ax}:mean_recovery_ratio", "none", False, sec["mean_recovery_ratio_p1"], "ratio")
        add(f"p1:{ax}:aligned_effect_ratio", "none", False, sec["aligned_effect_ratio_p1"], "ratio")
        add(
            f"natural:{ax}:mean_difference", "none", False, a["natural"]["n_mean"], "expected_value"
        )
    for key, p in stats["p2"].items():
        add(
            f"{key}:delta_beta",
            "s3_random_directions",
            False,
            p["stats"]["delta_beta_p2_minus_s3"],
            "delta_beta",
            "display_only",
            "holm_display",
        )
        add(
            f"p2:{p['axis']}:alpha={_fmt_alpha(p['alpha'])}:beta",
            "none",
            False,
            p["stats"]["beta_p2"],
            "beta",
        )
        add(
            f"s3:{p['axis']}:alpha={_fmt_alpha(p['alpha'])}:beta",
            "s3_random_directions",
            True,
            p["stats"]["beta_s3"],
            "beta",
        )
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def build_summary(stats, gates_, verdict, *, run_id, spec_ref, model, s2_check) -> dict[str, Any]:
    primary = {ax: stats["axes"][ax]["primary"] for ax in AXES}
    summary = {
        "summary_schema_version": 1,
        "experiment_id": "g2",
        "run_id": run_id,
        "model": model,
        "scientific_verdict": verdict["verdict"],
        "verdict_basis": [
            {
                "criterion_id": f"delta_beta:{ax}",
                "pass": None,
                "detail": f"Δβ={primary[ax]['estimate']}, 95%CI=[{primary[ax]['ci_lower']}, "
                f"{primary[ax]['ci_upper']}](記述的。成功の基準にしない)",
            }
            for ax in AXES
        ],
        "negative_result": False,
        "primary_delta_beta": primary,
        "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
        "recovery_rate": {
            ax: {
                "estimate": stats["axes"][ax]["secondary"]["beta_p1"]["estimate"],
                "ci_lower": stats["axes"][ax]["secondary"]["beta_p1"]["ci_lower"],
                "ci_upper": stats["axes"][ax]["secondary"]["beta_p1"]["ci_upper"],
            }
            for ax in AXES
        },
        "sham_check": {"passed": s2_check["passed"], "detail": s2_check},
        "spec_ref": spec_ref,
        "verdict_reasons": verdict["verdict_reasons"],
        "axis_verdicts": verdict["axes"],
        "gates": gates_,
        "p_exploratory": {ax: stats["axes"][ax]["p_exploratory"] for ax in AXES},
        "holm_display": stats["holm_display"],
        "natural_difference": {ax: stats["axes"][ax]["natural"] for ax in AXES},
        "p2_exploratory": {
            k: {"axis": v["axis"], "alpha": v["alpha"], "p_exploratory": v["p_exploratory"]}
            for k, v in stats["p2"].items()
        },
    }
    for ax in AXES:
        st.validate_p_exploratory(summary["p_exploratory"][ax])
    return summary


def build_g2_verdict(
    summary: dict[str, Any],
    *,
    run_id: str,
    manifest_sha256: str,
    results_sha256: str,
    summary_sha256: str,
    spec_ref: dict[str, str],
    created_at: str,
) -> dict[str, Any]:
    """契約 C7 の g2_verdict.json。U1 の値域は inconclusive に限る。"""
    prim = summary["primary_delta_beta"]
    return {
        "verdict_schema_version": 1,
        "experiment_id": "g2",
        "verdict": summary["scientific_verdict"],
        "basis": {
            "detection": {
                "effect_size": {ax: prim[ax]["estimate"] for ax in AXES},
                "ci_lower": {ax: prim[ax]["ci_lower"] for ax in AXES},
                "ci_upper": {ax: prim[ax]["ci_upper"] for ax in AXES},
                "expected_direction_ok": None,
                "note": "Δβ = β(P1) − β(S1) の軸別の値。記述的で、判定には使わない。",
            },
            "recovery": {
                "recovery_rate": summary["recovery_rate"],
                "criterion_pass": None,
            },
            "sham": {"passed": summary["sham_check"]["passed"]},
        },
        "source_run_id": run_id,
        "source_manifest_sha256": manifest_sha256,
        "source_results": {"results_table.csv": results_sha256, "summary.json": summary_sha256},
        "spec_ref": spec_ref,
        "interpretation_constraints": summary["interpretation_constraints"],
        "created_at": created_at,
        "verdict_reasons": summary["verdict_reasons"],
        "gates": summary["gates"],
        "p_exploratory": summary["p_exploratory"],
    }


# ====================================================================== 実行
def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def reference_test_pair_ids(path: str | Path) -> set[str]:
    ref = pd.read_csv(PROJECT_ROOT / path if not Path(path).is_absolute() else path)
    return set(ref.loc[ref["phase"] == "test", "pair_id"].astype(str))


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="G2 陽性対照(GPU は本人が srun の中で実行する)")
    ap.add_argument("--config", default="configs/rebuttal_g2.yaml")
    ap.add_argument("--run-kind", choices=rec.RUN_KINDS, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument(
        "--preflight", action="store_true", help="モデルを読まず、必須設定と承認の状況を表示する"
    )
    return ap.parse_args(argv)


def preflight_report(
    cfg: dict[str, Any], run_kind: str, approval_ref, environ=None, env_probe=None
) -> dict[str, Any]:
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
    }


def execute(
    cfg: dict[str, Any], args, *, engine=None, df=None, u0_cfg=None, env_probe=None
) -> Path:
    """run を確保して、実行・集計・書き出しまで行う。戻り値は出力先。"""
    spec, exp = cfg["spec"], cfg["experiment"]
    run_kind = args.run_kind
    gates.check_gpu_preconditions(
        run_kind, args.approval_ref
    )  # 出力先を作る前に拒否(承認参照、srun)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)  # 環境の固定(同上)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    spec_ref_sha = cfgmod.spec_sha256(cfg)
    output_root = args.output_root or (
        exp.get("cpu_test_output_root", "scratch/rebuttal_cpu_test")
        if run_kind == "cpu_test"
        else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        output_root,
        exp["analysis"],
        "g2",
        run_kind,
        run_id=args.run_id,
        git_sha=runs.git_head_sha(),
        config_sha256=cfg_hash,
        pattern=u0_cfg["run_id"]["pattern"],
    )
    rel_out = (
        str(run.out_dir.resolve().relative_to(PROJECT_ROOT))
        if (PROJECT_ROOT in run.out_dir.resolve().parents)
        else None
    )
    declared = []
    if run_kind != "cpu_test":
        declared = [spec["data"]["dataset_path"], spec["data"]["reference_records"]]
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
    extra_files = [(args.config, "config"), (exp["u0_config"], "config")]
    code_state = runs.build_code_state(SCRIPT, extra_files)
    environment = runs.build_environment(cfg["runtime"].get("device") or "cpu", run_kind)
    donors: dict[str, list[str]] = {}

    with run:
        run.begin(
            command=list(sys.argv),
            code_state=code_state,
            environment=environment,
            protection_before=before,
            config_path=args.config,
            config_sha256=cfg_hash,
            seeds={
                "split": spec["data"]["split_seed"],
                "bootstrap": spec["stats"]["bootstrap"]["seed"],
                "permutation": spec["stats"]["permutation"]["seed"],
                "s1_donors": spec["conditions"]["s1"]["seed"],
                "control_base": exp.get("control_seed_base"),
            },
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_ref_sha},
            extra={"determinism": gates.determinism_record(), "environment_pin": env_record},
        )
        run.log("config", f"run_kind={run_kind} spec_sha256={spec_ref_sha}")
        # ---- データと分割
        source_df = df if df is not None else um_load_dataset(spec)
        train_df, test_df = um.split_pairs_rq1(
            source_df, spec["data"]["train_ratio"], spec["data"]["split_seed"]
        )
        matches: bool | None = None
        if run_kind != "cpu_test":
            matches = (
                set(test_df["pair_id"].astype(str))
                == reference_test_pair_ids(spec["data"]["reference_records"])
                and len(test_df) == spec["data"]["expected_n_test_pairs"]
            )
            if not matches:
                raise RuntimeError(
                    "quality_gate_failed:E-1 test の pair_id 集合が G1-b と一致しない"
                )
        test_rows = pair_rows_from_df(test_df, source_df, spec)
        train_rows = pair_rows_from_df(train_df, source_df, spec)
        if engine is None:
            engine = build_engine(cfg)
        log = CallLog()
        want = um.Numerics.from_spec(spec)
        if getattr(engine, "numerics", None) != want:
            raise RuntimeError(
                f"quality_gate_failed:numerics_mismatch エンジンの数値規約 "
                f"{getattr(engine, 'numerics', None)} が spec.numerics {want} と一致しない"
            )
        # 数値規約の事前検査: pad_to が全テキスト(self と reader、train と test)の最大長以上か
        items = [(r.neu_text, "self") for r in [*test_rows, *train_rows]]
        items += [(r.aff_text, "self") for r in [*test_rows, *train_rows]]
        items += [(r.aff_text, "reader") for r in train_rows]
        numerics_report = engine.validate_numerics(items)
        run.log("numerics", json.dumps(numerics_report, ensure_ascii=False))
        run.write_json("numerics.json", numerics_report)

        if run_kind == "dry_run":
            run.log("dry_run", "S2 と clean の再計算のみ(P1、P2、S1、S3 は計算しない)")
            check = collect_dry_run(engine, test_rows, log)
            run.write_json(
                "s2_check.json",
                {**check, "spec_sha256": spec_ref_sha, "numerics": numerics_report},
            )
            _write_calls(run, log)
            run.write_json("engine_info.json", engine.model_info())
            run.finish(
                "completed",
                protection_check=run.protection_probe(),
                negative_result_saved=True,
                scientific_verdict=None,
                notes="dry_run: τ の測定のみ。科学的判定は行わない",
            )
            return run.out_dir

        donors = donor_assignment(
            [r.pair_id for r in test_rows],
            spec["conditions"]["s1"]["k"],
            spec["conditions"]["s1"]["seed"],
        )
        run.write_json("donors.json", {"seed": spec["conditions"]["s1"]["seed"], "donors": donors})
        dirs = fit_directions(engine, train_rows, train_df, _spec_with_base(spec, exp), log)
        np_path = run.output_path("directions.npz")
        np.savez(
            np_path,
            d_v=dirs["d"]["V"],
            d_a=dirs["d"]["A"],
            h_std=np.array([dirs["h_std"]["V"], dirs["h_std"]["A"]]),
        )
        run.register_output("directions.npz")
        raw = collect_full(engine, test_rows, donors, dirs, spec, log)
        stats = compute_statistics(raw, spec, int(u0_cfg["stats"]["permutation"]["min_b_perm"]))
        tau = cfg["upstream"].get("s2_tolerance")
        tau = None if cfgmod.is_pending(tau) else float(tau)
        gn2 = cfg["upstream"].get("gn2_criteria")
        gn2 = None if cfgmod.is_pending(gn2) else dict(gn2)
        gates_ = evaluate_gates(
            stats, raw, tolerance=tau, gn2_criteria=gn2, split_matches_reference=matches
        )
        verdict = derive_verdict(gates_, "success")
        model_name = f"{spec['model']['family']}_{spec['model']['variant']}"
        table = build_results_table(stats, run_id=run.run_id, model=model_name)
        summary = build_summary(
            stats,
            gates_,
            verdict,
            run_id=run.run_id,
            spec_ref={"path": args.config, "sha256": spec_ref_sha},
            model=model_name,
            s2_check=s2_identity_check(raw, tau),
        )
        run.write_csv("results_table.csv", table)
        run.write_json("summary.json", summary)
        _write_calls(run, log)
        run.write_json("engine_info.json", engine.model_info())
        gates.assert_negative_result_saved(run, ("results_table.csv", "summary.json"))
        manifest = run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict=verdict["verdict"],
            extra={"s1_donors_file": "donors.json", "determinism": gates.determinism_record()},
        )
        if manifest["execution_status"] == "success" and run_kind == "production":
            _write_verdict_file(run, summary, spec_ref_sha, args.config)
    return run.out_dir


def _spec_with_base(spec: dict[str, Any], exp: dict[str, Any]) -> dict[str, Any]:
    return {**spec, "control_seed_base": exp.get("control_seed_base", 42)}


def _write_calls(run: runs.U0Run, log: CallLog) -> None:
    run.write_csv("records.csv", log.frame())
    p = run.output_path("raw_va.npz")
    np.savez_compressed(p, mean_log_likelihood=log.array())
    run.register_output("raw_va.npz")


def _write_verdict_file(run: runs.U0Run, summary, spec_sha: str, config_path: str) -> None:
    """manifest.json の確定後に書く(source_manifest_sha256 に manifest のハッシュが必要なため)。"""
    out = run.out_dir
    doc = build_g2_verdict(
        summary,
        run_id=run.run_id,
        manifest_sha256=_sha_file(out / "manifest.json"),
        results_sha256=_sha_file(out / "results_table.csv"),
        summary_sha256=_sha_file(out / "summary.json"),
        spec_ref={"path": config_path, "sha256": spec_sha},
        created_at=runs.now_utc(),
    )
    run.write_json("g2_verdict.json", doc)


def um_load_dataset(spec: dict[str, Any]) -> pd.DataFrame:
    from affective_empathy_eval.data import load_v3_matched_pair_table

    return load_v3_matched_pair_table(str(PROJECT_ROOT / spec["data"]["dataset_path"]))


def build_engine(cfg: dict[str, Any]):
    """実機の Engine。GPU とモデルを使う(テストからは呼ばない)。"""
    import u0_multimodel as umm

    from affective_empathy_eval.models.registry import get_registry

    spec, rt = cfg["spec"], cfg["runtime"]
    registry = get_registry(
        str(PROJECT_ROOT / spec["model"]["models_config"]), spec["model"]["model_set"]
    )
    fam = registry.get_family(spec["model"]["family"])
    model_id = fam.get_model_spec(spec["model"]["variant"]).model_id
    bundle = um.load_pinned_model(
        model_id, rt["device"], models_config=str(PROJECT_ROOT / spec["model"]["models_config"])
    )
    return umm.FormatAwareHFEngine(
        bundle,
        layer=spec["site"]["layer"],
        batch_size=int(rt["batch_size"]),
        numerics=um.Numerics.from_spec(spec),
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
        gates.enforce(cfg, args.run_kind, args.approval_ref)  # 出力先の確保・モデルの読込の前に拒否
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        out = execute(
            cfg,
            args,
            engine=SyntheticEngine(numerics=um.Numerics.from_spec(cfg["spec"])),
            df=synthetic_frame(),
        )
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
