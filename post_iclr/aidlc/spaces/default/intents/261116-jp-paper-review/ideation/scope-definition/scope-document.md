# Scope Document: 日本語版 ICLR 2027 論文の精査と修正

上流: `ideation/intent-capture/intent-statement.md`（課題、成功基準、範囲）を前提とする。

## 目的

日本語版論文 `iclr2027_conference_JP.tex` を、次の 4 条件を満たす状態にする。

- Overleaf（pdfLaTeX）でエラーなしにコンパイルできる。（intent-statement）
- 本文が 10 ページ以内に収まる（OpenReview の PDF で数える。タイトル、著者名、謝辞、図表を含み、付録と参考文献は含まない）。（intent-statement）
- `review2.md` の査読指摘に対応している。（intent-statement）
- ICLR 2027 の採録水準に照らした精査レポートがある。（intent-statement）

## 範囲内（In Scope）

| 項目 | 内容 | 根拠 |
|---|---|---|
| コンパイル修正 | Overleaf で欠けているファイルの特定と一覧化、`CJKutf8` の代替フォント指定による警告の解消、大きすぎる図表（Float too large、Overfull）の修正 | intent-statement、Q3 |
| 手元のコンパイル環境 | sudo を使わず、他のワークスペースや GPU サーバ（H100）に影響しない形で、ユーザー領域に TeX Live（pdfLaTeX と CJK）を用意する。必要ならインストールのコマンドを提示し、著者本人が実行する。最終確認は著者が Overleaf で行う | [Q3] |
| 適合性の精査 | ICLR 2024〜2026 の同分野の採録論文 20〜30 本と査読コメントを集め、新規性、技術的妥当性、実験の説得力、研究上の重要性で本論文と比べ、弱点を把握する | intent-statement、[Q4] |
| 査読対応（本文） | 3 人の査読者（56jh、ncUV、Vt8r）について、著者回答で約束した変更をすべて Must とする。ページ制限があるため優先度を付け、本文に入れるものを調整する | [Q1] |
| 査読対応（付録） | 3 人の査読者のすべての指摘（約束の有無にかかわらず）への対応を、付録の既存の節に反映する | [Q1] |
| 10 ページへの圧縮 | まず本文の文章を簡潔にし、足りない分は本文の詳細を付録の既存の節へ移す。ただし本文だけで研究の内容が伝わり、論文として成立していること（査読者は付録を読む義務がない） | [Q2] |
| 修正の記録 | 修正箇所はすべて `{\color{red} ...}` で囲み、修正日時、対応する指摘、修正前の文を LaTeX コメントで残す。既存の 110 箇所の赤字は残す | intent-statement |
| 数値の扱い | `results/` と `results/rebuttal/` で確認できる数値だけを使う。再実験の値は「再実験」として区別し、適正なら本文に、そうでなければ付録に載せる | intent-statement |

## 範囲外（Out of Scope）

| 項目 | 根拠 |
|---|---|
| 英語版（`iclr2027_conference.tex`）の修正 | intent-statement |
| 新しい実験（GPU 実行）と、図の元データの再計算 | intent-statement |
| 付録の節構成の変更（再構成） | intent-statement |
| sudo を使ったインストール、共有環境の設定変更 | [Q3] |

## 作業の順序

1. コンパイルエラーの修正 [Q4]
2. ICLR 適合性の精査（採録論文との比較で弱点を把握） [Q4]
3. 査読対応と、精査で見つかった弱点の補強を本文と付録に反映 [Q4]
4. 本文を 10 ページに圧縮 [Q4]

## Assumptions & Open Questions

- [assumption] 本文の現在のページ数は未測定（手元に LaTeX が無いため）。手元のコンパイル環境ができた時点で測る。
- [assumption] Overleaf のエラーの主因は、Overleaf プロジェクトに `figures/` の PDF 4 点と `tables/behavioral_aipsy_coupling_controls.tex` が無いこと（手元にはすべてある）。未定義参照は、致命的エラーで 2 回目のコンパイルが行われなかったための二次的な症状とみる。
