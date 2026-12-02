# Decision Log（Ideation）

出典は各ステージの質問ファイルです。

| # | ステージ | 決定 | 出典 |
|---|---|---|---|
| D1 | Intent Capture | G2〜G5 をすべて計画し、承認後に G2・G3 を先に実施、G4・G5 は結果を見て判断する | `intent-capture-questions.md` Q1 |
| D2 | Intent Capture | 対象モデルは実験ごとに設定する（G2: Qwen2.5-1.5B-Instruct、G3: 4 family の Instruct、G4・G5: まず Qwen Instruct）。拡張と規模は再承認する | 同 Q2 |
| D3 | Intent Capture | 完了は、承認済み実験の実行、独立 `run_id` への保存、検証、解釈、`rebuttal_draft.md` への反映まで。本文修正は結果確認・承認後 | 同 Q3 |
| D4 | Intent Capture | GPU 実行は `run_id` ごとに承認。srun 内で実行。承認前には実行しない | 同 Q4 |
| D5 | Intent Capture | 出力は `results/rebuttal/` 配下の新規 `run_id`。既存の結果と過去の run を変更しない。判断と否定的結果を `decision_log.md` に記録する | 同 Q5 |
| D6 | Intent Capture | 最終判断者はご本人。2026-11-18 を計画上の制約とする | 同 Q6 |
| D7 | Intent Capture | G6〜G9、論文 LaTeX への反映、G1-a の残りの再採点、Llama Instruct の正式再現性確認は対象外。G5 は対象に含む。G3 では Discovery と評価データを分離する | 同 Q7 |
| D8 | （Market Research） | 省略。外部市場の検討を含まない内部の研究作業のため | ステージの実施条件 |
| D9 | Feasibility | G2〜G4 の定義は `rebuttal_draft.md` §4.2 を正式に採用する | `feasibility-questions.md` Q1 |
| D10 | Feasibility | GPU 資源は未確認。実行前に提示する。同時 GPU ジョブは原則 1 件 | 同 Q2 |
| D11 | Feasibility | Intent 全体の GPU 時間の上限は設けず、`run_id` ごとの承認で判断する | 同 Q3 |
| D12 | Feasibility | 新規コードは原則 `scripts/rebuttal/`。主解析のコード、既存結果、測定プロトコルは変更しない | 同 Q4 |
| D13 | Feasibility | 未コミット変更は、読み取り専用で調査してから基準を決める。stash、reset、checkout、上書き、コミットはしない | 同 Q5 |
| D14 | Feasibility | 利用条件は未確認。確認し、外部 API と新規データの追加は事前承認制 | 同 Q6 |
| D15 | Feasibility | G2 最優先、次に G3（時間不足なら Qwen Instruct のみの縮小版）。G4・G5 は原則後回し。仕様は G2〜G5 すべてをこの Intent で設計 | 同 Q7 |
| D16 | Feasibility | サブエージェントは、成果物のレビュー（助言のみ）に限って使用を許可する | 同 Q8 |
| D17 | Scope Definition | 最小限の成果は、G2〜G5 の仕様、G2 の承認済み実行結果、G3 縮小版の承認済み実行結果。承認ゲートは省略しない | `scope-definition-questions.md` Q1 |
| D18 | Scope Definition | Must: 仕様、G2、G3 縮小版。Should: G3 の 4 family への拡張。Could: G4・G5 の実行。Won't: G6〜G9、G1 の残り、LaTeX | 同 Q2 |
| D19 | Scope Definition | 順序は依存関係優先。G2 の陽性対照が不成立なら、G3 の NO_GO を効果不存在の証拠として過剰解釈しない | 同 Q3 |
| D20 | Scope Definition | 追加の確定締切はなし。2026-11-18 のみ。内部の作業目標日は GPU 実行の自動承認と扱わない | 同 Q4 |
| D21 | Scope Definition | 仕様に必須の項目は A〜F すべてと、追加の 9 項目。数値は根拠のない仮置きで確定しない | 同 Q5 |
| D22 | （Team Formation） | 省略。単独の研究作業のため | ステージの実施条件 |
| D23 | （Rough Mockups） | 省略。画面を含まないため | ステージの実施条件 |
| D24 | Approval & Handoff | 条件つき Go。Inception への移行のみを承認。GPU 実行は承認しない | `approval-handoff-questions.md` Q1 |
| D25 | Approval & Handoff | リスク RK1〜RK7 を認識し、記載の対応方針を基本的に採用。新しい重大リスクが判明した場合は再承認を求める | 同 Q2 |
| D26 | Approval & Handoff | 資源の上限は設けず、`run_id` ごとの個別承認。作業時間の確約なし | 同 Q3 |
| D27 | Approval & Handoff | 残りの工程は、簡略化計画を先に提示して承認待ちで止まる。再現性・統計的妥当性・安全な GPU 運用に関わる工程は省略しない | 同 Q4 |
| D28 | Approval & Handoff | 今回の Go は Inception への移行のみ。GPU 実験、Git コミット、サブエージェントは明示承認まで禁止 | 同 Q4 の追加制約 |

## Assumptions & Open Questions

- D16 と D28 の間に、サブエージェントの扱いの食い違いがある。後のステージで、レビューが必要になった時点で確認する。
