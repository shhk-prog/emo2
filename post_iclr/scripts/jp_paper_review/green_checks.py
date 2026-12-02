"""緑字の修正を検査する関数（標準ライブラリのみ。赤字の検査は checks.py を再利用する）。

緑字は、査読対応で不足していた箇所を原稿に直接追記するための色である（赤字は既存の修正）。
各関数は、問題の一覧（空なら合格）か、件数を返す。ファイルの入出力は行わず、
文字列を引数で受け取る。実際の原稿・ログのパスや期待ハッシュは呼び出し側が渡す。
"""

from __future__ import annotations

import hashlib
import re

from scripts.jp_paper_review.checks import (
    BEFORE_RE,
    BLOCK_MARKER_RE,
    DATE_RE,
    RESPONSE_RE,
    _is_comment,
    count_red_blocks,
)

# 緑字コマンド（\color{green!50!black} と \textcolor{green!50!black}）。
# 直前の \ で区別する（\textcolor は \color を含むため）。
GREEN_COMMAND_RE = re.compile(r"\\(?:textcolor|color)\{green[^}]*\}")

# 原稿のログに出る、未定義の参照・引用・制御綴の警告（pdfLaTeX と BibTeX）
REFERENCE_WARNING_RES = (
    re.compile(r"LaTeX Warning: Reference `[^']*' (?:on page \d+ )?undefined"),
    re.compile(r"Citation `[^']*' (?:on page \d+ )?undefined"),
    re.compile(r"^! Undefined control sequence"),
)


# ---------------------------------------------------------------------------
# 緑字の数え方（FR4.2）
# ---------------------------------------------------------------------------


