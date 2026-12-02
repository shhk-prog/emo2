# 検証手順（静的検証）：日本語論文の査読対応改訂

この作業の対象は LaTeX の原稿であり、アプリケーションのテストランナーはない。LaTeX も導入しない（Q4 の回答）。そのため、検証は静的検証だけとする。コンパイルは実施しない。PDF 表示の最終確認は別工程（手元の Overleaf など）とする。

## 実行の前提

- 実行は、プロジェクトのルート（`/mnt/nas/home/hiromi/src/emo2`）から行う。
- 検証スクリプトは `aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/static_check.py` に置く（Step 3 で作る）。標準ライブラリだけを使い、外部パッケージは入れない。
- 対象は `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` のみ。修正前のコピーは `.../code-generation/original/iclr2027_conference_JP.tex.before`。

## 実行コマンド（この作業の範囲だけ）

```bash
python3 -I aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/static_check.py \
  --after iclr2027/ICLR_2027/iclr2027_conference_JP.tex \
  --before aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/original/iclr2027_conference_JP.tex.before
```

終了コード 0 なら合格。検査ごとに「合格／不合格」と、不合格のときは行番号を出力する。

## 検査項目（要件ごとに 1 件以上）

| 番号 | 検査 | 対応する要件 |
|---|---|---|
| T1 | 赤字ブロック `{\color{red} ... }` の波括弧が対応している。ブロックが環境（`table`、`equation` など）の `\begin`/`\end` をまたいでいない | FR2.1, FR2.5 |
| T2 | 赤字ブロックごとに、修正日時のコメント（`% 修正日時: YYYY-MM-DD HH:MM`）と修正前のコメント（`% 修正前:`）がある。新規挿入のブロックは修正前を「（新規挿入）」と書く | FR2.1, FR2.3, FR2.4, NFR4 |
| T3 | 修正前の原稿から削除・変更された全ての行が、修正後の原稿に `% 修正前:` のコメントとして残っている | FR2.3, NFR3 |
| T4 | 修正前の原稿と修正後の原稿の差分が、すべて赤字ブロック内、または `xcolor` の追加行、または `V3結果` の新設小節にある（修正対象外の行が変わっていない） | NFR3, FR1 |
| T5 | `\ref`/`\eqref` の参照先ラベルが、本体にある `\label`、または `\input` で読み込む表にある `\label` で定義されている（未定義参照 0 件）。`tab:v3_confirmatory_details` が解決している | FR3.31, FR10.1 |
| T6 | `\usepackage{xcolor}` がプリアンブルにあり、`\begin{document}` より前にある | FR2.2, FR10.1 |
| T7 | `review.md` にしかない数値を含む赤字ブロックに、`出典: review.md（著者回答）` の注記がある（注記のない未確認数値 0 件）。対象の数値は `requirements.md` §2 の一覧 | FR7.2, NFR1 |
| T8 | 修正 02・07・08・10・11・15・16・24〜27 の挿入ブロックが、「事後解析」「感度分析」「探索的」のいずれかを含む。未実施の解析（FR6.2 の 6 件）を「実施した」と書く文がない（語句検査） | FR6.3, FR6.4 |
| T9 | 4 つの整合性の語句検査: 「中間的な説明を支持する」「機構的基盤を与える」「mechanistic foundation を提供」「完全に独立した機構でもない」が、赤字ブロックの外に残っていない | FR11.3, FR4 |

## 期待する基準値

- 修正前の原稿での基準: T5 の未定義参照は `tab:v3_confirmatory_details` の 1 件（Step 3 で確認）。T6 は不合格（`xcolor` がない）。
- 修正後の目標: T1〜T9 がすべて合格。

## カバレッジ

行・分岐のカバレッジは、この作業には適用しない（アプリケーションコードがないため）。要件の網羅は、「要件と手順の対応」（`code-generation-plan.md`）で追跡する。

## 検証データとモック

- テストデータは、修正前のコピーと修正後の原稿の 2 つだけ。モックは使わない。
- `review.md` の数値は、T7・T8 の「対象の数値の一覧」を作るためにだけ読む。

## 結果の記録

実行結果は、`code-summary.md` の「検証の結果」に書く。コンパイル未実施であること、PDF 表示の最終確認が別工程であることを、そこに明記する。
