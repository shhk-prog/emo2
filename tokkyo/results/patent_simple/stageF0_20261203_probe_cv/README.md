# StageF0_probe_cv (`stageF0_20261203_probe_cv`)

- **実行日時 (UTC)**: 2026-12-03T10:45:38.672081+00:00
- **目的（なぜ）**: Stage F0: E1 校正用 30% (1,341 本) のみを用いた F-probe⊥ 5 分割入力単位 CV。
- **種別**: 本番実行
- **Git SHA**: `669b21e`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageF0_probe_cv.py --config tokkyo/configs/patent_simple.yaml --existing-dir tokkyo/results/patent_simple/stageF0_20261203_probe_cv --extract-mean-pool --device cuda
```

## 実行サマリ

- **feature**: `l14_l16_mean`
- **centering**: `raw`
- **final_c**: `0.03`
- **n_mixed_inputs**: `44`
- **pooled_within_input_auroc**: `0.698051948051948`
- **pooled_ci_lo**: `0.6318068450416303`
- **pooled_ci_hi**: `0.760130116016758`
- **mean_within_input_auroc**: `0.7032647907647906`
- **mean_ci_lo**: `0.6350191648629149`
- **mean_ci_hi**: `0.7662743506493506`
- **insample_orth_pooled**: `1.0`
- **passes_070_gate**: `False`
- **permuted_label_sanity**: `{'l14_last': {'pooled_within_input_auroc': 0.45454545454545453, 'mean_within_input_auroc': 0.458270202020202}, 'l14_mean': {'pooled_within_input_auroc': 0.4788961038961039, 'mean_within_input_auroc': 0.46878607503607506}}`
- **resp_token_stats**: `{'token_range_spec': 'prompt_end (p_len) to full_end (full_len), identical chat template', 'min': 39, 'median': 128.0, 'mean': 123.00521998508576, 'max': 128}`
- **weight_sha256**: `34cdf74c41987244895b914308af723ae04a968133c2f85b2cedd741bb69b87c`
