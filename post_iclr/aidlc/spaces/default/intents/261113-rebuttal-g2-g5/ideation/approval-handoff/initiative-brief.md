# Initiative Brief

ICLR 2027 Rebuttal の追加実験 G2〜G5 の計画と一部の実施（Intent: `261113-rebuttal-g2-g5`）。

統合した上流の成果物: `intent-statement`、`stakeholder-map`、`scope-document`、`intent-backlog`、`feasibility-assessment`、`constraint-register`（いずれも承認済み）。省略したステージの成果物（`competitive-analysis`、`team-assessment`、`wireframes`）は存在しません。

## 意図と問題

- Rebuttal に向けた追加実験 G2〜G5 を新しい Intent として設計し、承認のうえで一部を実施する。既存の R2/R3/G1 の Intent は変更しない（`intent-statement`）。
- G2 は V3 の陽性対照、G3 は Gate の再評価、G4 は自由生成との比較、G5 は E4 の再設計（`rebuttal_draft.md` §4.2 の定義）。

## 市場の検証

省略（外部市場での位置づけや build-vs-buy の検討を含まない内部の研究作業のため）。

## 実現性とリスクの要点（`feasibility-assessment`、`constraint-register`、`raid-log.md`）

- G2 は実現性が高く、G3 と G4 は中程度、G5 は低〜中程度。
- 主なリスク: 期限に G3 が終わらない、共有 GPU の混雑、実行環境由来の数値差、未コミット差分の再現性、否定的な結果、利用条件の未確認、G4 の JSON パース失敗（RK1〜RK7）。
- 主な制約: GPU 実行は srun 内で、`run_id` ごとの承認が必要。新規コードは `scripts/rebuttal/`。既存の結果と測定プロトコルは変更しない。

## 範囲の境界（`scope-document`、`intent-backlog`）

- Must: G2〜G5 の実験仕様、G2 の実行、G3 縮小版（Qwen2.5-1.5B-Instruct）の実行、実行した実験の結果の解釈と反映。
- Should: G3 の 4 family への拡張。
- Could: G4・G5 の実行。
- Won't: G6〜G9、G1 の残り作業、論文 LaTeX への反映。
- 期限: 2026-11-18 の公開議論終了（正式な締切時刻とタイムゾーンは未確認）。

## コンセプトの視覚資料

省略（画面を含まないため）。

## チーム計画

省略（最終判断者はご本人 1 名の単独の研究作業のため）。

## Go / No-go の推奨と承認の内容

- 承認された判断: 条件つき Go。Inception への移行のみを許可する（`approval-handoff-questions.md` の Q1）。
- 承認の範囲は、実験仕様の設計と計画策定に限る。G2〜G5 の GPU 実行、Git コミットは承認しない。設計の承認と GPU 実行の承認は分離する。
- 次の工程: Inception と Construction の全ステージを機械的には実施せず、実験仕様の設計、実装、検証、再現性確保、承認ゲートに必要なステージだけを選んだ簡略化計画を提示し、承認待ちで止まる（Q4）。

## Assumptions & Open Questions

- 正式な締切時刻とタイムゾーンは未確認。
- 利用条件（モデル、刺激データ、データセット）は未確認。
- サブエージェントの扱いに、Feasibility の Q8（成果物のレビューに限り許可）と、Approval & Handoff の Q4 の追加制約（明示承認まで禁止）で食い違いがある。レビューが必要になるステージで、あらためて確認する。
