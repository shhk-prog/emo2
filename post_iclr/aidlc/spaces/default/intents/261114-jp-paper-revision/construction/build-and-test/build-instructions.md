# ビルド手順：日本語論文の査読対応改訂

## 前提

- 成果物は LaTeX の原稿 `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` です。アプリケーションのビルドはありません。
- この環境には LaTeX（pdflatex など）が入っていません。導入もしません（要件定義 Q4 の回答）。このため、**PDF へのコンパイルは実施していません**。
- プロジェクトの Python 環境（`.venv`）は、既存テストスイートの実行にだけ使います。原稿の検証には使いません。

## 依存関係と環境

- 原稿が読み込むファイル: `iclr2027_conference.sty`、`math_commands.tex`、`natbib.sty`、`fancyhdr.sty`、`iclr2027_conference.bib`、`iclr2027_conference.bst`、`tables/*.tex`。いずれも `iclr2027/ICLR_2027/` にあり、この作業では変更していません。
- 追加で必要なパッケージ: `xcolor`（赤字表記用。原稿のプリアンブルに追加済み）。TeX 配布版に標準で含まれます。
- 日本語表示は、原稿の既存の設定（`CJKutf8` と `inputenc`）をそのまま使っています。

## ビルドコマンド（手元の環境での手順。この環境では未実行）

Overleaf の既定のコンパイラ（pdfLaTeX）で、次の順に実行します。

```bash
cd iclr2027/ICLR_2027
pdflatex iclr2027_conference_JP.tex
bibtex iclr2027_conference_JP
pdflatex iclr2027_conference_JP.tex
pdflatex iclr2027_conference_JP.tex
```

## ビルドの確認

PDF が生成されたら、次を目で確認してください。

1. 赤字ブロック 63 件が赤字で表示され、修正前の文章（コメント）が表示されないこと。
2. 本文 §3.4 に複写した TikZ 図、V3 結果の新設小節の表（`tables/v3_gate_decision.tex`）、修正 31 で読み込んだ表が崩れず表示されること。
3. 赤字の「（未作成）」プレースホルダ 4 件が表示されること（図は未完了です）。
4. ログに `Undefined control sequence`、`Reference ... undefined`（`??` の表示）、`Multiply defined labels` がないこと。

## この環境で実行した検証（静的検証）

コンパイルの代わりに、`construction/code-generation/static_check.py`（T1〜T9）を実行しました。実行コマンドと結果は `test-results.md` にあります。静的検証の合格は、コンパイルが通ることを保証しません。

## よくある問題

- 赤字ブロックの波括弧が環境をまたぐと、コンパイルが壊れます。静的検証 T1 が検出する対象です。
- `Table ??` が出る場合は、`\ref` の参照先ラベルが未定義です。静的検証 T5 が検出する対象です。
