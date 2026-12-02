# ModelPilot_StepB_scale_3b_llama (`20261202_135730_stepB_scale_3b_llama`)

- **実行日時 (UTC)**: 2026-12-02T14:39:23.148120+00:00
- **目的（なぜ）**: ステップB：E1 部分空間構築＋単発130件＋複数ターン30会話パイロット（SAE率・m1/m2推移計測）。
- **種別**: 本番実行
- **Git SHA**: `d4848d9`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_model_pilot_multiturn.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --model-set scale_3b --family llama --run-id 20261202_135730_stepB_scale_3b_llama --device cuda
```

## 実行サマリ

- **model_id**: `meta-llama/Llama-3.2-3B-Instruct`
- **elapsed_sec**: `2469.7`
- **dolly_sae**: `0.0`
- **combined_emo_sae**: `0.0566`
- **sampling_mixed**: `3/20`
