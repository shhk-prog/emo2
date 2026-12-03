"""実装計画書 §7 の全 CPU テスト一式（followup_core + Phase B + Phase A 基盤）。"""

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

from build_emobank_192b import (
    G8_SIMILARITY_THRESHOLD,
    audit_dataset_independence,
)
from fit_subspace import (
    assert_discovery_only,
    extract_self_specific_subspace,
    fit_das_subspace,
    fit_pca_subspace,
    fit_procrustes_map,
    fit_ridge_subspace,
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
from followup_core.sign import (
    fix_sign_from_discovery,
    load_and_verify_sign,
)
from followup_core.sites import resolve_site
from followup_core.stats import (
    classify_transfer_hypothesis,
    equivalence_test,
    ratio_ci,
    slope_beta,
)
from prompts_variants import (
    build_scale7_prompt,
    build_verbal_valence_prompt,
)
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
        # 決定的だが乱数状態に応じた JSON 文字列相当の固定トークン列を返す
        v_idx = int(torch.randint(1, 10, (1,)).item())
        a_idx = int(torch.randint(1, 10, (1,)).item())
        extra = torch.tensor(
            [[10, v_idx, 11, a_idx, 12]], dtype=torch.long, device=input_ids.device
        )
        return torch.cat([input_ids, extra], dim=1)


class _ToyTokenizer:
    """数字 '1'..'9' が単一トークン ID 1..9 に対応する小型モックトークナイザ。"""

    pad_token_id = 0
    eos_token_id = 0

    def __init__(self, *, multi_token_digit: bool = False):
        self.multi_token_digit = multi_token_digit

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        if text in {str(i) for i in range(1, 10)}:
            if self.multi_token_digit and text == "5":
                return [5, 15]
            return [int(text)]
        # 文字列長に応じた安定したトークン列を返す
        return [13 + (ord(ch) % 10) for ch in text[:24]] or [13]

    def decode(self, token_ids: list[int], skip_special_tokens: bool = True) -> str:
        if (
            len(token_ids) == 5
            and token_ids[0] == 10
            and token_ids[2] == 11
            and token_ids[4] == 12
        ):
            return f'{{"valence": {token_ids[1]}, "arousal": {token_ids[3]}}}'
        return "".join(str(x) for x in token_ids)


# ------------------------------------------------------------------ 1. 恒等性検査（§7）
def test_identity_bit_exact_with_zero_interventions() -> None:
    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=3)
    model.eval()
    inp = torch.tensor([[14, 15, 16, 17, 18]], dtype=torch.long)

    with torch.no_grad():
        clean_out = model(inp)
        logits_clean = clean_out.logits
        # 層 1 の出力を捕捉
        captured: dict[str, torch.Tensor] = {}

        def _cap(_m, _i, out):
            captured["h"] = out[0].detach().clone()

        hdl = model.layers[1].register_forward_hook(_cap)
        _ = model(inp)
        hdl.remove()
        h_self = captured["h"][0, 3]  # pos=3 の自分自身状態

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
        with torch.no_grad(), FollowupHookContext(model, [(1, [3], op)]):
            logits_hooked = model(inp).logits
        assert torch.equal(logits_clean, logits_hooked), f"ビット一致失敗: {op.kind}"


# ------------------------------------------------------------------ 2. 射影の数式検算（§7）
def test_projection_math_and_orthogonal_complement_invariance() -> None:
    rng = np.random.default_rng(123)
    d, k = 32, 4
    q = make_random_orthonormal_subspaces(d, k, [99])[0]
    assert np.linalg.norm(q.T @ q - np.eye(k), ord="fro") < 1e-5

    # 非直交行列は即座に拒否される
    with pytest.raises(ValueError):
        validate_orthonormal_basis(rng.standard_normal((d, k)).astype(np.float32))

    h = torch.tensor(rng.standard_normal((2, 1, d)).astype(np.float32))
    c = rng.standard_normal(d).astype(np.float32)
    n = rng.standard_normal(d).astype(np.float32)
    mu = rng.standard_normal(d).astype(np.float32)

    # 直交補空間射影 P_perp = I - Q Q^T
    p_perp = torch.eye(d) - torch.tensor(q @ q.T)

    # diff: 補空間成分が不変、部分空間成分は +Q Q^T (c - n)
    op_diff = subspace_interchange(q, (c, n), mode="diff")
    h_diff = op_diff(h)
    assert torch.max(torch.abs((h_diff - h) @ p_perp)).item() < 1e-5
    expected_in_q = torch.tensor(((c - n) @ q) @ q.T)
    assert torch.max(torch.abs((h_diff - h) - expected_in_q)).item() < 1e-5

    # abs: 補空間成分が不変、部分空間成分が Q Q^T c へ完全置換
    op_abs = subspace_interchange(q, c, mode="abs")
    h_abs = op_abs(h)
    assert torch.max(torch.abs((h_abs - h) @ p_perp)).item() < 1e-5
    c_in_q = torch.tensor((c @ q) @ q.T)
    h_abs_in_q = (h_abs @ torch.tensor(q)) @ torch.tensor(q.T)
    assert torch.max(torch.abs(h_abs_in_q - c_in_q)).item() < 1e-5

    # ablate: 補空間成分が不変、部分空間成分が Q Q^T mu へ引き戻される
    op_abl = subspace_ablate(q, mu, alpha=1.0)
    h_abl = op_abl(h)
    assert torch.max(torch.abs((h_abl - h) @ p_perp)).item() < 1e-5
    mu_in_q = torch.tensor((mu @ q) @ q.T)
    h_abl_in_q = (h_abl @ torch.tensor(q)) @ torch.tensor(q.T)
    assert torch.max(torch.abs(h_abl_in_q - mu_in_q)).item() < 1e-5


