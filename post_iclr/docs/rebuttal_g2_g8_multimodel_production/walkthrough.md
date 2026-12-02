# ウォークスルー: G2〜G8 多モデル本実験対応および G8 評価基盤整備

作成日: 2026-11-19（CPU 検証のみ完了・GPU は未実行。本人が `srun` 内で実行する）

## 1. 変更・新規作成したファイル

### 1.1 並列実行保護対応（H100 × 2 並列で相互干渉させない）
- `configs/rebuttal_u0.yaml`: `experiment_ids` に `g6, g7, g8`、`protection.append_only_roots: [results/rebuttal]` を追加。
- `scripts/rebuttal/u0_protection.py`: `compare_digests` に `append_only_roots` 対応を追加し、`compare_digests_from_config` を新設。実行開始時点で `manifest.json` が既に存在する完了済み run や他保護ルート（`v1/results`, `configs` 等）の改変・削除は従来どおり厳格に拒否しつつ、`results/rebuttal/<analysis>/<new_or_in_progress_run_id>/` への並列追記のみ `concurrent_run_changes` として許容・記録。
- `scripts/rebuttal/g{2,3,4,5,6,7}_*.py`: `run.protection_probe` を `prot.compare_digests_from_config` へ接続。

### 1.2 Base モデル (`format_type="plain"`) 対応（`u0_model.py` / `u0_synthetic.py` は不変）
- `scripts/rebuttal/u0_multimodel.py`（新規）:
  - `resolve_prompt_format(spec)`: `variant=="base"` は `plain`、`instruct` は `chat` に自動解決。
  - `FormatAwareHFEngine(um.HFEngine)`: `chat` 時は親クラス `HFEngine.prepare` を無改変で呼び出し、`plain` 時は末尾スペース（`"Response: "`）による BPE マージ違反を防ぐため `canonicalize_prompt_candidate_boundary` を適用して `prompt_end`（`cand_start - 1`）・`pre_V`・`pre_A` の位置不変性を検証・決定。
- `scripts/rebuttal/g{2,3,4,5,6,7}_*.py`: `build_engine`（G7 は `AblationHFEngine` の基底クラス）を `FormatAwareHFEngine` へ接続。
- **不変性確認**: E1/E2 が SHA-256 固定している `u0_model.py`（`9eae248d...`）・`u0_synthetic.py`（`34dde4a4...`）は 1 バイトも変更していない。

### 1.3 多モデル用設定（42 YAML）と G3 承認補助
- `configs/rebuttal_multimodel/g{2..7}_<model_key>.yaml`（新規 42 ファイル）:
  - 対象 7 モデル: `llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`, `llama_base`, `gemma_base`, `olmo_base`（既存完了済み `qwen_instruct` と合わせて `primary_small` 全 8 モデルを網羅）。
  - 基準設定 `configs/rebuttal_g{2..7}.yaml` は一切未変更。
  - 全ファイルで `environment_pin: {host: iag-03, gpu_name: NVIDIA H100 NVL}`、`pad_to: 320`（G4 を除く）を固定。
- `scripts/rebuttal/build_g3_approval.py`（新規）: 完了済み G2 `g2_verdict.json` と G3 Discovery を検証し、多モデル G3 YAML の `upstream`（`g2_additional_approval` 等）を更新する補助ツール（基準 `configs/rebuttal_g3.yaml` の上書きは拒否）。

### 1.4 G8 独立検証の評価基盤
- `scripts/rebuttal/u0_records.py`: `EXPERIMENT_IDS` に `g8` を追加。
- `configs/rebuttal_g8_eval_stage1.yaml` / `configs/rebuttal_g8_eval_stage2.yaml`（新規）: `docs/rebuttal_g7_g8_design/g8_spec.md` §1〜§8 準拠。Stage 2 は `Llama-3.2-3B-Instruct`（rev `0cb88a4f...`）およびチャットテンプレート SHA-256（`5816fce1...`）を固定。
- `scripts/rebuttal/g8_independent_eval.py`（新規）: `g8_data_tools.py freeze` 出力の全ハッシュ照合、チャットテンプレート SHA-256 照合、Discovery/Confirmation 分離、G6 感度 12 構成＋G7 必要性 pre_A 4 構成の統合評価、Stage 1 → Stage 2 ゲートを実装。

