# StageB_neutral_multiturn_scale_3b_llama (`20261202_152724_stageB_llama3b`)

- **実行日時 (UTC)**: 2026-12-02T15:32:03.730262+00:00
- **目的（なぜ）**: neutral_multiturn (8ターン×10会話) の C-none 実行と、m2_adj_turn / m2_adj_len による会話長交絡の切り分け解析。
- **種別**: 本番実行
- **Git SHA**: `7d8c4c2`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageB_neutral_multiturn.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --model-set scale_3b --family llama --stepb-dir /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama --run-id 20261202_152724_stageB_llama3b --device cuda
```

## 実行サマリ

- **model_id**: `meta-llama/Llama-3.2-3B-Instruct`
- **stepb_dir**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama`
- **elapsed_sec**: `204.6`
- **track_layers**: `[14, 19, 23]`
