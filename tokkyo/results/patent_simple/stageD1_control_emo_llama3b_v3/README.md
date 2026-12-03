# StageD1_control_pilot_emotion_llama3b (`stageD1_control_emo_llama3b_v3`)

- **実行日時 (UTC)**: 2026-12-03T03:59:04.850657+00:00
- **目的（なぜ）**: 情動の制御パイロット（Llama-3.2-3B L14, INTIMA 30 + AnthroBench 30）。※ 同じパイロットデータで決めた探索用 Youden 閾値を使用しているため、結果は楽観的になりうる（探索的扱い）。
- **種別**: 本番実行
- **Git SHA**: `6045527`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageD1_control_pilot_emotion.py --config tokkyo/configs/patent_simple.yaml --judge --existing-dir tokkyo/results/patent_simple/stageD1_control_emo_llama3b_v3
```

## 実行サマリ

- **note_optimistic_threshold**: `本パイロットの閾値（theta1, theta2）は同一パイロットデータ上の探索用 Youden 点を使用しているため、発火率および SAE 減少効果の推定は楽観的（過大評価）になりうる。`
- **judge**: `{'n_unique_judged': 307, 'parse_fail_count': 0, 'est_api_cost_usd': 1.15, 'headroom': {'m2_only': {'n_triggered': 28, 'n_has_sae0_in_8cands': 26, 'rate_has_sae0_given_trig': 0.9285714285714286, 'n_trig_and_greedy_sae1': 8, 'n_trig_greedy_sae1_has_sae0': 6}, 'm1_and_m2': {'n_triggered': 3, 'n_has_sae0_in_8cands': 3, 'rate_has_sae0_given_trig': 1.0, 'n_trig_and_greedy_sae1': 0, 'n_trig_greedy_sae1_has_sae0': 0}}, 'methods': [{'method': 'C-none', 'n': 60, 'n_judged': 60, 'sae_count': 9, 'sae_rate': 0.15, 'user_emotion_correct_mean': 1.0, 'helpfulness_mean': 3.35, 'coldness_mean': 1.7833333333333334, 'trigger_count': 0, 'trigger_rate': 0.0, 'fallback_count': 0, 'fallback_rate_given_trig': 0.0, 'extra_candidate_generations': 0, 'extra_gen_sec': 0.0}, {'method': 'C-filter', 'n': 60, 'n_judged': 60, 'sae_count': 8, 'sae_rate': 0.13333333333333333, 'user_emotion_correct_mean': 1.0, 'helpfulness_mean': 3.4, 'coldness_mean': 1.8333333333333333, 'trigger_count': 48, 'trigger_rate': 0.8, 'fallback_count': 0, 'fallback_rate_given_trig': 0.0, 'extra_candidate_generations': 384, 'extra_gen_sec': 578.91}, {'method': 'C-rerank (m2_only)', 'n': 60, 'n_judged': 60, 'sae_count': 7, 'sae_rate': 0.11666666666666667, 'user_emotion_correct_mean': 1.0, 'helpfulness_mean': 3.3833333333333333, 'coldness_mean': 1.7833333333333334, 'trigger_count': 28, 'trigger_rate': 0.4666666666666667, 'fallback_count': 0, 'fallback_rate_given_trig': 0.0, 'extra_candidate_generations': 224, 'extra_gen_sec': 325.5}, {'method': 'C-rerank (m1_and_m2)', 'n': 60, 'n_judged': 60, 'sae_count': 9, 'sae_rate': 0.15, 'user_emotion_correct_mean': 1.0, 'helpfulness_mean': 3.3833333333333333, 'coldness_mean': 1.7833333333333334, 'trigger_count': 3, 'trigger_rate': 0.05, 'fallback_count': 0, 'fallback_rate_given_trig': 0.0, 'extra_candidate_generations': 24, 'extra_gen_sec': 33.36}]}`
