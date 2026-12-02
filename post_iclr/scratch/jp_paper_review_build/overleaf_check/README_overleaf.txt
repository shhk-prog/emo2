Overleaf 用パッケージ（日本語版 iclr2027_conference_JP_rev.tex）

使い方
1. Overleaf で New Project -> Upload Project を選び、このフォルダの zip（overleaf_JP_rev_20261117.zip）をアップロードする。
2. Menu -> Compiler を「pdfLaTeX」にする（既定）。Main document は iclr2027_conference_JP_rev.tex。
3. Recompile する（BibTeX は自動。参考文献は iclr2027_conference.bib と .bst を使う）。

内容
- iclr2027_conference_JP_rev.tex : 原稿（日本語版の改訂版。CJKutf8）
- iclr2027_conference.sty / .bst / .bib, fancyhdr.sty, natbib.sty, math_commands.tex : スタイル・参考文献・数式マクロ
- tables/ : 原稿が読み込む表 8 件
- figures/ : 原稿が読み込む図 7 件

注意
- 手元（TeX Live 2026、pdfLaTeX x4 + BibTeX）では本文 10 ページ以内（結論は 10 ページ目）で組版される。Overleaf の TeX Live の版が違う場合、組版が変わることがあるため、Overleaf で本文のページ数を再確認すること。
- フォントの警告（CJK の太字・斜体・小型大文字 3 件）が出る。凍結版と同じで、著者が技術例外として承認済み。
- 編集対象外のファイル（凍結版 .tex、英語版 .tex、査読メモ）は含めていない。
