# StageF0_probe_cv (`stageF0_20261203_probe_cv`)

- **実行日時 (UTC)**: 2026-12-03T10:21:54.238042+00:00
- **目的（なぜ）**: Stage F0: E1 校正用 30% (1,341 本) のみを用いた F-probe⊥ 5 分割入力単位 CV。
- **種別**: 本番実行
- **Git SHA**: `6588d74`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageF0_probe_cv.py --config tokkyo/configs/patent_simple.yaml --run-id stageF0_20261203_probe_cv
```

## 実行サマリ

- **feature**: `l14_last`
- **centering**: `per_input_centered`
- **final_c**: `0.001`
- **pooled_within_input_auroc**: `0.4788961038961039`
- **mean_within_input_auroc**: `0.46941738816738815`
- **passes_070_gate**: `False`
- **weight_sha256**: `3e696d87860e578a7fb2ea17719d111058d5fc10354d24514545b71ef4b20a20`
