#!/bin/bash
# 改稿の複製を scratch 内でコンパイルする（timeout 付き）。原稿のディレクトリには生成物を書かない。
# 手順: pdflatex → bibtex → pdflatex ×3（計 4 回の pdflatex と 1 回の bibtex）。
# 使い方: bash build_rev_timeout.sh
set -u
SRC=/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/variant_fig3only.tex
BUILD=/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build
export PATH=$HOME/.local/texlive/2026/bin/x86_64-linux:$PATH
cp -p "$SRC" "$BUILD/iclr2027_conference_JP_rev.tex" || exit 1
# 図の複製（第 9 回で追加）: 原稿の figures/ を scratch の複製へ写す。原稿側の figures/ は読むだけ
cp -p /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/figures/*.pdf "$BUILD/figures/" || exit 1
cd "$BUILD" || exit 1
rm -f iclr2027_conference_JP_rev.aux iclr2027_conference_JP_rev.bbl
timeout 300 pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p1.out 2>&1; echo "pdflatex#1 exit=$?"
timeout 120 bibtex iclr2027_conference_JP_rev > b.out 2>&1; echo "bibtex exit=$?"
timeout 300 pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p2.out 2>&1; echo "pdflatex#2 exit=$?"
timeout 300 pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p3.out 2>&1; echo "pdflatex#3 exit=$?"
timeout 300 pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex > p4.out 2>&1; echo "pdflatex#4 exit=$?"
timeout 30 pdfinfo iclr2027_conference_JP_rev.pdf | grep Pages
sha256sum "$SRC" iclr2027_conference_JP_rev.pdf
