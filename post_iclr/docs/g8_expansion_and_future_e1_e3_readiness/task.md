# タスクリスト: G8 多モデル拡張 & Future E1〜E3 本番実行準備

作成日: 2026-11-24

## 1. 事前調査・既存テスト制約の確認
- [x] G8 拡張候補 6 モデル（`llama_1b`, `gemma_1b`, `olmo_1b`, `qwen_3b`, `qwen_7b`, `llama_8b`）のローカルキャッシュ・層数・相対深度 0.7407 層・チャットテンプレート SHA-256・`pad_to=320` 適合を CPU で検証
- [x] `tests/test_future_{prereg,e1,e2,e3,hardening}.py` の制約を確認（既存テンプレート `configs/future_e{1,2,3}_*.yaml` と `u0_model.py` / `u0_synthetic.py` は無改変を維持）
- [x] E1/E2 の本番実行ブロッカー 2 件を特定（① `FutureRun` の `protect_roots` 自己検知バグ、② `e1_positive_control.py` の `--ids-file` による `calibration`/`evaluation` 分割フィルタ欠落および `base` モデルの `plain` プロンプト対応）

## 2. コード修正（既存テスト・上流 API 固定を維持）
- [x] `src/affective_empathy_eval/future_runs.py`: `take_digest` に `exclude_dirs` を追加し、`FutureRun` が自身の出力先 `self.out_dir` を改変誤検知しないよう修正
- [x] `scripts/future/e1_positive_control.py`: `--ids-file` により `role == args.phase` のペアのみを抽出するよう修正し、`variant == "base"` で `FormatAwareHFEngine(..., prompt_format="plain")` を使用するよう対応

## 3. G8 拡張設定の作成（`g8/configs/`、既存 6 YAML は不変）
- [x] EmoBank-192 / GoEmotions-192 用の Stage 2 拡張 YAML を 6 モデル × 2 データセット = 12 本生成（`llama1b`, `gemma1b`, `olmo1b`, `qwen3b`, `qwen7b`, `llama8b`）

## 4. Future E1〜E3 の本番入力・設定・事前登録の準備（CPU のみ）
- [x] `scripts/future/prepare_e1_e2_inputs.py` を作成し、E1 用刺激 `future/data/e1_goemotions_192.csv` + 出所 JSON、および E2 用帰無対照プール `future/data/e2_goemotions_null_pool.csv`（GoEmotions Apache-2.0、非 EmoBank、AIPsy 重複 0）を生成
- [x] 本番用設定 `future/configs/e1_positive_control_prod.yaml` と `future/configs/e2_state_space_prod.yaml` を作成（既存テンプレート `configs/future_e*.yaml` は無改変）
- [x] CPU で `e1_stimulus_split.py`（`e1_split_001`）と `e2_state_space.py make-controls`（`e2_ctl_001`）を実行し、独立性（`independent: true`）と重複 0 を確認
- [x] `docs/decision_log.md` に `FUTURE_PREREG e1`・`FUTURE_STIMULI_FROZEN`・`FUTURE_PREREG e2` および G8 拡張記録を追記
- [x] E3（`scale_3b`）の `e3_preflight.py` 合格を再確認し、7B ゲート解除手順を整理

## 5. テスト・検証・実行手順書整備
- [x] `tests/test_g8_expansion_and_future_prod.py` を追加し、G8 12 YAML・`FutureRun` 保護修正・E1 role フィルタ・E1/E2 本番設定の事前登録整合性を検証
- [x] `pytest`（`test_future_*`, `test_g8_*`, `test_multimodel_configs_and_base.py`）および `ruff check` / `ruff format --check` を全件合格確認
- [x] `docs/g8_expansion_and_future_e1_e3_readiness/gpu_run_commands.md` と `walkthrough.md` を作成
