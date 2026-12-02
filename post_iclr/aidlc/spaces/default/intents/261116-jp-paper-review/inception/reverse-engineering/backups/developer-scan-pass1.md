# Developer Code Scan（emo2 全体の再スキャン、Minimal）

- 対象リポジトリ: `/mnt/nas/home/hiromi/src/emo2`（git HEAD `bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4`）
- 意図: `261116-jp-paper-review`（日本語版 ICLR 2027 論文の精査・修正）
- 注意: 作業ツリーは HEAD と一致しない。git の変更済みファイル 11 件（`src/affective_empathy_eval/likelihood.py`、`pyproject.toml`、`uv.lock`、`behavioral/primary/run_behavioral_aipsy.py` ほか）と、未追跡の論文・再解析コード（`src/affective_empathy_eval/reanalysis.py`、`scoring_variants.py`、`iclr2027/ICLR_2027/`、`results/rebuttal/`、`scripts/rebuttal/`、`configs/rebuttal_*.yaml`）がある。以下は作業ツリーの内容に基づく。
- 実行していないもの: テスト、ビルド、LaTeX コンパイル、プログラム、GPU。読み取り、一覧、grep のみ。
- 範囲の方針: 幅（breadth）はリポジトリ全体をファイル一覧（`.gitignore` 適用、AI-DLC 導入物を除く）で走査した。深さ（depth）は下の Scan Coverage の範囲に限った。全体を深く読んだわけではないため、知識ベースの Scope of Analysis は `kind: partial` とする。

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**（この走査で内容を読んだもの）:
  - `src/affective_empathy_eval/run.py`（ヘッダ、引数定義、本番実行順とデータ一覧の定数、`main` 以前の関数一覧）
  - `src/affective_empathy_eval/likelihood.py`（ヘッダ、候補生成関数）、同ファイルの公開関数一覧
  - `src/affective_empathy_eval/reanalysis.py`（モジュール docstring、実行記録の方針）
  - `demo/app/server.py`（docstring、HTTP ルートの一覧を grep で確認）
  - `scripts/rebuttal/u0_gates.py`（docstring と例外クラス）
  - `configs/models.yaml`（先頭 50 行、model set と family の構造）
  - `pyproject.toml`、`requirements.txt`、`.gitignore`、`uv.lock`（主要ライブラリの版を grep で確認）、`README.md`、`AGENTS.md`
  - （深くは読んでいない）`iclr2027/ICLR_2027/iclr2027_conference_JP.tex` の入力・図の参照行（`\input`、`\includegraphics` を grep）と赤字行数のみ確認
  - 出力先の所在（`scripts/summarize_*.py`、`scripts/generate_paper_results_tables.py`、`scripts/rebuttal/r8_appendix_supplement_tables.py` の既定 `--out-dir` を grep）
  - リポジトリ全域の grep: TODO / FIXME / HACK、lint 抑制、絶対パス（`/mnt/`、`/home/`）、モデル ID の直書き、認証情報らしき文字列
- **Skimmed only**（名前と配置だけ確認、中身は未読）:
  - `src/affective_empathy_eval/` の残り（`io.py`、`models/registry.py`、`models/hooks.py`、`models/adapters.py`、`interventions.py`、`reanalysis.py` 以外の `scoring_variants.py`、`statistics.py`、`geometry.py` など。関数・クラスの一覧のみ grep）と `paper_summary/`
  - `behavioral/`、`v1/`、`v2/`、`v3/` の primary・scripts・docs。`legacy/`、`src_legacy/` は一覧のみ
  - `scripts/`（`rebuttal/` の約 30 ファイルを含む）、`tests/`（テストモジュール 46 件、関数 `^def test_` の静的カウント）、`v1/tests/`（5 件）、`v3/tests/`（1 件）
  - `demo/`（`web/`、`scripts/`、`configs/`、`cache/`、`data/`）
  - `results/`（`rebuttal/` 配下 10 ディレクトリ、`derived/`、`ablation/`、`submission/`）、`docs/`（約 90 ディレクトリ）、`iclr2027/`（`tables/` の一覧、`ICLR 2027_JP/` は一覧のみ）、`tools/reporting/`（一覧のみ）
  - `archive/`、`scratch/`（ディレクトリの存在のみ確認）
