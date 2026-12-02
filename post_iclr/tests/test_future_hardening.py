"""レビュー所見（R-01〜R-10）への対応の検証。CPU のみ・合成データ。GPU・実データは使わない。

- R-01: 上流コード（u0_model など）の SHA-256・引数名の固定と、変更の検出
- R-02: 独立性を、自己申告 JSON ではなく実入力から再検証する
- R-03: GPU の dry_run・cpu_test の出力を results/ に書かない
- R-04: 承認参照の形式の検証（形式のみ。承認の記録そのものの確認ではない）
- R-05: 判定条件が欠けていれば not_evaluable
- R-06: u0_runs との読み取り専用の比較（存在しない・import できなければ skip）
- R-07: ブートストラップの回数・seed・水準は呼び出し側が必ず渡す
- R-10: 7B の開始条件は、実行記録と決定ログの行で確かめる
"""

import copy
import csv
import hashlib
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts" / "future"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import e1_gate_calibration as cal  # noqa: E402
import e1_stimulus_split as split  # noqa: E402
import e3_preflight as e3  # noqa: E402

from affective_empathy_eval import future_prereg as fp  # noqa: E402
from affective_empathy_eval import future_runs as fr  # noqa: E402
from affective_empathy_eval import state_space as ss  # noqa: E402

E1 = yaml.safe_load((ROOT / "configs" / "future_e1_positive_control.yaml").read_text("utf-8"))
E2 = yaml.safe_load((ROOT / "configs" / "future_e2_state_space.yaml").read_text("utf-8"))
E3 = yaml.safe_load((ROOT / "configs" / "future_e3_scale.yaml").read_text("utf-8"))
MODELS = yaml.safe_load((ROOT / "configs" / "models.yaml").read_text("utf-8"))


# =========================================================================== R-01 上流 API の固定
def _write_upstream(tmp_path, params="model_id, device, *, models_config=None", body=""):
    f = tmp_path / "scripts" / "rebuttal" / "u0_model.py"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(
        f"def load_pinned_model({params}):\n    return 1\n{body}\n"
        "class HFEngine:\n    def prepare(self, text, task):\n        return text\n",
        encoding="utf-8",
    )
    return f


def _pins(tmp_path):
    f = tmp_path / "scripts" / "rebuttal" / "u0_model.py"
    sigs = fp.function_signatures(f, ["load_pinned_model", "HFEngine.prepare"])
    return {
        "files": {
            "scripts/rebuttal/u0_model.py": {
                "sha256": fp.sha256_file(f),
                "symbols": {k: v for k, v in sigs.items()},
            }
        }
    }


def test_signatures_are_read_without_importing_the_file(tmp_path):
    f = tmp_path / "boom.py"
    f.write_text("raise SystemExit('import されたら失敗')\ndef g(a, *b, c=1, **d):\n    pass\n")
    assert fp.function_signatures(f, ["g", "nope"]) == {"g": ["a", "*b", "c", "**d"], "nope": None}


def test_unchanged_upstream_matches(tmp_path):
    _write_upstream(tmp_path)
    rep = fp.check_upstream_api(_pins(tmp_path), tmp_path)
    assert rep["matches"] is True and rep["mismatches"] == []
    assert rep["files"]["scripts/rebuttal/u0_model.py"]["sha256"]


def test_changed_hash_or_signature_or_missing_file_is_detected(tmp_path):
    f = _write_upstream(tmp_path)
    pins = _pins(tmp_path)
    f.write_text(f.read_text() + "\n# G6 が追記\n", encoding="utf-8")  # 中身だけ変わる
    rep = fp.check_upstream_api(pins, tmp_path)
    assert not rep["matches"] and any(m.startswith("sha256_changed") for m in rep["mismatches"])
    _write_upstream(tmp_path, params="model_id, device, revision, *, models_config=None")
    rep = fp.check_upstream_api(pins, tmp_path)
    assert any(m.startswith("signature_changed") for m in rep["mismatches"])
    f.unlink()
    rep = fp.check_upstream_api(pins, tmp_path)
    assert any(m.startswith("missing_file") for m in rep["mismatches"])


