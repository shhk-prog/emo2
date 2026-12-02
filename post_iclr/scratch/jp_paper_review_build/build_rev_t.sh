#!/bin/bash
# 改稿の複製を作業場所でコンパイルする（build_rev.sh と同じ手順。各コマンドに timeout を付けた版）。
# 引数 $1: コンパイルする .tex（省略時は原稿の複製）。$2: 作業ディレクトリ（省略時 rev_build）。
set -u
SRC=${1:-/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex}
BUILD=${2:-/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build}
NAME=$(basename "$SRC" .tex)
export PATH=$HOME/.local/texlive/2026/bin/x86_64-linux:$PATH
mkdir -p "$BUILD"
cp -a "$SRC" "$BUILD/" || exit 1
cp -a /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference.bib /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference.bst /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference.sty /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/natbib.sty /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/fancyhdr.sty /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/math_commands.tex "$BUILD/"
cp -a /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/tables "$BUILD/"
cp -a /mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/figures "$BUILD/"
cd "$BUILD" || exit 1
rm -f "$NAME.aux" "$NAME.bbl"
timeout 300 pdflatex -interaction=nonstopmode "$NAME.tex" > p1.out 2>&1; echo "pdflatex#1 exit=$?"
timeout 300 bibtex "$NAME" > b.out 2>&1; echo "bibtex exit=$?"
timeout 300 pdflatex -interaction=nonstopmode "$NAME.tex" > p2.out 2>&1; echo "pdflatex#2 exit=$?"
timeout 300 pdflatex -interaction=nonstopmode "$NAME.tex" > p3.out 2>&1; echo "pdflatex#3 exit=$?"
timeout 300 pdflatex -interaction=nonstopmode "$NAME.tex" > p4.out 2>&1; echo "pdflatex#4 exit=$?"
pdfinfo "$NAME.pdf" | grep Pages
sha256sum "$SRC" "$NAME.pdf"
