# 修正内容の確認 (Walkthrough)：post-ICLR 全実験統合サマリーおよび最終整合性監査

## 1. 実施概要

CPU のみ・完全読み取り専用（既存コード・原データ・実験結果・ICLR 原本への変更なし）で、post-ICLR の全実験結果（Rebuttal G2〜G8、Future E1、Future E2、Future E3 `scale_3b`）を集計・検証し、統合レポートおよび最終整合性監査レポートを作成した。

## 2. 作成したドキュメント

- [post_iclr_integrated_results_summary.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/docs/post_iclr_final_summary_and_audit/post_iclr_integrated_results_summary.md)：G2〜G8・Future E1〜E3 `scale_3b` の全定量比較表、Future E2 CPU 解析最終整理、および保護・整合性監査結果の正本レポート。
- [task.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/docs/post_iclr_final_summary_and_audit/task.md)：作業チェックリスト。
- [implementation_plan.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/docs/post_iclr_final_summary_and_audit/implementation_plan.md)：集計・監査の方針と制約。
- [walkthrough.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/docs/post_iclr_final_summary_and_audit/walkthrough.md)：本ファイル。

## 3. 検証・監査結果の要約

- **ICLR 提出原本の保護**：`emo2/iclr2027_submitted/`・`src/emo2_iclr2027_frozen/` および `post_iclr/` 内 5 箇所の参照リンクすべてが `[READONLY]`（`writable=NO`）。
- **固定コードの整合性**：`u0_model.py`（`9eae248d...`）・`u0_synthetic.py`（`34dde4a4...`）の SHA-256 が事前登録値と完全一致。
- **全 manifest の保護違反チェック**：`results/rebuttal/`（完了 143 件、うち保護検査あり 102 件すべて `unchanged=True`）および `results/future/`（完了 14 件すべて `unchanged=True`）ともに **違反 0 件**。
- **Future E2 の CPU 集計**：完了済み GPU 出力（`e2_asm*`, `e2_null*`）に対して `e2_state_space.analyze_variant` を読み取り専用で適用し、`qwen_instruct`（`robust_all=True`, 識別性は `vad27_restricted` 以外で全通過）および `qwen_base`（全空間で同符号・高相関）の数値と H100 vs 旧 GPU 環境差（`0.0005〜0.0032`）を記録した。
