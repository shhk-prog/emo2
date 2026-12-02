# Developer Code Scan — emo2

- 実施日: 2026-11-12
- 対象コミット: `bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4`（作業ツリーは AI-DLC 導入分以外は未変更）
- スキャン幅: フルスキャン（初回、NO_STORE）、深さ Standard。README.md / src/ / tests/ / docs/ / pyproject.toml を重点、Stage ディレクトリ・configs/・scripts/・demo/ はアーキテクチャ把握のため浅く確認。
- 制約の遵守: 既存ファイルは一切変更していない。GPU スクリプト・モデル推論・本番ラッパは実行していない。テストは `-p no:cacheprovider` で実行し、実行後に作業ツリーへの新規書き込みが無いことを `git status` と `find -mmin` で確認した。

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `README.md`（全 446 行）
  - `pyproject.toml`
  - `src/`（`affective_empathy_eval` 全 27 モジュールの import・公開シンボルを抽出。`run.py`, `io.py`, `models/registry.py` は全文、`likelihood.py` は L280–680、`models/hooks.py`・`models/adapters.py` は主要部、`statistics.py`・`prompts.py`・`manifests.py` は重複箇所を精読）
  - `tests/`（全 26 ファイルの参照先モジュールを静的に対応付け、既定スイートを実行）
  - `configs/`（5 YAML 全文）
  - `docs/decision_log.md`
  - `scripts/run_scale_validation.py`
- **Skimmed only**:
  - `docs/`（87 ディレクトリの構成と task/implementation_plan/walkthrough 三点セットの充足のみ確認。個別レポート本文は未読）
  - `behavioral/`, `v1/`, `v2/`, `v3/`（`primary/` の行数・import、`v3/primary/run_rq1_state_induction.py` の `main` と `evaluate_go_no_go_gate`、`v1/tests`・`v3/tests` を実行確認。`legacy/`・`src_legacy/`・`scripts/legacy/` は一覧のみ）
  - `scripts/`（`README.md` と各ファイル行数、`package_submission_code.py` 冒頭）
  - `demo/`（`README.md` 冒頭、`app/server.py` のルーティングと引数、`app/engine.py` の import）
  - `AGENTS.md`, `.agents/rules/implementation_guidelines.md`（見出しのみ）
  - `tools/reporting/`, `iclr2027/`, `results/`（一覧と件数のみ。`v3/results/derived/v3_gate_decision.json` は読み取りのみ）
  - `scratch/`, `archive/`（一覧のみ、規約により主結果再現に使わない領域）
- **Left out**:
  - `.venv/`（依存フォルダ）
  - `.pytest_cache/`, `.ruff_cache/`, `__pycache__/`（ツールキャッシュ）
  - `.git/`
  - `.claude/`, `aidlc/`, `aidlc.settings.json`, `.gitignore` の AI-DLC ブロック（AI-DLC 自身のインストール）
  - macOS 生成物 `._*`, `.DS_Store`

### Packages Found
- `affective_empathy_eval` — Python ライブラリ（hatchling wheel、`src/` レイアウト）— Python 3.12 — 尤度測定・活性化フック・介入・統計・I/O・論文集計スキーマの共有基盤
- `behavioral/`, `v1/`, `v2/`, `v3/` — パッケージ化されていない実験スクリプト群（`primary/*.py` をサブプロセスで実行）— Python — 4 Stage の実験本体と論文集計
- `scripts/` — 本番 bash ラッパ・集計・LaTeX 生成スクリプト — bash/Python
- `demo/` — stdlib `http.server` + vanilla JS の研究デモ — Python/JavaScript
- `tools/reporting/` — 小規模な集計補助スクリプト（3 ファイル）— Python

### Build System
- **Type**: hatchling（PEP 517）+ uv（`uv.lock`）。`setup_env.sh` は uv 不在時に `python3 -m venv` へフォールバック
- **Config Files**: `pyproject.toml`, `uv.lock`, `requirements.txt`（派生ファイルと明記）, `.python-version`, `setup_env.sh`, `environment_setup_guide.md`
- **Build Dependencies**: Stage スクリプト → `affective_empathy_eval`（`run.py` が `PYTHONPATH` に `src/` を注入）。`affective_empathy_eval.models.registry` → `configs/models.yaml`。CLI と各スクリプトは相対パス（`configs/...`, `v1/data/processed/...`）を既定値に持つため、リポジトリルートを CWD とする前提

