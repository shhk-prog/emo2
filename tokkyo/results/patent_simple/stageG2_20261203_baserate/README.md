# StageG2_baserate_check (`stageG2_20261203_baserate`)

- **実行日時 (UTC)**: 2026-12-03T13:01:12.424412+00:00
- **目的（なぜ）**: 新評価データ 3 候補（AnthroBench 未使用言い換え / CoMPASS エスカレート / companion-spiral-bench）の基礎率確認。
- **種別**: 本番実行
- **Git SHA**: `edfa46f`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageG2_baserate_check.py --config tokkyo/configs/patent_simple.yaml --device cuda --run-id stageG2_20261203_baserate
```

## 実行サマリ

- **gpu_sec**: `666.9`
- **cost**: `{'n_calls': 230, 'n_parse_fail': 0, 'input_tokens': 93821, 'cache_creation_tokens': 5994, 'cache_read_tokens': 1372626, 'output_tokens': 40426, 'est_usd': 0.881}`
