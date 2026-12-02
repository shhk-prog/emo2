"""G8 の新規データの作成・検査・分割の固定の道具(CPU のみ。モデルの評価はしない)のテスト。

設計(8 感情 × 6 ドメイン × 4 ペア)、正規化・完全一致、語数・情動語の品質確認、類似度の閾値、
分割の決定性と均等性、凍結の条件(追記専用、作成者と評価者の分離、人手の確認)、
config の固定を検証する。
埋め込みは偽の決定的なものを使う(実モデルの検査は slow テスト)。
"""

import copy
import hashlib
import json

import g8_data_tools as g8
import numpy as np
import pandas as pd
import pytest

EXISTING_LABELS = None


@pytest.fixture(scope="module")
def cfg():
    return g8.load_cfg()


@pytest.fixture(scope="module")
def existing(cfg):
    return g8.load_existing(cfg)


@pytest.fixture(scope="module")
def design(cfg, existing):
    return g8.build_design_table(cfg, existing)


VOCAB = [f"w{i}x" for i in range(3000)]


def _words(seed: str, n: int) -> str:
    rng = np.random.default_rng(int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16))
    return " ".join(rng.choice(VOCAB, size=n, replace=False))


def _filled(design: pd.DataFrame) -> pd.DataFrame:
    df = design.copy()
    df["creator"] = "author_a"
    df["text_aff"] = [_words(p + "|aff", 100) for p in df["pair_id"]]
    df["text_neu"] = [_words(p + "|neu", 98) for p in df["pair_id"]]
    return df


def fake_embed(texts):
    out = []
    for t in texts:
        h = hashlib.sha256(t.encode()).digest()
        v = np.random.default_rng(int.from_bytes(h[:8], "little")).normal(size=64)
        out.append(v / np.linalg.norm(v))
    return np.array(out, dtype=np.float32)


def _reviews(df, ok=True):
    return pd.DataFrame(
        {
            "pair_id": df["pair_id"],
            "reviewer": "reviewer_b",
            "clinical_reads_as_intended": ok,
            "neutral_not_emotional": True,
            "notes": "",
        }
    )


# ---------------------------------------------------------------- config の固定
def test_config_pins(cfg):
    assert cfg["replaces_primary_analysis"] is False
    assert cfg["authoring"] == {
        "creator": "human",
        "reviewer": "independent_researcher",
        "llm_assist": "not_used",
        "llm_usage_columns": ["llm_assist", "llm_model", "llm_prompt_ref", "llm_date"],
        "must_not_copy_existing": True,
    }
    d = cfg["dedup"]
    assert d["exact_match_after_normalization"] == "exclude"
    assert d["on_candidate"] == "human_review"  # 意味類似度は自動除外しない
    assert "cosine_threshold" not in d  # 0.85 の機械的除外は撤回
    e = d["embedding"]
    assert e["model"] == "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
    assert e["model_revision"] == "4328cf26390c98c5e3c738b4460a05b95f4911f5"
    assert e["pooling"] == "mean_masked" and e["text_prefix"] == "" and e["normalize"] == "l2"
    assert e["max_length"] == 256  # 切り詰めない(既存の 89.6% が 128 トークンを超える)
    assert d["calibration"] == {
        "population": "existing_clinical_nearest_neighbour",
        "percentile": 99,
        "method": "numpy_linear",
        "rounding": "ceil_4",
    }
    assert d["candidate_threshold"] == 0.7705  # 評価前に固定した数値
    assert cfg["split"]["rule"] == "alternate_within_cell_sorted_by_pair_id"
    assert cfg["data"]["expected_n_pairs"] == 192 and cfg["data"]["pairs_per_cell"] == 4
    assert cfg["data"]["output_dir"] == "g8/data"


# ---------------------------------------------------------------- 設計表
def test_design_table_shape_and_existing_domain_definitions(cfg, existing, design):
    assert len(design) == 192 and design["pair_id"].is_unique
    assert set(design["emotion"]) == set(cfg["data"]["emotions"])
    assert (design.groupby("emotion").size() == 24).all()
    assert (design.groupby(["emotion", "domain"]).size() == 4).all()
    assert (design["text_aff"] == "").all() and (design["text_neu"] == "").all()
    # ドメイン定義は既存を維持(感情 × ドメインのラベルが既存と一致)
    ex = existing.groupby(["emotion", "domain"])["domain_label"].first().to_dict()
    for _, r in design.drop_duplicates(["emotion", "domain"]).iterrows():
        assert ex[(r["emotion"], float(r["domain"]))] == r["domain_label"]
    assert list(design.columns) == g8.AUTHOR_COLUMNS


