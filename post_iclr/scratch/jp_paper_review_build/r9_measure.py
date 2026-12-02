"""段階 B 第 9 回の測定（読み取りのみ）。measure_round8.py の判定を、文が行をまたぐ場合にも使えるよう直したもの。

結論の見出し（「結論」だけの行）の後で、最後の文「枠組みを提供するものである」の終端（行またぎ可）の位置を取る。
使い方: python r9_measure.py <pdf>
"""
import sys
sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
from measure_round8 import lines_by_page  # noqa: E402

pdf = sys.argv[1]
pages = lines_by_page(pdf)
flat = []  # (page, ymin, ymax, text)
for pno, lines in enumerate(pages, start=1):
    for ln in sorted(lines, key=lambda l: l["ymin"]):
        if 60 < ln["ymin"] < 745:
            flat.append((pno, ln["ymin"], ln["ymax"], "".join(ln["text"].split())))
head = next((i for i, r in enumerate(flat) if r[3] == "結論" and r[0] <= 14), None)
end = None
if head is not None:
    for i in range(head, len(flat)):
        if "枠組みを提供" in flat[i][3]:
            end = flat[i]
            # 行をまたぐ場合は次の行の「ものである」まで
            if "ものである" not in flat[i][3]:
                nxt = flat[i + 1]
                end = (nxt[0], nxt[1], nxt[2], nxt[3])
            break
print(f"pages\t{len(pages)}")
if end is None:
    print("結論の末尾: 見つからない")
else:
    p, ymin, ymax, _ = end
    excess = (p - 11) * 580.8 + (ymax - 81.9) if p >= 11 else None
    print(f"結論の末尾\tpage={p}\tyMax={ymax:.1f}pt")
    if p <= 10:
        print("判定\t合格（10 ページ以内）")
    else:
        print(f"判定\t未達（{p} ページ目）")
    print(f"超過の目安（round8 方式: 11 ページ目の本文先頭 81.9pt 基準、全ページ 580.8pt）\t約 {(p - 11) * 580.8 + (ymax - 81.9) if p >= 11 else 0:.1f} pt")
if head is not None:
    print(f"結論の見出し\tpage={flat[head][0]}\tyMin={flat[head][1]:.1f}pt")
