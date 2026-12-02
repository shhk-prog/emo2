# API Documentation

このリポジトリは外部向けの Web API を提供しない。公開される面は、コマンドライン、Python の公開 API、保存されるファイル形式、そしてローカルのデモ用 HTTP サーバである。

## 1. コマンドライン

### 1.1 統合 CLI（`src/affective_empathy_eval/run.py`）

`python -m affective_empathy_eval.run` の主な引数（pass 1 の記録を引き継ぐ。今回は再確認していない）。

| 引数 | 既定 | 意味 |
|---|---|---|
| `--stage` | 必須 | `behavioral`、`v1`、`v2`、`v3`、`scale_validation`、`all` |
| `--model-set` | `primary_small` | `primary_small`、`scale_validation`、`scale_3b`、`scale_7b` |
| `--family` / `--base-model` / `--instruct-model` | なし | 1 family または 1 対に絞る |
| `--device` | `cpu` | 本番は `cuda:0` |
| `--dry-run` | off | 重みを載せない。成果物は `dry_run/` に隔離 |
| `--max-samples` | なし | Behavioral と V1 は `--limit`、V2 は `--max-samples`、V3 RQ2 以降は `--subsample` に変換 |
| `--force` | off | 有効なキャッシュがあっても再計算 |
| `--all-layers` | off | V1 Phase C の全層因果パッチ |
| `--batch-size` | サブスクリプト既定 | Behavioral の候補尤度のバッチ |
| `--force-after-no-go` | off | V3 の RQ1 gate が完全一致の GO でないときに後続を継続 |

終了コード: V3 の RQ1 gate が GO でなければ 2 で止まる（`v3_gate_allows_continuation`）。

### 1.2 本番ラッパ（`scripts/run_production_*.sh`）

`run_production_{behavioral,v1,v2,v3}.sh <device> [EXTRA_ARGS...]` の形式。第 1 引数が device、第 2 引数以降が CLI へ転送される。`run_production_scale_ablation.sh` は第 1 引数に model set（`scale_3b` または `scale_7b`）を取る（pass 1）。

### 1.3 論文表と集計

| コマンド | 入力 | 出力 |
|---|---|---|
| `python scripts/build_all_paper_summaries.py [--strict]` | 各 Stage の `results/derived` | 既定 `results/derived/paper_summary/`（今回 `argparse` の既定値を確認） |
| `python scripts/generate_paper_results_tables.py [--repo-root] [--out-dir]` | 上記の tables CSV | 既定 `iclr2027/tables/`（LaTeX と Markdown。今回確認） |
| `python scripts/summarize_behavioral_aipsy.py [--repo-root] [--out-dir]` 他 4 件 | 各 Stage の derived | 既定 `iclr2027/tables/`（今回確認） |
| `python scripts/rebuttal/r8_appendix_supplement_tables.py --repo-root . --out-dir iclr2027/ICLR_2027/tables` | rebuttal の保存結果（読み取り専用） | 論文が読む表（未追跡）。`--out-dir` は必須（今回確認） |

## 1.4 rebuttal の CLI（`scripts/rebuttal/`、今回の `add_argument` 定義の確認）

| スクリプト | 引数 | 注意 |
|---|---|---|
| `r1_v3_gate_tables.py` | `--config` | CPU |
| `r2_behavioral_coupling.py` | `--config`、`--output-root` | CPU |
| `r2b_wordcount_control.py` | `--config`、`--r2-long`、`--run-id` | CPU |
| `r2c_wordcount_recomputed.py` | `--config`、`--r2b-long`、`--r2-long`、`--run-id` | CPU |
| `r3_mode_flatness.py` | `--config`、`--output-root` | CPU |
| `r4_v1_natural_shift.py` | `--config`、`--paper-table-tex`、`--output-root` | 既定の `--paper-table-tex` は `ICLR 2027_JP/tables/` の表（読み取り） |
| `r5_v1_alignment.py` | `--config`、`--paper-table-tex`、`--output-root` | 同上 |
| `r6_corrections.py` | `--config` | CPU |
| `r7_figures.py` | `--config` | GPU 不要 |
| `r8_appendix_supplement_tables.py` | `--repo-root`、`--out-dir`（必須） | 書き出し先は `--out-dir` |
| `g1_rescore_behavioral.py` | `--config`、`--model-set`、`--model`、`--device`、`--batch-size`、`--limit`、`--stimulus-ids`、`--stimulus-ids-file`、`--dry-run`、`--run-id` | GPU（本番）。`--dry-run` は重みを読まない |
| `g1_postprocess_behavioral.py` | `--config`、`--reanalysis-config`、`--g1-run`、`--model-tag`、`--allow-dry-run`、`--allow-missing-environment`、`--run-id` | CPU |
| `g1_rescore_v3_gate.py` | `--config`、`--model-set`、`--family`、`--layer`、`--device`、`--dry-run`、`--run-id` | GPU（本番） |
| `g1_postprocess_v3_gate.py` | `--config`、`--g1b-run`、`--family`、`--run-id`、`--output-root`、`--allow-dry-run` | CPU |
| `g1_env_compare.py` | `--ids-file`、`--primary-csv`、`--g1-run`、`--check-run`、`--model-tag`、`--output-root`、`--run-id` | CPU |
| `g1_select_env_check_ids.py` | `--out` | CPU・読み取り専用（40 刺激を選ぶ） |
| `g2_positive_control.py` | `--config`、`--run-kind {dry_run, production, cpu_test}`、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--output-root`、`--preflight` | GPU。`--preflight` は出力先もモデルも作らず、必須設定と承認の状況を表示する |
| `g3_independent_gate.py` | `--config`、`--phase {discovery, confirmation}`、`--run-kind`、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--output-root`、`--split-seed`、`--discovery-run`、`--g2-verdict`、`--preflight` | GPU。未確定値があれば拒否（実行例なし） |
| `g4_free_generation.py` | `--config`、`--run-kind`、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--output-root`、`--preflight` | 同上 |
| `g5_e4_redesign.py` | `--config`、`--run-kind`、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--output-root`、`--preflight` | 同上 |