- **Left out**（`code-analysis-guide.md` の What to Skip と `.gitignore`）:
  - `.venv/`、`__pycache__/`、`.pytest_cache/`、`.ruff_cache/`、`.git/`、`.coverage`（生成物）
  - macOS の `._*` と `.DS_Store`
  - `logs/`（未追跡の実行ログ。コードではないため開いていない）
  - `results/raw/`、`results/cache/`、`results/logs/`（`.gitignore` の追記専用データ）、`demo/cache/*.npz`（バイナリ）、`ICLR_2027.pdf`、`figures/*.pdf`（バイナリ）
  - `aidlc/`、`.claude/`、`.agents/`、`aidlc.settings.json`（AI-DLC 自身の導入物。指示により対象外）

### Packages Found
- `affective_empathy_eval` — ライブラリ（wheel 対象は `src/affective_empathy_eval`） — Python — 行動・V1・V2・V3 で共有する測定、モデル登録、保存、論文集計の基盤（約 7,300 行、`__init__.py` と `paper_summary/` を含む）
- `behavioral`, `v1`, `v2`, `v3` — 実験ステージ（primary スクリプト、集計スクリプト、legacy） — Python — 論文の 4 段階の実験
- `scripts/` — 集計・本番実行ラッパ・論文表生成・rebuttal 解析（`scripts/rebuttal/` を含む） — Python / shell
- `demo/` — 研究デモ（標準ライブラリ HTTP サーバ、vanilla JS） — Python / JS
- `tests/`、`v1/tests/`、`v3/tests/` — テスト — Python
- `tools/reporting/` — 小さな集計ツール 3 件 — Python
- `iclr2027/` — 論文原稿（LaTeX、日本語版と英語版） — LaTeX

### Build System
- **Type**: Python（hatchling ビルド、uv による依存管理）
- **Config Files**: `pyproject.toml`（`requires-python >=3.12,<3.13`、依存は下限指定、`[tool.ruff]` は line-length 100、select E, F, I, UP, N、`[tool.pytest.ini_options]` は `addopts = -m 'not slow'`、`testpaths = tests`）、`uv.lock`（作業ツリーで変更あり）、`requirements.txt`（派生ファイル、先頭に注記あり）、`.python-version`（3.12）、`setup_env.sh`
- **Build Dependencies**: `pyproject.toml` → `src/affective_empathy_eval`（wheel）。ステージ・scripts は `src/` を `PYTHONPATH` に入れて `affective_empathy_eval` を import する（`run.py` は子プロセスへ `src/` を注入する）
- **Locked versions（`uv.lock` で確認）**: torch 2.14.0、transformers 5.17.0、pandas 3.0.6、numpy 2.5.3、scipy 1.18.1、statsmodels 0.15.0、scikit-learn 1.9.1、pydantic 2.13.5、matplotlib 3.11.2、seaborn 0.13.2、openai 3.16.0、pyyaml 6.0.3、pytest 9.1.1、ruff 0.16.8

### APIs Discovered
- **CLI** — `src/affective_empathy_eval/run.py` — `--stage {behavioral,v1,v2,v3,scale_validation,all}`、`--model-set`、`--family`、`--base-model`、`--instruct-model`、`--device`、`--dry-run`、`--max-samples`、`--force`、`--all-layers`、`--batch-size`、`--force-after-no-go` など。関数 `run_behavioral` / `run_v1` / `run_v2` / `run_v3` / `run_scale_validation` が子プロセスを起動する
- **HTTP（デモ）** — `demo/app/server.py` — 11 ルート（GET 6 件: `/api/status`、`/api/replay`、`/api/steering_meta`、`/api/gallery`、`/api/experiments`、`/api/experiments/result`。POST 5 件: `/api/measure`、`/api/steer`、`/api/sweep`、`/api/experiments/run`、`/api/experiments/cancel`）。外部公開 API ではなく、ローカルのデモ用
- **Python 公開面** — `src/affective_empathy_eval/__init__.py` で再公開。主な関数は `likelihood.py`（`build_va_candidates`、`build_vad_candidates`、`compute_sequence_likelihoods_for_candidates`、`evaluate_expected_va_from_prompt`、`compute_emd_va`）、`io.py`（`save_experiment_result`、`is_experiment_completed`、`resolve_output_dirs`、`resolve_log_dir`）、`models/registry.py`（`ModelRegistry`、`get_registry`、`load_model_set`）、`interventions.py`（`estimate_interventional_slope`、`compute_causal_leverage`）、`reanalysis.py`（`ReanalysisRun`、`resolve`、`bootstrap_corr_ci`）
- **論文表の生成 CLI** — `scripts/generate_paper_results_tables.py`（`--repo-root`、`--out-dir`）、`scripts/build_all_paper_summaries.py`（`--strict`）、`scripts/rebuttal/r8_appendix_supplement_tables.py`（`--out-dir` 必須）

