"""Rebuttal G1（スコアリング再評価）の単体テスト。モデル重み・GPU は使わない。"""

import json
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

import numpy as np
import pytest
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))

from g1_common import (  # noqa: E402
    BehavioralRawCollector,
    behavioral_columns_from_probs,
    resolve_model_tag,
)

from affective_empathy_eval.likelihood import (  # noqa: E402
    compute_sequence_likelihoods_for_candidates,
)
from affective_empathy_eval.reanalysis import ReanalysisRun  # noqa: E402
from affective_empathy_eval.scoring_variants import (  # noqa: E402
    ScoreVariant,
    variant_probs,
    variants_from_config,
)

CFG = yaml.safe_load((ROOT / "configs" / "rebuttal_g1_scoring.yaml").read_text())


class _Model(torch.nn.Module):
    def __init__(self, vocab=50):
        super().__init__()
        self.vocab = vocab
        self.dummy = torch.nn.Parameter(torch.zeros(1))

    def forward(self, input_ids, attention_mask=None):
        b, s = input_ids.shape
        steps = torch.arange(s).view(1, s, 1).repeat(b, 1, self.vocab)
        vocab = torch.arange(self.vocab).view(1, 1, -1).repeat(b, s, 1)
        out = namedtuple("O", ["logits"])
        return out(
            logits=(steps * 0.1 + vocab * 0.05 + (input_ids.unsqueeze(-1) % 7) * 0.3).float()
        )


class _Tok:
    pad_token_id = 0
    eos_token_id = 1

    def encode(self, text, add_special_tokens=False):
        return [ord(c) % 40 + 2 for c in text]


CANDS = [{"json_str": '{"v": 1}'}, {"json_str": '{"v": 5}'}, {"json_str": '{"v": 90}'}]


def _run(raw_recorder=None):
    return compute_sequence_likelihoods_for_candidates(
        model=_Model(),
        tokenizer=_Tok(),
        prompt="prompt text for test",
        candidates=CANDS,
        device="cpu",
        batch_size=2,
        raw_recorder=raw_recorder,
    )


def test_raw_recorder_does_not_change_primary_outputs():
    ll0, p0 = _run()
    rec = []
    ll1, p1 = _run(rec.append)
    assert np.array_equal(ll0, ll1) and np.array_equal(p0, p1)
    assert len(rec) == 1
    r = rec[0]
    assert set(r) == {
        "sum_log_likelihood",
        "n_candidate_tokens",
        "n_scored_tokens",
        "mean_log_likelihood",
    }
    assert np.array_equal(r["mean_log_likelihood"], ll0)
    assert np.allclose(r["sum_log_likelihood"] / r["n_candidate_tokens"], ll0)


def test_mean_softmax_variant_reproduces_primary_probs():
    rec = []
    _, p = _run(rec.append)
    v = variant_probs(rec[0]["sum_log_likelihood"], rec[0]["n_candidate_tokens"], ScoreVariant("m"))
    assert np.allclose(v, p, atol=1e-12)


def test_sum_softmax_with_temperature_equal_m_matches_mean_when_equal_length():
    rng = np.random.default_rng(0)
    s = rng.normal(size=(4, 9))
    n = np.full_like(s, 17, dtype=int)
    a = variant_probs(s, n, ScoreVariant("a", base="mean", temperature=1.0))
    b = variant_probs(s, n, ScoreVariant("b", base="sum", temperature=17.0))
    assert np.allclose(a, b)
    assert np.allclose(a.sum(-1), 1.0)


def test_mode_is_onehot_first_on_ties():
    s = np.array([[1.0, 3.0, 3.0, 0.0]])
    p = variant_probs(s, np.ones_like(s, dtype=int), ScoreVariant("m", base="sum", mode=True))
    assert p.tolist() == [[0.0, 1.0, 0.0, 0.0]]


def test_invalid_variant_rejected():
    with pytest.raises(ValueError):
        ScoreVariant("x", base="foo")
    with pytest.raises(ValueError):
        ScoreVariant("x", temperature=0.0)