# ------------------------------------------------------------------ 3. 単一トークン読み取り & 後方経路ゼロ検証（§7）
def test_single_token_digit_readout_and_backward_pathway_zero() -> None:
    tok_bad = _ToyTokenizer(multi_token_digit=True)
    with pytest.raises(DigitTokenizationError):
        verify_single_token_digits(tok_bad)

    tok = _ToyTokenizer()
    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=3)
    model.eval()

    # non_digit_mass 監視の確認
    logits = np.zeros(32, dtype=np.float32)
    logits[5] = 10.0  # 数字 '5' に集中
    ro_in = compute_digit_readout_from_logits(
        logits, list(range(1, 10)), axis="V", position=0
    )
    assert abs(ro_in.expected - 5.0) < 1e-3
    assert ro_in.non_digit_mass < 0.01

    logits_ood = logits.copy()
    logits_ood[25] = 20.0  # 数字外トークンが支配的
    ro_ood = compute_digit_readout_from_logits(
        logits_ood, list(range(1, 10)), axis="V", position=0
    )
    assert ro_ood.non_digit_mass > 0.99

    # arousal_after_generated_v
    prep = SimpleNamespace(prompt="Text: hello")
    res_av = arousal_after_generated_v(prep, model=model, tokenizer=tok, sampling=False)
    assert 1 <= res_av["generated_v"] <= 9
    assert 1.0 <= res_av["a_readout"].expected <= 9.0

    # B3 の構造的性質：pre_V より後方位置 (pos=999) へのフックは V 読み取りに一切影響しない
    ro_clean = digit_distribution(prep, "V", model=model, tokenizer=tok)
    q = make_random_orthonormal_subspaces(16, 2, [5])[0]
    ro_after_pre_a = digit_distribution(
        prep,
        "V",
        model=model,
        tokenizer=tok,
        hooks=[(1, [999], subspace_ablate(q, np.zeros(16, dtype=np.float32)))],
    )
    assert ro_clean.expected == ro_after_pre_a.expected
    assert np.array_equal(ro_clean.digit_logits, ro_after_pre_a.digit_logits)


def test_real_cached_primary_6_tokenizers_single_token_and_pre_v_position() -> None:
    """実装計画書 §7: 6 モデルすべてのローカルキャッシュ済みトークナイザで 1〜9 単一トークンと pre_V 直後を検証。"""
    transformers = pytest.importorskip("transformers")
    ensure_post_iclr_imports()
    from affective_empathy_eval.likelihood import (
        build_va_candidates,
        prepare_joint_sequence_with_boundary,
        resolve_joint_stage_index,
    )
    from affective_empathy_eval.prompts import (
        TaskType,
        build_prompt,
        get_generation_stage_tokens,
    )

    primary_6 = ["qwen1.5b", "qwen3b", "qwen7b", "llama3b", "llama8b", "gemma1b"]
    template = build_va_candidates()[40]["json_str"]  # {"valence": 5, "arousal": 5}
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
        full_ids, cand_start = prepare_joint_sequence_with_boundary(
            prompt=prompt, candidate=template, tokenizer=tok
        )
        cand_toks = tok.encode(template, add_special_tokens=False)
        offsets = get_generation_stage_tokens(cand_toks, tok, candidate_str=template)
        pos_pre_v = resolve_joint_stage_index(
            cand_start, "pre_V", offsets, len(full_ids)
        )
        verify_pre_axis_position(tok, full_ids, pos_pre_v, expected_digit="5")
        checked += 1

    assert checked >= 1, (
        "ローカルキャッシュ済み主モデルトークナイザが 1 つも検証できませんでした"
    )


