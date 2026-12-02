"""R2c（本文から再計算した語数での語数交絡）の単体テスト。GPU・モデル重みは使わない。"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

import r2b_wordcount_control as r2b  # noqa: E402
import r2c_wordcount_recomputed as r2c  # noqa: E402

EMOTIONS = [
    "rage",
    "terror",
    "grief",
    "ecstasy",
    "amazement",
    "vigilance",
    "loathing",
    "admiration",
]


def _frame(n_pairs=192, seed=0):
    """R2b と同じ列に `text` を足した合成データ。本文の語数は保存済み word_count とずらす。"""
    rng = np.random.default_rng(seed)
    emo = np.array([EMOTIONS[i % 8] for i in range(n_pairs)])
    shared = rng.normal(size=n_pairs)
    rows = []
    for split, off in (("clinical", 1.0), ("neutral", 0.0)):
        n_words = rng.integers(8, 30, n_pairs) + (rng.integers(0, 12, n_pairs) if off else 0)
        texts = [
            " ".join(["word"] * int(k)) + ". " + " ".join(["more"] * int(k % 5 + 1)) + "."
            for k in n_words
        ]
        d = {
            "id": [f"{split}_{i}" for i in range(n_pairs)],
            "text": texts,
            "split": split,
            "pair_id": [f"P{i}" for i in range(n_pairs)],
            "target_emotion": emo,
            # 保存済み列は本文の語数とは別の乱数（定義が違う場合を模す）
            "word_count": rng.integers(60, 120, n_pairs)
            + (rng.integers(0, 30, n_pairs) if off else 0),
        }
        for ax in "vad":
            for pre in "wrs":
                d[f"{pre}_e{ax}"] = 5 + off * shared + rng.normal(0, 0.3, n_pairs)
        rows.append(pd.DataFrame(d))
    return pd.concat(rows, ignore_index=True)


def test_count_functions_on_known_strings():
    assert r2c.count_words("a b  c\n d") == 4
    assert r2c.count_words("  ") == 0
    assert r2c.count_chars("  ab c  ") == 4
    assert r2c.count_sentences("One. Two! Three? Four") == 4
    assert r2c.count_sentences("日本語。 二文目。") == 2
    assert r2c.count_sentences("no terminator") == 1
    assert r2c.count_sentences("   ") == 0
    # 小数点は文の区切りにならない（直後に空白が無い）
    assert r2c.count_sentences("It is 3.5 percent.") == 1


def test_with_metric_replaces_column_without_mutating_input():
    df = _frame(n_pairs=10)
    before = df["word_count"].copy()
    out = r2c.with_metric(df, "words")
    assert df["word_count"].equals(before)  # 元の表は変えない
    assert (out["word_count"] == df["text"].map(lambda t: len(t.split()))).all()
    same = r2c.with_metric(df, "stored_word_count")
    assert same["word_count"].equals(before)


def test_with_metric_rejects_bad_text_and_unknown_metric():
    df = _frame(n_pairs=10)
    bad = df.copy()
    bad.loc[0, "text"] = "   "
    with pytest.raises(ValueError, match="空文字"):
        r2c.with_metric(bad, "words")
    bad2 = df.copy()
    bad2.loc[0, "text"] = None
    with pytest.raises(ValueError, match="欠損"):
        r2c.with_metric(bad2, "chars")
    with pytest.raises(ValueError, match="未知"):
        r2c.with_metric(df, "tokens")
    with pytest.raises(ValueError, match="text 列"):
        r2c.with_metric(df.drop(columns="text"), "words")


def test_stored_metric_reproduces_r2b_exactly_and_c0_is_metric_independent():
    df = _frame()
    kw = dict(seed=42, n_boot=40, ci_level=0.95)
    base_rows, _, _ = r2b.analyze_model("m", df, **kw)
    stored_rows, _, _ = r2b.analyze_model("m", r2c.with_metric(df, "stored_word_count"), **kw)
    words_rows, _, _ = r2b.analyze_model("m", r2c.with_metric(df, "words"), **kw)
    b, s, w = (pd.DataFrame(r) for r in (base_rows, stored_rows, words_rows))
    key = ["axis", "analysis"]
    assert np.allclose(
        b.set_index(key)["estimate"], s.set_index(key)["estimate"], atol=0, equal_nan=True
    )
    # C0 は語数を使わないので定義によらず同じ
    c0 = lambda t: t[t["analysis"] == "C0"].set_index("axis")[["estimate", "ci_low", "ci_high"]]  # noqa: E731
    assert np.allclose(c0(b), c0(w), atol=1e-12)
    # 語数を使う条件は定義が違えば値が変わる
    c1 = lambda t: t[t["analysis"] == "C1"].set_index("axis")["estimate"]  # noqa: E731
    assert not np.allclose(c1(b), c1(w), atol=1e-6)


def test_compare_with_stored_sign_and_missing_rows():
    df = _frame()
    kw = dict(seed=42, n_boot=30, ci_level=0.95)
    stored = r2b.assign_fdr(pd.DataFrame(r2b.analyze_model("m", df, **kw)[0])[r2b.LONG_COLUMNS])
    new = r2b.assign_fdr(
        pd.DataFrame(r2b.analyze_model("m", r2c.with_metric(df, "words"), **kw)[0])[
            r2b.LONG_COLUMNS
        ]
    )
    new.insert(0, "metric", "words")
    cmp_df = r2c.compare_with_stored(new, stored)
    assert len(cmp_df) == len(new)
    x = cmp_df[(cmp_df["axis"] == "V") & (cmp_df["analysis"] == "C1")].iloc[0]
    assert x["diff_estimate"] == pytest.approx(x["estimate"] - x["stored_estimate"])
    # 保存側に対応行が無ければ例外
    with pytest.raises(ValueError, match="対応行"):
        r2c.compare_with_stored(new, stored[stored["analysis"] != "C1"])


def test_agreement_table_exact_match_and_difference():
    df = _frame(n_pairs=20)
    # 保存済み列を本文の語数に合わせると一致率 1
    df["word_count"] = df["text"].map(lambda t: len(t.split()))
    t = r2c.agreement_table({"m": df})
    w = t[t["metric"] == "words"].iloc[0]
    assert w["exact_match_rate_with_stored"] == 1.0 and w["max_abs_diff"] == 0.0
    c = t[t["metric"] == "chars"].iloc[0]
    assert c["exact_match_rate_with_stored"] < 1.0
    assert set(t["metric"]) == {"words", "chars", "sentences"}


def test_summaries_have_expected_keys_and_counts():
    df = _frame()
    rows = r2b.analyze_model("m", r2c.with_metric(df, "words"), seed=42, n_boot=30, ci_level=0.95)[
        0
    ]
    long = r2b.assign_fdr(pd.DataFrame(rows)[r2b.LONG_COLUMNS])
    s = r2c.summarize_metric(long)
    assert set(s) == set(r2b.CONDITIONS)
    assert s["C0"]["n_tests"] == 2  # 1 モデル × V/A
    assert "delta_r_max" in s["C1"] and "delta_r_max" not in s["C0"]


def test_metrics_registry_roles():
    assert r2c.METRICS["words"] == "primary_alternative"
    assert r2c.METRICS["stored_word_count"] == "reproduction_of_r2b"
    assert set(r2c.METRIC_FUNCS) == {"words", "chars", "sentences"}
