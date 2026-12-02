"""段階 B 第 8 回の位置の確認（読み取りのみ）。指定した語句を含む行のページと yMin/yMax を表示する。

使い方: python3 -I probe_round8.py <語句> [<語句> ...]
"""
import sys

PHRASES = sys.argv[1:]
sys.argv = sys.argv[:1]
sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
import measure_round8 as m  # noqa: E402


def main():
    pages = m.lines_by_page(m.PDF)
    for phrase in PHRASES:
        key = m.flat(phrase)
        for pno, lines in enumerate(pages, start=1):
            for ln in lines:
                if key in m.flat(ln["text"]):
                    print(f"{phrase}\tpage={pno}\tyMin={ln['ymin']:.1f}\tyMax={ln['ymax']:.1f}")


if __name__ == "__main__":
    main()