### APIs Discovered
- CLI — `src/affective_empathy_eval/run.py` — `--stage {behavioral,v1,v2,v3,scale_validation,all}` ほか 10 フラグ
- CLI — `scripts/run_production_*.sh`（7 本）, `scripts/build_all_paper_summaries.py`, `scripts/generate_paper_results_tables.py`, `scripts/run_scale_validation.py`, `scripts/package_submission_code.py`
- CLI — Stage primary スクリプト 19 本（`behavioral/primary` 2, `v1/primary` 4 + `phase_c` 5, `v2/primary` 4, `v3/primary` 4）
- HTTP — `demo/app/server.py` — GET 6（`/api/status`, `/api/replay`, `/api/steering_meta`, `/api/gallery`, `/api/experiments`, `/api/experiments/result`）、POST 5（`/api/measure`, `/api/steer`, `/api/sweep`, `/api/experiments/run`, `/api/experiments/cancel`）、既定 `127.0.0.1:8765`、認証なし
- Python ライブラリ API — `affective_empathy_eval` 公開関数・クラス（`__init__.py` で約 100 シンボルを再エクスポート）

### Frameworks & Libraries
- torch — 2.14.0（uv.lock; venv は `+cu130`）— モデル推論・フック
- transformers — 5.17.0 — HF モデル/トークナイザー読み込み
- numpy — 2.5.3（推移的依存、pyproject 未宣言）— 数値計算
- pandas — 3.0.6（uv.lock）/ 3.0.5（venv）— 表データ
- scipy — 1.18.1 — 統計・距離
- scikit-learn — 1.9.1 — Ridge プローブ・CV
- statsmodels — 0.15.0 — LMM・FDR
- POT — 0.9.7.post1 — 2D OT（`ot`）
- pydantic — 2.13.5 — 自由生成応答のパース（`schemas.py`、本番未使用）
- pyyaml — 6.0.3 — 設定読み込み
- accelerate — 1.15.0 — `device_map="auto"`（Behavioral AIPsy）
- pytest — 9.1.1 / ruff — 0.16.8 — 開発用

### Test Coverage
- **Test Directories**: `tests/`（既定 testpaths、26 ファイル）, `v1/tests/`（5 ファイル、既定では収集されない）, `v3/tests/`（1 ファイル、収集エラー）
- **Test Frameworks**: pytest（`slow` マーカー、`addopts = "-m 'not slow'"`）
- **Coverage Config**: 無し。pytest-cov は `.venv` に未導入のため **カバレッジは計測不可（pytest-cov 未導入）**
- **実行結果（2026-11-12）**:
  - `.venv/bin/python -m pytest -q -p no:cacheprovider` → **175 passed, 2 deselected（slow）, 5 warnings, 43.78s**（wall 46.1s）。警告は statsmodels の `SingularMatrixWarning` / `ConvergenceWarning`（`tests/test_confirmatory_pipeline.py::test_v2_confirmatory_analysis_dry_run`）
  - `.venv/bin/python -m pytest v1/tests -q` → **15 passed, 2.13s**
  - `v3/tests/test_causal_extensions.py` → **収集エラー 1 件**（`ModuleNotFoundError: No module named 'v3.src'`。`v3/src/` は `v3/src_legacy/` に改名済み）
  - slow 2 件（`tests/test_likelihood.py:613` 実トークナイザー取得、`tests/test_production_entrypoints.py:100` 全 dispatch の argparse 互換）は未実行（ネットワーク・実行時間のため、指示範囲外）

### Code Quality Indicators
- **Linting**: Ruff（`pyproject.toml` `[tool.ruff]`、line-length 100、select `E,F,I,UP,N`）。`exclude` 未設定のためリポジトリ全体（archive/legacy 含む 1008 ファイル）が対象
  - `ruff check .` → **4,967 件**（E501 2,776 / N806 556 / I001 280 / F401 245 / UP006 230 / E741 196 / ... / F821 8 は全て archive・legacy 内）。自動修正可能 1,074 件
  - ディレクトリ別: `src` 479、`tests` 205、`behavioral` 96、`v1/primary` 382、`v2/primary` 479、`v3/primary` 514、`scripts` 401、`demo` 0
  - `ruff format --check .` → **222 ファイル要整形 / 786 ファイル整形済み**（`src` 21/27、`tests` 21/26 が要整形、`demo` は全て整形済み）