def test_config_variants_unique_and_primary_protocol():
    vs = variants_from_config(CFG["scoring"])
    names = [v.name for v in vs]
    assert len(names) == len(set(names))
    prim = [v for v in vs if v.role == "primary_reproduction"]
    assert len(prim) == 1 and prim[0].base == "mean" and prim[0].temperature == 1.0
    assert CFG["model_set"] == "primary_small"
    assert "v1" not in CFG  # E4 は今回の対象外
    dup = {"variants": [{"name": "a"}, {"name": "a"}]}
    with pytest.raises(ValueError):
        variants_from_config(dup)


def test_collector_detects_duplicate_and_missing():
    col = BehavioralRawCollector()
    raw = {
        "sum_log_likelihood": np.zeros(3),
        "n_candidate_tokens": np.ones(3, dtype=int),
        "n_scored_tokens": np.ones(3, dtype=int),
    }
    col("s1", "writer", raw)
    with pytest.raises(ValueError):
        col("s1", "writer", raw)
    with pytest.raises(KeyError):
        col.to_arrays(["s1"], 3)


def test_behavioral_columns_from_probs():
    trip = [(v, a, d) for v in range(1, 10) for a in range(1, 10) for d in range(1, 10)]
    p = np.zeros((2, 3, 729))
    idx = trip.index((5, 5, 5))
    p[:, :, idx] = 1.0
    cols = behavioral_columns_from_probs(p, trip)
    assert np.allclose(cols["w_ev"], 5) and np.allclose(cols["r_p555"], 1.0)
    assert (cols["s_gd"] == 5).all()
    with pytest.raises(ValueError):
        behavioral_columns_from_probs(p[:, :2], trip)


def test_resolve_model_tag_requires_valid_name():
    with pytest.raises(ValueError):
        resolve_model_tag("qwen", ROOT / "configs/models.yaml", "primary_small")
    with pytest.raises(ValueError):
        resolve_model_tag("qwen_foo", ROOT / "configs/models.yaml", "primary_small")
    for tag in CFG["behavioral"]["models"]:
        assert resolve_model_tag(tag, ROOT / "configs/models.yaml", "primary_small").revision


def test_reanalysis_run_refuses_overwrite(tmp_path):
    run = ReanalysisRun.start("x", "configs/rebuttal_g1_scoring.yaml", "h", tmp_path, run_id="r1")
    run.write_text("a.txt", "1")
    with pytest.raises(FileExistsError):
        run.write_text("a.txt", "2")
    with pytest.raises(FileExistsError):
        ReanalysisRun.start("x", "configs/rebuttal_g1_scoring.yaml", "h", tmp_path, run_id="r1")


@pytest.mark.parametrize(
    "script,sub",
    [("g1_rescore_behavioral.py", ["--model", "qwen_base"]), ("g1_rescore_v3_gate.py", [])],
)
def test_dry_run_writes_only_to_isolated_root(tmp_path, script, sub):
    cfg = dict(CFG)
    cfg["output_root"] = str(tmp_path / "out")
    cfg_path = tmp_path / "g1.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    r = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/rebuttal" / script),
            "--config",
            str(cfg_path),
            "--dry-run",
            "--run-id",
            "t1",
            *sub,
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert r.returncode == 0, r.stderr[-800:]
    m = json.loads(next((tmp_path / "out").rglob("manifest.json")).read_text())
    assert m["status"] == "completed"
    assert any("dry_run=true" in n for n in m["notes"])


# ---------------------------------------------------------------------------
# 刺激 ID の明示指定・環境差検証（モデル重み・GPU は使わない）
# ---------------------------------------------------------------------------
import hashlib  # noqa: E402

import pandas as pd  # noqa: E402
from g1_common import (  # noqa: E402
    collect_runtime_environment,
    parse_stimulus_ids,
    select_stimuli,
)
from g1_env_compare import compare_runs, parse_ids_file, summarize  # noqa: E402

STIM_CSV = ROOT / CFG["behavioral"]["stimuli"]
ENV_IDS = ROOT / "configs" / "rebuttal_g1_env_check_ids.txt"
ENV_IDS_SHA256 = "0526587fbbf13aa6b714992977c5c82a0f874fc49a71f20c5a40e4d502620ea4"


def test_parse_stimulus_ids_comma_file_and_comments(tmp_path):
    f = tmp_path / "ids.txt"
    f.write_text("# header\nb  # group\n\nc\n", encoding="utf-8")
    assert parse_stimulus_ids(" a , x ", f) == ["a", "x", "b", "c"]
    assert parse_stimulus_ids(None, f) == ["b", "c"]


