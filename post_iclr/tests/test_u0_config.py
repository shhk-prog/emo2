"""U0 u0_config(4 セクション、pending の検査、spec ハッシュ)のテスト。CPU のみ。"""

import copy

import pytest
import u0_config as cfgmod
import u0_fixtures as fx  # noqa: F401
import yaml

BASE = {
    "experiment_id": "g2",
    "spec": {"layer": 14, "stats": {"b": 1000}},
    "experiment": {"k": 5},
    "upstream": {"s2_tolerance": None, "gn2": "pending", "zero_ok": 0.0, "empty_ok": []},
    "runtime": {"device": None},
    "required": {
        "dry_run": ["runtime.device"],
        "production": ["runtime.device", "upstream.s2_tolerance", "upstream.gn2"],
    },
}


def test_is_pending_semantics():
    assert cfgmod.is_pending(None)
    assert cfgmod.is_pending("pending") and cfgmod.is_pending(" PENDING ")
    for v in (0, 0.0, False, [], "", "x", {}):
        assert not cfgmod.is_pending(v)


def test_load_config_validates_and_hashes(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(BASE))
    cfg, sha = cfgmod.load_config(p)
    assert cfg["spec"]["layer"] == 14 and len(sha) == 64
    bad = dict(BASE)
    bad.pop("spec")
    p2 = tmp_path / "bad.yaml"
    p2.write_text(yaml.safe_dump(bad))
    with pytest.raises(cfgmod.ConfigError, match="セクション"):
        cfgmod.load_config(p2)
    p3 = tmp_path / "bad2.yaml"
    d = copy.deepcopy(BASE)
    d["required"]["production"] = ["nodot"]
    p3.write_text(yaml.safe_dump(d))
    with pytest.raises(cfgmod.ConfigError, match="ドット"):
        cfgmod.load_config(p3)
    p4 = tmp_path / "bad3.yaml"
    p4.write_text("- a\n- b\n")
    with pytest.raises(cfgmod.ConfigError):
        cfgmod.load_config(p4)


def test_pending_keys_per_run_kind():
    cfg = copy.deepcopy(BASE)
    assert cfgmod.pending_keys(cfg, "cpu_test") == []
    assert cfgmod.pending_keys(cfg, "dry_run") == ["runtime.device"]
    assert cfgmod.pending_keys(cfg, "production") == [
        "runtime.device",
        "upstream.s2_tolerance",
        "upstream.gn2",
    ]
    with pytest.raises(cfgmod.ConfigError):
        cfgmod.pending_keys(cfg, "other")


def test_assert_ready_refuses_pending_for_gpu_runs_but_not_cpu_test():
    cfg = copy.deepcopy(BASE)
    cfgmod.assert_ready(cfg, "cpu_test")
    with pytest.raises(cfgmod.PendingConfigError) as e:
        cfgmod.assert_ready(cfg, "dry_run")
    assert e.value.keys == ["runtime.device"] and e.value.run_kind == "dry_run"
    cfg = cfgmod.with_runtime(cfg, {"device": "cuda:0"})
    cfgmod.assert_ready(cfg, "dry_run")  # dry_run は τ を要求しない(dry_run が測定する)
    with pytest.raises(cfgmod.PendingConfigError) as e:
        cfgmod.assert_ready(cfg, "production")
    assert e.value.keys == ["upstream.s2_tolerance", "upstream.gn2"]


def test_zero_and_empty_values_count_as_set():
    cfg = copy.deepcopy(BASE)
    cfg["required"]["production"] = ["upstream.zero_ok", "upstream.empty_ok"]
    assert cfgmod.pending_keys(cfg, "production") == []


def test_missing_required_key_counts_as_pending():
    cfg = copy.deepcopy(BASE)
    cfg["required"]["dry_run"] = ["upstream.not_there"]
    assert cfgmod.pending_keys(cfg, "dry_run") == ["upstream.not_there"]


def test_with_runtime_does_not_mutate_original_and_ignores_none():
    cfg = copy.deepcopy(BASE)
    out = cfgmod.with_runtime(cfg, {"device": "cuda:1", "batch": None})
    assert out["runtime"]["device"] == "cuda:1" and "batch" not in out["runtime"]
    assert cfg["runtime"]["device"] is None


def test_spec_sha256_depends_only_on_spec():
    cfg = copy.deepcopy(BASE)
    h = cfgmod.spec_sha256(cfg)
    cfg["upstream"]["s2_tolerance"] = 0.01
    cfg["runtime"]["device"] = "cuda:0"
    assert cfgmod.spec_sha256(cfg) == h
    cfg["spec"]["layer"] = 15
    assert cfgmod.spec_sha256(cfg) != h


def test_get_set_path_and_preflight_table():
    cfg = copy.deepcopy(BASE)
    assert cfgmod.get_path(cfg, "spec.stats.b") == 1000
    assert cfgmod.get_path(cfg, "spec.nope.x", "d") == "d"
    cfgmod.set_path(cfg, "upstream.s2_tolerance", 0.5)
    rows = cfgmod.preflight_table(cfg)
    row = next(r for r in rows if r["key"] == "upstream.s2_tolerance")
    assert row["status"] == "set" and row["value"] == 0.5
    assert any(r["status"] == "pending" for r in rows)
