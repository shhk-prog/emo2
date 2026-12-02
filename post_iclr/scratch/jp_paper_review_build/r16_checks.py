"""第 16 回（Step 12）: move_log.md の代替検査と赤字履歴の整合確認。読み取りのみ。"""
import re
from pathlib import Path
tex = Path("iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex").read_text().split("\n")
frz = Path("iclr2027/ICLR_2027/iclr2027_conference_JP.tex").read_text().split("\n")
log = Path("docs/jp_paper_review/move_log.md").read_text()

# 1. move_log の代替検査: 原稿のコメントにある MV-ID が move_log にあるか、move_log の各行に空欄が無いか
ids_tex = set(re.findall(r"MV-(\d+)", "\n".join(l for l in tex if l.lstrip().startswith("%"))))
ids_log = set(re.findall(r"^\| MV-(\d+) ", log, re.M))
print("原稿のコメントにある MV の数", len(ids_tex), "move_log の行の MV の数", len(ids_log))
print("原稿にあって move_log に無い MV:", sorted(ids_tex - ids_log, key=int))
print("move_log にあって原稿に無い MV:", sorted(ids_log - ids_tex, key=int))
empty = []
for l in log.split("\n"):
    if re.match(r"^\| MV-\d+ ", l):
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if any(c == "" for c in cells):
            empty.append(cells[0])
print("空欄のある MV 行:", empty)
dups = [i for i in ids_log if len(re.findall(rf"^\| MV-{i} ", log, re.M)) > 1]
print("move_log で重複する MV:", sorted(dups, key=int))

# 2. 赤字履歴: 赤字コマンドを含む有効行のうち、凍結版に同一行が無いもの（新規・変更）に、直前 40 行以内に日付つきの % コメントがあるか
frz_set = set(frz)
red = re.compile(r"\\color\{red\}|\\textcolor\{red\}")
new_red = [i for i, l in enumerate(tex) if not l.lstrip().startswith("%") and red.search(l) and l not in frz_set]
miss = []
for i in new_red:
    window = tex[max(0, i - 40): i]
    if not any(w.lstrip().startswith("%") and re.search(r"2026-11-1[4-7]", w) for w in window):
        miss.append(i + 1)
print("凍結版に無い赤字の行", len(new_red), "うち直前 40 行に日付つきコメントが無い行", miss)