### Frameworks & Libraries
- PyTorch — 2.14.0 — 活性化の取得、フック、推論
- transformers — 5.17.0（pyproject の下限は 4.50.3） — モデル読込、トークナイザ
- pandas、scipy、statsmodels、scikit-learn — 上記の版 — 集計、統計検定、混合効果モデル
- POT（optimal transport）、seaborn、matplotlib、pydantic、pyyaml、python-dotenv、openai（下限指定のみ、コード側での利用は未確認）
- 標準ライブラリ中心の demo サーバ（`http.server`）、vanilla JS

### Test Coverage
- **Test Directories**: `tests/`（テストモジュール 46 件、`testpaths` の既定対象）、`v1/tests/`（5 件、既定では収集されない）、`v3/tests/`（1 件、既定では収集されない）
- **Test Count**: `^def test_` の静的カウントで約 590 件（`tests/` 約 570、`v1/tests/` 15、`v3/tests/` 6。パラメータ化の展開は含まない）
- **Test Frameworks**: pytest 9.1.1（`addopts = "-m 'not slow'"`、`pythonpath = ["src", "."]`）
- **Coverage Config**: 不在（`pytest-cov` は dev 依存にあるが `[tool.coverage]` 設定はない。`.coverage` は生成物として存在）

### Code Quality Indicators
- **Linting**: ruff。設定は `pyproject.toml` の `[tool.ruff]`。ただし `# noqa: E402` が `scripts/rebuttal/` と `scripts/build_all_paper_summaries.py` 等に多数あり（`sys.path` 操作後の import）、`# type: ignore` が stage スクリプトの任意依存 import に付いている
- **CI/CD**: パイプライン定義なし（`.github/`、`.gitlab-ci.yml`、`Makefile`、`Dockerfile`、`.pre-commit-config.yaml`、`tox.ini`、`noxfile.py` はいずれも不在）
- **Documentation**: ルート `README.md`（約 36 KB）、`AGENTS.md`、`CLAUDE.md`、Stage ごとの `README.md`、`docs/` 配下に作業記録が約 90 ディレクトリ。モジュール docstring は日本語で目的と方針を書いている

### Technical Debt Signals
- **論文表の出力先が二系統**: 集計スクリプト（`scripts/summarize_behavioral_aipsy.py`、`scripts/summarize_behavioral_emobank.py`、`scripts/summarize_v1_internal_sharing.py`、`scripts/summarize_v2_reorganization.py`、`scripts/summarize_v3_causal_utilization.py`、`scripts/generate_paper_results_tables.py`）の既定 `--out-dir` は `iclr2027/tables/`（git 追跡）。一方、論文原稿 `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` は `\input{tables/...}` を読み、これは `iclr2027/ICLR_2027/tables/`（未追跡）に解決される。その表を書くのは `scripts/rebuttal/r8_appendix_supplement_tables.py` だけ。このため、集計スクリプトを再実行しても論文が読む表は更新されない
- **レビュー対応の基準ファイル**: `iclr2027/ICLR_2027/iclr2027_conference_JP copy.tex` は編集対象 `iclr2027_conference_JP.tex` と内容が同一（前回スキャンで `cmp` 確認）。ディレクトリ全体が未追跡のため git 履歴から改稿前を復元できない
- **赤字の数え方**: `iclr2027_conference_JP.tex` で `{\color{red}` を含む行は 94 行（行数であり出現数ではない）。intent brief の「110 箇所」は出現数で数えた値と推定されるが、本走査では出現数を確認していない
- **モデル ID の直書き（AGENTS.md 違反の疑い）**:
  - `scripts/run_candidate_space_sensitivity.py:267` に既定値 `Qwen/Qwen2.5-1.5B-Instruct`
  - `scripts/rebuttal/g1_select_env_check_ids.py:47` に `MODEL_ID = "Qwen/Qwen2.5-1.5B"`
  - `src/affective_empathy_eval/models/registry.py:13-44` に層数・隠れ次元の静的表（モデル ID をキーとする）。レジストリ本体の `configs/models.yaml` 以外にモデル ID が存在する
