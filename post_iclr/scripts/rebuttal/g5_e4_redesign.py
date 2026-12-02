"""G5(E4 の再設計): 絶対状態の置換、整列・補正の有無(R、O、P、OP)、同じタスク内の陽性対照。

仕様(承認済み。実装と GPU 実行は個別承認): ``aidlc/spaces/default/intents/261113-rebuttal-g2-g5/
construction/u4-g5-e4-redesign/functional-design/{functional-spec,rules}.md``(BR1.1〜BR7.3)、契約
C9。

- 層 1・prompt_end・Qwen2.5-1.5B-Instruct・VAD-729。分割は V1 の既存の discovery 96 / confirmation
  96。
- donor は同じペアの Reader の Clinical の隠れ状態(h_R,clin)、recipient は Self の Neutral の実行。
  置換は
  加算ではなく、絶対状態の置換。
- 条件: R(h_R,clin)、O(− μ_R + μ_S)、P(Procrustes、中心化なし)、OP(中心化して Procrustes、μ_S
  を復元)。
- 変換(μ、Q、s、Q_c、s_c)は Discovery の Neutral(Reader と Self の対応する Neutral)だけから学習し、
  V1 のキャッシュ(読み取り専用)を使う。Confirmation では固定する。次元削減(PCA、k < 96)を使い、
  安定性を Discovery の内側だけで検証する。基準を満たさない変換は exploratory_only とする。
- 陽性対照: Self → Self(主)、Reader → Reader(補助)。sham: random donor と恒等置換。
- 確認的な判定は行わない。θ は置かない。科学的判定は常に inconclusive(理由 method_unvalidated)。
  Self → Self が detected でない軸の Reader → Self は sensitivity_limited として報告する。
- 未確定の値(fit_config、random donor の仕様、恒等置換の許容誤差)が null の間は拒否する。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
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
CONDITIONS = ("R", "O", "P", "OP")
SCRIPT = "scripts/rebuttal/g5_e4_redesign.py"
EXIT_REFUSED = 3

INTERPRETATION_CONSTRAINTS = [
    "層 1・prompt_end・Qwen2.5-1.5B-Instruct・VAD-729 のみの結果。"
    "ほかの層・位置・モデルには一般化しない。"
    "刺激スパン全体の置換は未実施(Could)。",
    "層 1 は既存 E4 で陽性対照の感度不足が疑われた層。Self → Self が detected "
    "でない場合は検出感度不足の"
    "可能性があり、Reader → Self の結果は sensitivity_limited(exploratory_only)で、"
    "効果不存在の証拠に"
    "しない。逆方向が観測された場合も原因を断定しない。",
    "新しい独立データによる検証ではない。V1 の Confirmation 96 ペアは既存 E4 で使用済みで、"
    "層の選択も"
    "V1 の discovery で行われた。",
    "Neutral のみで学習しても、タスク差や刺激内容による交絡は完全には除去されない。",
    "測定空間は VAD-729。V3 の VA-81(G2、G3)と絶対値・回復率を直接比較しない。G2 は参考で、"
    "G5 の陽性対照の代替ではない。",
    "P と OP の効果の差は、中心化だけの因果効果とは断定しない(回転・スケールも異なり得る)。",
    "確認的検定を採用していない。探索的 p 値と Holm の表示は、"
    "第一種の誤りの制御や仮定の成立を保証しない。"
    "並べ替えの設計(U4-O2)が未決の間は p 値を出力しない。",
    "β は自然な差の平均だけでも大きな値になりうる。Δβ "
    "は感情の内容と話題・文脈の転移を区別できない。"
    "θ は撤廃済みで、回復量の数値基準は置かない。",
    "数値規約の混在: 変換(μ、U、Q、s)の学習には V1 のキャッシュ(別の日・別の環境で、従来の規約"
    "の単独 capture で取った隠れ状態)を使い、評価の donor 状態はこの run で batch_aligned"
    "(固定長 pad_to)の前向き計算の中で取り直す。キャッシュと取り直した状態の差は"
    "cache_vs_fresh_donor_state_max_abs_diff に記録する。",
]
REQUIRED_CONSTRAINT_KEYWORDS = (
    "層 1",
    "sensitivity_limited",
    "独立データ",
    "交絡",
    "VAD-729",
    "中心化だけの因果効果",
)


class FitConfigError(ValueError):
    """fit_config が未確定または不正で、変換の学習を拒否するとき。"""


# ====================================================================== 変換の学習(CPU)
def validate_fit_config(fc: dict[str, Any] | None, n_fit: int) -> dict[str, Any]:
    """fit_config の検査。

    k ≥ n(有効ランク不足)、未確定、基準の欠落は学習を拒否する(BR2.5、BR2.8)。
    """
    if fc is None or cfgmod.is_pending(fc):
        raise FitConfigError("fit_config が未確定(学習を拒否)")
    if fc.get("method") != "pca_procrustes":
        raise FitConfigError(f"method は pca_procrustes のみ: {fc.get('method')!r}")
    pca = fc.get("pca") or {}
    k = pca.get("k")
    if not isinstance(k, int) or k < 1:
        raise FitConfigError("pca.k は 1 以上の整数")
    if k >= n_fit:
        raise FitConfigError(
            f"pca.k={k} が学習のペア数 {n_fit} 以上(全次元の Procrustes は一意に決まらない)"
        )
    if pca.get("basis_from") not in ("both", "reader", "self"):
        raise FitConfigError("pca.basis_from は both、reader、self のいずれか")
    if fc.get("outside_subspace") not in ("keep", "discard"):
        raise FitConfigError("outside_subspace は keep か discard")
    stab = fc.get("stability") or {}
    for key in (
        "n_splits",
        "seed",
        "max_rotation_angle_deg",
        "max_scale_relative_range",
        "max_heldout_residual",
    ):
        if stab.get(key) is None:
            raise FitConfigError(f"stability.{key} が未確定(安定性の基準は事前に固定する)")
    if int(stab["n_splits"]) < 2:
        raise FitConfigError("stability.n_splits は 2 以上")
    return fc


def _procrustes(z_src: np.ndarray, z_tgt: np.ndarray) -> tuple[np.ndarray, float]:
    """直交 Procrustes(行ベクトル): argmin_{Q 直交, s} ‖ s · Z_src Q − Z_tgt ‖_F。"""
    u, sig, vt = np.linalg.svd(z_src.T @ z_tgt)
    q = u @ vt
    s = float(sig.sum() / np.sum(z_src**2))
    return q, s


def pca_basis(x_r: np.ndarray, x_s: np.ndarray, k: int, basis_from: str) -> tuple[np.ndarray, int]:
    """中心化した Discovery の Neutral から PCA の基底 U(D × k)と、有効ランクを返す。"""
    parts = {
        "both": [x_r - x_r.mean(0), x_s - x_s.mean(0)],
        "reader": [x_r - x_r.mean(0)],
        "self": [x_s - x_s.mean(0)],
    }[basis_from]
    b = np.vstack(parts)
    _u, sig, vt = np.linalg.svd(b, full_matrices=False)
    rank = int(np.sum(sig > 1e-10 * sig.max()))
    if k > rank:
        raise FitConfigError(f"pca.k={k} が有効ランク {rank} を超える")
    return vt[:k].T, rank


def rotation_angles_deg(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    """2 つの直交行列の相対回転 Q1ᵀ Q2 の回転角(度)。主角度の代わりに記録する。"""
    ev = np.linalg.eigvals(q1.T @ q2)
    return np.degrees(np.abs(np.angle(ev)))


def fit_transforms(x_r: np.ndarray, x_s: np.ndarray, fc: dict[str, Any]) -> dict[str, Any]:
    """μ、Q、s(P)、Q_c、s_c(OP)を Discovery の Neutral だけから学習する。"""
    n = x_r.shape[0]
    fc = validate_fit_config(fc, n)
    if x_s.shape != x_r.shape:
        raise FitConfigError("Reader と Self の Neutral の形が一致しない")
    mu_r, mu_s = x_r.mean(0), x_s.mean(0)
    u, rank = pca_basis(x_r, x_s, int(fc["pca"]["k"]), fc["pca"]["basis_from"])
    q, s = _procrustes(x_r @ u, x_s @ u)
    qc, sc = _procrustes((x_r - mu_r) @ u, (x_s - mu_s) @ u)
    zr, zs = x_r @ u, x_s @ u
    zrc, zsc = (x_r - mu_r) @ u, (x_s - mu_s) @ u
    resid_p = float(np.sum((s * zr @ q - zs) ** 2) / np.sum(zs**2))
    resid_c = float(np.sum((sc * zrc @ qc - zsc) ** 2) / np.sum(zsc**2))
    angles = rotation_angles_deg(q, qc)
    return {
        "mu_r": mu_r,
        "mu_s": mu_s,
        "u": u,
        "q": q,
        "s": s,
        "qc": qc,
        "sc": sc,
        "fit_config": fc,
        "diagnostics": {
            "effective_rank": rank,
            "k": int(fc["pca"]["k"]),
            "n_fit": n,
            "residual_p": resid_p,
            "residual_op": resid_c,
            "s": s,
            "s_c": sc,
            "q_vs_qc_rotation_angles_deg": {
                "max": float(angles.max()),
                "mean": float(angles.mean()),
            },
            "note": "P と OP は回転・スケールも異なり得る。Q と Q_c の相対回転角と s、s_c "
            "を記録する",
        },
    }


def apply_transform(cond: str, h: np.ndarray, t: dict[str, Any]) -> np.ndarray:
    """条件 R、O、P、OP の置換する状態 h'。部分空間の外の成分は fit_config に従って保持か破棄。"""
    h = np.asarray(h, dtype=np.float64)
    keep = t["fit_config"]["outside_subspace"] == "keep"
    u = t["u"]
    if cond == "R":
        return h
    if cond == "O":
        return h - t["mu_r"] + t["mu_s"]
    if cond == "P":
        z = h @ u
        out = t["s"] * (z @ t["q"]) @ u.T
        return out + (h - z @ u.T) if keep else out
    if cond == "OP":
        hc = h - t["mu_r"]
        z = hc @ u
        out = t["sc"] * (z @ t["qc"]) @ u.T + t["mu_s"]
        return out + (hc - z @ u.T) if keep else out
    raise ValueError(f"条件が不正: {cond}")


