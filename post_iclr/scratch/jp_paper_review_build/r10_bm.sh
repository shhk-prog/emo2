#!/bin/bash
# 段階 B 第 10 回: 原稿をコンパイルして結論の末尾を測定する（scratch 内のみ。原稿へは書かない）。
# 使い方: bash r10_bm.sh <label>   出力は scratch/jp_paper_review_build/r10_<label>.pdf にコピーする
set -u
cd /mnt/nas/home/hiromi/src/emo2 || exit 1
LABEL="${1:-step}"
bash scratch/jp_paper_review_build/build_rev_timeout.sh > "scratch/jp_paper_review_build/r10_${LABEL}.build.out" 2>&1
cp -p scratch/jp_paper_review_build/rev_build/iclr2027_conference_JP_rev.pdf "scratch/jp_paper_review_build/r10_${LABEL}.pdf"
cat "scratch/jp_paper_review_build/r10_${LABEL}.build.out" | grep -v "^pdflatex\|^bibtex"
.venv/bin/python scratch/jp_paper_review_build/r12_measure.py "scratch/jp_paper_review_build/r10_${LABEL}.pdf" | head -4
sha256sum iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex "scratch/jp_paper_review_build/r10_${LABEL}.pdf" | cut -c1-70