- U0 の共通設定（`configs/rebuttal_u0.yaml`）は、`run_kinds: [dry_run, production, cpu_test]` と `experiment_ids: [g2, g3, g4, g5, u0_check]` を定める。`cpu_test` は承認と環境の検査の対象外（設定の `required` 節の記述）。
- `g1_*` の本番と後処理の引数は、`docs/decision_log.md` の 2026-11-13 の行で承認された run 名（`g1_beh_qwen_base_001` など）に対応する。

## 2. Python の公開 API（`src/affective_empathy_eval/`）

`__init__.py` が共通関数を再公開する。主な関数は次のとおり（pass 1 の記録を引き継ぐ。`likelihood.py`、`io.py`、`models/registry.py`、`interventions.py`、`paper_summary/schema.py` は今回再確認していない）。

| モジュール | 関数・クラス（抜粋） | 役割 |
|---|---|---|
| `likelihood.py` | `build_va_candidates`、`build_vad_candidates`、`compute_sequence_likelihoods_for_candidates`、`evaluate_expected_va_from_prompt`、`compute_emd_va`、`resolve_joint_stage_index`、`validate_sequence_likelihood_protocol` | 候補尤度と期待値、分布距離 |
| `io.py` | `save_experiment_result`、`is_experiment_completed`、`resolve_output_dirs`、`resolve_log_dir`、`archive_existing_file` | 結果の保存、完了判定、出力先 |
| `models/registry.py` | `ModelRegistry`、`get_registry`、`load_model_set`、`resolve_models_from_args`、`add_model_selection_args` | モデル定義の解決。未知 family は `KeyError` |
| `models/hooks.py` | `ActivationHookManager`、`apply_direction_intervention` | 活性化フック |
| `interventions.py` | `estimate_interventional_slope`、`compute_causal_leverage`、`apply_centered_projection_removal_subspace` | 介入と因果的影響 |
| `reanalysis.py`（今回全文を読了） | `ReanalysisRun`（`start`、`register_input`、`write_csv`、`write_json`、`write_text`、`register_output`、`output_path`、`finish`）、`load_config`、`resolve`、`sha256_file`、`sanitize_json`、`pearson`、`dummy_matrix`、`residualize`、`partial_corr`、`bootstrap_corr_ci`、`shuffled_pair_null`、`within_group_permutation_p`、`ci_passes`、`ci_upper_passes`、`gate_axis_decision`、`h1_criteria` | rebuttal の再解析と実行記録、統計 |
| `scoring_variants.py`（今回全文を読了） | `ScoreVariant`、`variants_from_config`、`base_scores`、`softmax_last_axis`、`mode_onehot_last_axis`、`variant_probs`、`candidate_value_matrix`、`expected_values`、`flatness_diagnostics` | 採点バリアント（G1 の後処理）。`base` は `mean` か `sum`、`mode` は one-hot |
| `paper_summary/schema.py` | `PAPER_SUMMARY_COLUMNS` | 19 列の共通スキーマ |

### 2.1 `reanalysis.py` と `scoring_variants.py` の振る舞い（今回読了）

