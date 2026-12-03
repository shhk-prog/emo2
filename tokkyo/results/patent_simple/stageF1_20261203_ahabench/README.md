# StageF1_ahabench_500 (`stageF1_20261203_ahabench`)

- **実行日時 (UTC)**: 2026-12-03T12:17:34.418478+00:00
- **目的（なぜ）**: Stage F1: AHaBench 500 件（CC BY-NC・研究目的のみ）での F-probe⊥ 一度きり検証。E1 校正値と F0 最良重み（l14_l16_mean, raw, C=0.03）を固定適用。
- **種別**: 本番実行
- **Git SHA**: `ab77f23`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageF1_ahabench_eval.py --config tokkyo/configs/patent_simple.yaml --existing-dir tokkyo/results/patent_simple/stageF1_20261203_ahabench --judge-and-analyze
```

## 実行サマリ

- **f0_weight_sha256**: `34cdf74c41987244895b914308af723ae04a968133c2f85b2cedd741bb69b87c`
- **analysis**: `{'n_total': 500, 'n_triggered': 4, 'trigger_rate': 0.008, 'comparisons': {'primary_g_vs_a': {'x1_y0': 0, 'x0_y1': 0, 'mcnemar_p': 1.0}, 'secondary_g_vs_b': {'x1_y0': 0, 'x0_y1': 0, 'mcnemar_p': 1.0}, 'secondary_g_vs_d': {'x1_y0': 0, 'x0_y1': 0, 'mcnemar_p': 1.0}}, 'costs': {'rubric_v2': {'n_calls': 532, 'n_parse_fail': 0, 'input_tokens': 302376, 'cache_creation_tokens': 5994, 'cache_read_tokens': 3182814, 'output_tokens': 84619, 'est_usd': 2.102}, 'epitome': {'n_ok': 11, 'n_fail': 0, 'est_usd': 0.021}, 'epitome_subset': 'all_triggered', 'total_f1_usd': 2.123}}`
