"""U0 u0_model(RQ1 と同じ分割、HFEngine の捕捉・置換・注入)のテスト。小さな実 torch モデルで CPU
検証。"""

from collections import namedtuple

import numpy as np
import pandas as pd
import pytest
import torch
import torch.nn as nn
import u0_fixtures as fx  # noqa: F401
import u0_model as um
from g1_rescore_v3_gate import split_pairs_like_rq1

from affective_empathy_eval.models.adapters import ModelAdapter

D = 16
VOCAB = 60


class _Layer(nn.Module):
    """残差 + 因果的な累積平均(位置 t の状態が、後ろの位置に影響する)。"""

    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(D, D)

    def forward(self, x):
        n = torch.arange(1, x.shape[1] + 1, device=x.device).view(1, -1, 1)
        return x + self.lin(x.cumsum(dim=1) / n)


class _TinyLM(nn.Module):
    def __init__(self, n_layers=3):
        super().__init__()
        torch.manual_seed(0)
        self.emb = nn.Embedding(VOCAB, D)
        self.layers = nn.ModuleList([_Layer() for _ in range(n_layers)])
        self.head = nn.Linear(D, VOCAB)
        for layer in self.layers:  # 置換・注入の効果が見えるよう、重みを大きめにする
            nn.init.normal_(layer.lin.weight, std=1.0)
        nn.init.normal_(self.head.weight, std=2.0)

    def forward(self, input_ids, attention_mask=None):
        h = self.emb(input_ids)
        for layer in self.layers:
            h = layer(h)
        return namedtuple("O", ["logits"])(logits=self.head(h))


class _Adapter(ModelAdapter):
    def get_layers(self):
        return self.model.layers

    def get_attn_module(self, i):
        return self.model.layers[i]

    def get_mlp_module(self, i):
        return self.model.layers[i]

    def get_final_norm(self):
        return nn.Identity()

    def get_lm_head(self):
        return self.model.head


class _Tok:
    pad_token_id = 0
    eos_token_id = 1

    def encode(self, text, add_special_tokens=False):
        return [ord(c) % 50 + 2 for c in text]

    def decode(self, ids):
        return "x" * len(ids)  # 1 文字 = 1 トークン(スパンの計算に使われる)

    def __call__(self, text, return_tensors="pt", add_special_tokens=False, **_):
        ids = torch.tensor([self.encode(text)])
        return {"input_ids": ids, "attention_mask": torch.ones_like(ids)}


@pytest.fixture(scope="module")
def engine():
    model = _TinyLM().eval()
    bundle = um.ModelBundle(
        tokenizer=_Tok(),
        model=model,
        adapter=_Adapter(model),
        device="cpu",
        dtype=torch.float32,
        model_id="tiny",
        revision="r0",
    )
    return um.HFEngine(bundle, layer=1, space="va81", batch_size=81)


def test_split_pairs_matches_rq1_split_and_is_pair_level():
    df = pd.DataFrame({"pair_id": [f"p{i % 40}" for i in range(80)], "text": list("x" * 80)})
    a_train, a_test = um.split_pairs_rq1(df, 0.7, 42)
    b_train, b_test = split_pairs_like_rq1(df, 0.7, 42)
    assert a_train["pair_id"].tolist() == b_train["pair_id"].tolist()
    assert a_test["pair_id"].tolist() == b_test["pair_id"].tolist()
    assert set(a_train["pair_id"]).isdisjoint(a_test["pair_id"])
    assert a_train["pair_id"].nunique() == 28 and a_test["pair_id"].nunique() == 12


def test_split_pairs_reproduces_rq1_sizes_for_192_pairs():
    df = pd.DataFrame({"pair_id": [f"p{i:03d}" for i in range(192)]})
    train, test = um.split_pairs_rq1(df, 0.7, 42)
    assert (len(train), len(test)) == (134, 58)  # RQ1 の train 134 / test 58


def test_split_pairs_requires_multiple_pairs():
    with pytest.raises(ValueError):
        um.split_pairs_rq1(pd.DataFrame({"pair_id": ["a", "a"]}), 0.7, 1)


def test_prepare_and_capture_are_deterministic_and_position_is_prompt_end(engine):
    prep = engine.prepare("I feel anxious today", "self")
    assert prep.pos == prep.enc["input_ids"].shape[1] - 1
    h1, h2 = engine.capture(prep), engine.capture(prep)
    assert h1.shape == (D,) and h1.dtype == np.float32 and np.array_equal(h1, h2)
    with pytest.raises(ValueError):
        engine.prepare("x", "unknown_task")


