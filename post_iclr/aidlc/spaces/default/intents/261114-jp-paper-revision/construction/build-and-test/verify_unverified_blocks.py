"""未確認数値を含む赤字ブロックの一覧と、T8 の再評価（読み取り専用）。

static_check.py の関数を読み込み、判定基準は変更せずに、次の 3 点を独立に調べる。
  1. 未確認数値（review.md にしかない数値）を含む赤字ブロックの一覧と、出典注記・事後解析等の標示の有無
  2. 未確認数値が、出典注記のない場所（赤字ブロックの外）に出ていないか
  3. 本文の見出し（\\section / \\subsection）の一覧（過大な主張の点検用）
原稿は書き換えない。標準ライブラリだけを使う。
"""
import importlib.util
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
CG = os.path.join(os.path.dirname(BASE), "code-generation")
spec = importlib.util.spec_from_file_location("static_check", os.path.join(CG, "static_check.py"))
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

after_path = sys.argv[1]
before_path = sys.argv[2]
base_dir = os.path.abspath(sys.argv[3])
after = open(after_path, encoding="utf-8").read()
before = open(before_path, encoding="utf-8").read()

mask = sc.comment_mask(after)
blocks, errs = sc.find_blocks(after, mask)
lines = sc.LineIndex(after)
corpus = sc.corpus_numbers(base_dir, before)

LABELS = sc.ANALYSIS_LABELS
rows = []
for b in blocks:
    raw = after[b["hs"]:b["e"] + 1]
    body = sc.body_of(b["inner"])
    toks = set(sc.NUM_RE.findall(body))
    explicit = sorted(t for t in toks if t in sc.EXPLICIT_UNVERIFIED)
    notin = sorted(t for t in toks if ("." in t or "%" in t) and t not in corpus and t not in sc.EXPLICIT_UNVERIFIED)
    extra = [p for p in sc.UNVERIFIED_PATTERNS if re.search(p, body)]
    if explicit or notin or extra:
        rows.append({
            "line": lines.of(b["s"]),
            "kind": b["kind"],
            "explicit": explicit,
            "notin": notin,
            "extra": extra,
            "cited": sc.CITATION in raw,
            "labeled": [lb for lb in LABELS if lb in body],
        })

print(f"未確認数値を含む赤字ブロック: {len(rows)} 件")
bad_cite = [r for r in rows if not r["cited"]]
bad_label = [r for r in rows if not r["labeled"]]
for r in rows:
    print(f"- 行{r['line']} [{r['kind']}] 注記={'あり' if r['cited'] else 'なし'} "
          f"標示={','.join(r['labeled']) or 'なし'} 明示={r['explicit']} 表にない小数={r['notin']} {r['extra']}")
print(f"出典注記なし: {len(bad_cite)} 件 / 事後解析・感度分析・探索的の標示なし: {len(bad_label)} 件（T8 より厳しい基準）")

# 赤字ブロックの外に出ている明示リストの数値
code = sc.code_of(after, mask)
inside = [(b["s"], b["e"]) for b in blocks]
outside_hits = []
for m in sc.NUM_RE.finditer(code):
    t = m.group(0)
    if t in sc.EXPLICIT_UNVERIFIED and len(t) >= 4:
        pos = m.start()
        if not any(s <= pos <= e for s, e in inside):
            outside_hits.append((lines.of(pos), t))
print("赤字ブロックの外に出ている明示リストの数値:", outside_hits[:20] or "なし")

print("--- 見出し（\\section / \\subsection、先頭 400 行以内の本文）---")
for i, ln in enumerate(after.split("\n"), 1):
    if i > 500:
        break
    if re.match(r"\s*\\(sub)*section\*?\{", ln):
        print(f"{i}: {ln.strip()[:100]}")