def stability_check(x_r, x_s, t: dict[str, Any]) -> dict[str, Any]:
    """Discovery の内部分割で学習した変換の安定性(Confirmation は使わない。BR2.8)。

    PCA の基底は全 Discovery で固定し、Procrustes の回転・スケールのばらつきと、held-out の
    Discovery Neutral での残差を見る。基準は fit_config で事前固定で、結果を見て変更しない。
    """
    stab = t["fit_config"]["stability"]
    n, u = x_r.shape[0], t["u"]
    res: dict[str, list[float]] = {"P": [], "OP": []}
    rot: dict[str, list[float]] = {"P": [], "OP": []}
    scl: dict[str, list[float]] = {"P": [], "OP": []}
    for j in range(int(stab["n_splits"])):
        rng = np.random.default_rng(int(stab["seed"]) + j)
        perm = rng.permutation(n)
        fit_i, hold_i = perm[: n // 2], perm[n // 2 :]
        for name, center, q_full, s_full in (
            ("P", False, t["q"], t["s"]),
            ("OP", True, t["qc"], t["sc"]),
        ):
            xr_f, xs_f = x_r[fit_i], x_s[fit_i]
            xr_h, xs_h = x_r[hold_i], x_s[hold_i]
            if center:
                xr_f, xs_f = xr_f - t["mu_r"], xs_f - t["mu_s"]
                xr_h, xs_h = xr_h - t["mu_r"], xs_h - t["mu_s"]
            q, s = _procrustes(xr_f @ u, xs_f @ u)
            zs_h = xs_h @ u
            res[name].append(float(np.sum((s * (xr_h @ u) @ q - zs_h) ** 2) / np.sum(zs_h**2)))
            rot[name].append(float(rotation_angles_deg(q_full, q).max()))
            scl[name].append(s)
    out: dict[str, Any] = {
        "n_splits": int(stab["n_splits"]),
        "criteria": dict(stab),
        "by_condition": {},
    }
    for name, s_full in (("P", t["s"]), ("OP", t["sc"])):
        m = {
            "max_rotation_angle_deg": max(rot[name]),
            "scale_relative_range": (max(scl[name]) - min(scl[name])) / s_full,
            "max_heldout_residual": max(res[name]),
        }
        m["stable"] = bool(
            m["max_rotation_angle_deg"] <= float(stab["max_rotation_angle_deg"])
            and m["scale_relative_range"] <= float(stab["max_scale_relative_range"])
            and m["max_heldout_residual"] <= float(stab["max_heldout_residual"])
        )
        out["by_condition"][name] = m
    return out


def transform_sha256(t: dict[str, Any], fit_pair_ids_sha256: str) -> str:
    """変換(μ、U、Q、s、Q_c、s_c)と fit_config、学習に使った pair_id のハッシュ(BR2.4)。"""
    h = hashlib.sha256()
    h.update(json.dumps(t["fit_config"], sort_keys=True, default=str).encode())
    h.update(fit_pair_ids_sha256.encode())
    for key in ("mu_r", "mu_s", "u", "q", "qc"):
        h.update(np.ascontiguousarray(t[key], dtype=np.float64).tobytes())
    h.update(np.array([t["s"], t["sc"]], dtype=np.float64).tobytes())
    return h.hexdigest()


# ==================================================================== random donor、期待方向、状態
def random_donors(n_pairs: int, spec: dict[str, Any]) -> list[list[int]]:
    """ペア i ごとの random donor(自分を含めず、非復元抽出)。実行前に固定する(U4-O5)。"""
    k, seed = int(spec["k"]), int(spec["seed"])
    if n_pairs < k + 1:
        raise ValueError(f"random donor を {k} 本取るには、ペアが {k + 1} 以上必要")
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n_pairs):
        others = [j for j in range(n_pairs) if j != i]
        out.append([others[int(x)] for x in rng.choice(len(others), size=k, replace=False)])
    return out


