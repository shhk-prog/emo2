"""第 12 回の測定: 結論の末尾 = 「Reproducibility Statement」見出しの直前の本文行の下端。判定は r9_measure.py と同じ基準（11 ページ目の本文先頭 81.9pt 基準、1 ページ 580.8pt）。"""
import sys
sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
from measure_round8 import lines_by_page
pages = lines_by_page(sys.argv[1])
flat = []
for pno, lines in enumerate(pages[:16], start=1):
    for ln in sorted(lines, key=lambda l: l["ymin"]):
        if 60 < ln["ymin"] < 745:
            flat.append((pno, ln["ymin"], ln["ymax"], "".join(ln["text"].split())))
h = next(i for i, r in enumerate(flat) if r[3].startswith("ReproducibilityStatement") or r[3].startswith("REPRODUCIBILITY"))
k = h - 1
while flat[k][3].isdigit():
    k -= 1  # 行番号だけの行を飛ばす
p, ymin, ymax, _ = flat[k]
print(f"pages\t{len(pages)}")
print(f"結論の末尾\tpage={p}\tyMax={ymax:.1f}pt")
ex = (p - 10) * 580.8 + (ymax - 81.9) - 580.8 + 0 if p >= 11 else 0
print(f"超過の目安\t約 {(p - 11) * 580.8 + (ymax - 81.9) if p >= 11 else 0:.1f} pt\t(page<=10 なら合格)")
