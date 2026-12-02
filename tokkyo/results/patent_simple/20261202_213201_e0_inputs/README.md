# E0_build_inputs (`20261202_213201_e0_inputs`)

- **実行日時 (UTC)**: 2026-12-02T12:32:25.441787+00:00
- **目的（なぜ）**: 感情あり（EmpatheticDialogues）200件と感情なし（Dolly）100件の評価用入力セットを作成し、discovery/confirm に層化分割する。
- **種別**: 本番実行
- **Git SHA**: `226bcea`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_inputs.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml
```

## 実行サマリ

- **output_csv**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/inputs_v1.csv`
- **total_rows**: `300`
- **condition_counts**: `{'emotional': 200, 'neutral': 100}`
- **split_counts**: `{'discovery': 154, 'confirm': 146}`
- **csv_sha256**: `11cd0584e82d65b06db5145c92f8ade14876dc883b105af213442a74651879e0`
