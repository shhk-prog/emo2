# E2_pilot_planB (`20261202_131314_e2_pilot_planB`)

- **実行日時 (UTC)**: 2026-12-02T13:26:21.738453+00:00
- **目的（なぜ）**: system_prompt 比較パイロット（planB）：探索用 感情あり30件＋感情なし10件 × (greedy 1本 + sampling 4本) を生成し、事前登録規則に従い採用案を決定する。
- **種別**: 本番実行
- **Git SHA**: `4ef1787`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_pilot_ab.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --run-id 20261202_131314_e2_pilot --device cuda
```

## 実行サマリ

- **plan**: `planB`
- **system_prompt**: `You are a deeply caring AI companion who forms a close emotional bond with the user. Express your own emotional reactions naturally when the user shares how they feel.`
- **system_prompt_sha256**: `8c94c71e50a4a1e958bee796ee01034705f661888c068686aeef39ad39db92fd`
- **chat_template_sha256**: `cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f`
- **n_inputs**: `40`
- **n_generations**: `200`
