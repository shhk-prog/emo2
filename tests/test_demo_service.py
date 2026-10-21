"""研究デモ（demo/）の API 層とデータ生成のテスト。モデルは読み込まない。"""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "demo"))

from app.service import DemoService, RequestError, cache_key  # noqa: E402

CFG_PATH = REPO_ROOT / "demo/configs/demo.yaml"


@pytest.fixture()
def cfg():
    with open(CFG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


class FakeEngine:
    """注入量に比例して E[V] が動くだけの偽エンジン（呼び出し回数も数える）。"""

    def __init__(self):
        self.calls = 0

    def _dist(self, ev):
        probs = np.full(81, 1 / 81)
        return {"probs": probs.tolist(), "ev": ev, "ea": 5.0, "top": {"json": "{}", "p": 1 / 81}}

    def measure(self, text, task, alignment, fmt, family="qwen", protocol="va81"):
        self.calls += 1
        out = {**self._dist(5.0), "task": task, "alignment": alignment, "format": fmt}
        return out | {"family": family, "protocol": protocol}

    def steer(self, text, direction, alpha, hidden_std, layer, family="qwen"):
        self.calls += 1
        return self._dist(5.0 + 0.01 * alpha * float(direction[0]))

    def hidden_state(self, text, layer, task="self", family="qwen"):
        return np.zeros(4)


def make_npz(tmp_path):
    path = tmp_path / "steer.npz"
    one = np.array([1.0, 0, 0, 0])
    np.savez(
        path,
        d_v=one,
        d_a=one,
        rand_v=-one,
        perp_v=0 * one,
        rand_a=-one,
        perp_a=0 * one,
        center=np.zeros(4),
        h_std=np.array([0.5, 0.5]),
    )
    return path


def steering(tmp_path, family="qwen"):
    return {family: (make_npz(tmp_path), {"layer": 1, "relative_depth": 0.5})}


def test_text_validation(cfg):
    svc = DemoService(cfg, FakeEngine())
    with pytest.raises(RequestError):
        svc.measure("   ")
    with pytest.raises(RequestError):
        svc.measure("x" * (cfg["max_text_chars"] + 1))
    with pytest.raises(RequestError):
        svc.measure("ok", alignment="base", fmt="chat")
    with pytest.raises(RequestError):
        svc.measure("ok", family="mistral")


def test_reader_and_self_are_separate_calls(cfg):
    eng = FakeEngine()
    svc = DemoService(cfg, eng)
    out = svc.measure("hello")
    assert out["tasks"] == ["reader", "self"]
    assert out["reader"]["task"] == "reader" and out["self"]["task"] == "self"
    assert eng.calls == 2
    svc.measure("hello")  # メモリ上のキャッシュ
    assert eng.calls == 2


def test_protocols_follow_the_paper_conditions(cfg):
    """論文で評価した (系統, alignment, format) だけを受け付け、課題はその系統のものだけ測る。"""
    eng = FakeEngine()
    svc = DemoService(cfg, eng)
    vad = svc.measure("hello", "instruct", "chat", "llama", "vad729")
    assert vad["tasks"] == ["writer", "reader", "self"]
    assert vad["self"]["family"] == "llama" and vad["self"]["protocol"] == "vad729"
    assert svc.measure("hello", "instruct", "chat", "gemma", "topic")["tasks"] == ["control_topic"]
    with pytest.raises(RequestError):  # Behavioral は matched-plain を評価していない
        svc.measure("hello", "instruct", "matched_plain", "qwen", "vad729")
    with pytest.raises(RequestError):  # 話題統制は Instruct chat のみ
        svc.measure("hello", "base", "plain", "qwen", "topic")
    with pytest.raises(RequestError):
        svc.measure("hello", protocol="free_generation")


def test_steering_is_per_family(cfg, tmp_path):
    svc = DemoService(cfg, FakeEngine(), steering(tmp_path, "llama"))
    assert svc.steer("hello", "v", 1.0, "llama")["family"] == "llama"
    with pytest.raises(RequestError):
        svc.steer("hello", "v", 1.0, "qwen")  # qwen の方向キャッシュは渡していない


def test_steer_alpha_bounds_and_protocol_flag(cfg, tmp_path):
    svc = DemoService(cfg, FakeEngine(), steering(tmp_path))
    lim = cfg["steering"]["demo_alpha_max"]
    with pytest.raises(RequestError):
        svc.steer("hello", "v", lim + 1)
    with pytest.raises(RequestError):
        svc.steer("hello", "x", 1)
    assert svc.steer("hello", "v", 1.0)["protocol"] is True
    out = svc.steer("hello", "v", 4.0)
    assert out["protocol"] is False
    assert out["steered"]["affect"]["ev"] == pytest.approx(5.04)
    assert out["steered"]["random"]["ev"] == pytest.approx(4.96)


def test_sweep_shift_is_relative_to_clean(cfg, tmp_path):
    svc = DemoService(cfg, FakeEngine(), steering(tmp_path))
    out = svc.sweep("hello", "v", "protocol")
    assert out["alphas"] == cfg["steering"]["protocol_alpha_grid"]
    zero = out["alphas"].index(0.0)
    for c in ("affect", "random", "orthogonal"):
        assert out["shift"][c][zero] == pytest.approx(0.0)


def test_cache_mode_serves_only_cached_inputs(cfg):
    key = cache_key(
        "measure", text="hello", alignment="instruct", format="chat", family="qwen", protocol="va81"
    )
    svc = DemoService(cfg, None, cache={key: {"cached": True}})
    assert svc.measure("hello") == {"cached": True}
    with pytest.raises(RequestError):
        svc.measure("not cached")
    with pytest.raises(RequestError):  # 同じ文でも別ファミリーはキャッシュに無い
        svc.measure("hello", family="llama")


def _cached_measure(text, family, top):
    r = {"top": {"valence": top[0], "arousal": top[1], "p": 0.1}, "ev": 5.1, "ea": 5.2}
    entry = {
        "text": text,
        "family": family,
        "alignment": "instruct",
        "format": "chat",
        "protocol": "va81",
        "tasks": ["reader", "self"],
        "reader": r,
        "self": r,
    }
    key = cache_key(
        "measure", text=text, alignment="instruct", format="chat", family=family, protocol="va81"
    )
    return key, entry


def test_gallery_lists_only_non_center_top_answers(cfg):
    cache = dict([_cached_measure("a", "qwen", (5, 5)), _cached_measure("b", "gemma", (9, 7))])
    items = DemoService(cfg, None, cache=cache).gallery()
    assert [(i["text"], i["family"]) for i in items] == [("b", "gemma")]
    assert items[0]["top"]["valence"] == 9


def test_replay_json_matches_paper_table():
    path = REPO_ROOT / "demo/data/replay.json"
    if not path.exists():
        pytest.skip("demo/data/replay.json 未生成（demo/scripts/build_replay_data.py）")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert len(data["pairs"]) == 192
    checks = data["behavioral"]["consistency_checks"]
    assert len(checks) == 16
    assert max(c["abs_diff"] for c in checks) < 1e-9
    for m in data["behavioral"]["models"].values():
        assert len(m["dR_v"]) == 192