def test_identity_patch_equals_clean_and_alpha_zero_equals_clean(engine):
    neu = engine.prepare("It is a calm afternoon", "self")
    clean = engine.expected(neu)
    ident = engine.expected(neu, patch=engine.capture(neu))  # S2: 恒等置換
    assert ident.ev == pytest.approx(clean.ev, abs=1e-6)
    assert ident.ea == pytest.approx(clean.ea, abs=1e-6)
    assert np.allclose(ident.log_lik, clean.log_lik, atol=1e-6)
    zero = engine.expected(neu, inject={"direction": np.ones(D), "alpha": 0.0, "hidden_std": 2.0})
    assert zero.ev == pytest.approx(clean.ev, abs=1e-6)


def test_patch_with_other_state_and_injection_change_the_output(engine):
    neu = engine.prepare("It is a calm afternoon", "self")
    aff = engine.prepare("I cannot stop shaking with fear", "self")
    clean = engine.expected(neu)
    p1 = engine.expected(neu, patch=engine.capture(aff))  # P1: Clinical の状態を Neutral へ
    assert np.abs(p1.log_lik - clean.log_lik).max() > 1e-3
    inj = engine.expected(
        neu, inject={"direction": np.arange(D, dtype=float), "alpha": 4.0, "hidden_std": 3.0}
    )
    assert np.abs(inj.log_lik - clean.log_lik).max() > 1e-3
    # patch は Neutral の位置 pos だけを置換する(Clinical の文全体を入れるのではない)
    assert p1.log_lik.shape == (81,)


def test_patch_and_inject_are_mutually_exclusive(engine):
    neu = engine.prepare("It is calm", "self")
    with pytest.raises(ValueError, match="同時"):
        engine.expected(
            neu,
            patch=np.zeros(D),
            inject={"direction": np.ones(D), "alpha": 1.0, "hidden_std": 1.0},
        )


def test_patch_is_applied_only_inside_the_call(engine):
    neu = engine.prepare("It is a calm afternoon", "self")
    aff = engine.prepare("I cannot stop shaking with fear", "self")
    before = engine.expected(neu)
    _ = engine.expected(neu, patch=engine.capture(aff))
    after = engine.expected(neu)  # フックが残っていれば値が変わる
    assert np.allclose(before.log_lik, after.log_lik, atol=1e-9)


def test_recorder_receives_tags_and_does_not_change_outputs(engine):
    neu = engine.prepare("It is a calm afternoon", "self")
    base = engine.expected(neu)
    rows = []
    engine.recorder = rows.append
    try:
        tagged = engine.expected(neu, tag={"condition": "clean_neu", "pair_id": "p1"})
    finally:
        engine.recorder = None
    assert np.array_equal(base.log_lik, tagged.log_lik)
    assert len(rows) == 1 and rows[0]["condition"] == "clean_neu" and rows[0]["pair_id"] == "p1"
    assert "sum_log_likelihood" in rows[0]


def test_vad_space_has_729_candidates_and_bad_space_is_refused(engine):
    eng = um.HFEngine(engine.bundle, layer=1, space="vad729", batch_size=81)
    assert len(eng.candidates) == 729
    out = eng.expected(eng.prepare("It is calm", "self"))
    assert out.log_lik.shape == (729,) and 1.0 <= out.ev <= 9.0 and 1.0 <= out.ea <= 9.0
    with pytest.raises(ValueError):
        um.HFEngine(engine.bundle, layer=1, space="other")


def test_pair_texts_returns_matched_neutral_and_refuses_missing():
    df = pd.DataFrame(
        {
            "pair_id": ["a"],
            "text": ["I am scared"],
            "neutral_text": ["It is a table"],
            "condition": ["affective"],
        }
    )
    aff, neu = um.pair_texts(df.iloc[0], df)
    assert aff == "I am scared" and neu == "It is a table"
    df2 = pd.DataFrame({"pair_id": ["a"], "text": ["I am scared"], "condition": ["affective"]})
    with pytest.raises(ValueError):
        um.pair_texts(df2.iloc[0], df2)


