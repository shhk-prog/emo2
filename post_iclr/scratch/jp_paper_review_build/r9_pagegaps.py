"""段階 B 第 9 回: 各ページの本文の最初と最後の行の位置を表示する（読み取りのみ）。"""
import sys
sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
from measure_round8 import lines_by_page  # noqa: E402

PDF = sys.argv[1]
for pno, lines in enumerate(lines_by_page(PDF), start=1):
    if pno > 13:
        break
    if not lines:
        print(pno, "no text")
        continue
    ys = sorted(lines, key=lambda l: l["ymax"])
    first = min(lines, key=lambda l: l["ymin"])
    last = max(lines, key=lambda l: l["ymax"])
    print(f"p{pno}\tfirst_ymin={first['ymin']:.1f}\tlast_ymax={last['ymax']:.1f}\tlines={len(lines)}\t{last['text'][:24]}")
