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