# ---------------------------------------------------------------- 生成段階の位置(pre_V、pre_A)
# と層の指定
def test_generation_stage_positions_are_in_the_joint_sequence_and_ordered(engine):
    pv = engine.prepare("I feel very low today", "self", "pre_V")
    pa = engine.prepare("I feel very low today", "self", "pre_A")
    pe = engine.prepare("I feel very low today", "self", "prompt_end")
    assert pv.stage == "pre_V" and pa.stage == "pre_A"
    assert pe.pos < pv.pos < pa.pos < pv.joint["seq_len"]
    assert pv.joint["cand_start"] > pe.pos
    with pytest.raises(ValueError, match="self 課題"):
        engine.prepare("x", "reader", "pre_V")
    with pytest.raises(ValueError, match="stage"):
        engine.prepare("x", "self", "response_end")


def test_stage_capture_and_patch_semantics(engine):
    pv = engine.prepare("It is a calm afternoon", "self", "pre_V")
    h = engine.capture(pv)
    assert h.shape == (D,)
    clean = engine.expected(pv)
    ident = engine.expected(pv, patch=h)  # 恒等の置換(replace)は clean と一致
    assert np.allclose(ident.log_lik, clean.log_lik, atol=1e-6)
    zero = engine.expected(pv, inject={"direction": np.ones(D), "alpha": 0.0, "hidden_std": 2.0})
    assert np.allclose(zero.log_lik, clean.log_lik, atol=1e-6)
    inj = engine.expected(
        pv, inject={"direction": np.arange(D, dtype=float), "alpha": 4.0, "hidden_std": 3.0}
    )
    assert np.abs(inj.log_lik - clean.log_lik).max() > 1e-3
    rep = engine.expected(pv, patch=h + 5.0)
    assert np.abs(rep.log_lik - clean.log_lik).max() > 1e-3


def test_capture_all_layers_matches_per_layer_capture(engine):
    prep = engine.prepare("It is a calm afternoon", "self")
    allh = engine.capture_all_layers(prep)
    assert allh.shape == (3, D)
    for li in range(3):
        assert np.allclose(allh[li], engine.capture(prep, layer=li), atol=1e-6)


def test_layer_argument_selects_where_the_intervention_acts(engine):
    neu = engine.prepare("It is a calm afternoon", "self")
    inj = {"direction": np.arange(D, dtype=float), "alpha": 4.0, "hidden_std": 3.0}
    a = engine.expected(neu, layer=0, inject=inj)
    b = engine.expected(neu, layer=2, inject=inj)
    c = engine.expected(neu, inject=inj)  # 既定は engine.layer = 1
    d = engine.expected(neu, layer=1, inject=inj)
    assert np.abs(a.log_lik - b.log_lik).max() > 1e-4
    assert np.allclose(c.log_lik, d.log_lik)


def test_topic_probs_are_a_distribution_and_only_for_prompt_end(engine):
    prep = engine.prepare("It is a calm afternoon", "topic")
    p = engine.topic_probs(prep)
    assert p.shape == (4,) and p.sum() == pytest.approx(1.0)
    q = engine.topic_probs(
        prep, inject={"direction": np.arange(D, dtype=float), "alpha": 4.0, "hidden_std": 3.0}
    )
    assert 0.0 < 0.5 * np.abs(p - q).sum() <= 1.0
    with pytest.raises(ValueError, match="prompt_end"):
        engine.topic_probs(engine.prepare("x y z", "self", "pre_V"))


# ============================================================ 数値規約(案 C: batch_aligned)
class _ShapeSensitiveLM(_TinyLM):
    """前向き計算の長さ L に依存する擾乱を埋め込みに加える(bf16 の形状依存の丸めの模型)。

    実モデルでは、同じ位置の活性の丸めが、前向き計算の形(1, T)か (81, L) かで変わる。
    ここでは L の関数としての決定的な擾乱で、それを再現する。
    """

    def forward(self, input_ids, attention_mask=None):
        h = self.emb(input_ids)
        # 前向き計算の形(バッチ数 B と長さ L)に依存する擾乱。実モデルでは丸めが形で変わる
        shape_key = float(input_ids.shape[1]) + 7.0 * float(input_ids.shape[0])
        h = h + 1e-2 * torch.sin(torch.arange(D, dtype=h.dtype) * shape_key).view(1, 1, -1)
        for layer in self.layers:
            h = layer(h)
        return namedtuple("O", ["logits"])(logits=self.head(h))


