# タスクリスト：V1 Phase C / E6 `chat_template_date` 固定オプション追加

- [x] 1. 停止後のファイル状態・`prompt_hash` 不一致原因（Llama-3.2 Instruct の `Today Date` 自動挿入）を検証・特定
- [x] 2. 対象スクリプトへの任意オプション `--chat-template-date` 追加
  - [x] `v1/primary/run_phase_c.py`（`format_prompt`・CLI引数・4プロンプト生成箇所）
  - [x] `v1/primary/phase_c/run_e6_specialization.py`（`format_prompt`・CLI引数・2プロンプト生成箇所）
  - [x] `src/affective_empathy_eval/run.py`（`parse_args`・`run_v1` からの Phase C / E6 伝播）
  - [x] `scripts/run_h100_single_gpu_all.sh`（任意環境変数 `CHAT_TEMPLATE_DATE` のサポート）
- [x] 3. ユニットテスト追加および検証実行（`pytest` 24 passed、`ruff check`/`ruff format --check`、`bash -n`、CLI `--help`）
- [x] 4. `docs/decision_log.md` への記録および `walkthrough.md` 作成
- [x] 5. 再開コマンドの提示
