# Decision Log（Ideation）

上流: `ideation/intent-capture/intent-statement.md`、`ideation/intent-capture/stakeholder-map.md`、`ideation/scope-definition/scope-document.md`、`ideation/scope-definition/intent-backlog.md`。

| # | 決定 | 段階・出典 |
|---|---|---|
| D1 | 修正は日本語版だけに行う。英語版は著者が後で手動で反映する | intent-capture Q1、Q4 |
| D2 | 修正箇所は `{\color{red} ...}` で囲み、修正日時、対応する指摘、修正前の文を LaTeX コメントで残す | intent-capture Q1、Q8 |
| D3 | 完了基準は、pdfLaTeX でのエラーなしのコンパイル、本文 10 ページ以内、査読対応、適合性の精査レポート | intent-capture Q2、Q13 |
| D4 | 適合性は、ICLR 2024〜2026 の同分野の採録論文 20〜30 本と査読コメントとの 4 観点での比較で Claude が判断する | intent-capture Q2、Q6 |
| D5 | 10 ページは OpenReview の PDF で数え、タイトル、著者名、謝辞、図表を含み、付録と参考文献を含まない | intent-capture Q7 |
| D6 | 数値は `results/` と `results/rebuttal/` で確認できるものだけを使う。再実験の値は区別し、適正なら本文に、そうでなければ付録に載せる | intent-capture Q3、Q9 |
| D7 | GPU 実行と図の元データの再計算はしない。付録の節構成は変えない | intent-capture Q4、Q5 |
| D8 | 日本語は pdfLaTeX と `CJKutf8` のまま、代替フォントで警告を消す | intent-capture Q11、Q13 |
| D9 | 付け漏れは、修正箇所の一覧と赤字の照合、および改稿前の版との差分で確認する | intent-capture Q10、approval-handoff Q1 |
| D10 | 査読対応は `review2.md` に加え `review.md` も参考にし、報告は各段階の承認ゲートで行う | intent-capture Q12 |
| D11 | 著者回答で約束した変更は Must とし、ページ制限に合わせて優先度を付ける。すべての指摘を付録に反映する | scope-definition Q1 |
| D12 | 10 ページには、まず文章の簡潔化、足りなければ付録へ移す。本文だけで論文として成立させる | scope-definition Q2 |
| D13 | 手元に TeX Live をユーザー領域に入れる。sudo を使わず、共有環境に影響させない | scope-definition Q3 |
| D14 | 作業はコンパイル修正 → 適合性の精査 → 査読対応と補強 → 圧縮の順 | scope-definition Q4 |
| D15 | `iclr2027_conference_JP.tex` を直接編集する。改稿前の基準は `iclr2027_conference_JP copy.tex`、英語版との対応確認は `iclr2027_conference_JP_moto.tex` | approval-handoff Q1、Q3 |
| D16 | 主なリスクと対策（initiative-brief の表）で進める | approval-handoff Q2 |

## Assumptions & Open Questions

None.