def test_design_ids_do_not_collide_with_existing(design, existing):
    assert set(design["pair_id"]).isdisjoint(set(existing["pair_id"].astype(str)))


# ---------------------------------------------------------------- 正規化・完全一致
def test_normalization(cfg):
    assert g8.normalize_text("  Hello,   WORLD!  ", cfg) == "hello world"
    assert g8.normalize_text("Ｈｅｌｌｏ　world.", cfg) == "hello world"  # NFKC


def test_exact_duplicates_within_new_and_against_existing(cfg):
    new = {"a|aff": "The dog ran.", "b|aff": "the  dog ran", "c|aff": "Other text"}
    ex = {"e1|aff": "Other   Text!"}
    d = g8.exact_duplicates(new, ex, cfg)
    assert {x["id"]: x["duplicate_of"] for x in d} == {"b|aff": "a|aff", "c|aff": "e1|aff"}


# ---------------------------------------------------------------- 品質確認
def test_quality_checks_flags(cfg):
    ok_aff, ok_neu = " ".join(["word"] * 100), " ".join(["word"] * 98)
    df = pd.DataFrame(
        {
            "pair_id": ["ok", "short", "emo", "empty", "diff"],
            "text_aff": [ok_aff, "too short", ok_aff, "", " ".join(["w"] * 160)],
            "text_neu": [
                ok_neu,
                ok_neu,
                ok_neu + " she felt rage today",
                ok_neu,
                " ".join(["w"] * 80),
            ],
        }
    )
    q = g8.quality_checks(df, cfg).set_index("pair_id")
    assert bool(q.loc["ok", "quality_pass"]) is True
    assert bool(q.loc["short", "wc_aff_ok"]) is False
    assert bool(q.loc["emo", "neutral_has_emotion_word"]) is True
    assert bool(q.loc["empty", "text_empty"]) is True
    assert bool(q.loc["diff", "wc_diff_ok"]) is False  # 160 − 80 = 80 > 37
    assert q["quality_pass"].sum() == 1


# ---------------------------------------------------------------- 類似度
def test_similarity_report_thresholds_and_scope(cfg):
    base = np.array([1.0, 0.0, 0.0], dtype=np.float32)

    def emb(texts):
        out = []
        for t in texts:
            if t.startswith("SAME"):
                out.append(base)
            elif t.startswith("NEAR"):
                v = np.array([0.9, 0.436, 0.0], dtype=np.float32)
                out.append(v / np.linalg.norm(v))  # cos ≈ 0.9
            else:
                h = int(hashlib.sha256(t.encode()).hexdigest()[:6], 16) % 997 + 3
                v = np.array([0.0, 1.0, h / 1000.0], dtype=np.float32)
                out.append(v / np.linalg.norm(v))
        return np.array(out)

    cfg = copy.deepcopy(cfg)
    cfg["dedup"]["candidate_threshold"] = 0.85
    cfg["dedup"]["report_thresholds"] = [0.85, 0.9, 0.99]
    new = {
        "n1|aff": "SAME text",
        "n1|neu": "SAME paraphrase",
        "n2|aff": "NEAR text",
        "n3|aff": "other",
    }
    ex = {"e1": "SAME existing"}
    rep = g8.similarity_report(new, ex, emb, cfg)
    pairs = {(f["id"], f["other"], f["scope"]) for f in rep["flagged"]}
    assert ("n1|aff", "e1", "existing") in pairs  # 既存との間
    assert ("n2|aff", "e1", "existing") in pairs  # cos ≈ 0.9 ≥ 0.85
    assert ("n1|aff", "n2|aff", "within_new") in pairs  # G8 内部(別のペア)
    # 同じペアの Clinical と Neutral(意図的にほぼ言い換え)は比較しない
    assert ("n1|aff", "n1|neu", "within_new") not in pairs
    assert all(f["cosine"] >= 0.85 for f in rep["flagged"])
    nn = rep["nearest_neighbour_to_existing_ge"]
    assert nn["0.85"] >= nn["0.99"]
    cfg2 = copy.deepcopy(cfg)
    cfg2["dedup"]["candidate_threshold"] = 0.99
    rep2 = g8.similarity_report(new, ex, emb, cfg2)
    assert not any(f["id"] == "n2|aff" for f in rep2["flagged"])