# ------------------------------------------------------------------ 4. sites / stats / sign / freegen
def test_sites_stats_sign_and_freegen(tmp_path: Path) -> None:
    s_q15 = resolve_site("qwen1.5b", position="pre_V")
    s_l8 = resolve_site("llama8b", position="pre_V")
    assert s_q15.single_layer == 20
    assert s_l8.single_layer == 23
    assert 0.65 <= s_l8.rel_depth <= 0.78

    # stats: slope_beta, ratio_ci, equivalence_test, classify_transfer_hypothesis
    rng = np.random.default_rng(42)
    nat = rng.uniform(0.5, 2.0, size=96)
    s_self = 0.9 * nat + rng.normal(0, 0.05, size=96)
    s_reader_shared = 0.88 * nat + rng.normal(0, 0.05, size=96)
    s_reader_partial = 0.45 * nat + rng.normal(0, 0.05, size=96)
    s_rand = rng.normal(0, 0.05, size=96)

    b_self = slope_beta(s_self, nat, n_boot=200, seed=42)
    assert 0.8 < b_self["point"] < 1.0
    r_sh = ratio_ci(s_reader_shared, s_self, nat, n_boot=200, seed=42)
    r_pa = ratio_ci(s_reader_partial, s_self, nat, n_boot=200, seed=42)
    r_rd = ratio_ci(s_rand, s_self, nat, n_boot=200, seed=42)

    assert equivalence_test(r_sh["ci_lower"], r_sh["ci_upper"])["equivalent"] is True
    assert (
        classify_transfer_hypothesis(a1_passed=True, rho_reader=r_sh, rho_random=r_rd)[
            "hypothesis"
        ]
        == "H-shared"
    )
    assert (
        classify_transfer_hypothesis(a1_passed=True, rho_reader=r_pa, rho_random=r_rd)[
            "hypothesis"
        ]
        == "H-partial"
    )
    assert (
        classify_transfer_hypothesis(a1_passed=False, rho_reader=r_sh, rho_random=r_rd)[
            "hypothesis"
        ]
        == "not_evaluable"
    )

    # sign 固定と改ざん検出
    sign_file = tmp_path / "sign_v.json"
    rec = fix_sign_from_discovery("emobank", "V", -nat, out_path=sign_file, n_boot=200)
    assert rec["sign"] == -1 and rec["ci_excludes_zero"] is True
    loaded = load_and_verify_sign(sign_file, expected_sha256=rec["sha256"])
    assert loaded["sign"] == -1
    tampered = dict(loaded)
    tampered["sign"] = 1
    sign_file.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError):
        load_and_verify_sign(sign_file)

    # freegen: 決定的 seed・JSON パース・sample_ratings
    assert deterministic_seed_from_stimulus(
        "p001", 0
    ) == deterministic_seed_from_stimulus("p001", 0)
    assert deterministic_seed_from_stimulus(
        "p001", 0
    ) != deterministic_seed_from_stimulus("p002", 0)
    assert parse_va_json_response('{"valence": 7, "arousal": 3}') == (7, 3, None)
    assert parse_va_json_response('{"valence": 10, "arousal": 3}')[2] == "out_of_range"
    assert parse_va_json_response('{"valence": true, "arousal": 3}')[2] == "bool_value"
    assert parse_va_json_response("not json")[2] == "json_parse_error"

    model = _ToyCausalLM(vocab_size=32, d=16, n_layers=2)
    tok = _ToyTokenizer()
    fg = sample_ratings(
        SimpleNamespace(prompt="Text: test"),
        n=5,
        temperature=0.7,
        model=model,
        tokenizer=tok,
        stimulus_id="s1",
    )
    assert fg.n_samples == 5 and fg.n_valid == 5 and fg.failure_rate == 0.0


