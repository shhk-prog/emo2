# API Documentation

このリポジトリは外部向けの Web API を提供しない。公開される面は、コマンドライン、Python の公開 API、保存されるファイル形式、そしてローカルのデモ用 HTTP サーバである。

## 1. コマンドライン

### 1.1 統合 CLI（`src/affective_empathy_eval/run.py`）

`python -m affective_empathy_eval.run` の主な引数。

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

`run_production_{behavioral,v1,v2,v3}.sh <device> [EXTRA_ARGS...]` の形式。第 1 引数が device、第 2 引数以降が CLI へ転送される。`run_production_scale_ablation.sh` は第 1 引数に model set（`scale_3b` または `scale_7b`）を取る。

### 1.3 論文表と集計

| コマンド | 入力 | 出力 |
|---|---|---|
| `python scripts/build_all_paper_summaries.py [--strict]` | 各 Stage の `results/derived` | `results/derived/paper_summary/` |
| `python scripts/generate_paper_results_tables.py [--out-dir]` | 上記の tables CSV | 既定 `iclr2027/tables/`（LaTeX と Markdown） |
| `python scripts/rebuttal/r8_appendix_supplement_tables.py --repo-root . --out-dir iclr2027/ICLR_2027/tables` | rebuttal の結果 | 論文が読む表（未追跡） |

## 2. Python の公開 API（`src/affective_empathy_eval/`）

`__init__.py` が共通関数を再公開する。主な関数は次のとおり（シグネチャは一部のみ確認）。

| モジュール | 関数・クラス（抜粋） | 役割 |
|---|---|---|
| `likelihood.py` | `build_va_candidates`、`build_vad_candidates`、`compute_sequence_likelihoods_for_candidates`、`evaluate_expected_va_from_prompt`、`compute_emd_va`、`resolve_joint_stage_index`、`validate_sequence_likelihood_protocol` | 候補尤度と期待値、分布距離 |
| `io.py` | `save_experiment_result`、`is_experiment_completed`、`resolve_output_dirs`、`resolve_log_dir`、`archive_existing_file` | 結果の保存、完了判定、出力先 |
| `models/registry.py` | `ModelRegistry`、`get_registry`、`load_model_set`、`resolve_models_from_args`、`add_model_selection_args` | モデル定義の解決。未知 family は `KeyError` |
| `models/hooks.py` | `ActivationHookManager`、`apply_direction_intervention` | 活性化フック |
| `interventions.py` | `estimate_interventional_slope`、`compute_causal_leverage`、`apply_centered_projection_removal_subspace` | 介入と因果的影響 |
| `reanalysis.py` | `ReanalysisRun`、`load_config`、`resolve`、`bootstrap_corr_ci`、`h1_criteria` | rebuttal の再解析と実行記録 |
| `scoring_variants.py` | `variant_probs`、`expected_values`、`flatness_diagnostics` | 採点バリアント（rebuttal 用） |
| `paper_summary/schema.py` | `PAPER_SUMMARY_COLUMNS` | 19 列の共通スキーマ |

## 3. 保存されるファイル形式

### 3.1 結果の封筒（JSON）

`save_experiment_result` が書く JSON の封筒は次のキーを持つ。

- `execution_success`（真のとき完了とみなす）
- `stage`
- `experiment_id`
- `completed_at`
- `results`

`is_experiment_completed` は `execution_success` が真で、かつ指定があれば manifest の model hash と config hash が一致したときだけスキップを許す。`--force` は常に再計算する。

### 3.2 論文集計の 19 列

`stage`、`rq`、`family`、`alignment`、`task`、`axis`、`condition`、`metric`、`estimate`、`value_text`、`ci_low`、`ci_high`、`p`、`q`、`n`、`is_primary`、`analysis_role`、`source_artifact`、`source_key`。

`analysis_role` の値は `primary`、`confirmatory`、`discovery`、`secondary`、`control`、`diagnostic`。

### 3.3 rebuttal の実行記録（manifest）

`reanalysis.py` の docstring による。run ごとに run_id、Git SHA（未コミット変更の有無を含む）、コマンド、設定の内容ハッシュ、全入力と出力の SHA-256、実行時刻、ホストを残す。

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

認証は持たない。ローカル利用を前提とする。

## 5. 外部 API・外部サービス

なし。API キーは使わない（rebuttal の `u0_gates.py` は外部 API を呼ばないと記している）。モデルは Hugging Face からローカルに読み込む。
