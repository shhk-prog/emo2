#!/usr/bin/env python3
"""日本語原稿の赤字ブロック（修正）から、著者が英訳するための対応表を作る。読み取りのみ。英語原稿は変更しない。
出力: translation_correspondence_table.csv（Excel 用 UTF-8 BOM）と translation_correspondence_table.md（行ごとのチェックリスト）。"""
import csv, re, sys
from pathlib import Path
REPO = Path("/mnt/nas/home/hiromi/src/emo2")
JP = REPO / "iclr2027/ICLR_2027/iclr2027_conference_JP.tex"
EN = REPO / "iclr2027/ICLR_2027/iclr2027_conference.tex"
OLD = REPO / "docs/jp_paper_revision/revision_correspondence_table.csv"
OUT = Path(__file__).parent
jp = JP.read_text(encoding="utf-8"); en = EN.read_text(encoding="utf-8")
jl, el = jp.split("\n"), en.split("\n")
norm = lambda s: re.sub(r"\s+", "", s)

# --- 見出しとラベルの索引（JP・EN）
def index(lines):
    heads, labels = [], []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("%"): continue
        for m in re.finditer(r"\\(section|subsection|subsubsection)\*?(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}", l):
            heads.append((i + 1, m.group(1), re.sub(r"\\textcolor\{red\}\{([^}]*)\}", r"\1", m.group(2))))
        for m in re.finditer(r"\\label\{([^}]+)\}", l): labels.append((i + 1, m.group(1)))
    return heads, labels
jh, jlab = index(jl); eh, elab = index(el)
en_label_line = {n: ln for ln, n in elab}
def prev(lst, ln, key=0):
    r = None
    for it in lst:
        if it[0] <= ln: r = it
        else: break
    return r
def en_head_before(ln):
    h = prev(eh, ln); return f"{h[1]} 「{h[2]}」（英語版 {h[0]} 行）" if h else "（見出し不明）"

# --- 赤字ブロックの抽出（最上位。静的検証 T1 と同じ数え方）
def blocks():
    out = []
    for pat, kind in ((r"\{\\color\{red\}", "段落"), (r"\\textcolor\{red\}\{", "表セル・見出し")):
        for m in re.finditer(pat, jp):
            ls = jp.rfind("\n", 0, m.start()) + 1
            if jp[ls:m.start()].lstrip().startswith("%"): continue
            j = m.end(); d = 1; k = j
            while d and k < len(jp):
                c = jp[k]
                if c == "{" and jp[k - 1] != "\\": d += 1
                elif c == "}" and jp[k - 1] != "\\": d -= 1
                k += 1
            out.append((m.start(), k, kind, jp[j:k - 1], jp.count("\n", 0, m.start()) + 1))
    out.sort(); top = []; end = -1
    for b in out:
        if b[0] >= end: top.append(b); end = b[1]
    return top
def parse(inner):
    rows = inner.split("\n"); meta = {"日時": "", "対応": [], "出典": [], "修正前": [], "履歴": [], "注": []}; body = []; mode = None
    for r in rows:
        s = r.strip()
        if s.startswith("%"):
            t = s[1:].strip()
            if t.startswith("修正日時:"): meta["日時"] = t.split(":", 1)[1].strip(); mode = None
            elif t.startswith("対応:"): meta["対応"].append(t[3:].strip()); mode = "対応"
            elif t.startswith(("出典:", "根拠:")): meta["出典"].append(t); mode = "出典"
            elif t.startswith("修正前:"): meta["修正前"].append(t[4:].strip()); mode = "修正前"
            elif t.startswith("注:"): meta["注"].append(t); mode = "注"
            elif re.match(r"20\d\d-\d\d-\d\d \d\d:\d\d 版", t): meta["履歴"].append(t); mode = "履歴"
            elif mode == "修正前": meta["修正前"].append(t)
            elif mode in ("対応", "出典", "注", "履歴"): meta[mode].append(t)
        else:
            mode = None
            if s: body.append(r)
    return meta, "\n".join(body).strip()

# --- 旧対応表の ID
old = {}
if OLD.exists():
    for r in csv.DictReader(open(OLD, encoding="utf-8")): old[norm(r["修正後(訂正文)"])[:40]] = r["ID"]

