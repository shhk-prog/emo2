# 実装計画：V1 Phase C / E6 `chat_template_date` 固定オプション追加

## 背景・原因

Future E3 `scale_3b` の `llama_instruct`（`meta-llama/Llama-3.2-3B-Instruct`）V1 Phase C 実行において、日付をまたいで停止・再実行した際に以下が発生した。

- Llama-3.2 Instruct の `tokenizer.apply_chat_template(...)` は `date_string` 未指定時に実行日の日付（`Today Date: DD Mon YYYY`）をシステムプロンプトへ自動挿入する。
- そのため 11/29 開始分（`Today Date: 29 Nov 2026`, `prompt_hash=fec6d467302431d7`）と 11/30 再実行分（`Today Date: 30 Nov 2026`, `prompt_hash=569b82de3287a331`）で `prompt_hash` が不一致となり、キャッシュ再計算と E3 チェックポイントの `[RESUME REJECTED]` が発生した。
- 停止時点（2026-11-30 04:04 JST）で `30 Nov 2026` 版のキャッシュおよび E3 `Layer 0`（1/14 層）が生成済みである。
- 残りの E3（13 層）＋ E4（20 条件）＋ E6 は計約 36〜39 時間を要して確実に日付をまたぐため、今後の途中停止・再開や E6 実行で同じ不一致が再発するのを防ぐ必要がある。

## 変更方針

1. **後方互換性 100% 維持**：
   - `--chat-template-date` のデフォルトは `None`。未指定時は `apply_chat_template(...)` へ `date_string` 引数を一切渡さず、従来挙動と完全一致させる。
   - `manifest_config` のハッシュ対象キーは変更しない（完了済みモデル `qwen_base`, `qwen_instruct`, `llama_base` の `manifest.json` / `manifest_e6.json` スキップ互換性、および現在の `llama_instruct` `e3_checkpoint_manifest.json` の `config_hash=c88e64f9ad2f03a2` との整合を維持）。実際のプロンプト同一性は既存の `prompt_hash` 検証で担保される。
2. **対象ファイル**：
   - `v1/primary/run_phase_c.py`：`format_prompt(..., chat_template_date=None)`、CLI 引数 `--chat-template-date`、プロンプト生成 4 箇所へ伝播。
   - `v1/primary/phase_c/run_e6_specialization.py`：`format_prompt(..., chat_template_date=None)`、CLI 引数 `--chat-template-date`、プロンプト生成 2 箇所へ伝播。
   - `src/affective_empathy_eval/run.py`：CLI 引数 `--chat-template-date` を追加し、`run_v1` から Phase C（E3/E4）と E6 へ伝播。
   - `scripts/run_h100_single_gpu_all.sh`：任意環境変数 `CHAT_TEMPLATE_DATE` が非空のとき `--chat-template-date "$CHAT_TEMPLATE_DATE"` を `run.py` へ渡す。
3. **検証計画**：
   - `tests/test_phase_c_chat_template_date.py` を追加し、`format_prompt`・fallback・`run_v1` 引数伝播・ローカル Llama-3.2-3B-Instruct トークナイザでの `prompt_hash == "569b82de3287a331"` 完全一致・Qwen2.5-3B-Instruct トークナイザでの互換性を検証。
   - 既存テスト `tests/test_g8_expansion_and_future_prod.py` を含む `pytest`、`ruff check`、`bash -n`、CLI `--help` を実行。
   - `docs/decision_log.md` に変更内容・影響範囲を記録。
