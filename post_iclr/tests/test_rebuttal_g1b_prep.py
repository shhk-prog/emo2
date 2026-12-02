"""G1-b の GPU 本番前の準備（環境記録・コードの SHA-256・構造チェック・計算が変わらないこと）。

モデル重み・GPU は使わない。
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

import g1_common as gc  # noqa: E402
import g1_rescore_v3_gate as g1b  # noqa: E402

from affective_empathy_eval.data import load_v3_matched_pair_table  # noqa: E402
from affective_empathy_eval.prompts import TOPIC_OPTIONS  # noqa: E402

G1_CONFIG = ROOT / "configs" / "rebuttal_g1_scoring.yaml"
V3_CONFIG = ROOT / "configs" / "v3_experiments.yaml"
CFG = yaml.safe_load(G1_CONFIG.read_text(encoding="utf-8"))
V3 = yaml.safe_load(V3_CONFIG.read_text(encoding="utf-8"))
EXPECTED = CFG["v3_gate"]["expected_records"]


# ---------------------------------------------------------------------------
# 1. raw_recorder を渡さなければ従来の計算と同じ（コミット済みの版との AST 比較）
# ---------------------------------------------------------------------------
class _StripRecorder(ast.NodeTransformer):
    """raw_recorder に関わる追加だけを取り除く。残りの AST が HEAD と同一なら計算は変わっていない。

    取り除く対象: raw_recorder 引数・キーワード引数、`raw_recorder` を調べる if ブロック、
    `_rec` 関数、各 docstring、control_k 用の enumerate、記録用の import（collections.abc,
    functools）。
    """

    def visit_Call(self, n):
        self.generic_visit(n)
        n.keywords = [k for k in n.keywords if k.arg != "raw_recorder"]
        return n

    def visit_If(self, n):
        self.generic_visit(n)
        t = n.test
        if isinstance(t, ast.Compare) and isinstance(t.left, ast.Name):
            if t.left.id == "raw_recorder":
                return None
        return n

    def visit_FunctionDef(self, n):
        if n.name == "_rec":
            return None
        self.generic_visit(n)
        pos = n.args.args
        off = len(pos) - len(n.args.defaults)
        keep = [
            (a, n.args.defaults[i - off] if i >= off else None)
            for i, a in enumerate(pos)
            if a.arg != "raw_recorder"
        ]
        n.args.args = [a for a, _ in keep]
        n.args.defaults = [d for _, d in keep if d is not None]
        first = n.body[0] if n.body else None
        if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant):
            if isinstance(first.value.value, str):
                n.body = n.body[1:]
        return n

    def visit_ImportFrom(self, n):
        return None if n.module == "collections.abc" else n

    def visit_Import(self, n):
        return None if any(a.name == "functools" for a in n.names) else n

    def visit_For(self, n):
        self.generic_visit(n)
        it = n.iter
        is_enum = isinstance(it, ast.Call) and isinstance(it.func, ast.Name)
        if is_enum and it.func.id == "enumerate":
            if isinstance(n.target, ast.Tuple) and len(n.target.elts) == 2:
                n.target, n.iter = n.target.elts[1], it.args[0]
        return n


def _normalized_ast(src: str) -> str:
    return ast.dump(_StripRecorder().visit(ast.parse(src)))


def _git_head_text(rel: str) -> str | None:
    try:
        return subprocess.run(
            ["git", "show", f"HEAD:{rel}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        ).stdout
    except Exception:  # noqa: BLE001
        return None


PRIMARY_FILES = [
    "src/affective_empathy_eval/likelihood.py",
    "v3/primary/run_rq1_state_induction.py",
    "behavioral/primary/run_behavioral_aipsy.py",
]


@pytest.mark.parametrize("rel", PRIMARY_FILES)
def test_worktree_equals_head_except_raw_recorder_additions(rel):
    """未コミット差分が raw_recorder の追加だけであること（スコア計算・介入・閾値は同一）。

    コミット済みの版（HEAD）と、raw_recorder に関わる追加を取り除いた作業ツリーの AST を比べる。
    コミット後は HEAD = 作業ツリーなので自明に成り立つ（回帰検出としては弱くなる）。
    """
    head = _git_head_text(rel)
    if head is None:
        pytest.skip("git の HEAD から取得できない")
    assert _normalized_ast(head) == _normalized_ast((ROOT / rel).read_text(encoding="utf-8"))


def test_strip_normalizer_detects_a_real_calculation_change():
    """正規化が甘すぎて何でも通すことがないかの確認（計算の変更は検出される）。"""
    head = _git_head_text("v3/primary/run_rq1_state_induction.py")
    if head is None:
        pytest.skip("git の HEAD から取得できない")
    changed = head.replace("0.5 *", "0.6 *", 1) if "0.5 *" in head else head + "\nX = 1\n"
    assert _normalized_ast(changed) != _normalized_ast(head)


# ---------------------------------------------------------------------------
# 2. 構造チェック（VA 2182・Topic 174）
# ---------------------------------------------------------------------------
def _real_split_counts():
    df = load_v3_matched_pair_table(str(ROOT / V3["dataset"]["path"]))
    train, test = g1b.split_pairs_like_rq1(df, V3["dataset"]["train_ratio"], V3["seed"])
    return len(train), len(test)


def test_config_expected_records_match_the_real_split_and_formula():
    n_train, n_test = _real_split_counts()
    iv = V3["interventions"]
    f = gc.expected_v3_gate_structure(
        n_train, n_test, len(iv["alpha_grid"]), iv["num_random_controls"], len(TOPIC_OPTIONS) - 1
    )
    assert (n_train, n_test) == (EXPECTED["train_rows"], EXPECTED["test_rows"])
    assert f == {"VA_81": EXPECTED["VA_81"], "TOPIC": EXPECTED["TOPIC"]}
    assert (EXPECTED["VA_81"], EXPECTED["TOPIC"]) == (2182, 174)


def _synthetic_tags(drop_topic=0, dup=False):
    n_train, n_test = _real_split_counts()
    alpha = V3["interventions"]["alpha_grid"]
    k = V3["interventions"]["num_random_controls"]
    rows = []

    def add(phase, cond, rid, space="VA_81", axis="", a=np.nan, ck=-1):
        rows.append(
            {
                "phase": phase,
                "condition": cond,
                "row_id": rid,
                "axis": axis,
                "alpha": a,
                "control_k": ck,
                "candidate_space": space,
            }
        )

    for i in range(n_train):
        add("train", "train_self", f"t{i}")
        add("train", "train_reader", f"t{i}")
    for i in range(n_test):
        r = f"x{i}"
        for c in ("clean_neu", "clean_aff", "ablate_subspace"):
            add("test", c, r)
        for ax in "va":
            for a in alpha:
                add("test", "inject_affect", r, axis=ax, a=a)
            for c in ("inject_random", "inject_orthogonal"):
                for j in range(k):
                    add("test", c, r, axis=ax, a=1.0, ck=j)
        add("test", "topic_clean", r, "TOPIC")
        for ax in "va":
            add("test", "topic_inject_affect", r, "TOPIC", axis=ax, a=1.0)
    tags = pd.DataFrame(rows)
    if drop_topic:
        idx = tags.index[tags["candidate_space"] == "TOPIC"][:drop_topic]
        tags = tags.drop(idx)
    if dup:
        tags = pd.concat([tags, tags.iloc[[0]]], ignore_index=True)
    return tags


def _checks(tags, va_rows=None, topic_rows=None, topic_cols=None):
    n_va = int((tags["candidate_space"] == "VA_81").sum())
    n_tp = int((tags["candidate_space"] == "TOPIC").sum())
    return gc.v3_gate_structure_checks(
        tags,
        (n_va if va_rows is None else va_rows, 81),
        (n_tp if topic_rows is None else topic_rows, topic_cols or len(TOPIC_OPTIONS)),
        EXPECTED,
        n_alpha=len(V3["interventions"]["alpha_grid"]),
        n_controls=V3["interventions"]["num_random_controls"],
        n_topic_candidates=len(TOPIC_OPTIONS),
    )


def test_structure_check_passes_for_expected_2182_and_174():
    rows = _checks(_synthetic_tags())
    assert all(r["passed"] for r in rows), [r for r in rows if not r["passed"]]
    by = {r["check"]: r for r in rows}
    assert by["n_records_VA_81"]["value"] == 2182 and by["n_records_TOPIC"]["value"] == 174


def test_structure_check_fails_on_missing_duplicate_or_wrong_shape():
    bad = {r["check"] for r in _checks(_synthetic_tags(drop_topic=1)) if not r["passed"]}
    assert "n_records_TOPIC" in bad
    bad = {r["check"] for r in _checks(_synthetic_tags(dup=True)) if not r["passed"]}
    assert "no_duplicate_condition_records" in bad and "n_records_VA_81" in bad
    bad = {r["check"] for r in _checks(_synthetic_tags(), topic_cols=6) if not r["passed"]}
    assert bad == {"raw_topic_shape"}
    bad = {r["check"] for r in _checks(_synthetic_tags(), va_rows=2000) if not r["passed"]}
    assert bad == {"raw_va_shape"}


# ---------------------------------------------------------------------------
# 3. 実行環境・コードの記録
# ---------------------------------------------------------------------------
def test_environment_has_required_fields_on_cpu():
    env = gc.collect_g1b_environment("cpu")
    for k in ("host", "platform", "os_uname", "torch", "CUDA_VISIBLE_DEVICES", "slurm"):
        assert k in env
    assert env["os_uname"]["release"] and set(env["slurm"]) >= {"SLURM_JOB_ID", "SLURM_JOB_GPUS"}
    assert "nvidia_smi" not in env  # CPU では GPU を照会しない


def test_preflight_stops_on_cpu_and_on_cuda_init_failure_and_passes_a_healthy_gpu():
    cpu = gc.preflight_cuda_problems(gc.collect_g1b_environment("cpu"), "cpu")
    assert any("CUDA 上" in p for p in cpu)
    no_cuda = {"cuda_available": False, "torch": "x"}
    assert any("is_available" in p for p in gc.preflight_cuda_problems(no_cuda, "cuda:0"))
    err = {"torch_error": "RuntimeError: CUDA error", "cuda_available": False}
    assert any("torch" in p for p in gc.preflight_cuda_problems(err, "cuda:0"))
    no_bf16 = {"cuda_available": True, "torch_device_name": "x", "torch_bf16_supported": False}
    assert any("bfloat16" in p for p in gc.preflight_cuda_problems(no_bf16, "cuda:0"))
    smi_err = {
        "cuda_available": True,
        "torch_device_name": "NVIDIA H100",
        "torch_device_uuid": "GPU-abc",
        "torch_bf16_supported": True,
        "nvidia_smi": {"error": "failed"},
    }
    assert any("nvidia-smi" in p for p in gc.preflight_cuda_problems(smi_err, "cuda:0"))
    ok = {
        "cuda_available": True,
        "torch_device_name": "NVIDIA H100",
        "torch_bf16_supported": True,
        "nvidia_smi": {"name": "NVIDIA H100"},
    }
    assert gc.preflight_cuda_problems(ok, "cuda:0") == []


def test_code_hashes_cover_executed_files_and_match_file_contents():
    hashes = gc.collect_code_hashes(["scripts/rebuttal/g1_rescore_v3_gate.py"])
    for rel in (
        "scripts/rebuttal/g1_rescore_v3_gate.py",
        "scripts/rebuttal/g1_common.py",
        "src/affective_empathy_eval/likelihood.py",
    ):
        assert rel in hashes
        assert hashes[rel] == hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    assert all(len(v) == 64 for v in hashes.values())
    assert not any(k.startswith((".venv", "venv")) for k in hashes)
    assert not any(k.startswith("..") or k.startswith("/") for k in hashes)
    assert gc.code_bundle_sha256(hashes) == gc.code_bundle_sha256(dict(reversed(hashes.items())))
    changed = {**hashes, "scripts/rebuttal/g1_common.py": "0" * 64}
    assert gc.code_bundle_sha256(changed) != gc.code_bundle_sha256(hashes)


def test_capture_model_load_records_dtype_and_restores_from_pretrained(monkeypatch):
    from transformers import AutoModelForCausalLM as Auto

    class Cfg:
        _attn_implementation = "sdpa"

    class Tiny(torch.nn.Module):
        def __init__(self, dtype):
            super().__init__()
            self.lin = torch.nn.Linear(2, 2).to(dtype)
            self.config = Cfg()

    def fake(*a, **kw):
        return Tiny(kw["torch_dtype"])

    monkeypatch.setattr(Auto, "from_pretrained", fake)
    store: dict = {}
    with g1b.capture_model_load(store):
        m = Auto.from_pretrained("m", torch_dtype=torch.bfloat16, device_map="cuda:0")
    assert isinstance(m, Tiny)  # モデルはそのまま返る
    (rec,) = store["loads"]
    assert rec["actual_dtype"] == "torch.bfloat16" and rec["attn_implementation"] == "sdpa"
    assert rec["requested_device_map"] == "cuda:0" and rec["n_parameters"] == 6
    assert Auto.__dict__["from_pretrained"] is fake  # 元に戻る


def test_capture_model_load_leaves_class_untouched_when_not_patched():
    from transformers import AutoModelForCausalLM as Auto

    before = "from_pretrained" in Auto.__dict__
    with g1b.capture_model_load({}):
        assert "from_pretrained" in Auto.__dict__
    assert ("from_pretrained" in Auto.__dict__) == before


def test_primary_reproduction_reports_non_reproduction():
    cmp_df = pd.DataFrame(
        [
            {"quantity": "slope_v_ci", "abs_diff_point": 0.01},
            {"quantity": "gate:decision", "primary_point": "NO_GO", "rerun_point": "GO"},
        ]
    )
    prim = {"gate_decision": {"decision": "NO_GO"}}
    r = g1b.primary_reproduction({"decision": "GO"}, prim, cmp_df)
    assert r["status"] == "non_reproduction" and not r["reproduced"]
    r = g1b.primary_reproduction({"decision": "NO_GO"}, prim, cmp_df)
    assert r["status"] == "reproduced" and r["max_abs_diff_point"] == pytest.approx(0.01)


# ---------------------------------------------------------------------------
# 4. スクリプトとしての動作（dry-run は重みを読まない。本番は GPU 前確認で止まる）
# ---------------------------------------------------------------------------
def _script(tmp_path, *args):
    cfg = dict(CFG)
    cfg["output_root"] = str(tmp_path / "out")
    cfg_path = tmp_path / "g1.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/rebuttal/g1_rescore_v3_gate.py"),
         "--config", str(cfg_path), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )  # fmt: skip


def test_dry_run_records_environment_code_hashes_and_passes_structure_check(tmp_path):
    r = _script(tmp_path, "--dry-run", "--run-id", "p1")
    assert r.returncode == 0, r.stderr[-800:]
    run = tmp_path / "out" / "g1_scoring" / "p1"
    info = json.loads((run / "v3_gate/qwen/model_info.json").read_text("utf-8"))
    assert info["n_records_VA_81"] == 2182 and info["n_records_TOPIC"] == 174
    assert info["structure_check"] == {"passed": True, "failed": []}
    assert info["runtime_environment"]["host"] and info["runtime_environment"]["os_uname"]
    assert info["actual_dtype"].startswith("none")
    code = info["code_sha256"]
    assert "scripts/rebuttal/g1_rescore_v3_gate.py" in code
    assert info["code_bundle_sha256"] == gc.code_bundle_sha256(code)
    m = json.loads((run / "manifest.json").read_text("utf-8"))
    assert m["status"] == "completed"
    for rel, h in code.items():  # manifest の入力 SHA-256 にも入っている
        assert m["inputs_sha256"][rel] == h
    assert info["gate_criteria"] == V3["gate_criteria"]
    sc = pd.read_csv(run / "v3_gate/qwen/structure_check.csv")
    assert sc["passed"].all()


def test_production_run_requires_run_id(tmp_path):
    r = _script(tmp_path)
    assert r.returncode != 0 and "--run-id" in r.stderr


def test_production_run_without_cuda_stops_before_creating_a_run(tmp_path):
    r = _script(tmp_path, "--device", "cpu", "--run-id", "should_not_exist")
    assert r.returncode == 3, (r.returncode, r.stderr[-600:])
    assert "run を作らずに停止" in r.stderr
    assert not (tmp_path / "out").exists()  # run_id は消費されない
