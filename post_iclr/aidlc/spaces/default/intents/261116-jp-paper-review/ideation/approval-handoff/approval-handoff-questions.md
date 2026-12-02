# Approval & Handoff 質問

上流: `ideation/intent-capture/intent-statement.md`、`ideation/intent-capture/stakeholder-map.md`、`ideation/scope-definition/scope-document.md`、`ideation/scope-definition/intent-backlog.md`。

作業は著者 1 人の判断で進み、予算・人員の手配やモックアップはないため、それらの質問は省きます。

## Q1. [著者] 改稿前の日本語版の保存方法

背景: `iclr2027/ICLR_2027/` は git で追跡されていません（gitStatus で未追跡）。修正の付け漏れの確認（赤字の外に変更が無いか）と、問題があったときの戻し先のために、改稿に着手する前の状態を保存します。

A. 改稿前の `iclr2027_conference_JP.tex` と `tables/`・`figures/` を、この作業の記録フォルダ（`aidlc/spaces/default/intents/261116-jp-paper-review/baseline/`）に複製する。git は操作しない
B. `iclr2027/ICLR_2027/` を git に追加してコミットする（コミットは著者の承認を得てから行う）
C. A と B の両方
D. Not yet defined
X. Other (please specify)

[Answer]:X
/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_moto.texが投稿論文を日本語訳したものである．そこから変更を加えたものが/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP.texとなる．英語論文との差分を確認する場合は/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_moto.texと比較すること．編集の方法は/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP.texを編集するか，/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_moto.texを複製して編集するかの２択とする．

## Q2. [著者] 主なリスクと対策の受け入れ

背景: 着手前に、次のリスクと対策で進めてよいかを確認します。

- 本文の現在のページ数が分からない → 手元のコンパイル環境（B0）で最初に測る
- 査読対応と図の追加で本文が増える → 約束した変更に優先度を付け、本文に入らないものは付録に回し、理由を対応表に書く
- 適合性の精査（採録論文 20〜30 本の収集）は外部サイトへのアクセスが必要 → 公開ページ（OpenReview、Proceedings など）だけを読む。アクセスできない場合は、使えた情報源をレポートに明記する
- 手元の TeX Live のインストールが共有環境に影響する恐れ → ホームディレクトリ配下だけに入れ、sudo は使わない。インストールのコマンドは提示し、必要なら著者が実行する

A. このリスクと対策で進める
B. 追加のリスクがある（X に記入）
C. Not yet defined
X. Other (please specify)

[Answer]:A

## Q3. [著者] 編集の起点（Q1 の追加質問）

背景: Q1 で、編集の方法は「`iclr2027_conference_JP.tex` を編集する」か「`iclr2027_conference_JP_moto.tex`（投稿論文の日本語訳）を複製して編集する」かの 2 択とされました。どちらにするかを決めます。現在の `iclr2027_conference_JP.tex` には `review.md` 対応の赤字が 110 箇所あり、`_moto` には 0 箇所です。同じフォルダに `iclr2027_conference_JP copy.tex`（`iclr2027_conference_JP.tex` と同じ大きさ）もあります。

A. `iclr2027_conference_JP.tex` を直接編集する。既存の 110 箇所の赤字は残し、その上に今回の修正を重ねる。改稿前の状態は `iclr2027_conference_JP copy.tex` を基準とする
B. `iclr2027_conference_JP_moto.tex` を複製した新しいファイルを編集する。既存の 110 箇所の修正は、必要なものを今回の作業でやり直す
X. Other (please specify)

[Answer]: A