- **追跡されたバイトコード**: `git ls-files` で `*.pyc` が 32 件追跡されている（`src/affective_empathy_eval/__pycache__/` 23 件、`tests/__pycache__/` 9 件）。`.gitignore` の対象だが追跡済み
- **依存の不一致**: `requirements.txt` には `statsmodels`、`tqdm`、`pytest-cov` がないが、`pyproject.toml` には `statsmodels` と `tqdm` がある。`statistics.py` 等は `statsmodels` を import する
- **作業ツリーの未コミット変更**: 結果 manifest は `bb1560c` を記録する。未コミットの `likelihood.py` と未追跡の再解析コードに依存する結果があるため、HEAD だけでは再現できない可能性
- **レガシーの重複**: `v1/scripts/legacy/`、`v2/scripts/legacy/`、`v2/src_legacy/`、`v3/src_legacy/`、`v3/scripts/legacy/`、`v2/legacy/`、`archive/`
- **要素の重複**: `behavioral/analysis/summarize_behavioral_{aipsy,emobank}.py` と `scripts/summarize_behavioral_{aipsy,emobank}.py` が並存
- **rebuttal 用コードの量**: `scripts/rebuttal/` は約 30 ファイル（うち `u0_*` 基盤 9 件）。前回スキャンの「約 17 件」は誤り。AGENTS.md 1.6（カスタムコードを基本的に使わない）との関係は要確認
- **大きなファイル（500 行超、複数責務の疑い）**: `v1/primary/run_phase_c.py`（1837 行）、`v3/primary/run_confirmatory_replication.py`（1587 行）、`v3/primary/run_rq1_state_induction.py`（1157 行）、`v2/primary/run_rq3_causal_map.py`（1222 行）
- **文書の食い違い**: `CLAUDE.md` は `v3/tests` を「現在空」とするが、`v3/tests/test_causal_extensions.py` が存在する
- **絶対パス**: `/mnt/` の直書きは `scripts/package_submission_code.py` のみ（匿名性検査の走査ルート一覧。意図どおり）
- **TODO / FIXME / HACK**: 走査したソース（`src/`、`scripts/`、各 stage の `primary/`、`demo/app/`、`demo/scripts/`）では 0 件
- **認証情報らしき文字列**: 走査範囲では該当なし（`sk-`、`hf_`、`api_key =` のパターン）

## Handoff Summary
- **Intent-relevant finding**: 論文の表の所在が二系統に分かれている。論文原稿は `iclr2027/ICLR_2027/tables/`（未追跡）を読み、その表を作るのは `scripts/rebuttal/r8_appendix_supplement_tables.py` だけである。git 追跡の `iclr2027/tables/` を更新する集計スクリプトを再実行しても、論文が読む表は変わらない。根拠は `iclr2027_conference_JP.tex` の `\input{tables/...}`（3717 行以降）と `scripts/summarize_*.py` の既定 `--out-dir`（`scripts/summarize_behavioral_aipsy.py:400`、`scripts/generate_paper_results_tables.py:85`）。
- **Risks / follow-up**:
  1. 改稿前の基準ファイル `iclr2027_conference_JP copy.tex` が編集対象と同一。差分確認には改稿前の内容を別途用意する必要がある（実施前に作者へ確認）。
  2. 表の数値を変える場合は、どちらの系統を更新するかを決める必要がある。
  3. 本文の `\ref` の解決と未定義参照の確認には LaTeX の実行が要る。本スキャンでは実行していない。
  4. 本文が参照する図 PDF 4 点（`figures/`）と表は `iclr2027/ICLR_2027/` に存在する。Overleaf のエラーの原因がアップロード漏れかどうかは、このリポジトリからは判断できない。
  5. `results/rebuttal/` には smoke・trial の出力ディレクトリが混在する。論文に引用する run は `docs/rebuttal_iclr2027/` の対応表で確定し、manifest で確認する（前回スキャンの記述を今回は再確認していない）。
  6. 作業ツリーの未コミット変更により、HEAD だけでは結果を再現できない可能性がある。
  7. AGENTS.md に反するモデル ID の直書き 2 箇所（上記）。論文の数値には直接影響しない見込みだが、再実行時の混入に注意する。
  8. 本スキャンの深さは限定的（上記 Scan Coverage）。`archive/`、`scratch/`、`results/derived/`、`demo/` の中身は読んでいない。
