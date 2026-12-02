# タスク：日本語論文の査読対応改訂（作業記録 261114-jp-paper-revision）

対象: `iclr2027/ICLR_2027/iclr2027_conference_JP.tex`
正本の記録: `aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/`（code-generation-plan.md、code-summary.md）

## 実施手順（code-generation-plan.md の 23 手順）

- [x] Step 1 修正前の原稿のコピーを保存（`original/iclr2027_conference_JP.tex.before`、cmp で一致を確認）
- [x] Step 2 プリアンブルに `\usepackage{xcolor}` を追加（赤字にしない）
- [x] Step 3 静的検証スクリプトの作成と、修正前の基準値の記録
- [x] Step 4 Abstract 末尾の修正（修正 01）
- [x] Step 5 主要結果の表の修正（修正 09）
- [x] Step 6 §4.2 E4 段落、中間的構造の文、V1 考察の修正（修正 11・12）
- [x] Step 7 §4.4 Gate の限定、V3 考察、全体の考察の display（修正 15）
- [x] Step 8 H1 の再現性の訂正（修正 17・18・28）
- [x] Step 9 §5、§5.1、§7、全体の考察の「中間的」「ガードレールの基盤」（修正 20・21・23・29）
- [x] Step 10 第 1 段階の静的検証
- [x] Step 11 §1 の動機と貢献、§2 の新規性（修正 02・03）
- [x] Step 12 §3 の Self-Report、仮説の定義、スコアリングの等価性（修正 04・05・06）
- [x] Step 13 §4.1 の代替スコア、Reader–Self の解釈、追加統制（修正 07・08・24）
- [x] Step 14 §4.2 の標準化、E2 補足、E4 の陽性対照と診断（修正 10・25・26）
- [x] Step 15 §4.3 の情報消失、V2 の線形座標（修正 13・14）
- [x] Step 16 V3 結果の新設小節（Gate の表の入力、推定値、閾値、スコア感度）（修正 16・27）
- [x] Step 17 Teacher forcing と Limitations（修正 19・22）
- [x] Step 18 第 2 段階の静的検証
- [x] Step 19 図の配置（付録の図の複写、赤字の未作成プレースホルダ 4 件）（修正 30）
- [x] Step 20 `\ref{tab:v3_confirmatory_details}` の解決（修正 31）
- [x] Step 21 本文と付録の最終照合（4 つの整合性）
- [x] Step 22 修正記録（code-summary.md）
- [x] Step 23 traceability.json

## 未完了・要確認（詳細は code-summary.md の §4〜§6）

- [ ] H1 の符号決定時期の一次記録の確認（最重要。最終提出前）
- [ ] 未確認の数値 17 箇所の、元の解析結果との照合（Gate の表にない上下限と点推定値を含む）
- [ ] 赤字プレースホルダ（作図未完了）4 件：散布図、層別デコード可能性、層別因果効果、生成段階と層の関係図
- [ ] 付録の原図（`fig:overall_framework`）を残すか削除するかの判断（本文には複写を配置）
- [ ] Abstract の「強い行動的連動」など、修正対象外の表現の見直し
- [ ] V2 の小節見出しと §4.1 見出しの強さの見直し（赤字にしていない）
- [ ] 付録 A と付録 S.1・S.4・S.5・S.7 の該当箇所の特定（修正 21・29 の残り）
- [ ] 付録の表（表 14、表 19、表 22、付録 R）の差し替え（今回は本文の文章で補った）
- [ ] コンパイルの実施（未実施。PDF 表示の最終確認は別工程）
