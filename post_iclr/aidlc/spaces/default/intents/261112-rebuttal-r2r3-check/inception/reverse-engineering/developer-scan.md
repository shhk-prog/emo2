# Developer Code Scan (Reverse Engineering)

- Intent: 261112-rebuttal-r2r3-check（ICLR 2027 rebuttal 再解析の確認）
- Repo: emo2（brownfield、Python 研究プロジェクト `affective_empathy_eval`）
- Snapshot head_commit: bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4
- Depth: Minimal。Breadth: 全リポジトリ（ただし深読みは rebuttal 領域と関連ディレクトリに限定）
- 読み取りのみ。アプリケーションコードは変更していない。テスト・ビルド・GPU は実行していない（`git diff --stat` と `git check-ignore` の読み取りのみ）。

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `results/rebuttal/`（全 `manifest.json`、R2・R3・R6・R1・R7 の `summary.json`、G1 の `run_info.json` と `dry_run` フラグ、全 162 ファイルの配置。CSV・NPZ の中身は開いていない）
  - `docs/rebuttal_iclr2027/`（`implementation_plan.md`、`task.md`、`walkthrough.md` の全文。`rebuttal_draft.md` は見出し構造と §6 の未回答事項のみ）
  - `configs/rebuttal_reanalysis.yaml`（全文）、`configs/rebuttal_g1_env_check_ids.txt`（先頭のみ）
  - `docs/decision_log.md` の 2026-11-12/13 の rebuttal 行（`grep` で抽出）
  - 入力パスの存在確認（`configs/rebuttal_reanalysis.yaml` が参照する `behavioral/results/`、`v1/results/`、`v3/results/`、`results/derived/paper_summary/figure_data`）
- **Skimmed only**:
  - `scripts/rebuttal/`（`grep` で関数・CLI 引数のみ。`r2_behavioral_coupling.py` の冒頭 40 行のみ読了）
  - `src/affective_empathy_eval/`（`reanalysis.py`、`scoring_variants.py`、`likelihood.py`、`run.py`、`io.py`、`models/registry.py`、`models/hooks.py`、`models/adapters.py` は定義一覧のみ。`likelihood.py` の git diff は全行確認。他モジュールはファイル名のみ）
  - `tests/`（rebuttal 系と `test_reanalysis.py` は関数名のみ。他ファイルは一覧のみ。`v1/tests/` は一覧のみ、`v3/tests/` は空）
  - `behavioral/`、`v1/`、`v2/`、`v3/`（ディレクトリ一覧と `primary/`・`scripts/` のファイル名。`v3/primary/run_rq1_state_induction.py` は git diff の規模（116 行変更）のみ確認）
  - `demo/`、`tools/reporting/`、`.agents/rules/`（一覧のみ）
  - `configs/` の他の YAML（一覧のみ）、`results/ablation/`、`results/derived/`、`results/logs/`、`results/submission/`（一覧のみ）
  - `docs/` の直下 88 エントリ（名前のみ）、`iclr2027/`（一覧のみ。LaTeX 本文は対象外）
  - `README.md`（§1・§2・§9 の一部）、`AGENTS.md`（見出しのみ）、`pyproject.toml`、`requirements.txt`、`setup_env.sh`（`grep` のみ）、`uv.lock`（主要パッケージの版を `grep` のみ）、`.python-version`
  - `scratch/`（6 ファイル）、`archive/`（16 エントリ）は一行の言及のみ
- **Left out**:
  - `.claude/`、`aidlc/`、`aidlc.settings.json`（AI-DLC 自身のインストールと記録。対象外）
  - `.venv/`、`.pytest_cache/`、`.ruff_cache/`、各所の `__pycache__/`、`._*`、`.DS_Store`
  - `results/rebuttal/**/*.csv`・`*.npz`・`*.png`・`*.pdf` の中身、`results/logs/` の中身、`behavioral/results/`・`v1/results/`・`v3/results/` の中身（ディレクトリ存在と件数のみ）
  - `iclr2027/` の LaTeX 本文（`ICLR_2027/`、`ICLR 2027_JP/` は未追跡の別管理。一覧のみ）

### Packages Found
- `affective_empathy_eval`（`src/affective_empathy_eval/`）— ライブラリ + 統合 CLI — Python 3.12 — 測定（`likelihood.py`）、モデル登録（`models/registry.py`）、介入（`models/hooks.py`、`interventions.py`）、統計、論文集計スキーマ（`paper_summary/`）、再解析（`reanalysis.py`、`scoring_variants.py`）
- `scripts/`（30 py）— 本番ラッパ、論文集計、rebuttal 用 CLI — Python/bash
- `scripts/rebuttal/`（13 py）— rebuttal 用の再解析・G1 採点スクリプト — Python
- `behavioral/`（5 py）、`v1/`（57 py）、`v2/`（49 py）、`v3/`（35 py）— Stage 別の primary スクリプトと集計 — Python
- `tests/`（32 py）、`v1/tests/`（5 py）— pytest — Python
- `demo/` — 論文のブラウザデモ（stdlib サーバ + vanilla JS）— Python/JS（浅読み）
- `tools/reporting/`（3 py）— 集計補助 — Python

