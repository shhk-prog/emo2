# StageC2_dirs_scale_3b_llama (`stageC2_llama3b_v1`)

- **実行日時 (UTC)**: 2026-12-02T17:41:34.456567+00:00
- **目的（なぜ）**: E1-eval / E1-belief の 9 候補期待値・方向・S⊥・信頼性検証（置換200回/分割半分100回）および情動・評価・信念 3 状態の主角度共通性分析。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC2_extract_eval_belief_dirs.py --config tokkyo/configs/patent_simple.yaml --model-set scale_3b --family llama --emo-subspaces tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama/derived/subspaces.npz --device cuda --run-id stageC2_llama3b_v1
```

## 実行サマリ

- **model_id**: `meta-llama/Llama-3.2-3B-Instruct`
- **elapsed_sec**: `193.0`
- **eval_E_self_std**: `0.2138`
- **belief_E_self_std**: `0.3778`