# --- 規則
def prio(meta, body, ln):
    t = " ".join(meta["対応"]) + body
    nums = re.search(r"0\.0055|0\.0053|5\.4|0\.328|6\.590|0\.0019|L6|L3", body)
    if re.search(r"撤回|誤記|訂正|機構的基盤|中間的", t) or nums or re.search(r"修正(01|06|08|11|12|15|17|20|29)\b", t): return "P1（結論・数値・撤回）"
    if re.search(r"修正(0\d|1\d|2\d|3[01])", t): return "P2（既回答の約束の反映）"
    return "P3（体裁・補足）"
def answered(meta):
    t = " ".join(meta["対応"] + meta["履歴"])
    if re.search(r"3f3c335b|04f3b2fc|34161e80|6c90ec3d|5ec86633", t): return "追加回答（回答案あり。未投稿）"
    return "既回答（2026-11-14 に回答済みの修正の約束）"
NOTES = [
    (r"H200|H100|GPU", "GPU の記述: 元の実験 A の GPU は個別未確認。『元の実験は H200（または H100）』と断定して訳さない。『主に H200、一部 H100 系』は研究全体の説明に限る。"),
    (r"0\.0055|0\.0053|L6|L3", "0.0055（元の実験 A）・0.0053（追加検証 C）・L6（B）は別の実験の値。機械的に統一しない。数値と層を原文のまま写す。"),
    (r"Self→Self|Self\\to|5\.4\\times|陽性対照", "Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。"),
    (r"事後|post hoc|探索的", "『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。"),
    (r"断定|主張しない|示さない|確立", "否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。"),
    (r"token|トークン|Softmax|温度", "スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。"),
    (r"候補のトークン長|全候補のトークン長", "候補長の同一性: 確認した範囲は Behavioral・V2・V3（トークナイザのみ）。V1 は未確認。『全候補で等しい』と一般化して訳さない。"),
    (r"Reader|Self|Writer", "Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。"),
]
def notes(body):
    return " / ".join(n for p, n in NOTES if re.search(p, body)) or "数値・否定語・限定語を原文どおり保つ。"
def who(meta):
    t = " ".join(meta["対応"]); t = re.sub(r"20\d\d-\d\d-\d\d \d\d:\d\d 追記:[^。]*。?", "", t); t = re.sub(r"20\d\d-\d\d-\d\d \d\d:\d\d 再訂正（[^）]*）:[^。]*。?", lambda m: m.group(0), t)
    m = re.match(r"^(.*?)（(review\.md[^）]*)）(.*)$", t)
    if m: return (m.group(1).strip(), (m.group(2) + " " + m.group(3)).strip()[:300])
    return (t[:120].strip(), t[120:420].strip() or t[:300])
def numsrc(meta):
    s = " ".join(meta["出典"])
    return s if s else "（出典コメントなし。本文・tables/ の既存の数値）"

rows = []
for s, e, kind, inner, ln in blocks():
    meta, body = parse(inner)
    lab = prev(jlab, ln); hd = prev(jh, ln)
    # 英語の位置: 同じラベル → 無ければ直前のラベルをさかのぼる
    en_pos, en_note = "", ""
    cand = [l for l in jlab if l[0] <= ln][::-1]
    for ll, name in cand[:40]:
        if name in en_label_line:
            el_ln = en_label_line[name]
            exact = (name == lab[1]) if lab else False
            en_pos = f"ラベル {name}（英語版 {el_ln} 行）／{en_head_before(el_ln)}"
            en_note = "" if exact else f"（日本語の直前のラベル `{lab[1] if lab else '?'}` は英語版にない。近くのラベル `{name}` から探す）"
            break
    first_sec = jh[0][0] if jh else 10**9
    if ln < first_sec:
        ab = [i + 1 for i, l in enumerate(el) if "\\begin{abstract}" in l]
        en_pos = f"Abstract（英語版 {ab[0] if ab else '?'} 行付近。日本語の本文冒頭＝Abstract）"; en_note = ""
    if not en_pos: en_pos = "（対応するラベルなし。節見出しで探す）"
    if lab and lab[1] not in en_label_line: en_note += " 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】"
    old_id = old.get(norm(body)[:40], "")
    rows.append(dict(
        行=ln, 区分=kind, 優先度=prio(meta, body, ln), 査読者=who(meta)[0], 回答=answered(meta),
        JP位置=f"{jp.count(chr(10),0,s)+1} 行／{hd[1]+'「'+hd[2]+'」' if hd else '見出し不明'}／直前のラベル {lab[1] if lab else 'なし'}",
        修正前=" ".join(meta["修正前"]).strip() or "（記録なし）", 修正後=body, 修正日時=meta["日時"],
        理由=who(meta)[1], 英語位置=en_pos + en_note, 英訳注意=notes(body), 数値出典=numsrc(meta),
        旧ID=old_id, 履歴=" ".join(meta["履歴"])[:300], 済="□"))
