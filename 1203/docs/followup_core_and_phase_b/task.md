# タスクリスト：1203 次期研究（B→A→C）共通基盤およびフェーズ B・A 実装

## 共通基盤（`1203/src/followup_core/`）
- [x] `1203/` 配下のディレクトリ構成整備（`src/followup_core/`, `b_measurement/`, `a_shared_subspace/`, `c_selective/`, `data/emobank_192b/`, `tests/`, `docs/`）
- [x] `paths.py`（`post_iclr/`・`iclr2027_submitted/` の読み取り専用参照と `import` 再利用）
- [x] `readout.py`（`digit_distribution`, `arousal_after_generated_v`, `joint81_expected`, 単一トークン検証・数字外確率質量監視）
- [x] `hooks.py`（`subspace_interchange` `diff`/`abs`, `subspace_ablate`, `full_replace`, `FollowupHookContext`, 介入量 0 ビット一致恒等性）
- [x] `sites.py`（`post_iclr/g8/configs/` からの層・窓・スパン解決）
- [x] `stats.py`（`u0_stats` 再利用の `slope_beta`, `ratio_ci`, `equivalence_test`, `classify_transfer_hypothesis`）
- [x] `sign.py`（`fix_sign_from_discovery`, ハッシュ照合）
- [x] `freegen.py`（`sample_ratings`, 決定的 seed, JSON 厳格パース・失敗率）
- [x] `runner.py`（`u0_protection` 前後保護検査、`protection.unchanged = True`、`manifest.json`、事前登録 SHA-256 照合）

## フェーズ B（`1203/b_measurement/`）
- [x] B7：要約メモ訂正版（`b_measurement/results/post_iclr_results_summary_corrected.md`）
- [x] B1：平坦化定量化スクリプト実装＆CPU 実行（`b1_flattening.csv`, 全モデル候補長検証, `fig1_flattening.{png,pdf}`）
- [x] B4：位置×層感度地図スクリプト実装＆CPU 実行（`b4_sensitivity_map.csv`, `fig2_sensitivity_map.{png,pdf}`）
- [x] B5：閾値較正事例スクリプト実装＆CPU 実行（`b5_threshold_calibration.csv`, `fig4_threshold_calibration.{png,pdf}`）
- [x] B6：推奨チェックリスト表 1 スクリプト実装＆CPU 実行（`b6_checklist.{csv,md}`）
- [x] B2：単一トークン vs 81 候補同時尤度 G8 再評価スクリプト実装（GPU dry-run / 本番対応）
- [x] B3：後方経路検証スクリプト実装（GPU dry-run / 本番対応、図 3 自動出力）
- [ ] B2・B3 の GPU 実行（ユーザーによる H100 実行待ち）

## フェーズ A 基盤（`1203/a_shared_subspace/`）
- [x] `scripts/fit_subspace.py`（A1-fit PCA/Ridge/DAS・A1-align Procrustes・C1 Self 固有成分・Discovery 分離強制）
- [x] `scripts/run_transfer.py`（事前登録 SHA-256 照合・仮説判定・A-format 主角計算）
- [x] `prompts_variants.py`（1〜7 尺度・言葉回答プロンプト）
- [x] `scripts/build_emobank_192b.py`（独立性監査・閾値 `0.7705`）
- [x] `prereg/a_prereg_template.yaml`（事前登録テンプレート）

## テストと検証（実装計画書 §7）
- [x] `1203/tests/test_followup_core.py`（恒等性・射影数式・6 モデル実トークナイザ単一トークン検証・後方経路ゼロ検証・統計/符号/自由生成・分割分離・事前登録照合・独立性・保護検査）
- [x] `pytest`・`ruff check`・`ruff format --check` 全通過確認
