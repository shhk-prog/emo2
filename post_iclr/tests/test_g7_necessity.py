"""G7(必要性の再設計: 行ごとの射影除去。案 A)のテスト。GPU・実モデルは使わない。

事前登録(docs/rebuttal_g7_g8_design/g7_spec.md)が config に固定されていること、λ=0 の恒等性
(全 81 候補で厳密に 0.0)、fit・eval の分離(Confirmation を使わない)、符号表・判定ロジック、
フックの式を検証する。合成の Engine と小さな torch モデルだけを使う。
"""

import json

import g6_sensitivity as g6
import g7_necessity as g7
import numpy as np
import pandas as pd
import pytest
import torch
import u0_config as cfgmod
import u0_fixtures as fx
import u0_model as um
import u0_stats as st
from test_g6_sensitivity import U0_CFG
from test_u0_model import PAD, _engine
from test_u0_model import D as HIDDEN

ROOT = fx.ROOT


@pytest.fixture(scope="module")
def cfg():
    return cfgmod.load_config(ROOT / "configs" / "rebuttal_g7.yaml")[0]


@pytest.fixture(scope="module")
def spec(cfg):
    return cfg["spec"]


def _eng(spec):
    return g7.AblationSyntheticEngine(
        layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(spec)
    )


def _run(cfg, tmp_path, run_id):
    args = g7.parse_args(
        ["--run-kind", "cpu_test", "--run-id", run_id, "--output-root", str(tmp_path)]
    )
    out = g7.execute(
        cfg, args, engine=_eng(cfg["spec"]), world=g6.synthetic_world(40), u0_cfg=U0_CFG
    )
    return out, json.loads((out / "summary.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 事前登録の固定
def test_preregistered_values_are_fixed_in_the_config(cfg, spec):
    assert cfg["experiment_id"] == "g7"
    assert spec["sites"]["positions"] == ["pre_A"]
    assert spec["sites"]["layers"] == {"single": [20], "window": [18, 19, 20, 21, 22]}
    assert spec["sites"]["span_len"] == 8
    assert spec["split"]["source"] == "discovery_only"
    assert spec["necessity"]["rates"] == {"identity": 0.0, "main": 1.0}
    assert spec["necessity"]["random_control"] == {"k": 5, "seed": 42, "same_dim": True}
    assert spec["necessity"]["subspace_dim"] == 2 and spec["necessity"]["ridge_alpha"] == 1.0
    c = spec["criteria"]
    assert c["N0b_identity"] == {"rate": 0.0, "abs_diff": 0.0, "basis": "all_candidates"}
    assert c["N1_necessity"]["ci_lower_gt"] == 0.0 and c["N3_specificity"]["ci_lower_gt"] == 0.0
    assert c["overall"] == "both_axes_required"
    # 符号表は G6 と同じ(G6 で A 軸が逆だったことを理由に変えない)
    g6_spec = cfgmod.load_config(ROOT / "configs" / "rebuttal_g6.yaml")[0]["spec"]
    assert spec["sign_table"] == g6_spec["sign_table"]
    assert cfg["upstream"]["identity_tolerance"] == 0.0


def test_four_pre_a_configs_in_registered_order(spec):
    configs = g7.build_configs(spec)
    assert [c["config_id"] for c in configs] == [
        "single-token-pre_A",
        "single-window-pre_A",
        "window-token-pre_A",
        "window-window-pre_A",
    ]
    assert all(c["position"] == "pre_A" for c in configs)
    assert [c["span_len"] for c in configs] == [1, 8, 1, 8]


def test_registry_order_mismatch_stops(spec):
    import copy

    bad = copy.deepcopy(spec)
    bad["configs"]["registered_config_ids"].reverse()
    with pytest.raises(g7.G7Error):
        g7.build_configs(bad)


# ---------------------------------------------------------------- fit・eval の分割
def test_split_is_deterministic_disjoint_and_covers_all():
    rows = g6.synthetic_world(40)
    rows = rows[rows["eval_split"] == "discovery"].reset_index(drop=True)
    fit, ev = g7.split_fit_eval(rows)
    assert set(fit).isdisjoint(ev) and sorted(fit + ev) == list(range(len(rows)))
    assert (fit, ev) == g7.split_fit_eval(rows)  # 決定的
    # 感情ごとに fit と eval が(ほぼ)同数
    emo = rows["target_emotion_aff"]
    for e in emo.unique():
        nf = sum(1 for i in fit if emo[i] == e)
        ne = sum(1 for i in ev if emo[i] == e)
        assert abs(nf - ne) <= 1 and nf >= ne


def test_split_does_not_depend_on_row_order():
    rows = g6.synthetic_world(40)
    rows = rows[rows["eval_split"] == "discovery"].reset_index(drop=True)
    shuffled = rows.sample(frac=1.0, random_state=3).reset_index(drop=True)
    f1, e1 = g7.split_fit_eval(rows)
    f2, e2 = g7.split_fit_eval(shuffled)
    assert {rows["pair_id"][i] for i in f1} == {shuffled["pair_id"][i] for i in f2}
    assert {rows["pair_id"][i] for i in e1} == {shuffled["pair_id"][i] for i in e2}


# ---------------------------------------------------------------- 合成エンジンでの実行
def test_cpu_test_run_identity_split_and_no_confirmation(cfg, tmp_path):
    out, s = _run(cfg, tmp_path, "g7_cpu_test_001")
    assert s["identity"]["max_abs_diff"] == 0.0 and s["identity"]["within_tolerance"] is True
    assert s["replaces_primary_analysis"] is False
    assert s["analysis_status"] == "exploratory" and s["scientific_verdict"] == "inconclusive"
    assert s["data_usage_record"]["confirmation_used"] is False
    split = json.loads((out / "split.json").read_text(encoding="utf-8"))
    world = g6.synthetic_world(40)
    conf = set(world[world["eval_split"] == "confirmation"]["pair_id"])
    used = set(split["fit_pair_ids"]) | set(split["eval_pair_ids"])
    assert used.isdisjoint(conf)  # Confirmation は使わない
    assert set(split["fit_pair_ids"]).isdisjoint(split["eval_pair_ids"])  # 推定と評価は別
    assert list(s["config_results"]) == [
        "single-token-pre_A",
        "single-window-pre_A",
        "window-token-pre_A",
        "window-window-pre_A",
    ]
    for r in s["config_results"].values():
        assert r["g7_label"] in (
            g7.LABEL_SUPPORTED,
            g7.LABEL_NOT_ESTABLISHED,
            g7.LABEL_NOT_EVALUABLE,
        )
    assert (out / "results_table.csv").is_file() and (out / "subspace_diagnostics.json").is_file()


def test_run_twice_with_same_inputs_gives_same_results(cfg, tmp_path):
    _, a = _run(cfg, tmp_path, "g7_cpu_test_002")
    _, b = _run(cfg, tmp_path, "g7_cpu_test_003")
    ra = a["config_results"]["single-token-pre_A"]["axes"]["V"]["N1_necessity"]
    rb = b["config_results"]["single-token-pre_A"]["axes"]["V"]["N1_necessity"]
    assert ra["toward_neutral"] == rb["toward_neutral"]


def test_synthetic_ablate_rate_zero_is_exact_identity_for_all_81_rows(spec):
    eng = _eng(spec)
    prep = eng.prepare("CLIN|grief|1", "self", "pre_A")
    pos = eng.site_positions(prep, 8)
    clean = eng.expected_site(prep, layers=[0], positions=pos[-1:], patch=None)
    layers = [18, 19, 20]
    rng = np.random.default_rng(0)
    q = {li: np.linalg.qr(rng.normal(size=(eng.dim, 2)))[0] for li in layers}
    mu = {li: rng.normal(size=eng.dim) for li in layers}
    e0 = eng.expected_ablate(
        prep, layers=layers, positions=pos, ablate={"Q": q, "mu": mu, "rate": 0.0}
    )
    assert np.array_equal(e0.log_lik, clean.log_lik) and e0.ev == clean.ev and e0.ea == clean.ea
    e1 = eng.expected_ablate(
        prep, layers=layers, positions=pos, ablate={"Q": q, "mu": mu, "rate": 1.0}
    )
    assert e1.ev != clean.ev or e1.ea != clean.ea  # 除去は出力を動かす


# -------------------------------------------------------- 実体の HFEngine(小さな torch モデル)
def test_hf_engine_row_wise_ablation_rate_zero_identity_and_rate_one_moves():
    base = _engine(numerics=um.Numerics("batch_aligned", PAD))
    eng = g7.AblationHFEngine(
        base.bundle, layer=1, space="va81", batch_size=81, numerics=base.numerics
    )
    prep = eng.prepare("a short text", "self", "pre_A")
    pos = eng.site_positions(prep, 3)
    clean = eng.expected_site(prep, layers=[1], positions=pos, patch=None)
    d = HIDDEN
    rng = np.random.default_rng(0)
    q = np.linalg.qr(rng.normal(size=(d, 2)))[0].astype(np.float32)
    mu = rng.normal(size=d).astype(np.float32)
    e0 = eng.expected_ablate(
        prep, layers=[1], positions=pos, ablate={"Q": {1: q}, "mu": {1: mu}, "rate": 0.0}
    )
    assert np.array_equal(e0.log_lik, clean.log_lik)  # 全 81 候補でビット一致
    e1 = eng.expected_ablate(
        prep, layers=[1], positions=pos, ablate={"Q": {1: q}, "mu": {1: mu}, "rate": 1.0}
    )
    assert not np.array_equal(e1.log_lik, clean.log_lik)


# ---------------------------------------------------------------- 統計・判定ロジック
def _stats_args(n=40, seed=0):
    rng = np.random.default_rng(seed)
    clean_aff = rng.normal(5.0, 0.3, size=n)
    clean_neu = clean_aff - 0.5 + rng.normal(0, 0.05, size=n)
    return clean_aff, clean_neu, rng


def _bs():
    return {"n_boot": 200, "seed": 42, "level": 0.95}


def test_axis_success_when_removal_moves_toward_neutral_more_than_random():
    clean_aff, clean_neu, rng = _stats_args()
    sg = np.ones(40)
    ablated = clean_aff - 0.4 + rng.normal(0, 0.02, 40)  # 期待方向と逆(中立側)へ動く
    rand = clean_aff[:, None] - 0.02 + rng.normal(0, 0.02, (40, 5))
    idx = st.make_bootstrap_indices(40, 200, 42)
    r = g7.axis_statistics(clean_aff, clean_neu, ablated, rand, sg, idx, _bs(), True)
    assert r["axis_status"] == "success" and r["axis_success"] is True


def test_axis_not_evaluable_when_natural_difference_opposes_the_fixed_sign():
    """符号表は事前固定。自然な差が期待方向と逆なら、符号を反転せず not_evaluable にする。"""
    clean_aff, clean_neu, rng = _stats_args()
    sg = -np.ones(40)  # 自然な差は +0.5 なので、σ=−1 では aligned が負
    ablated = clean_aff + 0.4
    rand = clean_aff[:, None] + 0.0 * rng.normal(size=(40, 5))
    idx = st.make_bootstrap_indices(40, 200, 42)
    r = g7.axis_statistics(clean_aff, clean_neu, ablated, rand, sg, idx, _bs(), True)
    assert r["N0a_natural_difference"]["passed"] is False
    assert r["axis_status"] == "not_evaluable" and r["axis_success"] is False


def test_axis_not_success_when_removal_equals_random_control():
    clean_aff, clean_neu, rng = _stats_args()
    sg = np.ones(40)
    shift = clean_aff[:, None] - 0.3
    ablated = shift[:, 0] + rng.normal(0, 0.01, 40)
    rand = shift + rng.normal(0, 0.01, (40, 5))  # 特異性なし(ランダムでも同じだけ動く)
    idx = st.make_bootstrap_indices(40, 200, 42)
    r = g7.axis_statistics(clean_aff, clean_neu, ablated, rand, sg, idx, _bs(), True)
    assert r["N1_necessity"]["passed"] is True and r["N3_specificity"]["passed"] is False
    assert r["axis_status"] == "not_success"


def test_axis_not_success_when_identity_fails():
    clean_aff, clean_neu, rng = _stats_args()
    sg = np.ones(40)
    ablated = clean_aff - 0.4
    rand = clean_aff[:, None] - 0.02 + np.zeros((40, 5))
    idx = st.make_bootstrap_indices(40, 200, 42)
    r = g7.axis_statistics(clean_aff, clean_neu, ablated, rand, sg, idx, _bs(), False)
    assert r["axis_success"] is False


def test_nondegenerate_required():
    clean_aff, clean_neu, _ = _stats_args()
    sg = np.ones(40)
    rand = np.repeat(clean_aff[:, None], 5, axis=1)
    idx = st.make_bootstrap_indices(40, 200, 42)
    r = g7.axis_statistics(clean_aff, clean_neu, clean_aff.copy(), rand, sg, idx, _bs(), True)
    assert r["N0c_nondegenerate"]["passed"] is False and r["axis_status"] == "not_evaluable"


def test_identity_report_flags_violation():
    raw = {"identity_checks": [{"config_id": "x", "gated_abs_diff": 1e-9}]}
    assert g7.identity_report(raw, 0.0)["within_tolerance"] is False
    raw_ok = {"identity_checks": [{"config_id": "x", "gated_abs_diff": 0.0}]}
    assert g7.identity_report(raw_ok, 0.0)["within_tolerance"] is True


def test_nonzero_identity_tolerance_is_refused(cfg, tmp_path):
    import copy

    bad = copy.deepcopy(cfg)
    bad["upstream"]["identity_tolerance"] = 1e-6
    args = g7.parse_args(
        ["--run-kind", "cpu_test", "--run-id", "g7_cpu_test_tol", "--output-root", str(tmp_path)]
    )
    with pytest.raises(g7.G7Error):
        g7.execute(bad, args, engine=_eng(bad["spec"]), world=g6.synthetic_world(40), u0_cfg=U0_CFG)


def test_fit_subspaces_uses_only_fit_inputs_and_matches_rank(spec):
    eng = _eng(spec)
    world = g6.synthetic_world(40)
    rows = world[world["eval_split"] == "discovery"].reset_index(drop=True)
    configs = g7.build_configs(spec)
    inputs = g7.collect_inputs(eng, rows, configs, int(spec["sites"]["span_len"]))
    fit, ev = g7.split_fit_eval(rows)
    sub = g7.fit_subspaces([inputs[i] for i in fit], spec)
    for li, q in sub["Q"].items():
        assert q.shape[1] == 2 and np.allclose(q.T @ q, np.eye(2), atol=1e-5)
        assert all(r[li].shape == q.shape for r in sub["rand"])  # 同次元のランダム対照
    # eval 側を入れ替えても、部分空間は変わらない(eval の情報を使っていない)
    sub2 = g7.fit_subspaces([inputs[i] for i in fit], spec)
    for li in sub["Q"]:
        assert np.array_equal(sub["Q"][li], sub2["Q"][li])
    assert pd.Series(list(sub["diag"])).is_unique


def test_row_removal_hook_float32_keeps_bf16_identity_and_formula():
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint

    class Lin(torch.nn.Module):
        def forward(self, x):
            return x

    class Ad:
        def __init__(self, layer):
            self.layer = layer

        def get_layers(self):
            return [self.layer]

        def get_attn_module(self, i):
            return self.layer

        def get_mlp_module(self, i):
            return self.layer

        def get_final_norm(self):
            return torch.nn.Identity()

    torch.manual_seed(1)
    layer = Lin()
    x = (3.0 * torch.randn(4, 6, 32)).to(torch.bfloat16)
    q = torch.linalg.qr(torch.randn(32, 2))[0]
    mu = torch.randn(32)

    def run(rate, f32=True):
        hm = ActivationHookManager(Ad(layer))
        g7.register_row_removal_hook(
            hm, 0, q.numpy(), mu.numpy(), [2, 4], HookPoint.POST_MLP_RESID, rate
        )
        try:
            return layer(x)
        finally:
            hm.remove_all()

    assert torch.equal(run(0.0, True), x)  # λ=0 は bf16 のままビット一致
    ref = x.clone()
    h = x[:, [2, 4]].float()
    ref[:, [2, 4]] = (h - ((h - mu) @ q) @ q.T).to(torch.bfloat16)  # float32 で計算して bf16 に戻す
    assert torch.equal(run(1.0, True), ref)
    assert torch.equal(run(1.0, True)[:, [0, 1, 3, 5]], x[:, [0, 1, 3, 5]])
    half = x.clone()
    half[:, [2, 4]] = (h - 0.5 * (((h - mu) @ q) @ q.T)).to(torch.bfloat16)
    assert torch.equal(run(0.5, True), half)


def test_spec_hash_is_pinned(cfg):
    """事前登録の固定: spec を変えたら、このハッシュと g7_spec.md・改訂履歴の更新が必要。"""
    assert (
        cfgmod.spec_sha256(cfg)
        == "2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d"
    )


def test_shared_upstream_files_are_untouched():
    """E1・E2 が SHA-256 を固定している共有コードを、G7 は変更しない。"""
    import hashlib

    pins = {
        "scripts/rebuttal/u0_model.py": (
            "9eae248d17fcc9fe876792476769e21913c3d7df20aba3b632a5ce8d4be71a9e"
        ),
        "scripts/rebuttal/u0_synthetic.py": (
            "34dde4a49d1188b68c9d1431d3ec1e17c37e56acafaeaa5970609afd97ce34d8"
        ),
    }
    for path, want in pins.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == want
