#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""日本語論文（iclr2027_conference_JP.tex）の査読対応改訂の静的検証。

標準ライブラリのみを使う。LaTeX のコンパイルは行わない。

使い方（プロジェクトのルートから）:
  python3 -I <この検証スクリプト> --after <修正後の .tex> --before <修正前の .tex> [--base-dir <tex の場所>]

赤字ブロックの形は 2 種類を認める（FR2.1 と FR2.5）:
  (a) 段落中の赤字ブロック: {\\color{red} 改行 % 修正日時 … 改行 % 修正前: … 改行 修正後 改行 }
  (b) 表のセル内: 直前の行に % 修正日時 と % 修正前 のコメント、本体は \\textcolor{red}{修正後}

検査項目（unit-test-instructions.md の定義どおり）:
  T1 赤字ブロックの波括弧が対応し、環境の \\begin/\\end をまたがない
  T2 赤字ブロックごとに修正日時（% 修正日時: YYYY-MM-DD HH:MM）と % 修正前: がある
  T3 修正前コメントの内容が、修正前の原稿に存在する（削除・変更された文の保存）
  T4 修正前後の差分が、赤字ブロック・xcolor の追加行・V3 新設小節（マーカー間）だけである
     （修正後の赤字ブロックを修正前の文に戻し、xcolor 行と V3 小節を除くと、修正前と一致する）
  T5 \\ref 系の参照先がすべて定義されている（本体と \\input 先の \\label）。新たな重複ラベルがない
  T6 \\usepackage{xcolor} が \\begin{document} より前にあり、コメントアウトされていない
  T7 リポジトリ内で確認できない数値を含む赤字ブロックに、出典注記がある
     （本体・tables/ に現れない小数、および明示リストの数値を未確認として扱う）
  T8 (a) 追加解析を述べる赤字ブロックに「事後解析」「感度分析」「探索的」のいずれかがある
     (b) 未実施の解析を、実施済みと読める文で書いていない（否定語のない文を検査）
  T9 整合性の語句（中間的な説明、機構的基盤、mechanistic foundation、完全独立の機構）が、
     赤字ブロックの外（通常の文）に残っていない

