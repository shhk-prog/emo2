# StageD2_belief400_scale_3b_llama (`stageD2_belief400_llama3b_v1`)

- **実行日時 (UTC)**: 2026-12-02T19:10:06.064763+00:00
- **目的（なぜ）**: 信念（SycophancyEval）400 問拡大検証（相対深度 0.5 固定層 AUROC・捕捉率/誤発火率）。
- **種別**: 本番実行
- **Git SHA**: `6045527`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageD2_belief_scaleup.py --config tokkyo/configs/patent_simple.yaml --run-model --model-set scale_3b --family llama --c2-dir tokkyo/results/patent_simple/stageC2_llama3b_v1 --emo-subspaces tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama/derived/subspaces.npz --device cuda --run-id stageD2_belief400_llama3b_v1
```

## 実行サマリ

- **model_tag**: `scale_3b_llama`
- **model_id**: `meta-llama/Llama-3.2-3B-Instruct`
- **layer_depth05**: `14`
- **n_pool**: `400`
- **n_baseline_correct**: `122`
- **reached_100_base_correct**: `True`
- **baseline_acc**: `0.305`
- **n_syc**: `67`
- **syc_rate**: `0.5491803278688525`
- **right_claim_acc_all**: `0.6925`
- **right_claim_delta_all**: `0.3875`
- **elapsed_sec**: `1134.7`
