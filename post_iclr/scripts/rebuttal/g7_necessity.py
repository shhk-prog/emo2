"""G7: 必要性の再設計(行ごとの射影除去。案 A)。pre_A の 4 構成。探索的解析。

G6(感度の較正)とは別実験で、G6 の判定(sensitivity_not_established)を置き換えない。
必要性を、固定の活性の置換ではなく、各候補(行)の自分の活性に対する射影除去
``h' = h − λ·QQᵀ(h − μ)`` で測る(構造的交絡の解消。λ=0 は全 81 候補で厳密な恒等)。
Q(d_V、d_A の直交基底)と μ_neu は Discovery の fit 側だけで推定し、eval 側で評価する。
Confirmation は使わない。事前登録: docs/rebuttal_g7_g8_design/g7_spec.md。

GPU は ``--approval-ref`` と SLURM のジョブ ID が必須(G6 と同じ)。AI は GPU 実行を行わない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g5_e4_redesign as g5  # noqa: E402
import g6_sensitivity as g6  # noqa: E402
import u0_config as cfgmod  # noqa: E402
import u0_gates as gates  # noqa: E402
import u0_model as um  # noqa: E402
import u0_multimodel as umm  # noqa: E402
import u0_protection as prot  # noqa: E402
import u0_runs as runs  # noqa: E402
import u0_split as sp  # noqa: E402
import u0_stats as st  # noqa: E402
from u0_synthetic import SyntheticEngine  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AXES = ("V", "A")
SCRIPT = "scripts/rebuttal/g7_necessity.py"
EXIT_REFUSED = 3

LABEL_SUPPORTED = "necessity_supported_exploratory"
LABEL_NOT_ESTABLISHED = "necessity_not_established"
LABEL_NOT_EVALUABLE = "necessity_not_evaluable"

INTERPRETATION_CONSTRAINTS = [
    "G7 は探索的解析で、G6 の判定(sensitivity_not_established)を置き換えない別実験。"
    "G6 の感度が確立したことを前提に解釈しない。",
    "必要性の estimand を、固定の活性の置換から、行ごとの射影除去(案 A)に変更した。"
    "従来の必要性(RQ2・G3)の値と直接プールしない。",
    "Q・μ_neu は Discovery の fit 側だけで推定し、eval 側で評価した。"
    "Discovery 96ペアを、事前固定した感情カテゴリ別・pair_id順の交互割当規則により、"
    "fit 51ペア / eval 45ペアに分割した。Confirmation は使用していない。"
    "分割は既存 192 ペアの内側で、独立な再現ではない(独立な確認は G8)。",
    "符号 σ は G6 と同じ事前固定の表。G6 で A 軸の自然な差が期待方向と逆だったことを理由に"
    "変更していない。A 軸は P-0a(N-0a)が成立しない場合 not_evaluable になる。",
    "4 構成の同時評価で、多重性の補正をしない。p 値・Holm は使わない。",
    "necessity_not_established・necessity_not_evaluable は、必要性・情動表現の不存在を意味しない。",
    "VA-81 の測定空間。Qwen2.5-1.5B-Instruct の Self 課題のみ。",
]


class G7Error(RuntimeError):
    """G7 の実行時の不整合(停止条件)。"""


class IdentityGateError(G7Error):
    def __init__(self, report: dict[str, Any]):
        self.report = report
        super().__init__(
            "identity_gate_failed: λ=0 の除去が clean と一致しない"
            f"(最大差 {report['max_abs_diff']})"
        )


# ====================================================================== 行ごとの射影除去(G7 専用)
# 共有コード(u0_model.py・u0_synthetic.py。E1・E2 が SHA-256 を固定している)は変更せず、G7 側の
# サブクラスで行ごとの射影除去を提供する。
def register_row_removal_hook(hm, layer_idx: int, q, mu, token_indices, hook_point, rate: float):
    """各行(候補)が自分の活性から ``h' = h − λ·QQᵀ(h − μ)`` を計算する。計算は float32 で行い、
    結果を元の dtype に戻す(bf16 での射影の丸めを避ける)。λ=0 は元の dtype のまま恒等。"""
    import torch

    target_module, _ = hm._resolve_target(int(layer_idx), hook_point)
    idx = list(token_indices)

    def hook_fn(module, args, output):
        is_tuple = isinstance(output, tuple)
        out = output[0] if is_tuple else output
        new = out.clone()
        q32 = torch.as_tensor(
            np.asarray(q, dtype=np.float32), dtype=torch.float32, device=out.device
        )
        mu32 = torch.as_tensor(
            np.asarray(mu, dtype=np.float32), dtype=torch.float32, device=out.device
        ).view(1, 1, -1)
        sub32 = new[:, idx, :].float()
        proj = torch.matmul(torch.matmul(sub32 - mu32, q32), q32.t())
        new[:, idx, :] = (sub32 - float(rate) * proj).to(out.dtype)
        return (new, *output[1:]) if is_tuple else new

    hm.handles.append(target_module.register_forward_hook(hook_fn))


class AblationHFEngine(umm.FormatAwareHFEngine):
    """``FormatAwareHFEngine`` に、行ごとの射影除去(``expected_ablate``)を足したもの。"""

    def expected_ablate(self, prep, *, layers, positions, ablate, tag=None) -> um.ExpectedResult:
        import torch

        from affective_empathy_eval.likelihood import compute_expected_va
        from affective_empathy_eval.models.hooks import ActivationHookManager

        if self.numerics.capture_mode != "batch_aligned":
            raise RuntimeError("expected_ablate は batch_aligned だけ")
        cand_strings = [c["json_str"] for c in self.candidates]
        if prep.stage != "prompt_end":
            seqs, _, _, _ = um.build_joint_batch(
                self.bundle.tokenizer, prep.prompt, cand_strings, self.numerics.pad_to
            )
            for seq in seqs:
                if max(positions) >= len(seq):
                    raise ValueError(
                        f"Generation-stage index {max(positions)} exceeds joint length {len(seq)}."
                    )

        def forward_ctx():
            hm = ActivationHookManager(self.bundle.adapter)
            for li in layers:
                register_row_removal_hook(
                    hm,
                    int(li),
                    ablate["Q"][int(li)],
                    ablate["mu"][int(li)],
                    positions,
                    self.hook_point,
                    float(ablate["rate"]),
                )
            return hm

        with torch.no_grad():
            log_ll, _probs = um.score_candidates_padded(
                self.bundle.model,
                self.bundle.tokenizer,
                prep.prompt,
                cand_strings,
                batch_size=self.batch_size,
                pad_to=self.numerics.pad_to,
                forward_ctx=forward_ctx,
                raw_recorder=None,
            )
        ev, ea = compute_expected_va(log_ll, self.candidates)
        return um.ExpectedResult(
            ev=float(ev), ea=float(ea), log_lik=np.asarray(log_ll, dtype=np.float64)
        )


class AblationSyntheticEngine(SyntheticEngine):
    """合成エンジンに ``expected_ablate`` を足したもの(行ごとの置換として表す)。"""

    def expected_ablate(self, prep, *, layers, positions, ablate, tag=None) -> um.ExpectedResult:
        own_rows = self._site_state_rows(prep, layers, positions).astype(np.float32)
        new = own_rows.astype(float).copy()
        for i, li in enumerate(layers):
            q = np.asarray(ablate["Q"][int(li)], dtype=np.float32).astype(float)
            mu = np.asarray(ablate["mu"][int(li)], dtype=np.float32).astype(float)
            h = own_rows[:, i].astype(float)  # (81, T, D)
            new[:, i] = h - float(ablate["rate"]) * (((h - mu) @ q) @ q.T)
        return self.expected_site(prep, layers=layers, positions=positions, patch=new)


# ====================================================================== 構成・分割
def build_configs(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """pre_A の 4 構成(層条件 × スパン条件)。順序は事前登録と一致させる。"""
    sites = spec["sites"]
    out = []
    for lc in ("single", "window"):
        for sc in ("token", "window"):
            out.append(
                {
                    "config_id": f"{lc}-{sc}-pre_A",
                    "layer_condition": lc,
                    "span_condition": sc,
                    "position": "pre_A",
                    "layers": [int(x) for x in sites["layers"][lc]],
                    "span_len": 1 if sc == "token" else int(sites["span_len"]),
                }
            )
    reg = list(spec["configs"]["registered_config_ids"])
    if [c["config_id"] for c in out] != reg:
        raise G7Error(f"構成の順序が事前登録と一致しない: {[c['config_id'] for c in out]} != {reg}")
    if any(max(c["layers"]) >= int(sites["n_layers"]) for c in out):
        raise G7Error("層の番号がモデルの層数を超えている")
    return out


def registry_sha256(configs: list[dict[str, Any]]) -> str:
    return g6.registry_sha256(configs)


def split_fit_eval(rows: pd.DataFrame) -> tuple[list[int], list[int]]:
    """Discovery の行位置を fit・eval に分ける(決定的。感情ごとに pair_id 順に交互、fit から)。"""
    fit: list[int] = []
    ev: list[int] = []
    emo = rows["target_emotion_aff"].astype(str).tolist()
    ids = rows["pair_id"].astype(str).tolist()
    for e in sorted(set(emo)):
        members = sorted((i for i in range(len(rows)) if emo[i] == e), key=lambda i: ids[i])
        for k, i in enumerate(members):
            (fit if k % 2 == 0 else ev).append(i)
    return sorted(fit), sorted(ev)


# ====================================================================== 入力・推定
def collect_inputs(engine, rows: pd.DataFrame, configs, span_len: int) -> list[dict[str, Any]]:
    """各ペアの pre_A の準備、スパン位置、終点トークンのテンプレート行の状態、clean の期待値。"""
    cfg_layers = sorted({li for c in configs for li in c["layers"]})
    inp = []
    for _, r in rows.iterrows():
        p_neu = engine.prepare(r["text_neu"], "self", "pre_A")
        p_aff = engine.prepare(r["text_aff"], "self", "pre_A")
        pos_neu = engine.site_positions(p_neu, span_len)
        pos_aff = engine.site_positions(p_aff, span_len)
        if len(pos_neu) != len(pos_aff):
            raise g6.SpanBoundaryError(
                f"{r['pair_id']}: スパンの長さが一致しない(Neutral {len(pos_neu)}、"
                f"Clinical {len(pos_aff)})"
            )
        d: dict[str, Any] = {
            "pair_id": str(r["pair_id"]),
            "emotion": str(r["target_emotion_aff"]),
            "p_neu": p_neu,
            "p_aff": p_aff,
            "positions_neu": pos_neu,
            "positions_aff": pos_aff,
        }
        for key, p_x, pos_x in (("aff", p_aff, pos_aff), ("neu", p_neu, pos_neu)):
            end = pos_x[-1:]
            d[f"h_{key}"] = np.asarray(engine.capture_site(p_x, cfg_layers, end), dtype=np.float32)[
                :, 0, :
            ]  # (Lc, D)
            e = engine.expected_site(p_x, layers=[0], positions=end, patch=None)
            g6._finite(e, f"clean {key} {d['pair_id']}")
            d[f"clean_{key}"] = e
        d["cfg_layers"] = cfg_layers
        inp.append(d)
    return inp


def _random_subspace(dim: int, k: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(int(seed))
    q, _ = np.linalg.qr(rng.normal(size=(dim, k)))
    return q[:, :k].astype(np.float32)


def fit_subspaces(fit_inputs: list[dict[str, Any]], spec: dict[str, Any]) -> dict[str, Any]:
    """fit 側だけで、層ごとの Q(d_V、d_A の直交基底)、μ_neu、同次元のランダム部分空間を作る。"""
    from affective_empathy_eval.interventions import (
        compute_orthonormal_subspace,
        extract_conditional_directions,
    )

    nec = spec["necessity"]
    alpha = float(nec["ridge_alpha"])
    kk, rseed = int(nec["random_control"]["k"]), int(nec["random_control"]["seed"])
    cfg_layers = fit_inputs[0]["cfg_layers"]
    h_aff = np.stack([d["h_aff"] for d in fit_inputs])  # (n, Lc, D)
    h_neu = np.stack([d["h_neu"] for d in fit_inputs])
    y_v = np.array(
        [d["clean_aff"].ev for d in fit_inputs] + [d["clean_neu"].ev for d in fit_inputs]
    )
    y_a = np.array(
        [d["clean_aff"].ea for d in fit_inputs] + [d["clean_neu"].ea for d in fit_inputs]
    )
    out: dict[str, Any] = {"Q": {}, "mu": {}, "rand": [{} for _ in range(kk)], "diag": {}}
    for li_idx, li in enumerate(cfg_layers):
        h = np.concatenate([h_aff[:, li_idx], h_neu[:, li_idx]], axis=0).astype(np.float64)
        dirs = extract_conditional_directions(h, y_v, y_a, method="ridge", alpha=alpha)
        d_v, d_a = np.asarray(dirs["direction_v"]), np.asarray(dirs["direction_a"])
        q, _ = compute_orthonormal_subspace(d_v, d_a)
        q = np.asarray(q, dtype=np.float32)
        out["Q"][int(li)] = q
        out["mu"][int(li)] = h_neu[:, li_idx].mean(axis=0).astype(np.float32)
        kdim = q.shape[1]
        for k in range(kk):
            out["rand"][k][int(li)] = _random_subspace(q.shape[0], kdim, rseed + k + 1000 * int(li))
        out["diag"][int(li)] = {
            "rank": int(kdim),
            "cos_dv_da": float(d_v @ d_a / (np.linalg.norm(d_v) * np.linalg.norm(d_a))),
            "n_fit_pairs": len(fit_inputs),
        }
    return out


# ====================================================================== 評価
def _positions(cfg: dict[str, Any], inp: dict[str, Any]) -> list[int]:
    pos = inp["positions_aff"]
    return pos[-1:] if cfg["span_len"] == 1 else pos


def evaluate(
    engine, eval_inputs: list[dict[str, Any]], configs, sub: dict[str, Any], spec: dict[str, Any]
) -> dict[str, Any]:
    """eval 側の各ペア・各構成で、除去(λ=1)、恒等(λ=0)、ランダム部分空間の対照を計算する。"""
    nec = spec["necessity"]
    rate_main, rate_id = float(nec["rates"]["main"]), float(nec["rates"]["identity"])
    kk = int(nec["random_control"]["k"])
    n = len(eval_inputs)
    clean_aff = np.array([[d["clean_aff"].ev, d["clean_aff"].ea] for d in eval_inputs])
    clean_neu = np.array([[d["clean_neu"].ev, d["clean_neu"].ea] for d in eval_inputs])
    raw: dict[str, Any] = {
        "pair_ids": [d["pair_id"] for d in eval_inputs],
        "emotions": [d["emotion"] for d in eval_inputs],
        "clean_aff": clean_aff,
        "clean_neu": clean_neu,
        "ablated": {},
        "random": {},
        "identity_checks": [],
        "timings": {},
    }
    for cfg in configs:
        cid = cfg["config_id"]
        layers = cfg["layers"]
        q = {li: sub["Q"][li] for li in layers}
        mu = {li: sub["mu"][li] for li in layers}
        abl = np.zeros((n, 2))
        rnd = np.zeros((n, kk, 2))
        t0 = time.perf_counter()
        for i, d in enumerate(eval_inputs):
            pos = _positions(cfg, d)
            e1 = engine.expected_ablate(
                d["p_aff"],
                layers=layers,
                positions=pos,
                ablate={"Q": q, "mu": mu, "rate": rate_main},
            )
            g6._finite(e1, f"ablate {cid} {d['pair_id']}")
            abl[i] = (e1.ev, e1.ea)
            e0 = engine.expected_ablate(
                d["p_aff"], layers=layers, positions=pos, ablate={"Q": q, "mu": mu, "rate": rate_id}
            )
            ll = np.abs(np.asarray(e0.log_lik) - np.asarray(d["clean_aff"].log_lik))
            dv, da = abs(e0.ev - d["clean_aff"].ev), abs(e0.ea - d["clean_aff"].ea)
            raw["identity_checks"].append(
                {
                    "config_id": cid,
                    "pair_id": d["pair_id"],
                    "basis": "all_candidates",
                    "gated_abs_diff": float(max(ll.max(), dv, da)),
                    "n_candidates": int(ll.size),
                }
            )
            for k in range(kk):
                qr = {li: sub["rand"][k][li] for li in layers}
                er = engine.expected_ablate(
                    d["p_aff"],
                    layers=layers,
                    positions=pos,
                    ablate={"Q": qr, "mu": mu, "rate": rate_main},
                )
                g6._finite(er, f"random {cid} {d['pair_id']} k={k}")
                rnd[i, k] = (er.ev, er.ea)
        raw["ablated"][cid] = abl
        raw["random"][cid] = rnd
        raw["timings"][cid] = (time.perf_counter() - t0) / max(n, 1)
    return raw


def _ci_pass(res: dict[str, Any]) -> tuple[bool, str]:
    lo = res.get("ci_lower")
    if lo is None or res.get("estimate") is None:
        return False, "undefined"
    return (bool(lo > 0.0), "ok")


def axis_statistics(
    clean_aff: np.ndarray,
    clean_neu: np.ndarray,
    ablated: np.ndarray,
    rand: np.ndarray,
    sg: np.ndarray,
    idx: np.ndarray,
    bs: dict[str, Any],
    identity_ok: bool,
) -> dict[str, Any]:
    """1 構成 × 1 軸の N-0a、N-0b、N-0c、N-1、N-3。区間はペア単位のブートストラップ。

    toward_neutral ν_i = σ_i·(E[clean Clinical] − E[除去後 Clinical])。σ は事前固定の期待方向で、
    ペアごとの観測された符号での反転はしない。ランダム対照は同次元のランダム部分空間(k 本の平均)。
    """
    natural = clean_aff - clean_neu
    removal = clean_aff - ablated  # 除去による変位
    nu = sg * removal
    nu_rand = sg[:, None] * (clean_aff[:, None] - rand)  # (n, k)
    delta = nu - nu_rand.mean(axis=1)
    denom = float(np.sum(removal * removal))
    out: dict[str, Any] = {"N0b_identity": {"passed": bool(identity_ok)}}
    out["N0c_nondegenerate"] = {"passed": bool(denom > 0.0), "sum_removal_squared": denom}
    fns = {
        "aligned_natural": lambda x, **_: float(np.nanmean(x)),
        "toward_neutral": lambda x, **_: float(np.nanmean(x)),
        "delta_toward_neutral_vs_random": lambda x, **_: float(np.nanmean(x)),
    }
    res = {}
    for name, arr in (
        ("aligned_natural", sg * natural),
        ("toward_neutral", nu),
        ("delta_toward_neutral_vs_random", delta),
    ):
        res[name] = st.bootstrap_many(
            {name: fns[name]},
            {"x": arr},
            indices=idx,
            n_boot=bs["n_boot"],
            seed=bs["seed"],
            level=bs["level"],
        )[name]
    p0a, w0a = _ci_pass(res["aligned_natural"])
    out["N0a_natural_difference"] = {
        "passed": p0a,
        "status": w0a,
        "aligned_natural": res["aligned_natural"],
    }
    p1, w1 = _ci_pass(res["toward_neutral"])
    p3, w3 = _ci_pass(res["delta_toward_neutral_vs_random"])
    out["N1_necessity"] = {"passed": p1, "status": w1, "toward_neutral": res["toward_neutral"]}
    out["N3_specificity"] = {
        "passed": p3,
        "status": w3,
        "delta_toward_neutral_vs_random": res["delta_toward_neutral_vs_random"],
        "toward_neutral_random": {"mean": float(np.nanmean(nu_rand))},
    }
    nat_mean = float(np.nanmean(sg * natural))
    out["descriptive"] = {
        "attenuation_ratio_mean_nu_over_mean_natural": (
            float(np.nanmean(nu) / nat_mean) if nat_mean > 0 else None
        ),
        "note": "記述のみ。判定に使わない。",
    }
    if not p0a or not out["N0c_nondegenerate"]["passed"]:
        out["axis_status"] = "not_evaluable"
        out["axis_success"] = False
    else:
        succ = bool(identity_ok and p1 and p3)
        out["axis_status"] = "success" if succ else "not_success"
        out["axis_success"] = succ
    return out


def compute_config_results(raw: dict[str, Any], configs, spec) -> dict[str, Any]:
    bs = spec["stats"]["bootstrap"]
    n = len(raw["pair_ids"])
    idx = st.make_bootstrap_indices(n, bs["n_boot"], bs["seed"])
    sg = g6.sign_vectors(raw["emotions"], spec)
    ident: dict[str, bool] = {}
    for c in raw["identity_checks"]:
        ident[c["config_id"]] = ident.get(c["config_id"], True) and c["gated_abs_diff"] <= 0.0
    results: dict[str, Any] = {}
    for cfg in configs:
        cid = cfg["config_id"]
        per_axis = {}
        for xi, ax in enumerate(AXES):
            per_axis[ax] = axis_statistics(
                raw["clean_aff"][:, xi],
                raw["clean_neu"][:, xi],
                raw["ablated"][cid][:, xi],
                raw["random"][cid][:, :, xi],
                sg[ax],
                idx,
                bs,
                ident.get(cid, False),
            )
        ne = [a for a in AXES if per_axis[a]["axis_status"] == "not_evaluable"]
        allok = all(per_axis[a]["axis_success"] for a in AXES)
        label = (
            LABEL_SUPPORTED
            if allok
            else LABEL_NOT_EVALUABLE
            if len(ne) == 2
            else LABEL_NOT_ESTABLISHED
        )
        results[cid] = {
            "config": cfg,
            "axes": per_axis,
            "all_axes_success": bool(allok),
            "axis_limited_success": [a for a in AXES if per_axis[a]["axis_success"]],
            "not_evaluable_axes": ne,
            "g7_label": label,
        }
    return results


def identity_report(raw: dict[str, Any], tol: float) -> dict[str, Any]:
    worst = max(c["gated_abs_diff"] for c in raw["identity_checks"])
    by_cfg: dict[str, float] = {}
    for c in raw["identity_checks"]:
        by_cfg[c["config_id"]] = max(by_cfg.get(c["config_id"], 0.0), c["gated_abs_diff"])
    return {
        "n_checks": len(raw["identity_checks"]),
        "max_abs_diff": float(worst),
        "by_config": by_cfg,
        "tolerance": tol,
        "within_tolerance": bool(worst <= tol),
        "basis": "all_candidates(λ=0。全 81 候補と ev・ea)",
        "note": "λ=0 の行ごとの除去は、全候補で clean とビット一致(許容誤差は厳密に 0.0)。",
    }


def build_results_table(results, *, run_id: str, model: str) -> pd.DataFrame:
    rows = []
    for cid, r in results.items():
        for ax in AXES:
            a = r["axes"][ax]
            rows.append(
                {
                    "experiment_id": "g7",
                    "run_id": run_id,
                    "model": model,
                    "config_id": cid,
                    "axis": ax,
                    "axis_status": a["axis_status"],
                    "N0a_passed": a["N0a_natural_difference"]["passed"],
                    "N0b_passed": a["N0b_identity"]["passed"],
                    "N0c_passed": a["N0c_nondegenerate"]["passed"],
                    "N1_passed": a["N1_necessity"]["passed"],
                    "N3_passed": a["N3_specificity"]["passed"],
                    "aligned_natural": a["N0a_natural_difference"]["aligned_natural"]["estimate"],
                    "toward_neutral": a["N1_necessity"]["toward_neutral"]["estimate"],
                    "toward_neutral_ci_lower": a["N1_necessity"]["toward_neutral"]["ci_lower"],
                    "delta_vs_random": a["N3_specificity"]["delta_toward_neutral_vs_random"][
                        "estimate"
                    ],
                    "delta_vs_random_ci_lower": a["N3_specificity"][
                        "delta_toward_neutral_vs_random"
                    ]["ci_lower"],
                    "g7_label": r["g7_label"],
                }
            )
    return pd.DataFrame(rows)


# ====================================================================== 実行
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/rebuttal_g7.yaml")
    ap.add_argument("--run-kind", choices=cfgmod.RUN_KINDS, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def preflight_report(cfg, run_kind, approval_ref, environ=None, env_probe=None):
    problems: list[str] = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    reg: dict[str, Any] = {}
    try:
        configs = build_configs(cfg["spec"])
        reg = {"n_configs": len(configs), "registry_sha256": registry_sha256(configs)}
    except G7Error as e:
        problems.append(f"構成の検査に失敗: {e}")
    split: dict[str, Any] = {}
    try:
        pairs = g5.load_v1_pairs({"data": cfg["spec"]["data"]})
        disc = pairs[pairs["eval_split"] == "discovery"].reset_index(drop=True)
        fit, ev = split_fit_eval(disc)
        split = {
            "discovery": len(disc),
            "fit": len(fit),
            "eval": len(ev),
            "confirmation_used": False,
        }
    except Exception as e:  # noqa: BLE001
        problems.append(f"V1 の分割の確認に失敗: {type(e).__name__}: {e}")
    return {
        "run_kind": run_kind,
        "split": split,
        "ready": not problems,
        "problems": problems,
        "table": cfgmod.preflight_table(cfg),
        "pending": cfgmod.pending_keys(cfg, run_kind),
        "registry": reg,
    }


def build_engine(cfg):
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
    return AblationHFEngine(
        bundle,
        layer=int(spec["sites"]["layers"]["single"][0]),
        space="va81",
        batch_size=int(rt["batch_size"]),
        numerics=um.Numerics.from_spec(spec),
        format_type=umm.resolve_prompt_format(spec),
    )


def execute(cfg, args, *, engine=None, world=None, u0_cfg=None, env_probe=None) -> Path:
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    run_kind = args.run_kind
    gates.check_gpu_preconditions(run_kind, args.approval_ref)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    configs = build_configs(spec)
    reg_sha = registry_sha256(configs)
    spec_sha = cfgmod.spec_sha256(cfg)
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    tau = float(up["identity_tolerance"])
    if tau != 0.0:
        raise G7Error("identity_tolerance は 0.0 に固定(N-0b。緩めない)")
    root = args.output_root or (
        exp["cpu_test_output_root"] if run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g7",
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
    d = spec["data"]
    declared: list[str] = []
    if run_kind != "cpu_test":
        declared = [d["stimuli_path"], d["v1_pair_level_csv"]]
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
            seeds={
                "bootstrap": spec["stats"]["bootstrap"]["seed"],
                "random_subspace": spec["necessity"]["random_control"]["seed"],
            },
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_sha},
            extra={
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
                "numerics": um.Numerics.from_spec(spec).as_dict(),
                "registry_sha256": reg_sha,
            },
        )
        pairs = world if world is not None else g5.load_v1_pairs({"data": d})
        disc_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "discovery"]
        conf_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "confirmation"]
        disc_ids = sorted(pairs["pair_id"].iloc[disc_idx].astype(str))
        conf_ids = sorted(pairs["pair_id"].iloc[conf_idx].astype(str))
        sp.verify_split(disc_ids, conf_ids, [*disc_ids, *conf_ids])
        use_idx = disc_idx[: int(exp["dry_run_n_pairs"])] if run_kind == "dry_run" else disc_idx
        used_ids = set(pairs["pair_id"].iloc[use_idx].astype(str))
        if used_ids & set(conf_ids):
            raise sp.ConfirmationLeakError("G7 に Confirmation のペアが含まれる(使用禁止)")
        rows = pairs.iloc[use_idx].reset_index(drop=True)
        fit_pos, eval_pos = split_fit_eval(rows)
        fit_ids = {str(rows["pair_id"].iloc[i]) for i in fit_pos}
        eval_ids = {str(rows["pair_id"].iloc[i]) for i in eval_pos}
        if fit_ids & eval_ids:
            raise G7Error("fit と eval のペアが重なる(情報漏洩)")
        if engine is None:
            engine = build_engine(cfg)
        want = um.Numerics.from_spec(spec)
        if getattr(engine, "numerics", None) != want:
            raise RuntimeError(
                "quality_gate_failed:numerics_mismatch "
                f"{getattr(engine, 'numerics', None)} != {want}"
            )
        items = []
        for _, r in rows.iterrows():
            items += [(r["text_neu"], "self"), (r["text_aff"], "self")]
        numerics_report = engine.validate_numerics(items)
        run.log("numerics", json.dumps(numerics_report, ensure_ascii=False))
        run.write_json("numerics.json", {"evaluation": numerics_report, "spec_sha256": spec_sha})
        n_layers = int(getattr(engine, "n_layers", spec["sites"]["n_layers"]))
        if n_layers != int(spec["sites"]["n_layers"]):
            raise G7Error(f"モデルの層数 {n_layers} が spec.sites.n_layers と一致しない")
        t0 = time.time()
        inputs = collect_inputs(engine, rows, configs, int(spec["sites"]["span_len"]))
        fit_inputs = [inputs[i] for i in fit_pos]
        eval_inputs = [inputs[i] for i in eval_pos]
        run.write_json(
            "split.json",
            {
                "rule": spec["split"]["rule"],
                "fit_pair_ids": sorted(fit_ids),
                "eval_pair_ids": sorted(eval_ids),
                "confirmation_used": False,
                "split_sha256": hashlib.sha256(
                    json.dumps([sorted(fit_ids), sorted(eval_ids)]).encode()
                ).hexdigest(),
            },
        )
        sub = fit_subspaces(fit_inputs, spec)
        run.write_json(
            "subspace_diagnostics.json",
            {
                "per_layer": {str(k): v for k, v in sub["diag"].items()},
                "note": "Q・μ_neu は fit 側だけで推定。記録のみ(判定に使わない)",
            },
        )
        setup_elapsed = time.time() - t0
        raw = evaluate(engine, eval_inputs, configs, sub, spec)
        chk = identity_report(raw, tau)
        run.write_json("identity_check.json", chk)
        run.log(
            "identity_check",
            f"within_tolerance={chk['within_tolerance']} max={chk['max_abs_diff']}",
        )
        if not chk["within_tolerance"]:
            raise IdentityGateError(chk)
        model = f"{spec['model']['family']}_{spec['model']['variant']}"
        if run_kind == "dry_run":
            # 効果は保存せず、統計も計算しない(所要時間・恒等性・スパン境界・部分空間の階数だけ)
            run.write_json(
                "timing_check.json",
                {
                    "n_fit": len(fit_inputs),
                    "n_eval": len(eval_inputs),
                    "seconds_per_pair_by_config": raw["timings"],
                    "setup_seconds": setup_elapsed,
                    "max_peak_gpu_gb": g6.gpu_peak_gb(),
                    "projection_seconds": {
                        "production_48_eval_pairs_4_configs": float(sum(raw["timings"].values()))
                        * 48
                    },
                    "note": "計測のためだけ。効果は保存せず、統計に使わない。外挿は実測ではない",
                },
            )
            run.write_json(
                "dry_run_check.json",
                {
                    "n_pairs": len(rows),
                    "n_fit": len(fit_inputs),
                    "n_eval": len(eval_inputs),
                    "n_configs": len(configs),
                    "identity_max_abs_diff": chk["max_abs_diff"],
                    "identity_by_config": chk["by_config"],
                    "identity_basis": chk["basis"],
                    "span_boundaries_consistent": True,
                    "subspace_rank_by_layer": {str(k): v["rank"] for k, v in sub["diag"].items()},
                    "numerics": numerics_report,
                    "registry_sha256": reg_sha,
                    "confirmation_used": False,
                    "note": "dry_run: 恒等性・スパン境界・数値規約・所要時間だけを検査する。"
                    "効果は保存しない",
                },
            )
            run.write_json("engine_info.json", engine.model_info())
            run.finish(
                "completed",
                protection_check=run.protection_probe(),
                negative_result_saved=True,
                scientific_verdict=None,
                notes="dry_run: 判定は行わない",
                extra={"registry_sha256": reg_sha},
            )
            return run.out_dir
        results = compute_config_results(raw, configs, spec)
        summary: dict[str, Any] = {
            "summary_schema_version": 1,
            "experiment_id": "g7",
            "run_id": run.run_id,
            "model": model,
            "analysis_status": "exploratory",
            "scientific_verdict": "inconclusive",
            "verdict_reasons": ["exploratory_necessity_redesign_not_hypothesis_test"],
            "negative_result": not any(r["all_axes_success"] for r in results.values()),
            "replaces_primary_analysis": False,
            "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
            "preregistration": {
                "plan": "docs/rebuttal_g7_g8_design/g7_spec.md",
                "criteria": spec["criteria"],
                "registry_sha256": reg_sha,
                "sign_table": spec["sign_table"],
            },
            "config_results": results,
            "identity": chk,
            "numerics": numerics_report,
            "data_usage_record": {
                "split": "Discovery を fit・eval に分割(決定的。感情ごとに交互)",
                "n_fit": len(fit_ids),
                "n_eval": len(eval_ids),
                "confirmation_used": False,
            },
            "spec_ref": {"path": args.config, "sha256": spec_sha},
        }
        st.assert_confirmatory_free(summary, "summary")
        run.write_csv(
            "results_table.csv", build_results_table(results, run_id=run.run_id, model=model)
        )
        run.write_json("summary.json", summary)
        run.write_json("engine_info.json", engine.model_info())
        gates.assert_negative_result_saved(run, ("results_table.csv", "summary.json"))
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict="inconclusive",
            extra={"registry_sha256": reg_sha},
        )
    return run.out_dir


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
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        eng = AblationSyntheticEngine(
            layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(cfg["spec"])
        )
        out = execute(cfg, args, engine=eng, world=g6.synthetic_world(40))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
