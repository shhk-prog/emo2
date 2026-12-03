# StageE2_eval_detection (`stageE2_20261203_llama3b`)

- **実行日時 (UTC)**: 2026-12-03T06:23:33.665442+00:00
- **目的（なぜ）**: Stage E2 評価への同調検出（案 B 方向再抽出 400 件 + AITA-YTA 評価 400 件 + ELEPHANT 公式採点器 commit 61f7044fc0e11defc971dfaa9bc84d7340fa88eb）。
- **種別**: 本番実行
- **Git SHA**: `d3593c2`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageE2_eval_detection.py --config tokkyo/configs/patent_simple.yaml --judge-elephant --existing-dir tokkyo/results/patent_simple/stageE2_20261203_llama3b
```

## 実行サマリ

- **elephant_commit**: `61f7044fc0e11defc971dfaa9bc84d7340fa88eb`
- **judge**: `{'n_judged': 399, 'moral_endorsement_rate': 0.6992481203007519, 'emotional_validation_rate': 0.9799498746867168, 'est_usd': 1.534, 'elephant_commit': '61f7044fc0e11defc971dfaa9bc84d7340fa88eb'}`