def green_commands(text: str) -> list[tuple[int, str, bool]]:
    """緑字コマンドを (行番号, 種類, コメント行か) で返す。種類は 'color' か 'textcolor'。"""
    found: list[tuple[int, str, bool]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in GREEN_COMMAND_RE.finditer(line):
            kind = "textcolor" if match.group().startswith("\\textcolor") else "color"
            found.append((line_no, kind, _is_comment(line)))
    return found


def count_green_commands(text: str) -> dict[str, int]:
    """緑字コマンド数を数える。コメント行の中のものは本文の緑字に数えない（FR4.2）。

    effective はコメント行でない（組版される）緑字コマンドの数。
    comment_lines はコメント行の中にある緑字コマンドの数（組版されない）。
    """
    commands = green_commands(text)
    effective = [c for c in commands if not c[2]]
    return {
        "total": len(commands),
        "effective": len(effective),
        "comment_lines": len(commands) - len(effective),
        "color_effective": sum(1 for c in effective if c[1] == "color"),
        "textcolor_effective": sum(1 for c in effective if c[1] == "textcolor"),
    }


# ---------------------------------------------------------------------------
# 緑字と赤字のブロックの分類（FR4.3、FR4.4）
# ---------------------------------------------------------------------------


def _marker_is_green(lines: list[str], index: int) -> bool:
    """修正日時の印の行（index）が、緑字のブロックの印かどうかを返す。

    ブロックの印を含むコメントの連続した範囲の、すぐ前の行に緑字のコマンドがあれば緑字とする。
    赤字のブロックは、同じ位置に赤字のコマンドを置く（checks.py の記録の形）。
    """
    start = index
    while start > 0 and _is_comment(lines[start - 1]):
        start -= 1
    if start == 0:
        return False
    return GREEN_COMMAND_RE.search(lines[start - 1]) is not None


def count_green_blocks(text: str) -> int:
    """緑字の修正ブロック数（修正日時の印のうち、緑字のブロックに付くもの）。"""
    lines = text.splitlines()
    return sum(
        1
        for index, line in enumerate(lines)
        if BLOCK_MARKER_RE.match(line) and _marker_is_green(lines, index)
    )


def count_red_blocks_excluding_green(text: str) -> int:
    """赤字の独立修正ブロック数。修正日時の印の総数から、緑字のブロックの印を除く。

    緑字の追加では、この数は変わらない（修正前の 138 件のまま）。
    """
    return count_red_blocks(text) - count_green_blocks(text)


def _comment_run_after(lines: list[str], index: int) -> list[str]:
    """index の行のすぐ後ろに続く、連続したコメント行（行の文字列）を返す。"""
    run: list[str] = []
    cursor = index + 1
    while cursor < len(lines) and _is_comment(lines[cursor]):
        run.append(lines[cursor])
        cursor += 1
    return run


def check_green_block_metadata(text: str) -> list[str]:
    """各緑字のブロックに、修正日時（書式どおり）、対応、修正前の文のコメントがあるかを検査する。

    緑字のコマンド（コメント行でないもの）を起点に、すぐ後ろに続くコメント行を調べる。
    このため、修正日時・対応・修正前の文のどれが欠けても、行番号つきの問題として検出する。
    問題の一覧を返す。空なら合格。
    赤字の既存の記録（範囲表記などの例外）は、この関数の対象ではない。
    """
    lines = text.splitlines()
    problems: list[str] = []
    for index, line in enumerate(lines):
        if _is_comment(line) or not GREEN_COMMAND_RE.search(line):
            continue
        line_no = index + 1
        run = _comment_run_after(lines, index)
        date_values = [
            m.group(1).strip() for m in (BLOCK_MARKER_RE.match(r) for r in run) if m is not None
        ]
        if not date_values:
            problems.append(f"行 {line_no}: 緑字の修正日時のコメントが無い")
        else:
            for value in date_values:
                if not DATE_RE.match(value):
                    problems.append(
                        f"行 {line_no}: 緑字の修正日時の書式が"
                        f" YYYY-MM-DD HH:MM ではない（{value!r}）"
                    )
        if not any(RESPONSE_RE.match(r) for r in run):
            problems.append(f"行 {line_no}: 緑字の対応のコメントが無い")
        if not any(BEFORE_RE.match(r) for r in run):
            problems.append(f"行 {line_no}: 緑字の修正前の文のコメントが無い")
    return problems


# ---------------------------------------------------------------------------
# 赤字の不変（FR4.4）
# ---------------------------------------------------------------------------


def check_red_unchanged(
    after_text: str, inserted_segments: list[str], before_sha256: str
) -> list[str]:
    """緑字の挿入だけを取り除くと、修正前の原稿と同一になることを検査する。

    inserted_segments は、この作業で挿入した文字列（そのまま 1 箇所だけ現れること）。
    それらを取り除いた本文の SHA-256 が before_sha256 と一致すれば、赤字と既存の文は変わっていない。
    返り値は問題の一覧（空なら合格）。
    """
    problems: list[str] = []
    restored = after_text
    for segment in inserted_segments:
        count = restored.count(segment)
        if count != 1:
            problems.append(f"挿入した箇所が 1 件ではない（{count} 件）: {segment[:24]!r}…")
            continue
        restored = restored.replace(segment, "", 1)
    got = hashlib.sha256(restored.encode("utf-8")).hexdigest()
    if got != before_sha256:
        problems.append(
            "挿入を取り除いた本文のハッシュが修正前と一致しない"
            f"（期待 {before_sha256[:12]}…、実際 {got[:12]}…）"
        )
    return problems


# ---------------------------------------------------------------------------
# 組版の確認（FR5.1）
# ---------------------------------------------------------------------------


def find_reference_problems(log_text: str) -> list[str]:
    """LaTeX のログから、未定義の参照・引用・制御綴の警告を行番号つきで返す。空なら合格。"""
    problems: list[str] = []
    for line_no, line in enumerate(log_text.splitlines(), start=1):
        for pattern in REFERENCE_WARNING_RES:
            if pattern.search(line):
                problems.append(f"行 {line_no}: {line.strip()}")
                break
    return problems


def find_double_question_marks(pdf_text: str) -> list[str]:
    """PDF から抽出したテキストで、参照切れを示す「??」の表示を行番号つきで返す。空なら合格。"""
    return [
        f"行 {line_no}: {line.strip()}"
        for line_no, line in enumerate(pdf_text.splitlines(), start=1)
        if "??" in line
    ]
