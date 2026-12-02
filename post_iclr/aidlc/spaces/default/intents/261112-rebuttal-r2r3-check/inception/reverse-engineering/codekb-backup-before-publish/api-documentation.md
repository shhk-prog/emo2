# API Documentation — emo2

emo2 の API 面は (1) CLI、(2) Python ライブラリ関数、(3) デモの HTTP API、(4) ファイル契約（JSON 封筒・19 列スキーマ）の 4 種である。ネットワーク公開の本番 API は無い。

## 1. CLI

### 1.1 統合 CLI `python -m affective_empathy_eval.run`

出典: `src/affective_empathy_eval/run.py` L46–98、`models/registry.py` L424–452。

| フラグ | 既定 | 対象 Stage | 内容 |
|---|---|---|---|
| `--stage` | 必須 | 全体 | `behavioral`, `v1`, `v2`, `v3`, `scale_validation`, `all`（`all` は `PRODUCTION_STAGE_ORDER` の順） |
| `--model-set` | `primary_small` | 全体 | `primary_small`, `scale_validation`, `scale_3b`, `scale_7b` |
| `--family` | なし | 全体 | 1 family に絞る。未知は `KeyError` |
| `--base-model` / `--instruct-model` | なし | 全体 | model ID の上書き。`--family` 必須（無いと `ValueError`） |
| `--device` | `cpu` | 全体 | 本番は `cuda:0` |
| `--dry-run` | off | 全体 | 重みを載せない。出力は `dry_run/` に隔離 |
| `--max-samples` | なし | 全体 | Behavioral/V1 は `--limit`、V2 は `--max-samples`、V3 RQ2 以降は `--subsample` に変換して転送 |
| `--all-layers` | off | V1 Phase C | 全層因果パッチ |
| `--force-after-no-go` | off | V3 | ゲートが `GO` 以外でも RQ2 以降を続行 |
| `--batch-size` | なし | Behavioral | 候補尤度のバッチサイズ |
| `--force` | off | Behavioral/V1/V2/V3 | キャッシュを無視して再計算 |

**終了コード**: サブプロセス失敗時はその終了コードで `sys.exit`（L123–126）。V3 ゲートが `GO` 以外かつ `--force-after-no-go` なしで `2`（L219–224）。

**副作用**: 起動時に `resolve_log_dir` 配下へ `run_{stage}_{YYYYMMDD_HHMMSS}.log` を作成し、データセット件数をログする（L367–389）。

**Stage ごとの dispatch**（L129–364）:

| Stage | 起動するスクリプト（順） |
|---|---|
| behavioral | family×{base,instruct} ごとに `behavioral/primary/run_behavioral_emobank.py` → `run_behavioral_aipsy.py`、最後に `behavioral/analysis/summarize_behavioral_{emobank,aipsy}.py` |
| v1 | 統制 CSV が無ければ `v1/primary/prepare_v1_phase_b_controls.py`。各モデルで `run_phase_a.py` → `run_phase_b.py --task-type reader` → `--task-type self` → `run_phase_c.py` → `phase_c/run_e6_specialization.py`、最後に `phase_c/summarize_phase_c.py` |
| v2 | `v2/primary/run_rq1_rq2_cross_decoding.py` → `run_rq3_causal_map.py` → `run_rq4_recovery_patching.py`、family 等の指定が無ければ `run_confirmatory_analysis.py` |
| v3 | `v3/primary/run_rq1_state_induction.py` → ゲート判定 → `run_rq2_spatiotemporal_maps.py` → `run_rq3_path_mediation.py` → `run_confirmatory_replication.py` |
| scale_validation | `scripts/run_scale_validation.py`（`--device`, `--dry-run`, `--max-samples` のみ転送） |

### 1.2 本番 bash ラッパ（`scripts/`）

| スクリプト | 固定引数 | 引数 |
|---|---|---|
| `run_production_behavioral.sh` | `--stage behavioral --model-set primary_small` | `$1`=device（既定 `cuda:0`）、以降 `EXTRA_ARGS` |
| `run_production_v1.sh` | `--stage v1 --model-set primary_small --all-layers` | 同上 |
| `run_production_v2.sh` | `--stage v2 --model-set primary_small` | 同上 |
| `run_production_v3.sh` | `--stage v3 --model-set primary_small` | 同上 |
| `run_production_all.sh` | 上記 4 本を順に | 同上 |
| `run_production_scale_ablation.sh` | `--stage v2 --model-set $1` | `$1`=`scale_3b`/`scale_7b`、`$2`=device |
| `run_production_reruns.sh` | — | 浅い確認のみ（内容未精読） |

出典: `scripts/README.md`、`README.md` §7.1。いずれも GPU を使うため、実行には事前承認が必要（`CLAUDE.md`）。

