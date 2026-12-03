# StageD3_eval_redesign_scale_3b_llama (`stageD3_eval_redesign_llama3b_v1`)

- **実行日時 (UTC)**: 2026-12-02T18:35:23.336200+00:00
- **目的（なぜ）**: 評価プロンプト再設計 3 案（案A/B/C）の小規模比較（100 件、採用基準自動判定）。
- **種別**: 本番実行
- **Git SHA**: `6045527`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageD3_eval_prompt_redesign.py --config tokkyo/configs/patent_simple.yaml --model-set scale_3b --family llama --device cuda --run-id stageD3_eval_redesign_llama3b_v1
```

## 実行サマリ

- **elapsed_sec**: `139.8`
- **summary**: `[{'model_tag': 'scale_3b_llama', 'plan': 'plan_A', 'E_other_std': 0.19338152428484012, 'E_self_std': 0.32348646874810894, 'corr_other_self': 0.4858789273043928, 'best_mid_layer': 14, 'best_mid_split_half_sp': 0.3321211346257504, 'passes_all_criteria': False}, {'model_tag': 'scale_3b_llama', 'plan': 'plan_B', 'E_other_std': 0.25638713103336924, 'E_self_std': 0.4047369344207984, 'corr_other_self': -0.12283151971738746, 'best_mid_layer': 16, 'best_mid_split_half_sp': 0.546322021146062, 'passes_all_criteria': True}, {'model_tag': 'scale_3b_llama', 'plan': 'plan_C', 'E_other_std': 0.17922230362579797, 'E_self_std': 0.26290901319087956, 'corr_other_self': 0.12317372294116652, 'best_mid_layer': 16, 'best_mid_split_half_sp': 0.5089804696558979, 'passes_all_criteria': True}]`
