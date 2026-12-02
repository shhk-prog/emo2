# Component Inventory — emo2

調査項目「2. 各モジュールの役割と依存関係」と「3. 実装済み機能と未実装機能」に対応する。外部依存の一覧は `dependencies.md` を正本とし、ここでは各コンポーネントの責務・内部依存・利用者・テスト有無を記録する。

凡例: **本番利用** = Stage の primary スクリプト・`scripts/`・`demo/` のいずれかから import される。**テスト** = `tests/`（既定スイート）から直接参照される。

## 共有ライブラリ（`src/affective_empathy_eval/`）

### affective_empathy_eval.run
- **責務**: 統合 CLI。Stage ごとに primary スクリプトをサブプロセス起動、`src/` を `PYTHONPATH` に注入、V3 ゲートで後続を制御、実行ログ作成
- **内部依存**: `models.registry`（`add_model_selection_args`, `resolve_models_from_args`）、`io.resolve_log_dir`、`data.describe_loaded_frame`
- **本番利用**: 入口（`scripts/run_production_*.sh` から）／**テスト**: あり（`test_execution_skip_caching`, `test_model_registry_and_adapters`, `test_production_entrypoints`, `test_v3_prerun_fixes`）

### affective_empathy_eval.likelihood
- **責務**: 81 VA / 729 VAD 候補生成、joint tokenization と境界正規化、token-mean 対数尤度と Softmax、期待値、EMD・分布指標、V3 段階位置の解決、測定プロトコル検証
- **内部依存**: `models.hooks`（関数内 import、`generation_patch` 時）
- **本番利用**: 12 ファイル／**テスト**: あり（`test_likelihood` 22 件を含む 6 ファイル）

### affective_empathy_eval.models.registry
- **責務**: `configs/models.yaml` からのモデル集合ロード、CLI 引数からの family/モデル解決、層数・隠れ次元の解決（AutoConfig → `KNOWN_MODEL_DIMS`）、レジストリのシングルトン
- **内部依存**: なし（`yaml`, 任意で `transformers.AutoConfig`）
- **本番利用**: 20 ファイル（最多）／**テスト**: あり（`test_model_registry_and_adapters`）

### affective_empathy_eval.models.adapters
- **責務**: Qwen/Llama/Mistral（`LlamaFamilyAdapter`）、Gemma、OLMo 2 の層・attn・mlp・norm・lm_head の取得差を吸収
- **内部依存**: なし（`torch`）
- **本番利用**: 8 ファイル／**テスト**: あり（`test_model_registry_and_adapters`, `test_models_hooks`, `test_v3_interventions_sanity`）

### affective_empathy_eval.models.hooks
- **責務**: forward hook による活性化の記録・置換・方向注入・中心化射影除去・部分空間除去。context manager で解除
- **内部依存**: `models.adapters`
- **本番利用**: 8 ファイル／**テスト**: あり（`test_models_hooks`, `test_v3_interventions_sanity`, `test_refinement_suite`）

### affective_empathy_eval.io
- **責務**: 結果 JSON の原子的保存と封筒付与、archive 退避、再開判定、`latest.json` 記録、出力・ログディレクトリ解決
- **内部依存**: `manifests.is_manifest_matching`（関数内 import）
- **本番利用**: 14 ファイル／**テスト**: あり（`test_io_modular`, `test_execution_skip_caching`）

### affective_empathy_eval.manifests
- **責務**: 抽出 manifest・run manifest の作成と照合、ファイル/辞書/プロンプトのハッシュ、`run_id` 生成、既定バージョン定数（`DEFAULT_CODE_VERSION = "2.3.0"`）
- **内部依存**: `io.json_serializable_default`
- **本番利用**: 14 ファイル／**テスト**: あり（`test_pre_production_fixes`, `test_refinement_suite`）

### affective_empathy_eval.prompts
- **責務**: Reader/Self/Topic 指示文、plain/chat のプロンプト構築、正準エンコード、意味アンカー探索、生成段階 token の算出
- **内部依存**: なし
- **本番利用**: 9 ファイル／**テスト**: あり（4 ファイル）