### Build System
- **Type**: hatchling（`pyproject.toml` の `[build-system]`）。依存管理は uv（`uv.lock`、113 パッケージ）。`requirements.txt` は派生ファイル（ヘッダで明記）
- **Config Files**: `pyproject.toml`、`uv.lock`、`requirements.txt`、`.python-version`（3.12）、`setup_env.sh`
- **Build Dependencies**: `affective_empathy_eval` は `src/affective_empathy_eval` を wheel にパッケージ化。`pytest` の `pythonpath = ["src", "."]`

### APIs Discovered
- 統合 CLI — `src/affective_empathy_eval/run.py`（argparse、Stage 別のサブプロセス起動）— 1 エントリ
- rebuttal CLI — `scripts/rebuttal/*.py`（argparse、`--config`、`--dry-run`、`--run-id` など）— 約 13 エントリ
- Python 公開関数 — `likelihood.py`（`compute_sequence_likelihoods_for_candidates` など）、`reanalysis.py`（`ReanalysisRun` など）— 数十関数
- HTTP — `demo/app/server.py`（stdlib HTTP サーバ、エンドポイント数は未確認）— 浅読みのため件数は記録しない
- 外部 API — `openai` パッケージが依存に含まれる。呼び出し箇所は未確認

### Frameworks & Libraries
- torch — 2.14.0 — モデル推論（lock）
- transformers — 5.17.0 — トークナイザ・モデル読込（lock。pyproject の下限は 4.50.3）
- numpy — 2.5.3、scipy — 1.18.1、pandas — 3.0.6、scikit-learn — 1.9.1、statsmodels — 0.15.0 — 数値・統計（lock）
- POT（`pot`）— 0.9.7.post1 系（lock 内の sdist 名より。OT 距離）
- pydantic — 2.13.5、pyyaml — 6.0.3、python-dotenv — 1.2.3 — 設定・検証（lock）
- accelerate — 1.15.0、datasets — 5.0.1、pyarrow — 25.0.1 — 実行基盤・データ（lock）
- matplotlib — 3.11.2、seaborn — 0.13.2 — 図（lock）
- pytest — 9.1.1、ruff — 0.16.8 — 開発用（lock）
- openai — 3.16.0 — 依存に含む（lock）

### Test Coverage
- **Test Directories**: `tests/`、`v1/tests/`（`v3/tests/` は空）
- **Test Frameworks**: pytest（`pyproject.toml` の `[tool.pytest.ini_options]`、既定で `-m 'not slow'`）
- **Coverage Config**: absent（`pyproject.toml` に `[tool.coverage]` なし）
- rebuttal 系テスト: `tests/test_rebuttal_g1.py`（約 25 関数）、`test_rebuttal_g1_postprocess.py`（約 12）、`test_rebuttal_r2_r3.py`（約 20）、`test_rebuttal_r2b.py`（約 11）、`test_rebuttal_r4_r5.py`（約 19）、`test_reanalysis.py`（約 16）。実データを読む再現テスト（`test_c0_reproduces_saved_r2_on_real_qwen_base`、`test_recomputed_mean_softmax_matches_stored_g1_run`）を含む。**実行していないので合否は未確認**

### Code Quality Indicators
- **Linting**: ruff（`pyproject.toml` の `[tool.ruff]`、line-length 100、select E/F/I/UP/N）
- **CI/CD**: 未検出（`.github/` なし。ワークフロー YAML も見当たらない）
- **Documentation**: `README.md`（日本語、詳細）、`AGENTS.md`（運用規約）、`CLAUDE.md`、Stage 別 README、`docs/` 配下 88 件の作業記録。rebuttal の作業記録は `docs/rebuttal_iclr2027/` と `docs/decision_log.md`

