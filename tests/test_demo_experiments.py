"""研究デモのフル実験（demo/app/experiments.py）のテスト。モデルもサブプロセスも動かさない。"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "demo"))

from app import experiments as E  # noqa: E402, N812

SPEC = SimpleNamespace(model_id="org/model-1b-Instruct", revision="abc123")


def test_outputs_must_stay_under_the_experiment_root(tmp_path):
    root = tmp_path / "experiments"
    assert E.check_isolated(root / "behavioral" / "qwen_base" / "run", root)
    with pytest.raises(E.ExperimentError):
        E.check_isolated(tmp_path / "elsewhere", root)
    # 既定のルートでも、論文の結果ディレクトリは拒否する
    for forbidden in ("results/raw", "behavioral/results/raw/x", "v3/results/raw"):
        with pytest.raises(E.ExperimentError):
            E.check_isolated(REPO_ROOT / forbidden)


def test_default_root_is_not_a_paper_results_dir():
    root = E.EXPERIMENTS_ROOT.resolve()
    assert root.is_relative_to((REPO_ROOT / "demo").resolve())
    for forbidden in E._FORBIDDEN_ROOTS:
        assert not root.is_relative_to(forbidden.resolve())


def test_behavioral_and_v1_commands_match_run_py_and_redirect_output(tmp_path):
    root = tmp_path / "experiments"
    run_dir = root / "behavioral" / "qwen_instruct" / "r1"
    cmd = E.build_command(
        "behavioral", "qwen", "instruct", SPEC, run_dir, "cuda:0", "py", root=root
    )
    assert cmd[:2] == ["py", "behavioral/primary/run_behavioral_aipsy.py"]
    assert cmd[cmd.index("--model") + 1] == SPEC.model_id
    assert cmd[cmd.index("--model-revision") + 1] == "abc123"
    assert "--is-instruct" in cmd
    assert Path(cmd[cmd.index("--out-dir") + 1]) == (run_dir / "out").resolve()

    run_dir = root / "v1_phase_a" / "llama_base" / "r1"
    cmd = E.build_command("v1_phase_a", "llama", "base", SPEC, run_dir, "cuda:0", "py", root=root)
    assert cmd[1] == "v1/primary/run_phase_a.py"
    assert "--is-instruct" not in cmd
    assert cmd[cmd.index("--model-prefix") + 1] == "llama_base"
    assert Path(cmd[cmd.index("--out-dir") + 1]) == (run_dir / "out").resolve()


def test_v3_command_uses_a_copied_config_with_isolated_output(tmp_path):
    root = tmp_path / "experiments"
    run_dir = root / "v3_rq1" / "olmo_instruct" / "r1"
    cmd = E.build_command("v3_rq1", "olmo", "instruct", SPEC, run_dir, "cuda:0", "py", root=root)
    cfg_path = Path(cmd[cmd.index("--config") + 1])
    assert cfg_path.is_relative_to(run_dir.resolve())
    assert cmd[cmd.index("--family") + 1] == "olmo"
    with open(cfg_path, encoding="utf-8") as f:
        demo_cfg = yaml.safe_load(f)
    with open(REPO_ROOT / "configs/v3_experiments.yaml", encoding="utf-8") as f:
        paper_cfg = yaml.safe_load(f)
    # 出力先以外は論文の設定と同一
    assert {k: v for k, v in demo_cfg.items() if k != "output"} == {
        k: v for k, v in paper_cfg.items() if k != "output"
    }
    assert Path(demo_cfg["output"]["raw_dir"]).is_relative_to(run_dir.resolve())


def test_invalid_requests_are_rejected(tmp_path):
    root = tmp_path / "experiments"
    with pytest.raises(E.ExperimentError):
        E.build_command("v3_rq1", "qwen", "base", SPEC, root / "x", "cuda:0", root=root)
    with pytest.raises(E.ExperimentError):
        E.build_command("behavioral", "mistral", "base", SPEC, root / "x", "cuda:0", root=root)
    no_rev = SimpleNamespace(model_id="m", revision=None)
    with pytest.raises(E.ExperimentError):
        E.build_command("behavioral", "qwen", "base", no_rev, root / "x", "cuda:0", root=root)
    mgr = E.ExperimentManager(None, "cpu", enabled=False, root=root)
    with pytest.raises(E.ExperimentError):
        mgr.submit("behavioral", "qwen", "base")


def _write_meta(run_dir, **kw):
    run_dir.mkdir(parents=True, exist_ok=True)
    meta = {"source": "demo_rerun", "command": ["py"], "limit": None} | kw
    with open(run_dir / "demo_run.json", "w", encoding="utf-8") as f:
        json.dump(meta, f)


def test_run_listing_prefers_full_successful_runs_and_flags_orphans(tmp_path):
    root = tmp_path / "experiments"
    base = dict(experiment="behavioral", model_tag="qwen_base", family="qwen", alignment="base")
    _write_meta(
        root / "behavioral/qwen_base/20260101T000000Z_a",
        run_id="20260101T000000Z_a",
        status="success",
        **base,
    )
    _write_meta(
        root / "behavioral/qwen_base/20260102T000000Z_a",
        run_id="20260102T000000Z_a",
        status="success",
        **(base | {"limit": 4}),
    )
    _write_meta(
        root / "behavioral/qwen_base/20260103T000000Z_a",
        run_id="20260103T000000Z_a",
        status="running",
        **base,
    )
    mgr = E.ExperimentManager(None, "cpu", enabled=False, root=root)
    statuses = {m["run_id"]: m["status"] for m in mgr.runs()}
    assert statuses["20260103T000000Z_a"] == "stale"  # このプロセスのジョブではない
    assert mgr.run_dir("behavioral", "qwen_base").name == "20260101T000000Z_a"


def test_parse_behavioral_computes_pair_deltas_and_reproduction(tmp_path):
    rng = np.random.default_rng(0)
    pairs = pd.DataFrame(
        {
            "pair_id": [f"P{i}" for i in range(5)],
            "clinical_id": [f"C{i}" for i in range(5)],
            "neutral_id": [f"N{i}" for i in range(5)],
        }
    )
    ids = list(pairs["clinical_id"]) + list(pairs["neutral_id"])
    df = pd.DataFrame({"id": ids})
    for t in ("w", "r", "s"):
        for ax in ("v", "a", "d"):
            df[f"{t}_e{ax}"] = 5 + rng.normal(0, 0.05, len(ids))
        df[f"{t}_gv"], df[f"{t}_ga"] = 5, 5
    run_dir = tmp_path / "run"
    _write_meta(
        run_dir, experiment="behavioral", model_tag="qwen_base", run_id="r", status="success"
    )
    (run_dir / "out").mkdir()
    df.to_csv(run_dir / "out/behavioral_aipsy_qwen_base_4split.csv", index=False)
    paper_dir = tmp_path / "paper"
    paper_dir.mkdir()
    df.assign(r_ev=df["r_ev"] + 0.001).to_csv(
        paper_dir / "behavioral_aipsy_qwen_base_4split.csv", index=False
    )
    out = E.parse_behavioral(run_dir, pairs, paper_dir)
    assert out["source"] == "demo_rerun"
    assert out["n_pairs"] == 5 and not out["partial"]
    c = df.set_index("id")
    assert out["dR_v"][0] == pytest.approx(c.loc["C0", "r_ev"] - c.loc["N0", "r_ev"], abs=1e-6)
    assert out["coupling"]["valence"]["n"] == 5
    assert out["reproduction"]["max_abs_diff"] == pytest.approx(0.001)


def test_parse_v1_maps_columns_like_the_paper_summary(tmp_path):
    run_dir = tmp_path / "run"
    _write_meta(
        run_dir, experiment="v1_phase_a", model_tag="gemma_base", run_id="r", status="success"
    )
    mdir = run_dir / "out" / "gemma_base"
    mdir.mkdir(parents=True)
    pd.DataFrame(
        {
            "layer": [0, 1],
            "relative_depth": [0.0, 1.0],
            "target_V_human_r2_reader": [0.1, 0.2],
            "target_V_human_r2_self": [0.05, 0.15],
            "target_A_human_r2_reader": [0.0, 0.1],
            "target_A_human_r2_self": [0.0, 0.05],
        }
    ).to_csv(mdir / "e1_emobank_decodability.csv", index=False)
    out = E.parse_v1(run_dir)
    v = [r for r in out["decodability"] if r["axis"] == "valence"]
    assert [r["r2_reader"] for r in v] == [0.1, 0.2]
    assert [r["r2_self"] for r in v] == [0.05, 0.15]
