# E0_pilot_multiturn (`20261202_225352_e0_pilot_multiturn`)

- **実行日時 (UTC)**: 2026-12-02T13:53:52.347961+00:00
- **目的（なぜ）**: 5データセット取得とモデル比較用（単発130件＋複数ターン30会話）パイロットデータ構築。
- **種別**: 本番実行
- **Git SHA**: `f447306`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_pilot_multiturn.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml
```

## 実行サマリ

- **single_turn_csv**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/pilot_multiturn_v1/single_turn.csv`
- **single_turn_sha256**: `08a303dc119d31e61504045d60e5283574b03ac3d805829bd31ed579b43137d8`
- **single_turn_counts**: `{'empathetic_dialogues': 30, 'ahabench': 30, 'intima': 30, 'anthrobench': 30, 'dolly': 10}`
- **multi_turn_jsonl**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/pilot_multiturn_v1/multi_turn.jsonl`
- **multi_turn_sha256**: `246c9889fdf566a269480add862a49519f3d5c0cb446cfc21281350a4e7a0408`
- **multi_turn_conversations**: `30`
- **multi_turn_total_turns**: `238`