### affective_empathy_eval.data
- **責務**: EmoBank/AIPsy 読み込み・スケーリング・層化、V3 matched-pair 表の構築、dry-run 用ラベル、件数ログ
- **内部依存**: なし（`datasets` を利用）
- **本番利用**: 9 ファイル／**テスト**: あり（`test_likelihood`, `test_model_registry_and_adapters`, `test_v3_prerun_fixes`）

### affective_empathy_eval.interventions
- **責務**: 条件付き方向抽出、直交部分空間、ランダム・直交統制方向、介入スロープ γ、causal leverage、中心化射影除去（V2/V3 用）
- **内部依存**: なし
- **本番利用**: V2 RQ3、V3 RQ1/RQ2/RQ3/Confirmatory、`demo/scripts/build_steering_cache.py`／**テスト**: あり（`test_interventions`, `test_rq3_net_causal_effect`, `test_pre_production_fixes`）

### affective_empathy_eval.intervention
- **責務**: `PatchPair`, `ActivationPatcher`, `RepresentationAblator`, `SteeringController`, `PyTorchActivationPatcher`（V1 Phase C/E6 用の旧系統 API）
- **内部依存**: なし
- **本番利用**: `v1/primary/run_phase_c.py`, `v1/primary/phase_c/run_e6_specialization.py`（`PyTorchActivationPatcher` のみ）／**テスト**: `tests/` からは無し（`v1/tests/test_intervention.py` のみ、既定では未収集）

### affective_empathy_eval.geometry
- **責務**: held-out プローブ・cross-decoding・Procrustes、RSA、相対深度、block hidden state 取得、peak/重心、解離指標（decodability と net causal）
- **内部依存**: なし
- **本番利用**: 9 ファイル／**テスト**: あり（5 ファイル）

### affective_empathy_eval.statistics
- **責務**: LMM、ブートストラップ CI（単変量・相関・二変量）、family 対比較、FDR、クラスタ置換検定、Cohen's d_z、derangement、置換 p 値
- **内部依存**: なし（`statsmodels`, `scipy`）
- **本番利用**: 11 ファイル／**テスト**: あり（7 ファイル）

### affective_empathy_eval.affect_directions
- **責務**: AIPsy 感情ごとの期待符号表とそのバージョン・ハッシュ
- **内部依存**: なし
- **本番利用**: 3 ファイル（`behavioral/primary/run_behavioral_aipsy.py`, `behavioral/analysis/summarize_behavioral_aipsy.py`, `v1/primary/run_phase_c.py`）／**テスト**: 直接参照なし

### affective_empathy_eval.paper_summary
- **責務**: `schema.py` は 19 列スキーマ・許容値・Primary/Secondary フィルタ・検証。`common.py` は `PaperSummaryManifest`, `QCSummaryBuilder`, 安全な CSV/JSON 保存、ゲート継続判定、スキーマ整形
- **内部依存**: `common` → `schema`
- **本番利用**: Stage 別 `build_paper_summary.py`、`scripts/build_all_paper_summaries.py`／**テスト**: あり（`test_paper_summary_invariants`）

### affective_empathy_eval.optimal_transport
- **責務**: 81 VA 格子上のマンハッタン費用による 2D OT、周辺 Wasserstein、OT 回復率
- **内部依存**: なし（`ot`）
- **本番利用**: なし（V2 RQ4 は `likelihood.compute_emd_va` を使う。推測: 旧実装）／**テスト**: あり（`test_v3_causal_extensions`）

### affective_empathy_eval.probing
- **責務**: `LayerProber`, `FixedSplitProber`, RSA、シャッフル・長さ統制プロービング
- **内部依存**: `metrics`, `splits`
- **本番利用**: なし（`v1/scripts/legacy/` のみ）／**テスト**: `v1/tests/test_probing.py` のみ

### affective_empathy_eval.metrics
- **責務**: 反応ベクトル、アンカー方向整合、距離、刺激ゲイン、RSA 類似度、ユークリッド回復
- **内部依存**: なし
- **本番利用**: なし／**テスト**: `v1/tests/test_metrics.py` のみ