### 1.5 ドキュメント・決定ログ
- `docs/decision_log.md`: 今回の変更を追記。
- `docs/rebuttal_g2_g8_multimodel_production/{task.md,implementation_plan.md,gpu_run_commands.md,walkthrough.md}` を作成。

---

## 2. 実施した検証結果（すべて CPU 上で完了）

| 検証項目 | コマンド / 対象 | 結果 |
|---|---|---|
| U0・並列保護・多モデル 42 YAML・Base 4 トークナイザ・G8・E1/E2 固定チェック | `pytest -q tests/test_u0_*.py tests/test_multimodel_configs_and_base.py tests/test_g8_independent_eval.py tests/test_future_hardening.py` | **221 passed**（0 failed） |
| G2〜G8 全回帰テスト | `pytest -q tests/test_g{2..8}_*.py` | **293 passed, 2 deselected**（0 failed） |
| Lint / Format | `ruff format --check` / `ruff check`（変更・新規 14 ファイル） | **All checks passed / 14 files formatted** |
| 共有ファイル SHA-256 不変 | `sha256sum scripts/rebuttal/u0_{model,synthetic}.py` | E1/E2 固定値と完全一致 |
| G8 preflight ガードレール | `g8_independent_eval.py --preflight`（Stage 1/2） | 未固定データ・Stage 1 未指定を適切に拒否、登録ハッシュ一致 |

### 未実施の検証（実機 GPU 依存）
- 実機 H100 (`iag-03`) 上での Base モデルおよび Llama/Gemma/OLMo Instruct モデルの恒等性 dry-run と本番実行（本人が `gpu_run_commands.md` の §2 dry-run から順に実施する）。

---

## 3. 本実験実行コマンド

H100 × 2（`srun -p h100 -w iag-03 --gres=gpu:1` を 2 ターミナル並列）の完全コマンド集・所要時間目安・Wave 間の `build_g3_approval.py` 手順・G8 実行手順は以下を参照してください。