def test_parse_stimulus_ids_rejects_duplicates_and_empty(tmp_path):
    with pytest.raises(ValueError, match="重複"):
        parse_stimulus_ids("a,b,a", None)
    f = tmp_path / "ids.txt"
    f.write_text("a\na\n")
    with pytest.raises(ValueError, match="重複"):
        parse_stimulus_ids(None, f)
    with pytest.raises(ValueError, match="空"):
        parse_stimulus_ids(" , ", None)


def test_select_stimuli_keeps_dataset_order_and_content():
    df = pd.read_csv(STIM_CSV)
    ids = [df["id"].iloc[200], df["id"].iloc[3], df["id"].iloc[100]]  # 指定順は元データ順ではない
    sub = select_stimuli(df, ids)
    assert sub["id"].tolist() == [df["id"].iloc[3], df["id"].iloc[100], df["id"].iloc[200]]
    assert sub.index.tolist() == [3, 100, 200]
    assert sub.equals(df.loc[[3, 100, 200]])  # 行の内容は変えない
    assert len(df) == 480  # 元の DataFrame も不変


def test_select_stimuli_rejects_missing_and_duplicated_dataset_ids():
    df = pd.read_csv(STIM_CSV)
    with pytest.raises(ValueError, match="存在しない"):
        select_stimuli(df, [df["id"].iloc[0], "no-such-id"])
    dup = pd.concat([df.head(3), df.head(1)], ignore_index=True)
    with pytest.raises(ValueError, match="重複"):
        select_stimuli(dup, [df["id"].iloc[0]])


def test_subset_csv_roundtrip_is_lossless_for_fixed_list(tmp_path):
    df = pd.read_csv(STIM_CSV)
    ids, _ = parse_ids_file(ENV_IDS)
    sub = select_stimuli(df, ids)
    p = tmp_path / "subset.csv"
    sub.to_csv(p, index=False)
    back = pd.read_csv(p)
    assert back.equals(sub.reset_index(drop=True))  # evaluate_aipsy_stimuli が読む内容と同一


def test_fixed_env_check_list_is_frozen():
    assert hashlib.sha256(ENV_IDS.read_bytes()).hexdigest() == ENV_IDS_SHA256
    ids, group = parse_ids_file(ENV_IDS)
    assert len(ids) == 40 and len(set(ids)) == 40
    assert set(ids) <= set(pd.read_csv(STIM_CSV)["id"])
    counts = pd.Series(group).value_counts().to_dict()
    assert counts == {
        "A_mode_flip": 22,
        "B_large_dE": 6,
        "C_stable_ctrl": 6,
        "D_unstable_len_ctrl": 6,
    }


def test_scoring_unchanged_by_subset_selection(tmp_path):
    """同じ刺激は、部分集合の CSV に入れても全体に入れても同じ値で採点される（偽モデル）。"""
    from behavioral.primary.run_behavioral_aipsy import build_candidates, evaluate_aipsy_stimuli

    df = pd.read_csv(STIM_CSV).head(3)
    cands, trip = build_candidates()
    paths = {}
    for name, rows in (("full", df), ("sub", df.iloc[[1]])):
        paths[name] = tmp_path / f"{name}.csv"
        rows.to_csv(paths[name], index=False)

    def run(p):
        return evaluate_aipsy_stimuli(
            _Model(),
            _Tok(),
            "cpu",
            cands,
            trip,
            stimuli_path=str(p),
            is_instruct=False,
            limit=0,
            batch_size=81,
        )

    full, sub = run(paths["full"]), run(paths["sub"])
    sid = df["id"].iloc[1]
    a = full[full["id"] == sid].drop(columns=["id"]).reset_index(drop=True)
    b = sub[sub["id"] == sid].drop(columns=["id"]).reset_index(drop=True)
    assert a.equals(b)


def test_limit_and_stimulus_ids_are_mutually_exclusive():
    import g1_rescore_behavioral as g

    with pytest.raises(SystemExit):
        g.parse_args(["--model", "qwen_base", "--limit", "5", "--stimulus-ids", "a"])
    args = g.parse_args(["--model", "qwen_base", "--stimulus-ids", "a,b"])
    assert args.limit == 0 and args.stimulus_ids == "a,b"


