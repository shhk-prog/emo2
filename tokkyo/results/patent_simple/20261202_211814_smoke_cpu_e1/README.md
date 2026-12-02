# E1_extract_directions (`20261202_211814_smoke_cpu_e1`)

- **実行日時 (UTC)**: 2026-12-02T12:20:18.041929+00:00
- **目的（なぜ）**: EmoBank train から読者部分空間 R、自己部分空間 S、自己固有部分空間 S⊥、感情全般 E および中立重心 μ_neu を層ごとに構築する。
- **種別**: 本番実行
- **Git SHA**: `51bf417`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --run-id 20261202_211814_smoke_cpu_e1 --inputs /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_211719_smoke_cpu_e0/derived/inputs_v1.csv --limit 5 --device cpu
```

## 実行サマリ

- **model_id**: `Qwen/Qwen2.5-1.5B-Instruct`
- **revision**: `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`
- **device**: `cpu`
- **limit**: `5`
- **is_smoke_test**: `True`
- **emobank_split_for_directions**: `all`
- **n_emobank_used**: `5`
- **n_neutral_centroid**: `5`
- **layers**: `[8, 11, 14, 16, 19, 23]`
- **chat_template_sha256**: `cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f`
