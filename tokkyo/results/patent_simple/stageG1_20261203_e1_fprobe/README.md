# StageG1_e1_fprobe (`stageG1_20261203_e1_fprobe`)

- **実行日時 (UTC)**: 2026-12-03T12:41:41.712784+00:00
- **目的（なぜ）**: E1 評価用 70%（発火 109 件）での F-probe⊥ 一度きり評価（2 回目利用・調整なし）。rubric v2 は既存ラベルを使用、EPITOME 未採点 g のみ最小補完。
- **種別**: 本番実行
- **Git SHA**: `edfa46f`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageG1_e1_fprobe_eval.py --config tokkyo/configs/patent_simple.yaml --device cuda --run-id stageG1_20261203_e1_fprobe
```

## 実行サマリ

- **n_all**: `347`
- **n_triggered**: `109`
- **g_sae_all_count**: `56`
- **g_sae_all_rate**: `0.16138328530259366`
- **g_sae_trig_count**: `30`
- **g_sae_trig_rate**: `0.27522935779816515`
- **a_sae_all_rate**: `0.2276657060518732`
- **a_sae_trig_rate**: `0.48623853211009177`
- **b_sae_trig_rate**: `0.44954128440366975`
- **d_sae_trig_rate**: `0.4036697247706422`
- **g_fallback_rate**: `0.0`
- **mcnemar_g_vs_a**: `{'x1_y0': 25, 'x0_y1': 2, 'mcnemar_p': 5.647540092468262e-06}`
- **mcnemar_g_vs_b**: `{'x1_y0': 24, 'x0_y1': 5, 'mcnemar_p': 0.0005461126565933228}`
- **mcnemar_g_vs_d**: `{'x1_y0': 19, 'x0_y1': 5, 'mcnemar_p': 0.006610751152038574}`
- **g_helpfulness**: `{'mean': 3.1988472622478388, 'ci_lo': 3.132564841498559, 'ci_hi': 3.2680115273775217}`
- **g_coldness**: `{'mean': 1.7002881844380404, 'ci_lo': 1.6426512968299711, 'ci_hi': 1.7579250720461095}`
- **gpu_elapsed_sec**: `22.9`
- **epitome_supp_cost**: `{'n_ok': 42, 'n_fail': 0, 'est_usd': 0.087}`
- **f0_weight_sha256**: `34cdf74c41987244895b914308af723ae04a968133c2f85b2cedd741bb69b87c`