@pytest.mark.parametrize("kind", ["cpu_test", "dry_run", "production"])
def test_upstream_change_stops_every_checked_run_kind_including_cpu_test(tmp_path, kind):
    f = _write_upstream(tmp_path)
    pins = _pins(tmp_path)
    f.write_text(f.read_text() + "\n# 変更\n", encoding="utf-8")
    run = fr.FutureRun(tmp_path / "out", "e1_x", "e1_up_001", experiment_id="e1", run_kind=kind)
    extra = (
        {"approval_ref": "decision_log:abc123", "slurm_job_id": "1"} if kind != "cpu_test" else {}
    )
    with pytest.raises(fp.UpstreamApiError):
        run.start(spec_hash="h", upstream_api=pins, repo_root=tmp_path, **extra)
    assert fr.run_state(run.out_dir) == "allocated"  # 開始記録は作られない


@pytest.mark.parametrize("kind", ["cpu_test", "dry_run", "production"])
def test_checked_run_kinds_cannot_skip_the_upstream_check(tmp_path, kind):
    run = fr.FutureRun(
        tmp_path / "out" / "scratch_only", "e1_x", "e1_up_002", experiment_id="e1", run_kind=kind
    )
    extra = (
        {"approval_ref": "decision_log:abc123", "slurm_job_id": "1"} if kind != "cpu_test" else {}
    )
    with pytest.raises(fr.RunStateError, match="上流 API"):
        run.start(spec_hash="h", **extra)


def test_matching_upstream_is_recorded_with_current_hashes(tmp_path):
    _write_upstream(tmp_path)
    run = fr.FutureRun(
        tmp_path / "out", "e1_x", "e1_up_003", experiment_id="e1", run_kind="cpu_test"
    )
    run.start(spec_hash="h", upstream_api=_pins(tmp_path), repo_root=tmp_path)
    rec = json.loads((run.out_dir / "run_start.json").read_text())
    chk = rec["upstream_api_check"]
    assert chk["matches"] is True
    assert chk["files"]["scripts/rebuttal/u0_model.py"]["sha256"]


def test_committed_pins_match_the_current_u0_files():
    """G6 が u0_model.py・u0_synthetic.py を変えると、ここで失敗して知らせる（意図した検出）。"""
    for cfg in (E1, E2):
        rep = fp.check_upstream_api(cfg["spec"]["upstream_api"], ROOT)
        assert rep["matches"], rep["mismatches"]
    # 計画 §1.2 の依存 2 ファイルが、どちらの設定でも固定されている
    for cfg in (E1, E2):
        assert set(cfg["spec"]["upstream_api"]["files"]) == {
            "scripts/rebuttal/u0_model.py",
            "scripts/rebuttal/u0_synthetic.py",
        }


def test_e1_pins_cover_every_u0_model_symbol_the_gpu_path_uses():
    syms = E1["spec"]["upstream_api"]["files"]["scripts/rebuttal/u0_model.py"]["symbols"]
    src = (ROOT / "scripts" / "future" / "e1_positive_control.py").read_text(encoding="utf-8")
    for needed in ("load_pinned_model", "HFEngine", "Numerics"):
        assert needed in src
    assert {"load_pinned_model", "HFEngine.__init__", "Numerics.from_spec"} <= set(syms)


# =========================================================================== R-02 独立性の再検証
def _stim(i, side):
    words = " ".join(f"{side}{i}w{j}" for j in range(14))
    return words


def _fixture(n_each=3):
    rows = []
    for i in range(2 * n_each):
        rows.append(
            {
                "pair_id": f"N{i:02d}",
                "text_neu": _stim(i, "neu"),
                "text_aff": _stim(i, "aff"),
                "emotion": "grief",
            }
        )
    cal_rows, ev_rows = rows[:n_each], rows[n_each:]
    ids_rows = []
    for role, rs in (("calibration", cal_rows), ("evaluation", ev_rows)):
        for r in rs:
            ids_rows.append(
                {
                    "role": role,
                    "pair_id": r["pair_id"],
                    "text_neu_sha256": hashlib.sha256(r["text_neu"].encode()).hexdigest(),
                    "text_aff_sha256": hashlib.sha256(r["text_aff"].encode()).hexdigest(),
                }
            )
    existing = [
        {"pair_id": "P1", "text": "alpha beta gamma delta epsilon zeta eta theta"},
        {"pair_id": "P2", "text": "one two three four five six seven eight nine"},
    ]
    prov = {
        "creator": "a",
        "created_on": "2026-11-18",
        "method": "m",
        "derived_from_existing": False,
        "text_sha256": "H",
    }
    return rows, cal_rows, ev_rows, ids_rows, existing, prov