### Technical Debt Signals
- TODO/FIXME/HACK は `src/`・`scripts/`・`tests/`・`behavioral/`・`v1/`・`v2/`・`v3/` の `.py` で 0 件
- `noqa` は `scripts/` で 36 件、`tests/` で 18 件（種別は未分類）
- 旧実装の残存: `v2/src_legacy/`、`v3/src_legacy/`、`v1/scripts/legacy/`、`v2/scripts/legacy/`、`v1/logs_old/`、`archive/`（16 エントリ）、`scratch/`（6 ファイル）
- **未追跡の大容量結果**: `results/rebuttal/` は 47 MB、未追跡。`.gitignore` の `**/results/raw/**` 等にも一致せず、`git check-ignore` は無視対象と判定しない。コミット時に大きな `raw_scores.npz` が入る恐れ
- **追跡されたバイナリ**: `src/affective_empathy_eval/__pycache__/likelihood.cpython-312.pyc` が git の追跡対象で変更扱い（`.gitignore` の方針と矛盾）
- **未コミットの主解析コード**: `src/affective_empathy_eval/likelihood.py`（+30 行、G1 用の `raw_recorder` 追加。既定 None で戻り値は不変と記載）、`behavioral/primary/run_behavioral_aipsy.py`（+12）、`v3/primary/run_rq1_state_induction.py`（+116/-17。今回は差分規模のみ確認）
- **dry-run 記録の混在**: `results/rebuttal/g1_scoring/20261112T131503Z_...`（8 モデルの行動採点）と `.../20261112T131538Z_...`（V3 gate、qwen）は `dry_run: true` の合成記録。名前からは本番に見える
- **失敗 run の残存**: `g1_smoke_001`、`g1_smoke_002`（CUDA unknown error）、`g1_env_qwen_base_iag03_001`（CUDA OOM）。追記専用の方針に沿って残されている
- **マニフェストの欠落**: `r6_corrections/.../manifest.json` に `status`・`error` キーがない（他の manifest は持つ）
- **スクリプトの更新時刻が run より後**: `scripts/rebuttal/r2_behavioral_coupling.py`・`r3_mode_flatness.py` は 2026-11-12 17:12（R2・R3 の run は 08:31–08:34）、`r2b_wordcount_control.py` は 2026-11-13 15:09（run は 11-13 06:28）、`g1_postprocess_behavioral.py` は 11-13 14:12（run は 11-13 05:29–05:31）。manifest の `git_sha` は同一だが、作業ツリーは manifest 自身が `git_dirty_paths` で dirty と記録している
- 作業記録の陳腐化: `docs/rebuttal_iclr2027/implementation_plan.md` と `task.md` は R1–R7 を「未決」、チェックを未記入のままにしている。一方 `docs/decision_log.md` は 2026-11-12/13 に R1–R7、G1、G1 環境差、G1-a、R2b の承認と結果記録を持つ

## Handoff Summary
- **Intent-relevant finding**:
  - R2・R3 の保存結果は manifest 上すべて `status: completed`、`error: null`、`replaces_primary_analysis: false`。R2 の `summary.json` は `reproduction.all_r_match: true`（最大絶対差 1.3e-15）。R2・R3 の出力ごとに SHA-256 が記録されている。入力（`behavioral/results/raw/aipsy_4split/*.csv` など）はすべて存在を確認した。
  - G1 のうち、実行済みで解釈可能なのは `g1_beh_qwen_base_001`（行動採点、Qwen Base、dry_run false）、`g1_env_qwen_base_iag03_002`（固定 40 刺激の環境差確認、completed）、`g1_post_qwen_base_001/002`（CPU 後処理）、`g1_env_compare_001`（環境差の判定）。
  - G1 のうち未実施（dry-run のみ、または未着手）: Qwen Base 以外 7 モデルの行動再採点、V3 gate の代替スコアリング（G1-b）。
  - `results/rebuttal/` の 162 ファイルは、R1–R7・G1 の run を `results/rebuttal/<analysis>/<run_id>/` に分けて保存している。
- **Risks / follow-up**:
  1. R2b と G1 後処理、R2・R3 のスクリプトは、manifest の run 時刻より後に更新されている。結果に影響する変更だったかを確認するまで、「コードは run 時点のもの」とは言えない。
  2. 作業ツリーが dirty で、`git_sha` だけでは run 時のコードを特定できない。`likelihood.py` と `v3/primary/run_rq1_state_induction.py` は未コミット。
  3. `results/rebuttal/` 47 MB が未追跡で `.gitignore` の対象外。コミット前に扱いを決める必要がある。
  4. dry-run の合成記録（`20261112T131503Z_...`、`20261112T131538Z_...`）は解釈の対象にしない。
  5. `r6_corrections` の manifest は `status` を持たないため、完了判定は出力ファイルの存在で代替する。
  6. 作業記録（`implementation_plan.md`、`task.md`）の未決・未チェック表示は更新が必要。
  7. 今回のスキャンは Minimal 深度。`v1/`・`v2/`・`v3/` の primary と `demo/` は深読みしていない。
