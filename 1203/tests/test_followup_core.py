"""実装計画書 §7＋レビュー修正 1〜5 の全 CPU テスト一式（followup_core + Phase B + Phase A 基盤）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from torch import nn

FOLLOWUP_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FOLLOWUP_ROOT / "src"))
sys.path.insert(0, str(FOLLOWUP_ROOT / "a_shared_subspace" / "scripts"))
sys.path.insert(0, str(FOLLOWUP_ROOT / "a_shared_subspace"))
sys.path.insert(0, str(FOLLOWUP_ROOT / "b_measurement" / "scripts"))

from build_emobank_192b import G8_SIMILARITY_THRESHOLD, audit_dataset_independence
from fit_subspace import (
    assert_discovery_only,
    extract_self_specific_subspace,
    fit_das_subspace,
    fit_pca_subspace,
    fit_procrustes_map,
    fit_ridge_subspace,
    make_contextual_residual_logits_fn,
    make_random_orthonormal_subspaces,
)
from followup_core.freegen import (
    deterministic_seed_from_stimulus,
    parse_va_json_response,
    sample_ratings,
)
from followup_core.hooks import (
    FollowupHookContext,
    full_replace,
    subspace_ablate,
    subspace_interchange,
    validate_orthonormal_basis,
)
from followup_core.paths import POST_ICLR_ROOT, ensure_post_iclr_imports
from followup_core.readout import (
    DigitTokenizationError,
    arousal_after_generated_v,
    build_va_prefix,
    compute_digit_readout_from_logits,
    digit_distribution,
    verify_pre_axis_position,
    verify_single_token_digits,
)
from followup_core.runner import (
    FollowupRun,
    file_sha256,
    make_run_id,
    verify_prereg_hash,
)
from followup_core.sign import fix_sign_from_discovery, load_and_verify_sign
from followup_core.sites import resolve_site
from followup_core.stats import (
    classify_transfer_hypothesis,
    equivalence_test,
    ratio_ci,
    ratio_diff_ci,
    slope_beta,
)
from prompts_variants import build_scale7_prompt, build_verbal_valence_prompt
from run_b3_backward_pathway import decompose_joint81_v_shift, inspect_pre_a_window
from run_transfer import (
    evaluate_transfer_summary,
    load_verified_prereg,
    principal_angles_deg,
)


# ------------------------------------------------------------------ モック小モデル & トークナイザ
class _ToyLayer(nn.Module):
    def __init__(self, d: int):
        super().__init__()
        self.proj = nn.Linear(d, d)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor]:
        return (x + 0.1 * torch.tanh(self.proj(x)),)


class _ToyCausalLM(nn.Module):
    def __init__(self, vocab_size: int = 32, d: int = 16, n_layers: int = 3):
        super().__init__()
        torch.manual_seed(0)
        self.embed = nn.Embedding(vocab_size, d)
        self.layers = nn.ModuleList([_ToyLayer(d) for _ in range(n_layers)])
        self.lm_head = nn.Linear(d, vocab_size, bias=False)

    def forward(
        self, input_ids: torch.Tensor, attention_mask: torch.Tensor | None = None
    ):
        h = self.embed(input_ids)
        for layer in self.layers:
            h = layer(h)[0]
        return SimpleNamespace(logits=self.lm_head(h), last_hidden=h)

    def generate(self, input_ids: torch.Tensor, max_new_tokens: int = 8, **_kwargs):
        # 実際の prefill (全系列) -> 1 トークンずつの KV キャッシュデコードを模擬
        prefill_logits = self.forward(input_ids).logits[0, -1, 1:10]
        v_idx = int(torch.argmax(prefill_logits).item()) + 1
        # デコードステップ（seq_len=1）を実際に forward で通す
        step1 = torch.tensor([[v_idx]], dtype=torch.long, device=input_ids.device)
        a_logits = self.forward(step1).logits[0, -1, 1:10]
        a_idx = int(torch.argmax(a_logits).item()) + 1
        # 継続トークン: '<v>,"arousal":<a>}' を専用コード列で返す
        extra = torch.tensor(
            [[v_idx, 11, a_idx, 12]], dtype=torch.long, device=input_ids.device
        )
        return torch.cat([input_ids, extra], dim=1)


class _ToyTokenizer:
    """文字単位で決定的に符号化し、数字 '1'..'9' が単一トークン ID 1..9 に対応するモックトークナイザ。"""

    pad_token_id = 0
    eos_token_id = 0

    def __init__(self, *, multi_token_digit: bool = False):
        self.multi_token_digit = multi_token_digit

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        ids: list[int] = []
        for ch in text:
            if ch in "123456789":
                if self.multi_token_digit and ch == "5":
                    ids.extend([5, 15])
                else:
                    ids.append(int(ch))
            else:
                ids.append(13 + (ord(ch) % 15))
        return ids or [13]

    def decode(self, token_ids: list[int], skip_special_tokens: bool = True) -> str:
        if len(token_ids) == 4 and token_ids[1] == 11 and token_ids[3] == 12:
            return f'{token_ids[0]},"arousal":{token_ids[2]}}}'
        if (
            len(token_ids) == 5
            and token_ids[0] == 10
            and token_ids[2] == 11
            and token_ids[4] == 12
        ):
            return f'{{"valence":{token_ids[1]},"arousal":{token_ids[3]}}}'
        return "".join(str(x) for x in token_ids)


# ------------------------------------------------------------------ 1. 恒等性 & 範囲外エラー検査（§7・修正1）
def test_identity_bit_exact_and_out_of_range_error() -> None:
    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=3)
    model.eval()
    inp = torch.tensor([[14, 15, 16, 17, 18]], dtype=torch.long)

    with torch.no_grad():
        logits_clean = model(inp).logits
        captured: dict[str, torch.Tensor] = {}

        def _cap(_m, _i, out):
            captured["h"] = out[0].detach().clone()

        hdl = model.layers[1].register_forward_hook(_cap)
        _ = model(inp)
        hdl.remove()
        h_self = captured["h"][0, 3]

    q_ortho = make_random_orthonormal_subspaces(16, 4, [7])[0]
    q_zero = np.zeros((16, 0), dtype=np.float32)

    zero_ops = [
        subspace_interchange(q_ortho, np.zeros(16, dtype=np.float32), mode="diff"),
        subspace_interchange(q_zero, np.ones(16, dtype=np.float32), mode="diff"),
        subspace_interchange(q_ortho, h_self, mode="abs"),
        subspace_interchange(q_zero, h_self, mode="abs"),
        subspace_ablate(q_ortho, np.zeros(16, dtype=np.float32), alpha=0.0),
        subspace_ablate(q_zero, np.zeros(16, dtype=np.float32), alpha=1.0),
        full_replace(h_self),
    ]
    for op in zero_ops:
        with (
            torch.no_grad(),
            FollowupHookContext(model, [(1, [3], op)]) as ctx,
        ):
            logits_hooked = model(inp).logits
        assert ctx.applied_counts == [1]
        assert ctx.modified_counts == [0]
        assert torch.equal(logits_clean, logits_hooked), f"ビット一致失敗: {op.kind}"

    # 修正1: 範囲外位置は既定 (allow_out_of_range=False) で IndexError 停止する
    non_zero_op = subspace_ablate(q_ortho, np.zeros(16, dtype=np.float32), alpha=1.0)
    with (
        pytest.raises(IndexError),
        FollowupHookContext(model, [(1, [99], non_zero_op)]),
    ):
        _ = model(inp)

    # 追加安全機構: allow_out_of_range=True でも作用回数が 0 回なら RuntimeError で停止
    with (
        pytest.raises(RuntimeError),
        torch.no_grad(),
        FollowupHookContext(model, [(1, [99], non_zero_op)], allow_out_of_range=True),
    ):
        _ = model(inp)

    # require_applied=False を明示したときだけ 0 回スキップを許容
    with (
        torch.no_grad(),
        FollowupHookContext(
            model,
            [(1, [99], non_zero_op)],
            allow_out_of_range=True,
            require_applied=False,
        ) as ctx_skip,
    ):
        logits_skipped = model(inp).logits
    assert ctx_skip.applied_counts == [0]
    assert torch.equal(logits_clean, logits_skipped)


# ------------------------------------------------------------------ 2. 射影の数式検算（§7）
def test_projection_math_and_orthogonal_complement_invariance() -> None:
    rng = np.random.default_rng(123)
    d, k = 32, 4
    q = make_random_orthonormal_subspaces(d, k, [99])[0]
    assert np.linalg.norm(q.T @ q - np.eye(k), ord="fro") < 1e-5

    with pytest.raises(ValueError):
        validate_orthonormal_basis(rng.standard_normal((d, k)).astype(np.float32))

    h = torch.tensor(rng.standard_normal((2, 1, d)).astype(np.float32))
    c = rng.standard_normal(d).astype(np.float32)
    n = rng.standard_normal(d).astype(np.float32)
    mu = rng.standard_normal(d).astype(np.float32)
    p_perp = torch.eye(d) - torch.tensor(q @ q.T)

    op_diff = subspace_interchange(q, (c, n), mode="diff")
    h_diff = op_diff(h)
    assert torch.max(torch.abs((h_diff - h) @ p_perp)).item() < 1e-5
    expected_in_q = torch.tensor(((c - n) @ q) @ q.T)
    assert torch.max(torch.abs((h_diff - h) - expected_in_q)).item() < 1e-5

    op_abs = subspace_interchange(q, c, mode="abs")
    h_abs = op_abs(h)
    assert torch.max(torch.abs((h_abs - h) @ p_perp)).item() < 1e-5
    c_in_q = torch.tensor((c @ q) @ q.T)
    h_abs_in_q = (h_abs @ torch.tensor(q)) @ torch.tensor(q.T)
    assert torch.max(torch.abs(h_abs_in_q - c_in_q)).item() < 1e-5

    op_abl = subspace_ablate(q, mu, alpha=1.0)
    h_abl = op_abl(h)
    assert torch.max(torch.abs((h_abl - h) @ p_perp)).item() < 1e-5
    mu_in_q = torch.tensor((mu @ q) @ q.T)
    h_abl_in_q = (h_abl @ torch.tensor(q)) @ torch.tensor(q.T)
    assert torch.max(torch.abs(h_abl_in_q - mu_in_q)).item() < 1e-5


# ------------------------------------------------------------------ 3. B3 後方経路分解の検算（修正2）
def test_b3_joint81_per_token_ll_decomposition() -> None:
    rng = np.random.default_rng(11)
    v_vals = np.repeat(np.arange(1, 10, dtype=np.float64), 9)  # 81 候補
    m, jv = 12, 4
    ll_clean = rng.normal(-2.0, 0.2, size=(81, m))

    # ケース A: pre_A 介入のように V 数字項 (jv) は完全不変で、V より後 (jv+1:) のみ変化
    ll_back_only = ll_clean.copy()
    ll_back_only[:, jv + 1 :] += 0.3 * (v_vals[:, None] - 5.0)
    dec_back = decompose_joint81_v_shift(ll_clean, ll_back_only, jv, v_vals)
    assert dec_back["max_abs_v_token_ll_diff"] == 0.0
    assert dec_back["shift_v_token_only"] == 0.0
    assert abs(dec_back["shift_post_v_only"] - dec_back["shift_total"]) < 1e-12
    assert abs(dec_back["shift_total"]) > 0.1

    # ケース B: V 数字項のみ変化、V より後は不変
    ll_fwd_only = ll_clean.copy()
    ll_fwd_only[:, jv] += 1.5 * (v_vals - 5.0)
    dec_fwd = decompose_joint81_v_shift(ll_clean, ll_fwd_only, jv, v_vals)
    assert dec_fwd["max_abs_post_v_ll_diff"] == 0.0
    assert dec_fwd["shift_post_v_only"] == 0.0
    assert abs(dec_fwd["shift_v_token_only"] - dec_fwd["shift_total"]) < 1e-12

    # 窓重複検査と V 数字より後の補助窓（post_v_only_window）の切り出し検証
    offsets = {"pre_V": 3, "V_value": 4, "pre_A": 9}
    cand_start = 100
    pos_g8 = list(range(cand_start + 2, cand_start + 10))  # span_len=8
    w_info = inspect_pre_a_window(pos_g8, cand_start, offsets)
    assert w_info["window_includes_pre_v"] is True
    assert w_info["window_includes_v_value"] is True
    assert w_info["post_v_only_positions"] == [105, 106, 107, 108, 109]
    assert w_info["pre_v_abs_pos"] not in w_info["post_v_only_positions"]
    assert w_info["v_value_abs_pos"] not in w_info["post_v_only_positions"]


# ------------------------------------------------------------------ 4. 単一トークン読み取り・JSON 書式一致・A 側検証（修正3）
def test_single_token_digit_readout_format_and_a_verification() -> None:
    tok_bad = _ToyTokenizer(multi_token_digit=True)
    with pytest.raises(DigitTokenizationError):
        verify_single_token_digits(tok_bad)

    # 修正3: build_va_prefix は空白なし {"valence": / {"valence":5,"arousal": で既存候補と完全一致
    assert build_va_prefix("P", "V") == 'P{"valence":'
    assert build_va_prefix("P", "A", generated_v=7) == 'P{"valence":7,"arousal":'
    assert build_va_prefix("", "A", generated_v=5) + "5}" == '{"valence":5,"arousal":5}'

    tok = _ToyTokenizer()
    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=3)
    model.eval()

    logits = np.zeros(32, dtype=np.float32)
    logits[5] = 10.0
    ro_in = compute_digit_readout_from_logits(
        logits, list(range(1, 10)), axis="V", position=0
    )
    assert abs(ro_in.expected - 5.0) < 1e-3 and ro_in.non_digit_mass < 0.01

    logits_ood = logits.copy()
    logits_ood[25] = 20.0
    ro_ood = compute_digit_readout_from_logits(
        logits_ood, list(range(1, 10)), axis="V", position=0
    )
    assert ro_ood.non_digit_mass > 0.99

    # arousal_after_generated_v は V 側・A 側ともに verify_template_pos=True で通過する
    prep = SimpleNamespace(prompt="Text: hello")
    res_av = arousal_after_generated_v(prep, model=model, tokenizer=tok, sampling=False)
    assert 1 <= res_av["generated_v"] <= 9
    assert 1.0 <= res_av["a_readout"].expected <= 9.0

    # digit_distribution でも範囲外フックは IndexError で確実に停止する（修正1）
    q = make_random_orthonormal_subspaces(16, 2, [5])[0]
    with pytest.raises(IndexError):
        digit_distribution(
            prep,
            "V",
            model=model,
            tokenizer=tok,
            hooks=[(1, [999], subspace_ablate(q, np.zeros(16, dtype=np.float32)))],
        )


def test_real_cached_primary_6_tokenizers_v_and_a_prefix_positions() -> None:
    """主モデル 6 種すべてで V 側・A 側（空白なし書式）の単一トークン＆数字位置を検証（§7・修正3）。"""
    transformers = pytest.importorskip("transformers")
    ensure_post_iclr_imports()
    from affective_empathy_eval.likelihood import build_va_candidates
    from affective_empathy_eval.prompts import TaskType, build_prompt

    primary_6 = ["qwen1.5b", "qwen3b", "qwen7b", "llama3b", "llama8b", "gemma1b"]
    template = build_va_candidates()[40]["json_str"]  # '{"valence":5,"arousal":5}'
    assert template == '{"valence":5,"arousal":5}'

    checked = 0
    for key in primary_6:
        site = resolve_site(key, position="pre_V")
        try:
            tok = transformers.AutoTokenizer.from_pretrained(
                site.model_id, local_files_only=True
            )
        except OSError:
            continue
        digit_ids = verify_single_token_digits(tok)
        assert len(digit_ids) == 9
        prompt = build_prompt(
            "I feel very happy today.",
            task=TaskType.SELF,
            format_type="chat",
            tokenizer=tok,
        )

        # V 側検証
        pref_v = build_va_prefix(prompt, "V")
        pref_v_ids = tok.encode(pref_v, add_special_tokens=False)
        full_v_ids = tok.encode(pref_v + '5,"arousal":5}', add_special_tokens=False)
        assert full_v_ids[: len(pref_v_ids)] == pref_v_ids
        verify_pre_axis_position(
            tok, full_v_ids, len(pref_v_ids) - 1, expected_digit="5"
        )

        # A 側検証（生成 V = 1, 5, 9 すべてで空白なし書式と数字位置が一致すること）
        for gv in (1, 5, 9):
            pref_a = build_va_prefix(prompt, "A", generated_v=gv)
            pref_a_ids = tok.encode(pref_a, add_special_tokens=False)
            full_a_ids = tok.encode(pref_a + "5}", add_special_tokens=False)
            assert full_a_ids[: len(pref_a_ids)] == pref_a_ids
            verify_pre_axis_position(
                tok, full_a_ids, len(pref_a_ids) - 1, expected_digit="5"
            )
        checked += 1

    assert checked >= 1


# ------------------------------------------------------------------ 5. 論文 A 判定規則・A1 下限・課題非特異 CI（修正4）
def test_phase_a_decision_rules_edge_cases_and_task_specificity() -> None:
    rand_ci = {"evaluable": True, "ci_lower": -0.05, "ci_upper": 0.05}

    # 1) [-0.1, 0.9]（ランダムと重なり幅広）-> inconclusive_wide_ci（H-distinct にしない）
    d_wide = classify_transfer_hypothesis(
        a1_passed=True,
        rho_reader={"evaluable": True, "ci_lower": -0.1, "ci_upper": 0.9},
        rho_random=rand_ci,
    )
    assert d_wide["hypothesis"] == "inconclusive_wide_ci"

    # 2) [-0.05, 0.15]（ランダムと重なり上限 <= 0.2）-> H-distinct
    d_dist = classify_transfer_hypothesis(
        a1_passed=True,
        rho_reader={"evaluable": True, "ci_lower": -0.05, "ci_upper": 0.15},
        rho_random=rand_ci,
    )
    assert d_dist["hypothesis"] == "H-distinct"

    # 3) [0.6, 1.0]（0.8 を跨ぐ）-> undecided_boundary（H-partial にしない）
    d_bnd = classify_transfer_hypothesis(
        a1_passed=True,
        rho_reader={"evaluable": True, "ci_lower": 0.6, "ci_upper": 1.0},
        rho_random=rand_ci,
    )
    assert d_bnd["hypothesis"] == "undecided_boundary"

    # 4) [1.3, 1.6]（1.2 を超過）-> self_subspace_insufficient
    d_ins = classify_transfer_hypothesis(
        a1_passed=True,
        rho_reader={"evaluable": True, "ci_lower": 1.3, "ci_upper": 1.6},
        rho_random=rand_ci,
    )
    assert d_ins["hypothesis"] == "self_subspace_insufficient"

    # 5) [0.85, 1.10] -> H-shared, [0.35, 0.65] -> H-partial
    assert (
        classify_transfer_hypothesis(
            a1_passed=True,
            rho_reader={"evaluable": True, "ci_lower": 0.85, "ci_upper": 1.10},
            rho_random=rand_ci,
        )["hypothesis"]
        == "H-shared"
    )
    assert (
        classify_transfer_hypothesis(
            a1_passed=True,
            rho_reader={"evaluable": True, "ci_lower": 0.35, "ci_upper": 0.65},
            rho_random=rand_ci,
        )["hypothesis"]
        == "H-partial"
    )

    # 6) A1 合格条件: β_Self=0.05 (β_Full=1.0 の 5%) では比下限 0.5 を満たさず not_evaluable
    rng = np.random.default_rng(42)
    nat = rng.uniform(0.5, 2.0, size=80)
    summ_weak_a1 = evaluate_transfer_summary(
        model="qwen1.5b",
        dataset="emobank",
        axis="V",
        natural_diff=nat,
        shifts_full=1.0 * nat,
        shifts_self=0.05 * nat,
        shifts_reader=0.045 * nat,
        shifts_random_list=[rng.normal(0, 0.002, size=80)],
        a1_min_ratio_to_full=0.5,
        n_boot=200,
    )
    assert summ_weak_a1["a1_checks"]["self_gt_random"] is True
    assert summ_weak_a1["a1_checks"]["self_ratio_to_full_ok"] is False
    assert summ_weak_a1["a1_passed"] is False
    assert summ_weak_a1["decision"]["hypothesis"] == "not_evaluable"

    # 7) 課題非特異判定: ρ_Reader − ρ_Writer のペア単位 bootstrap CI
    s_self = 0.9 * nat + rng.normal(0, 0.02, size=80)
    s_reader = 0.50 * nat + rng.normal(0, 0.02, size=80)
    s_writer_same = 0.49 * nat + rng.normal(0, 0.02, size=80)
    s_writer_low = 0.15 * nat + rng.normal(0, 0.02, size=80)

    diff_same = ratio_diff_ci(s_reader, s_writer_same, s_self, nat, n_boot=200)
    assert abs(diff_same["point"]) < 0.05
    summ_nonspec = evaluate_transfer_summary(
        model="qwen1.5b",
        dataset="emobank",
        axis="V",
        natural_diff=nat,
        shifts_full=1.0 * nat,
        shifts_self=s_self,
        shifts_reader=s_reader,
        shifts_writer=s_writer_same,
        shifts_random_list=[rng.normal(0, 0.02, size=80)],
        n_boot=200,
    )
    assert summ_nonspec["a1_passed"] is True
    assert summ_nonspec["decision"]["hypothesis"] == "H-partial"
    assert summ_nonspec["decision"]["task_specificity"] == "task_nonspecific"
    assert summ_nonspec["decision"]["task_nonspecific_flag"] is True

    summ_r_gt_w = evaluate_transfer_summary(
        model="qwen1.5b",
        dataset="emobank",
        axis="V",
        natural_diff=nat,
        shifts_full=1.0 * nat,
        shifts_self=s_self,
        shifts_reader=s_reader,
        shifts_writer=s_writer_low,
        shifts_random_list=[rng.normal(0, 0.02, size=80)],
        n_boot=200,
    )
    assert summ_r_gt_w["decision"]["task_specificity"] == "reader_greater_than_writer"
    assert summ_r_gt_w["decision"]["task_nonspecific_flag"] is False


# ------------------------------------------------------------------ 6. sites / sign / freegen
def test_sites_sign_and_freegen(tmp_path: Path) -> None:
    s_q15 = resolve_site("qwen1.5b", position="pre_V")
    s_l8 = resolve_site("llama8b", position="pre_V")
    assert s_q15.single_layer == 20 and s_l8.single_layer == 23
    assert equivalence_test(0.85, 1.15)["equivalent"] is True
    assert (
        ratio_ci(np.ones(20), np.ones(20), np.ones(20), n_boot=50)["evaluable"] is True
    )
    assert slope_beta(np.ones(20), np.ones(20), n_boot=50)["evaluable"] is True

    sign_file = tmp_path / "sign_v.json"
    rec = fix_sign_from_discovery(
        "emobank", "V", -np.ones(20), out_path=sign_file, n_boot=100
    )
    assert rec["sign"] == -1
    loaded = load_and_verify_sign(sign_file, expected_sha256=rec["sha256"])
    assert loaded["sign"] == -1
    tampered = dict(loaded, sign=1)
    sign_file.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError):
        load_and_verify_sign(sign_file)

    assert deterministic_seed_from_stimulus(
        "p001", 0
    ) == deterministic_seed_from_stimulus("p001", 0)
    assert parse_va_json_response('{"valence":7,"arousal":3}') == (7, 3, None)
    assert parse_va_json_response('{"valence":10,"arousal":3}')[2] == "out_of_range"
    assert parse_va_json_response('{"valence":true,"arousal":3}')[2] == "bool_value"

    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=2)
    tok = _ToyTokenizer()
    prep_fg = SimpleNamespace(prompt="Text: test")
    fg_clean = sample_ratings(
        prep_fg,
        n=5,
        temperature=0.0,
        model=model,
        tokenizer=tok,
        stimulus_id="s1",
    )
    assert (
        fg_clean.n_samples == 5
        and fg_clean.n_valid == 5
        and fg_clean.failure_rate == 0.0
    )
    assert fg_clean.json_prefix_fixed == '{"valence":'
    assert fg_clean.pre_v_position is not None
    assert fg_clean.hook_applied_counts == ()

    # pre_V への介入が prefill で確実に作用し、KV キャッシュ decode ステップはスキップして結果を変えること
    w_head = model.lm_head.weight.detach()  # (32, 16)
    # 別の数字トークン（clean と異なる数字）を強く推す隠れ状態ベクトルを作る
    clean_v = round(fg_clean.mean_valence or 1)
    target_digit = 9 if clean_v != 9 else 1
    strong_h = (50.0 * w_head[target_digit]).numpy().astype(np.float32)
    fg_hooked = sample_ratings(
        prep_fg,
        n=5,
        temperature=0.0,
        hooks=[(1, [fg_clean.pre_v_position], full_replace(strong_h))],
        model=model,
        tokenizer=tok,
        stimulus_id="s1",
    )
    assert fg_hooked.n_valid == 5
    assert fg_hooked.hook_applied_counts == (5,)
    assert all(s.hook_applied_count == 1 for s in fg_hooked.samples)
    assert fg_hooked.mean_valence == float(target_digit)
    assert fg_hooked.mean_valence != fg_clean.mean_valence

    # 範囲外位置のフックは 0 回作用となり RuntimeError で即停止（clean が誤記録されないこと）
    with pytest.raises(RuntimeError):
        sample_ratings(
            prep_fg,
            n=2,
            temperature=0.0,
            hooks=[(1, [fg_clean.pre_v_position + 20], full_replace(strong_h))],
            model=model,
            tokenizer=tok,
            stimulus_id="s1",
        )


# ------------------------------------------------------------------ 7. Phase A 分離・残余層 DAS（修正5）・独立性・事前登録照合
def test_phase_a_separation_contextual_das_prereg_and_independence() -> None:
    assert (
        assert_discovery_only(["p1", "p2"], ["p3", "p4"])["confirmation_overlap_count"]
        == 0
    )
    with pytest.raises(ValueError):
        assert_discovery_only(["p1", "p3"], ["p3", "p4"])

    # 多層モデルで残余層を文脈ごと通す DAS 学習（修正5＋右詰め強制・凍結・ミニバッチ累積）
    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=3)
    # 意図的に requires_grad=True のまま渡し、make_contextual_residual_logits_fn が凍結することを確認
    assert any(p.requires_grad for p in model.parameters())
    w_before = model.layers[2].proj.weight.detach().clone()

    n, seq_len, d = 16, 6, 16
    rng = np.random.default_rng(7)
    input_ids = torch.tensor(rng.integers(13, 28, size=(n, seq_len)), dtype=torch.long)
    # 右詰めパディング（前半は長さ 5、後半は長さ 6）
    att_mask = torch.ones_like(input_ids)
    att_mask[: n // 2, -1] = 0
    positions = [seq_len - 2 if i < n // 2 else seq_len - 1 for i in range(n)]

    # 左詰めパディングは即座に ValueError で拒否されること
    bad_left_mask = torch.ones_like(input_ids)
    bad_left_mask[0, 0] = 0
    with pytest.raises(ValueError, match="左詰め"):
        make_contextual_residual_logits_fn(
            model,
            layer_idx=1,
            positions=positions,
            input_ids=input_ids,
            attention_mask=bad_left_mask,
            digit_token_ids=list(range(1, 10)),
        )

    # 層 1 の実活性を各サンプルの positions ごとに捕捉
    cap: dict[str, torch.Tensor] = {}

    def _cap(_m, _i, out):
        rows = torch.arange(n)
        cap["h"] = out[0][rows, torch.tensor(positions), :].detach().clone()

    hdl = model.layers[1].register_forward_hook(_cap)
    with torch.no_grad():
        _ = model(input_ids, att_mask)
    hdl.remove()
    h_neu = cap["h"].numpy().astype(np.float32)
    h_cli = h_neu + rng.normal(0.5, 0.1, size=(n, d)).astype(np.float32)

    q_pca = fit_pca_subspace(h_cli, h_neu, rank=2)
    q_ridge = fit_ridge_subspace(
        np.vstack([h_neu, h_cli]), np.array([3.0] * n + [7.0] * n), rank=2
    )
    lmap = fit_procrustes_map(h_neu, h_cli)
    assert (
        q_pca.shape == (d, 2)
        and q_ridge.shape == (d, 2)
        and lmap.weight.shape == (d, d)
    )

    contextual_fn = make_contextual_residual_logits_fn(
        model,
        layer_idx=1,
        positions=positions,
        input_ids=input_ids,
        attention_mask=att_mask,
        digit_token_ids=list(range(1, 10)),
    )
    # モデル全パラメータが凍結されていること
    assert all(not p.requires_grad for p in model.parameters())

    target_probs = np.zeros((n, 9), dtype=np.float32)
    target_probs[:, 6] = 1.0
    das_full = fit_das_subspace(
        h_neu,
        h_cli,
        target_probs,
        contextual_fn,
        rank=2,
        pair_ids=[f"d_{i}" for i in range(n)],
        confirmation_pair_ids=["c_0", "c_1"],
        max_epochs=10,
        patience=5,
        batch_size=None,
    )
    das_mini = fit_das_subspace(
        h_neu,
        h_cli,
        target_probs,
        contextual_fn,
        rank=2,
        pair_ids=[f"d_{i}" for i in range(n)],
        confirmation_pair_ids=["c_0", "c_1"],
        max_epochs=10,
        patience=5,
        batch_size=4,
    )
    assert das_full["Q"].shape == (d, 2)
    assert das_full["separation"]["confirmation_overlap_count"] == 0
    assert abs(das_full["best_val_kl"] - das_mini["best_val_kl"]) < 1e-5
    assert np.allclose(das_full["Q"], das_mini["Q"], atol=1e-4)
    # モデル本体の重みは一切変更されていないこと
    assert torch.equal(w_before, model.layers[2].proj.weight)

    # C1 Self 固有成分・主角・プロンプト変種・事前登録照合・独立性
    c1 = extract_self_specific_subspace(q_pca, q_pca[:, :1])
    assert c1["established"] is True and c1["rank"] == 1
    assert extract_self_specific_subspace(q_pca, q_pca)["established"] is False
    assert principal_angles_deg(q_pca, q_pca)["max_cos"] > 0.999
    assert "1 to 7" in build_scale7_prompt("hello", task="self", format_type="plain")
    assert "negative" in build_verbal_valence_prompt(
        "hello", task="reader", format_type="plain"
    )

    prereg_tpl = (
        FOLLOWUP_ROOT / "a_shared_subspace" / "prereg" / "a_prereg_template.yaml"
    )
    assert load_verified_prereg(prereg_tpl, file_sha256(prereg_tpl))[
        "experiment_id"
    ] == ("a_shared_subspace")
    with pytest.raises(ValueError):
        verify_prereg_hash(prereg_tpl, "0" * 64)

    ind = audit_dataset_independence(
        ["A completely new sentence about mountain hiking."],
        ["An existing sentence about ocean swimming."],
        similarity_threshold=G8_SIMILARITY_THRESHOLD,
    )
    assert ind["exact_zero_passed"] is True and ind["similar_candidate_count"] == 0
    assert (
        audit_dataset_independence(
            ["An existing sentence about ocean swimming."],
            ["An existing sentence about ocean swimming."],
        )["exact_zero_passed"]
        is False
    )


# ------------------------------------------------------------------ 8. 保護検査 & B1/B4/B5/B6 成果物検証
def test_protection_runner_and_phase_b_outputs(tmp_path: Path) -> None:
    rid = make_run_id("T1", "toy", "synth", "disc", 1)
    prot_dir = tmp_path / "protected"
    prot_dir.mkdir()
    (prot_dir / "keep.txt").write_text("immutable", encoding="utf-8")

    with FollowupRun(tmp_path / "out", rid, "T1", protect_roots=[prot_dir]) as run:
        run.write_json("ok.json", {"x": 1})

    mf = json.loads(
        (tmp_path / "out" / rid / "manifest.json").read_text(encoding="utf-8")
    )
    assert mf["status"] == "completed" and mf["protection"]["unchanged"] is True

    with pytest.raises(FileExistsError):
        FollowupRun(tmp_path / "out", rid, "T1", protect_roots=[prot_dir])

    b_res = FOLLOWUP_ROOT / "b_measurement" / "results"
    completed_by_exp: dict[str, int] = {}
    for mf_path in sorted(b_res.rglob("manifest.json")):
        d = json.loads(mf_path.read_text(encoding="utf-8"))
        assert d["protection"]["unchanged"] is True, f"Protection violation: {mf_path}"
        if d["status"] == "completed":
            exp = str(d.get("experiment_id", ""))
            completed_by_exp[exp] = completed_by_exp.get(exp, 0) + 1
    for exp in ("B1", "B4", "B5", "B6"):
        assert completed_by_exp.get(exp, 0) >= 1, f"Missing completed run for {exp}"
    assert (b_res / "post_iclr_results_summary_corrected.md").exists()
    assert (POST_ICLR_ROOT / "results" / "rebuttal").exists()

    # 実 g8_pairs.csv の列名（pair_id, text_aff, text_neu）と B2/B3 スクリプト整合を確認
    import pandas as pd

    for ds in ("emobank_192", "goemotions_192"):
        df = pd.read_csv(POST_ICLR_ROOT / "g8" / "data" / ds / "g8_pairs.csv")
        assert {"pair_id", "text_aff", "text_neu"}.issubset(df.columns)
    for script_name in (
        "run_b2_single_token_g8.py",
        "run_b3_backward_pathway.py",
    ):
        src_txt = (FOLLOWUP_ROOT / "b_measurement" / "scripts" / script_name).read_text(
            encoding="utf-8"
        )
        assert '"text_neutral"' not in src_txt
        assert '"text_affective"' not in src_txt
