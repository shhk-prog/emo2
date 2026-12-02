# 修正内容の確認 (Walkthrough)：V1 Phase C / E6 `chat_template_date` 固定オプション追加

## 1. 変更ファイル一覧

| ファイル | 変更内容 |
| :--- | :--- |
| [run_phase_c.py](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/v1/primary/run_phase_c.py) | `format_prompt` に任意引数 `chat_template_date: Optional[str] = None` を追加し、CLI `--chat-template-date` を 4 種類のプロンプト生成すべてに伝播。未指定時は従来と完全同一の呼び出しで、`manifest_config` のハッシュ構成は不変。 |
| [run_e6_specialization.py](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/v1/primary/phase_c/run_e6_specialization.py) | 同様に `format_prompt` と CLI `--chat-template-date` を追加し、Reader / Self プロンプト生成に伝播（重複していた `--chat-template-date` 定義も除去済み）。 |
| [run.py](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/src/affective_empathy_eval/run.py) | `parse_args()` に `--chat-template-date` を追加し、`run_v1()` から Phase C（E3/E4）および E6 へ伝播。 |
| [run_h100_single_gpu_all.sh](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/scripts/run_h100_single_gpu_all.sh) | 任意環境変数 `CHAT_TEMPLATE_DATE`（既定空）を追加し、指定時のみ Stage 5B の `run.py` へ `--chat-template-date "$CHAT_TEMPLATE_DATE"` を渡す。 |
| [test_phase_c_chat_template_date.py](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/tests/test_phase_c_chat_template_date.py) | `format_prompt` の未指定／指定／system role フォールバック／Base モデル挙動、`run_v1` の伝播、およびローカル `Llama-3.2-3B-Instruct` トークナイザでの `prompt_hash == "569b82de3287a331"` 完全一致と `Qwen2.5-3B-Instruct` 互換性を検証するテストを追加。 |
| [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/docs/decision_log.md) | 2026-11-30 付で変更内容・理由・影響範囲を追記。 |

## 2. 検証結果

`.venv/bin/python` にて以下をすべて確認済み：

- `ruff check tests/test_phase_c_chat_template_date.py` → `All checks passed!`
- `ruff format --check tests/test_phase_c_chat_template_date.py` → `1 file already formatted`
- `bash -n scripts/run_h100_single_gpu_all.sh` → `bash -n OK`
- `python -m affective_empathy_eval.run --help` / `python v1/primary/run_phase_c.py --help` / `python v1/primary/phase_c/run_e6_specialization.py --help` → すべて `--chat-template-date` が正常表示
- `pytest -q tests/test_phase_c_chat_template_date.py tests/test_g8_expansion_and_future_prod.py` → **`24 passed in 23.15s`**

※ 既存の `run.py` / `run_phase_c.py` / `run_e6_specialization.py` 全体に対する `ruff check` は既存の未整形行（E501 等）が残るため、不要なリファクタリングは混ぜず今回の追加行および新規テストファイルのみ lint・format 準拠を確認した。

## 3. 再開コマンド（`llama_instruct` E3 Layer 2〜 → E4 → E6 → Summary）

`30 Nov 2026`（`prompt_hash = 569b82de3287a331`）のキャッシュおよび `Layer 0`（1/14 層）を引き継いで再開するコマンド：

```bash
cd /mnt/nas/home/hiromi/src/emo2/post_iclr && \
source .venv/bin/activate && \
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONUNBUFFERED=1 && \
python -m affective_empathy_eval.run \
  --stage v1 \
  --model-set scale_3b \
  --family llama \
  --device cuda:0 \
  --chat-template-date "30 Nov 2026"
```

（または `run_h100_single_gpu_all.sh` 経由でログ自動保存付き実行する場合：）

```bash
cd /mnt/nas/home/hiromi/src/emo2/post_iclr && \
DEV="cuda:0" \
CHAT_TEMPLATE_DATE="30 Nov 2026" \
INCLUDE_G8_CORE=0 INCLUDE_E1=0 INCLUDE_E2=0 INCLUDE_G8_7B=0 INCLUDE_E3_BEH=0 INCLUDE_E3_V1=1 \
bash scripts/run_h100_single_gpu_all.sh
```