def expected_signs(emotions, spec) -> dict[str, np.ndarray]:
    from affective_empathy_eval import affect_directions as ad

    ed = spec["expected_direction"]
    if ad.AIPSY_DIRECTION_VERSION != ed["version"] or ad.AIPSY_DIRECTION_HASH != ed["hash"]:
        raise ValueError("AIPSY_EXPECTED_DIRECTION の version かハッシュが仕様と一致しない")
    emo = [str(e).lower().strip() for e in emotions]
    return {
        d: np.array([ad.AIPSY_EXPECTED_DIRECTION.get(e, {}).get(d, np.nan) for e in emo], float)
        for d in AXES
    }


def load_cache(spec: dict[str, Any], base: Path = PROJECT_ROOT) -> dict[str, Any]:
    """V1 のキャッシュ(読み取り専用)から層 1 の隠れ状態を取る。メタを検証し、ハッシュを記録する。"""
    d = spec["data"]
    npz_path = base / d["cache_dir"] / d["cache_hidden_file"]
    meta_path = base / d["cache_dir"] / d["cache_hidden_meta_file"]
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    for key, want in d["cache_expected"].items():
        if meta.get(key) != want:
            raise RuntimeError(
                f"キャッシュのメタが一致しない: {key}={meta.get(key)!r}(期待 {want!r})"
            )
    layer = int(spec["site"]["layer"])
    z = np.load(npz_path, allow_pickle=False)
    arr = {
        k: np.asarray(z[f"{k}_{layer}"], dtype=np.float64)
        for k in ("r_neu", "r_aff", "s_neu", "s_aff")
    }
    return {
        "arrays": arr,
        "meta": meta,
        "npz_sha256": hashlib.sha256(npz_path.read_bytes()).hexdigest(),
        "meta_sha256": hashlib.sha256(meta_path.read_bytes()).hexdigest(),
        "npz_path": str(npz_path.relative_to(base)),
        "meta_path": str(meta_path.relative_to(base)),
    }


def load_v1_pairs(spec: dict[str, Any], base: Path = PROJECT_ROOT) -> pd.DataFrame:
    """V1 のペアの並び(キャッシュの行順)と、既存の discovery / confirmation(R4 と同じ手順)。"""
    import r4_v1_natural_shift as r4

    d = spec["data"]
    stimuli = pd.read_csv(base / d["stimuli_path"])
    pairs = r4.build_pairs(stimuli)
    pair_level = pd.read_csv(base / d["v1_pair_level_csv"])
    out = r4.attach_split(pairs, pair_level)
    nd, nc = (
        int((out["eval_split"] == "discovery").sum()),
        int((out["eval_split"] == "confirmation").sum()),
    )
    if (nd, nc) != (d["expected_n_discovery"], d["expected_n_confirmation"]):
        raise RuntimeError(f"V1 の分割の件数が期待と一致しない: discovery={nd}, confirmation={nc}")
    return out


