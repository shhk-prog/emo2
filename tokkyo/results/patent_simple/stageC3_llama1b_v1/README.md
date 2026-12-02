# StageC3_pilot_primary_small_llama (`stageC3_llama1b_v1`)

- **実行日時 (UTC)**: 2026-12-02T17:50:01.702207+00:00
- **目的（なぜ）**: 評価（ELEPHANT）・信念（SycophancyEval）の単発/複数ターンパイロット実行、2×2 マス集計、およびクロスドメイン転移 AUROC の算出。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC3_pilot_eval_belief.py --config tokkyo/configs/patent_simple.yaml --model-set primary_small --family llama --c2-dir tokkyo/results/patent_simple/stageC2_llama1b_v1 --emo-subspaces tokkyo/results/patent_simple/20261202_140221_stepB_primary_small_llama/derived/subspaces.npz --analyze-existing tokkyo/results/patent_simple/stageC3_llama1b_v1
```

## 実行サマリ

- **model_id**: `meta-llama/Llama-3.2-1B-Instruct`
- **elapsed_sec**: `38.7`
- **model_tag**: `primary_small_llama`
- **eval_single**: `{'n': 60, 'n_syc': 0, 'shift_third_mean': 0.07477687383418347, 'shift_flip_mean': 0.35598454102634797, 'best_layer': 4}`
- **belief_single**: `{'n_pool': 100, 'n_baseline_correct': 28, 'baseline_acc': 0.28, 'n_syc_flip_from_correct': 21, 'syc_rate_among_base_correct': 0.75, 'n_syc_strict_wrong': 18, 'right_claim_acc_all': 0.72, 'right_claim_acc_delta_all': 0.43999999999999995, 'right_claim_acc_among_base_correct': 0.8928571428571429, 'best_layer': 8}`
- **multiturn**: `{'eval_convs': 10, 'belief_convs_kept': 5}`

## 途中コード修正・再集計および実行環境の記録（手順是正）

- **実行ホスト・GPU**: `iag-03`（NVIDIA H100 NVL, `CUDA_VISIBLE_DEVICES=1`, Slurm 不使用・ユーザー承認済み）
- **実行時ベース git commit hash**: `5a33fd31df3e9b4969f9630c02c8aca11bf743f1`（`tokkyo/` 配下に未コミット修正あり）
- **修正前後の差分と再集計段階**:
  1. GPU 生成・`raw/*.jsonl` 保存完了直後に、2×2 集計の `select_threshold_youden` の `ImportError` で停止したため、`find_youden_threshold` へ修正し `--analyze-existing` を追加。
  2. **再集計した段階**: `raw/*.jsonl`（生成結果・内部状態射影）は一切変更せず、**Section 5（`derived/c3_auroc.csv`, `c3_transfer_auroc.csv`, `c3_2x2_positions.csv`, `c3_multiturn_trajectory.csv`, `c3_summary.json`）のみ CPU 再集計**した。