- [gpu_run_commands.md](file:///mnt/nas/home/hiromi/src/emo2/docs/rebuttal_g2_g8_multimodel_production/gpu_run_commands.md)

---

## 4. 追記（2026-11-19 23:00）: G4 greedy 生成の非決定性修正（`llama_instruct`）

- **事象**: `g4_llama_instruct_prod_001` の `repro_check` で 7/8 一致（`P_admiration-d1-v2` clinical で 2 回の greedy 生成が不一致）となり `ReproCheckError` で停止。
- **原因**: `do_sample=False`（`GenerationMode.GREEDY_SEARCH`）自体は正常だが、H100 (Hopper) + `bf16` の `attn_implementation="sdpa"`（FlashAttention/cuDNN）および `CUBLAS_WORKSPACE_CONFIG` 未設定の非決定的加算順序による 1 ULP 揺らぎで argmax が入れ替わった。
- **修正**: [u0_multimodel.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/u0_multimodel.py) の `FormatAwareHFEngine.generate_greedy` をオーバーライドし、生成中のみ `torch.nn.attention.sdpa_kernel(SDPBackend.MATH)` と `torch.use_deterministic_algorithms(True, warn_only=True)` を有効化（終了後に元の設定へ復元）。実行時にも `CUBLAS_WORKSPACE_CONFIG=:4096:8` を併用する。
- **影響範囲**: `u0_model.py` / `u0_synthetic.py` / `configs/` / 既存結果は無変更。GPU-B で並列実行中の他ジョブの保護検査には影響しない。

---

## 5. 追記（2026-11-21）: G8 作成・評価スタジオ（1 ペアずつ表示＋基準ガイド付きローカル Web UI）

- **追加ファイル**: [g8_authoring_ui.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/g8_authoring_ui.py)、[test_g8_authoring_ui.py](file:///mnt/nas/home/hiromi/src/emo2/tests/test_g8_authoring_ui.py)
- **機能**:
  1. **基準ガイドタブ**: 執筆・評価ルーブリック（三人称・過去形、6〜14 文、語数範囲、禁止情動語 28 語、8 感情の焦点と期待 VA 方向、既存 192 ペアとは独立したオリジナル構造サンプル）を最初に表示。
  2. **作成モード（`authoring_sheet.csv`）**: 1 ペアずつ表示し、語数・語数差・Neutral 禁止語をリアルタイム判定して原子的保存（`llm_*` 列は常に空を維持）。
  3. **評価モード（`review_sheet.csv`）**: 1 ペアずつ表示し、ボタン選択（`はい/いいえ`、類似度候補は比較テキスト並列表示＋`distinct/duplicate` 選択）で記入・保存。作成者と同一人物の場合は警告。
  4. **進捗・一括検査タブ**: 感情別進捗表と埋め込みなしの高速一括検査。
- **セキュリティ検証項目（`test_g8_authoring_ui.py` で検証）**:
  - `127.0.0.1` のみ許可（`0.0.0.0` 拒否）
  - 厳格 CSP（per-request nonce、`'unsafe-inline'` 禁止）、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff`、`Cache-Control: no-store`、`Permissions-Policy`
  - 全 POST API の `X-CSRF-Token` 検証（欠落・不一致は 403）、HTTP メソッド allow-list（`GET`/`POST` 以外は 405）
  - DOM API のみ使用（`innerHTML`/`outerHTML`/`document.write`/`alert` 不使用）

---

## 6. 追記（2026-11-23）: G8 独立検証用 既存公開データセット 3 種の構築・凍結・評価設定整備

- **構築スクリプト**: [g8_build_public_datasets.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/g8_build_public_datasets.py)（`seed=20261123`、追記専用）
- **凍結データ（`g8/data/`）と評価設定（`g8/configs/`、U0 保護対象外のため稼働中ジョブに影響なし）**:
  1. **EmoBank-192**（`g8/data/emobank_192/` / `g8/configs/g8_emobank_stage{1,2}.yaml`）: 192 ペア (96/96)、既存 `stimuli*.csv` 1,296 件と重複 0 件、最大語数差 1 語、最大結合長 222 ≤ 320。
  2. **GoEmotions-192**（`g8/data/goemotions_192/` / `g8/configs/g8_goemotions_stage{1,2}.yaml`）: 192 ペア (96/96)、全 192 ペア語数差 0 語、最大結合長 176 ≤ 320。
  3. **AIPsy-Moderate-48**（`g8/data/aipsy_moderate_48/` / `g8/configs/g8_aipsy_moderate_stage{1,2}.yaml`）: 48 ペア (24/24)、既存 192 ペアと重複 0 件、最大結合長 291 ≤ 320。
- **改訂記録**: [g8_spec.md §9](file:///mnt/nas/home/hiromi/src/emo2/docs/rebuttal_g7_g8_design/g8_spec.md) および [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/docs/decision_log.md) に追記済み。

---

## 7. 追記（2026-11-23 20:52）: G8 Stage 2 (`scale_3b`) モデル読込修正

- **事象**: `g8_emobank_s2_disc_001` および `g8_goemotions_s2_disc_001`（いずれも Stage 1 Confirmation 成立後に自動進行）で `u0_model.load_pinned_model` が `primary_small` のみを検索したため `KeyError` で停止。
- **修正**: `u0_model.py` は不変のまま、[u0_multimodel.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/u0_multimodel.py) に `load_pinned_model_from_set(..., model_set=...)` を追加し、[g8_independent_eval.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/g8_independent_eval.py) の `build_engine` から `spec["model"]["model_set"]`（Stage 2 は `scale_3b`）を渡すように修正。
