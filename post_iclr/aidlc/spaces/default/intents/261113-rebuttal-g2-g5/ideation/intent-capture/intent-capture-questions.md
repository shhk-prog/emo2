# Intent Capture 質問

## Sources

- [desc] Initial description: "ICLR 2027 RebuttalのG2〜G5を新しいIntentで計画・実施する。既存のR2/R3/G1確認Intentは変更しない。まず実験仕様と承認ゲートを設計し、GPU実行は承認後に行う。"
- [scope] Workflow-selected scope: `feature`.

参考（出典登録外・回答の選択肢を作るための文脈）: `docs/rebuttal_iclr2027/rebuttal_draft.md` §4.2 に G2〜G5 の定義があります。G2 は V3 の陽性対照、G3 は Gate の再評価、G4 は自由生成との比較、G5 は E4 の再設計（絶対状態の置換と陽性対照）です。

## Q1. [研究設計] この Intent で扱う範囲

G2〜G5 のうち、この Intent で「計画」と「実施」をどこまで行いますか。実験仕様の設計は全てで行う前提です。実施の範囲により、後続の承認ゲートの数が変わります。

- A. G2〜G5 をすべて計画し、承認後にすべて実施する
- B. G2〜G5 をすべて計画し、承認後に G2・G3 を先に実施、G4・G5 は結果を見て判断する
- C. G2〜G5 をすべて計画するだけにし、実施は別の Intent で行う
- D. Not yet defined
- X. Other (please specify)

[Answer]:B

## Q2. [研究設計] 対象モデルの範囲

追加実験をどのモデルで行いますか。GPU 時間の見積り（G2 は 1 family あたり 10–20 分、G3 は 4 family × 2 部位で約 1.5 時間、G5 は 8 モデルで約 8–12 GPU 時間）に直結します。

- A. 主要 1 モデル（Qwen2.5-1.5B-Instruct）のみ
- B. 4 family の Instruct モデル
- C. `primary_small` の 8 モデル（Base と Instruct の対）
- D. Not yet defined
- X. Other (please specify)

[Answer]:X
実験ごとに対象モデルを設定する。

G2：Qwen2.5-1.5B-Instructを最初の陽性対照とする。

G3：4 familyのInstructモデルを基本対象とする。

G4：まずQwen Instructで自由生成を検証し、拡張は別途承認する。

G5：まずQwen Instructで絶対状態パッチングと陽性対照を検証し、8モデルへの拡張は別途承認する。
モデル範囲と実行規模は、仕様確定時に再承認する。

## Q3. [研究設計] 成功の基準と結果の使い方

この Intent が完了した、と言える状態は何ですか。結果が Rebuttal 本文にどう入るかによって、必要な記録の厳密さが変わります。

- A. 各実験の仕様書、承認済みの実行、保存された結果（別 `run_id`）まで。本文への反映は別作業
- B. A に加えて、結果を `docs/rebuttal_iclr2027/rebuttal_draft.md` の該当箇所（「未実施」の記述）に反映するところまで
- C. 仕様書と承認ゲートの設計のみ（実行と反映は次の Intent）
- D. Not yet defined
- X. Other (please specify)

[Answer]:B
承認済み実験の実行、独立run_idへの結果保存、検証、結果の解釈、rebuttal_draft.mdへの反映までを対象とする。ただし、否定的結果も保存し、本文修正は結果確認・承認後に行う。

## Q4. [GPU 運用] GPU 実行の承認の粒度

GPU 実行は承認後に行う、とのご指示です。承認をどの単位で取りますか。

- A. 実験（G2、G3、G4、G5）ごとに、コマンドと概算時間を提示して承認を取る
- B. 実行（`run_id`）ごとに承認を取る（dry-run → 本番の 2 段階を含む）
- C. 全実験をまとめた 1 回の承認で実行する
- D. Not yet defined
- X. Other (please specify)

[Answer]:B
run_idごとに実行コマンド、GPU・時間・メモリの見積り、dry-run結果を提示して承認を取る。GPU実行はすべてSLURMのsrun内で行う。承認前には実行しない。実行はこちらで行う．

## Q5. [記録・規約] 既存成果物と実験仕様変更の扱い

既存の `results/` や R2/R3/G1 の Intent は変更しない前提です。新しい実験の出力先と記録の方針を選んでください。

- A. 出力は `results/rebuttal/` 配下の新しい `run_id` に分離し、仕様変更は `docs/decision_log.md` に「感度分析・追加解析」として記録する
- B. A に加えて、既存の `*/results/raw` には一切書かず、デモ用の隔離先（`demo/cache`）も使わない
- C. Not yet defined
- X. Other (please specify)

[Answer]:B
results/rebuttal/配下に新規run_idで保存する。既存のresults/raw、demo/cache、過去のrunや成果物は変更しない。仕様変更・実験判断・否定的結果もdecision_log.mdに記録する。

## Q6. [関係者] 判断者と期限

実験の採否や結果の解釈を最終的に決めるのは誰ですか。また、Rebuttal の提出期限は計画に影響しますか。

- A. ご本人のみが決める。期限は明確に決まっていない
- B. ご本人が決めるが、共著者への確認が必要。期限は明確に決まっていない
- C. ご本人が決め、Rebuttal 期間の期限が計画の制約になる（期限は回答欄に記入）
- D. Not yet defined
- X. Other (please specify)

[Answer]:C
最終判断者は本人。2026-11-18の公開議論終了を計画上の制約とする。

## Q7. [研究設計] 今回の最初の版で扱わないこと

この最初の版で「やらない」ことを選んでください（複数選択可、該当するものをすべて）。

- A. G6〜G9（候補系列の変更、非感情の対照課題、スケール検証、ロールプレイ条件）
- B. G1 の残り（未検証 4 モデルの Behavioral、V1 E4）
- C. 論文本文（LaTeX）への数値の反映
- D. None（除外するものはない）
- X. Other (please specify)

[Answer]: A、C、X
G6〜G9、および論文LaTeXへの結果反映は今回の対象外。
また、G1-aの残り3モデルの再採点とLlama Instructの正式再現性確認も別作業とする。
ただし、G5として定義されている「E4の再設計（絶対状態の置換と陽性対照）」は今回の対象に含める。旧G1作業と混同しないこと。


追加条件：

旧R2/R3/G1 Intentを再開・承認・変更しない。

G2〜G5の実験仕様、仮説、対照群、評価指標、成功基準をGPU実行前に固定する。

G3ではDiscoveryと評価データを分離する。

新規実験前に計画を提示して承認待ちで停止する。

Gitコミットとサブエージェントは明示承認まで禁止する

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
