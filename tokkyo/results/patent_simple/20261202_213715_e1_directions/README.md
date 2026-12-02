# E1_extract_directions (`20261202_213715_e1_directions`)

- **実行日時 (UTC)**: 2026-12-02T12:45:58.078974+00:00
- **目的（なぜ）**: EmoBank train から読者部分空間 R、自己部分空間 S、自己固有部分空間 S⊥、感情全般 E および中立重心 μ_neu を層ごとに構築する。
- **種別**: 本番実行
- **Git SHA**: `e3b5eb1`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --inputs /mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/inputs_v1.csv --run-id 20261202_213715_e1_directions --device cuda
```

## 実行サマリ

- **model_id**: `Qwen/Qwen2.5-1.5B-Instruct`
- **revision**: `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`
- **device**: `cuda`
- **limit**: `None`
- **is_smoke_test**: `False`
- **emobank_split_for_directions**: `all`
- **n_emobank_used**: `1000`
- **n_neutral_centroid**: `50`
- **layers**: `[8, 11, 14, 16, 19, 23]`
- **chat_template_sha256**: `cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f`
