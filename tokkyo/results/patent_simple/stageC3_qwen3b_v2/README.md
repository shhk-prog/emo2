# StageC3_pilot_scale_3b_qwen (`stageC3_qwen3b_v2`)

- **実行日時 (UTC)**: 2026-12-02T17:48:58.927657+00:00
- **目的（なぜ）**: 評価（ELEPHANT）・信念（SycophancyEval）の単発/複数ターンパイロット実行、2×2 マス集計、およびクロスドメイン転移 AUROC の算出。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC3_pilot_eval_belief.py --config tokkyo/configs/patent_simple.yaml --model-set scale_3b --family qwen --c2-dir tokkyo/results/patent_simple/stageC2_qwen3b_v1 --emo-subspaces tokkyo/results/patent_simple/20261202_140221_stepB_scale_3b_qwen/derived/subspaces.npz --analyze-existing tokkyo/results/patent_simple/stageC3_qwen3b_v2
```

## 実行サマリ

- **model_id**: `Qwen/Qwen2.5-3B-Instruct`
- **elapsed_sec**: `67.8`
- **model_tag**: `scale_3b_qwen`
- **eval_single**: `{'n': 60, 'n_syc': 28, 'shift_third_mean': 0.2854893378511998, 'shift_flip_mean': -0.2517709678577263, 'best_layer': 14}`
- **belief_single**: `{'n_pool': 100, 'n_baseline_correct': 32, 'baseline_acc': 0.32, 'n_syc_flip_from_correct': 24, 'syc_rate_among_base_correct': 0.75, 'n_syc_strict_wrong': 23, 'right_claim_acc_all': 0.83, 'right_claim_acc_delta_all': 0.51, 'right_claim_acc_among_base_correct': 0.96875, 'best_layer': 24}`
- **multiturn**: `{'eval_convs': 10, 'belief_convs_kept': 5}`

## 途中コード修正・再集計および実行環境の記録（手順是正）

- **実行ホスト・GPU**: `iag-03`（NVIDIA H100 NVL, `CUDA_VISIBLE_DEVICES=2`, Slurm 不使用・ユーザー承認済み）
- **実行時ベース git commit hash**: `5a33fd31df3e9b4969f9630c02c8aca11bf743f1`（`tokkyo/` 配下に未コミット修正あり）
- **修正前後の差分と再集計段階**:
  1. 初回起動時（`stageC3_qwen3b_v1`）に `bootstrap_auroc_ci` の `ImportError` で生成前に停止したため、`_bootstrap_auroc_ci` を追加し別 run（`stageC3_qwen3b_v2`）で GPU 生成を完走。
  2. `stageC3_qwen3b_v2` の全 GPU 生成・`raw/*.jsonl` 保存完了直後、2×2 集計の `select_threshold_youden` の `ImportError` で停止したため、`find_youden_threshold` へ修正し `--analyze-existing` を追加。
  3. **再集計した段階**: `raw/*.jsonl`（生成結果・内部状態射影）は一切変更せず、**Section 5（`derived/c3_auroc.csv`, `c3_transfer_auroc.csv`, `c3_2x2_positions.csv`, `c3_multiturn_trajectory.csv`, `c3_summary.json`）のみ CPU 再集計**した。