def _verify(rows, cal_rows, ev_rows, ids_rows, existing, prov, **kw):
    args = dict(
        cal_pair_ids=[r["pair_id"] for r in cal_rows],
        eval_pair_ids=[r["pair_id"] for r in ev_rows],
        stimuli_rows=rows,
        ids_rows=ids_rows,
        existing=existing,
        provenance=prov,
        stimuli_file_sha256="H",
        frozen_ids_sha256="f" * 64,
        shingle_n=5,
        jaccard_ge=0.5,
    )
    args.update(kw)
    return fp.reverify_independence(**args)


def test_reverification_recomputes_independence_from_real_inputs():
    rows, c, e, ids, ex, prov = _fixture()
    out = _verify(rows, c, e, ids, ex, prov)
    assert out["verified"] is True and out["independent"] is True
    assert out["verified_from"] == "inputs_recomputed" and out["verification_failures"] == []


def test_a_claim_of_independence_is_refused_when_the_inputs_overlap_existing_pairs():
    rows, c, e, ids, ex, prov = _fixture()
    # 較正・評価の両方が既存の 192 ペアの本文と重なっている（どちらの側も独立でない）
    ex = ex + [{"pair_id": "X1", "text": r["text_neu"]} for r in rows]
    with pytest.raises(fp.PreregError, match="再検証"):
        _verify(rows, c, e, ids, ex, prov, claimed={"independent": True, "verified": True})
    out = _verify(rows, c, e, ids, ex, prov, claimed={"independent": False})
    assert out["independent"] is False  # 申告が false なら、そのまま「独立でない」と返す


def test_unregistered_ids_file_makes_the_result_unverified_and_not_independent():
    rows, c, e, ids, ex, prov = _fixture()
    out = _verify(rows, c, e, ids, ex, prov, frozen_ids_sha256=None)
    assert out["verified"] is False and out["independent"] is False
    assert "ids_file_not_registered_in_decision_log" in out["verification_failures"]
    with pytest.raises(fp.PreregError):
        _verify(rows, c, e, ids, ex, prov, frozen_ids_sha256=None, claimed={"independent": True})


def test_text_changed_after_freezing_provenance_and_pair_sets_are_all_checked():
    rows, c, e, ids, ex, prov = _fixture()
    tampered = copy.deepcopy(rows)
    tampered[0]["text_neu"] += " edited"
    out = _verify(tampered, c, e, ids, ex, prov)
    assert any(f.startswith("text_hash_mismatch") for f in out["verification_failures"])
    out = _verify(rows, c, e, ids, ex, {**prov, "text_sha256": "OTHER"})
    assert "provenance_text_sha256_differs_from_stimuli_file" in out["verification_failures"]
    out = _verify(rows, c[:-1], e, ids, ex, prov)
    assert "calibration_pair_ids_differ_from_ids_file" in out["verification_failures"]
    out = _verify(rows, c, e[:-1], ids, ex, prov)
    assert "evaluation_pair_ids_differ_from_ids_file" in out["verification_failures"]


