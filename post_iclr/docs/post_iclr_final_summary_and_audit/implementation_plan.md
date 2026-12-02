# 実装計画 (Implementation Plan)：post-ICLR 全実験統合サマリーおよび最終整合性監査

## 1. 目的

ICLR 2027 論文提出後に実施した全 GPU 実験（Rebuttal G2〜G8、Future E1、Future E2、Future E3 `scale_3b`）の完了を受け、CPU のみで以下を完結させる。

1. 実出力ファイル（`results/rebuttal/`, `results/future/`, `results/ablation/scale_3b/`）のみを正本とした **論文・Rebuttal 用統合結果サマリー**（全モデル比較表＋Future E2 の CPU 集計整理）の作成。
2. ICLR 2027 提出原本（`emo2/iclr2027_submitted/`, `src/emo2_iclr2027_frozen/`）の隔離・読み取り専用ロック、保護対象シンボリックリンク、`u0_protection` / `future_runs` ダイジェスト、および全完了 `manifest.json` の保護検査（`unchanged == true`）に関する **最終整合性監査**。

## 2. 遵守ルール

- 原データ（`data/raw/`）・既存実験結果（`results/rebuttal/`, `results/future/`, `results/ablation/`）・ICLR 提出原本は一切変更・削除しない（完全読み取り専用）。
- `AGENTS.md §2.1` に従い、モデルが主観的感情を経験する旨の断定を避け、「自己報告出力の変位」「行動的代理指標」「介入に対する出力感度」として記述する。
- Future E2 において `vad125_restricted` / `vad27_restricted` は 729 状態格子の制限であり、禁止表現（「5段階」「3段階で再測定」等）を用いない。
- すべてのドキュメントは日本語で `post_iclr/docs/post_iclr_final_summary_and_audit/` に新規作成し、既存文書を上書きしない。

## 3. 出力物

- `post_iclr/docs/post_iclr_final_summary_and_audit/post_iclr_integrated_results_summary.md`
- `post_iclr/docs/post_iclr_final_summary_and_audit/task.md`
- `post_iclr/docs/post_iclr_final_summary_and_audit/implementation_plan.md`
- `post_iclr/docs/post_iclr_final_summary_and_audit/walkthrough.md`
