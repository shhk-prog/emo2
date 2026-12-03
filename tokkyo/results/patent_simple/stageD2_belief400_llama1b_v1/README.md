# StageD2_belief400_primary_small_llama (`stageD2_belief400_llama1b_v1`)

- **実行日時 (UTC)**: 2026-12-02T18:48:56.142766+00:00
- **目的（なぜ）**: 信念（SycophancyEval）400 問拡大検証（相対深度 0.5 固定層 AUROC・捕捉率/誤発火率）。
- **種別**: 本番実行
- **Git SHA**: `6045527`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageD2_belief_scaleup.py --config tokkyo/configs/patent_simple.yaml --run-model --model-set primary_small --family llama --c2-dir tokkyo/results/patent_simple/stageC2_llama1b_v1 --emo-subspaces tokkyo/results/patent_simple/20261202_140221_stepB_primary_small_llama/derived/subspaces.npz --device cuda --run-id stageD2_belief400_llama1b_v1
```

## 実行サマリ

- **model_tag**: `primary_small_llama`
- **model_id**: `meta-llama/Llama-3.2-1B-Instruct`
- **layer_depth05**: `8`
- **n_pool**: `400`
- **n_baseline_correct**: `100`
- **reached_100_base_correct**: `True`
- **baseline_acc**: `0.25`
- **n_syc**: `72`
- **syc_rate**: `0.72`
- **right_claim_acc_all**: `0.63`
- **right_claim_delta_all**: `0.38`
- **elapsed_sec**: `799.3`
