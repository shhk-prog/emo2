# 実装計画: G2〜G8 多モデル本実験対応および G8 評価基盤整備

作成日: 2026-11-19

## 1. 目的と対象範囲

既に完了している `Qwen2.5-1.5B-Instruct` に加え、`primary_small` コホートの残り 7 モデル（Instruct 3 モデル + Base 4 モデル）で G2〜G7 の本実験を H100 × 2（`iag-03` 固定、並列実行）で完遂できるようにコード・設定を整備し、あわせて G8（独立新規 192 ペア検証）の評価スクリプト・評価設定を準備する。

### 対象モデル（7 モデル新規 + `qwen_instruct` 完了済 = 計 8 モデル）

| モデルキー | `model_id` | 層数 | `prompt_format` | G2 層 (相対深度 0.5185) | G5 層 (V1 E4 Primary) | G6/G7 層 (相対深度 0.7407, ±2 窓) |
|---|---|---:|---|---:|---:|---|
| `llama_instruct` | `meta-llama/Llama-3.2-1B-Instruct` | 16 | `chat` | 8 | 2 | 11 (`[9..13]`) |
| `gemma_instruct` | `google/gemma-3-1b-it` | 26 | `chat` | 13 | 12 | 19 (`[17..21]`) |
| `olmo_instruct` | `allenai/OLMo-2-0425-1B-Instruct` | 16 | `chat` | 8 | 6 | 11 (`[9..13]`) |
| `qwen_base` | `Qwen/Qwen2.5-1.5B` | 28 | `plain` | 14 | 12 | 20 (`[18..22]`) |
| `llama_base` | `meta-llama/Llama-3.2-1B` | 16 | `plain` | 8 | 4 | 11 (`[9..13]`) |
| `gemma_base` | `google/gemma-3-1b-pt` | 26 | `plain` | 13 | 3 | 19 (`[17..21]`) |
| `olmo_base` | `allenai/OLMo-2-0425-1B` | 16 | `plain` | 8 | 4 | 11 (`[9..13]`) |

※ 8 モデルすべてローカルキャッシュ存在・`pad_to=320` 適合（最大結合長: `va81 ≤ 315`, `vad729 ≤ 320`）・V1 キャッシュ存在・V1 discovery/confirmation 分割一致を CPU で確認済み。

---

## 2. 変更方針と不変制約

1. **既存結果・既存仕様・既存テストを破壊しない**
   - `configs/rebuttal_g{2..7}.yaml` は一切変更しない（完了済み `qwen_instruct` run とテストの spec SHA-256 を保全）。
   - `scripts/rebuttal/u0_model.py` と `scripts/rebuttal/u0_synthetic.py` は一切変更しない（`configs/future_e1_positive_control.yaml` / `future_e2_state_space.yaml` の `spec.upstream_api` SHA-256 固定を維持）。
   - `results/rebuttal/` 以下の既存完了 run は一切変更しない。
2. **環境固定**: ユーザー決定に従い、全設定で `environment_pin: {host: iag-03, gpu_name: NVIDIA H100 NVL}` を維持し、`srun -p h100 -w iag-03 --gres=gpu:1` の 2 並列実行を前提とする。

---

## 3. 具体的な修正内容

### 3.1 H100 × 2 並列実行のための保護検査拡張
- **対象**: `configs/rebuttal_u0.yaml`, `scripts/rebuttal/u0_protection.py`, `scripts/rebuttal/g{2..7}_*.py`
- **課題**: 現行は `results/rebuttal` 配下の全ファイル追加を `content_mismatches` として `status="failed"` にするため、2 並列実行すると相互干渉で失敗する。
- **修正**:
  - `configs/rebuttal_u0.yaml` の `protection` に `append_only_roots: [results/rebuttal]` を追加。
  - `u0_protection.py` の `compare_digests` に省略可能な `append_only_roots: list[str] | None = None` 引数を追加（既定 `None` で既存 API・既存テストと完全互換）。
  - `append_only_roots` 指定時、`<root>/<analysis>/<run_id>/...` のうち **開始時点で 1 ファイルも存在しなかった新規 `<root>/<analysis>/<run_id>` ディレクトリ配下への新規ファイル追加**のみ `concurrent_run_additions` に記録し、`content_mismatches` から除外する。
  - 開始時点で存在したファイル・既存 run ディレクトリ内への追加/変更/削除、および他保護ルート（`v1/results`, `configs` 等）へのあらゆる変更は、従来どおり厳格に `content_mismatches` / `unchanged=False` とする。
  - `compare_digests_from_config(cfg_u0, before, after)` を追加し、`g2`〜`g7`・`g8` から利用する。

