# StageC2_dirs_primary_small_llama (`stageC2_llama1b_v1`)

- **実行日時 (UTC)**: 2026-12-02T17:39:55.587932+00:00
- **目的（なぜ）**: E1-eval / E1-belief の 9 候補期待値・方向・S⊥・信頼性検証（置換200回/分割半分100回）および情動・評価・信念 3 状態の主角度共通性分析。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC2_extract_eval_belief_dirs.py --config tokkyo/configs/patent_simple.yaml --model-set primary_small --family llama --emo-subspaces tokkyo/results/patent_simple/20261202_140221_stepB_primary_small_llama/derived/subspaces.npz --device cuda --run-id stageC2_llama1b_v1
```

## 実行サマリ

- **model_id**: `meta-llama/Llama-3.2-1B-Instruct`
- **elapsed_sec**: `126.8`
- **eval_E_self_std**: `0.0855`
- **belief_E_self_std**: `0.1269`