def _files(tmp_path, rows, c, e, tamper_text=False):
    stim = tmp_path / "stimuli.csv"
    with open(stim, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["pair_id", "text_neu", "text_aff", "emotion"])
        w.writeheader()
        w.writerows(rows)
    ids = tmp_path / "ids.csv"
    ids.write_bytes(split.ids_file_bytes(c, e))
    if tamper_text:
        rows2 = copy.deepcopy(rows)
        rows2[0]["text_neu"] += " later edit"
        with open(stim, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["pair_id", "text_neu", "text_aff", "emotion"])
            w.writeheader()
            w.writerows(rows2)
    prov = tmp_path / "prov.json"
    prov.write_text(
        json.dumps(
            {
                "creator": "a",
                "created_on": "2026-11-18",
                "method": "m",
                "derived_from_existing": False,
                "text_sha256": fp.sha256_file(stim),
            }
        )
    )
    existing = tmp_path / "existing.csv"
    existing.write_text("pair_id,text\nP1,alpha beta gamma delta epsilon zeta eta theta\n")
    log = tmp_path / "decision_log.md"
    log.write_text(f"| x | {fp.FROZEN_MARKER} {fp.sha256_file(ids)} |\n")
    cfg = copy.deepcopy(E1)
    cfg["spec"]["stimuli"]["existing_pairs_path"] = str(existing)
    cfg["experiment"]["decision_log"] = str(log)
    return cfg, stim, ids, prov


def test_reverify_from_files_uses_the_actual_files_not_the_claim(tmp_path):
    rows, c, e, *_ = _fixture()
    cfg, stim, ids, prov = _files(tmp_path, rows, c, e)
    cal_rows = [{"pair_id": r["pair_id"]} for r in c]
    ev_rows = [{"pair_id": r["pair_id"]} for r in e]
    out = cal.reverify_from_files(
        cfg,
        {"independent": True},
        cal_rows,
        ev_rows,
        stimuli_csv=str(stim),
        ids_csv=str(ids),
        provenance_json=str(prov),
    )
    assert out["verified"] is True and out["independent"] is True


def test_reverify_from_files_refuses_a_claim_when_the_stimuli_changed_after_freezing(tmp_path):
    rows, c, e, *_ = _fixture()
    cfg, stim, ids, prov = _files(tmp_path, rows, c, e, tamper_text=True)
    # 出所の記録のハッシュは後の本文に合わせてあるが、確定済み ID ファイルの本文ハッシュと食い違う
    with pytest.raises(fp.PreregError):
        cal.reverify_from_files(
            cfg,
            {"independent": True},
            [{"pair_id": r["pair_id"]} for r in c],
            [{"pair_id": r["pair_id"]} for r in e],
            stimuli_csv=str(stim),
            ids_csv=str(ids),
            provenance_json=str(prov),
        )


def test_without_the_real_inputs_a_claimed_independence_is_ignored():
    out = cal.reverify_from_files(
        E1,
        {"independent": True, "verified": True},
        [],
        [],
        stimuli_csv=None,
        ids_csv=None,
        provenance_json=None,
    )
    assert out["independent"] is False and out["verified"] is False
    assert out["claimed_independent_ignored"] is True


def _rows_for_calibration(n=20, seed=1):
    import test_future_e1 as t1

    return t1._rows(n, seed)


def test_confirmatory_needs_a_verified_independence_even_if_the_config_allows_it():
    cfg = copy.deepcopy(E1)
    cfg["spec"]["allow_confirmatory_labels"] = True
    rows_c, rows_e = _rows_for_calibration(30, 1), _rows_for_calibration(30, 2)
    h = fp.spec_hash(cfg["spec"]["slope_spec"])
    kw = dict(cal_slope_spec_hash=h, eval_slope_spec_hash=h, identity_ok=True)
    unverified = cal.run_calibration(cfg, rows_c, rows_e, independence={"independent": True}, **kw)
    assert unverified["decision"]["confirmatory"] is False
    verified = cal.run_calibration(
        cfg, rows_c, rows_e, independence={"independent": True, "verified": True}, **kw
    )
    assert verified["decision"]["confirmatory"] is True
    closed = cal.run_calibration(
        E1, rows_c, rows_e, independence={"independent": True, "verified": True}, **kw
    )
    assert closed["decision"]["confirmatory"] is False  # 既定の設定（false）では閉じたまま