order = {"P1": 0, "P2": 1, "P3": 2}
rows.sort(key=lambda r: (order[r["優先度"][:2]], r["行"]))
for i, r in enumerate(rows, 1): r["No"] = f"{r['優先度'][:2]}-{i:03d}"
cols = ["No", "優先度", "査読者", "回答", "JP位置", "修正前", "修正後", "理由", "英語位置", "英訳注意", "数値出典", "旧ID", "履歴", "修正日時", "済"]
with open(OUT / "translation_correspondence_table.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["No", "優先度", "査読者ID・指摘番号", "既回答／追加回答", "日本語原稿の節・行・ラベル", "修正前の日本語", "修正後の日本語", "修正理由", "対応する英語原稿の節・ラベル", "英訳時の注意事項", "数値の出典", "旧対応表 ID", "訂正の履歴（旧文）", "修正日時", "翻訳済み"])
    for r in rows: w.writerow([r[c] for c in cols])
md = ["# 日本語原稿の修正 → 英語原稿への反映の対応表（著者の英訳用）\n",
      f"Written for: 日本語原稿の修正を英訳して英語版に反映する著者。**英訳本文は含まない。英語原稿は変更していない。** 生成: `translation_handoff/build_translation_table.py`（日本語原稿 `iclr2027_conference_JP.tex` の赤字ブロック {len(rows)} 件から自動生成。再生成可能）。\n",
      "使い方: 上から順（P1→P2→P3）に処理し、各項目の『済』を ☑ にする。同じ内容は CSV（`translation_correspondence_table.csv`、Excel で開ける）にもある。英語版の位置は、日本語と英語で共通のラベルから推定した（共通ラベル 93 件）。**位置は目安。英語版の該当文は、修正前の日本語に対応する英文を探して確認する。**\n",
      "優先度: **P1**＝結論・数値・主張の撤回・GPU/再現性の記述（査読への回答で明示したもの）、**P2**＝既回答で『修正する』と約束した内容の反映、**P3**＝体裁・補足。\n"]
cur = None
for r in rows:
    p = r["優先度"]
    if p != cur: md.append(f"\n## {p}\n"); cur = p
    md.append(f"### □ {r['No']}｜日本語 {r['行']} 行｜{r['回答']}\n")
    md.append(f"- **査読者・指摘**: {r['査読者']}")
    md.append(f"- **日本語の位置**: {r['JP位置']}")
    md.append(f"- **英語版の位置**: {r['英語位置']}")
    md.append(f"- **修正前の日本語**: {r['修正前']}")
    md.append(f"- **修正後の日本語**: {r['修正後']}")
    md.append(f"- **修正理由**: {r['理由']}")
    md.append(f"- **英訳時の注意**: {r['英訳注意']}")
    md.append(f"- **数値の出典**: {r['数値出典']}")
    if r["履歴"]: md.append(f"- **訂正の履歴（旧文）**: {r['履歴']}")
    if r["旧ID"]: md.append(f"- 旧対応表 ID: {r['旧ID']}（`revision_correspondence_table.md`）")
    md.append(f"- 修正日時: {r['修正日時']}\n")
(OUT / "translation_correspondence_table.md").write_text("\n".join(md), encoding="utf-8")
import collections
print(len(rows), collections.Counter(r["優先度"][:2] for r in rows), collections.Counter(r["回答"][:2] for r in rows))
print("英語位置なし:", sum(1 for r in rows if "ラベルなし" in r["英語位置"]), "／英語版に無いラベル:", sum(1 for r in rows if "新規に追加" in r["英語位置"]))
