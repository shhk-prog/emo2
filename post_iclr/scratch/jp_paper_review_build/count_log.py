"""コンパイルのログ（rev_build の .log）から、合格基準の項目ごとに件数を数える（読み取りのみ）。"""
import re
import sys

LOG = "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build/iclr2027_conference_JP_rev.log"
text = open(LOG, encoding="utf-8", errors="replace").read()
lines = text.split("\n")


def count(pred):
    return sum(1 for line in lines if pred(line))


errors = [(i + 1, l[:140]) for i, l in enumerate(lines) if l.startswith("!")]
print("エラー（行頭 !）:", len(errors))
for n, l in errors:
    print("   ", n, l)
print("Overfull \\hbox:", count(lambda l: "Overfull \\hbox" in l))
print("Overfull \\vbox:", count(lambda l: "Overfull \\vbox" in l))
print("Float too large:", count(lambda l: "Float too large" in l))
print("Font shape undefined:", count(lambda l: "Font shape" in l and "undefined" in l))
print("Some font shapes not available:", count(lambda l: "Some font shapes were not available" in l))
print("Reference undefined:", count(lambda l: re.search(r"LaTeX Warning: Reference .* undefined", l) is not None))
print("Citation undefined:", count(lambda l: re.search(r"Citation .* undefined", l) is not None))
print("hyperref PDF-string token warnings（合格基準の外。参考）:", count(lambda l: "Token not allowed in a PDF string" in l))
print("Underfull（合格基準の外。参考）:", count(lambda l: "Underfull" in l))
print("LaTeX Warning（全体。参考）:", count(lambda l: "LaTeX Warning" in l))
if len(sys.argv) > 1 and sys.argv[1] == "-v":
    for i, l in enumerate(lines):
        if "LaTeX Warning" in l or "Package hyperref Warning" in l:
            print(i + 1, l[:160])
