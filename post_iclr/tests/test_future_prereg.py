"""future_prereg・future_runs（E1・E2 専用の事前登録・独立性・run 管理）のテスト。

CPU のみ・合成データ。EmoBank の実データは使わない（U13）。
`u0_*` が存在する場合の比較は読み取りのみ。
"""

import ast
import hashlib
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from affective_empathy_eval import future_prereg as fp  # noqa: E402
from affective_empathy_eval import future_runs as fr  # noqa: E402


def rec(pid, text):
    return {"pair_id": pid, "text": text}


EXISTING = [
    rec("P1", "alpha beta gamma delta epsilon zeta eta theta"),
    rec("P2", "one two three four five six seven eight nine"),
]
PINS_OK = {"files": {}}  # 固定する上流ファイルなし（検査は通る）
PROV = {
    "creator": "author",
    "created_on": "2026-11-18",
    "method": "hand-written",
    "derived_from_existing": False,
    "text_sha256": "abc",
}


# ---------------------------------------------------------------- 独立性
def test_pair_id_overlap_between_calibration_and_evaluation_fails():
    cal = [rec("N1", "red green blue yellow orange purple pink brown")]
    ev = [rec("N1", "completely other words here for the second set today")]
    r = fp.check_independence(cal, ev, EXISTING, provenance=PROV)
    assert r["separated"] is False and r["independent"] is False


def test_disjoint_new_sets_are_independent():
    cal = [rec("N1", "red green blue yellow orange purple pink brown")]
    ev = [rec("N2", "completely other words here for the second set today")]
    r = fp.check_independence(cal, ev, EXISTING, provenance=PROV)
    assert r["independent"] is True


def test_overlap_with_existing_pairs_is_rejected_on_both_sides():
    cal = [rec("N1", "alpha beta gamma delta epsilon zeta eta theta")]  # 既存と完全一致
    ev = [rec("N2", "one two three four five six seven eight nine")]  # 既存と完全一致
    r = fp.check_independence(cal, ev, EXISTING, provenance=PROV)
    assert r["at_least_one_side_independent_of_existing"] is False
    assert r["independent"] is False


def test_one_side_new_is_enough_for_condition_3():
    cal = [rec("N1", "alpha beta gamma delta epsilon zeta eta theta")]  # 既存と一致
    ev = [rec("N2", "totally fresh words never seen anywhere in the corpus ok")]
    r = fp.check_independence(cal, ev, EXISTING, provenance=PROV)
    assert r["at_least_one_side_independent_of_existing"] is True


def test_near_duplicate_is_detected():
    near = "alpha beta gamma delta epsilon zeta eta theta iota"  # 5 語シングルがほぼ共通
    o = fp.text_overlap([near], [EXISTING[0]["text"]], shingle_n=5, jaccard_ge=0.5)
    assert o["near_duplicate"] == 1 and o["exact"] == 0


def test_provenance_required_and_derived_flag_rejected():
    assert fp.provenance_missing(None)
    assert fp.provenance_missing({**PROV, "derived_from_existing": True})
    assert fp.provenance_missing(PROV) == []


# ---------------------------------------------------------------- 予約語
def test_reserved_words_are_refused_but_descriptions_pass():
    for w in ("GO", "NO_GO", "established", "not_established"):
        with pytest.raises(fp.PreregError):
            fp.assert_no_reserved({"label": w})
    fp.assert_no_reserved({"label": "sufficiency_slope_met", "note": "GO は計画書の概念"})


def test_reserved_constants_match_u0_records_when_present():
    p = ROOT / "scripts" / "rebuttal" / "u0_records.py"
    if not p.exists():
        pytest.skip("u0_records.py が存在しない（読み取り専用の比較のみ）")
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", "") == "RESERVED_VERDICTS" for t in node.targets
        ):
            assert tuple(ast.literal_eval(node.value)) == fp.RESERVED_VERDICTS
            return
    pytest.skip("RESERVED_VERDICTS が見つからない")


# ---------------------------------------------------------------- 設定ハッシュ・事前登録・確定
def test_spec_hash_changes_with_spec():
    assert fp.spec_hash({"a": 1, "b": [1, 2]}) == fp.spec_hash({"b": [1, 2], "a": 1})
    assert fp.spec_hash({"a": 1}) != fp.spec_hash({"a": 2})


def test_production_is_refused_without_prereg_row(tmp_path):
    log = tmp_path / "decision_log.md"
    log.write_text("| 2026 | x | y |\n", encoding="utf-8")
    h = fp.spec_hash({"a": 1})
    with pytest.raises(fp.PreregError):
        fp.require_prereg_row(log, "e1", h)
    log.write_text(f"| 2026 | {fp.PREREG_MARKER} e1 {h} |\n", encoding="utf-8")
    fp.require_prereg_row(log, "e1", h)


def test_gpu_run_is_refused_until_stimuli_are_frozen(tmp_path):
    ids = tmp_path / "ids.csv"
    ids.write_text("role,pair_id\ncalibration,N1\n", encoding="utf-8")
    log = tmp_path / "decision_log.md"
    log.write_text("none\n", encoding="utf-8")
    with pytest.raises(fp.PreregError):
        fp.require_stimuli_frozen(ids, log)
    with pytest.raises(fp.PreregError):
        fp.require_stimuli_frozen(tmp_path / "missing.csv", log)
    digest = hashlib.sha256(ids.read_bytes()).hexdigest()
    log.write_text(f"| {fp.FROZEN_MARKER} {digest} |\n", encoding="utf-8")
    assert fp.require_stimuli_frozen(ids, log) == digest


