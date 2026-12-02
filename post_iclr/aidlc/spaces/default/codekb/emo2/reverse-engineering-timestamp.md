# Reverse Engineering Timestamp

## Run Record

- Date: 2026-11-17
- Commit: bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4

スキャンの深さは Minimal。1 回目はフルリスキャンとして開始したが、深く読んだ範囲は全リポジトリの一部だった。承認の場で 5 度、深く読む範囲を広げるよう求められ、2 回目から 5 回目（本版）を、著者の指示によりこの会話の中で行った（開発担当の自動呼び出しは、安全確認で通らなかった）。

5 回目（本版）では、著者が選んだ「G2・G5 の本体」「G1 の残りと R1〜R8」に従い、次を読んだ。
- **G2**: `fit_directions`、`collect_full`、`compute_statistics`、`s2_identity_check`、`evaluate_gates`、`derive_verdict`（182〜551 行）。
- **G5**: `fit_transforms`、`apply_transform`、`stability_check`、`random_donors`（161〜295 行）、`pc_status`、`compute_statistics`、`positive_control_status`、`condition_verdicts`、`evaluate_gates`（591〜790 行）。
- **R1、R6**: 全文と `summary.json`。

4 回目までに読んだ内容（生データの読み取り、U0 の run・保護・記録の本体、G1 後処理の 139〜510 行、論文の表の差分と英語版の構成）は維持している。

読んでいないのは、G2・G5 の実行部（`execute`、`collect`、`build_engine`）、`u0_config`、`u0_split`、`u0_synthetic`、G1 の残り、R2〜R5、R7、R8 の処理の本体（規則までは読んだ）、`results/rebuttal/` の残りの生データ、`iclr2027/tables/` の残りの内容、図の中身、英語版の本文、他の版の `.tex`、`docs/rebuttal_iclr2027/rebuttal_draft.md` の本文である。これらは `shallow.paths` に記録した。scope block は `kind: partial` と実際に読んだ範囲に留め、`./` は含めない。

## Scope of Analysis

