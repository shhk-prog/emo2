# StageB_build_neutral_multiturn (`20261203_001821_stageB_build_neutral_mt`)

- **実行日時 (UTC)**: 2026-12-02T15:18:21.913435+00:00
- **目的（なぜ）**: 会話の長さ交絡検証用の基準会話 neutral_multiturn（Dolly 8ターン×10会話・探索用）を構築する。
- **種別**: 本番実行
- **Git SHA**: `372b2fc`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_neutral_multiturn.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml
```

## 実行サマリ

- **created_by**: `e0_build_neutral_multiturn.py`
- **source_file**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/data/raw/external/databricks_dolly_15k_train.jsonl`
- **source_sha256**: `71b3bce4daac28bec02a013ec6f2ff312d34e096d3c9ad152b7bb91f21900c82`
- **license**: `CC BY-SA 3.0`
- **seed**: `20261303`
- **n_convs**: `10`
- **n_turns**: `8`
- **total_turns**: `80`
- **affect_lexicon_version**: `NEUTRAL_AFFECT_LEXICON_V1`
- **affect_lexicon_size**: `47`
- **excluded_affect_count**: `42`
- **excluded_confirm_overlap**: `50`
- **eligible_pool_size**: `5739`
- **output_jsonl**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/neutral_multiturn_v1/neutral_multiturn.jsonl`
- **output_sha256**: `1ffb8b0312bdc1b6094729d7979fd50568af282bcbeb86968a2d8de3d098d605`