def test_emobank_real_data_is_refused_until_license_confirmed():
    for name in fp.EMOBANK_FILENAMES:
        with pytest.raises(fp.PreregError):
            fp.assert_source_allowed(f"v1/data/processed/{name}", {})
    fp.assert_source_allowed("v1/data/processed/stimuli_vad_3way.csv", {"license_confirmed": True})
    fp.assert_source_allowed("synthetic/pool.csv", {})


# ---------------------------------------------------------------- run 管理（U10）
def new_run(tmp_path, run_id="e1_test_001", kind="cpu_test", **kw):
    return fr.FutureRun(tmp_path / "out", "e1_x", run_id, experiment_id="e1", run_kind=kind, **kw)


def test_existing_output_dir_is_refused(tmp_path):
    new_run(tmp_path)
    with pytest.raises(fr.RunExistsError):
        new_run(tmp_path)


def test_atomic_allocation_only_one_of_concurrent_wins(tmp_path):
    results = []

    def go():
        try:
            new_run(tmp_path, "e1_race_001")
            results.append("ok")
        except fr.RunExistsError:
            results.append("exists")

    ts = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert results.count("ok") == 1


def test_files_are_never_overwritten_and_never_escape(tmp_path):
    run = new_run(tmp_path)
    run.write_text("a.txt", "x")
    with pytest.raises(fr.RunWriteError):
        run.write_text("a.txt", "y")
    for bad in ("../escape.txt", "/etc/passwd"):
        with pytest.raises(fr.RunWriteError):
            run.write_text(bad, "z")
    assert (run.out_dir / "a.txt").read_text() == "x"


def test_managed_files_cannot_be_written_directly(tmp_path):
    run = new_run(tmp_path)
    for name in fr.MANAGED_FILES:
        with pytest.raises(fr.RunWriteError):
            run.write_text(name, "{}")


def test_input_files_cannot_be_written(tmp_path):
    inp = tmp_path / "out" / "e1_x" / "e1_in_001" / "in.csv"
    inp.parent.mkdir(parents=True)
    inp.write_text("x")
    run = fr.FutureRun(
        tmp_path / "out", "e1_x", "e1_in_002", experiment_id="e1", run_kind="cpu_test", inputs=[inp]
    )
    assert run.inputs == [inp.resolve()]


def test_run_id_pattern_and_experiment_prefix(tmp_path):
    for bad in ("g6_x_001", "e1_x", "E1_x_001", "e2_x_001"):
        with pytest.raises(fr.RunWriteError):
            new_run(tmp_path, bad)
    with pytest.raises(fr.RunWriteError):
        fr.FutureRun(tmp_path / "o", "e1_x", "e1_a_001", experiment_id="g6", run_kind="cpu_test")


def test_gpu_run_requires_approval_and_slurm_job(tmp_path):
    run = new_run(tmp_path, "e1_gpu_001", kind="production")
    with pytest.raises(fr.RunStateError):
        run.start(spec_hash="h", upstream_api=PINS_OK)
    with pytest.raises(fr.RunStateError):
        run.start(spec_hash="h", approval_ref="decision_log:abc123", upstream_api=PINS_OK)
    run.start(
        spec_hash="h",
        approval_ref="decision_log:abc123",
        slurm_job_id="123",
        upstream_api=PINS_OK,
    )
    assert fr.run_state(run.out_dir) == "started"


def test_manifest_once_and_state_derivation(tmp_path):
    run = new_run(tmp_path)
    assert fr.run_state(run.out_dir) == "allocated"
    with pytest.raises(fr.RunStateError):
        run.finish("completed")  # 開始記録なし
    run.start(spec_hash="h", upstream_api=PINS_OK)
    with pytest.raises(fr.RunStateError):
        run.start(spec_hash="h", upstream_api=PINS_OK)
    run.finish("completed")
    assert fr.run_state(run.out_dir) == "final" and fr.is_usable_result(run.out_dir)
    with pytest.raises(fr.RunStateError):
        run.finish("completed")


def test_extra_cannot_override_managed_fields_and_status_enum(tmp_path):
    run = new_run(tmp_path)
    run.start(spec_hash="h", upstream_api=PINS_OK)
    with pytest.raises(fr.RunStateError):
        run.finish("completed", extra={"status": "x"})
    with pytest.raises(fr.RunStateError):
        run.finish("weird")


def test_protection_check_turns_changed_artifacts_into_failed(tmp_path):
    prot = tmp_path / "protected"
    prot.mkdir()
    f = prot / "old_result.txt"
    f.write_text("original")
    run = new_run(tmp_path)
    run.start(spec_hash="h", protect_roots=[prot], upstream_api=PINS_OK)
    f.write_text("tampered")
    run.finish("completed")
    import json

    m = json.loads((run.out_dir / "manifest.json").read_text())
    assert m["status"] == "failed" and m["protection_check"]["changed"] == [str(f)]
    assert not fr.is_usable_result(run.out_dir)


def test_future_modules_do_not_import_u0_modules():
    for mod in ("future_prereg.py", "future_runs.py", "state_space.py"):
        tree = ast.parse(
            (ROOT / "src" / "affective_empathy_eval" / mod).read_text(encoding="utf-8")
        )
        names = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module:
                names.add(n.module)
        assert not any(x.startswith("u0_") or ".u0_" in x for x in names), (mod, names)


def test_measure_does_not_present_a_cpu_run_as_a_gpu_measurement():
    with fr.Measure() as m:
        pass
    d = m.as_dict()
    assert d["elapsed_sec"] is not None
    if d["gpu_peak_memory_gb"] is None:
        assert d["basis"] == "no_gpu_not_a_measurement"