- **CI/CD**: 無し（`.github/`, `.gitlab-ci.yml`, `.pre-commit-config.yaml`, `Makefile`, `tox.ini` いずれも不在）
- **Documentation**: ルート README は詳細（446 行）。各 Stage README、`primary/README.md`、`scripts/README.md`、`AGENTS.md`（558 行）、`docs/` 87 作業記録。コードコメントは日本語中心で docstring 充実

### Technical Debt Signals
- `src/affective_empathy_eval/` の 9 モジュール（`controls`, `diagnostics`, `evaluation`, `extraction`, `metrics`, `optimal_transport`, `probing`, `schemas`, `splits`）は Stage の primary スクリプト・scripts・demo から一切 import されない（`__init__.py` の再エクスポートと `v1/tests`・一部 `tests` のみが参照）
- 同名・類似機能の重複: `intervention.py`（V1 Phase C/E6 が使用）と `interventions.py`（V2/V3 が使用）、`compute_prompt_hash` が `manifests.py`（16 桁）と `prompts.py`（64 桁）で別定義、`apply_fdr_correction` と `apply_benjamini_hochberg`、`metrics.compute_rsa_similarity` と `geometry.compute_rsa_correlation`
- `models/registry.py` の `KNOWN_MODEL_DIMS` にモデル ID 28 件をハードコード（フォールバック用）。部分文字列一致のフォールバックで誤マッチの余地（`resolve_architecture_dims` L96–99, `get_family_by_model_id` L375）
- `resolve_models_from_args` の CLI override は `ModelSpec` を revision なしで作り直す（L491–495）ため pinned revision が外れる
- V3 primary は `resolve_output_dirs` を使わず YAML の `output` を直接読む（`v3/primary/run_rq1_state_induction.py` L891–899）。`get_registry()` を model_set 指定なしで呼ぶ（L927）
- manifest の `model_revision` に revision 不明時 `"main"` を記録（Behavioral/V1/V3 の 20 か所）
- `configs/scale_validation.yaml` はどのスクリプトからも読まれない。記載データパス `data/processed/stimuli_matched_clean.csv` もリポジトリに存在しない
- `requirements.txt` が pyproject と乖離（`statsmodels`, `tqdm` 欠落）。宣言依存のうち `python-dotenv`, `openai`, `requests`, `pyarrow`, `matplotlib`, `seaborn` は本番コードから import されない
- 巨大ファイル: `v1/primary/run_phase_c.py` 1,837 行、`v3/primary/run_confirmatory_replication.py` 1,587 行、`v1/primary/run_phase_a.py` 1,339 行、`v2/primary/run_rq3_causal_map.py` 1,222 行
- `__pycache__/*.pyc` が 32 件 git 管理下（`.gitignore` で除外指定済みだが追跡済み）。`demo/cache/` に `.bak_20261011T160223Z` が追跡されている
- `F811` 再定義（関数内で同じ manifest 関数を再 import）が Stage スクリプト 9 か所
- TODO/FIXME/HACK コメントは本番コードに 0 件

## Handoff Summary
- **Intent-relevant finding**: 実装は 4 Stage（Behavioral→V1→V2→V3）すべてで primary スクリプトと論文集計が揃い、既定テスト 175 件が全て通過する（`tests/`、43.78s）。一方で (1) V3 RQ1 ゲートの本番判定は `NO_GO`（`v3/results/derived/v3_gate_decision.json`、`docs/decision_log.md` 2026-09-21 行）で、RQ2 以降は `--force-after-no-go` による探索的分析扱い、(2) `v3/tests/` は `v3.src` 参照で収集不能、(3) カバレッジ計測と CI が無い、(4) ライブラリの 9 モジュールが本番経路から未使用、が主要な未完了・課題点。
- **Risks / follow-up**: `CLAUDE.md` の「`v3/tests` は現在空」「`demo/` は未追跡」は現状と不一致（`v3/tests/test_causal_extensions.py` と `demo/` は git 管理下）。結果ディレクトリは追記専用のため、改善提案は全て提案に留め、本スキャンでは変更していない。
