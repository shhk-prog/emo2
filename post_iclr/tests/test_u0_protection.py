"""U0 u0_protection(2 段階ダイジェストと前後比較、リンクの方針)のテスト。CPU のみ。"""

import os
import time

import pytest
import u0_fixtures as fx  # noqa: F401  (sys.path の設定のため)
import u0_protection as prot


def _tree(tmp_path):
    root = tmp_path / "res"
    (root / "sub").mkdir(parents=True)
    (root / "a.json").write_text('{"a": 1}')
    (root / "sub" / "b.csv").write_text("x\n1\n")
    (root / "sub" / "big.npz").write_bytes(b"\x00" * 50)
    return root


def _digest(tmp_path, **kw):
    return prot.take_digest(["res"], base=tmp_path, small_file_suffixes=[".json", ".csv"], **kw)


def test_sha256_file_matches_hashlib(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"hello")
    import hashlib

    assert prot.sha256_file(p) == hashlib.sha256(b"hello").hexdigest()


def test_no_change_gives_unchanged_true(tmp_path):
    _tree(tmp_path)
    before = _digest(tmp_path)
    after = _digest(tmp_path)
    chk = prot.compare_digests(before, after)
    assert chk["unchanged"] is True
    assert chk["content_mismatches"] == [] and chk["metadata_only_changes"] == []
    assert before["n_files"] == 3 and "res/a.json" in before["content_hashes"]
    assert "res/sub/big.npz" not in before["content_hashes"]  # 大きい npz は宣言しない限り一覧のみ


def test_content_change_in_small_file_is_a_mismatch(tmp_path):
    root = _tree(tmp_path)
    before = _digest(tmp_path)
    (root / "a.json").write_text('{"a": 2}')
    chk = prot.compare_digests(before, _digest(tmp_path))
    assert chk["unchanged"] is False
    assert "res/a.json" in chk["content_mismatches"]


def test_touch_only_is_metadata_only_and_still_unchanged(tmp_path):
    root = _tree(tmp_path)
    before = _digest(tmp_path)
    time.sleep(0.01)
    os.utime(root / "a.json", None)
    chk = prot.compare_digests(before, _digest(tmp_path))
    assert chk["metadata_only_changes"] == ["res/a.json"]
    assert chk["content_mismatches"] == [] and chk["unchanged"] is True


def test_unhashed_file_change_is_unverified_and_fails(tmp_path):
    root = _tree(tmp_path)
    before = _digest(tmp_path)
    (root / "sub" / "big.npz").write_bytes(b"\x01" * 80)
    chk = prot.compare_digests(before, _digest(tmp_path))
    assert chk["unverified_changes"] == ["res/sub/big.npz"]
    assert chk["unchanged"] is False


def test_declared_input_gets_content_hash(tmp_path):
    root = _tree(tmp_path)
    big = root / "sub" / "big.npz"
    before = _digest(tmp_path, declared_inputs=[big])
    assert "res/sub/big.npz" in before["content_hashes"]
    big.write_bytes(b"\x02" * 50)  # サイズは同じで内容だけ変える
    after = _digest(tmp_path, declared_inputs=[big])
    chk = prot.compare_digests(before, after)
    assert "res/sub/big.npz" in chk["content_mismatches"] and chk["unchanged"] is False


def test_added_and_removed_files_are_mismatches(tmp_path):
    root = _tree(tmp_path)
    before = _digest(tmp_path)
    (root / "new.txt").write_text("n")
    (root / "a.json").unlink()
    chk = prot.compare_digests(before, _digest(tmp_path))
    assert {"res/new.txt", "res/a.json"} <= set(chk["content_mismatches"])


def test_excluded_paths_are_not_part_of_the_digest(tmp_path):
    root = _tree(tmp_path)
    (root / "run1").mkdir()
    before = _digest(tmp_path, excluded=["res/run1"])
    (root / "run1" / "out.csv").write_text("new output")
    chk = prot.compare_digests(before, _digest(tmp_path, excluded=["res/run1"]))
    assert chk["unchanged"] is True
    assert "res/run1" in chk["excluded"]


def test_symlink_resolving_inside_roots_is_allowed_and_recorded(tmp_path):
    root = _tree(tmp_path)
    (root / "link.json").symlink_to(root / "a.json")
    d = _digest(tmp_path)
    assert d["links"]["res/link.json"].endswith("a.json")
    assert d["symlinks_followed"] is False
    (root / "link.json").unlink()
    (root / "link.json").symlink_to(root / "sub" / "b.csv")  # リンク文字列の変更は検出される
    chk = prot.compare_digests(d, _digest(tmp_path))
    assert "res/link.json" in chk["content_mismatches"]


def test_symlink_to_outside_dangling_or_loop_is_refused(tmp_path):
    root = _tree(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    (root / "out.txt").symlink_to(outside)
    with pytest.raises(prot.ProtectionError) as e:
        _digest(tmp_path)
    assert e.value.code == "symlink_outside_roots"
    (root / "out.txt").unlink()

    (root / "dangling").symlink_to(root / "missing")
    with pytest.raises(prot.ProtectionError) as e:
        _digest(tmp_path)
    assert e.value.code == "symlink_dangling"
    (root / "dangling").unlink()

    (root / "loop_a").symlink_to(root / "loop_b")
    (root / "loop_b").symlink_to(root / "loop_a")
    with pytest.raises(prot.ProtectionError):
        _digest(tmp_path)


def test_missing_root_is_recorded_not_fatal(tmp_path):
    d = prot.take_digest(["nope"], base=tmp_path)
    assert d["missing_roots"] == ["nope"] and d["n_files"] == 0


def test_macos_artifacts_and_pycache_are_ignored(tmp_path):
    root = _tree(tmp_path)
    before = _digest(tmp_path)
    (root / "._a.json").write_text("junk")
    (root / ".DS_Store").write_text("junk")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "x.pyc").write_text("junk")
    assert prot.compare_digests(before, _digest(tmp_path))["unchanged"] is True


