# Intent Statement

## Problem Statement

- ICLR 2027 の Rebuttal に向けた追加実験 G2〜G5 を、新しい Intent として計画し、承認のうえで実施する。[desc]
- 既存の R2/R3/G1 確認 Intent は変更しない。実験仕様と承認ゲートを先に設計し、GPU 実行は承認後に行う。[desc]
- 旧 R2/R3/G1 Intent を再開・承認・変更しない。[Q7]

## Target Customer

- 最終判断者はご本人（研究担当者）であり、実験の採否と結果の解釈を決める。[Q6]
- 成果は `rebuttal_draft.md` の該当箇所に、結果確認と承認のあとで反映される。[Q3]

## Success Metrics

- 承認済み実験が実行され、結果が独立した `run_id` として `results/rebuttal/` 配下に保存されている。[Q3][Q5]
- 否定的結果も保存され、検証と結果の解釈が記録されている。[Q3]
- 結果が `docs/rebuttal_iclr2027/rebuttal_draft.md` の該当箇所へ反映されている。ただし本文修正は結果確認・承認後に行う。[Q3]
- G2〜G5 の実験仕様、仮説、対照群、評価指標、成功基準が GPU 実行前に固定されている。[Q7]
- 既存の `results/raw`、`demo/cache`、過去の run と成果物が変更されていない。[Q5]
- 仕様変更、実験判断、否定的結果が `docs/decision_log.md` に記録されている。[Q5]
- 2026-11-18 の公開議論終了までに計画が収まっている。[Q6]

## Initiative Trigger

- ICLR 2027 Rebuttal の公開議論の終了日（2026-11-18）が計画上の制約である。[Q6]
- G2〜G5 の追加実験を、既存の R2/R3/G1 確認とは別の作業として行う必要がある。[desc]

## Initial Scope Signal

- Workflow-selected scope: `feature`（workflow-selected）。[scope]
- 範囲: G2〜G5 をすべて計画し、承認後に G2・G3 を先に実施する。G4・G5 は結果を見て判断する。[Q1]
- モデル範囲は実験ごとに設定する。G2 は Qwen2.5-1.5B-Instruct、G3 は 4 family の Instruct、G4 はまず Qwen Instruct、G5 はまず Qwen Instruct。G4・G5 の拡張とモデル範囲・実行規模は、仕様確定時に再承認する。[Q2]
- GPU 実行は `run_id` ごとに、コマンド、GPU・時間・メモリの見積り、dry-run 結果を提示して承認を取る。実行は SLURM の srun 内で行い、承認前には実行しない。[Q4]
- 今回の最初の版で扱わないこと: G6〜G9、論文 LaTeX への結果反映、G1-a の残り 3 モデルの再採点、Llama Instruct の正式再現性確認。[Q7]
- G5（E4 の再設計: 絶対状態の置換と陽性対照）は対象に含む。旧 G1 作業とは区別する。[Q7]
- G3 では Discovery と評価データを分離する。[Q7]
- 新規実験の前に計画を提示して承認待ちで停止する。Git コミットとサブエージェントは明示承認まで行わない。[Q7]

## Assumptions & Open Questions

None.
