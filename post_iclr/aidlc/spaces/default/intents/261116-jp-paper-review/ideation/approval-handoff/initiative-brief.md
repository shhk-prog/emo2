# Initiative Brief: 日本語版 ICLR 2027 論文の精査と修正

上流: `ideation/intent-capture/intent-statement.md`、`ideation/intent-capture/stakeholder-map.md`、`ideation/scope-definition/scope-document.md`、`ideation/scope-definition/intent-backlog.md`。

## 意図と課題

日本語版論文 `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` について、次の 4 点を行う（intent-statement）。

- Overleaf でのコンパイルエラーを直す。
- 本文を 10 ページ以内に収める。
- `review2.md` の査読指摘（56jh、ncUV、Vt8r）に対応する。
- ICLR 2027 の採録水準に達しているかを精査する。

修正は日本語版だけに行う。著者が後で英語版に反映するため、修正箇所は赤字にし、修正日時、対応する指摘、修正前の文をコメントで残す（intent-statement、stakeholder-map）。

## 市場・実現性・リスク

市場調査と実現性の評価はこの計画に含めていない。主なリスクと対策は次のとおりで、著者の承認を得ている（approval-handoff-questions Q2）。

| リスク | 対策 |
|---|---|
| 本文の現在のページ数が分からない | 手元のコンパイル環境（B0）で最初に測る |
| 査読対応と図の追加で本文が増える | 約束した変更に優先度を付け、本文に入らないものは付録に回し、理由を対応表に書く |
| 採録論文の収集には外部サイトへのアクセスが要る | 公開ページだけを読み、使えた情報源をレポートに明記する |
| TeX Live のインストールが共有環境に影響する恐れ | ホームディレクトリ配下だけに入れる。sudo は使わず、コマンドは提示する |

## 範囲

- 範囲内と範囲外は scope-document のとおり。英語版の修正、GPU 実行、付録の節構成の変更は範囲外。
- 作業の単位は intent-backlog の B0〜B8。

## 編集の起点と基準（approval-handoff-questions Q1、Q3）

| ファイル | 役割 | sha256（2026-11-16 時点） |
|---|---|---|
| `iclr2027_conference_JP.tex` | 編集対象。既存の赤字 110 箇所を残し、その上に今回の修正を重ねる | `1664d882…bc1b42` |
| `iclr2027_conference_JP copy.tex` | 改稿前の基準。赤字の外に変更が無いかの差分確認に使う。編集しない | `1664d882…bc1b42`（編集対象と同一） |
| `iclr2027_conference_JP_moto.tex` | 投稿論文の日本語訳。英語版との対応を確認するときに使う。編集しない | `6985c466…78ccc6` |

## 作業の順序

1. 手元のコンパイル環境とコンパイルエラーの修正（B0、B1）
2. ICLR 適合性の精査（B2）
3. 査読対応と弱点の補強、数値の確認（B3、B4、B5、B8）
4. 本文を 10 ページに圧縮（B6）
5. 修正の記録の確認（B7）

## チーム

著者 1 人が判断し、Claude が編集と精査を行う（stakeholder-map）。

## Go / No-Go 推奨

**Go**。範囲、順序、リスク対策、編集の起点がすべて著者の回答で確定しており、次の段階（現状把握、要件分析）に進める。

## Assumptions & Open Questions

- [assumption] Overleaf のエラーの主因は、Overleaf プロジェクトに `figures/` の PDF 4 点と `tables/behavioral_aipsy_coupling_controls.tex` が無いことである（scope-document）。