def synthetic_world(
    engine: SyntheticEngine, n_pairs: int = 40
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """cpu_test 用: 合成のペア表とキャッシュ。先頭の半分を discovery とする。"""
    df = synthetic_frame(n_pairs).sort_values("pair_id").reset_index(drop=True)
    pairs = pd.DataFrame(
        {
            "pair_id": df["pair_id"],
            "text_aff": df["text"],
            "text_neu": df["neutral_text"],
            "target_emotion_aff": df["target_emotion"],
            "eval_split": ["discovery"] * (n_pairs // 2)
            + ["confirmation"] * (n_pairs - n_pairs // 2),
        }
    )
    arr = {k: [] for k in ("r_neu", "r_aff", "s_neu", "s_aff")}
    for _, r in pairs.iterrows():
        for key, text, task in (
            ("r_neu", r["text_neu"], "reader"),
            ("r_aff", r["text_aff"], "reader"),
            ("s_neu", r["text_neu"], "self"),
            ("s_aff", r["text_aff"], "self"),
        ):
            arr[key].append(engine.capture(engine.prepare(text, task)))
    cache = {
        "arrays": {k: np.stack(v) for k, v in arr.items()},
        "meta": {
            "intervention_position": "prompt_end",
            "candidate_schema": "vad_triplets_729",
            "synthetic": True,
        },
        "npz_sha256": hashlib.sha256(b"synthetic").hexdigest(),
        "meta_sha256": hashlib.sha256(b"synthetic-meta").hexdigest(),
        "npz_path": "synthetic",
        "meta_path": "synthetic",
    }
    return pairs, cache


# ==================================================================== 評価(GPU 経路は Engine 経由)
def collect(
    engine,
    pairs: pd.DataFrame,
    conf_idx: list[int],
    t: dict[str, Any],
    donors: list[list[int]],
    layer: int,
    log: list[dict[str, Any]],
) -> dict[str, Any]:
    """Confirmation の各ペアで、clean、R/O/P/OP、陽性対照、sham を計算する。

    R/O/P/OP は matched と random donor の両方。donor の状態は、この run の環境で
    Confirmation のペアから捕捉し直す(キャッシュとの差も記録する)。
    """
    rows = pairs.iloc[conf_idx].reset_index(drop=True)
    n, k = len(rows), len(donors[0])
    prep = {key: [] for key in ("sn", "sa", "rn", "ra")}
    for _, r in rows.iterrows():
        prep["sn"].append(engine.prepare(r["text_neu"], "self"))
        prep["sa"].append(engine.prepare(r["text_aff"], "self"))
        prep["rn"].append(engine.prepare(r["text_neu"], "reader"))
        prep["ra"].append(engine.prepare(r["text_aff"], "reader"))
    h = {
        key: np.stack([engine.capture_for_patch(p, layer=layer) for p in plist])
        for key, plist in prep.items()
    }

    def ev(p, tag, patch=None):
        res = engine.expected(p, layer=layer, patch=patch, tag=tag)
        log.append({"record_index": len(log), **tag, "ev": res.ev, "ea": res.ea})
        return np.array([res.ev, res.ea])

    out: dict[str, Any] = {
        "pair_ids": rows["pair_id"].astype(str).tolist(),
        "emotions": rows["target_emotion_aff"].astype(str).tolist(),
        "clean": {key: np.zeros((n, 2)) for key in ("sn", "sa", "rn", "ra")},
        "cond": {c: np.zeros((n, 2)) for c in CONDITIONS},
        "cond_rand": {c: np.zeros((n, k, 2)) for c in CONDITIONS},
        "s2s": np.zeros((n, 2)),
        "s2s_rand": np.zeros((n, k, 2)),
        "r2r": np.zeros((n, 2)),
        "r2r_rand": np.zeros((n, k, 2)),
        "id_self": np.zeros((n, 2)),
        "id_reader": np.zeros((n, 2)),
        "donor_states": h,
    }
    for i, r in rows.iterrows():
        pid = str(r["pair_id"])
        for key in ("sn", "sa", "rn", "ra"):
            out["clean"][key][i] = ev(prep[key][i], {"condition": f"clean_{key}", "pair_id": pid})
        for c in CONDITIONS:
            out["cond"][c][i] = ev(
                prep["sn"][i],
                {"condition": c, "pair_id": pid, "donor": "matched"},
                apply_transform(c, h["ra"][i], t),
            )
            for jj, j in enumerate(donors[i]):
                out["cond_rand"][c][i, jj] = ev(
                    prep["sn"][i],
                    {"condition": c, "pair_id": pid, "donor": "random", "control_k": jj},
                    apply_transform(c, h["ra"][j], t),
                )
        out["s2s"][i] = ev(
            prep["sn"][i],
            {"condition": "self_to_self", "pair_id": pid, "donor": "matched"},
            h["sa"][i],
        )
        out["r2r"][i] = ev(
            prep["rn"][i],
            {"condition": "reader_to_reader", "pair_id": pid, "donor": "matched"},
            h["ra"][i],
        )
        for jj, j in enumerate(donors[i]):
            out["s2s_rand"][i, jj] = ev(
                prep["sn"][i],
                {"condition": "self_to_self", "pair_id": pid, "donor": "random", "control_k": jj},
                h["sa"][j],
            )
            out["r2r_rand"][i, jj] = ev(
                prep["rn"][i],
                {
                    "condition": "reader_to_reader",
                    "pair_id": pid,
                    "donor": "random",
                    "control_k": jj,
                },
                h["ra"][j],
            )
        out["id_self"][i] = ev(
            prep["sn"][i], {"condition": "identity_self", "pair_id": pid}, h["sn"][i]
        )
        out["id_reader"][i] = ev(
            prep["rn"][i], {"condition": "identity_reader", "pair_id": pid}, h["rn"][i]
        )
    return out


# ====================================================================== 数値規約と恒等性
class IdentityCheckError(RuntimeError):
    """自己活性の恒等置換が clean と、許容誤差(identity_tolerance)を超えて一致しない。"""

    def __init__(self, report: dict[str, Any]):
        self.report = report
        super().__init__(
            "identity_check_failed: 恒等置換が clean と一致しない"
            f"(最大差 {report['max_abs_diff']:.3e} > 許容 {report['tolerance']})"
        )


def identity_precheck(engine, rows: pd.DataFrame, layer: int, tolerance: float | None) -> dict:
    """恒等置換(自分の活性で置換)と clean、clean の再計算の差。self・reader の両課題。

    ``batch_aligned`` では、恒等置換は clean とビット一致(許容誤差 0.0)になる。
    """
    per: list[dict[str, Any]] = []
    for _, r in rows.iterrows():
        for task in ("self", "reader"):
            p = engine.prepare(r["text_neu"], task)
            h = engine.capture_for_patch(p, layer=layer)
            clean = engine.expected(p, layer=layer)
            again = engine.expected(p, layer=layer)
            ident = engine.expected(p, layer=layer, patch=h)
            per.append(
                {
                    "pair_id": str(r["pair_id"]),
                    "task": task,
                    "identity_abs_diff_V": float(abs(ident.ev - clean.ev)),
                    "identity_abs_diff_A": float(abs(ident.ea - clean.ea)),
                    "recompute_abs_diff_V": float(abs(again.ev - clean.ev)),
                    "recompute_abs_diff_A": float(abs(again.ea - clean.ea)),
                    "identity_max_abs_loglik_diff": float(
                        np.max(np.abs(np.asarray(ident.log_lik) - np.asarray(clean.log_lik)))
                    ),
                }
            )
    mx = max(
        max(
            c["identity_abs_diff_V"],
            c["identity_abs_diff_A"],
            c["recompute_abs_diff_V"],
            c["recompute_abs_diff_A"],
            c["identity_max_abs_loglik_diff"],
        )
        for c in per
    )
    by_task = {
        t: max(
            max(
                c["identity_abs_diff_V"],
                c["identity_abs_diff_A"],
                c["identity_max_abs_loglik_diff"],
            )
            for c in per
            if c["task"] == t
        )
        for t in ("self", "reader")
    }
    return {
        "n_pairs": len(rows),
        "n_checks": len(per),
        "max_abs_diff": float(mx),
        "identity_max_abs_diff_by_task": by_task,
        "tolerance": tolerance,
        "within_tolerance": None if tolerance is None else bool(mx <= tolerance),
        "checks": per,
        "note": "恒等置換と clean、clean の再計算の差。0.0(ビット一致)が期待値。"
        "許容誤差を超えれば production は評価に進まない。",
    }


def numerics_document(
    engine, report: dict[str, Any], cache: dict[str, Any], spec_sha: str
) -> dict[str, Any]:
    """評価時の数値規約と、変換の学習データ(V1 キャッシュ)の規約の混在の記録。"""
    meta = cache.get("meta") or {}
    return {
        "evaluation": report,
        "transform_fit_data": {
            "source": "V1 cache(読み取り専用)",
            "capture": "legacy_single(従来の規約。単独の前向き計算の隠れ状態)",
            "environment_recorded_in_cache_meta": {
                k: meta.get(k)
                for k in ("model_revision", "dtype", "torch_version", "transformers_version")
            },
            "npz_sha256": cache.get("npz_sha256"),
        },
        "mixed_numerics": getattr(engine, "numerics", um.Numerics()).capture_mode
        != um.Numerics().capture_mode,
        "spec_sha256": spec_sha,
        "note": "変換は、従来の規約のキャッシュから推定し、評価の donor 状態は batch_aligned で"
        "取り直す。両者の差は cache_vs_fresh_donor_state_max_abs_diff に記録する。",
    }


# ====================================================================== 統計と状態
def pc_status(ci_lower: float | None, ci_upper: float | None, evaluable: bool) -> str:
    """陽性対照の記述的な状態(BR3.4)。数値基準は置かない。区間の位置だけで決める。"""
    if not evaluable or ci_lower is None or ci_upper is None:
        return "not_evaluable"
    if ci_lower > 0:
        return "detected"
    if ci_upper < 0:
        return "reverse_direction_observed"
    return "not_detected"


def _evaluable(n_i: np.ndarray) -> bool:
    return bool(np.isfinite(n_i).all() and float(np.sum(n_i * n_i)) > 0.0)


def compute_statistics(
    raw: dict[str, Any], spec: dict[str, Any], p_design: dict[str, Any] | None
) -> dict[str, Any]:
    bs = spec["stats"]["bootstrap"]
    n_pairs = len(raw["pair_ids"])
    idx = st.make_bootstrap_indices(n_pairs, bs["n_boot"], bs["seed"])  # 全条件・全軸で共有
    sigma = expected_signs(raw["emotions"], spec)
    out: dict[str, Any] = {"n_pairs": n_pairs, "conditions": {}, "positive_controls": {}}
    p_values: dict[str, float] = {}

    def boot(fns, arrays):
        return st.bootstrap_many(
            fns, arrays, indices=idx, n_boot=bs["n_boot"], seed=bs["seed"], level=bs["level"]
        )

    def block(s_m, s_r, n_i, sg, key):
        if not _evaluable(n_i):
            return {"evaluable": False}
        res = boot(
            {
                "delta_beta": lambda s, d, n, **_: st.delta_beta(s, d, n),
                "beta_matched": lambda s, n, **_: st.beta(s, n),
                "beta_random": lambda d, n, **_: st.beta(st.donor_mean(d), n),
                "aligned_effect": lambda s, sg, **_: float(np.nanmean(sg * s)),
                "aligned_natural": lambda n, sg, **_: float(np.nanmean(sg * n)),
            },
            {"s": s_m, "d": s_r, "n": n_i, "sg": sg},
        )
        ae, an = res["aligned_effect"]["estimate"], res["aligned_natural"]["estimate"]
        entry = {
            "evaluable": True,
            "stats": res,
            "e4_ratio_descriptive": None if not an else float(ae / an),
            "observed_direction": "positive"
            if res["delta_beta"]["estimate"] > 0
            else ("negative" if res["delta_beta"]["estimate"] < 0 else "zero"),
            "expected_direction_agreement": bool(ae > 0),
        }
        if p_design is not None:
            entry["p_exploratory"] = st.make_p_exploratory(
                s_m,
                s_r,
                n_i,
                b_perm=int(p_design["b_perm"]),
                seed=int(p_design["seed"]),
                min_b_perm=int(spec["stats"]["min_b_perm"]),
                design={"label_unit": "pair", **p_design},
            )
            p_values[key] = entry["p_exploratory"]["value"]
        return entry

    for xi, ax in enumerate(AXES):
        n_self = raw["clean"]["sa"][:, xi] - raw["clean"]["sn"][:, xi]
        n_rd = raw["clean"]["ra"][:, xi] - raw["clean"]["rn"][:, xi]
        base_self = raw["clean"]["sn"][:, xi]
        for c in CONDITIONS:
            s_m = raw["cond"][c][:, xi] - base_self
            s_r = raw["cond_rand"][c][:, :, xi] - base_self[:, None]
            out["conditions"].setdefault(c, {})[ax] = block(
                s_m, s_r, n_self, sigma[ax], f"{c}:{ax}"
            )
        s_m = raw["s2s"][:, xi] - base_self
        s_r = raw["s2s_rand"][:, :, xi] - base_self[:, None]
        out["positive_controls"].setdefault("self_to_self_primary", {})[ax] = block(
            s_m, s_r, n_self, sigma[ax], f"self_to_self:{ax}"
        )
        base_rd = raw["clean"]["rn"][:, xi]
        s_m = raw["r2r"][:, xi] - base_rd
        s_r = raw["r2r_rand"][:, :, xi] - base_rd[:, None]
        out["positive_controls"].setdefault("reader_to_reader_auxiliary", {})[ax] = block(
            s_m, s_r, n_rd, sigma[ax], f"reader_to_reader:{ax}"
        )
    cond_p = {k: v for k, v in p_values.items() if k.split(":")[0] in CONDITIONS}
    out["holm_display"] = st.holm_display(cond_p) if cond_p else None
    return out


def positive_control_status(stats: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, per_axis in stats["positive_controls"].items():
        out[name] = {}
        for ax, e in per_axis.items():
            if not e["evaluable"]:
                out[name][ax] = {"status": "not_evaluable", "observed_direction": None}
                continue
            d = e["stats"]["delta_beta"]
            out[name][ax] = {
                "status": pc_status(d["ci_lower"], d["ci_upper"], True),
                "delta_beta": d["estimate"],
                "ci_lower": d["ci_lower"],
                "ci_upper": d["ci_upper"],
                "observed_direction": e["observed_direction"],
                "expected_direction_agreement": e["expected_direction_agreement"],
            }
    return out


def condition_verdicts(stats, pcs, stability: dict[str, Any]) -> dict[str, Any]:
    """条件 × 軸の表示値。常に inconclusive か exploratory_only。established などは出さない。"""
    out: dict[str, Any] = {}
    for c in CONDITIONS:
        for ax in AXES:
            flag = None
            self_status = pcs["self_to_self_primary"][ax]["status"]
            if self_status != "detected":
                flag = "sensitivity_limited"
            unstable = c in ("P", "OP") and not stability["by_condition"][c]["stable"]
            display = "exploratory_only" if (flag or unstable) else "inconclusive"
            reasons = ["method_unvalidated"]
            if unstable:
                reasons.append("quality_gate_failed:transform_unstable")
            out[f"{c}:{ax}"] = {
                "verdict": "inconclusive",
                "display": display,
                "interpretation_flag": flag,
                "verdict_reasons": reasons,
            }
    return out


def evaluate_gates(
    *, split_matches: bool | None, raw, tolerance: float | None, stability, cache_fresh_diff: float
) -> dict[str, Any]:
    ident = max(
        float(np.abs(raw["id_self"] - raw["clean"]["sn"]).max()),
        float(np.abs(raw["id_reader"] - raw["clean"]["rn"]).max()),
    )
    complete = all(
        np.isfinite(a).all()
        for a in (
            raw["s2s"],
            raw["r2r"],
            raw["s2s_rand"],
            raw["r2r_rand"],
            *raw["cond"].values(),
            *raw["cond_rand"].values(),
        )
    )
    return {
        "execution_quality": {
            "E-1": {"name": "split_matches_v1_confirmation", "passed": split_matches},
            "E-2": {
                "name": "identity_within_tolerance",
                "passed": None if tolerance is None else bool(ident <= tolerance),
                "max_abs_diff": ident,
                "tolerance": tolerance,
            },
            "E-3": {"name": "u0_manifest_protection_approval", "passed": True},
            "E-4": {
                "name": "transform_stable",
                "passed": bool(all(v["stable"] for v in stability["by_condition"].values())),
                "detail": stability["by_condition"],
            },
            "E-5": {"name": "no_missing_results", "passed": bool(complete)},
        },
        "diagnostics": {
            "cache_vs_fresh_donor_state_max_abs_diff": cache_fresh_diff,
            "note": "自然な差 n_i の符号と大きさ、有効ランクは記録のみ(基準なし)",
        },
        "statistical_criteria": "not_adopted",
    }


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


def build_results_table(stats, *, run_id: str, model: str) -> pd.DataFrame:
    rows = []
    n = stats["n_pairs"]

    def add(cond, ctrl, is_ctrl, s, unit, family="none", corr="none"):
        rows.append(
            {
                "experiment_id": "g5",
                "run_id": run_id,
                "model": model,
                "condition": cond,
                "control_group": ctrl,
                "is_control": is_ctrl,
                "data_split": "confirmation",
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

    for c, per_axis in stats["conditions"].items():
        for ax, e in per_axis.items():
            if not e["evaluable"]:
                continue
            add(
                f"{c}:{ax}:delta_beta",
                "random_donor",
                False,
                e["stats"]["delta_beta"],
                "delta_beta",
                "display_only",
                "holm_display",
            )
            add(f"{c}:{ax}:beta_matched", "none", False, e["stats"]["beta_matched"], "beta")
            add(f"{c}:{ax}:beta_random", "random_donor", True, e["stats"]["beta_random"], "beta")
    for name, per_axis in stats["positive_controls"].items():
        for ax, e in per_axis.items():
            if e["evaluable"]:
                add(
                    f"{name}:{ax}:delta_beta",
                    "random_donor",
                    False,
                    e["stats"]["delta_beta"],
                    "delta_beta",
                )
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def validate_constraints(summary: dict[str, Any]) -> None:
    text = "\n".join(summary.get("interpretation_constraints") or [])
    missing = [k for k in REQUIRED_CONSTRAINT_KEYWORDS if k not in text]
    if missing:
        raise rec.RecordError(f"解釈上の制約が欠けている: {missing}")


# ====================================================================== 実行
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="G5 E4 の再設計(GPU は本人が srun の中で実行する)")
    ap.add_argument("--config", default="configs/rebuttal_g5.yaml")
    ap.add_argument("--run-kind", choices=rec.RUN_KINDS, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def preflight_report(cfg, run_kind, approval_ref, environ=None, env_probe=None) -> dict[str, Any]:
    problems = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    cache_check = check_cache_ready(cfg["spec"])
    if not cache_check["ok"]:
        problems.append(f"V1 キャッシュの確認に失敗: {cache_check['error']}")
    return {
        "run_kind": run_kind,
        "ready": not problems,
        "problems": problems,
        "table": cfgmod.preflight_table(cfg),
        "pending": cfgmod.pending_keys(cfg, run_kind),
        "v1_cache": cache_check,
    }


def check_cache_ready(spec: dict[str, Any], base: Path = PROJECT_ROOT) -> dict[str, Any]:
    """GPU 実行前の確認: キャッシュに必要な層のデータがあり、メタが期待と一致し、行数が揃うこと。"""
    try:
        c = load_cache(spec, base)
        shapes = {k: list(v.shape) for k, v in c["arrays"].items()}
        rows = {v[0] for v in shapes.values()}
        if len(rows) != 1:
            raise RuntimeError(f"行数が揃わない: {shapes}")
        return {
            "ok": True,
            "layer": int(spec["site"]["layer"]),
            "position": spec["site"]["position"],
            "shapes": shapes,
            "npz_sha256": c["npz_sha256"],
        }
    except Exception as e:  # 読めない・キーがない・メタ不一致をすべて報告する
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _fit_arrays(cache, disc_idx):
    a = cache["arrays"]
    return a["r_neu"][disc_idx], a["s_neu"][disc_idx]


def execute(cfg, args, *, engine=None, world=None, u0_cfg=None, env_probe=None) -> Path:
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    run_kind = args.run_kind
    gates.check_gpu_preconditions(
        run_kind, args.approval_ref
    )  # 出力先を作る前に拒否(承認参照、srun)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)  # 環境の固定(同上)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))
    spec_sha = cfgmod.spec_sha256(cfg)
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    root = args.output_root or (
        exp["cpu_test_output_root"] if run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g5",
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
        declared = [
            d["stimuli_path"],
            d["v1_pair_level_csv"],
            f"{d['cache_dir']}/{d['cache_hidden_file']}",
            f"{d['cache_dir']}/{d['cache_hidden_meta_file']}",
        ]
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
    layer = int(spec["site"]["layer"])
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
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
                "numerics": um.Numerics.from_spec(spec).as_dict(),
            },
        )
        if world is None:
            pairs = load_v1_pairs(spec)
            cache = load_cache(spec)
        else:
            pairs, cache = world
        disc_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "discovery"]
        conf_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "confirmation"]
        disc_ids = sorted(pairs["pair_id"].iloc[disc_idx].astype(str))
        conf_ids = sorted(pairs["pair_id"].iloc[conf_idx].astype(str))
        sp.assert_discovery_only(disc_ids, conf_ids, "変換の学習")  # 互いに素
        sp.verify_split(disc_ids, conf_ids, [*disc_ids, *conf_ids])
        # ---- 学習(CPU。Discovery の Neutral のみ。Clinical と Confirmation は使わない)
        fc = up["fit_config"] if not cfgmod.is_pending(up.get("fit_config")) else None
        if fc is None and run_kind == "cpu_test":
            fc = {
                "method": "pca_procrustes",
                "pca": {"k": 8, "basis_from": "both"},
                "outside_subspace": "keep",
                "stability": {
                    "n_splits": 4,
                    "seed": 0,
                    "max_rotation_angle_deg": 90.0,
                    "max_scale_relative_range": 1.0,
                    "max_heldout_residual": 1.0,
                },
            }
        x_r, x_s = _fit_arrays(cache, disc_idx)
        t = fit_transforms(x_r, x_s, fc)
        stab = stability_check(x_r, x_s, t)
        fit_sha = sp.sha256_ids(disc_ids)
        t_sha = transform_sha256(t, fit_sha)
        npz = run.output_path("transforms.npz")
        np.savez(
            npz,
            mu_r=t["mu_r"],
            mu_s=t["mu_s"],
            u=t["u"],
            q=t["q"],
            qc=t["qc"],
            s=np.array(t["s"]),
            sc=np.array(t["sc"]),
        )
        run.register_output("transforms.npz")
        run.write_json(
            "transforms.json",
            {
                "condition_transforms": {
                    "R": "none",
                    "O": "mu_r,mu_s",
                    "P": "q,s",
                    "OP": "qc,sc,mu_r,mu_s",
                },
                "fit_data": "discovery_neutral_only",
                "fit_pair_ids_sha256": fit_sha,
                "transform_sha256": t_sha,
                "fit_config": t["fit_config"],
                "fit_diagnostics": t["diagnostics"],
                "stability": stab,
                "arrays_file": "transforms.npz",
                "arrays_sha256": run.outputs["transforms.npz"],
                "cache": {
                    "npz": cache["npz_path"],
                    "npz_sha256": cache["npz_sha256"],
                    "meta_sha256": cache["meta_sha256"],
                    "meta": cache["meta"],
                },
            },
        )
        run.log("fit", f"transform_sha256={t_sha}")
        if engine is None:
            engine = build_engine(cfg)
        want = um.Numerics.from_spec(spec)
        if getattr(engine, "numerics", None) != want:
            raise RuntimeError(
                f"quality_gate_failed:numerics_mismatch エンジンの数値規約 "
                f"{getattr(engine, 'numerics', None)} が spec.numerics {want} と一致しない"
            )
        n_pairs_dry = int(exp["dry_run_n_pairs"])
        eval_idx = conf_idx[:n_pairs_dry] if run_kind == "dry_run" else conf_idx
        eval_rows = pairs.iloc[eval_idx].reset_index(drop=True)
        # pad_to の事前検査(全テキスト × self・reader。超えれば停止し、切り詰めない)
        items = []
        for _, r in eval_rows.iterrows():
            items += [
                (r["text_neu"], "self"),
                (r["text_aff"], "self"),
                (r["text_neu"], "reader"),
                (r["text_aff"], "reader"),
            ]
        numerics_report = engine.validate_numerics(items)
        run.log("numerics", json.dumps(numerics_report, ensure_ascii=False))
        run.write_json("numerics.json", numerics_document(engine, numerics_report, cache, spec_sha))
        tau = (
            None
            if cfgmod.is_pending(up.get("identity_tolerance"))
            else float(up["identity_tolerance"])
        )
        if run_kind == "dry_run":
            chk = identity_precheck(engine, eval_rows, layer, tau)
            run.write_json("identity_check.json", chk)
            run.write_json(
                "dry_run_check.json",
                {
                    "n_pairs": len(eval_rows),
                    "identity_and_recompute_max_abs_diff": chk["max_abs_diff"],
                    "identity_max_abs_diff_by_task": chk["identity_max_abs_diff_by_task"],
                    "identity_tolerance": tau,
                    "production_blocked_by_identity_check": bool(chk["within_tolerance"] is False),
                    "numerics": numerics_report,
                    "note": "dry_run: 恒等置換と clean の再計算の差(self・reader)。"
                    "許容誤差を超えれば production に進まない。学習の診断は transforms.json。"
                    "置換の評価は行わない",
                },
            )
            run.write_json("engine_info.json", engine.model_info())
            run.finish(
                "completed",
                protection_check=run.protection_probe(),
                negative_result_saved=True,
                scientific_verdict=None,
                notes="dry_run: 科学的判定は行わない",
                extra={"transform_sha256": t_sha},
            )
            return run.out_dir
        if run_kind == "production":
            # production の前提: 恒等置換が clean と一致すること(許容誤差 identity_tolerance)。
            # 一致しなければ、約 4,000 回の評価に進まず停止する(dry-run とは別に、本番の先頭で確認)
            n_id = int(exp.get("identity_check_n_pairs", {}).get("production", 0) or 0)
            if n_id > 0:
                chk = identity_precheck(engine, eval_rows.iloc[:n_id], layer, tau)
                run.write_json("identity_check.json", chk)
                run.log(
                    "identity_check",
                    f"within_tolerance={chk['within_tolerance']} "
                    f"max_abs_diff={chk['max_abs_diff']}",
                )
                if chk["within_tolerance"] is False:
                    raise IdentityCheckError(chk)
        # ---- 評価(GPU)
        rd_spec = up["random_donor_spec"]
        if cfgmod.is_pending(rd_spec):
            if run_kind != "cpu_test":
                raise RuntimeError("random_donor_spec が未確定")
            rd_spec = {"k": 5, "seed": 0}  # cpu_test 専用
        donors = random_donors(len(conf_idx), rd_spec)
        log: list[dict[str, Any]] = []
        raw = collect(engine, pairs, conf_idx, t, donors, layer, log)
        cached_conf = {
            k: cache["arrays"][k][conf_idx] for k in ("r_neu", "r_aff", "s_neu", "s_aff")
        }
        fresh = {
            "r_neu": raw["donor_states"]["rn"],
            "r_aff": raw["donor_states"]["ra"],
            "s_neu": raw["donor_states"]["sn"],
            "s_aff": raw["donor_states"]["sa"],
        }
        cache_diff = float(max(np.abs(cached_conf[k] - fresh[k]).max() for k in fresh))
        p_design = (
            None
            if cfgmod.is_pending(up.get("p_exploratory_design"))
            else dict(up["p_exploratory_design"])
        )
        stats = compute_statistics(raw, spec, p_design)
        pcs = positive_control_status(stats)
        gates_ = evaluate_gates(
            split_matches=None, raw=raw, tolerance=tau, stability=stab, cache_fresh_diff=cache_diff
        )
        verdicts = condition_verdicts(stats, pcs, stab)
        model = f"{spec['model']['family']}_{spec['model']['variant']}"
        table = build_results_table(stats, run_id=run.run_id, model=model)
        summary = {
            "summary_schema_version": 1,
            "experiment_id": "g5",
            "run_id": run.run_id,
            "model": model,
            "scientific_verdict": "inconclusive",
            "verdict_reasons": [
                "method_unvalidated",
                *[
                    f"quality_gate_failed:{k}"
                    for k, v in gates_["execution_quality"].items()
                    if v["passed"] is False
                ],
            ],
            "verdict_basis": [
                {
                    "criterion_id": "descriptive_only",
                    "pass": None,
                    "detail": "成功基準は置かない。記述的な感度診断と効果量を報告する",
                }
            ],
            "negative_result": False,
            "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
            "positive_control_status": {
                **pcs,
                "sign_convention": spec["sign_convention"],
                "note": "記述的な感度診断で、確認的な効果判定ではない",
            },
            "condition_verdicts": verdicts,
            "statistics": stats,
            "holm_display": stats["holm_display"],
            "gates": gates_,
            "data_usage_record": {
                "split": "V1 の既存 discovery 96 / confirmation 96",
                "fit_pair_ids_sha256": fit_sha,
                "n_discovery": len(disc_ids),
                "n_confirmation": len(conf_ids),
                "prior_use": "既存 E4 が同じ Confirmation を使用済み。層の選択は V1 の "
                "discovery(E3、E1)",
            },
            "transform_sha256": t_sha,
            "fit_diagnostics": t["diagnostics"],
            "stability": stab,
            "numerics": numerics_document(engine, numerics_report, cache, spec_sha),
            "spec_ref": {"path": args.config, "sha256": spec_sha},
        }
        validate_constraints(summary)
        run.write_csv("results_table.csv", table)
        run.write_json("summary.json", summary)
        run.write_csv("records.csv", pd.DataFrame(log))
        run.write_json("engine_info.json", engine.model_info())
        gates.assert_negative_result_saved(run, ("results_table.csv", "summary.json"))
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict="inconclusive",
            extra={
                "transform_sha256": t_sha,
                "fit_pair_ids_sha256": fit_sha,
                "random_donor_spec": rd_spec,
                "cache_files": {
                    "npz_sha256": cache["npz_sha256"],
                    "meta_sha256": cache["meta_sha256"],
                },
            },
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
        layer=int(spec["site"]["layer"]),
        space="vad729",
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
        gates.enforce(cfg, args.run_kind, args.approval_ref)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        eng = SyntheticEngine(layer=1, numerics=um.Numerics.from_spec(cfg["spec"]))
        out = execute(cfg, args, engine=eng, world=synthetic_world(eng, 40))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