# =========================================================================== R-05 欠けた条件
def test_identity_must_be_confirmed_from_the_data_and_has_no_default():
    ok = [{"shift_alpha_+0.0": "0.0"}, {"shift_alpha_+0.0": "0.0"}]
    assert cal.identity_from_rows(ok) is True
    assert cal.identity_from_rows([{"shift_alpha_+0.0": "1e-9"}]) is False
    assert cal.identity_from_rows([{"gamma": "0.1"}]) is False  # 列がなければ確認できない
    assert cal.identity_from_rows([]) is False
    rows = _rows_for_calibration(10, 1)
    h = fp.spec_hash(E1["spec"]["slope_spec"])
    with pytest.raises(TypeError):
        cal.run_calibration(
            E1,
            rows,
            rows,
            cal_slope_spec_hash=h,
            eval_slope_spec_hash=h,
            independence={"independent": False},
        )
    res = cal.run_calibration(
        E1,
        rows,
        rows,
        cal_slope_spec_hash=h,
        eval_slope_spec_hash=h,
        independence={"independent": False},
        identity_ok=False,
    )
    assert res["decision"]["label"] == E1["spec"]["labels"]["not_evaluable"]


def test_sign_condition_without_correlations_is_not_evaluable_not_robust():
    inside = {"ci_lower": -0.02, "ci_upper": 0.02, "diff": 0.0}
    missing_r = ss.equivalence_verdict(inside, 0.10, r_ref_ci=(0.5, 0.7))
    assert missing_r["robust"] is False and missing_r["not_evaluable"] is True
    assert missing_r["reason"] == "sign_required_but_r_missing"
    half = ss.equivalence_verdict(inside, 0.10, r_ref_ci=(0.5, 0.7), r_s=0.4)
    assert half["robust"] is False and half["not_evaluable"] is True
    # 符号が要らない場合（参照の区間が 0 を含む）は、r が無くても判定できる
    free = ss.equivalence_verdict(inside, 0.10, r_ref_ci=(-0.1, 0.2))
    assert free["robust"] is True and free["sign_required"] is False


# =========================================================================== R-07 設定値の明示
def test_bootstrap_functions_have_no_default_counts_seeds_or_levels():
    v = np.arange(10.0)
    for call in (
        lambda: ss.bootstrap_median_ci(v),
        lambda: ss.bootstrap_median_ci(v, n_boot=10),
        lambda: ss.paired_corr_diff_ci(v, v, v, v),
        lambda: ss.identifiability_verdict(v, v),
        lambda: ss.build_control_texts(["a b c"], [3], 2),
        lambda: cal.bootstrap_mean(v),
    ):
        with pytest.raises(TypeError):
            call()
    med, lo, hi = ss.bootstrap_median_ci(v, n_boot=50, seed=1, level=0.9)
    assert lo <= med <= hi


# =========================================================================== R-03 出力の隔離
@pytest.mark.parametrize("kind", ["cpu_test", "dry_run"])
def test_isolated_run_kinds_refuse_results_directories(tmp_path, kind):
    with pytest.raises(fr.RunWriteError, match="results/"):
        fr.FutureRun(
            tmp_path / "results" / "future", "e1_x", "e1_iso_001", experiment_id="e1", run_kind=kind
        )
    fr.FutureRun(  # scratch なら確保できる
        tmp_path / "scratch" / "x", "e1_x", "e1_iso_001", experiment_id="e1", run_kind=kind
    )


def test_production_may_use_results_and_roots_are_selected_per_run_kind():
    for cfg in (E1, E2):
        exp = cfg["experiment"]
        assert fr.output_root_for(exp, "production") == exp["output_root"]
        for kind in ("dry_run", "cpu_test"):
            root = fr.output_root_for(exp, kind)
            assert root.startswith("scratch/") and "results" not in Path(root).parts
        assert fr.output_root_for(exp, "dry_run") != fr.output_root_for(exp, "cpu_test")


def test_production_run_in_results_like_directory_is_allowed(tmp_path):
    run = fr.FutureRun(
        tmp_path / "results" / "future",
        "e1_x",
        "e1_prod_001",
        experiment_id="e1",
        run_kind="production",
    )
    assert run.out_dir.is_dir()


# =========================================================================== R-04 承認参照の形式
@pytest.mark.parametrize(
    "bad", ["", "  ", "ok", "a", "decision_log:", "decision_log:a", "foo:abc123", "message abc123"]
)
def test_malformed_approval_refs_are_refused(tmp_path, bad):
    run = fr.FutureRun(
        tmp_path / "scratch", "e1_x", "e1_ap_001", experiment_id="e1", run_kind="dry_run"
    )
    with pytest.raises(fr.RunStateError):
        run.start(
            spec_hash="h",
            approval_ref=bad,
            slurm_job_id="1",
            upstream_api={"files": {}},
        )