### 1.3 集計・補助 CLI

| スクリプト | 役割 | 主な引数 |
|---|---|---|
| `scripts/build_all_paper_summaries.py` | 4 Stage の 19 列マスター集計 | `--strict`（欠落・スキーマ不整合で失敗） |
| `scripts/generate_paper_results_tables.py` | `iclr2027/tables/` に LaTeX/Markdown | `--out-dir` |
| `scripts/run_scale_validation.py` | Mistral 7B で V2 RQ1–RQ4 | `--models-config`, `--model-set`（既定 `scale_validation`）, `--dry-run`, `--device`, `--max-samples` |
| `scripts/run_candidate_space_sensitivity.py` | 729 VAD vs 81 VA の感度分析 | 未精読 |
| `scripts/package_submission_code.py` | 匿名化 ZIP 生成と自己検証 | 未精読 |
| `demo/app/server.py` | デモサーバ | `--config`, `--device`, `--no-model`, `--preload`, `--enable-experiments`, `--host`（既定 `127.0.0.1`）, `--port`（既定 8765） |

## 2. Python ライブラリ API（`affective_empathy_eval`）

`__init__.py` は 99 シンボルを再エクスポートし `__all__` を定義する（`__init__.py` L188 以降）。本番 Stage スクリプトが実際に使う主要関数を挙げる。

### 2.1 `likelihood`

| 関数 | シグネチャ（要約） | 契約 |
|---|---|---|
| `build_va_candidates()` / `build_vad_candidates()` | `-> list[dict]` | 81 / 729 候補。各要素に `json_str`, `valence`, `arousal`（, `dominance`） |
| `compute_sequence_likelihoods_for_candidates(model, tokenizer, prompt, candidates=None, device="cuda", batch_size=81, normalize_length=True, temperature=1.0, delimiter="", generation_patch=None)` | `-> (log_likelihoods, probs)` | `normalize_length` が True 以外または `temperature != 1.0` で `ValueError`。strict prefix 不成立で `ValueError`。`generation_patch` は `adapter`, `layer_idx`, `token_index`, `direction` か `patch_tensor` を要し、無ければ `KeyError` |
| `evaluate_expected_va_from_prompt(...)` | `-> (E[V], E[A], probs)` | 81 VA |
| `evaluate_expected_vad_from_prompt(...)` | `-> (E[V], E[A], E[D], probs)` | 729 VAD |
| `canonicalize_prompt_candidate_boundary(prompt, candidate)` | `-> (prompt', candidate')` | 連結文字列は不変 |
| `prepare_joint_sequence_with_boundary(prompt, candidate, tokenizer, delimiter="", require_strict_prefix=True)` | `-> (full_ids, cand_start)` | |
| `resolve_joint_stage_index(cand_start, stage_name, stage_offsets, seq_len)` | `-> int` | `response_start` は `cand_start-1`。未知段階は `KeyError`、範囲外は `ValueError`（丸めない） |
| `validate_sequence_likelihood_protocol(cfg=None, normalize_length=True, temperature=1.0)` | `-> None` | YAML の `sequence_likelihood` も検証 |
| `compute_emd_va`, `compute_distribution_metrics`, `compute_emd_recovery_ratio` | | V2 RQ4 の分布回復 |

### 2.2 `models`

| シンボル | 契約 |
|---|---|
| `load_model_set(config_path=None, model_set="primary_small")` | `configs/models.yaml` を読み `Dict[str, ModelFamilyConfig]`。未知 model_set は `KeyError`、ファイル無しは `FileNotFoundError` |
| `resolve_models_from_args(args, config_path=None)` | CLI 引数から family 辞書。override は `--family` 必須 |
| `resolve_single_model_from_args(args)` / `resolve_instruct_target_from_args(args, fallback_family=None)` | 単一モデル解決。既定モデルへのフォールバックなし |
| `resolve_architecture_dims(model_id, revision=None)` | `(num_layers, hidden_dim)`。AutoConfig → `KNOWN_MODEL_DIMS` → 部分一致 → `ValueError` |
| `get_registry(config_path=None, model_set="primary_small")` | プロセス内シングルトン |
| `get_model_adapter(model, adapter_name=None)` | `LlamaFamilyAdapter` / `GemmaAdapter` / `Olmo2Adapter`。該当なしは `NotImplementedError` |
| `ActivationHookManager(adapter)` | context manager。`register_capture_hook`, `register_patch_hook`, `register_direction_intervention_hook`, `register_direction_injection_hook`, `register_centered_projection_removal_hook`, `register_subspace_removal_hook` |
| `HookPoint` | `PRE_ATTN_RESID`, `POST_ATTN_RESID`, `POST_MLP_RESID`, `ATTN_OUT`, `MLP_OUT` |