def test_public_digest_drops_comparison_internals_and_config_helper(tmp_path):
    _tree(tmp_path)
    d = _digest(tmp_path)
    pub = prot.public_digest(d)
    assert "entries" not in pub and "links" not in pub and "listing_digest" in pub
    cfg = {
        "protection": {
            "roots": ["res"],
            "excluded": [],
            "small_file_suffixes": [".json"],
        }
    }
    d2 = prot.protection_from_config(cfg, run_output_dir="res/sub", base=tmp_path)
    assert "res/sub" in d2["excluded"] and d2["n_files"] == 1


def test_append_only_roots_allows_new_and_in_progress_concurrent_runs(tmp_path):
    """並列実行中の別 run の新規作成・進行中追記は許容し、完了済み run の改変は厳格に拒否する。"""
    reb = tmp_path / "results" / "rebuttal"
    done_run = reb / "g2_positive_control" / "g2_done_001"
    inprog_run = reb / "g3_independent_gate" / "g3_inprog_001"
    done_run.mkdir(parents=True)
    inprog_run.mkdir(parents=True)
    (done_run / "manifest.json").write_text('{"status":"completed"}')
    (done_run / "summary.json").write_text('{"x":1}')
    (inprog_run / "manifest.start.json").write_text('{"run_id":"g3_inprog_001"}')
    (inprog_run / "run.log").write_text("start\n")
    (inprog_run / ".records.csv.abcd1234.tmp").write_text("tmp")
    cfg_dir = tmp_path / "configs"
    cfg_dir.mkdir()
    (cfg_dir / "a.yaml").write_text("k: 1\n")

    roots = ["results/rebuttal", "configs"]
    ao = ["results/rebuttal"]
    before = prot.take_digest(roots, base=tmp_path, small_file_suffixes=[".json", ".csv", ".yaml"])

    # 1) 実行中に新規 run が作られ、進行中 run が追記・完了・tmp削除されても unchanged=True
    new_run = reb / "g4_free_generation" / "g4_parallel_001"
    new_run.mkdir(parents=True)
    (new_run / "manifest.start.json").write_text('{"run_id":"g4_parallel_001"}')
    (new_run / "summary.json").write_text('{"ok":true}')
    (inprog_run / "run.log").write_text("start\ndone\n")
    (inprog_run / "manifest.json").write_text('{"status":"completed"}')
    (inprog_run / ".records.csv.abcd1234.tmp").unlink()

    after_ok = prot.take_digest(
        roots, base=tmp_path, small_file_suffixes=[".json", ".csv", ".yaml"]
    )
    chk_ok = prot.compare_digests(before, after_ok, append_only_roots=ao)
    assert chk_ok["unchanged"] is True
    assert chk_ok["content_mismatches"] == []
    assert (
        "results/rebuttal/g4_free_generation/g4_parallel_001/summary.json"
        in chk_ok["concurrent_run_changes"]
    )
    assert (
        "results/rebuttal/g3_independent_gate/g3_inprog_001/manifest.json"
        in chk_ok["concurrent_run_changes"]
    )

    # 2) 完了済み run への新規ファイル追加は厳格に拒否
    (done_run / "extra.json").write_text('{"tamper":true}')
    after_bad_done = prot.take_digest(
        roots, base=tmp_path, small_file_suffixes=[".json", ".csv", ".yaml"]
    )
    chk_bad_done = prot.compare_digests(before, after_bad_done, append_only_roots=ao)
    assert chk_bad_done["unchanged"] is False
    assert (
        "results/rebuttal/g2_positive_control/g2_done_001/extra.json"
        in chk_bad_done["content_mismatches"]
    )
    (done_run / "extra.json").unlink()

    # 3) append_only_roots 外(configs)への新規追加は厳格に拒否
    (cfg_dir / "b.yaml").write_text("k: 2\n")
    after_bad_cfg = prot.take_digest(
        roots, base=tmp_path, small_file_suffixes=[".json", ".csv", ".yaml"]
    )
    chk_bad_cfg = prot.compare_digests(before, after_bad_cfg, append_only_roots=ao)
    assert chk_bad_cfg["unchanged"] is False
    assert "configs/b.yaml" in chk_bad_cfg["content_mismatches"]
    (cfg_dir / "b.yaml").unlink()

    # 4) 進行中 run でも既存ファイル(.tmp 以外)の削除は拒否
    (inprog_run / "run.log").unlink()
    after_del = prot.take_digest(
        roots, base=tmp_path, small_file_suffixes=[".json", ".csv", ".yaml"]
    )
    chk_del = prot.compare_digests(before, after_del, append_only_roots=ao)
    assert chk_del["unchanged"] is False
    assert (
        "results/rebuttal/g3_independent_gate/g3_inprog_001/run.log"
        in chk_del["content_mismatches"]
    )