- `ReanalysisRun.start` は `out_dir = results/rebuttal/<analysis>/<run_id>` を作る。既に存在すれば `FileExistsError` で拒否する（上書きしない）。`run_id` を省略すると `UTC 時刻_短縮SHA_設定ハッシュ8桁_乱数8桁` を作る。
- `register_input` は存在しないファイルと、出力先の中にある入力を拒否する。入力の SHA-256 を `inputs` に残す。
- `_target` は出力先の外への書き込み、既存ファイル、入力と同じファイルへの書き込みを拒否する。
- `finish` は `manifest.json` を書く。キーは `analysis`、`run_id`、`status`、`error`、`role`（`rebuttal_sensitivity_or_supplementary_analysis`）、`replaces_primary_analysis`（false）、`started_at`、`finished_at`、`command`、`git_sha`、`git_dirty_paths`、`config_path`、`config_sha256`、`python`、`platform`、`host`、`inputs_sha256`、`outputs_sha256`、`notes`。
- `__exit__` は例外のときに `status: failed` と `error` を書いてから例外を再送出する。
- `h1_criteria(raw_ci, qwen_sign)` は 2 つの基準を分けて返す。`literal_p49` は Δ の CI 下限 > 0。`sign_aligned_post_hoc` は符号 s で揃えた CI 下限 > 0（docstring に「2026-09-25 に、replication の結果を算出した後で導入されたので、事前指定として扱わない」と明記）。
- `scoring_variants.base_scores` は `mean` のとき、`m_c = 0` の候補を割らない（既存実装どおり）。`softmax_last_axis` は温度の下限を 1e-6 にする。`mode_onehot_last_axis` は同点を先頭にする（`np.argmax` と同じ）。
- `variants_from_config` は変換名の重複を例外にする（`g1_post_qwen_base_001` の失敗の原因。`decision_log.md` の記録）。

## 3. 保存されるファイル形式

### 3.1 結果の封筒（JSON）

`save_experiment_result` が書く JSON の封筒は次のキーを持つ（pass 1）。

- `execution_success`（真のとき完了とみなす）
- `stage`
- `experiment_id`
- `completed_at`
- `results`

`is_experiment_completed` は `execution_success` が真で、かつ指定があれば manifest の model hash と config hash が一致したときだけスキップを許す。`--force` は常に再計算する。

### 3.2 論文集計の 19 列（pass 1）

`stage`、`rq`、`family`、`alignment`、`task`、`axis`、`condition`、`metric`、`estimate`、`value_text`、`ci_low`、`ci_high`、`p`、`q`、`n`、`is_primary`、`analysis_role`、`source_artifact`、`source_key`。

`analysis_role` の値は `primary`、`confirmatory`、`discovery`、`secondary`、`control`、`diagnostic`。

### 3.3 rebuttal の実行記録（manifest）

- CPU の再解析（`ReanalysisRun`）: `manifest.json`（上記 2.1 のキー）。
- U0 の run（`configs/rebuttal_u0.yaml`）: `manifest.start.json`（開始時）、`manifest.json`（確定時）、`run.log`。`schema_version: 2`。`reserved_files` は run 自身が書いてはならないファイル（manifest 系とログは U0 だけが書く）。
- G2 の dry-run の結果（`results/rebuttal/g2_positive_control/<run_id>/`）: `manifest.start.json`、`manifest.json`、`engine_info.json`、`numerics.json`（batch_aligned の場合）、`s2_check.json`（`tau_measured`、`s2_max_abs_diff`、`recompute_max_abs_diff`、`rule`、`spec_sha256`）、`records.csv`、`raw_va.npz`、`run.log`。
- G1-b の結果（`g1_scoring/g1b_qwen_001/v3_gate/qwen/`）: `rq1_results.json`（pass 1 の確認を引き継ぐ。今回は内容を読んでいない）。

## 4. デモの HTTP API（ローカル、`demo/app/server.py`）

標準ライブラリ `ThreadingHTTPServer` で動く。既定のアドレスは `127.0.0.1:8765`。

| メソッド | パス | 役割 |
|---|---|---|
| GET | `/api/status` | サーバの状態 |
| GET | `/api/replay` | 論文の事前計算データの再生 |
| GET | `/api/steering_meta` | ステアリングの設定情報 |
| GET | `/api/gallery` | 例示データの一覧 |
| GET | `/api/experiments` | フル実験の一覧（`--enable-experiments` 時） |
| GET | `/api/experiments/result` | フル実験の結果 |
| POST | `/api/measure` | 指定の文と 8 モデルの計測 |
| POST | `/api/steer` | ステアリング（デモ専用の α は主解析の外） |
| POST | `/api/sweep` | 係数の掃引 |
| POST | `/api/experiments/run` | フル実験の起動（GPU、`--enable-experiments` 時のみ） |
| POST | `/api/experiments/cancel` | フル実験の中止 |

認証は持たない。ローカル利用を前提とする（pass 1 の記録）。

## 5. 外部 API・外部サービス

なし。API キーは使わない（`scripts/rebuttal/u0_gates.py` の docstring は外部 API を呼ばないと記す。pass 1）。モデルは Hugging Face からローカルに読み込む（固定 revision）。
