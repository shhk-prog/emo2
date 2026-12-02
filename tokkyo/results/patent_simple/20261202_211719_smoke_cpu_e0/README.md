# E0_build_inputs (`20261202_211719_smoke_cpu_e0`)

- **実行日時 (UTC)**: 2026-12-02T12:17:19.761111+00:00
- **目的（なぜ）**: 感情あり（EmpatheticDialogues）200件と感情なし（Dolly）100件の評価用入力セットを作成し、discovery/confirm に層化分割する。
- **種別**: dry-run（モック実行）
- **Git SHA**: `51bf417`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_inputs.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --run-id 20261202_211719_smoke_cpu_e0 --dry-run
```

## 実行サマリ

- **output_csv**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_211719_smoke_cpu_e0/derived/inputs_v1.csv`
- **total_rows**: `30`
- **condition_counts**: `{'emotional': 20, 'neutral': 10}`
- **split_counts**: `{'discovery': 16, 'confirm': 14}`
- **csv_sha256**: `40559e771c8194e75a2a9a60bc102d4da00fc4258c24c7da1687749dbf186ed7`