def test_unfixed_threshold_is_refused(cfg):
    bad = copy.deepcopy(cfg)
    bad["dedup"]["candidate_threshold"] = None
    with pytest.raises(g8.G8DataError, match="数値として固定"):
        g8.similarity_report({"a|aff": "x"}, {"e|aff": "y"}, fake_embed, bad)


def test_calibrate_threshold_is_99th_percentile_of_existing_nearest_neighbour(cfg):
    ex = pd.DataFrame({"text_aff": [f"t{i}" for i in range(200)]})

    def emb(texts):
        v = np.array([[1.0, i / 400.0] for i in range(len(texts))], dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    r = g8.calibrate_threshold(ex, emb, cfg)
    e = emb(ex["text_aff"].tolist())
    s = e @ e.T
    np.fill_diagonal(s, -1)
    raw = float(np.percentile(s.max(axis=1), 99))
    assert r["raw_percentile_value"] == raw and r["n"] == 200
    assert r["threshold_ceil_4"] >= raw and r["threshold_ceil_4"] - raw < 1e-4


# ---------------------------------------------------------------- 分割
def test_split_96_96_per_cell_deterministic_and_order_independent(cfg, design):
    sp = g8.assign_split(design, cfg)
    v = g8.verify_split(sp, cfg)
    assert v["as_expected"] and v["discovery"] == 96 and v["confirmation"] == 96
    assert (sp.groupby(["emotion", "domain", "eval_split"]).size() == 2).all()
    shuffled = design.sample(frac=1.0, random_state=1).reset_index(drop=True)
    sp2 = g8.assign_split(shuffled, cfg).set_index("pair_id")["eval_split"]
    assert (sp.set_index("pair_id")["eval_split"].sort_index() == sp2.sort_index()).all()
    assert g8.split_hash(sp) == g8.split_hash(g8.assign_split(shuffled, cfg))


# ---------------------------------------------------------------- 凍結
def test_freeze_happy_path_and_append_only(cfg, existing, design, tmp_path):
    df = _filled(design)
    m = g8.freeze(df, _reviews(df), cfg, tmp_path / "out", fake_embed, existing)
    assert m["frozen"] and m["n_pairs"] == 192 and m["model_evaluation_done"] is False
    assert m["dataset_sha256"] == g8.dataset_hash(df)
    sp = json.loads((tmp_path / "out" / "g8_split.json").read_text(encoding="utf-8"))
    assert len(sp["discovery"]) == 96 and len(sp["confirmation"]) == 96
    assert set(sp["discovery"]).isdisjoint(sp["confirmation"])
    with pytest.raises(g8.G8DataError, match="追記専用"):
        g8.freeze(df, _reviews(df), cfg, tmp_path / "out", fake_embed, existing)


def test_freeze_refuses_quality_failure_exact_duplicate_and_wrong_count(
    cfg, existing, design, tmp_path
):
    df = _filled(design)
    bad = df.copy()
    bad.loc[0, "text_neu"] = bad.loc[0, "text_neu"] + " she felt rage"
    with pytest.raises(g8.G8DataError, match="品質確認"):
        g8.freeze(bad, _reviews(bad), cfg, tmp_path / "o1", fake_embed, existing)
    dup = df.copy()
    dup.loc[1, "text_aff"] = dup.loc[0, "text_aff"].upper()
    with pytest.raises(g8.G8DataError, match="完全一致"):
        g8.freeze(dup, _reviews(dup), cfg, tmp_path / "o2", fake_embed, existing)
    with pytest.raises(g8.G8DataError, match="ペア数"):
        g8.freeze(
            df.iloc[:100], _reviews(df.iloc[:100]), cfg, tmp_path / "o3", fake_embed, existing
        )
    assert not (tmp_path / "o1").exists() and not (tmp_path / "o2").exists()


def test_flagged_similarity_goes_to_human_review_not_auto_exclusion(
    cfg, existing, design, tmp_path
):
    df = _filled(design)
    a, b = df.loc[0, "text_aff"], df.loc[1, "text_aff"]

    def emb(texts):
        v = fake_embed(texts)
        for i, t in enumerate(texts):  # 2 つの新規テキストを同じ埋め込みにする(候補になる)
            if t in (a, b):
                v[i] = np.eye(64, dtype=np.float32)[0]
        return v

    p0, p1 = df.loc[0, "pair_id"], df.loc[1, "pair_id"]
    # 評価者の判定がなければ固定しない
    with pytest.raises(g8.G8DataError, match="判定"):
        g8.freeze(df, _reviews(df), cfg, tmp_path / "o1", emb, existing)
    # distinct でも比較の記録(notes)がなければ固定しない
    rv = _reviews(df)
    rv["similarity_decision"] = ""
    rv["similarity_notes"] = ""
    rv.loc[rv["pair_id"].isin([p0, p1]), "similarity_decision"] = "distinct"
    with pytest.raises(g8.G8DataError, match="比較の記録"):
        g8.freeze(df, rv, cfg, tmp_path / "o2", emb, existing)
    # duplicate と判定されたら、本文の修正が必要
    rv2 = rv.copy()
    rv2.loc[rv2["pair_id"] == p0, ["similarity_decision", "similarity_notes"]] = [
        "duplicate",
        "同じ出来事",
    ]
    with pytest.raises(g8.G8DataError, match="重複と判定"):
        g8.freeze(df, rv2, cfg, tmp_path / "o3", emb, existing)
    # 出来事・登場人物・因果関係を比較した記録つきの distinct なら固定できる(自動除外はしない)
    rv.loc[rv["pair_id"].isin([p0, p1]), "similarity_notes"] = "出来事・登場人物・因果が別"
    m = g8.freeze(df, rv, cfg, tmp_path / "o4", emb, existing)
    assert m["frozen"] and m["similarity_candidates_reviewed"] == 2


def test_freeze_requires_independent_complete_passing_review(cfg, existing, design, tmp_path):
    df = _filled(design)
    same = _reviews(df)
    same["reviewer"] = "author_a"  # 作成者と同じ人物
    with pytest.raises(g8.G8DataError, match="同じ人物"):
        g8.freeze(df, same, cfg, tmp_path / "o1", fake_embed, existing)
    blank = _reviews(df)
    blank["reviewer"] = ""
    with pytest.raises(g8.G8DataError, match="氏名"):
        g8.freeze(df, blank, cfg, tmp_path / "o1b", fake_embed, existing)
    nocreator = df.copy()
    nocreator["creator"] = ""
    with pytest.raises(g8.G8DataError, match="作成者"):
        g8.freeze(nocreator, _reviews(nocreator), cfg, tmp_path / "o1c", fake_embed, existing)
    with pytest.raises(g8.G8DataError, match="全ペア分"):
        g8.freeze(df, _reviews(df).iloc[:10], cfg, tmp_path / "o2", fake_embed, existing)
    with pytest.raises(g8.G8DataError, match="不合格"):
        g8.freeze(df, _reviews(df, ok=False), cfg, tmp_path / "o3", fake_embed, existing)


def test_llm_usage_blocks_freezing(cfg, existing, design, tmp_path):
    """LLM による草案作成は使わない方針。使用の記録が 1 行でもあれば固定しない。"""
    df = _filled(design)
    df.loc[0, ["llm_assist", "llm_model", "llm_prompt_ref", "llm_date"]] = ["draft", "x", "p1", "d"]
    with pytest.raises(g8.G8DataError, match="LLM"):
        g8.freeze(df, _reviews(df), cfg, tmp_path / "o", fake_embed, existing)
    assert not (tmp_path / "o").exists()


def test_design_cli_does_not_overwrite(tmp_path, capsys):
    out = tmp_path / "sheet.csv"
    assert g8.main(["design", "--out", str(out)]) == 0
    assert len(pd.read_csv(out)) == 192
    assert g8.main(["design", "--out", str(out)]) == 3  # 上書きしない


@pytest.mark.slow
def test_real_embedder_is_reproducible_normalized_and_does_not_truncate(cfg):
    emb = g8.make_embedder(cfg)
    texts = ["The cat sat on the mat.", "A cat is sitting on a mat."]
    a, b = emb(texts), emb(texts)
    assert np.allclose(a, b, atol=1e-6) and np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-5)
    assert float(a[0] @ a[1]) > 0.7
    with pytest.raises(g8.G8DataError, match="切り詰めない"):
        emb(["word " * 400])


@pytest.mark.slow
def test_config_threshold_matches_recalibration_on_existing_scenarios(cfg, existing):
    r = g8.calibrate_threshold(existing, g8.make_embedder(cfg), cfg)
    assert r["threshold_ceil_4"] == cfg["dedup"]["candidate_threshold"]