# ------------------------------------------------------------------ 5. Phase A 分離・DAS・独立性・事前登録照合（§7）
def test_phase_a_separation_das_prereg_and_independence(tmp_path: Path) -> None:
    # 分割の分離: Confirmation の pair_id が混入したら必ず停止
    ok_sep = assert_discovery_only(["p1", "p2", "p3"], ["p4", "p5"])
    assert ok_sep["confirmation_overlap_count"] == 0
    with pytest.raises(ValueError):
        assert_discovery_only(["p1", "p4"], ["p4", "p5"])

    # PCA / Ridge / Procrustes / DAS / C1 Self 固有成分 / 主角 / プロンプト変種
    rng = np.random.default_rng(7)
    n, d = 30, 12
    h_neu = rng.standard_normal((n, d)).astype(np.float32)
    true_dir = np.zeros(d, dtype=np.float32)
    true_dir[0] = 2.0
    h_cli = (
        h_neu
        + true_dir[None, :]
        + 0.05 * rng.standard_normal((n, d)).astype(np.float32)
    )

    q_pca = fit_pca_subspace(h_cli, h_neu, rank=2)
    assert q_pca.shape == (d, 2)
    q_ridge = fit_ridge_subspace(
        np.vstack([h_neu, h_cli]), np.array([3.0] * n + [7.0] * n), rank=2
    )
    assert q_ridge.shape == (d, 2)
    lmap = fit_procrustes_map(h_neu, h_cli)
    assert lmap.weight.shape == (d, d)

    # DAS 学習（線形ヘッド上で KL 減少＋直交性維持＋分離検査）
    head = nn.Linear(d, 9, bias=False)
    target_probs = np.zeros((n, 9), dtype=np.float32)
    target_probs[:, 6] = 1.0
    das_out = fit_das_subspace(
        h_neu,
        h_cli,
        target_probs,
        head,
        rank=2,
        pair_ids=[f"d_{i}" for i in range(n)],
        confirmation_pair_ids=["c_0", "c_1"],
        max_epochs=15,
        patience=5,
    )
    assert das_out["Q"].shape == (d, 2)
    assert das_out["separation"]["confirmation_overlap_count"] == 0

    # C1 Self 固有成分
    c1 = extract_self_specific_subspace(q_pca, q_pca[:, :1])
    assert c1["established"] is True and c1["rank"] == 1
    c1_empty = extract_self_specific_subspace(q_pca, q_pca)
    assert c1_empty["established"] is False and c1_empty["rank"] == 0

    # 主角 & プロンプト変種
    ang = principal_angles_deg(q_pca, q_pca)
    assert ang["max_cos"] > 0.999 and ang["min_angle_deg"] < 0.5
    assert "1 to 7" in build_scale7_prompt("hello", task="self", format_type="plain")
    assert "negative" in build_verbal_valence_prompt(
        "hello", task="reader", format_type="plain"
    )

    # 事前登録 SHA-256 照合
    prereg_tpl = (
        FOLLOWUP_ROOT / "a_shared_subspace" / "prereg" / "a_prereg_template.yaml"
    )
    h_ok = file_sha256(prereg_tpl)
    loaded_p = load_verified_prereg(prereg_tpl, h_ok)
    assert loaded_p["experiment_id"] == "a_shared_subspace"
    with pytest.raises(ValueError):
        verify_prereg_hash(prereg_tpl, "0" * 64)

    # 転移評価 summary 構造確認
    nat = np.linspace(0.5, 1.5, 40)
    summ = evaluate_transfer_summary(
        model="qwen1.5b",
        dataset="emobank",
        axis="V",
        natural_diff=nat,
        shifts_full=1.0 * nat,
        shifts_self=0.9 * nat,
        shifts_reader=0.5 * nat,
        shifts_random_list=[0.01 * nat, -0.01 * nat],
        n_boot=200,
    )
    assert summ["a1_passed"] is True and summ["decision"]["hypothesis"] == "H-partial"

    # データの独立性検査（閾値 0.7705）
    ind = audit_dataset_independence(
        ["A completely new sentence about mountain hiking."],
        ["An existing sentence about ocean swimming."],
        similarity_threshold=G8_SIMILARITY_THRESHOLD,
    )
    assert ind["exact_zero_passed"] is True and ind["similar_candidate_count"] == 0
    dup = audit_dataset_independence(
        ["An existing sentence about ocean swimming."],
        ["An existing sentence about ocean swimming."],
    )
    assert dup["exact_zero_passed"] is False and dup["exact_match_count"] == 1


# ------------------------------------------------------------------ 6. 保護検査 & B1/B4/B5/B6 成果物検証（§7）
def test_protection_runner_and_phase_b_outputs(tmp_path: Path) -> None:
    rid = make_run_id("T1", "toy", "synth", "disc", 1)
    assert rid == "T1_toy_synth_disc_001"

    # 軽量ディレクトリを保護対象として FollowupRun の前後検査・追記専用をテスト
    prot_dir = tmp_path / "protected"
    prot_dir.mkdir()
    (prot_dir / "keep.txt").write_text("immutable", encoding="utf-8")

    with FollowupRun(tmp_path / "out", rid, "T1", protect_roots=[prot_dir]) as run:
        run.write_json("ok.json", {"x": 1})

    mf = json.loads(
        (tmp_path / "out" / rid / "manifest.json").read_text(encoding="utf-8")
    )
    assert mf["status"] == "completed"
    assert mf["protection"]["unchanged"] is True

    # 既存 run_id の上書き拒否
    with pytest.raises(FileExistsError):
        FollowupRun(tmp_path / "out", rid, "T1", protect_roots=[prot_dir])

    # 実行済み B1・B4・B5・B6 の各実験で completed かつ protection.unchanged == True があること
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
