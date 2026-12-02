# 実装計画：ICLR 2027 論文 (`iclr2027_conference.tex`) の日本語翻訳

## 1. 目的
`/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference.tex`（全9,933行）のLaTeX構造・数式・マクロ・ラベル・引用を維持したまま、本文・見出し・図表キャプション・アブストラクト等を日本語に翻訳し、同ディレクトリ内の `/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP.tex` として保存する。

## 2. 翻訳およびフォーマット維持の方針
1. **LaTeX構成要素の完全保持**
   - `\documentclass`, `\usepackage`, `\input`, `\begin{...}` / `\end{...}`, `\label`, `\ref`, `\citep`, `\citet`, `\bibliography`, `\bibliographystyle` などのLaTeXコマンド・構成部分は変更しない。
   - Overleaf / `pdflatex` で日本語をそのままコンパイルできるよう、`ICLR 2027_JP/iclr2027_conference.tex` と同様に `\usepackage[utf8]{inputenc}` と `\usepackage{CJKutf8}`、および `\begin{CJK*}{UTF8}{min}` ... `\end{CJK*}` を設定する。
2. **本文（AbstractおよびSection 1〜7）の翻訳**
   - `ICLR_2027/iclr2027_conference.tex` の最新版英語本文（Abstract, Introduction, Related Work, Experimental Setup, Results, Discussion, Limitations, Conclusion, Reproducibility Statement, AI Use Statement）および表1・表2を、プロジェクトの専門用語・文体に沿って正確に日本語へ翻訳する。
3. **Appendix（Section 8〜26）およびTikZ図（Figure 1〜5）の翻訳**
   - Appendix内の全セクション・サブセクション・表・本文を、`ICLR_2027/iclr2027_conference.tex` の構成と1対1で対応させつつ日本語化する。
   - `ICLR_2027/iclr2027_conference.tex` に含まれる5つのTikZ図（`fig:overall_framework`, `fig:behavioral_overview`, `fig:v1_overview`, `fig:v2_overview`, `fig:v3_overview`）のノード内テキストおよびキャプションも、レイアウトが崩れないよう日本語に翻訳する。

## 3. 検証計画
- 元ファイル（`iclr2027_conference.tex`）と翻訳後ファイル（`iclr2027_conference_JP.tex`）の間で以下をスクリプトにより自動検証する：
  - `\label{...}` の集合と順序が100%一致すること
  - `\ref{...}` の集合が一致すること
  - `\begin{...}` と `\end{...}` の環境バランスが完全に一致すること
  - `\section`, `\subsection`, `\subsubsection` の階層構造と数が一致すること