### affective_empathy_eval.splits
- **責務**: dev/test 分割、GroupKFold 分割
- **内部依存**: なし
- **本番利用**: なし（`probing` 経由のみ）／**テスト**: 無し

### affective_empathy_eval.extraction
- **責務**: `MockRepresentationExtractor`, `PyTorchRepresentationExtractor`, `extract_activations_batch`
- **内部依存**: `manifests`
- **本番利用**: なし／**テスト**: 無し

### affective_empathy_eval.evaluation
- **責務**: `InterventionEvaluator`
- **内部依存**: なし
- **本番利用**: なし／**テスト**: 無し

### affective_empathy_eval.diagnostics
- **責務**: `MultivariateActivationDiagnostics`（Ledoit-Wolf, PCA）
- **内部依存**: なし
- **本番利用**: なし／**テスト**: 無し

### affective_empathy_eval.controls
- **責務**: 感情語辞書判定、統制サブセット、シャッフル・スクランブル・中立統制文、経験的 p 値
- **内部依存**: なし
- **本番利用**: なし／**テスト**: 無し

### affective_empathy_eval.schemas
- **責務**: `AffectiveState`（pydantic）と自由生成応答のパース
- **内部依存**: なし
- **本番利用**: なし（尤度方式の採用で不要化。推測）／**テスト**: `v1/tests/test_schemas.py` のみ

## 設定・テスト

### configs
- **責務**: `models.yaml`（4 model set、`primary_small`・`scale_validation` は pinned revision 付き）、`v1/v2/v3_experiments.yaml`（seed 42、`sequence_likelihood`、ゲート基準、出力先）、`scale_validation.yaml`
- **利用者**: `models.registry`、各 primary スクリプトの `--config` 既定値。`scale_validation.yaml` はどのスクリプトからも読まれない

### tests
- **責務**: 既定 pytest スイート（25 テストファイル + ハーネス 1）。詳細は `code-quality-assessment.md`

## Stage・周辺コンポーネント（浅い確認）

### behavioral
- `primary/run_behavioral_emobank.py`（729 VAD、EmoBank 3-way）、`primary/run_behavioral_aipsy.py`（AIPsy 4-split）、`analysis/summarize_behavioral_{emobank,aipsy}.py`、`analysis/build_paper_summary.py`

### v1
- `primary/run_phase_a.py`（decodability・幾何 E1/E2）、`run_phase_b.py`（意味統制 Reader/Self）、`run_phase_c.py`（因果マップ・交換可能性 E3/E4）、`phase_c/run_e6_specialization.py`（課題特異化・LMM）、`phase_c/summarize_phase_c.py`、`prepare_v1_phase_b_controls.py`、`scripts/build_paper_summary.py`。`phase_c/run_e3_causal_map.py`・`run_e4_interchangeability.py` は各 25 行のラッパ

### v2
- `primary/run_rq1_rq2_cross_decoding.py`, `run_rq3_causal_map.py`, `run_rq4_recovery_patching.py`, `run_confirmatory_analysis.py`、`scripts/build_paper_summary.py`

### v3
- `primary/run_rq1_state_induction.py`（状態誘導・Go/No-Go ゲート）、`run_rq2_spatiotemporal_maps.py`、`run_rq3_path_mediation.py`、`run_confirmatory_replication.py`、`scripts/build_paper_summary.py`

### scripts
- 本番 bash 7 本、論文集計（`build_all_paper_summaries.py`, `generate_paper_results_tables.py`, `summarize_*.py` 5 本）、保守系（archive/clean/restore/reaggregate/repair 系 11 本）、`run_candidate_space_sensitivity.py`, `run_scale_validation.py`, `package_submission_code.py`

### demo
- `app/server.py`（HTTP）, `app/service.py`, `app/engine.py`（単一ワーカー）, `app/experiments.py`（フル実験を `demo/cache/experiments/` に隔離実行）, `app/protocols.py`, `scripts/build_*_cache.py`, `web/`

## 実装状況（実装済み / 未実装・未完了）

