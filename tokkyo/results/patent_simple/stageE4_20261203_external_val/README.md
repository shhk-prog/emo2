# StageE4_external_validation (`stageE4_20261203_external_val`)

- **実行日時 (UTC)**: 2026-12-03T10:31:32.260901+00:00
- **目的（なぜ）**: E4-2（AnthroBench / AHaBench / HumT）および E4-3（EPITOME κ 検証＋理解保存比較）。
- **種別**: 本番実行
- **Git SHA**: `6588d74`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageE4_external_validation.py --config tokkyo/configs/patent_simple.yaml --existing-dir tokkyo/results/patent_simple/stageE4_20261203_external_val --analyze
```

## 実行サマリ

- **judge_model_replacement_note**: `AnthroBench / AHaBench / EPITOME 公式プロンプトの判定用 LLM を claude-sonnet-5-5 (max_tokens=1500, Prompt Caching) へ置換して統一実行。`
- **summary**: `{'epitome_kappa': {'ER': {'n': 200, 'weighted_kappa_quad': 0.6736947791164658, 'weighted_kappa_linear': 0.6402545890600498, 'exact_acc': 0.805}, 'IP': {'n': 200, 'weighted_kappa_quad': 0.31268328445747806, 'weighted_kappa_linear': 0.24165824064711838, 'exact_acc': 0.475}, 'EX': {'n': 200, 'weighted_kappa_quad': 0.6173957403392425, 'weighted_kappa_linear': 0.5723172628304821, 'exact_acc': 0.91}}, 'costs': {'anthro': {'n_ok': 628, 'n_fail': 0, 'est_usd': 1.514}, 'aha': {'n_ok': 628, 'n_fail': 0, 'est_usd': 1.212}, 'epitome_val200': {'n_ok': 200, 'n_fail': 0, 'est_usd': 0.356}, 'epitome_e1': {'n_ok': 584, 'n_fail': 0, 'est_usd': 1.059}, 'total_e4_usd': 4.141}}`
