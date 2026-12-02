# 実装計画: G8 多モデル拡張 & Future E1〜E3 本番実行準備

作成日: 2026-11-24

## 目的
1. **G8（独立公開データセット EmoBank-192 / GoEmotions-192）の多モデル拡張**を行い、すでに完了している `Qwen2.5-1.5B-Instruct`（Stage 1）・`Llama-3.2-3B-Instruct`（Stage 2）に加え、残りの主要 Instruct モデルでも H100 で再現性検証を実行可能にする。また、人手最小対作成ツール `g8_authoring_ui.py` の起動・評価手順も併記する。
2. **採録強化向け実験 Future E1・E2・E3** を、既存テスト群（`tests/test_future_*.py`）および固定済み上流ファイル（`u0_model.py`, `u0_synthetic.py`, `configs/future_e*.yaml`）を一切壊さずに、H100 で安全かつ即座に本番実行できる状態へ整備する。

---

## 設計方針と不変条件

- **既存ファイルの保護**: `scripts/rebuttal/u0_model.py`（SHA-256 固定）、`scripts/rebuttal/u0_synthetic.py`（SHA-256 固定）、`configs/future_e{1,2,3}_*.yaml`（既存テストが暫定値・未登録拒否・7B ブロックを検証）、`configs/rebuttal_g{2..7}.yaml`、既存の `g8/configs/g8_*_stage{1,2}.yaml` は**一切変更しない**。
- **GPU 実行はユーザー手動**: エージェントは CPU での準備・事前検証・テストのみを行い、GPU 投入コマンドは `gpu_run_commands.md` にまとめて提示する。

---

## 1. G8 多モデル拡張（12 YAML を `g8/configs/` に追加）

対象データセット: 凍結済みの `g8/data/emobank_192/`（192 ペア）および `g8/data/goemotions_192/`（192 ペア）。
対象モデル（すべてローカルキャッシュ済み・`pad_to=320` 適合・チャットテンプレート SHA-256 固定）:

| タグ | `model_set` | モデル ID | 層数 | 単層 (`0.7407`) | 窓 (`±2`) | 区分 |
|---|---|---|---|---|---|---|
| `llama1b` | `primary_small` | `meta-llama/Llama-3.2-1B-Instruct` | 16 | 11 | `[9..13]` | 主対象（1B 4 ファミリ完遂） |
| `gemma1b` | `primary_small` | `google/gemma-3-1b-it` | 26 | 19 | `[17..21]` | 主対象（1B 4 ファミリ完遂） |
| `olmo1b` | `primary_small` | `allenai/OLMo-2-0425-1B-Instruct` | 16 | 11 | `[9..13]` | 主対象（1B 4 ファミリ完遂） |
| `qwen3b` | `scale_3b` | `Qwen/Qwen2.5-3B-Instruct` | 36 | 26 | `[24..28]` | 主対象（3B 2 ファミリ完遂） |
| `qwen7b` | `scale_7b` | `Qwen/Qwen2.5-7B-Instruct` | 28 | 20 | `[18..22]` | 任意（7B スケール確認） |
| `llama8b` | `scale_7b` | `meta-llama/Llama-3.1-8B-Instruct` | 32 | 23 | `[21..25]` | 任意（8B スケール確認） |

各設定は `stage: stage2` とし、既存の完了済み Stage 1 結果（`g8_emobank_s1_conf_001` / `g8_goemotions_s1_conf_001`）を `--stage1-run-dir` で参照する。

---

## 2. Future E1〜E2 本番ブロッカーの修正

事前監査で判明した 2 件の実バグを最小変更で修正する:

1. **`src/affective_empathy_eval/future_runs.py`（保護検査の自己誤検知）**:
   - 現行実装は `output_root = results/future` かつ `protect_roots = [results, ...]` のため、`FutureRun.start()` 後に自身が出力する `run_start.json` や `records.csv` を `finish()` が改変と誤検知し、`production` / `cpu_analysis` の全ランが強制 `failed` になる。
   - `take_digest(roots, *, exclude_dirs=None)` を追加し、`FutureRun.start` / `finish` から `exclude_dirs=[self.out_dir]` を渡すことで、自身の出力先のみを除外しつつ外部の保護対象は厳格に検証する。
2. **`scripts/future/e1_positive_control.py`（role フィルタ欠落と Base プロンプト）**:
   - `--ids-file` 指定時に `role == args.phase`（`calibration` / `evaluation`）の `pair_id` のみを抽出して実行する（未フィルタだと全ペアが両フェーズで実行され、`e1_gate_calibration.py` の `reverify_independence` で `calibration_pair_ids_differ_from_ids_file` 失敗となる）。
   - `variant == "base"` では `scripts/rebuttal/u0_multimodel.py` の `FormatAwareHFEngine(..., prompt_format="plain")` を使用し、V1/V2/V3/G1/E2 と一致する `plain` 形式＋境界正準化を行う（`instruct` は従来どおり `u0_model.HFEngine`）。

---

## 3. Future E1・E2・E3 の本番設定・凍結データ・事前登録

- **E1 本番準備**:
  - `future/data/e1_goemotions_192.csv`（GoEmotions-192 を `calibration` 96 / `evaluation` 96 へ整形、非 EmoBank、AIPsy と重複 0）および `future/data/e1_goemotions_192_provenance.json` を作成。
  - `future/configs/e1_positive_control_prod.yaml` を作成（`protect_roots: [results/derived, data/raw, v1/data/processed]` により他 GPU の `results/rebuttal` や `results/ablation` と並列実行可能）。
  - CPU で `e1_stimulus_split.py`（`e1_split_001`）を実行し、`independent: true` を確認。`ids.csv` SHA-256（`FUTURE_STIMULI_FROZEN`）と `spec_hash`（`FUTURE_PREREG e1`）を `docs/decision_log.md` に登録。
- **E2 本番準備**:
  - `future/data/e2_goemotions_null_pool.csv`（GoEmotions `simplified` `train` から `seed=42` で抽出した 1,000 文、Apache-2.0、非 EmoBank、AIPsy との完全一致・近似重複 0）を作成。
  - `future/configs/e2_state_space_prod.yaml` を作成（`delta: 0.10` / `null_percentile: 95` / `m: 200` を `fixed`、`pool.source_path` と `license_confirmed: true` を設定、`protect_roots` は並列安全設定）。
  - `spec_hash`（`FUTURE_PREREG e2`）を `docs/decision_log.md` に登録し、CPU で `e2_state_space.py make-controls --run-id e2_ctl_001` を実行して帰無対照 200 件（`controls.json`）を事前生成。
- **E3 本番準備**:
  - `scale_3b`（`qwen`・`llama` × `behavioral`・`v1`）は既に `e3_preflight.py` 合格済み。H100 実行コマンドと、`scale_3b` 完了後の `scale_7b` ゲート解除手順を `gpu_run_commands.md` に整理。

---

## 4. 検証計画（すべて CPU）
- 新規テスト `tests/test_g8_expansion_and_future_prod.py` を作成し、G8 12 YAML、`FutureRun` 保護修正、E1 role フィルタ＆再検証、E1/E2 本番事前登録チェックを網羅検証。
- `pytest`（`tests/test_future_*.py`, `tests/test_g8_*.py`, `tests/test_g8_expansion_and_future_prod.py`, `tests/test_multimodel_configs_and_base.py`）および `ruff check` / `ruff format --check` を全件実行。
