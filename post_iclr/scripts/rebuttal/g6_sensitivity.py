"""G6(陽性対照・検出感度の再校正): 同一タスク内の donor 状態の置換を、12 構成で評価する。

仕様(承認済み): ``docs/rebuttal_g6_recalibration/implementation_plan_v2.md``(2026-11-18)。
基準は ``configs/rebuttal_g6.yaml`` の ``spec`` に転記済みで、結果を見て変更しない。

- 12 構成 = 位置(prompt_end / pre_V / pre_A)× 層条件(単一層 L20 / 窓 L18〜L22)× スパン条件
  (単一トークン / 終点整列窓 8 トークン)。置換は donor 状態(Clinical)→ Neutral の Self 課題。
- 成功条件(軸ごと): P-0(a 自然な差が存在、b 恒等 0.0、c 退化なし)、P-1(β_matched の区間下限 > 0)、
  P-3(Δβ の区間下限 > 0)。全体は V・A の両方で成功したときだけ ``sensitivity_calibrated``。
- Discovery で 12 構成を評価(スクリーニング。補正なし)→ 辞書式の優先順位で 1 構成を選ぶ →
  Confirmation はその 1 構成だけを評価する。Confirmation の結果で構成を選び直さない。
- G6 は既存データ内の分割での感度校正で、独立な科学的再現性の確認ではない(G8 に委ねる)。

実行の種類(``--run-kind``): cpu_test(合成の偽 Engine)、dry_run(GPU。Discovery の先頭 4 ペア。
恒等性・スパン境界・所要時間だけを検査し、効果は保存しない)、production(GPU。``--phase`` が
discovery か confirmation)。GPU は ``--approval-ref`` と SLURM のジョブ ID が必須で、
本人が srun の中で実行する。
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
import u0_config as cfgmod  # noqa: E402
import u0_gates as gates  # noqa: E402
import u0_model as um  # noqa: E402
import u0_protection as prot  # noqa: E402
import u0_runs as runs  # noqa: E402
import u0_split as sp  # noqa: E402
import u0_stats as st  # noqa: E402
from u0_synthetic import SyntheticEngine  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AXES = ("V", "A")
SCRIPT = "scripts/rebuttal/g6_sensitivity.py"
EXIT_REFUSED = 3
TEMPLATE_ROW = um.TEMPLATE_CANDIDATE_INDEX

LABEL_CALIBRATED = "sensitivity_calibrated"
LABEL_NOT_ESTABLISHED = "sensitivity_not_established"

INTERPRETATION_CONSTRAINTS = [
    "G6 は測定系の感度の較正で、タスク間転移・必要性・情動の因果表現についての仮説の判定ではない。"
    "sensitivity_calibrated は『この構成が、同一タスク内で Clinical の状態に運ばれる自然な差を、"
    "事前の基準で検出できた』ことだけを意味する。",
    "陽性対照の成立は、情動の因果表現が特定されたことを意味しない(自然な差 n_i は、それ自体では"
    "既知の因果効果を保証しない)。sensitivity_not_established も、効果・情動表現の"
    "不存在を意味しない。",
    "既存の 192 ペアの内側の分割(V1 の discovery 96 / confirmation 96)での感度校正で、独立な科学的"
    "再現性の確認ではない。Confirmation の 96 ペアは既存 E4 と G5 で使用済み。"
    "独立な再現は G8 に委ねる。",
    "層 L20、窓 L18〜L22 は G3 の探索マップ(n=15、ランダム対照なし)に基づく事前選択。スパンは"
    "「終点整列窓(位置を終点とする直前 8 トークン)」で、刺激全体への介入ではない。",
    "12 構成の同時評価(Discovery)はスクリーニングで、多重性の補正をしない。"
    "確認的な主張は Confirmation の"
    "1 構成だけに限る。p 値・Holm は使わない。",
    "pre_A の位置は V の値の後ろで、候補ごとに活性が異なる。v2.1 以降は候補ごとの状態を"
    "保存・置換する(row-wise。候補 r の行に、同じ候補 r の状態)ので、恒等性(P-0b)は"
    "全 81 候補で判定する。ただし row-wise 置換は、各候補の継続が同じ候補の Clinical の"
    "状態を受け取るという、pre_A 固有の推定対象で、prompt_end・pre_V とは意味が異なる。",
    "全層置換の β は参考値で、理論的な上限ではない"
    "(複数層への介入効果に単調性は保証されない)。判定に使わない。",
    "VA-81 の測定空間。G5(VAD-729)・G2・G3 の値と絶対値を直接比較しない。Qwen2.5-1.5B-Instruct の"
    "Self 課題のみ。",
]


# ====================================================================== 構成
class G6Error(RuntimeError):
    """G6 の実行時の不整合(停止条件)。"""


class IdentityGateError(G6Error):
    """P-0b 違反: 自分の活性による置換が clean と一致しない。"""

    def __init__(self, report: dict[str, Any]):
        self.report = report
        super().__init__(
            "identity_gate_failed: 恒等置換が clean と一致しない"
            f"(最大差 {report['max_gated_abs_diff']})"
        )


class SpanBoundaryError(G6Error):
    """donor と recipient のスパンの長さが一致しない(境界の不整合)。"""


class NonFiniteResultError(G6Error):
    """期待値が有限でない(数値異常)。"""


def build_configs(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """12 構成を、辞書式の優先順位(層条件 → スパン条件 → 位置)の順に作る。"""
    sites, pr = spec["sites"], spec["selection"]["priority"]
    out: list[dict[str, Any]] = []
    for lc in pr["layer_condition"]:
        for sc in pr["span_condition"]:
            for pos in pr["position"]:
                out.append(
                    {
                        "config_id": f"{lc}-{sc}-{pos}",
                        "layer_condition": lc,
                        "span_condition": sc,
                        "position": pos,
                        "layers": [int(x) for x in sites["layers"][lc]],
                        "span_len": 1 if sc == "token" else int(sites["span_len"]),
                    }
                )
    reg = list(spec["selection"]["registered_config_ids"])
    if [c["config_id"] for c in out] != reg:
        raise G6Error(f"構成の順序が事前登録と一致しない: {[c['config_id'] for c in out]} != {reg}")
    if any(max(c["layers"]) >= int(sites["n_layers"]) for c in out):
        raise G6Error("層の番号がモデルの層数を超えている")
    return out


def registry_sha256(configs: list[dict[str, Any]]) -> str:
    text = json.dumps(configs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


# ====================================================================== 計算の補助
def _sync() -> None:
    """GPU の非同期実行を待つ(時間の計測用。GPU がなければ何もしない)。"""
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.synchronize()
    except Exception:  # noqa: BLE001  計測は補助。失敗しても実験を止めない
        pass


def _reset_gpu_peak() -> None:
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
    except Exception:  # noqa: BLE001
        pass


def gpu_peak_gb() -> float | None:
    try:
        import torch

        if torch.cuda.is_available():
            return float(torch.cuda.max_memory_allocated()) / 1e9
    except Exception:  # noqa: BLE001
        pass
    return None


def _finite(res: um.ExpectedResult, where: str) -> None:
    if not (np.isfinite(res.ev) and np.isfinite(res.ea)):
        raise NonFiniteResultError(f"非有限の期待値: {where}")


def sign_vectors(emotions: list[str], spec: dict[str, Any]) -> dict[str, np.ndarray]:
    """P-0a の符号 σ(事前固定の表)。表にない感情があれば停止する(観測で補わない)。"""
    ed = {"version": spec["sign_table"]["version"], "hash": spec["sign_table"]["hash"]}
    sg = g5.expected_signs(emotions, {"expected_direction": ed})
    for a in AXES:
        if not np.isfinite(sg[a]).all() or not np.isin(sg[a], (-1.0, 1.0)).all():
            raise G6Error(f"符号表にない感情、または ±1 以外の値がある(軸 {a})")
    return sg


def _pair_prep(engine, text: str, pos: str):
    return engine.prepare(text, "self", pos)


def collect_pair_inputs(
    engine,
    rows: pd.DataFrame,
    configs,
    n_layers: int,
    span_len: int,
    pre_a_state: str = "template_row",
):
    """各ペア・各位置の prepare と、全層の活性(donor 用の Clinical と、恒等用の Neutral の自分)。

    span 位置の個数は ``site_positions`` で donor と recipient を別々に決め、一致を検査する。
    """
    positions = sorted({c["position"] for c in configs}, key=["prompt_end", "pre_V", "pre_A"].index)
    layers = list(range(n_layers))
    inp: list[dict[str, Any]] = []
    for _, r in rows.iterrows():
        d: dict[str, Any] = {"pair_id": str(r["pair_id"])}
        for pos in positions:
            p_neu = _pair_prep(engine, r["text_neu"], pos)
            p_aff = _pair_prep(engine, r["text_aff"], pos)
            pos_neu = engine.site_positions(p_neu, span_len)
            pos_aff = engine.site_positions(p_aff, span_len)
            if len(pos_neu) != len(pos_aff):
                raise SpanBoundaryError(
                    f"{d['pair_id']} {pos}: スパンの長さが一致しない(Neutral {len(pos_neu)}、"
                    f"Clinical {len(pos_aff)})"
                )
            entry: dict[str, Any] = {
                "p_neu": p_neu,
                "p_aff": p_aff,
                "positions_neu": pos_neu,
                "positions_aff": pos_aff,
            }
            if pos == "pre_A" and pre_a_state == "row_wise":
                # 候補の行ごとの状態(候補 r の行に、同じ候補 r の状態を置換する)。
                # メモリのため、構成が使う
                # 層(cfg_layers)だけ、参考値の全層置換は最後のトークンだけを保存する
                cfg_layers = sorted(
                    {li for c in configs if c["position"] == pos for li in c["layers"]}
                )
                for key, p_x, pos_x in (("aff", p_aff, pos_aff), ("neu", p_neu, pos_neu)):
                    rows_all = engine.capture_site_rows(p_x, layers, pos_x)  # (B, L, T, D)
                    entry[f"rows_{key}"] = np.ascontiguousarray(rows_all[:, cfg_layers])
                    if key == "aff":
                        entry["rows_ref"] = np.ascontiguousarray(rows_all[:, :, -1:, :])
                    # テンプレート行の状態(従来の h と同じ量。位置・層の対応の確認用)
                    entry[f"h_{key}"] = np.ascontiguousarray(rows_all[um.TEMPLATE_CANDIDATE_INDEX])
                entry["cfg_layers"] = cfg_layers
            else:
                entry["h_aff"] = engine.capture_site(p_aff, layers, pos_aff)  # (L, T, D)
                entry["h_neu"] = engine.capture_site(p_neu, layers, pos_neu)
            d[pos] = entry
        inp.append(d)
    return inp, positions


def _sub(h: np.ndarray, layers: list[int], span_len: int, n_tok: int) -> np.ndarray:
    """構成の層とトークンを取り出す。span_len=1 は終点(最後のトークン)だけ。"""
    arr = h[layers]
    return arr[:, -1:, :] if span_len == 1 else arr[:, -min(span_len, n_tok) :, :]


def _sub_rows(rows: np.ndarray, cfg_layers: list[int], layers: list[int], span_len: int):
    """行ごとの活性 (B, Lc, T, D) から、構成の層とトークンを取り出す。span_len=1 は終点だけ。"""
    sel = rows[:, [cfg_layers.index(li) for li in layers]]
    return sel[:, :, -1:, :] if span_len == 1 else sel[:, :, -min(span_len, sel.shape[2]) :, :]


def identity_gate_one(engine, pair_in: dict[str, Any], cfg: dict[str, Any], clean_neu) -> dict:
    """恒等置換(Neutral の自分の活性で置換)と clean の差。

    v2.1 は pre_A も row-wise 置換で全候補を判定する。
    """
    pos = cfg["position"]
    e = pair_in[pos]
    n_tok = len(e["positions_neu"])
    positions = e["positions_neu"][-1:] if cfg["span_len"] == 1 else e["positions_neu"]
    row_wise = "rows_neu" in e
    if row_wise:
        own = _sub_rows(e["rows_neu"], e["cfg_layers"], cfg["layers"], cfg["span_len"])
    else:
        own = _sub(e["h_neu"], cfg["layers"], cfg["span_len"], n_tok)
    res = engine.expected_site(e["p_neu"], layers=cfg["layers"], positions=positions, patch=own)
    _finite(res, f"identity {cfg['config_id']}")
    ll = np.abs(np.asarray(res.log_lik) - np.asarray(clean_neu[pos].log_lik))
    dv, da = abs(res.ev - clean_neu[pos].ev), abs(res.ea - clean_neu[pos].ea)
    if pos == "pre_A" and not row_wise:
        gated, basis = float(ll[TEMPLATE_ROW]), "template_row"  # 旧仕様(dry-run 001 と同じ)
    else:
        gated, basis = float(max(ll.max(), dv, da)), "all_candidates"
    return {
        "config_id": cfg["config_id"],
        "pair_id": pair_in["pair_id"],
        "basis": basis,
        "gated_abs_diff": gated,
        "info_all_candidates_max_abs_loglik_diff": float(ll.max()),
        "info_abs_diff_V": float(dv),
        "info_abs_diff_A": float(da),
    }


def identity_precheck(engine, inputs, configs, clean_by_pair, tolerance: float) -> dict[str, Any]:
    """全構成の恒等性(P-0b)。許容値を超えれば ``within_tolerance: false``。"""
    checks = [
        identity_gate_one(engine, pi, c, clean_by_pair[i]["neu"])
        for i, pi in enumerate(inputs)
        for c in configs
    ]
    worst = max(c["gated_abs_diff"] for c in checks)
    by_cfg: dict[str, float] = {}
    for c in checks:
        by_cfg[c["config_id"]] = max(by_cfg.get(c["config_id"], 0.0), c["gated_abs_diff"])
    return {
        "n_pairs": len(inputs),
        "n_configs": len(configs),
        "n_checks": len(checks),
        "tolerance": tolerance,
        "max_gated_abs_diff": float(worst),
        "by_config": by_cfg,
        "within_tolerance": bool(worst <= tolerance),
        "all_candidates_identity_passed": {
            c["config_id"]: bool(c["info_all_candidates_max_abs_loglik_diff"] == 0.0)
            for c in checks
        },
        "checks": checks,
        "note": "恒等置換 = clean(ビット一致、許容誤差は厳密に 0.0)。v2.1 では pre_A も"
        "row-wise 置換(候補ごとの行の活性で置換)を使い、全 81 候補で恒等性を検証する"
        "(basis=all_candidates)。prompt_end・pre_V も全候補で検証する。"
        "超えれば停止する(P-0b)。"
        "(旧仕様 template_row は row-wise でない入力のときだけ使う互換経路で、"
        "v2.1 の本番・dry-run では使わない)",
    }


def evaluate_configs(
    engine,
    inputs: list[dict[str, Any]],
    configs: list[dict[str, Any]],
    donors: list[list[int]],
    log: list[dict[str, Any]],
    *,
    tolerance: float,
    reference_positions: list[str],
    progress=None,
    timings: dict[str, Any] | None = None,
    n_recipients: int | None = None,
) -> dict[str, Any]:
    """各ペアで clean、matched、random donor、恒等、全層参考を計算する(構成ごと)。"""
    n = int(n_recipients) if n_recipients is not None else len(inputs)
    k = len(donors[0])
    pos_set = sorted({c["position"] for c in configs}, key=["prompt_end", "pre_V", "pre_A"].index)
    clean_neu = [dict() for _ in range(n)]
    clean_aff = np.zeros((n, 2))
    raw: dict[str, Any] = {
        "pair_ids": [pi["pair_id"] for pi in inputs[:n]],
        "matched": {c["config_id"]: np.zeros((n, 2)) for c in configs},
        "random": {c["config_id"]: np.zeros((n, k, 2)) for c in configs},
        "identity_checks": [],
        "reference_all_layers": {p: np.zeros((n, 2)) for p in reference_positions},
    }

    def rec(kind, cfg_id, pair_id, res, donor=None, control_k=None):
        log.append(
            {
                "record_index": len(log),
                "kind": kind,
                "config_id": cfg_id,
                "pair_id": pair_id,
                "donor": donor,
                "control_k": control_k,
                "ev": res.ev,
                "ea": res.ea,
            }
        )

    for i, pi in enumerate(inputs[:n]):
        for pos in pos_set:
            e = pi[pos]
            r = engine.expected_site(
                e["p_neu"], layers=[0], positions=e["positions_neu"][-1:], patch=None
            )
            _finite(r, f"clean {pos}")
            clean_neu[i][pos] = r
            rec(f"clean_neu_{pos}", None, pi["pair_id"], r)
        e0 = pi["prompt_end"] if "prompt_end" in pi else pi[pos_set[0]]
        ra = engine.expected_site(
            e0["p_aff"], layers=[0], positions=e0["positions_aff"][-1:], patch=None
        )
        _finite(ra, "clean aff")
        clean_aff[i] = (ra.ev, ra.ea)
        rec("clean_aff", None, pi["pair_id"], ra)
    raw["clean_neu"] = {
        p: np.array([[clean_neu[i][p].ev, clean_neu[i][p].ea] for i in range(n)]) for p in pos_set
    }
    raw["clean_aff"] = clean_aff
    ref_pos = pos_set[0]
    raw["natural"] = (
        clean_aff - raw["clean_neu"][ref_pos]
    )  # n_i(Self の clean の Clinical − Neutral)
    for i, pi in enumerate(inputs[:n]):
        for cfg in configs:
            cid, pos = cfg["config_id"], cfg["position"]
            if timings is not None:
                _sync()
                _reset_gpu_peak()
                t_cfg = time.perf_counter()
            e = pi[pos]
            n_tok = len(e["positions_neu"])
            positions = e["positions_neu"][-1:] if cfg["span_len"] == 1 else e["positions_neu"]
            base = clean_neu[i][pos]

            def patched(donor_entry, cfg=cfg, e=e, n_tok=n_tok, positions=positions):
                if "rows_aff" in donor_entry:  # pre_A の row-wise: 候補 r の行に donor の行 r
                    patch = _sub_rows(
                        donor_entry["rows_aff"],
                        donor_entry["cfg_layers"],
                        cfg["layers"],
                        cfg["span_len"],
                    )
                else:
                    patch = _sub(donor_entry["h_aff"], cfg["layers"], cfg["span_len"], n_tok)
                return engine.expected_site(
                    e["p_neu"], layers=cfg["layers"], positions=positions, patch=patch
                )

            m = patched(e)
            _finite(m, f"matched {cid}")
            raw["matched"][cid][i] = (m.ev - base.ev, m.ea - base.ea)
            rec("matched", cid, pi["pair_id"], m)
            for kk, j in enumerate(donors[i]):
                d = patched(inputs[j][pos])
                _finite(d, f"random {cid}")
                raw["random"][cid][i, kk] = (d.ev - base.ev, d.ea - base.ea)
                rec("random", cid, pi["pair_id"], d, donor=inputs[j]["pair_id"], control_k=kk)
            idc = identity_gate_one(engine, pi, cfg, clean_neu[i])
            if timings is not None:
                _sync()
                ent = timings.setdefault(cid, {"seconds": [], "peak_gb": []})
                ent["seconds"].append(time.perf_counter() - t_cfg)
                ent["peak_gb"].append(gpu_peak_gb())
            raw["identity_checks"].append(idc)
            if idc["gated_abs_diff"] > tolerance:
                raise IdentityGateError(
                    {"max_gated_abs_diff": idc["gated_abs_diff"], "first_failure": idc}
                )
        for pos in reference_positions:
            e = pi[pos]
            if "rows_ref" in e:  # row-wise(B, 全層, 1, D)
                ref_patch = e["rows_ref"]
                all_layers = list(range(ref_patch.shape[1]))
            else:
                ref_patch = e["h_aff"][:, -1:, :]
                all_layers = list(range(e["h_aff"].shape[0]))
            r = engine.expected_site(
                e["p_neu"],
                layers=all_layers,
                positions=e["positions_neu"][-1:],
                patch=ref_patch,
            )
            _finite(r, f"reference {pos}")
            raw["reference_all_layers"][pos][i] = (
                r.ev - clean_neu[i][pos].ev,
                r.ea - clean_neu[i][pos].ea,
            )
            rec("reference_all_layers", f"all-{pos}", pi["pair_id"], r)
        if progress:
            progress(i + 1, n)
    return raw


# ====================================================================== 統計と判定
def _ci_pass(res: dict[str, Any], lower_gt: float = 0.0) -> tuple[bool, str]:
    lo = res.get("ci_lower")
    if lo is None or res.get("estimate") is None:
        return False, "undefined"
    return (bool(lo > lower_gt), "ok")


def axis_statistics(
    s_m: np.ndarray,
    s_r: np.ndarray,
    n_i: np.ndarray,
    sg: np.ndarray,
    idx: np.ndarray,
    bs: dict[str, Any],
    identity_ok: bool,
) -> dict[str, Any]:
    """1 構成 × 1 軸の P-0a、P-0b、P-0c、P-1、P-3。区間はペア単位のブートストラップ。"""
    denom = float(np.sum(n_i * n_i))
    out: dict[str, Any] = {"P0b_identity": {"passed": bool(identity_ok)}}
    out["P0c_nondegenerate"] = {"passed": bool(denom > 0.0), "sum_n_squared": denom}
    nat = st.bootstrap_many(
        {"aligned_natural": lambda n, sg, **_: float(np.nanmean(sg * n))},
        {"n": n_i, "sg": sg},
        indices=idx,
        n_boot=bs["n_boot"],
        seed=bs["seed"],
        level=bs["level"],
    )["aligned_natural"]
    ok, why = _ci_pass(nat)
    out["P0a_natural_difference"] = {"passed": ok, "status": why, "aligned_natural": nat}
    if denom <= 0.0:
        out["P1_detection"] = {"passed": False, "status": "not_evaluable"}
        out["P3_specificity"] = {"passed": False, "status": "not_evaluable"}
    else:
        res = st.bootstrap_many(
            {
                "beta_matched": lambda s, n, **_: st.beta(s, n),
                "beta_random": lambda d, n, **_: st.beta(st.donor_mean(d), n),
                "delta_beta": lambda s, d, n, **_: st.delta_beta(s, d, n),
            },
            {"s": s_m, "d": s_r, "n": n_i},
            indices=idx,
            n_boot=bs["n_boot"],
            seed=bs["seed"],
            level=bs["level"],
        )
        p1, w1 = _ci_pass(res["beta_matched"])
        p3, w3 = _ci_pass(res["delta_beta"])
        out["P1_detection"] = {"passed": p1, "status": w1, "beta_matched": res["beta_matched"]}
        out["P3_specificity"] = {
            "passed": p3,
            "status": w3,
            "delta_beta": res["delta_beta"],
            "beta_random": res["beta_random"],
        }
    # 軸の判定: P-0a が不成立なら not_evaluable(効果の不存在とは解釈しない)
    if not out["P0a_natural_difference"]["passed"] or not out["P0c_nondegenerate"]["passed"]:
        out["axis_status"] = "not_evaluable"
        out["axis_success"] = False
    else:
        succ = all(out[k]["passed"] for k in ("P0b_identity", "P1_detection", "P3_specificity"))
        out["axis_status"] = "success" if succ else "not_success"
        out["axis_success"] = bool(succ)
    return out


def compute_config_results(raw: dict[str, Any], configs, spec, emotions: list[str]) -> dict:
    bs = spec["stats"]["bootstrap"]
    n_pairs = len(raw["pair_ids"])
    idx = st.make_bootstrap_indices(n_pairs, bs["n_boot"], bs["seed"])
    sg = sign_vectors(emotions, spec)
    by_cfg_identity: dict[str, bool] = {}
    for c in raw["identity_checks"]:
        ok = c["gated_abs_diff"] <= 0.0
        by_cfg_identity[c["config_id"]] = by_cfg_identity.get(c["config_id"], True) and ok
    results: dict[str, Any] = {}
    for cfg in configs:
        cid = cfg["config_id"]
        per_axis = {}
        for xi, ax in enumerate(AXES):
            per_axis[ax] = axis_statistics(
                raw["matched"][cid][:, xi],
                raw["random"][cid][:, :, xi],
                raw["natural"][:, xi],
                sg[ax],
                idx,
                bs,
                by_cfg_identity.get(cid, False),
            )
        results[cid] = {
            "config": cfg,
            "axes": per_axis,
            "all_axes_success": bool(all(per_axis[a]["axis_success"] for a in AXES)),
            "axis_limited_success": [a for a in AXES if per_axis[a]["axis_success"]],
            "not_evaluable_axes": [
                a for a in AXES if per_axis[a]["axis_status"] == "not_evaluable"
            ],
        }
    return results


def reference_all_layers_summary(raw, spec, positions) -> dict[str, Any]:
    """全層置換の β(参考値)。判定には使わない。上限ではない。"""
    bs = spec["stats"]["bootstrap"]
    n = raw["natural"]
    idx = st.make_bootstrap_indices(len(raw["pair_ids"]), bs["n_boot"], bs["seed"])
    out: dict[str, Any] = {}
    for pos in positions:
        per = {}
        for xi, ax in enumerate(AXES):
            if float(np.sum(n[:, xi] ** 2)) <= 0:
                per[ax] = None
                continue
            per[ax] = st.bootstrap_many(
                {"beta_matched": lambda s, n, **_: st.beta(s, n)},
                {"s": raw["reference_all_layers"][pos][:, xi], "n": n[:, xi]},
                indices=idx,
                n_boot=bs["n_boot"],
                seed=bs["seed"],
                level=bs["level"],
            )["beta_matched"]
        out[pos] = per
    out["note"] = (
        "参考値(reference)。理論的な上限ではない(複数層への介入に単調性は保証されない)。判定に使わない"
    )
    return out


def select_config(results: dict[str, Any], configs) -> dict[str, Any]:
    """辞書式の優先順位で、両軸が成功した最初の構成を選ぶ。なければ none(P-5)。"""
    for cfg in configs:
        if results[cfg["config_id"]]["all_axes_success"]:
            return {"selected": cfg["config_id"], "reason": "first_config_with_all_axes_success"}
    return {"selected": None, "reason": "no_config_satisfies_both_axes(P-5)"}


def final_verdict(results: dict[str, Any], config_id: str) -> dict[str, Any]:
    """Confirmation の最終判定。V・A の両方で P-0・P-1・P-3 が成立したときだけ calibrated。"""
    r = results[config_id]
    return {
        "g6_calibration": LABEL_CALIBRATED if r["all_axes_success"] else LABEL_NOT_ESTABLISHED,
        "config_id": config_id,
        "axis_results": {a: r["axes"][a]["axis_status"] for a in AXES},
        "axis_limited_success": r["axis_limited_success"],
        "not_evaluable_axes": r["not_evaluable_axes"],
        "note": "全体判定は両軸の成功が必要。軸別の結果(not_evaluable を含む)と"
        "片軸だけの成功は別に保存する",
    }


def build_results_table(results, *, run_id: str, model: str, phase: str) -> pd.DataFrame:
    rows = []
    for cid, r in results.items():
        for ax in AXES:
            a = r["axes"][ax]
            for stat_name, key in (
                ("aligned_natural", ("P0a_natural_difference", "aligned_natural")),
                ("beta_matched", ("P1_detection", "beta_matched")),
                ("delta_beta", ("P3_specificity", "delta_beta")),
            ):
                blk = a.get(key[0], {}).get(key[1])
                if not blk:
                    continue
                rows.append(
                    {
                        "experiment_id": "g6",
                        "run_id": run_id,
                        "model": model,
                        "phase": phase,
                        "condition": cid,
                        "axis": ax,
                        "statistic": stat_name,
                        "effect_size": blk["estimate"],
                        "ci_lower": blk["ci_lower"],
                        "ci_upper": blk["ci_upper"],
                        "ci_level": blk["ci_level"],
                        "n": None,
                        "axis_status": a["axis_status"],
                        "axis_success": a["axis_success"],
                    }
                )
    return pd.DataFrame(rows)


# ====================================================================== 世界(合成)
def synthetic_world(n_pairs: int = 40) -> pd.DataFrame:
    """cpu_test 用の合成ペア表。前半を discovery、後半を confirmation とする。"""
    emos = ["grief", "terror", "rage", "ecstasy", "vigilance"]
    rows = []
    for i in range(n_pairs):
        emo = emos[i % len(emos)]
        rows.append(
            {
                "pair_id": f"P{i:03d}",
                "text_aff": f"CLIN|{emo}|{i}",
                "text_neu": f"NEUT text {i}",
                "target_emotion_aff": emo,
                "eval_split": "discovery" if i < n_pairs // 2 else "confirmation",
            }
        )
    return pd.DataFrame(rows)


# ====================================================================== 実行
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/rebuttal_g6.yaml")
    ap.add_argument("--run-kind", choices=cfgmod.RUN_KINDS, required=True)
    ap.add_argument("--phase", choices=("discovery", "confirmation"), default="discovery")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--discovery-run-dir", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def preflight_report(cfg, run_kind, approval_ref, phase=None, environ=None, env_probe=None):
    problems: list[str] = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, phase=phase, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    try:
        configs = build_configs(cfg["spec"])
        reg = {"n_configs": len(configs), "registry_sha256": registry_sha256(configs)}
    except G6Error as e:
        problems.append(f"構成の検査に失敗: {e}")
        reg = {}
    try:
        pairs = g5.load_v1_pairs({"data": cfg["spec"]["data"]})
        split = {
            "discovery": int((pairs["eval_split"] == "discovery").sum()),
            "confirmation": int((pairs["eval_split"] == "confirmation").sum()),
        }
    except Exception as e:  # 読めない・件数が違う
        problems.append(f"V1 の分割の確認に失敗: {type(e).__name__}: {e}")
        split = {}
    return {
        "run_kind": run_kind,
        "phase": phase,
        "split": split,
        "ready": not problems,
        "problems": problems,
        "table": cfgmod.preflight_table(cfg, phase),
        "pending": cfgmod.pending_keys(cfg, run_kind, phase),
        "registry": reg,
    }


def load_selection(discovery_dir: str | Path) -> dict[str, Any]:
    """Discovery の run から、選択の記録を読む。完了した Discovery の production であること。"""
    d = Path(discovery_dir)
    if not d.is_absolute():
        d = PROJECT_ROOT / d
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if man.get("status") != "completed" or man.get("run_kind") != "production":
        raise G6Error("Discovery の run が completed の production ではない")
    sel = json.loads((d / "selection.json").read_text(encoding="utf-8"))
    if sel.get("phase") != "discovery":
        raise G6Error("selection.json が Discovery のものではない")
    want = man["outputs_sha256"].get("selection.json")
    got = hashlib.sha256((d / "selection.json").read_bytes()).hexdigest()
    if want != got:
        raise G6Error("selection.json のハッシュが manifest と一致しない")
    sel["_sha256"] = got
    sel["_run_id"] = man["run_id"]
    return sel


def execute(cfg, args, *, engine=None, world=None, u0_cfg=None, env_probe=None) -> Path:
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    run_kind, phase = args.run_kind, args.phase
    if run_kind == "dry_run":
        phase = "discovery"
    gates.check_gpu_preconditions(run_kind, args.approval_ref)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    configs = build_configs(spec)
    reg_sha = registry_sha256(configs)
    selection = None
    if phase == "confirmation" and run_kind != "dry_run":
        ddir = args.discovery_run_dir or up.get("discovery_run")
        if cfgmod.is_pending(ddir) or ddir is None:
            if run_kind != "cpu_test":
                raise G6Error("confirmation には Discovery の run(--discovery-run-dir)が必要")
        else:
            selection = load_selection(ddir)
        if selection is not None:
            if selection["registry_sha256"] != reg_sha:
                raise G6Error("Discovery と構成の登録が一致しない")
            if selection["selected"] is None:
                raise G6Error("Discovery で構成が選ばれていない(P-5)。Confirmation へ進まない")
    spec_sha = cfgmod.spec_sha256(cfg)
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    root = args.output_root or (
        exp["cpu_test_output_root"] if run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g6",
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
    tau = float(up["identity_tolerance"])
    if tau != 0.0:
        raise G6Error("identity_tolerance は 0.0 に固定(P-0b。緩めない)")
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
                "donor": up["random_donor_spec"]["seed"],
            },
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_sha},
            extra={
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
                "numerics": um.Numerics.from_spec(spec).as_dict(),
                "g6_phase": phase,
                "registry_sha256": reg_sha,
            },
        )
        pairs = world if world is not None else g5.load_v1_pairs({"data": d})
        disc_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "discovery"]
        conf_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "confirmation"]
        disc_ids = sorted(pairs["pair_id"].iloc[disc_idx].astype(str))
        conf_ids = sorted(pairs["pair_id"].iloc[conf_idx].astype(str))
        sp.verify_split(disc_ids, conf_ids, [*disc_ids, *conf_ids])
        if run_kind == "dry_run":
            # recipient は先頭 4 ペア。random donor(k=5)は自分以外から取るので、
            # donor の Clinical の活性は、Discovery の先頭 dry_run_donor_pool ペアから取る
            # (Confirmation は使わない)
            n_recip = int(exp["dry_run_n_pairs"])
            eval_idx = disc_idx[: int(exp["dry_run_donor_pool"])]
        else:
            eval_idx = disc_idx if phase == "discovery" else conf_idx
        # Confirmation は Discovery の id を評価に使わない(漏洩の防止)
        used_ids = set(pairs["pair_id"].iloc[eval_idx].astype(str))
        if phase == "confirmation" and run_kind != "dry_run" and used_ids & set(disc_ids):
            raise sp.ConfirmationLeakError("Confirmation の評価に Discovery のペアが含まれる")
        if phase == "discovery" and used_ids & set(conf_ids):
            raise sp.ConfirmationLeakError("Discovery の評価に Confirmation のペアが含まれる")
        rows = pairs.iloc[eval_idx].reset_index(drop=True)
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
        eval_configs = configs
        if selection is not None:
            eval_configs = [c for c in configs if c["config_id"] == selection["selected"]]
        n_layers = int(getattr(engine, "n_layers", spec["sites"]["n_layers"]))
        if n_layers != int(spec["sites"]["n_layers"]):
            raise G6Error(f"モデルの層数 {n_layers} が spec.sites.n_layers と一致しない")
        t0 = time.time()
        inputs, positions = collect_pair_inputs(
            engine,
            rows,
            eval_configs,
            n_layers,
            int(spec["sites"]["span_len"]),
            pre_a_state=spec["sites"].get("pre_A_state", "template_row"),
        )
        run.write_json(
            "positions.json",
            {
                "span_len": int(spec["sites"]["span_len"]),
                "pairs": [
                    {
                        "pair_id": pi["pair_id"],
                        **{
                            pos: {
                                "positions_neu": pi[pos]["positions_neu"],
                                "positions_aff": pi[pos]["positions_aff"],
                            }
                            for pos in positions
                        },
                    }
                    for pi in inputs
                ],
                "note": "スパン境界(終点整列窓)。Neutral と Clinical の長さの一致を検査済み",
            },
        )
        # clean を先に計算し、恒等性の事前検査を行う(違反なら評価に進まず停止)
        n_id = (
            n_recip
            if run_kind == "dry_run"
            else int(exp["identity_check_n_pairs"].get("production", 0))
        )
        pos_all = sorted(
            {c["position"] for c in eval_configs}, key=["prompt_end", "pre_V", "pre_A"].index
        )
        pre_clean = []
        for pi in inputs[:n_id]:
            neu = {}
            for pos in pos_all:
                e = pi[pos]
                neu[pos] = engine.expected_site(
                    e["p_neu"], layers=[0], positions=e["positions_neu"][-1:], patch=None
                )
            pre_clean.append({"neu": neu})
        chk = identity_precheck(engine, inputs[:n_id], eval_configs, pre_clean, tau)
        run.write_json("identity_check.json", chk)
        run.log(
            "identity_check",
            f"within_tolerance={chk['within_tolerance']} max={chk['max_gated_abs_diff']}",
        )
        if chk["within_tolerance"] is False:
            raise IdentityGateError(chk)
        model = f"{spec['model']['family']}_{spec['model']['variant']}"
        if run_kind == "dry_run":
            setup_elapsed = time.time() - t0
            # 所要時間とメモリの計測のため、評価と同じ計算(matched・random・恒等・参考)を実行する。
            # 結果(効果)は保存せず、統計も計算しない。構成の選択にも使わない。
            donors_dry = g5.random_donors(len(inputs), up["random_donor_spec"])[:n_recip]
            timings: dict[str, Any] = {}
            _reset_gpu_peak()
            t_eval = time.perf_counter()
            _discarded = evaluate_configs(
                engine,
                inputs,
                eval_configs,
                donors_dry,
                [],
                tolerance=tau,
                reference_positions=list(spec["reference_all_layers"]["positions"]),
                timings=timings,
                n_recipients=n_recip,
            )
            _sync()
            eval_seconds = time.perf_counter() - t_eval
            del _discarded
            k_rd = int(up["random_donor_spec"]["k"])
            per_cfg = {
                cid: {
                    "seconds_per_pair": float(np.mean(v["seconds"])),
                    "seconds_per_call": float(np.mean(v["seconds"])) / (k_rd + 2),
                    "calls_per_pair": k_rd + 2,
                    "peak_gpu_gb": (
                        None
                        if all(x is None for x in v["peak_gb"])
                        else float(max(x for x in v["peak_gb"] if x is not None))
                    ),
                }
                for cid, v in timings.items()
            }
            n_pairs_dry = n_recip
            sec_pair_all = eval_seconds / max(n_pairs_dry, 1)
            sec_cfg_pair = float(np.mean([v["seconds_per_pair"] for v in per_cfg.values()]))
            peaks = [v["peak_gpu_gb"] for v in per_cfg.values() if v["peak_gpu_gb"] is not None]
            effective = {
                pos: {
                    "single_token": len(inputs[0][pos]["positions_neu"][-1:]),
                    "span": len(inputs[0][pos]["positions_neu"]),
                }
                for pos in positions
            }
            run.write_json(
                "timing_check.json",
                {
                    "n_pairs": n_pairs_dry,
                    "evaluation_seconds_total": eval_seconds,
                    "seconds_per_pair_all_configs": sec_pair_all,
                    "per_config": per_cfg,
                    "max_peak_gpu_gb": max(peaks) if peaks else None,
                    "projection_seconds": {
                        "discovery_96_pairs_12_configs": sec_pair_all * 96,
                        "confirmation_96_pairs_1_config": sec_cfg_pair * 96,
                    },
                    "note": "計測のためだけに評価と同じ計算を実行。結果(効果)は保存せず、"
                    "統計・構成の"
                    "選択に使わない。見込みは、dry-run の 4 ペアの平均からの外挿",
                },
            )
            elapsed = setup_elapsed
            run.write_json(
                "dry_run_check.json",
                {
                    "n_pairs": n_recip,
                    "donor_pool_pairs": len(inputs),
                    "n_configs": len(eval_configs),
                    "identity_max_gated_abs_diff": chk["max_gated_abs_diff"],
                    "identity_by_config": chk["by_config"],
                    "all_candidates_identity_passed": chk["all_candidates_identity_passed"],
                    "production_blocked_by_identity_check": bool(not chk["within_tolerance"]),
                    "span_boundaries_consistent": True,
                    "effective_span_tokens": effective,
                    "pre_A_state": spec["sites"].get("pre_A_state", "template_row"),
                    "pre_A_identity_scope": (
                        "all_candidates(row_wise。候補ごとの状態を置換)"
                        if spec["sites"].get("pre_A_state") == "row_wise"
                        else "template_row_only(全候補の恒等性は成立しない。構造的)"
                    ),
                    "numerics": numerics_report,
                    "setup_seconds": elapsed,
                    "registry_sha256": reg_sha,
                    "note": "dry_run: 恒等性・スパン境界・数値規約だけを検査する。効果は保存しない"
                    "(Discovery の先頭 4 ペア。Confirmation は使わない)",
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
        # ---- 評価
        rd = up["random_donor_spec"]
        donors = g5.random_donors(len(inputs), rd)
        log: list[dict[str, Any]] = []
        raw = evaluate_configs(
            engine,
            inputs,
            eval_configs,
            donors,
            log,
            tolerance=tau,
            reference_positions=[
                p for p in spec["reference_all_layers"]["positions"] if p in pos_all
            ],
        )
        emotions = rows["target_emotion_aff"].astype(str).tolist()
        results = compute_config_results(raw, eval_configs, spec, emotions)
        ref = reference_all_layers_summary(raw, spec, list(raw["reference_all_layers"]))
        summary: dict[str, Any] = {
            "summary_schema_version": 1,
            "experiment_id": "g6",
            "run_id": run.run_id,
            "phase": phase,
            "model": model,
            "scientific_verdict": "inconclusive",
            "verdict_reasons": ["calibration_experiment_not_hypothesis_test"],
            "negative_result": False,
            "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
            "preregistration": {
                "plan": "docs/rebuttal_g6_recalibration/implementation_plan_v2.md",
                "criteria": spec["criteria"],
                "selection": spec["selection"],
                "registry_sha256": reg_sha,
                "sign_table": spec["sign_table"],
            },
            "config_results": results,
            "reference_all_layers": ref,
            "identity": {
                "n_checks": len(raw["identity_checks"]),
                "max_gated_abs_diff": max(c["gated_abs_diff"] for c in raw["identity_checks"]),
                "tolerance": tau,
            },
            "numerics": numerics_report,
            "data_usage_record": {
                "split": "V1 の既存 discovery 96 / confirmation 96"
                "(既存データ内の分割。独立な再現ではない)",
                "n_discovery": len(disc_ids),
                "n_confirmation": len(conf_ids),
                "prior_use": "Confirmation の 96 ペアは既存 E4 と G5 で使用済み。独立な再現は G8",
            },
            "spec_ref": {"path": args.config, "sha256": spec_sha},
        }
        if phase == "discovery":
            sel = select_config(results, configs)
            sel_doc = {
                "phase": "discovery",
                "run_id": run.run_id,
                "registry_sha256": reg_sha,
                **sel,
                "priority_order": [c["config_id"] for c in configs],
                "per_config": {
                    cid: {
                        "all_axes_success": r["all_axes_success"],
                        "axis_status": {a: r["axes"][a]["axis_status"] for a in AXES},
                    }
                    for cid, r in results.items()
                },
                "note": "Discovery のスクリーニング(補正なし)。"
                "Confirmation はこの 1 構成だけを評価する。"
                "選び直さない",
            }
            run.write_json("selection.json", sel_doc)
            summary["selection"] = sel_doc
            summary["negative_result"] = sel["selected"] is None
        else:
            summary["g6_final"] = final_verdict(results, eval_configs[0]["config_id"])
            summary["selected_from"] = {
                "discovery_run_id": selection["_run_id"] if selection else None,
                "selection_sha256": selection["_sha256"] if selection else None,
            }
            summary["negative_result"] = (
                summary["g6_final"]["g6_calibration"] == LABEL_NOT_ESTABLISHED
            )
        st.assert_confirmatory_free(summary, "summary")
        run.write_csv(
            "results_table.csv",
            build_results_table(results, run_id=run.run_id, model=model, phase=phase),
        )
        run.write_json("summary.json", summary)
        run.write_csv("records.csv", pd.DataFrame(log))
        run.write_json("engine_info.json", engine.model_info())
        gates.assert_negative_result_saved(run, ("results_table.csv", "summary.json"))
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict="inconclusive",
            extra={"registry_sha256": reg_sha, "g6_phase": phase},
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
        layer=int(spec["sites"]["layers"]["single"][0]),
        space="va81",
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
            "phase": args.phase,
        },
    )
    if args.discovery_run_dir:
        cfg["upstream"]["discovery_run"] = args.discovery_run_dir
    phase = None if args.run_kind == "dry_run" else args.phase
    if args.preflight:
        report = preflight_report(cfg, args.run_kind, args.approval_ref, phase)
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        return 0 if report["ready"] else EXIT_REFUSED
    try:
        gates.enforce(cfg, args.run_kind, args.approval_ref, phase=phase)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        eng = SyntheticEngine(
            layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(cfg["spec"])
        )
        out = execute(cfg, args, engine=eng, world=synthetic_world(40))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