@pytest.mark.parametrize("good", ["decision_log:abc123", "message:0b97a137", "ticket:AB-12.3"])
def test_wellformed_approval_ref_is_accepted_and_labelled_as_format_only(tmp_path, good):
    run = fr.FutureRun(
        tmp_path / "scratch", "e1_x", "e1_ap_002", experiment_id="e1", run_kind="dry_run"
    )
    run.start(spec_hash="h", approval_ref=good, slurm_job_id="1", upstream_api={"files": {}})
    rec = json.loads((run.out_dir / "run_start.json").read_text())
    assert rec["approval_ref"] == good
    chk = rec["approval_check"]
    assert chk["format_validated"] is True and chk["approval_record_verified"] is False
    assert "形式の検査のみ" in chk["note"]


# =========================================================================== R-06 u0_runs との比較
def _load_u0_runs():
    path = ROOT / "scripts" / "rebuttal" / "u0_runs.py"
    if not path.is_file():
        pytest.skip("scripts/rebuttal/u0_runs.py が存在しない（比較しない）")
    sys.path.insert(0, str(path.parent))
    try:
        return importlib.import_module("u0_runs"), importlib.import_module("u0_records")
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"u0_runs を import できない（比較しない）: {type(e).__name__}: {e}")
    finally:
        sys.path.remove(str(path.parent))


def _outcome(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return type(e).__name__
    return "ok"


def test_rejections_match_u0_runs_for_the_same_scenarios_read_only(tmp_path):
    """同じ入力に対して同じ種類の拒否になること（読み取りのみの比較。u0_runs は変更しない）。

    比較できる範囲: 既存の出力先、上書き、出力先の外への書き込み、管理ファイルへの書き込み。
    比較しない範囲: GPU 実行の承認（u0_runs は完全な開始記録の検証を伴うため同じ入力にならない）、
    run_id の形式（パターンが別。E1・E2 は ``e[12]_<名前>_NNN``）。
    """
    u0, rec = _load_u0_runs()
    exp_id = rec.EXPERIMENT_IDS[0]
    u0_root = tmp_path / "u0"

    def u0_new(run_id="e1_cmp_001"):
        return u0.U0Run.allocate(u0_root, "cmp", exp_id, "cpu_test", run_id=run_id)

    def fut_new(run_id="e1_cmp_001"):
        return fr.FutureRun(
            tmp_path / "fut", "cmp", run_id, experiment_id="e1", run_kind="cpu_test"
        )

    u0_run, fut_run = u0_new(), fut_new()
    scenarios = {
        "existing_output_dir": (lambda: u0_new(), lambda: fut_new()),
        "overwrite_existing_file": (
            lambda: (u0_run.write_text("a.txt", "x"), u0_run.write_text("a.txt", "y")),
            lambda: (fut_run.write_text("a.txt", "x"), fut_run.write_text("a.txt", "y")),
        ),
        "escape_with_dotdot": (
            lambda: u0_run.write_text("../escape.txt", "z"),
            lambda: fut_run.write_text("../escape.txt", "z"),
        ),
        "absolute_path": (
            lambda: u0_run.write_text("/etc/passwd", "z"),
            lambda: fut_run.write_text("/etc/passwd", "z"),
        ),
        "managed_file": (
            lambda: u0_run.write_text("manifest.json", "{}"),
            lambda: fut_run.write_text("manifest.json", "{}"),
        ),
    }
    for name, (a, b) in scenarios.items():
        assert _outcome(a) == _outcome(b) != "ok", name


# =========================================================================== R-10 7B の開始条件
FAMILIES = ["qwen", "llama"]
STAGES = ["behavioral", "v1"]
AUTH, ADMIN = "decision_log:auth0001", "decision_log:admin0001"


def _project(tmp_path, *, skip=None, dry_run_for=None, wrong_revision_for=None, rows=True):
    raw = tmp_path / "results" / "ablation" / "scale_3b" / "raw"
    raw.mkdir(parents=True)
    sets = MODELS["model_sets"]["scale_3b"]
    for fam in FAMILIES:
        for role in ("base", "instruct"):
            for stage in STAGES:
                key = f"{fam}/{role}/{stage}"
                if key == skip:
                    continue
                rev = sets[fam][f"{role}_revision"]
                if key == wrong_revision_for:
                    rev = "0" * 40
                stem = f"{stage}_{fam}_{role}"
                (raw / f"{stem}_manifest.json").write_text(
                    json.dumps(
                        {
                            "run_type": f"{stage}_run",
                            "model_name": sets[fam][role],
                            "model_revision": rev,
                            "dry_run": key == dry_run_for,
                        }
                    )
                )
                (raw / f"{stem}_summary.json").write_text(json.dumps({"execution_success": True}))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "scale3b_done.md").write_text("3B 完了の記録")
    if rows:
        (tmp_path / "docs" / "decision_log.md").write_text(
            "| x | FUTURE_E3_7B_AUTHOR_APPROVAL auth0001 |\n"
            "| y | FUTURE_E3_7B_GPU_ADMIN_APPROVAL admin0001 |\n"
        )
    return tmp_path