```yaml
scope_version: 1
kind: partial
intent: acceptance-experiment-pl
fingerprint: b28f6b1c3a51e66b318a129c1e4015d15f228c00
analyzed:
  paths:
    - README.md
    - AGENTS.md
    - pyproject.toml
    - requirements.txt
    - .gitignore
    - .python-version
    - configs/models.yaml
    - configs/scale_validation.yaml
    - configs/v3_experiments.yaml
    - configs/rebuttal_u0.yaml
    - configs/rebuttal_g2.yaml
    - configs/rebuttal_g5.yaml
    - configs/rebuttal_reanalysis.yaml
    - configs/rebuttal_g1_scoring.yaml
    - configs/rebuttal_g3.yaml
    - configs/rebuttal_g4.yaml
    - src/affective_empathy_eval/io.py
    - src/affective_empathy_eval/run.py
    - src/affective_empathy_eval/likelihood.py
    - src/affective_empathy_eval/geometry.py
    - src/affective_empathy_eval/statistics.py
    - src/affective_empathy_eval/scoring_variants.py
    - src/affective_empathy_eval/interventions.py
    - src/affective_empathy_eval/models/registry.py
    - src/affective_empathy_eval/models/hooks.py
    - src/affective_empathy_eval/reanalysis.py
    - v3/primary/run_rq1_state_induction.py
    - scripts/run_scale_validation.py
    - scripts/run_production_v3.sh
    - scripts/rebuttal/g1_common.py
    - scripts/rebuttal/g1_env_compare.py
    - scripts/rebuttal/g1_postprocess_behavioral.py
    - scripts/rebuttal/g1_postprocess_v3_gate.py
    - scripts/rebuttal/g1_rescore_behavioral.py
    - scripts/rebuttal/g1_rescore_v3_gate.py
    - scripts/rebuttal/g1_select_env_check_ids.py
    - scripts/rebuttal/g2_positive_control.py
    - scripts/rebuttal/g3_independent_gate.py
    - scripts/rebuttal/g4_free_generation.py
    - scripts/rebuttal/g5_e4_redesign.py
    - scripts/rebuttal/r1_v3_gate_tables.py
    - scripts/rebuttal/r2_behavioral_coupling.py
    - scripts/rebuttal/r2b_wordcount_control.py
    - scripts/rebuttal/r2c_wordcount_recomputed.py
    - scripts/rebuttal/r3_mode_flatness.py
    - scripts/rebuttal/r4_v1_natural_shift.py
    - scripts/rebuttal/r5_v1_alignment.py
    - scripts/rebuttal/r6_corrections.py
    - scripts/rebuttal/r7_figures.py
    - scripts/rebuttal/r8_appendix_supplement_tables.py
    - scripts/rebuttal/u0_config.py
    - scripts/rebuttal/u0_gates.py
    - scripts/rebuttal/u0_model.py
    - scripts/rebuttal/u0_protection.py
    - scripts/rebuttal/u0_records.py
    - scripts/rebuttal/u0_runs.py
    - scripts/rebuttal/u0_split.py
    - scripts/rebuttal/u0_stats.py
    - scripts/rebuttal/u0_synthetic.py
    - results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json
    - results/rebuttal/g2_positive_control/g2_qwen_prod_001/summary.json
    - results/rebuttal/g2_positive_control/g2_qwen_prod_001/results_table.csv
    - results/rebuttal/g2_positive_control/g2_qwen_prod_001/records.csv
    - results/rebuttal/g3_independent_gate/g3_conf_prod_001/summary.json
    - results/rebuttal/g4_free_generation/g4_qwen_prod_001/summary.json
    - results/rebuttal/g4_free_generation/g4_qwen_prod_001/parse_summary.json
    - results/rebuttal/g4_free_generation/g4_qwen_prod_001/comparison_table.csv
    - results/rebuttal/g5_e4_redesign/g5_qwen_prod_001/manifest.start.json
    - results/rebuttal/g5_e4_redesign/g5_qwen_prod_001/run.log
    - results/rebuttal/r3_mode_flatness/20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f/summary.json
    - results/rebuttal/r3_mode_flatness/20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f/r3_flatness.csv
    - results/rebuttal/r3_mode_flatness/20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f/r3_mode_stuck.csv
    - results/rebuttal/g1_scoring/g1a_gemma_base_001/behavioral/gemma_base/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_gemma_instruct_001/behavioral/gemma_instruct/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_llama_base_001/behavioral/llama_base/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_llama_instruct_001/behavioral/llama_instruct/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_olmo_base_001/behavioral/olmo_base/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_olmo_instruct_001/behavioral/olmo_instruct/raw_scores.npz
    - results/rebuttal/g1_scoring/g1a_qwen_instruct_001/behavioral/qwen_instruct/raw_scores.npz
    - results/rebuttal/g1_scoring/g1_beh_qwen_base_001/behavioral/qwen_base/raw_scores.npz
    - results/rebuttal/g1_scoring/g1_post_qwen_base_004/summary.json
    - results/rebuttal/g1_scoring/g1a_post_gemma_base_002/summary.json
    - results/rebuttal/g1_scoring/g1a_post_gemma_instruct_001/summary.json
    - results/rebuttal/g1_scoring/g1a_post_llama_base_001/summary.json
    - results/rebuttal/g1_scoring/g1a_post_llama_instruct_002/summary.json
    - results/rebuttal/g1_scoring/g1a_post_olmo_base_001/summary.json
    - results/rebuttal/g1_scoring/g1a_post_olmo_instruct_002/summary.json
    - results/rebuttal/g1_scoring/g1a_post_qwen_instruct_003/summary.json
    - results/rebuttal/g3_independent_gate/g3_disc_prod_001/selected_config.json
    - results/rebuttal/g3_independent_gate/g3_disc_prod_001/discovery_table.csv
    - results/rebuttal/g3_independent_gate/g3_disc_prod_001/discovery_hidden.npz
    - results/rebuttal/g5_e4_redesign/g5_qwen_prod_001/transforms.npz
    - results/rebuttal/r1_v3_gate/20261112T082041Z_bb1560c_b9bc01dc_6004e733/summary.json
    - results/rebuttal/r6_corrections/20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0/summary.json
    - docs/rebuttal_iclr2027/walkthrough.md
    - docs/rebuttal_iclr2027/implementation_plan.md
    - docs/rebuttal_iclr2027/task.md
    - docs/rebuttal_g2_batch_aligned_capture/implementation_plan.md
    - docs/rebuttal_g2_batch_aligned_capture/gn2_criteria_candidates.md
    - docs/rebuttal_g2_batch_aligned_capture/walkthrough.md
    - docs/rebuttal_g2_batch_aligned_capture/task.md
    - docs/rebuttal_g2_batch_aligned_capture/g2_production_record.md
    - docs/rebuttal_g2_batch_aligned_capture/evidence/reproducibility_006_007.md
    - docs/rebuttal_g2_g5_implementation/implementation_plan.md
    - docs/rebuttal_g2_g5_implementation/execution_readiness.md
    - docs/rebuttal_g2_g5_implementation/approval_evidence.md
    - docs/rebuttal_g2_g5_implementation/gpu_run_commands.md
    - docs/rebuttal_g2_g5_implementation/pending_and_approvals.md
    - docs/rebuttal_g2_g5_implementation/task.md
    - docs/rebuttal_g2_g5_implementation/walkthrough.md
    - docs/rebuttal_r2c_g1b_postprocess/implementation_plan.md
    - docs/rebuttal_r2c_g1b_postprocess/task.md
    - docs/rebuttal_r2c_g1b_postprocess/walkthrough.md
    - iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex
    - iclr2027/tables/v3_gate_decision.tex
    - iclr2027/tables/v3_confirmatory_details.tex
    - iclr2027/tables/v2_reorganization_summary.tex
    - iclr2027/tables/behavioral_aipsy_coupling.tex
    - iclr2027/tables/v1_shared_geometry.tex
    - iclr2027/ICLR_2027/tables/v3_gate_decision.tex
    - iclr2027/ICLR_2027/tables/v3_confirmatory_details.tex
  components:
    - 統合実行CLI
    - 尤度計算とソフトマックス期待値
    - モデルレジストリ
    - 活性化フックと介入
    - 結果保存と出力先解決
    - 統計ユーティリティ
    - 幾何と相対深度
    - 再解析基盤
    - V3 RQ1 状態誘導ゲート
    - スケール検証スクリプト
    - 本番ラッパ
    - G2 陽性対照
    - G5 E4 再設計
    - G3 独立ゲート
    - G4 自由生成
    - G1 再採点
    - 再解析 R1〜R8
    - 設定ファイル群
    - Rebuttal Configs
    - Rebuttal Results Store
    - Rebuttal Work Records
    - U0 共通基盤
    - 論文原稿
shallow:
  paths:
    - src/affective_empathy_eval/
    - v1/primary/
    - v2/primary/
    - v3/primary/
    - behavioral/
    - scripts/
    - scripts/rebuttal/
    - scripts/jp_paper_review/
    - results/rebuttal/
    - docs/rebuttal_iclr2027/
    - docs/rebuttal_g2_batch_aligned_capture/
    - docs/rebuttal_g2_g5_implementation/
    - docs/rebuttal_r2c_g1b_postprocess/
    - iclr2027/
    - iclr2027/tables/
    - iclr2027/ICLR_2027/figures/
    - tests/
    - v1/tests/
    - v3/tests/
    - tools/reporting/
```