def test_dry_run_with_stimulus_ids_is_isolated_and_recorded(tmp_path):
    df = pd.read_csv(STIM_CSV)
    ids = [df["id"].iloc[40], df["id"].iloc[2], df["id"].iloc[300]]
    cfg = dict(CFG)
    cfg["output_root"] = str(tmp_path / "out")
    cfg_path = tmp_path / "g1.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    before = sorted(p.name for p in (ROOT / "results" / "rebuttal" / "g1_scoring").iterdir())
    r = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/rebuttal/g1_rescore_behavioral.py"),
            "--config",
            str(cfg_path),
            "--model",
            "qwen_base",
            "--dry-run",
            "--run-id",
            "t_ids",
            "--stimulus-ids",
            ",".join(ids),
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert r.returncode == 0, r.stderr[-800:]
    out = tmp_path / "out" / "g1_scoring" / "t_ids"
    sub = pd.read_csv(out / "stimuli_subset.csv")
    assert sub["id"].tolist() == [df["id"].iloc[2], df["id"].iloc[40], df["id"].iloc[300]]
    info = json.loads((out / "behavioral/qwen_base/model_info.json").read_text())
    assert info["n_stimuli"] == 3
    assert info["dataset_hash"] == hashlib.sha256(STIM_CSV.read_bytes()).hexdigest()[:16]
    assert info["stimulus_subset"]["ids_in_dataset_order"] == sub["id"].tolist()
    assert set(np.load(out / "behavioral/qwen_base/raw_scores.npz")["stimulus_id"]) == set(
        sub["id"]
    )
    assert before == sorted(
        p.name for p in (ROOT / "results" / "rebuttal" / "g1_scoring").iterdir()
    )  # 既存の結果ディレクトリには何も増えない


def test_dry_run_rejects_missing_id(tmp_path):
    cfg = dict(CFG)
    cfg["output_root"] = str(tmp_path / "out")
    cfg_path = tmp_path / "g1.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    r = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/rebuttal/g1_rescore_behavioral.py"),
            "--config",
            str(cfg_path),
            "--model",
            "qwen_base",
            "--dry-run",
            "--run-id",
            "t_bad",
            "--stimulus-ids",
            "no-such-id",
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert r.returncode != 0 and "存在しない" in r.stderr
    m = json.loads(next((tmp_path / "out").rglob("manifest.json")).read_text())
    assert m["status"] == "failed"


def test_collect_runtime_environment_cpu_is_safe():
    env = collect_runtime_environment("cpu")
    assert env["host"] and "torch" in env and env["device_arg"] == "cpu"
    assert "nvidia_smi" not in env  # CPU では GPU 照会をしない


def _fake_frames(ids, bump=None):
    def frame(shift):
        d = {"id": ids}
        for k in "wrs":
            for x in "vad":
                d[f"{k}_e{x}"] = [5.0 + shift.get((i, k), 0.0) for i in ids]
                d[f"{k}_g{x}"] = [1] * len(ids)
        return pd.DataFrame(d)

    return frame({}), frame(bump or {})


def test_compare_runs_and_verdicts():
    ids = ["a", "b", "c"]
    group = {"a": "A_mode_flip", "b": "C_stable_ctrl", "c": "D_unstable_len_ctrl"}
    base, same = _fake_frames(ids)
    ll = {i: np.zeros((3, 729), dtype=np.float32) for i in ids}
    ll2 = {i: v.copy() for i, v in ll.items()}
    df = compare_runs(ids, group, base, base, ll, same, ll2)
    assert len(df) == 9 and summarize(df)["verdict"] == "O1"
    # 非 C 群の 1 組だけ summed LL が違う -> O2a
    ll2["a"][1, 5] += 0.125
    _, moved = _fake_frames(ids, {("a", "r"): 0.01})
    df2 = compare_runs(ids, group, base, base, ll, moved, ll2)
    s = summarize(df2)
    assert s["verdict"] == "O2a" and s["new_vs_g1"]["sumLL_not_bit_identical_pairs"] == 1
    assert s["new_vs_g1"]["by_group_E_changed"]["A_mode_flip"] == 1
    # C 群が動けば O2
    ll2["b"][0, 0] += 0.125
    assert summarize(compare_runs(ids, group, base, base, ll, moved, ll2))["verdict"] == "O2"
    with pytest.raises(ValueError):
        compare_runs(["zz"], {}, base, base, ll, same, ll2)
