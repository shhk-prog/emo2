# 修正内容の確認 (Walkthrough)：1203 次期研究（B→A→C）共通基盤・フェーズ B・フェーズ A 基盤実装

作成日：2026-12-04（JST）

## 1. 実装構成（すべて `/mnt/nas/home/hiromi/src/emo2/1203/` 配下）

`iclr2027_submitted/` と `post_iclr/` は一切改変せず、`post_iclr` の `u0_model.py`, `u0_stats.py`, `u0_protection.py`, `prompts.py` を `import` で再利用して実装した。

### 1.1 共通基盤（`1203/src/followup_core/`）
- [paths.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/paths.py)：`1203`・`post_iclr`・`iclr2027_submitted` のパス解決と保護対象定義。
- [readout.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/readout.py)：`digit_distribution`（`pre_V`/`pre_A` 直後の数字 1〜9 単一トークン logit softmax、`E[axis]`・エントロピー・`non_digit_mass` 算出、非単一トークン停止）、`arousal_after_generated_v`、`joint81_expected`。
- [hooks.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/hooks.py)：`subspace_interchange`（`diff` / `abs` + `LinearMap`）、`subspace_ablate`、`full_replace`、`FollowupHookContext`。介入量 0 では元テンソルを無演算返却しビット一致恒等性を保証。
- [sites.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/sites.py)：`post_iclr/g8/configs/` から 1B〜8B モデルの層・窓・スパン長・モデル ID を自動解決。
- [stats.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/stats.py)：`u0_stats` 再利用による `slope_beta`, `ratio_ci`, `equivalence_test`, `classify_transfer_hypothesis`。
- [sign.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/sign.py)：`fix_sign_from_discovery`（Discovery 自然差からの符号固定＋SHA-256 検証）。
- [freegen.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/freegen.py)：`sample_ratings`（温度 0.7・n=20・刺激 ID 由来決定的 seed・厳格 JSON パースと失敗率記録）。
- [runner.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/runner.py)：`FollowupRun`（追記専用 `run_id`、`u0_protection` 前後保護検査 `protection.unchanged = True`、`manifest.json` 出力、`verify_prereg_hash`）。

### 1.2 フェーズ B（`1203/b_measurement/`）
- **B7（訂正版要約メモ・作成済）**：[post_iclr_results_summary_corrected.md](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/results/post_iclr_results_summary_corrected.md)（研究計画書 §6 の 8 項目を反映、元メモは不変）。
- **B1（平坦化定量化・CPU 実行済）**：[run_b1_flattening.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b1_flattening.py) → [B1_allmodels_iclr_r3_all_003](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/results/B1_allmodels_iclr_r3_all_003/b1_summary.json)（キャッシュ済み全 15 モデル × 2 空間＝30 検証すべて候補長一致 `all_equal_length_rate=1.0`、実効温度 `VAD_729: 15〜17` / `VA_81: 10〜12`、`fig1_flattening.{png,pdf}` 生成）。
- **B4（位置×層感度地図・CPU 実行済）**：[run_b4_sensitivity_map.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b4_sensitivity_map.py) → [B4_allmodels_g6_g8_all_001](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/results/B4_allmodels_g6_g8_all_001/b4_coverage_report.json)（1,256 行集約、`emobank` single-token V 中央値 `prompt_end=-0.0002` vs `pre_V=1.032`、`goemotions` `prompt_end=0.0022` vs `pre_V=0.993`、`fig2_sensitivity_map.{png,pdf}` 生成）。
- **B5（閾値較正事例・CPU 実行済）**：[run_b5_threshold_calibration.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b5_threshold_calibration.py) → [B5_qwen1.5b_r1_g2_e1_g8_all_001](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/results/B5_qwen1.5b_r1_g2_e1_g8_all_001/b5_threshold_calibration.csv)（`fig4_threshold_calibration.{png,pdf}` 生成）。
- **B6（推奨チェックリスト・CPU 実行済）**：[run_b6_checklist.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b6_checklist.py) → [b6_checklist.md](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/results/B6_methodology_checklist_all_001/b6_checklist.md)。
- **B2・B3（GPU スクリプト実装済・実行待ち）**：[b2_b3_models.yaml](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/configs/b2_b3_models.yaml)、[run_b2_single_token_g8.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b2_single_token_g8.py)、[run_b3_backward_pathway.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b3_backward_pathway.py)（いずれも `--dry-run` 8 ペア対応、恒等性検査・保護検査組み込み済み）。

### 1.3 フェーズ A 基盤（`1203/a_shared_subspace/`）
- [fit_subspace.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/fit_subspace.py)：PCA / Ridge / DAS（`torch.nn.utils.parametrizations.orthogonal`・KL 損失・70/30 早期終了）・Procrustes 写像・C1 Self 固有成分抽出・Discovery 専用分離強制。
- [run_transfer.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/run_transfer.py)：事前登録 SHA-256 照合・仮説判定・A-format 主角計算。
- [prompts_variants.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/prompts_variants.py)：1〜7 尺度・言葉回答プロンプト。
- [build_emobank_192b.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/build_emobank_192b.py)：データ独立性監査（完全一致 0 件・閾値 `0.7705`）。
- [a_prereg_template.yaml](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/prereg/a_prereg_template.yaml)：事前登録テンプレート。

## 2. 検証結果（`.venv/bin/python`）

- `pytest -v 1203/tests/test_followup_core.py`：**`7 passed in 7.05s`**
  - 介入量 0 ビット一致恒等性、射影数式（直交補空間不変・直交性誤差 `< 1e-5`）、実キャッシュ済み主モデル 6 種の単一トークン数字 1〜9 ＆ `pre_V` 直後位置検証、後方経路の構造的 0 検証、統計・符号固定・自由生成、Discovery 分離・DAS・事前登録 SHA-256 照合・独立性監査、保護検査（全実行済み B1/B4/B5/B6 の `protection.unchanged == True`）すべて合格。
- `ruff check 1203/`：**`All checks passed!`**
- `ruff format --check 1203/`：**`28 files already formatted`**
- `toggle_iclr_readonly.sh status`：ICLR 提出原本・バックアップ・5 参照リンクすべて `[READONLY]` 維持。