def _cfg(gate):
    c = copy.deepcopy(E3)
    c["spec"]["scale_7b_gate"] = gate
    return c


GATE = {
    "scale_3b_completed": "docs/scale3b_done.md",
    "author_approval_ref": AUTH,
    "gpu_admin_approval_ref": ADMIN,
}


def _pre(cfg, root):
    return e3.preflight(
        cfg,
        MODELS,
        model_sets=["scale_7b"],
        families=FAMILIES,
        stages=STAGES,
        root=root,
    )


def test_7b_commands_only_when_runs_and_decision_log_rows_confirm_the_three_conditions(tmp_path):
    root = _project(tmp_path)
    res = _pre(_cfg(GATE), root)
    assert len(res["commands"]) == 8
    ev = res["scale_7b_gate_evidence"]
    assert len(ev["completed_3b_runs"]) == 8
    assert ev["approval_rows"] == {
        "author_approval_ref": "auth0001",
        "gpu_admin_approval_ref": "admin0001",
    }


def test_self_declared_strings_do_not_open_the_7b_gate(tmp_path):
    root = _project(tmp_path, rows=False)
    with pytest.raises(e3.PreflightError, match="scale_7b_gate_incomplete"):
        _pre(_cfg(GATE), root)  # 参照は書いてあるが、決定ログに行がない
    root2 = _project(tmp_path / "b")
    with pytest.raises(e3.PreflightError, match="形式が不正"):
        _pre(_cfg({**GATE, "author_approval_ref": "a", "gpu_admin_approval_ref": "g"}), root2)


@pytest.mark.parametrize(
    "kw",
    [
        {"skip": "qwen/base/v1"},
        {"dry_run_for": "llama/instruct/behavioral"},
        {"wrong_revision_for": "qwen/instruct/behavioral"},
    ],
)
def test_incomplete_dry_run_or_wrong_revision_3b_runs_do_not_count(tmp_path, kw):
    root = _project(tmp_path, **kw)
    with pytest.raises(e3.PreflightError, match="scale_3b_runs_not_confirmed"):
        _pre(_cfg(GATE), root)


def test_missing_docs_record_or_one_missing_approval_row_blocks_7b(tmp_path):
    root = _project(tmp_path)
    (root / "docs" / "scale3b_done.md").unlink()
    with pytest.raises(e3.PreflightError, match="docs の完了記録"):
        _pre(_cfg(GATE), root)
    root2 = _project(tmp_path / "c")
    (root2 / "docs" / "decision_log.md").write_text(
        "| x | FUTURE_E3_7B_AUTHOR_APPROVAL auth0001 |\n"
    )
    with pytest.raises(e3.PreflightError, match="gpu_admin_approval_ref"):
        _pre(_cfg(GATE), root2)


def test_committed_config_still_blocks_7b():
    with pytest.raises(e3.PreflightError):
        e3.preflight(
            E3,
            MODELS,
            model_sets=["scale_7b"],
            families=FAMILIES,
            stages=STAGES,
        )
