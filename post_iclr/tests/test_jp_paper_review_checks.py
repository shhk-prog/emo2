"""scripts/jp_paper_review/checks.py の単体テスト（9 件）。

入力は tmp_path か、テスト関数の中の小さな文字列だけを使う。
実際の原稿、results/、GPU、ネットワークは使わない。
最後の 1 件（test_regression_protected_files_unchanged）だけは、
実際の記録と原稿に対して実行する回帰確認である。
Step 13 で protection_manifest_after.md を作るまでは、理由を示して skip する
（空振りで合格にしない）。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.jp_paper_review import checks

REPO = Path(__file__).resolve().parents[1]
RECORD_DIR = REPO / "docs" / "jp_paper_review"


# ---------------------------------------------------------------------------
# FR2.3: 赤字の数え方（コマンド数と独立修正ブロック数。コメント行を区別する）
# ---------------------------------------------------------------------------


def test_count_red_commands_and_blocks() -> None:
    tex = "\n".join(
        [
            "{\\color{red}",  # 有効（color）
            "% 修正日時: 2026-11-16 10:00",  # ブロック 1
            "% 対応: Reviewer 56jh W1（テスト）",
            "% 修正前: 旧文",
            "本文 \\textcolor{red}{新}}",  # 有効（textcolor）
            "% \\color{red}{コメント行の赤字}",  # コメント行（有効ではない）
            "% 修正日時: 2026-11-16 12:00",  # ブロック 2
            "% 対応: Reviewer ncUV Q1（テスト）",
            "% 修正前: 旧文 2",
        ]
    )
    counts = checks.count_red_commands(tex)
    assert counts == {
        "total": 3,
        "effective": 2,
        "comment_lines": 1,
        "color_effective": 1,
        "textcolor_effective": 1,
    }
    assert checks.count_red_blocks(tex) == 2
    assert checks.count_red_by_unit(tex) == {
        "コマンド（有効）": 2,
        "コマンド（コメント行）": 1,
        "独立修正ブロック": 2,
    }
    # 異常系: 赤字の無い原稿は 0 件
    assert checks.count_red_commands("本文だけ。\n") == {
        "total": 0,
        "effective": 0,
        "comment_lines": 0,
        "color_effective": 0,
        "textcolor_effective": 0,
    }


# ---------------------------------------------------------------------------
# FR4.4: 赤字ブロックの記録の完備（日時の書式、対応、修正前の文）
# ---------------------------------------------------------------------------


def test_red_block_metadata_complete() -> None:
    good = "\n".join(
        [
            "{\\color{red}",
            "% 修正日時: 2026-11-16 10:00",
            "% 対応: Reviewer 56jh W1（テスト）",
            "% 修正前: 旧文",
            "新しい文。",
            "}",
            "本文。",
            "{\\color{red}",
            "% 修正日時: 2026-11-16 9:00",  # 異常系 1: 書式（時が 1 桁）
            "% 対応: Reviewer ncUV Q1（テスト）",
            "% 修正前: 旧文 2",
            "新しい文 2。",
            "}",
            "本文。",
            "{\\color{red}",
            "% 修正日時: 2026-11-16 11:00",  # 異常系 2: 修正前の文が無い
            "% 対応: Reviewer Vt8r W2（テスト）",
            "新しい文 3。",
            "}",
        ]
    )
    assert checks.check_red_block_metadata(good.split("本文。")[0]) == []
    problems = checks.check_red_block_metadata(good)
    assert len(problems) == 2
    assert any("修正日時の書式" in p and "行 9" in p for p in problems)
    assert any("修正前の文のコメントが無い" in p and "行 16" in p for p in problems)


def test_red_block_original_record_exception() -> None:
    """分が未確認の原記録（2026-11-14 21 JST）だけを例外として許す。

    新しい編集の書式は従来どおり検査する。
    """
    original = "\n".join(
        [
            "{\\color{red}",
            "% 修正日時: 2026-11-14 21 JST（分は未確認。原記録のまま保存）",
            "% 対応: Reviewer Vt8r Q4（テスト）",
            "% 修正前: 旧文",
            "新しい文。",
            "}",
        ]
    )
    assert checks.check_red_block_metadata(original) == []
    # 「分は未確認」の注記を外した原記録は例外に当たらず、書式の不備として検出する。
    guessed_wording = original.replace("21 JST（分は未確認。原記録のまま保存）", "21 JST")
    problems = checks.check_red_block_metadata(guessed_wording)
    assert len(problems) == 1 and "修正日時の書式" in problems[0]
    # 新しい編集の書式の不備（時が 1 桁、JST なし）は従来どおり検出する。
    new_bad = original.replace(
        "2026-11-14 21 JST（分は未確認。原記録のまま保存）", "2026-11-17 5 JST"
    )
    assert any("修正日時の書式" in p for p in checks.check_red_block_metadata(new_bad))


# ---------------------------------------------------------------------------
# FR2.4、FR4.1、FR4.7: 対応表の完備
# ---------------------------------------------------------------------------

CORRESPONDENCE_HEADER = "| 指摘 ID | 約束の有無 | 状況 | 本文の位置 | 付録の節 | 保留の理由 |"
CORRESPONDENCE_SEP = "|---|---|---|---|---|---|"


def test_correspondence_table_complete(tmp_path: Path) -> None:
    good = "\n".join(
        [
            CORRESPONDENCE_HEADER,
            CORRESPONDENCE_SEP,
            "| 56jh-W1 | 約束 | 本文に残した | 要旨（行 93、p.1） |  |  |",
            "| ncUV-Q1 | 約束なし | 保留 |  |  | 再実験が必要 |",
        ]
    )
    assert checks.check_correspondence_table(checks.parse_md_table(good), expected_total=2) == []

    bad = "\n".join(
        [
            CORRESPONDENCE_HEADER,
            CORRESPONDENCE_SEP,
            "| 56jh-W1 | 約束 | 本文に残した | 要旨（行 93、p.1） |  |  |",
            "| ncUV-Q1 | 約束なし |  |  |  |  |",  # 異常系 1: 状況が空
            "| Vt8r-W2 | 約束 | 未対応 |  |  |  |",  # 異常系 2: 位置も保留の理由も無い
        ]
    )
    problems = checks.check_correspondence_table(checks.parse_md_table(bad), expected_total=5)
    assert len(problems) == 3  # 件数の不一致（5 件に対して 3 行）、状況が空、位置が無い
    assert any("件数の不一致" in p for p in problems)
    assert any("ncUV-Q1: 状況が空" in p for p in problems)
    assert any("Vt8r-W2: 本文の位置も付録の節も無い" in p for p in problems)


# ---------------------------------------------------------------------------
# FR4.8: move_log.md の完備
# ---------------------------------------------------------------------------

MOVE_HEADER = "| 移動元 | 移動先 | 修正前の文章 | 修正日時 | 対応する指摘 |"
MOVE_SEP = "|---|---|---|---|---|"


def test_move_log_complete() -> None:
    good = "\n".join(
        [
            MOVE_HEADER,
            MOVE_SEP,
            "| 本文 3 節（行 500） | 付録 B（行 9000） | 旧文 | 2026-11-17 09:00 | ncUV-Q1 |",
        ]
    )
    assert checks.check_move_log(checks.parse_md_table(good)) == []

    bad = "\n".join(
        [
            MOVE_HEADER,
            MOVE_SEP,
            "| 本文 3 節（行 500） | 付録 B（行 9000） | 旧文 | 2026-11-17 09:00 | ncUV-Q1 |",
            "| 本文 4 節（行 520） | 付録 B（行 9010） |  | 2026-11-17 09:05 |  |",  # 異常系
        ]
    )
    problems = checks.check_move_log(checks.parse_md_table(bad))
    assert problems == [
        "行 2: 「修正前の文章」が空",
        "行 2: 「対応する指摘」が空",
    ]


# ---------------------------------------------------------------------------
# FR6.2: 検証済みを示す語の検索と、検証状態への対応づけ
# ---------------------------------------------------------------------------


def test_verified_wording_search() -> None:
    text = "\n".join(
        [
            "% 検証済み（コメント行。検索から除く）",
            "本文の値は集計値と一致を確認した。",
            "この結果は一次データから検証済みである。",
            "verified by reproducing the run.",
        ]
    )
    hits = checks.find_verification_wording(text)
    assert (1, "検証済み") not in hits  # コメント行は除外
    assert {line for line, _ in hits} == {2, 3, 4}

    # 状態が「集計値との照合のみ」の行へ対応づけると、表現の直しが必要として検出される
    states = {"V-01": "集計値との照合のみ", "V-02": "集計値との照合のみ"}
    mapping = {2: "V-01", 3: "V-02"}
    unmapped, not_primary = checks.map_verification_hits(hits, mapping, states)
    assert unmapped == [(4, "verified")]
    assert {line for line, _, _ in not_primary} == {2, 3}

    # 合格の例: 一次データ検証済みの行だけに対応づく
    states_ok = {"V-01": "一次データ検証済み"}
    hits_ok = checks.find_verification_wording(
        "本文は検証済みである。\n", terms=checks.VERIFY_TERMS
    )
    assert checks.map_verification_hits(hits_ok, {1: "V-01"}, states_ok) == ([], [])


# ---------------------------------------------------------------------------
# FR5.3: 英語版との差分の対応 ID と区分
# ---------------------------------------------------------------------------

ENDIFF_HEADER = "| 対応 ID | 単位 | 区分 | 差分の種類 | 赤字 |"
ENDIFF_SEP = "|---|---|---|---|---|"


def test_english_diff_ids() -> None:
    good = "\n".join(
        [
            ENDIFF_HEADER,
            ENDIFF_SEP,
            "| EN-001 | 段落 | 翻訳表現の違い | 既存 |  |",
            "| EN-002 | 数値 | 数値・解釈の不一致 | 追加 | 内 |",
        ]
    )
    assert checks.check_english_diff_rows(checks.parse_md_table(good)) == []

    bad = "\n".join(
        [
            ENDIFF_HEADER,
            ENDIFF_SEP,
            "| EN-001 | 段落 | 翻訳表現の違い | 既存 |  |",
            "| EN-002 | 段落 | 内容の追加・変更 | 追加 |  |",  # 異常系 1: 赤字の内外が無い
            "| EN-002 | 段落 | 翻訳表現の違い | 既存 |  |",  # 異常系 2: 対応 ID の重複
            "| EN-003 | 主張 | その他 | 既存 |  |",  # 異常系 3: 区分が 3 つのいずれでもない
        ]
    )
    problems = checks.check_english_diff_rows(checks.parse_md_table(bad))
    assert len(problems) == 3
    assert any("EN-002: 追加差分だが赤字の内外" in p for p in problems)
    assert any("EN-002: 対応 ID が重複" in p for p in problems)
    assert any("区分が 3 つのいずれでもない" in p for p in problems)


# ---------------------------------------------------------------------------
# NFR2: 保護対象の前後の差分（追加、削除、ハッシュの変更）
# ---------------------------------------------------------------------------

MANIFEST_TREE = "\n".join(
    [
        "| 対象 | 種類 | ファイル数 | SHA-256 | 備考 |",
        "|---|---|---|---|---|",
        "| results/ | 木（集計） | 576 | aaaa | 注 |",
        "| backups/ | 木（集計） | 23 | bbbb | 注 |",
    ]
)
MANIFEST_FILES = "\n".join(
    [
        "| 対象 | 種類 | SHA-256 | 備考 |",
        "|---|---|---|---|",
        "| iclr2027/ICLR_2027/iclr2027_conference_JP.tex | 凍結版 | cccc | |",
    ]
)


def test_protection_manifest_diff() -> None:
    before = checks.parse_manifest(MANIFEST_TREE + "\n\n" + MANIFEST_FILES)
    assert before == {
        "results/": "aaaa",
        "backups/": "bbbb",
        "iclr2027/ICLR_2027/iclr2027_conference_JP.tex": "cccc",
    }
    assert checks.diff_manifests(before, dict(before)) == []  # 差 0 件は合格

    after = dict(before)
    after["results/"] = "zzzz"  # 変更
    del after["backups/"]  # 削除
    after["data/new.csv"] = "dddd"  # 追加
    problems = checks.diff_manifests(before, after)
    assert problems == [
        "削除: backups/",
        "追加: data/new.csv",
        "変更: results/",
    ]


# ---------------------------------------------------------------------------
# FR1.1: 凍結版と _moto.tex のハッシュ（期待値は引数で渡す）
# ---------------------------------------------------------------------------


def test_frozen_hashes(tmp_path: Path) -> None:
    frozen = tmp_path / "frozen.tex"
    frozen.write_bytes(b"\\documentclass{article}\n")
    want = checks.sha256_of(frozen)
    assert checks.check_hashes({"frozen.tex": want}, tmp_path) == []

    # 異常系 1: 内容が変わった（ハッシュの不一致）
    frozen.write_bytes(b"\\documentclass{article}\n% edited\n")
    problems = checks.check_hashes({"frozen.tex": want}, tmp_path)
    assert len(problems) == 1 and problems[0].startswith("ハッシュの不一致: frozen.tex")

    # 異常系 2: ファイルが無い
    problems = checks.check_hashes({"moto.tex": want}, tmp_path)
    assert problems == ["ファイルが無い: moto.tex"]


# ---------------------------------------------------------------------------
# 回帰（実際の記録と原稿に対する確認）。Step 13 の後に実行する。
# ---------------------------------------------------------------------------

REFERENCE_MARK = "## 参考"


def _protected_part(text: str) -> str:
    """保護対象の節だけを返す（参考の節は、この作業で変わる版を含むため比べない）。"""
    return text.split(REFERENCE_MARK, 1)[0]


def test_regression_protected_files_unchanged() -> None:
    before_path = RECORD_DIR / "protection_manifest_before.md"
    after_path = RECORD_DIR / "protection_manifest_after.md"
    if not before_path.is_file():
        pytest.skip("protection_manifest_before.md が無いため、回帰確認を行わない")
    if not after_path.is_file():
        pytest.skip(
            "protection_manifest_after.md が無いため、回帰確認を行わない（Step 13 で作成する。"
            "この skip は合格ではない）"
        )
    before = checks.parse_manifest(_protected_part(before_path.read_text(encoding="utf-8")))
    after = checks.parse_manifest(_protected_part(after_path.read_text(encoding="utf-8")))
    assert before, "保護対象の一覧が空（記録の形式を確かめる）"
    assert checks.diff_manifests(before, after) == []

    frozen = {
        "iclr2027/ICLR_2027/iclr2027_conference_JP.tex": before[
            "iclr2027/ICLR_2027/iclr2027_conference_JP.tex"
        ],
        "iclr2027/ICLR_2027/iclr2027_conference_JP_moto.tex": before[
            "iclr2027/ICLR_2027/iclr2027_conference_JP_moto.tex"
        ],
    }
    assert checks.check_hashes(frozen, REPO) == []
