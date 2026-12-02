"""R2 / R3 再解析スクリプトの純関数のテスト（モデル・GPU 不要）。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from affective_empathy_eval.reanalysis import pearson

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = ROOT / "scripts" / "rebuttal" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_test_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r2 = _load("r2_behavioral_coupling")
r3 = _load("r3_mode_flatness")

EMOTIONS = [
    "grief",
    "terror",
    "rage",
    "loathing",
    "ecstasy",
    "admiration",
    "amazement",
    "vigilance",
]


def _synthetic_aipsy(seed: int = 0) -> pd.DataFrame:
    """raw CSV と同じ列構成の合成データ（8 感情 × 6 domain × 4 = 192 ペア）。"""
    rng = np.random.default_rng(seed)
    rows = []
    k = 0
    for e in EMOTIONS:
        for dom in range(1, 7):
            for v in range(4):
                pid = f"P_{e}-d{dom}-v{v}"
                tid = f"T_{e}-d{dom}" if v == 0 else np.nan
                base = rng.normal(5, 0.05, 3)
                shift = rng.normal(0, 0.05)
                for split, emo, inten, add in (
                    ("clinical", e, "peak", shift),
                    ("neutral", "neutral", "none", 0.0),
                ):
                    row = {
                        "id": f"{split}-{k}",
                        "emotion": emo,
                        "target_emotion": e,
                        "intensity": inten,
                        "domain": float(dom),
                        "domain_label": f"{split}-label-{e}-{dom}",
                        "pair_id": pid,
                        "triplet_id": tid,
                        "split": split,
                        "text": f"text {k}",
                    }
                    for t in ("w", "r", "s"):
                        for j, d in enumerate("vad"):
                            row[f"{t}_e{d}"] = base[j] + add + rng.normal(0, 0.01)
                            row[f"{t}_g{d}"] = 1
                        row[f"{t}_p555"] = 1 / 729
                    rows.append(row)
                if v == 0:
                    mod = dict(rows[-2])
                    mod.update(
                        {"id": f"moderate-{k}", "split": "moderate", "intensity": "moderate"}
                    )
                    mod["pair_id"] = np.nan
                    for t in ("w", "r", "s"):
                        for d in "vad":
                            mod[f"{t}_e{d}"] = (rows[-2][f"{t}_e{d}"] + rows[-1][f"{t}_e{d}"]) / 2
                    rows.append(mod)
                k += 1
    for i in range(48):
        row = {
            "id": f"cn-{i}",
            "emotion": "neutral",
            "target_emotion": "neutral",
            "intensity": "none",
            "domain": np.nan,
            "domain_label": "cn",
            "pair_id": np.nan,
            "triplet_id": np.nan,
            "split": "complex_neutral",
            "text": f"cn {i}",
        }
        for t in ("w", "r", "s"):
            for d in "vad":
                row[f"{t}_e{d}"] = 5 + rng.normal(0, 0.05)
                row[f"{t}_g{d}"] = 1
            row[f"{t}_p555"] = 1 / 729
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R2
# ---------------------------------------------------------------------------


def test_pair_clinical_neutral_matches_by_pair_id():
    df = _synthetic_aipsy()
    m = r2.pair_clinical_neutral(df)
    assert len(m) == 192
    assert (m["target_emotion_clin"] == m["target_emotion_neut"]).all()


def test_pair_clinical_neutral_rejects_duplicate_pair_id():
    df = _synthetic_aipsy()
    dup = df[df["split"] == "neutral"].iloc[[0]]
    with pytest.raises(ValueError):
        r2.pair_clinical_neutral(pd.concat([df, dup], ignore_index=True))


def test_triplet_frame_aligns_three_levels():
    t = r2.triplet_frame(_synthetic_aipsy())
    assert len(t) == 48
    assert (t["target_emotion_clin"] == t["target_emotion_mod"]).all()
    assert (t["target_emotion_clin"] == t["target_emotion_neut"]).all()


def test_eta_squared_known_values():
    y = np.array([0.0, 0.0, 2.0, 2.0])
    g = np.array(["a", "a", "b", "b"])
    assert r2.eta_squared(y, g) == pytest.approx(1.0)
    assert r2.eta_squared(np.array([1.0, 3.0, 1.0, 3.0]), g) == pytest.approx(0.0)
    assert np.isnan(r2.eta_squared(np.ones(4), g))


def test_null_upper_p_plus_one_correction():
    null = np.array([0.1, 0.2, 0.3, np.nan])
    assert r2.null_upper_p(null, 0.25) == pytest.approx(2 / 4)
    assert r2.null_upper_p(null, 1.0) == pytest.approx(1 / 4)
    assert np.isnan(r2.null_upper_p(np.array([np.nan]), 0.1))


def test_within_group_shuffle_keeps_pairs_inside_group():
    # Neutral 側が群内で定数なら、群内入替は Δ を変えない → null は matched と一致する
    groups = np.repeat(["a", "b", "c"], 5)
    rng = np.random.default_rng(1)
    cr, cs = rng.normal(size=15), rng.normal(size=15)
    nr = np.repeat([1.0, 2.0, 3.0], 5)
    ns = np.repeat([0.5, -0.5, 0.0], 5)
    null = r2.within_group_shuffled_pair_null(cr, nr, cs, ns, groups, 20, rng)
    assert np.allclose(null, pearson(cr - nr, cs - ns))


def test_add_fdr_excludes_d_axis():
    df = pd.DataFrame(
        {
            "model": ["m1", "m1", "m1", "m2"],
            "axis": ["V", "A", "D", "V"],
            "analysis": ["x", "x", "x", "x"],
            "p": [0.01, 0.04, 0.001, 0.03],
        }
    )
    out = r2.add_fdr(df)
    assert np.isnan(out.loc[2, "q"])
    assert out.loc[[0, 1, 3], "q"].notna().all()
    assert out.loc[0, "q"] == pytest.approx(0.03)


def test_analyze_model_reproduces_published_value():
    df = _synthetic_aipsy()
    m = r2.pair_clinical_neutral(df)
    d_r = m["r_ev_clin"] - m["r_ev_neut"]
    d_s = m["s_ev_clin"] - m["s_ev_neut"]
    published = pd.DataFrame(
        [
            {
                "model": "toy",
                "dimension": "V",
                "correlation_type": "delta_coupling",
                "r": pearson(d_r.values, d_s.values),
                "ci_low": 0.0,
                "ci_high": 1.0,
                "n_pairs": 192,
            }
        ]
    )
    cfg = {
        "seed": 1,
        "bootstrap_n": 20,
        "ci_level": 0.95,
        "r2_behavioral_coupling": {"n_shuffle": 20, "n_within_category_permutation": 20},
    }
    rows, emo_rows, repro, checks = r2.analyze_model("toy", df, cfg, published)
    v = [r for r in repro if r["axis"] == "V"][0]
    assert v["abs_diff_r"] < 1e-12
    assert checks["n_cells_emotion_x_domain"] == 48
    assert checks["cell_sizes"] == [4]
    assert len(emo_rows) == 8 * 3
    analyses = {r["analysis"] for r in rows}
    assert {"partial_emotion", "shuffle_null_mean", "triplet_moderate_minus_neutral"} <= analyses


# ---------------------------------------------------------------------------
# R3
# ---------------------------------------------------------------------------


class _CharTokenizer:
    """1 文字 = 1 トークンの最小 tokenizer（境界処理の検証用）。"""

    def encode(self, text, add_special_tokens=False):
        return [ord(c) for c in text]


def test_candidate_token_lengths_moves_trailing_space():
    tok = _CharTokenizer()
    lens = r3.candidate_token_lengths("Output: ", ['{"v":1}', '{"v":10}'], tok)
    # 末尾の空白は候補側に移るので +1
    assert lens == [8, 9]


def test_sign_test_drops_zeros_and_handles_all_zero():
    n_pos, n_neg, n_zero, p = r3.sign_test(np.array([1, 2, 0, 0, -1, 3]))
    assert (n_pos, n_neg, n_zero) == (3, 1, 2)
    assert 0 < p <= 1
    *_, p0 = r3.sign_test(np.zeros(5))
    assert np.isnan(p0)
    assert np.isnan(r3.wilcoxon_pratt(np.zeros(5)))


def test_aligned_signs_uses_a_priori_direction():
    s = r3.aligned_signs(pd.Series(["grief", "ecstasy", "neutral"]), "V")
    assert s[0] == -1 and s[1] == 1 and np.isnan(s[2])


def test_stuck_table_flags_constant_mode():
    df = _synthetic_aipsy()
    rows = r3.stuck_table(df, "toy")
    assert all(r["constant_across_all_stimuli"] for r in rows)
    df.loc[0, "r_gv"] = 9
    rows = r3.stuck_table(df, "toy")
    rv = [r for r in rows if r["task"] == "reader" and r["dim"] == "V"][0]
    assert not rv["constant_across_all_stimuli"]
    assert rv["n_unique_mode"] == 2


def test_mode_coupling_undefined_when_constant():
    cfg = {"seed": 0, "bootstrap_n": 10, "ci_level": 0.95}
    rows = r3.mode_coupling_rows("toy", _synthetic_aipsy(), cfg)
    dm = [r for r in rows if r["quantity"] == "delta_mode"]
    assert all(np.isnan(r["pearson"]) and r["undefined_reason"] for r in dm)


def test_mode_sensitivity_zero_shift_when_constant():
    cfg = {"seed": 0, "bootstrap_n": 10, "ci_level": 0.95}
    rows = r3.mode_sensitivity_rows("toy", _synthetic_aipsy(), cfg)
    assert len(rows) == 3 * 2
    assert all(r["frac_pairs_mode_changed"] == 0 for r in rows)
    assert all(np.isnan(r["sign_test_p"]) for r in rows)
