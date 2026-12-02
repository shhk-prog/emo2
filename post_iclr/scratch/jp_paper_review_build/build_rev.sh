#!/bin/bash
# 改稿の複製を作業場所でコンパイルする（原稿のディレクトリには生成物を書かない）。
# 手順: pdflatex → bibtex → pdflatex ×3（計 4 回の pdflatex と 1 回の bibtex）。
set -u
SRC=/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex
BUILD=/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build
export PATH=$HOME/.local/texlive/2026/bin/x86_64-linux:$PATH
cp -p "$SRC" "$BUILD/" || exit 1
cd "$BUILD" || exit 1
rm -f iclr2027_conference_JP_rev.aux iclr2027_conference_JP_rev.bbl
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p1.out 2>&1; echo "pdflatex#1 exit=$?"
bibtex iclr2027_conference_JP_rev > b.out 2>&1; echo "bibtex exit=$?"
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p2.out 2>&1; echo "pdflatex#2 exit=$?"
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p3.out 2>&1; echo "pdflatex#3 exit=$?"
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p4.out 2>&1; echo "pdflatex#4 exit=$?"
pdfinfo iclr2027_conference_JP_rev.pdf | grep Pages
sha256sum "$SRC" iclr2027_conference_JP_rev.pdf
