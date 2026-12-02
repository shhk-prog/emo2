"""段階 B 第 8 回の測定（読み取りのみ）。

PDF の行（pdftotext -bbox-layout）から次を取り出す:
- 結論の最終行（「枠組みを提供するものである。」を含む行）のページと yMax（pt）
- 再現性声明の見出し、AI 利用声明の見出し、参考文献の見出しのページと yMin（pt）
- 判定: 結論の最終行のページが 10 以下なら合格、11 以上なら未達

使い方: python measure_round8.py <pdf>
"""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

PDF = sys.argv[1] if len(sys.argv) > 1 else (
    "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build/"
    "iclr2027_conference_JP_rev.pdf"
)
CONCL_END = "枠組みを提供するものである"
HEADINGS = {
    "REPRO": "Reproducibility Statement",
    "AIUSE": "AI Use Statement",
    "REF": "References",
}


def lines_by_page(pdf):
    html = subprocess.run(
        ["pdftotext", "-bbox-layout", pdf, "-"], capture_output=True, text=True, check=True
    ).stdout
    # pdftotext の出力は XHTML。ページごとに <page> 要素がある。
    html = re.sub(r"<!DOCTYPE[^>]*>", "", html)
    html = html.replace("xmlns=\"http://www.w3.org/1999/xhtml\"", "")
    root = ET.fromstring(html)
    pages = []
    for p_index, page in enumerate(root.iter("page"), start=1):
        out = []
        for line in page.iter("line"):
            words = [w.text or "" for w in line.iter("word")]
            text = "".join(words)
            out.append({
                "text": text,
                "ymin": float(line.get("yMin")),
                "ymax": float(line.get("yMax")),
            })
        pages.append(out)
    return pages


def flat(text):
    # 小型大文字の見出し（"AI U SE S TATEMENT"）に合わせ、空白を除き大文字で比べる
    return re.sub(r"\s+", "", text).upper()


def main():
    pages = lines_by_page(PDF)
    flat_lines = []  # (page, index, line)
    for pno, lines in enumerate(pages, start=1):
        for i, ln in enumerate(lines):
            flat_lines.append((pno, i, ln))
    # 結論の見出し（短い行で「結論」を含むもの）の、最初の出現位置
    head_idx = None
    for k, (pno, i, ln) in enumerate(flat_lines):
        t = flat(ln["text"])
        if "結論" in t and len(t) <= 12 and pno <= 12:
            head_idx = k
            break
    # 見出しの後で、最初に「提供するものである」を含む行（本文の結論の最終行）
    concl = None
    if head_idx is not None:
        for pno, i, ln in flat_lines[head_idx:]:
            if "提供するものである" in flat(ln["text"]):
                concl = (pno, ln["ymax"], ln["text"])
                break
    print(f"PDF\t{PDF}")
    print(f"pages\t{len(pages)}")
    if concl is None:
        print("結論の最終行: 見つからない")
    else:
        print(f"結論の最終行\tpage={concl[0]}\tyMax={concl[1]:.1f}pt\t{flat(concl[2])[-30:]}")
    for key, label in HEADINGS.items():
        hit = None
        for pno, i, ln in flat_lines:
            if flat(label) in flat(ln["text"]):
                hit = (pno, ln["ymin"])
                break
        if hit:
            print(f"{key}\tpage={hit[0]}\tyMin={hit[1]:.1f}pt")
        else:
            print(f"{key}\t見つからない")
    if concl:
        verdict = "合格（10 ページ以内）" if concl[0] <= 10 else f"未達（{concl[0]} ページ目）"
        print(f"判定（公式規定、結論の位置）\t{verdict}")


if __name__ == "__main__":
    main()
