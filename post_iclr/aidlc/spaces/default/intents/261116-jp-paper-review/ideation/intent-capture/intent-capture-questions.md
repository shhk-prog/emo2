# Intent Capture 質問

## Sources

- [desc] Initial description: "日本語学術論文 iclr2027_conference_JP.tex の精査・修正（Overleafコンパイルエラー修正、本文10ページ以内、review2.md の査読対応、ICLR2027適合性の精査）"
- [scope] Workflow-selected scope: `bugfix`.

## Q1. [著者] 日本語版と英語版の関係

背景: ICLR への投稿は英語版（`iclr2027_conference.tex`）で行います。日本語版（`iclr2027_conference_JP.tex`）で決めた改稿を英語版にも反映するかで、作業量と成果物が変わります。

A. 今回は日本語版だけを直す（英語版への反映は別の作業にする）
B. 日本語版を直し、確定後に同じ改稿を英語版にも反映する
C. 日本語版を改稿の正本として直し、英語版は対応箇所の一覧だけ作る
D. Not yet defined
X. Other (please specify)

[Answer]:A
日本語版のみに反映する．その際，どこをどのように修正したかわかるように修正したところを赤字にする．
修正前の部分をコメントアウトとして残し，修正日時も記載する．
著者がのちに自身で英語版に反映するため，その際に使える作業履歴として残す．

## Q2. [著者] 完了の基準

背景: 「ICLR2027 に相応しい論文か精査」は判定基準が開いています。この作業の完了をどう判断するかを決めます。

A. Overleaf（pdfLaTeX）でエラーなしにコンパイルでき、本文（参考文献・付録を除く）が 10 ページ以内に収まり、review2.md の各指摘への対応が本文に入り、適合性の精査レポートがある
B. A に加えて、査読者 56jh 以外の review.md の指摘もすべて本文に反映する
C. コンパイルと 10 ページだけを必須とし、査読対応と精査は提案（レポート）に留める
D. Not yet defined
X. Other (please specify)

[Answer]:A
Aに追加して，相応しい論文かどうかはICLR2026までの採択論文を調査し，同レベルに達しているかどうかをclaudeが判断．

## Q3. [著者] 本文に入れてよい数値の範囲

背景: review2.md の回答には、事後解析の数値（例: 代替スコアリング、偏相関、Writer 統制）が書かれています。CLAUDE.md の規約では、再実行前の数値を本文に入れないことになっています。GPU を使う新しい実験は今回行いません。

A. `results/` と `results/rebuttal/` に記録済みで、ログ・集計で確認できる数値だけを本文に入れる。確認できないものは本文に入れず、指摘一覧で保留とする
B. review2.md の回答に書いた数値をそのまま本文に入れる
C. 数値は変更しない。既存の本文の数値だけで書き直す
D. Not yet defined
X. Other (please specify)

[Answer]:A
rebuttalのために再実験したものは，再実験として区別した上で適正な値であれば本論文に採用．そうでない場合はappendixに再実験の値として記載する．

## Q4. [著者] 今回の作業に含めないもの

背景: 10 ページに収めるため大幅な書き直しを受け入れる、と伺っています。そのうえで、今回は扱わないものを決めます。

A. 新しい実験（GPU 実行）と、新しい図の元データの再計算は行わない
B. A に加えて、付録の再構成（長さの削減）も今回は行わない
C. A に加えて、英語版の修正も今回は行わない
D. None
X. Other (please specify)

[Answer]:C

## Q5. [著者] 付録の再構成（Q4 の追加質問）

背景: Q4 で C を選んだので、付録の再構成を今回の作業に含めるかが未確定でした。

A. 付録の再構成は行わない
B. 付録の再構成を行う
C. Not yet defined
X. Other (please specify)

[Answer]: A（ゲートでの回答: 「appendixの再構成は行わない」）

## Q6. [著者] ICLR 採録水準の判定方法（Q2 の追加質問）

背景: Q2 の「ICLR 2026 までの採択論文と同じ水準か」の判定方法を決めます。

A. 次の情報源から収集したうえで Claude が判断する: OpenReview（ICLR 2026 の論文・査読・著者回答・採否）、ICLR 公式 Proceedings（2024〜2026）、ICLR 2026 Paper Explorer / Topic Explorer、Paper Copilot（査読スコア分布）、papercopilot/paperlists の iclr2026.json、qhjqhj00/iclr-openreview-reviews。手順は、(1) 2024〜2026 年の同分野の採録論文を 20〜30 本集める、(2) 各論文の新規性・主要実験・比較手法・Ablation を整理する、(3) OpenReview の査読コメントから評価された点と批判された点を抽出する、(4) 本論文を新規性・技術的妥当性・実験の説得力・研究上の重要性で比較する。ICLR 2026 Reviewer Guide のとおり、SOTA ではなく、新しく有意義な知見を十分な根拠で示せているかを重視する。2026 年は査読過程でセキュリティ問題があったため、スコアだけで推測する場合は 2024・2025 年も比較する。
B. Not yet defined
X. Other (please specify)