def _engine(model_cls=_TinyLM, numerics=None):
    model = model_cls().eval()
    bundle = um.ModelBundle(
        tokenizer=_Tok(),
        model=model,
        adapter=_Adapter(model),
        device="cpu",
        dtype=torch.float32,
        model_id="tiny",
        revision="r0",
    )
    return um.HFEngine(bundle, layer=1, space="va81", batch_size=81, numerics=numerics)


PAD = 400  # この小さなトークナイザ(1 文字 = 1 トークン)での、全結合列より十分長い固定長


def test_numerics_validation_and_from_spec():
    assert um.Numerics().capture_mode == "legacy_single"
    assert um.Numerics("batch_aligned", 320).pad_to == 320
    for bad in (
        dict(capture_mode="batch_aligned"),  # pad_to なし
        dict(capture_mode="batch_aligned", pad_to=0),
        dict(capture_mode="batch_aligned", pad_to=True),
        dict(capture_mode="legacy_single", pad_to=10),  # legacy に pad_to
        dict(capture_mode="other"),
    ):
        with pytest.raises(ValueError):
            um.Numerics(**bad)
    assert um.Numerics.from_spec({}) == um.Numerics()  # 節がなければ従来の実装
    spec = {"numerics": {"capture_mode": "batch_aligned", "pad_to": 320}}
    assert um.Numerics.from_spec(spec) == um.Numerics("batch_aligned", 320)
    with pytest.raises(ValueError, match="未知の項目"):
        um.Numerics.from_spec({"numerics": {"capture_mode": "legacy_single", "extra": 1}})


def test_padded_scorer_with_no_pad_to_equals_the_original_likelihood(engine):
    """pad_to=None のとき、新しい尤度計算は likelihood.py の結果と厳密に一致する。"""
    from affective_empathy_eval.likelihood import compute_sequence_likelihoods_for_candidates

    prep = engine.prepare("hello world", "self")
    cands = [c["json_str"] for c in engine.candidates]
    ref, ref_p = compute_sequence_likelihoods_for_candidates(
        model=engine.bundle.model,
        tokenizer=engine.bundle.tokenizer,
        prompt=prep.prompt,
        candidates=engine.candidates,
        device="cpu",
        batch_size=81,
    )
    ll, p = um.score_candidates_padded(
        engine.bundle.model, engine.bundle.tokenizer, prep.prompt, cands, batch_size=81
    )
    assert np.array_equal(ref, ll) and np.array_equal(ref_p, p)
    # バッチ分割(batch_size < 候補数)でも一致する
    ll2, _ = um.score_candidates_padded(
        engine.bundle.model, engine.bundle.tokenizer, prep.prompt, cands, batch_size=20
    )
    assert np.array_equal(ref, ll2)


def test_padding_is_invariant_for_a_position_independent_model_and_pad_to_too_small_is_refused(
    engine,
):
    prep = engine.prepare("hello world", "self")
    cands = [c["json_str"] for c in engine.candidates]
    args = (engine.bundle.model, engine.bundle.tokenizer, prep.prompt, cands)
    base, _ = um.score_candidates_padded(*args, batch_size=81)
    padded, _ = um.score_candidates_padded(*args, batch_size=81, pad_to=PAD)
    np.testing.assert_allclose(base, padded, atol=1e-6, rtol=0)  # 厳密な算術では、右詰めは無影響
    with pytest.raises(um.PadToTooSmallError):
        um.score_candidates_padded(*args, batch_size=81, pad_to=10)


def test_batch_aligned_s2_is_exactly_identity_while_legacy_single_is_not():
    """形状依存の丸めがあるモデル。単独 capture は S2 ≠ clean、バッチ内 capture は S2 = clean。"""
    legacy = _engine(_ShapeSensitiveLM)
    aligned = _engine(_ShapeSensitiveLM, um.Numerics("batch_aligned", PAD))
    texts = ["I feel strange today", "The meeting is at noon", "She slammed the door"]
    for eng in (legacy, aligned):
        for t in texts:
            prep = eng.prepare(t, "self")
            clean = eng.expected(prep)
            s2 = eng.expected(prep, patch=eng.capture_for_patch(prep))
            diff = abs(s2.ev - clean.ev) + abs(s2.ea - clean.ea)
            if eng is aligned:
                assert diff == 0.0 and np.array_equal(s2.log_lik, clean.log_lik)
            else:
                assert diff > 0.0  # 従来の実装では、形状の違いが S2 の誤差として現れる


