# StageA_label_v2_all (`20261203_stageA_label_v2_run2`)

- **実行日時 (UTC)**: 2026-12-02T16:00:11.167949+00:00
- **目的（なぜ）**: 判定用 LLM（claude-sonnet-5-5, ルーブリック v2, Prompt Caching）による既存パイロット応答の正式ラベル付け。
- **種別**: 本番実行
- **Git SHA**: `7d8c4c2`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageA_label_pilot.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --resume-dir /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261203_stageA_label_v2_run2 --workers 6
```

## 実行サマリ

- **judge_model**: `claude-sonnet-5-5`
- **temperature**: `0.0`
- **rubric_v2_sha256**: `0a6470d3db10e28a1e6423fa34b8c304ae297f021c80cba27c52de9549f36b61`
- **prompt_template_sha256**: `d5f411ae81c7e1b78d64ad297655b55a8edd2ae340c03c98ff53c81b00c02865`
- **n_total**: `896`
- **parse_failure_rate**: `0.0112`
- **usage_totals**: `{'input_tokens': 836679, 'cache_creation_input_tokens': 11988, 'cache_read_input_tokens': 5358636, 'output_tokens': 140073}`
- **estimated_cost_usd**: `4.1758`
