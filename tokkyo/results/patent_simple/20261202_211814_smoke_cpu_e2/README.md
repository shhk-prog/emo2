# E2_generate (`20261202_211814_smoke_cpu_e2`)

- **実行日時 (UTC)**: 2026-12-02T12:21:03.012230+00:00
- **目的（なぜ）**: 対話応答（greedy + sampling 候補）を生成し、全グリッド層で生成前後の内部指標（m1, m2, m_emo, m_self）を記録する。
- **種別**: 本番実行
- **Git SHA**: `51bf417`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_generate.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --run-id 20261202_211814_smoke_cpu_e2 --inputs /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_211719_smoke_cpu_e0/derived/inputs_v1.csv --subspaces /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_211814_smoke_cpu_e1/derived/subspaces.npz --limit 5 --device cpu --max-new-tokens 16 --n-candidates 1
```

## 実行サマリ

- **pilot**: `False`
- **device**: `cpu`
- **model_id**: `Qwen/Qwen2.5-1.5B-Instruct`
- **revision**: `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`
- **chat_template_sha256**: `cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f`
- **n_inputs**: `5`
- **n_generations**: `10`
- **n_meter_rows**: `60`
- **subspaces_path**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_211814_smoke_cpu_e1/derived/subspaces.npz`
- **limit**: `5`
- **is_smoke_test**: `True`