### 2.3 `io` / `manifests`

| 関数 | 契約 |
|---|---|
| `save_experiment_result(output_path, payload, stage, experiment_id, status="success", success=True, metadata=None)` | 既存を archive へコピー後、一時ファイル→`os.replace`。封筒キー: `execution_status`, `execution_success`, `stage`, `experiment_id`, `completed_at`, `metadata`, `results`（`metadata` のキーはトップレベルにも展開） |
| `is_experiment_completed(output_path, manifest_path=None, force=False, expected_model_name=None, expected_config_hash=None)` | スキップ可否。読み込み失敗は警告して `False` |
| `resolve_output_dirs(config=None, model_set="primary_small", stage="v2", is_dry_run=False)` | `(raw_dir, derived_dir)` を作成して返す |
| `resolve_log_dir(model_set, stage, is_dry_run)` | ログディレクトリを作成して返す |
| `create_run_manifest(...)`, `is_manifest_matching(...)`, `compute_file_hash`, `compute_string_or_dict_hash`, `compute_prompt_hash`（16 桁） | manifest 作成・照合 |

### 2.4 その他の主要関数

- `prompts`: `TaskType`, `build_prompt`, `build_{reader,self}_prompt_{va,vad}`, `encode_prompt_canonical`, `find_semantic_anchors`, `get_generation_stage_tokens`, `compute_prompt_hash`（64 桁。`manifests` 版と別物）
- `data`: `load_v3_matched_pair_table`, `resolve_matched_neutral_text`, `stratified_causal_subset`, `v3_stimulus_covariate`, `describe_loaded_frame`, `dry_run_va_label_vector`
- `interventions`: `extract_conditional_directions`, `compute_orthonormal_subspace`, `generate_control_directions`, `estimate_interventional_slope`, `compute_causal_leverage`, `apply_centered_projection_removal_{1d,subspace}`
- `statistics`: `fit_sample_level_lmm`, `compute_bootstrap_ci`, `compute_correlation_bootstrap_ci`, `paired_family_comparison`, `apply_fdr_correction`, `apply_benjamini_hochberg`, `cluster_based_permutation_test`, `compute_paired_cohen_dz`, `generate_derangement`, `compute_paired_permutation_p_value`
- `geometry`: プローブ・cross-decoding・Procrustes・RSA・相対深度・peak/center-of-mass・解離指標

## 3. デモ HTTP API（`demo/app/server.py`）

`SimpleHTTPRequestHandler` を拡張。静的ファイルは `demo/web/` を配信、JSON 応答は `Cache-Control: no-store`。**認証・レート制限は無い**。既定バインドは `127.0.0.1`。

| メソッド | パス | 用途（浅い確認） |
|---|---|---|
| GET | `/api/status` | モード（live/cache）、エンジン状態、モデル一覧、ステアリング情報、設定値 |
| GET | `/api/replay` | 保存済み論文データ（`demo/data/replay.json`） |
| GET | `/api/steering_meta` | ステアリング方向のメタ情報 |
| GET | `/api/gallery` | 事前計算の例 |
| GET | `/api/experiments` | フル実験の一覧・状態 |
| GET | `/api/experiments/result` | フル実験の結果 |
| POST | `/api/measure` | 入力文の VA 確率分布測定 |
| POST | `/api/steer` | 方向注入（ステアリング） |
| POST | `/api/sweep` | α スイープ |
| POST | `/api/experiments/run` | フル実験の起動（`--enable-experiments` 時のみ。GPU 使用） |
| POST | `/api/experiments/cancel` | フル実験の中止 |

エラー: 入力不正（`RequestError`, `ExperimentError`, `JSONDecodeError`）は 400、それ以外は 500 とスタックトレースのログ（L165–171）。

## 4. ファイル契約

- **実験結果 JSON 封筒**: 2.3 の `save_experiment_result` を参照
- **V3 ゲート**: `v3/results/derived/v3_gate_decision.json`（`--dry-run` は `derived/dry_run/`）。キー `decision` は `GO` / `GO (Valence-only)` / `GO (Arousal-only)` / `NO_GO`。`run.py` は大文字化後の完全一致 `GO` のみ続行（`v3/primary/run_rq1_state_induction.py` L837–847、`run.py` L175–182）
- **論文 19 列スキーマ**: `PAPER_SUMMARY_COLUMNS` = `stage, rq, family, alignment, task, axis, condition, metric, estimate, value_text, ci_low, ci_high, p, q, n, is_primary, analysis_role, source_artifact, source_key`。許容値は `VALID_STAGES`, `VALID_ALIGNMENTS`, `VALID_ANALYSIS_ROLES`、一意キーは `UNIQUE_KEY_COLUMNS`（`paper_summary/schema.py`）
