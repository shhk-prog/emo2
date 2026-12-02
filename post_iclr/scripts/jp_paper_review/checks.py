"""論文の改稿の記録と原稿を検査する関数（標準ライブラリのみ）。

各関数は、問題の一覧（空なら合格）か、件数を返す。ファイルの入出力は引数のパスで行い、
実際の原稿・記録のパスや期待ハッシュは呼び出し側（コマンドライン、テスト、記録）が渡す。
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

# 赤字コマンド（\color{red} と \textcolor{red}）。
# \textcolor は \color を含むので、直前の \ で区別する。
RED_COMMAND_RE = re.compile(r"\\(?:textcolor|color)\{red\}")
# 独立修正ブロックの印（行頭の「% 修正日時:」）。1 ブロック 1 行。
BLOCK_MARKER_RE = re.compile(r"^\s*%\s*修正日時:(.*)$")
# 修正日時の書式（日本時間。YYYY-MM-DD HH:MM）
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
# 原記録の例外（分が未確認の原記録を、推定で補わずに保存したもの）。
# 文書化された 1 件だけを許す。新しい編集には適用しない（DATE_RE の検査は残る）。
ORIGINAL_RECORD_DATE_RE = re.compile(r"^2026-11-14 21 JST（分は未確認")
# 対応・修正前のコメント
RESPONSE_RE = re.compile(r"^\s*%\s*対応:")
BEFORE_RE = re.compile(r"^\s*%\s*修正前")

# 検索の基準の語（FR6.2）
VERIFY_TERMS = (
    "検証済み",
    "確認した",
    "確認され",
    "確認でき",
    "再現した",
    "再現され",
    "一致を確認",
    "verified",
    "confirmed",
    "reproduced",
)

VERIFIED_STATE = "一次データ検証済み"
ENGLISH_DIFF_CATEGORIES = frozenset({"翻訳表現の違い", "内容の追加・変更", "数値・解釈の不一致"})
# 追加差分のうち、赤字の内外の記録が必要な区分
ENGLISH_DIFF_NEEDS_RED = frozenset({"内容の追加・変更", "数値・解釈の不一致"})


def _is_comment(line: str) -> bool:
    return line.lstrip().startswith("%")


def sha256_of(path: Path) -> str:
    """ファイルの SHA-256（16 進、64 桁）。"""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# 赤字の数え方（FR2.3）
# ---------------------------------------------------------------------------


def red_commands(text: str) -> list[tuple[int, str, bool]]:
    """赤字コマンドを (行番号, 種類, コメント行か) で返す。種類は 'color' か 'textcolor'。"""
    found: list[tuple[int, str, bool]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in RED_COMMAND_RE.finditer(line):
            kind = "textcolor" if match.group().startswith("\\textcolor") else "color"
            found.append((line_no, kind, _is_comment(line)))
    return found


def count_red_commands(text: str) -> dict[str, int]:
    """赤字コマンド数を、種類とコメント行の有無で数える。

    effective は本文にある（コメント行でない）赤字コマンドの数。
    comment_lines はコメント行の中にある赤字コマンドの数（組版されない）。
    """
    commands = red_commands(text)
    effective = [c for c in commands if not c[2]]
    return {
        "total": len(commands),
        "effective": len(effective),
        "comment_lines": len(commands) - len(effective),
        "color_effective": sum(1 for c in effective if c[1] == "color"),
        "textcolor_effective": sum(1 for c in effective if c[1] == "textcolor"),
    }


def count_red_blocks(text: str) -> int:
    """独立修正ブロック数。行頭の「% 修正日時: 」の行を 1 ブロックとして数える。

    凍結版ではこの定義で 101 件を再現した（有効な赤字コマンド 105 件とは一致しない）。
    """
    return sum(1 for line in text.splitlines() if BLOCK_MARKER_RE.match(line))


def count_red_by_unit(text: str) -> dict[str, int]:
    """2 つの単位（コマンド数、独立修正ブロック数）をまとめて返す。"""
    commands = count_red_commands(text)
    return {
        "コマンド（有効）": commands["effective"],
        "コマンド（コメント行）": commands["comment_lines"],
        "独立修正ブロック": count_red_blocks(text),
    }


# ---------------------------------------------------------------------------
# 赤字ブロックの記録の完備（FR4.4）
# ---------------------------------------------------------------------------


def _comment_run(lines: list[str], index: int) -> list[str]:
    """index の行を含む、連続したコメント行の範囲を返す（行の文字列）。"""
    start = index
    while start > 0 and _is_comment(lines[start - 1]):
        start -= 1
    end = index
    while end + 1 < len(lines) and _is_comment(lines[end + 1]):
        end += 1
    return lines[start : end + 1]


def check_red_block_metadata(text: str) -> list[str]:
    """各独立修正ブロックに、修正日時（書式どおり）、対応、修正前の文のコメントがあるかを検査する。

    ブロックの印（修正日時の行）を含む連続したコメント行の範囲を、そのブロックの記録とみなす。
    返り値は問題の一覧（行番号つき）。空なら合格。
    """
    lines = text.splitlines()
    problems: list[str] = []
    for index, line in enumerate(lines):
        match = BLOCK_MARKER_RE.match(line)
        if not match:
            continue
        line_no = index + 1
        value = match.group(1).strip()
        run = _comment_run(lines, index)
        if not DATE_RE.match(value) and not ORIGINAL_RECORD_DATE_RE.match(value):
            problems.append(
                f"行 {line_no}: 修正日時の書式が YYYY-MM-DD HH:MM ではない（{value!r}）"
            )
        if not any(RESPONSE_RE.match(r) for r in run):
            problems.append(f"行 {line_no}: 対応のコメントが無い")
        if not any(BEFORE_RE.match(r) for r in run):
            problems.append(f"行 {line_no}: 修正前の文のコメントが無い")
    return problems


# ---------------------------------------------------------------------------
# Markdown の表（記録の検査で使う）
# ---------------------------------------------------------------------------


def parse_md_table(text: str) -> list[dict[str, str]]:
    """本文中で最初の Markdown の表を、列名をキーにした行の辞書の一覧として返す。"""
    table_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            table_lines.append(stripped)
        elif table_lines:
            break
    if len(table_lines) < 2:
        return []
    header = [cell.strip() for cell in table_lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for line in table_lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        cells += [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, cells[: len(header)])))
    return rows


# ---------------------------------------------------------------------------
# 対応表の完備（FR2.4、FR4.7）
# ---------------------------------------------------------------------------


def check_correspondence_table(rows: list[dict[str, str]], expected_total: int) -> list[str]:
    """対応表（1 行 1 指摘）の完備を検査する。

    件数が指摘の総数と一致するか、状況が空の行が無いか、本文の位置と付録の節のどちらも無い行が
    保留の行を除いて無いか、保留の行に理由があるかを確かめる。
    """
    problems: list[str] = []
    if len(rows) != expected_total:
        problems.append(f"件数の不一致: 表 {len(rows)} 行、指摘の総数 {expected_total} 件")
    for row in rows:
        rid = row.get("指摘 ID", "").strip() or "（ID 無し）"
        status = row.get("状況", "").strip()
        body = row.get("本文の位置", "").strip()
        appendix = row.get("付録の節", "").strip()
        reason = row.get("保留の理由", "").strip()
        if not status:
            problems.append(f"{rid}: 状況が空")
            continue
        if status == "保留":
            if not reason:
                problems.append(f"{rid}: 保留だが理由が空")
        elif not body and not appendix:
            problems.append(f"{rid}: 本文の位置も付録の節も無い（保留ではない）")
    return problems


# ---------------------------------------------------------------------------
# move_log の完備（FR4.8）
# ---------------------------------------------------------------------------

MOVE_LOG_REQUIRED = ("移動元", "移動先", "修正前の文章", "修正日時", "対応する指摘")


def check_move_log(rows: list[dict[str, str]]) -> list[str]:
    """移動・削除の記録で、必須の列が空の行を検出する。空の行が 0 件なら合格。"""
    problems: list[str] = []
    for index, row in enumerate(rows, start=1):
        for column in MOVE_LOG_REQUIRED:
            if not row.get(column, "").strip():
                problems.append(f"行 {index}: 「{column}」が空")
    return problems


# ---------------------------------------------------------------------------
# 検証済みを示す語の検索（FR6.2）
# ---------------------------------------------------------------------------


def find_verification_wording(
    text: str, terms: tuple[str, ...] = VERIFY_TERMS
) -> list[tuple[int, str]]:
    """コメント行を除いて、検索の基準の語を含む行を (行番号, 語) で返す。"""
    hits: list[tuple[int, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if _is_comment(line):
            continue
        for term in terms:
            if term in line:
                hits.append((line_no, term))
    return hits


def map_verification_hits(
    hits: list[tuple[int, str]],
    mapping: dict[int, str],
    states: dict[str, str],
) -> tuple[list[tuple[int, str]], list[tuple[int, str, str]]]:
    """該当を検証状態の行に対応づける。

    mapping は 行番号 → 検証 ID、states は 検証 ID → 状態。
    返り値は (対応づけられない該当,
    状態が「一次データ検証済み」でない行への該当（行番号, 語, 状態）)。
    どちらも空なら合格。
    """
    unmapped: list[tuple[int, str]] = []
    not_primary: list[tuple[int, str, str]] = []
    for line_no, term in hits:
        vid = mapping.get(line_no)
        if vid is None:
            unmapped.append((line_no, term))
            continue
        state = states.get(vid, "")
        if state != VERIFIED_STATE:
            not_primary.append((line_no, term, state or "（状態が無い）"))
    return unmapped, not_primary


# ---------------------------------------------------------------------------
# 英語版との差分の対応 ID（FR5.3）
# ---------------------------------------------------------------------------


def check_english_diff_rows(rows: list[dict[str, str]]) -> list[str]:
    """英語版との差分の行を検査する。

    対応 ID の重複、区分が 3 つのいずれでもないもの、
    追加差分（内容の追加・変更、数値・解釈の不一致）で
    赤字の内外（「内」か「外」）が書かれていないものを検出する。
    """
    problems: list[str] = []
    seen: set[str] = set()
    for row in rows:
        eid = row.get("対応 ID", "").strip()
        category = row.get("区分", "").strip()
        is_added = row.get("差分の種類", "").strip() == "追加"
        red = row.get("赤字", "").strip()
        if not eid:
            problems.append("対応 ID が空の行がある")
        elif eid in seen:
            problems.append(f"{eid}: 対応 ID が重複")
        seen.add(eid)
        if category not in ENGLISH_DIFF_CATEGORIES:
            problems.append(f"{eid or '（ID 無し）'}: 区分が 3 つのいずれでもない（{category!r}）")
        if is_added and category in ENGLISH_DIFF_NEEDS_RED and red not in {"内", "外"}:
            problems.append(f"{eid}: 追加差分だが赤字の内外が書かれていない（{red!r}）")
    return problems


# ---------------------------------------------------------------------------
# 保護対象の差分とハッシュ（NFR2、FR1.1）
# ---------------------------------------------------------------------------


def parse_manifest(text: str) -> dict[str, str]:
    """保護対象の一覧（表。列「対象」と「SHA-256」）を {対象: SHA-256} にする。"""
    return {
        row["対象"]: row["SHA-256"]
        for row in parse_md_table_all(text)
        if row.get("対象") and row.get("SHA-256")
    }


def parse_md_table_all(text: str) -> list[dict[str, str]]:
    """本文中のすべての Markdown の表の行を、1 つの一覧にまとめる。

    保護対象の一覧は「木」と「個別ファイル」の 2 つの表に分かれるため、この関数を使う。
    """
    rows: list[dict[str, str]] = []
    block: list[str] = []
    for line in text.splitlines() + [""]:
        if line.strip().startswith("|"):
            block.append(line)
            continue
        if block:
            rows.extend(parse_md_table("\n".join(block)))
            block = []
    return rows


def diff_manifests(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """前後の一覧の差（追加、削除、ハッシュの変更）を返す。空なら差は 0 件。"""
    problems: list[str] = []
    for key in sorted(set(before) | set(after)):
        if key not in after:
            problems.append(f"削除: {key}")
        elif key not in before:
            problems.append(f"追加: {key}")
        elif before[key] != after[key]:
            problems.append(f"変更: {key}")
    return problems


def check_hashes(expected: dict[str, str], base: Path) -> list[str]:
    """期待する SHA-256 とファイルの実際の値を比べる。base からの相対パスで指定する。

    ファイルが無い、またはハッシュが一致しない場合を問題として返す。
    """
    problems: list[str] = []
    for relative, want in expected.items():
        path = base / relative
        if not path.is_file():
            problems.append(f"ファイルが無い: {relative}")
            continue
        got = sha256_of(path)
        if got != want:
            problems.append(f"ハッシュの不一致: {relative}（期待 {want[:12]}…、実際 {got[:12]}…）")
    return problems