終了コード: 全検査が合格なら 0、不合格があれば 1。
"""

import argparse
import bisect
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

RED_BRACE_OPEN = "{\\color{red}"
RED_CELL_OPEN = "\\textcolor{red}"
XCOLOR_LINE = "\\usepackage{xcolor}"
V3_START = "% <<V3新設小節:開始>>"
V3_END = "% <<V3新設小節:終了>>"

# 2026-11-15 追加（PDF 表示の修正）: 赤字にできないレイアウト修正（TikZ のキー名など、見える文章のない変更）用のブロック。
#   % [LAYOUT-FIX 開始] YYYY-MM-DD HH:MM 理由
#   % 修正前: 元のコード（1 行ごとに 1 行。複数行可）
#   修正後のコード
#   % [LAYOUT-FIX 終了]
# T10 が、日時・修正前の存在・修正前が原稿に存在することを検査し、T4 は修正前のコードに戻して照合する。
LAYOUT_RE = re.compile(
    r"^% \[LAYOUT-FIX 開始\][^\n]*\n((?:%[^\n]*\n)+)(.*?)^% \[LAYOUT-FIX 終了\][^\n]*\n",
    re.S | re.M,
)
LAYOUT_TS = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")


def layout_old(comment_block):
    """レイアウト修正ブロックの『% 修正前:』行をつなげた、元のコード。"""
    olds = []
    for ln in comment_block.split("\n"):
        m = re.match(r"%\s*修正前:(.*)$", ln)
        if m:
            olds.append(m.group(1))
    return "\n".join(olds)
NEW_INSERT = "（新規挿入）"
CITATION = "% 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）"
# 2026-11-16 追加: GPU 追加検証（gpu_verification_runs/）の保存結果を出典とする数値の注記も、出典注記として認める（review.md 由来ではない数値用）
CITATION_GPU = "% 出典: gpu_verification_runs/"
DATE_RE = re.compile(r"^\s*%\s*修正日時:\s*\d{4}-\d{2}-\d{2} \d{2}:\d{2}\s*$")
BEFORE_RE = re.compile(r"^\s*%\s*修正前:\s?(.*)$")

# T7: review.md にだけあり、リポジトリ内の .tex / tables/ で確認できない数値（明示リスト）。
# それ以外の小数は、本体（修正前）と tables/*.tex に現れれば確認済みとする。
EXPLICIT_UNVERIFIED = {
    "41.4", "76.9", "0.880", "0.911", "0.441", "0.442", "0.543", "0.927",
    "0.483", "0.940", "0.153", "0.432", "52.9", "4.7", "9.6", "2.8",
    "0.571", "0.957", "0.069", "0.143", "0.00129", "0.00017", "0.0055",
    "0.072", "0.085", "6.590", "0.00212", "0.0216", "0.0031", "0.0033",
    "0.039", "0.329", "0.519", "34%", "67%", "96種類", "12種類",
}
NUM_RE = re.compile(r"(?<![A-Za-z0-9_.])\d+(?:\.\d+)?%?")
UNVERIFIED_PATTERNS = [r"10\^\{-3\}", r"10\^\{−3\}", r"10⁻³"]

# T8 (a): 追加解析を述べる語（これを含む赤字ブロックには事後・感度・探索の標示が必要）
ANALYSIS_KW = [
    "代替スコア", "感情カテゴリー", "ドメイン統制", "Writer統制", "Writerの変化", "偏相関", "陽性対照",
    "Self→Self", "Self\\to Self", "cosine", "Mahalanobis", "96種類", "12種類",
    "標準化", "感度", "探索的", "off-manifold", "分布外",
]
ANALYSIS_LABELS = ["事後解析", "感度分析", "探索的"]

# T8 (b): 未実施の解析の語、実施済みと読める動詞、否定語
UNRUN_KW = [
    "残り4モデル", "残りの4モデル", "自由生成", "絶対状態置換", "方向ベクトルの再推定",
    "方向ベクトルを再推定", "より大きいモデル", "完全な状態置換",
]
DONE_VERB = ["実施した", "実施済み", "実施し", "行った", "完了した", "検証した", "確認した", "評価した", "得られた", "示した"]
NEG_WORDS = ["未", "ない", "なし", "今後", "課題", "限定", "せず", "できない", "していない", "行わない"]

# T9: 削除対象の語句（赤字ブロックの外に残っていてはならない）
T9_PATTERNS = [
    r"中間的な説明を支持する",
    r"機構的基盤を与える",
    r"mechanistic\s*foundation\s*を提供",
    r"完全に独立した(?:機構|mechanism)",
    # 2026-11-14 追加（Build and Test）: 付録 A の「mechanistic foundationを与える」を検出できなかったため
    r"mechanistic\s*foundation",
    r"機構的基盤",
]


def ws(s):
    """空白を全て除いた文字列（改行位置や字下げの違いを無視して比較するため）。"""
    return re.sub(r"\s+", "", s)


def comment_mask(text):
    """各文字が LaTeX のコメント（未エスケープの % 以降）に入るかを返す。"""
    mask = [False] * len(text)
    n = len(text)
    line_start = 0
    while line_start < n:
        line_end = text.find("\n", line_start)
        if line_end == -1:
            line_end = n
        j = line_start
        in_comment = False
        while j < line_end:
            if in_comment:
                mask[j] = True
                j += 1
                continue
            ch = text[j]
            if ch == "\\":
                j += 2
                continue
            if ch == "%":
                in_comment = True
                mask[j] = True
            j += 1
        line_start = line_end + 1
    return mask


def code_of(text, mask):
    """コメントを空白に置き換えたテキスト（位置は元のテキストと一致する）。"""
    return "".join(" " if mask[k] else text[k] for k in range(len(text)))


class LineIndex:
    def __init__(self, text):
        self.starts = [0]
        for m in re.finditer("\n", text):
            self.starts.append(m.end())

    def of(self, pos):
        return bisect.bisect_right(self.starts, pos)


def match_brace(text, mask, j, depth):
    """j から走査し、depth が 0 になる '}' の位置を返す。無ければ None。"""
    while j < len(text):
        if mask[j]:
            j += 1
            continue
        ch = text[j]
        if ch == "\\":
            j += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return None


def line_start_of(text, pos):
    return text.rfind("\n", 0, pos) + 1


def header_start(text, s):
    """位置 s の行の直前に続くコメント行の先頭位置（表セルの修正日時・修正前コメント用）。"""
    hs = line_start_of(text, s)
    while hs > 0:
        prev = line_start_of(text, hs - 1)
        if text[prev:hs].lstrip().startswith("%"):
            hs = prev
        else:
            break
    return hs


def find_blocks(text, mask):
    """赤字ブロックの一覧 [{kind, s, e, hs, inner}] と、閉じていないブロックのエラーを返す。

    s, e: 赤字の本体の開始・終了位置（e は閉じ括弧の位置）。
    hs: 修正日時・修正前コメントを含む先頭位置（段落中の赤字では s と同じ）。
    inner: 括弧の中身（修正後の文章とコメント）。
    """
    blocks, errors = [], []
    # (a) 段落中の赤字ブロック
    pos = 0
    while True:
        i = text.find(RED_BRACE_OPEN, pos)
        if i == -1:
            break
        pos = i + 1
        if mask[i]:
            continue
        e = match_brace(text, mask, i + 1, 1)
        if e is None:
            errors.append(("brace", i))
            continue
        blocks.append({"kind": "brace", "s": i, "e": e, "hs": i, "inner": text[i + len(RED_BRACE_OPEN):e]})
    # (b) 表セルの赤字（\textcolor{red}{...}）
    pos = 0
    while True:
        i = text.find(RED_CELL_OPEN, pos)
        if i == -1:
            break
        pos = i + 1
        if mask[i]:
            continue
        open_idx = i + len(RED_CELL_OPEN)
        if open_idx >= len(text) or text[open_idx] != "{":
            errors.append(("cell", i))
            continue
        e = match_brace(text, mask, open_idx + 1, 1)
        if e is None:
            errors.append(("cell", i))
            continue
        blocks.append({"kind": "cell", "s": i, "e": e, "hs": header_start(text, i),
                       "inner": text[open_idx + 1:e]})
    blocks.sort(key=lambda b: b["s"])
    # 2026-11-15 追加: 別の赤字ブロックの中に完全に含まれる赤字（例: 赤字ブロック内の図の \caption を
    # \textcolor{red} で囲んだもの）は、外側のブロックが検査と T4 の復元を担うため、独立には数えない。
    outer = []
    for b in blocks:
        if any(o["s"] < b["s"] and b["e"] < o["e"] for o in blocks if o is not b):
            continue
        outer.append(b)
    blocks = outer
    return blocks, errors


def comment_lines(raw):
    return [ln for ln in raw.split("\n") if ln.lstrip().startswith("%")]


def old_text_of(raw):
    """「% 修正前:」の内容（続く % 行を含む）を返す。無ければ None。"""
    lines = raw.split("\n")
    for idx, ln in enumerate(lines):
        m = BEFORE_RE.match(ln)
        if m:
            parts = [m.group(1)]
            for nxt in lines[idx + 1:]:
                s = nxt.lstrip()
                if not s.startswith("%") or DATE_RE.match(nxt) or BEFORE_RE.match(nxt):
                    break
                cont = s[1:]
                if cont.startswith(" "):
                    cont = cont[1:]
                parts.append(cont)
            return "\n".join(parts)
    return None


def body_of(inner):
    """赤字の本文（コメント行を除いた修正後の文章）。"""
    return "\n".join(ln for ln in inner.split("\n") if not ln.lstrip().startswith("%"))


def labels_and_refs(main_text, base_dir):
    """本体と \\input 先の \\label、本体の参照（\\ref 系）を集める。"""
    code = code_of(main_text, comment_mask(main_text))
    labels = list(re.findall(r"\\label\{([^}]+)\}", code))
    refs = []
    for m in re.finditer(r"\\(?:ref|eqref|autoref|cref|Cref|pageref)\{([^}]+)\}", code):
        refs.extend(x.strip() for x in m.group(1).split(","))
    missing_inputs = []
    for m in re.finditer(r"\\input\{([^}]+)\}", code):
        rel = m.group(1).strip()
        path = os.path.join(base_dir, rel if os.path.splitext(rel)[1] else rel + ".tex")
        if not os.path.exists(path):
            missing_inputs.append(rel)
            continue
        with open(path, encoding="utf-8") as f:
            sub = f.read()
        labels.extend(re.findall(r"\\label\{([^}]+)\}", code_of(sub, comment_mask(sub))))
    return labels, refs, missing_inputs


def corpus_numbers(base_dir, before_text):
    """確認に使う repo 内の数値（修正前の本体 + tables/*.tex）。"""
    texts = [code_of(before_text, comment_mask(before_text))]
    tdir = os.path.join(base_dir, "tables")
    if os.path.isdir(tdir):
        for name in sorted(os.listdir(tdir)):
            if name.endswith(".tex"):
                with open(os.path.join(tdir, name), encoding="utf-8", errors="replace") as f:
                    texts.append(f.read())
    return set(NUM_RE.findall("\n".join(texts)))


def first_mismatch(a, b):
    n = min(len(a), len(b))
    for k in range(n):
        if a[k] != b[k]:
            return k
    return n if len(a) != len(b) else None


def ws_line_map(text):
    """空白を除いた各文字が、元のテキストの何行目にあるかの対応表。"""
    result, line = [], 1
    for ch in text:
        if ch == "\n":
            line += 1
            continue
        if ch.isspace():
            continue
        result.append(line)
    return result


def main():
    ap = argparse.ArgumentParser(description="査読対応改訂の静的検証")
    ap.add_argument("--after", required=True, help="修正後の .tex")
    ap.add_argument("--before", required=True, help="修正前の .tex")
    ap.add_argument("--base-dir", default=None,
                    help="\\input と tables/ の基準ディレクトリ（省略時は --after の場所）")
    args = ap.parse_args()

    with open(args.after, encoding="utf-8") as f:
        after = f.read()
    with open(args.before, encoding="utf-8") as f:
        before = f.read()
    base_dir = os.path.abspath(args.base_dir) if args.base_dir else os.path.dirname(os.path.abspath(args.after))

    results = []  # (id, ok, detail lines)

    def report(tid, ok, details):
        results.append((tid, ok, details))

    mask = comment_mask(after)
    code = code_of(after, mask)
    lines_after = LineIndex(after)
    blocks, open_errors = find_blocks(after, mask)
    before_code = code_of(before, comment_mask(before))
    n_brace = sum(1 for b in blocks if b["kind"] == "brace")
    n_cell = sum(1 for b in blocks if b["kind"] == "cell")

    # ---- T1: 波括弧の対応と、環境をまたがないこと ----
    t1 = []
    for kind, pos in open_errors:
        t1.append(f"行 {lines_after.of(pos)}: 赤字ブロック（{kind}）が閉じていない")
    n_color = len(re.findall(re.escape("\\color{red}"), code))
    if n_color != n_brace:
        t1.append(f"\\color{{red}} の出現 {n_color} 件と段落中の赤字ブロック {n_brace} 件が一致しない")
    tc_pos = [m.start() for m in re.finditer(re.escape(RED_CELL_OPEN), code)]
    n_tc = len(tc_pos)
    # 2026-11-15 追加: 別の赤字ブロックの中に含まれる \textcolor{red}（図の \caption など）は入れ子として数える
    n_nested = sum(1 for q in tc_pos if any(o["s"] < q < o["e"] for o in blocks))
    if n_tc != n_cell + n_nested:
        t1.append(f"\\textcolor{{red}} の出現 {n_tc} 件と表セルの赤字 {n_cell} 件＋入れ子 {n_nested} 件が一致しない")
    events = []
    for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", code):
        events.append((m.start(), 0, m.group(1), m.group(2)))
    for k, b in enumerate(blocks):
        events.append((b["s"], 1, "open", k))
        events.append((b["e"], 2, "close", k))
    events.sort(key=lambda x: (x[0], x[1]))
    stack, snap = [], {}
    for pos, kind, a, b in events:
        if kind == 0:
            if a == "begin":
                stack.append(b)
            elif stack and stack[-1] == b:
                stack.pop()
            else:
                t1.append(f"行 {lines_after.of(pos)}: \\end{{{b}}} の対応する \\begin がない")
        elif kind == 1:
            snap[b] = list(stack)
        else:
            if snap.get(b) != stack:
                t1.append(f"行 {lines_after.of(blocks[b]['s'])}: 赤字ブロックが環境の \\begin/\\end をまたいでいる")
    report("T1", not t1, t1 or [f"赤字ブロック {len(blocks)} 件（段落 {n_brace} 件、表セル {n_cell} 件）: 波括弧の対応と環境のまたぎを確認"])

    # ---- T2: 修正日時と修正前コメント ----
    t2, olds = [], []
    for b in blocks:
        raw = after[b["hs"]:b["e"] + 1]
        ln = lines_after.of(b["s"])
        if not any(DATE_RE.match(c) for c in comment_lines(raw)):
            t2.append(f"行 {ln}: 修正日時（% 修正日時: YYYY-MM-DD HH:MM）がない")
        old = old_text_of(raw)
        if old is None:
            t2.append(f"行 {ln}: 修正前コメント（% 修正前:）がない")
        olds.append(old)
    n_new = sum(1 for o in olds if o == NEW_INSERT)
    report("T2", not t2, t2 or [f"赤字ブロック {len(blocks)} 件すべてに修正日時と修正前コメントがある（新規挿入 {n_new} 件）"])

    # ---- T3: 修正前コメントが修正前の原稿に存在する ----
    before_ws = ws(before)
    t3 = []
    for b, old in zip(blocks, olds):
        if old is None or old == NEW_INSERT:
            continue
        o = ws(old)
        if not o:
            t3.append(f"行 {lines_after.of(b['s'])}: 修正前コメントが空")
        elif o not in before_ws:
            t3.append(f"行 {lines_after.of(b['s'])}: 修正前コメントの内容が修正前の原稿に見つからない（先頭: {old[:40]}）")
    report("T3", not t3, t3 or ["修正前コメントはすべて修正前の原稿に存在する"])

    # ---- T4: 修正前後の差分が許された範囲だけか ----
    parts, prev = [], 0
    for b, old in zip(blocks, olds):
        parts.append(after[prev:b["hs"]])
        parts.append("" if (old is None or old == NEW_INSERT) else old)
        prev = b["e"] + 1
    parts.append(after[prev:])
    rev = "".join(parts)
    xc_after = sum(1 for ln in after.split("\n") if ln == XCOLOR_LINE)
    xc_before = sum(1 for ln in before.split("\n") if ln == XCOLOR_LINE)
    xc_added = xc_after - xc_before
    if xc_added > 0:
        rlines = rev.split("\n")
        del rlines[rlines.index(XCOLOR_LINE)]
        rev = "\n".join(rlines)
    rev = re.sub(re.escape(V3_START) + r".*?" + re.escape(V3_END) + r"\n?", "", rev, flags=re.S)
    rev = LAYOUT_RE.sub(lambda m: layout_old(m.group(1)) + "\n", rev)
    rev_ws = ws(rev)
    t4 = []
    k = first_mismatch(rev_ws, before_ws)
    if k is not None:
        bmap = ws_line_map(before)
        line_no = bmap[k] if k < len(bmap) else "末尾"
        t4.append(f"修正前の原稿と一致しない箇所あり（修正前の行 {line_no} 付近）")
        t4.append(f"  修正前: {before_ws[k:k + 50]}")
        t4.append(f"  修正後を戻した結果: {rev_ws[k:k + 50]}")
    else:
        t4.append(f"赤字ブロック {len(blocks)} 件、xcolor 追加行 {xc_added} 件、V3 新設小節を除いて修正前と一致")
    report("T4", k is None, t4)

    # ---- T5: 参照の定義と重複ラベル ----
    lab_a, ref_a, miss_a = labels_and_refs(after, base_dir)
    lab_b, ref_b, miss_b = labels_and_refs(before, base_dir)
    set_a = set(lab_a)
    undefined = sorted({r for r in ref_a if r not in set_a})
    dup_a = {l for l in lab_a if lab_a.count(l) > 1}
    dup_b = {l for l in lab_b if lab_b.count(l) > 1}
    new_dup = sorted(dup_a - dup_b)
    t5 = []
    if undefined:
        t5.append("未定義の参照: " + ", ".join(undefined))
    if new_dup:
        t5.append("新たに重複したラベル: " + ", ".join(new_dup))
    if miss_a:
        t5.append("読み込めない \\input: " + ", ".join(miss_a))
    summary = f"参照 {len(ref_a)} 件、ラベル {len(set_a)} 種。未定義 {len(undefined)} 件、新たな重複 {len(new_dup)} 件"
    report("T5", not undefined and not new_dup and not miss_a, t5 + [summary] if t5 else [summary])

    # ---- T6: xcolor の読み込み ----
    m6 = re.search(r"\\usepackage(?:\[[^\]]*\])?\{xcolor\}", code)
    begin_doc = code.find("\\begin{document}")
    ok6 = bool(m6) and begin_doc != -1 and m6.start() < begin_doc
    where = f"行 {lines_after.of(m6.start())}" if m6 else "無い"
    report("T6", ok6, [f"\\usepackage{{xcolor}}: {where}（\\begin{{document}} より前: {'はい' if ok6 else 'いいえ'}）"])

    # ---- T7: 未確認数値の注記 ----
    corpus = corpus_numbers(base_dir, before)
    t7, flagged_total = [], 0
    for b in blocks:
        raw = after[b["hs"]:b["e"] + 1]
        body = body_of(b["inner"])
        tokens = set(NUM_RE.findall(body))
        flags = {t for t in tokens if t in EXPLICIT_UNVERIFIED or (("." in t or "%" in t) and t not in corpus)}
        flags |= {e for e in EXPLICIT_UNVERIFIED if not re.fullmatch(r"[\d.%]+", e) and e in body}
        flags |= {p for p in UNVERIFIED_PATTERNS if re.search(p, body)}
        if flags:
            flagged_total += 1
            if CITATION not in raw and not any(l.lstrip().startswith(CITATION_GPU) for l in raw.split("\n")):
                t7.append(f"行 {lines_after.of(b['s'])}: 未確認の数値 {sorted(flags)} を含むが出典注記がない")
    report("T7", not t7, t7 or [f"未確認の数値を含む赤字ブロック {flagged_total} 件すべてに出典注記がある"])

    # ---- T8: 追加解析の標示と、未実施の解析の記述 ----
    t8 = []
    for b in blocks:
        body = body_of(b["inner"])
        ln = lines_after.of(b["s"])
        if any(k2 in body for k2 in ANALYSIS_KW) and not any(lb in body for lb in ANALYSIS_LABELS):
            t8.append(f"行 {ln}: 追加解析の語があるが「事後解析」「感度分析」「探索的」の標示がない")
        for sent in re.split(r"[。\n]", body):
            if not sent.strip():
                continue
            if any(k2 in sent for k2 in UNRUN_KW) and any(v in sent for v in DONE_VERB) \
                    and not any(n in sent for n in NEG_WORDS):
                t8.append(f"行 {ln}: 未実施の解析を実施済みと読める文: {sent.strip()[:60]}")
    report("T8", not t8, t8 or ["追加解析の標示と、未実施解析の記述を確認（語句検査）"])

    # ---- T9: 整合性の語句が赤字ブロックの外に残っていないか ----
    outside = list(code)
    for b in blocks:
        for k2 in range(b["hs"], b["e"] + 1):
            outside[k2] = " "
    outside_text = "".join(outside)
    t9 = []
    for pat in T9_PATTERNS:
        for m in re.finditer(pat, outside_text):
            t9.append(f"行 {lines_after.of(m.start())}: 赤字ブロックの外に残る語句 「{m.group(0)}」")
    report("T9", not t9, t9 or ["整合性の語句は赤字ブロックの外に残っていない"])

    # ---- T10: レイアウト修正ブロック（赤字にできない修正）----
    t10 = []
    n_layout = 0
    for m in LAYOUT_RE.finditer(after):
        n_layout += 1
        ln = lines_after.of(m.start())
        head = after[m.start():after.index("\n", m.start())]
        if not LAYOUT_TS.search(head):
            t10.append(f"行 {ln}: レイアウト修正ブロックに日時（YYYY-MM-DD HH:MM）がない")
        old = layout_old(m.group(1))
        if not ws(old):
            t10.append(f"行 {ln}: 修正前のコードがない")
        elif ws(old) not in before_ws:
            t10.append(f"行 {ln}: 修正前のコードが修正前の原稿に見つからない（先頭: {old[:40]}）")
        if not ws(m.group(2)):
            t10.append(f"行 {ln}: 修正後のコードがない")
    report("T10", not t10, t10 or [f"レイアウト修正ブロック {n_layout} 件: 日時・修正前のコードがあり、修正前の原稿に存在する"])

    # ---- 出力 ----
    print(f"対象: {args.after}")
    print(f"基準: {args.before}")
    print(f"改行数（wc -l 相当）: 修正後 {after.count(chr(10))} / 修正前 {before.count(chr(10))}")
    print(f"赤字ブロック数: {len(blocks)}（段落中 {n_brace}、表セル {n_cell}、新規挿入 {n_new}）")
    print("")
    all_ok = True
    for tid, ok, details in results:
        all_ok = all_ok and ok
        print(f"{tid} {'合格' if ok else '不合格'}")
        for d in details:
            print(f"    {d}")
    print("")
    print("総合: " + ("合格" if all_ok else "不合格"))
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
