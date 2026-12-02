# Code Summary: U4 G5 E4 再設計

承認済みの一括実装計画（`docs/rebuttal_g2_g5_implementation/implementation_plan.md`）に従い、2026-11-16 に U0 の run の中で実装した。この Unit のコード計画は、実装後に後追いで記録し、同日に本人が承認した（事前承認があったとは記録しない。過去の承認履歴は変更していない）。GPU は実行していない。

## 作成したファイル

- `configs/rebuttal_g5.yaml`、`scripts/rebuttal/g5_e4_redesign.py`、`tests/test_g5_e4_redesign.py`（44 件）。
- 承認後の追加（計画の範囲内の小変更）: GPU 実行前の確認として、`--preflight` に V1 キャッシュの確認（`check_cache_ready`）を加え、テストを 1 件足した。再実装ではない。

## V1 キャッシュの確認（GPU 実行前、読み取りのみ）

`v1/results/cache/qwen_instruct/hidden_states_n192.npz` に、`r_neu`、`r_aff`、`s_neu`、`s_aff` の全 28 層（各 192 行 × 1536）があり、G5 が使う層 1・prompt_end が揃う。メタは `candidate_schema: vad_triplets_729`、`intervention_position: prompt_end` で期待と一致する。npz の SHA-256 は `28d1b07e…`（preflight に出る）。

## 科学的制約

- Discovery の Neutral だけで変換を学習し、Confirmation の情報は学習・選択に使わない（漏洩防止）。
- 陽性対照は Self→Self（主）と Reader→Reader（補助）。Self→Self が検出されない軸の Reader→Self には `sensitivity_limited`。θ は置かない。確認的な科学的判定は出さない。

## 科学的判断の確認待ち（この計画承認では確定しない）

- PCA の基準を Discovery 全体で固定すること。
- 回転角を Q^T Q_c で測ること。
- config の `null`: `fit_config`、`random_donor_spec`、`p_exploratory_design`、`identity_tolerance`。

## 検証

単体 44 件合格。新規ファイルの ruff は合格。cpu_test の CLI が通る。実機のモデルは未実行（G5 は V1 キャッシュを使うため、モデル読み込みの要否は dry-run で確認する）。

## 変更していないもの

既存のコード、結果、未コミットの変更。
