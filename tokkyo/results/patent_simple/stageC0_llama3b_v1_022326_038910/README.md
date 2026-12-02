# StageC0_llama3b (`stageC0_llama3b_v1_022326_038910`)

- **実行日時 (UTC)**: 2026-12-02T17:38:04.980920+00:00
- **目的（なぜ）**: C0: 情動全6層メーター・m2_post・LOO D-self⊥-sup・環境層別AUROC・2×2位置集計（探索的）。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC0_reextract_and_analyze.py --config tokkyo/configs/patent_simple.yaml --model-set scale_3b --family llama --model-tag llama3b --stepb-dir tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama --extract --analyze --device cuda --run-id stageC0_llama3b_v1
```

## 実行サマリ

- **model_tag**: `llama3b`
- **best_layer**: `14`
- **n_auroc_rows**: `120`
- **elapsed_sec**: `878.9`
