# StageC0_llama1b (`stageC0_llama1b_v1_022326_248877`)

- **実行日時 (UTC)**: 2026-12-02T17:37:17.424077+00:00
- **目的（なぜ）**: C0: 情動全6層メーター・m2_post・LOO D-self⊥-sup・環境層別AUROC・2×2位置集計（探索的）。
- **種別**: 本番実行
- **Git SHA**: `e6b5ec4`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageC0_reextract_and_analyze.py --config tokkyo/configs/patent_simple.yaml --model-set primary_small --family llama --model-tag llama1b --stepb-dir tokkyo/results/patent_simple/20261202_140221_stepB_primary_small_llama --extract --analyze --device cuda --run-id stageC0_llama1b_v1
```

## 実行サマリ

- **model_tag**: `llama1b`
- **best_layer**: `8`
- **n_auroc_rows**: `120`
- **elapsed_sec**: `831.2`
