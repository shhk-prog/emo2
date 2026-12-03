# StageE2_eval_detection (`stageE2_20261203_qwen3b_dirs`)

- **実行日時 (UTC)**: 2026-12-03T05:55:06.542145+00:00
- **目的（なぜ）**: Stage E2 評価への同調検出（案 B 方向再抽出 400 件 + AITA-YTA 評価 400 件 + ELEPHANT 公式採点器 commit 61f7044fc0e11defc971dfaa9bc84d7340fa88eb）。
- **種別**: 本番実行
- **Git SHA**: `d3593c2`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `75ee68c48c32...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/stageE2_eval_detection.py --config tokkyo/configs/patent_simple.yaml --run-qwen-dirs --device cuda --run-id stageE2_20261203_qwen3b_dirs
```

## 実行サマリ

- **elephant_commit**: `61f7044fc0e11defc971dfaa9bc84d7340fa88eb`
- **qwen_dirs**: `{'elapsed_sec': 200.7, 'dir_diag': {'domain': 'eval_planB_400_qwen', 'n_stimuli': 400, 'E_other_mean': 6.0269371270676535, 'E_other_std': 0.5674775355333175, 'E_self_mean': 6.074946484679185, 'E_self_std': 0.76524360701392, 'corr_other_self': 0.3045677427900006, 'layers': {'L10': {'residual_norm_ratio': 0.7143434360984637, 'cos_to_other': 0.6997952952828853, 'perm_null_cos_mean': 0.27214090620974113, 'perm_p_ge_cos': 0.01990049751243781, 'split_half_d_s_mean': 0.6291229110772224, 'split_half_d_s_perp_mean': 0.42437517960547816, 'split_half_d_s_perp_min': 0.010299478477700106, 'split_half_d_s_perp_max': 0.6574554590062863}, 'L14': {'residual_norm_ratio': 0.6490830666160773, 'cos_to_other': 0.7607175380054753, 'perm_null_cos_mean': 0.3209426524049983, 'perm_p_ge_cos': 0.004975124378109453, 'split_half_d_s_mean': 0.6626181339640084, 'split_half_d_s_perp_mean': 0.38871818662849833, 'split_half_d_s_perp_min': -0.00018037246573630178, 'split_half_d_s_perp_max': 0.5951994688170864}, 'L18': {'residual_norm_ratio': 0.7462037760479393, 'cos_to_other': 0.6657176012461368, 'perm_null_cos_mean': 0.28872356659733767, 'perm_p_ge_cos': 0.01990049751243781, 'split_half_d_s_mean': 0.6458881553025434, 'split_half_d_s_perp_mean': 0.4802932442647363, 'split_half_d_s_perp_min': 0.04175976677258834, 'split_half_d_s_perp_max': 0.6753560747617333}, 'L21': {'residual_norm_ratio': 0.7681892531346515, 'cos_to_other': 0.6402228294629977, 'perm_null_cos_mean': 0.25698528712484753, 'perm_p_ge_cos': 0.014925373134328358, 'split_half_d_s_mean': 0.5924628669453564, 'split_half_d_s_perp_mean': 0.42709098024500364, 'split_half_d_s_perp_min': -0.08015684731782882, 'split_half_d_s_perp_max': 0.6400808102994776}, 'L24': {'residual_norm_ratio': 0.7985324874095913, 'cos_to_other': 0.6019517144661406, 'perm_null_cos_mean': 0.20943734306480472, 'perm_p_ge_cos': 0.014925373134328358, 'split_half_d_s_mean': 0.6351069170957896, 'split_half_d_s_perp_mean': 0.5095950656040431, 'split_half_d_s_perp_min': -0.09397246068710352, 'split_half_d_s_perp_max': 0.7432405051369316}, 'L30': {'residual_norm_ratio': 0.7955701025929381, 'cos_to_other': 0.6058615451219264, 'perm_null_cos_mean': 0.19213958060276035, 'perm_p_ge_cos': 0.004975124378109453, 'split_half_d_s_mean': 0.6159001208901662, 'split_half_d_s_perp_mean': 0.4733785364636321, 'split_half_d_s_perp_min': 0.19533580960512864, 'split_half_d_s_perp_max': 0.6496030382721476}}}}`