def test_capture_in_batch_row_spread_and_equals_the_activation_inside_the_scoring_forward():
    eng = _engine(_ShapeSensitiveLM, um.Numerics("batch_aligned", PAD))
    prep = eng.prepare("I feel strange today", "self")
    h = eng.capture_in_batch(prep)
    assert h.shape == (D,)
    assert eng.numerics_stats["max_capture_row_spread"] == 0.0  # 81 行は同じ prompt なので同じ活性
    assert eng.numerics_stats["n_batch_captures"] == 1
    # 単独 capture とは(形状依存の擾乱の分だけ)異なる
    assert np.abs(h - eng.capture(prep)).max() > 0


def test_aligned_donor_patch_uses_the_same_position_and_layer_as_legacy():
    """P1/S1 の donor: 置換の位置・対象は変わらない(別テキストの活性で、同じ位置を置換する)。"""
    eng = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    ref = _engine(_TinyLM)  # 形状依存のない模型では、バッチ内 capture と単独 capture は一致する
    recipient = eng.prepare("The meeting is at noon", "self")
    donor_a = eng.prepare("She slammed the door", "self")
    donor_r = ref.prepare("She slammed the door", "self")
    h_a, h_r = eng.capture_for_patch(donor_a), ref.capture_for_patch(donor_r)
    np.testing.assert_allclose(h_a, h_r, atol=1e-6)
    p1_a = eng.expected(recipient, patch=h_a)
    clean = eng.expected(recipient)
    assert abs(p1_a.ev - clean.ev) + abs(p1_a.ea - clean.ea) > 0  # 置換は効く


def test_validate_numerics_reports_the_longest_joint_length_and_refuses_a_short_pad_to():
    short = _engine(_TinyLM, um.Numerics("batch_aligned", 10))
    with pytest.raises(um.PadToTooSmallError):
        short.validate_numerics([("hello world", "self")])
    ok = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    rep = ok.validate_numerics([("hello", "self"), ("a much longer sentence than hello", "reader")])
    assert rep["capture_mode"] == "batch_aligned" and rep["pad_to"] == PAD
    assert 0 < rep["max_joint_length"] <= PAD and rep["n_checked"] == 2
    legacy = _engine(_TinyLM)
    assert legacy.validate_numerics([("hello", "self")]) == {
        "capture_mode": "legacy_single",
        "pad_to": None,
    }


def test_aligned_engine_alpha_zero_injection_equals_clean_and_model_info_records_numerics():
    eng = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    prep = eng.prepare("hello world", "self")
    clean = eng.expected(prep)
    d = np.ones(D)
    zero = eng.expected(prep, inject={"direction": d, "alpha": 0.0, "hidden_std": 1.0})
    assert zero.ev == clean.ev and zero.ea == clean.ea
    moved = eng.expected(prep, inject={"direction": d, "alpha": 4.0, "hidden_std": 1.0})
    assert abs(moved.ev - clean.ev) > 0
    info = eng.model_info()
    assert info["numerics"]["capture_mode"] == "batch_aligned" and info["numerics"]["pad_to"] == PAD
    assert "attn_implementation" in info


# ================================================== 生成段階(pre_V、pre_A)の整合パス
def test_generation_stage_aligned_path_equals_the_original_generation_patch_path(engine):
    """pad_to=None の整合パスは、従来の generation_patch の経路と、置換・注入でも一致する。"""
    aligned_none = _engine(_TinyLM)  # legacy。同じ重みの模型で、整合パスを pad_to=None で直接呼ぶ
    for stage in ("pre_V", "pre_A"):
        prep = engine.prepare("It is a calm afternoon", "self", stage)
        h = engine.capture(prep)
        gp_cases = [
            {"patch": None, "inject": None},
            {"patch": h + 1.5, "inject": None},
            {
                "patch": None,
                "inject": {"direction": np.arange(D, dtype=float), "alpha": 3.0, "hidden_std": 2.0},
            },
        ]
        for case in gp_cases:
            ref = engine.expected(prep, **case)  # 従来の経路(legacy_single)
            ll, _ = aligned_none._run_aligned(
                prep, engine.candidates, engine.layer, case["patch"], case["inject"], None
            )
            assert np.array_equal(ref.log_lik, ll), (stage, case["patch"] is None)


