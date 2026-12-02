# Code Structure — emo2

## トップレベル構成

git 追跡ファイル数は 4,052（うち `archive/` 2,705）。以下は人が書いたコード・設定・文書の配置である（`.venv/`, キャッシュ, AI-DLC 導入物は除外）。

```text
emo2/
├── README.md, AGENTS.md, CLAUDE.md, environment_setup_guide.md
├── pyproject.toml, uv.lock, requirements.txt, .python-version, setup_env.sh
├── src/affective_empathy_eval/     共有ライブラリ（27 モジュール, 計 6,726 行）
│   ├── run.py                      統合 CLI
│   ├── likelihood.py               候補尤度・期待値・EMD
│   ├── io.py, manifests.py         保存・再開判定・manifest
│   ├── prompts.py, data.py         プロンプト構築・データ読み込み
│   ├── interventions.py            方向抽出・部分空間・スロープ（V2/V3）
│   ├── intervention.py             PyTorchActivationPatcher ほか（V1 Phase C/E6）
│   ├── geometry.py, statistics.py  幾何指標・統計検定
│   ├── affect_directions.py        AIPsy 方向符号表
│   ├── models/                     registry / adapters / hooks
│   ├── paper_summary/              19 列スキーマ・manifest・QC
│   └── controls, diagnostics, evaluation, extraction, metrics,
│       optimal_transport, probing, schemas, splits   本番経路では未使用
├── tests/                          既定 pytest（26 ファイル）
├── configs/                        models.yaml と Stage 別 YAML（5 ファイル）
├── behavioral/  primary/ analysis/ results/
├── v1/          primary/ (+phase_c/) scripts/ data/ configs/ prompts/ tests/ docs/ legacy 群
├── v2/          primary/ scripts/ data/ docs/ legacy/ src_legacy/
├── v3/          primary/ scripts/ data/ docs/ src_legacy/ tests/
├── scripts/                        本番 bash・論文集計・LaTeX・保守スクリプト（29 ファイル）
├── demo/        app/ web/ scripts/ configs/ cache/ data/
├── tools/reporting/                小規模な集計補助（3 ファイル）
├── docs/                           作業記録 87 ディレクトリ + decision_log.md
├── iclr2027/                       論文 LaTeX と tables/
├── results/                        横断成果物（paper_summary, ablation, logs, submission）
├── scratch/, archive/              一時スクリプト・旧結果（主結果の再現には使わない）
```

## ファイル分類（`src/` と `tests/` は全件、Stage は primary のみ）

| 分類 | ファイル |
|---|---|
| Controller/Handler（CLI 入口） | `src/affective_empathy_eval/run.py`, `scripts/run_scale_validation.py`, `scripts/run_production_*.sh`, `demo/app/server.py` |
| Service/UseCase（実験本体） | `behavioral/primary/run_behavioral_{emobank,aipsy}.py`, `v1/primary/run_phase_{a,b,c}.py`, `v1/primary/phase_c/*.py`, `v2/primary/run_rq{1_rq2_cross_decoding,3_causal_map,4_recovery_patching}.py`, `v2/primary/run_confirmatory_analysis.py`, `v3/primary/run_rq{1_state_induction,2_spatiotemporal_maps,3_path_mediation}.py`, `v3/primary/run_confirmatory_replication.py` |
| Service（ドメイン計算ライブラリ） | `likelihood.py`, `interventions.py`, `intervention.py`, `geometry.py`, `statistics.py`, `models/hooks.py` |
| Model/Entity・Schema | `paper_summary/schema.py`（`PaperSummaryRecord`, 19 列）, `manifests.py`（`ExtractionManifest`, `RunManifest`）, `models/registry.py`（`ModelSpec`, `ModelFamilyConfig`）, `schemas.py`（`AffectiveState`） |
| Repository/DAO（ファイル I/O） | `io.py`, `data.py`, `paper_summary/common.py` |
| Adapter | `models/adapters.py`（`LlamaFamilyAdapter`, `GemmaAdapter`, `Olmo2Adapter`） |
| Utility/Helper | `prompts.py`, `affect_directions.py`, `splits.py`, `controls.py`, `metrics.py`, `optimal_transport.py`, `diagnostics.py` |
| Configuration | `configs/*.yaml`, `pyproject.toml`, `v1/configs/*.yaml`, `demo/configs/demo.yaml` |
| Test | `tests/test_*.py`（25）, `tests/run_all_v3_dryruns.py`（ハーネス、収集対象外）, `v1/tests/*.py`（5）, `v3/tests/test_causal_extensions.py`（1） |
| 集計（Presentation） | `behavioral/analysis/*.py`, `v{1,2,3}/scripts/build_paper_summary.py`, `scripts/build_all_paper_summaries.py`, `scripts/generate_paper_results_tables.py`, `scripts/summarize_*.py` |
| Static/Asset | `demo/web/`（`index.html`, `style.css`, `js/{app,charts,guardrails,related}.js`）, `iclr2027/` |

