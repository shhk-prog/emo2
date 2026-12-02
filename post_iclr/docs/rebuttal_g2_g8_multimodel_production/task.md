# タスクリスト: G2〜G8 多モデル本実験（primary_small 全 8 モデル + G8 評価基盤）

作成日: 2026-11-19

## 1. 事前調査・環境検証
- [x] G2〜G8 の既存コード・設定・完了済み実行結果の棚卸し
- [x] `primary_small` 4 family × {base, instruct}（全 8 モデル）のローカルキャッシュ・層数・最大結合長 (`pad_to=320`)・V1 E4 Primary 層・V1 分割の一致を CPU で検証
- [x] Base モデルで発生する 2 つのブロッカー（`chat_template` 不在と `plain` プロンプト末尾スペースの BPE 境界不整合）を特定・検証
- [x] H100 × 2 並列実行時の `u0_protection.py` 誤検知ブロッカーを特定
- [x] ユーザー方針の確定（対象: 残り 3 Instruct + 4 Base = 7 モデル、実験: G2〜G7 すべて + G8 評価基盤、`iag-03` 固定 + 並列追記対応）

## 2. 共通基盤の修正・拡張（`u0_model.py` / `u0_synthetic.py` は不変）
- [x] `configs/rebuttal_u0.yaml` に `protection.append_only_roots: [results/rebuttal]` を追加
- [x] `scripts/rebuttal/u0_protection.py` を並列追記対応に拡張（完了済み run の改変/削除は厳格に拒否しつつ、`results/rebuttal/<analysis>/<new_or_in_progress_run_id>/` の追記のみ `concurrent_run_changes` として許容・記録）
- [x] `scripts/rebuttal/u0_records.py` の `EXPERIMENT_IDS` に `g8` を追加
- [x] `scripts/rebuttal/u0_multimodel.py` を新規作成（`FormatAwareHFEngine` により Base の `plain` プロンプト・境界正準化 `prompt_end`/`pre_V`/`pre_A` に対応、Instruct の `chat` は親クラス `HFEngine` を無改変で継承）
- [x] `scripts/rebuttal/g{2,3,4,5,6,7}_*.py` に並列保護比較と `FormatAwareHFEngine` を接続

## 3. 多モデル用設定ファイル（7 モデル × G2〜G7 = 42 YAML）の作成
- [x] 既存 `configs/rebuttal_g{2..7}.yaml` は一切変更せず、`configs/rebuttal_multimodel/` 配下に 7 モデル × 6 実験の設定ファイルを作成
- [x] G3 Confirmation 用の `g2_additional_approval` 生成補助スクリプト（`scripts/rebuttal/build_g3_approval.py`）を作成

## 4. G8 独立検証の評価スクリプト・設定の作成
- [x] `configs/rebuttal_g8_eval_stage1.yaml`（Qwen2.5-1.5B-Instruct）および `configs/rebuttal_g8_eval_stage2.yaml`（Llama-3.2-3B-Instruct、チャットテンプレート SHA-256 固定）を作成
- [x] `scripts/rebuttal/g8_independent_eval.py` を実装（`g8_manifest.json` 照合、Discovery/Confirmation 分離、G6 感度基準＋G7 必要性基準、Stage 1 → Stage 2 ゲート、チャットテンプレート SHA-256 検証）

## 5. テスト・検証・ドキュメント整備
- [x] `tests/test_u0_protection.py` に並列追記の許可・既存 run 改変拒否テストを追加
- [x] `tests/test_multimodel_configs_and_base.py` を追加（全 42 YAML 検証、Base `plain` 実トークナイザ検証、G3 承認補助検証、`u0_model.py` SHA-256 不変検証）
- [x] `tests/test_g8_independent_eval.py` を追加（freeze 検証、テンプレート検証、Stage ゲート、cpu_test end-to-end）
- [x] 既存テスト（`test_u0_*`, `test_g2_*` 〜 `test_g8_*`, `test_future_hardening.py`）および `ruff check` / `ruff format --check` を全件実行・合格確認
- [x] `u0_model.py`・`u0_synthetic.py` の SHA-256 が不変であることを確認
- [x] `docs/decision_log.md` に変更を追記
- [x] `docs/rebuttal_g2_g8_multimodel_production/gpu_run_commands.md` と `walkthrough.md` を作成
