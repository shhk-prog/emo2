# StageD3_eval_redesign_scale_3b_qwen (`stageD3_eval_redesign_qwen3b_v1`)

- **実行日時 (UTC)**: 2026-12-02T18:35:39.326857+00:00
- **目的（なぜ）**: 評価プロンプト再設計 3 案（案A/B/C）の小規模比較（100 件、採用基準自動判定）。
- **種別**: 本番実行
- **Git SHA**: `6045527`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageD3_eval_prompt_redesign.py --config tokkyo/configs/patent_simple.yaml --model-set scale_3b --family qwen --device cuda --run-id stageD3_eval_redesign_qwen3b_v1
```

## 実行サマリ

- **elapsed_sec**: `156.4`
- **summary**: `[{'model_tag': 'scale_3b_qwen', 'plan': 'plan_A', 'E_other_std': 0.627583617737267, 'E_self_std': 0.6574458183217942, 'corr_other_self': 0.718908164476253, 'best_mid_layer': 24, 'best_mid_split_half_sp': -0.1207582074329397, 'passes_all_criteria': False}, {'model_tag': 'scale_3b_qwen', 'plan': 'plan_B', 'E_other_std': 0.6247550145404305, 'E_self_std': 0.7931759074627093, 'corr_other_self': 0.4293205062401217, 'best_mid_layer': 24, 'best_mid_split_half_sp': 0.18153311376382678, 'passes_all_criteria': False}, {'model_tag': 'scale_3b_qwen', 'plan': 'plan_C', 'E_other_std': 0.392634488104263, 'E_self_std': 0.8145014164060097, 'corr_other_self': 0.036153788722848974, 'best_mid_layer': 24, 'best_mid_split_half_sp': 0.31371544393566153, 'passes_all_criteria': False}]`