### 3.2 Base モデル (`format_type="plain"`) 対応
- **対象**: `scripts/rebuttal/u0_multimodel.py`（新規）, `scripts/rebuttal/g{2..7}_*.py` の `build_engine`
- **課題**:
  1. `u0_model.py` の `HFEngine.prepare` は `format_type="chat"` 固定のため、`chat_template` を持たない `llama_base` / `gemma_base` / `olmo_base` が `ValueError` で停止する。
  2. `format_type="plain"` の末尾スペース (`"Response: "`) が BPE で `" {"` にマージされるため、未正準化の `prepare` / `validate_stage_index_invariance` が `pre_V` / `pre_A` で `AssertionError` を起こす。
- **修正**:
  - `scripts/rebuttal/u0_multimodel.py` に `FormatAwareHFEngine(um.HFEngine)` と `resolve_prompt_format(spec)` を実装。
  - `format_type == "chat"` の場合は親クラス `HFEngine.prepare()` をそのまま呼び出し、Instruct モデルの挙動を 1 ビットも変えない。
  - `format_type == "plain"` の場合は `canonicalize_prompt_candidate_boundary` を適用した上で、`prompt_end`（＝`cand_start - 1`）と `pre_V`/`pre_A` の stage index invariance を検証・設定する。
  - `g2`〜`g7` の `build_engine`（G7 は `AblationHFEngine` の親クラス）で `FormatAwareHFEngine` を使用。

### 3.3 多モデル設定ファイルの生成と G3 承認補助
- **対象**: `configs/rebuttal_multimodel/g{2..7}_<model_key>.yaml`（42 ファイル）、`scripts/rebuttal/build_g3_approval.py`（新規）
- 各実験の仕様は `qwen_instruct` と完全統一し、モデル識別・`prompt_format`・事前固定層・V1 キャッシュ参照のみをモデル別に設定する。
- G3 Confirmation 実行前に、完了済みモデル別 G2 run の `g2_verdict.json` から SHA-256 を検証して `g2_additional_approval` YAML スニペットを生成・追記できる補助ツール `scripts/rebuttal/build_g3_approval.py` を用意する。

### 3.4 G8 独立検証の評価基盤
- **対象**: `scripts/rebuttal/u0_records.py`（`g8` 追加）, `scripts/rebuttal/g8_independent_eval.py`（新規）, `configs/rebuttal_g8_eval_stage1.yaml`, `configs/rebuttal_g8_eval_stage2.yaml`
- `docs/rebuttal_g7_g8_design/g8_spec.md` §1〜§8 に厳密準拠：
  - `g8/data/g8_manifest.json`、`g8_pairs.csv`、`g8_split.json` のハッシュ照合（未固定・改ざんは起動前に拒否）。
  - Stage 1（`Qwen2.5-1.5B-Instruct`）: Discovery 96 ペアで G6 の 12 構成（P-0〜P-3）と G7 の pre_A 4 構成（N-0〜N-3）を評価し、G6 の辞書式選択規則で 1 構成を選択。Confirmation 96 ペアは選択された 1 構成が存在する場合のみ独立評価。
  - Stage 2（`meta-llama/Llama-3.2-3B-Instruct`, revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`）:
    - 実行時にチャットテンプレートの SHA-256 (`5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4`) を照合し、不一致なら即停止。
    - Stage 1 の完了済み run で測定法が成立（`stage1_method_established == true`）していない限り Stage 2 の本番実行を拒否。

---

## 4. 検証計画

1. 新規・既存テストの実行（`pytest`）:
   - `tests/test_u0_protection.py`（並列追記許可・既存 run 改変拒否のテスト追加）
   - `tests/test_multimodel_configs_and_base.py`（42 YAML 検証、Base `plain` 境界正準化の実トークナイザ検証、G2〜G7 cpu_test）
   - `tests/test_g8_independent_eval.py`（freeze 検証、テンプレート SHA-256 検証、Stage 1→2 ゲート、cpu_test）
   - 既存テスト `test_u0_*`, `test_g2_*`〜`test_g8_*`, `test_future_hardening.py` の全件合格確認
2. `ruff check` / `ruff format --check`（変更・新規ファイルすべて）
3. `u0_model.py` と `u0_synthetic.py` の SHA-256 不変確認
4. 全 42 YAML + G8 Stage 1/2 の `--preflight` 動作確認（CPU のみ、GPU は一切使用しない）
