"""U0 u0_split(pair_id 分割、互いに素の検証、Confirmation の漏れの拒否)のテスト。CPU のみ。"""

import json

import pytest
import u0_fixtures as fx
import u0_runs as runs
import u0_split as sp

IDS = [f"p{i:03d}" for i in range(20)]


def test_split_is_disjoint_exhaustive_and_reproducible():
    d1, c1 = sp.split_pair_ids(IDS, seed=7)
    d2, c2 = sp.split_pair_ids(list(reversed(IDS)), seed=7)  # 入力の順序に依存しない
    assert (d1, c1) == (d2, c2)
    assert set(d1).isdisjoint(c1) and set(d1) | set(c1) == set(IDS)
    assert len(d1) == len(c1) == 10
    d3, _ = sp.split_pair_ids(IDS, seed=8)
    assert d3 != d1  # seed を変えれば分割も変わる


def test_ratio_and_stratification():
    strata = {p: ("a" if i % 2 == 0 else "b") for i, p in enumerate(IDS)}
    d, c = sp.split_pair_ids(IDS, seed=1, strata=strata)
    for label in ("a", "b"):
        n_d = sum(strata[p] == label for p in d)
        n_c = sum(strata[p] == label for p in c)
        assert n_d == n_c == 5  # 各層が 50/50 に分かれる
    d2, c2 = sp.split_pair_ids(IDS, seed=1, ratio=(0.7, 0.3))
    assert len(d2) == 14 and len(c2) == 6


def test_duplicates_bad_ratio_and_missing_strata_are_refused():
    with pytest.raises(sp.SplitError) as e:
        sp.split_pair_ids(IDS + ["p001"], seed=1)
    assert e.value.code == "duplicate_pair_id"
    with pytest.raises(sp.SplitError) as e:
        sp.split_pair_ids(IDS, seed=1, ratio=(0.6, 0.6))
    assert e.value.code == "ratio_invalid"
    with pytest.raises(sp.SplitError) as e:
        sp.split_pair_ids(IDS, seed=1, strata={"p000": "a"})
    assert e.value.code == "strata_missing"


def test_verify_split_detects_overlap_gap_and_empty():
    with pytest.raises(sp.SplitError) as e:
        sp.verify_split(["a", "b"], ["b", "c"], ["a", "b", "c"])
    assert e.value.code == "split_not_disjoint"
    with pytest.raises(sp.SplitError) as e:
        sp.verify_split(["a"], ["b"], ["a", "b", "c"])
    assert e.value.code == "split_not_exhaustive"
    with pytest.raises(sp.SplitError) as e:
        sp.verify_split([], ["a"], ["a"])
    assert e.value.code == "split_empty"


def test_assert_discovery_only_rejects_confirmation_ids():
    d, c = sp.split_pair_ids(IDS, seed=3)
    sp.assert_discovery_only(d, c)
    with pytest.raises(sp.ConfirmationLeakError):
        sp.assert_discovery_only(d + [c[0]], c, "部位選択")


def _record(d, c):
    return sp.build_split_record(
        seed=3,
        ratio=(0.5, 0.5),
        disc=d,
        conf=c,
        source_dataset={"path": "d.csv", "sha256": fx.SHA_A},
        prior_usage_review={"path": "review.md", "sha256": fx.SHA_B},
    )


def test_split_json_roundtrip_and_tamper_detection(tmp_path):
    d, c = sp.split_pair_ids(IDS, seed=3)
    run = runs.U0Run.allocate(tmp_path, "u0_test", "u0_check", "cpu_test", run_id="split001")
    sha = sp.write_split(run, _record(d, c), d, c)
    path = run.out_dir / "split.json"
    assert sha == run.outputs["split.json"]
    doc = sp.load_split(path)
    assert doc["discovery_pair_ids"] == d and doc["unit_of_split"] == "pair_id"
    assert doc["discovery_pair_ids_sha256"] == sp.sha256_ids(d)

    bad = json.loads(path.read_text())
    bad["discovery_pair_ids"] = bad["discovery_pair_ids"][:-1] + [bad["confirmation_pair_ids"][0]]
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad))
    with pytest.raises(sp.SplitError):
        sp.load_split(bad_path)

    bad2 = json.loads(path.read_text())
    bad2["discovery_pair_ids_sha256"] = fx.SHA_A
    bad2_path = tmp_path / "bad2.json"
    bad2_path.write_text(json.dumps(bad2))
    with pytest.raises(sp.SplitError) as e:
        sp.load_split(bad2_path)
    assert e.value.code == "hash_mismatch"


def test_build_split_record_refuses_overlap():
    with pytest.raises(sp.SplitError):
        _record(["a", "b"], ["b"])


def test_sha256_ids_is_order_independent():
    assert sp.sha256_ids(["b", "a"]) == sp.sha256_ids(["a", "b"])
    assert sp.sha256_ids(["a"]) != sp.sha256_ids(["b"])