## 規模（行数）

| 領域 | 主なファイルと行数 |
|---|---|
| `src/` | `likelihood.py` 680, `models/registry.py` 497, `run.py` 411, `statistics.py` 426, `models/hooks.py` 379, `geometry.py` 378, `extraction.py` 374, `manifests.py` 366, `data.py` 355 |
| Behavioral | `run_behavioral_emobank.py` 666, `run_behavioral_aipsy.py` 562, `analysis/build_paper_summary.py` 820 |
| V1 | `run_phase_c.py` 1,837, `run_phase_a.py` 1,339, `run_phase_b.py` 778, `phase_c/run_e6_specialization.py` 915 |
| V2 | `run_rq3_causal_map.py` 1,222, `run_rq4_recovery_patching.py` 1,019, `run_confirmatory_analysis.py` 823, `run_rq1_rq2_cross_decoding.py` 783 |
| V3 | `run_confirmatory_replication.py` 1,587, `run_rq1_state_induction.py` 1,075, `run_rq3_path_mediation.py` 1,033, `run_rq2_spatiotemporal_maps.py` 822 |
| `scripts/` | `summarize_v2_reorganization.py` 765, `summarize_v1_internal_sharing.py` 561 ほか |
| `demo/` | `web/js/app.js` 1,590, `app/experiments.py` 681, `app/engine.py` 391 |

## コードパターン

- **primary スクリプトの定型**: `argparse` → YAML 読み込み → registry でモデル解決 → 出力先決定 → `is_experiment_completed` で再開判定 → `--dry-run` なら `simulate_mock_*` 等で重みを載せない経路 → 計算 → `save_experiment_result` → `create_run_manifest`（`v3/primary/run_rq1_state_induction.py` L884–1070 で確認。他スクリプトも同じ import 構成）
- **transformers の任意 import**: `try: from transformers import ... except ImportError: AutoModelForCausalLM = None` で `--dry-run` を transformers 無しで起動可能にする（同 L17–21）
- **ライブラリ内の遅延 import**: `likelihood.py` L522 で `models.hooks` を、`io.py` L113 で `manifests` を関数内 import（循環回避。推測）
- **関数内での manifest 関数の再 import**: Stage スクリプトの関数内でトップと同じ関数を再 import しており、ruff `F811` が 9 件
- **コンテキストマネージャによるフック解除**: `ActivationHookManager.__exit__` で全 hook を remove（`models/hooks.py` L29–39）
- **コメント・docstring は日本語**、識別子は英語 snake_case。`N806`（関数内の大文字変数、例 `X_train`）が多い

## legacy・旧実装の配置

| 場所 | 内容 | 状態 |
|---|---|---|
| `v1/scripts/legacy/`（59 ファイル） | 旧 V1 実験スクリプト | 本番経路外 |
| `v2/scripts/`（`build_paper_summary.py` 以外の 27 ファイル）, `v2/scripts/legacy/`（21）, `v2/legacy/`, `v2/src_legacy/` | 旧 V2 実験・プロット | 本番経路外（推測: README は `v2/primary` と `build_paper_summary.py` のみを入口とする） |
| `v3/scripts/legacy/`（27）, `v3/src_legacy/`（4） | 旧 V3 実装 | 本番経路外。`v3/tests` がまだ旧 `v3.src` を参照 |
| `v1/logs_old/` | 旧実行ログ（追跡） | 参照のみ |
| `scratch/`（6）, `archive/` | 一時スクリプト・旧結果 | `pyproject` の `norecursedirs` で除外 |