[Answer]: A（ゲートでの回答をそのまま要約）

## Q7. [著者] 10 ページの数え方

背景: 本文 10 ページ以内の数え方を決めます。

A. OpenReview の PDF のページ数で数える。タイトル、著者名、謝辞、図表を含む。付録と参考文献は含まない
B. Not yet defined
X. Other (please specify)

[Answer]: A（ゲートでの回答: 「10ページはopenreviewのpdfのページ数であり，タイトル，著者名，謝辞，図表を含む．apprndixと参考文献は含まない．」）

## Q8. [著者] 修正箇所の表示形式

背景: Q1 の「赤字」と「修正日時のコメント」の具体的な形式を決めます。英語版（投稿済み）は `iclr2027_conference.tex` で、著者が手動で反映します。

A. Overleaf で PDF にしたときに赤字に見えるように `{\color{red} ...}` で囲み、その中の先頭に LaTeX コメントで「修正日時」「対応（査読者と指摘番号）」「修正前の文」を書く（ゲートで示された例と同じ形式）
B. Not yet defined
X. Other (please specify)

[Answer]: A

## Assumption Confirmation

成果物に残っている仮定:

- 再実験の値が「適正」とは、`results/rebuttal/` に記録があり、ログまたは集計で値を再確認でき、本文の対応する値と同じ指標・同じプロトコルで比較できることを指す。
- 赤字とコメントの付け漏れは、修正箇所の一覧（修正日時、場所、対応する指摘）を作り、`{\color{red}` の出現と照合して確認する。
- Overleaf では現在と同じく pdfLaTeX と `CJKutf8` で日本語を組む。文書クラスやエンジンは変えない。
- 査読者の関心のうち、指摘への対応以外のものは確認していない。
- 報告の頻度は決めていない。各段階の承認ゲートで進み具合を示す。

A. Accept assumptions
B. Convert to follow-up questions

[Answer]: B. Convert to follow-up questions

## Q9. [著者] 再実験の値が「適正」と言える条件

背景: Q3 で「rebuttal のための再実験の値は、適正な値なら本文に採用し、そうでなければ付録に載せる」と決めました。その「適正」の判定条件を決めます。

A. `results/rebuttal/` に記録があり、ログまたは集計で値を再確認でき、本文の対応する値と同じ指標・同じプロトコル（モデル、刺激、スコアリング）で比較できる
B. A に加えて、本文の主解析の結論を変えない（補強または限定する）値に限る。結論を変える値は付録に置き、本文では限界として触れる
C. 記録があり再確認できれば、指標やプロトコルが違っても本文に入れてよい（違いは明記する）
D. Not yet defined
X. Other (please specify)

[Answer]:B

## Q10. [著者] 修正箇所の付け漏れの確認方法

背景: すべての修正箇所に赤字とコメントが付いていることを、どう確認するかを決めます。

A. 修正箇所の一覧（修正日時、場所、対応する指摘）を作り、`{\color{red}` の出現と照合する
B. A に加えて、英語版（`iclr2027_conference.tex`）との差分を取り、赤字の外にある変更が無いかを確認する
C. 確認は著者が Overleaf の PDF を目視で行う
D. Not yet defined
X. Other (please specify)

[Answer]:B

## Q11. [著者] Overleaf での日本語の組版

背景: 現在の日本語版は pdfLaTeX と `CJKutf8` で組まれています。Overleaf のログに出ている `C70/min` の太字・斜体・スモールキャップのフォント警告は、このパッケージに由来します（警告で、エラーではありません）。

A. pdfLaTeX と `CJKutf8` のまま変えない。フォント警告は許容する
B. pdfLaTeX と `CJKutf8` のまま、太字などの代替フォントを指定して警告を消す
C. エンジンを LuaLaTeX（`luatexja`）に変える
D. Not yet defined
X. Other (please specify)

[Answer]:C

## Q12. [著者] 査読者の関心と報告の頻度

背景: stakeholder-map の「査読者の関心（指摘への対応以外）」と「報告の頻度」が未確定です。

A. 査読者の関心は指摘への対応に限るものとして扱う。報告は各段階の承認ゲートで行う
B. 査読者の関心として、review.md（他の査読者を含む）の指摘も参考にする。報告は各段階の承認ゲートで行う
C. 報告は各段階のゲートに加え、本文の修正が一区切りつくごとに行う
D. Not yet defined
X. Other (please specify)

[Answer]:B

## Q13. [著者] コンパイル条件（Q2 と Q11 の食い違い）

背景: Q2 の完了基準は「Overleaf（pdfLaTeX）でエラーなしにコンパイル」でしたが、Q11 では LuaLaTeX（`luatexja`）への変更を選びました。完了基準のエンジンをどちらにするかを決めます。

A. Overleaf の LuaLaTeX でエラーなしにコンパイルできることを完了基準にする（Q11 を優先）
B. pdfLaTeX のまま（Q2 を優先し、Q11 は B に変える）
X. Other (please specify)

[Answer]: B