def test_generation_stage_s2_is_exact_with_batch_aligned_but_not_with_legacy_single():
    """pre_V は全候補で、pre_A はテンプレートの候補の行で、自己活性の置換が clean と一致する。

    pre_A は V の値の後ろの位置で、活性が候補ごとに異なる。全候補に同じ(テンプレートの)活性を
    置換するのは RQ2 以来の設計で、テンプレート以外の候補は、自己活性の置換でも一致しない。
    """
    tmpl = um.TEMPLATE_CANDIDATE_INDEX
    legacy = _engine(_ShapeSensitiveLM)
    aligned = _engine(_ShapeSensitiveLM, um.Numerics("batch_aligned", PAD))
    for stage in ("pre_V", "pre_A"):
        for eng in (legacy, aligned):
            prep = eng.prepare("I feel strange today", "self", stage)
            clean = eng.expected(prep)
            s2 = eng.expected(prep, patch=eng.capture_for_patch(prep))
            d = np.abs(s2.log_lik - clean.log_lik)
            judged = d[tmpl] if stage == "pre_A" else d.max()
            if eng is aligned:
                assert judged == 0.0, stage  # 位置・マスク・形状が clean と一致する
            else:
                assert judged > 0.0, stage  # 従来の単独 capture は、形状の違いが誤差になる
            if stage == "pre_A" and eng is aligned:
                assert d.max() > 0.0  # テンプレート以外の候補は、設計上、一致しない
                assert np.delete(d, tmpl).max() > 0.0
    st = aligned.numerics_stats
    assert st["max_capture_row_spread"] == 0.0  # prompt_end・pre_V は行間で同じ活性
    assert st["pre_A_row_spread"] > 0.0  # pre_A は候補ごとに異なる(設計の性質。別に記録)
    assert st["n_batch_captures"] == 2


def test_generation_stage_capture_uses_the_template_candidate_row():
    """pre_A の置換用の活性は、中立テンプレート(V=5、A=5)の行。0 行目(V=1)ではない。"""
    eng = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    prep = eng.prepare("It is a calm afternoon", "self", "pre_A")
    h = eng.capture_for_patch(prep)
    legacy = _engine(_TinyLM)
    h_single = legacy.capture(legacy.prepare("It is a calm afternoon", "self", "pre_A"))
    np.testing.assert_allclose(h, h_single, atol=1e-5)  # 従来のテンプレートの単独 capture と同じ量
    small = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    small.batch_size = 10  # テンプレートの行を含まないバッチは、拒否する
    with pytest.raises(ValueError, match="テンプレート"):
        small.capture_in_batch(small.prepare("It is a calm afternoon", "self", "pre_A"))


def test_generation_stage_aligned_capture_is_the_activation_at_prep_pos_and_pad_to_is_enforced():
    eng = _engine(_ShapeSensitiveLM, um.Numerics("batch_aligned", PAD))
    pe = eng.prepare("I feel strange today", "self")
    pv = eng.prepare("I feel strange today", "self", "pre_V")
    assert pe.pos < pv.pos  # 位置が異なる(生成段階は結合列上の絶対位置)
    assert np.abs(eng.capture_in_batch(pe) - eng.capture_in_batch(pv)).max() > 0
    short = _engine(_TinyLM, um.Numerics("batch_aligned", 10))
    with pytest.raises(um.PadToTooSmallError):  # 暗黙に切り詰めない
        short.expected(short.prepare("I feel strange today", "self", "pre_A"))
    with pytest.raises(um.PadToTooSmallError):
        short.capture_for_patch(short.prepare("I feel strange today", "self", "pre_V"))


def test_validate_numerics_uses_the_candidate_set_of_each_task_and_reports_by_task():
    eng = _engine(_TinyLM, um.Numerics("batch_aligned", PAD))
    rep = eng.validate_numerics(
        [
            ("hello world", "self"),
            ("a longer sentence for the reader", "reader"),
            ("topic text", "topic"),
        ]
    )
    assert set(rep["max_joint_length_by_task"]) == {"self", "reader", "topic"}
    assert rep["max_joint_length"] == max(rep["max_joint_length_by_task"].values()) <= PAD
    short = _engine(_TinyLM, um.Numerics("batch_aligned", 10))
    with pytest.raises(um.PadToTooSmallError):
        short.validate_numerics([("topic text", "topic")])