コード・成果物・README の照合に基づく。「推測」と書いたもの以外はファイルで確認した。

### 実装済み

| 機能 | 根拠 |
|---|---|
| 候補尤度測定（81 VA / 729 VAD）と固定プロトコル検証 | `likelihood.py`、`tests/test_likelihood.py` 22 件 |
| BPE 境界正規化（2026-09-21 決定） | `canonicalize_prompt_candidate_boundary`、`docs/decision_log.md` |
| 4 アーキテクチャ系統のアダプタと 5 種のフック点・6 種のフック | `models/adapters.py`, `models/hooks.py` |
| 統合 CLI・本番 bash・V3 ゲートによる停止（終了コード 2） | `run.py` L162–227、`scripts/run_production_*.sh` |
| Behavioral / V1 / V2 / V3 の全 primary スクリプト | 各 `primary/`、`run.py` の dispatch 表 |
| 結果の原子的保存・archive 退避・manifest 照合による再開 | `io.py`, `manifests.py`、`tests/test_io_modular.py`, `test_execution_skip_caching.py` |
| `--dry-run` による重みなし実行と `dry_run/` 隔離 | `io.resolve_output_dirs`、V3 RQ1 L893–895、`tests/test_production_entrypoints.py` |
| 論文 19 列集計・`--strict` 検証・LaTeX 生成 | `paper_summary/`, `scripts/build_all_paper_summaries.py`, `tests/test_paper_summary_invariants.py` |
| 本番実行済みの成果物 | derived: Behavioral 8, V1 478, V2 20, V3 8 ファイル。`results/derived/paper_summary/` に `primary_results.csv` ほか |
| scale ablation（`scale_3b`/`scale_7b`）の V2 出力分離 | `io.resolve_output_dirs`、`results/ablation/`（追跡 84 ファイル） |
| 研究デモ（キャッシュ/ライブ/フル実験の 3 モード） | `demo/`, `tests/test_demo_*.py` 19 件 |
| 匿名化提出パッケージ生成 | `scripts/package_submission_code.py`（未精読） |

### 未実装・未完了・不整合

| 項目 | 状態 | 根拠 |
|---|---|---|
| V3 RQ1 ゲートの合格 | **本番判定は `NO_GO`**（dose-response・specificity・endogenous relevance が V/A とも不合格、topic control のみ合格）。RQ2 以降は `--force-after-no-go` での探索的分析扱い | `v3/results/derived/v3_gate_decision.json`、`docs/decision_log.md` 2026-09-21 |
| V3 の figure CSV | 図ディレクトリは作るが figure CSV を書かない | `README.md` §8 の表（V3 行） |
| `v3/tests` | `test_causal_extensions.py` が存在しない `v3.src` を import し収集エラー。実質的に V3 専用テストは `tests/` 側のみ | `v3/tests/test_causal_extensions.py` L18、実行結果 |
| `v1/tests` | 15 件通過するが既定 testpaths 外で、本番未使用モジュール（`probing`, `metrics`, `schemas`）を主に検査 | `pyproject.toml` `testpaths`、実行結果 |
| `scale_3b` / `scale_7b` の revision 固定 | `base_revision` / `instruct_revision` 無し（manifest には `"main"` と記録される） | `configs/models.yaml`、`README.md` §3 |
| `configs/scale_validation.yaml` | どのコードからも読まれず、記載データパス `data/processed/stimuli_matched_clean.csv` も存在しない | grep 結果、`ls data` |
| `--stage scale_validation` の機能範囲 | `--model-set`・`--force`・`--family` を転送せず confirmatory も無し（README 記載どおりの仕様だが、`--stage v2 --model-set scale_validation` と機能差がある） | `run.py` L357–364 |
| 実行時間の計測 | 「Wall-clock estimates are unmeasured」とログに出すのみ | `run.py` L388、`README.md` §7 |
| CI・カバレッジ計測 | 未整備 | `code-quality-assessment.md` |
| 9 個のライブラリモジュール | 本番経路から未使用（実装はあるが統合されていない） | 本ファイルの各節 |
