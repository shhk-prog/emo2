# Developer Code Scan（emo2 再スキャン 2 回目、rebuttal 4 領域の深掘り）

- 対象リポジトリ: `/mnt/nas/home/hiromi/src/emo2`（repo 名 `emo2`、git HEAD `bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4`）
- 意図: `261116-jp-paper-review`（日本語版 ICLR 2027 論文の精査・修正。intent slug `jp-paper-review`）
- 深さ: Minimal（ただし、指示された 4 領域は深掘り）
- snapshot fingerprint（開始時）: `git:27897a5b86051b8c5bf7545c986e1db58f75a12a`。開始前の 2 回の snapshot（20 秒間隔）で同一を確認済み（依頼文どおり）。
- 作業ツリー（走査時点、`git status --short`）: 60 件（変更 11 件、未追跡 49 件）。内訳は `M` 11、`??` 49。
- 変更の範囲: 読み取り、一覧、grep、`git` の読み取りコマンド、`python -I` による JSON と YAML の読み取り、`cmp`、`stat`、`aidlc engine workspace codekb-scope-diff --mint`（fingerprint の計算のみ）。テスト、ビルド、LaTeX、モデル、GPU は一切実行していない。`data/raw` と `results/` の中身は読み取りのみ。論文の本文（`iclr2027_conference_JP.tex`、`iclr2027_conference_JP_moto.tex`）は編集していない。
- 凍結原稿の SHA-256（走査後に再確認する値）: `iclr2027_conference_JP.tex` = `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42`、`iclr2027_conference_JP_moto.tex` = `6985c4663bdfbcb00eda7a15e4955f1caeffe3e05769c6bce9fb59e7ec78ccc6`。バックアップは `backups/manuscript-20261117/`、ハッシュは `backups/manuscript-sha256.txt`。
- 前回（pass 1）の成果物は `backups/codekb-emo2-before-rescan2/` と `backups/developer-scan-pass1.md` に残す。前回の handoff は `261112-rebuttal-r2r3-check/inception/reverse-engineering/developer-scan.md`（intent `rebuttal-r2r3-check`）にある。

## Developer Code Scan Results

### Scan Coverage

- **Analyzed deeply**（この走査で内容を読んで確認したもの）:
  - `results/rebuttal/`: 全 manifest（50 件、`manifest.json`）の `status`・`error`・`role`・`command`・`notes`・`host`・出力の SHA-256 の一覧。`summary.json` 28 件のうち主要な判定キー（R1、R2、R2b、R2c、R6、G1-a 後処理、G1-b 後処理、G1 環境差）。`run_info.json` と `s2_check.json` の主要キー。ディレクトリ配置（12 の解析ディレクトリ、392 ファイル）。CSV、NPZ、PNG、PDF の中身は開いていない。
  - `docs/rebuttal_iclr2027/`: `implementation_plan.md`、`task.md`、`walkthrough.md` の全文。`rebuttal_draft.md`（1421 行、233 KB）は見出しの一覧と §6 の見出しのみ。
  - `configs/rebuttal_reanalysis.yaml`、`rebuttal_u0.yaml`、`rebuttal_g1_scoring.yaml`、`rebuttal_g2.yaml`、`rebuttal_g3.yaml`、`rebuttal_g4.yaml`、`rebuttal_g5.yaml`（全文）、`rebuttal_g1_env_check_ids.txt`（全文、40 刺激）。
  - `docs/rebuttal_g2_batch_aligned_capture/task.md`、`docs/rebuttal_g2_g5_implementation/task.md`、`pending_and_approvals.md`、`docs/rebuttal_r2c_g1b_postprocess/task.md`（全文）。
  - `docs/decision_log.md` の 2026-11-12〜14 の rebuttal 行（`grep` で抽出した約 25 行。全文は読んでいない）。
  - `src/affective_empathy_eval/reanalysis.py`（全文、411 行）と `scoring_variants.py`（全文、147 行）。
  - `scripts/rebuttal/` の 30 ファイルについて、モジュール docstring と `add_argument` の定義（`ast` と `grep`）。本体のロジックは読んでいない（後述の shallow）。
  - 出力先の所在（`scripts/summarize_*.py`、`scripts/generate_paper_results_tables.py`、`scripts/rebuttal/r4_*.py`、`r5_*.py`、`r8_*.py` の既定値と読み書きの箇所）。`iclr2027/` の表ディレクトリ 3 件の一覧と、同名ファイルの `cmp`。
  - 赤字の数（`iclr2027_conference_JP.tex` を読み取りのみで数えた。方法は「Developer Code Scan Results / Technical Debt Signals」を参照）。
  - 前回 pass 1 で読んだ 11 パス（`src/affective_empathy_eval/run.py`、`likelihood.py`、`demo/app/server.py`、`scripts/rebuttal/u0_gates.py`、`configs/models.yaml`、`pyproject.toml`、`requirements.txt`、`.gitignore`、`README.md`、`AGENTS.md`）。pass 1 の handoff が「読んだ」と記録しているため、今回の `analyzed.paths` に和集合で含めた。ただし、今回は再読していない（前回の範囲は、`run.py` は冒頭と引数定義、`likelihood.py` は冒頭と候補生成関数、`server.py` は docstring と route 一覧）。
- **Skimmed only**（名前、配置、grep の範囲だけ確認）:
  - `scripts/rebuttal/` の 30 ファイルの本体（ロジック、テストとの対応は未読）。特に `g2_positive_control.py`（1024 行）、`g3_independent_gate.py`（1369 行）、`g4_free_generation.py`（797 行）、`g5_e4_redesign.py`（1141 行）、`u0_model.py`（734 行）、`u0_runs.py`（573 行）、`r2_behavioral_coupling.py`（565 行）、`r3_mode_flatness.py`（520 行）、`g1_postprocess_behavioral.py`（1064 行）。
  - `docs/rebuttal_iclr2027/rebuttal_draft.md` の本文（§0 から §7 と「最終回答」の本文は読んでいない）。
  - `docs/decision_log.md` の rebuttal 以外の行、および `docs/` の他の約 85 ディレクトリ。
  - `iclr2027/tables/`（追跡、43 ファイル）、`iclr2027/ICLR_2027/tables/`（未追跡、45 ファイル）、`iclr2027/ICLR 2027_JP/tables/`（未追跡）。ファイル一覧と、同名ファイル 43 件の `cmp` のみ。内容は読んでいない。
  - `src/affective_empathy_eval/` の残り（`io.py`、`models/registry.py`、`models/hooks.py`、`models/adapters.py`、`interventions.py`、`statistics.py`、`geometry.py` など。定義一覧のみ）と `paper_summary/`。
  - `behavioral/`、`v1/`、`v2/`、`v3/` の primary と scripts（一覧と行数のみ）、`v3/primary/run_rq1_state_induction.py`（rebuttal G1-b が `sys.path` 経由で import する。今回は本体を読んでいない）。
  - `scripts/`（rebuttal 以外）、`tests/`（ファイル名の一覧と、`test_rebuttal_*`、`test_u0_*`、`test_g{2,3,4,5}_*`、`test_reanalysis.py` の名前）、`v1/tests/`（一覧）、`v3/tests/`（一覧）。
  - `demo/`（`web/`、`scripts/`、`configs/`、`cache/`、`data/`）、`tools/reporting/`（一覧のみ）、`archive/`、`scratch/`（存在のみ）、`docs/` の他の作業記録（名前のみ）。
- **Left out**（`code-analysis-guide.md` の What to Skip と `.gitignore`）:
  - `.venv/`、`__pycache__/`、`.pytest_cache/`、`.ruff_cache/`、`.git/`、`.coverage`（生成物）。
  - macOS の `._*` と `.DS_Store`。
  - `logs/`（未追跡の実行ログ）。`results/raw/`、`results/cache/`、`results/logs/`（追記専用データ）、`demo/cache/*.npz`、PDF と PNG の中身。
  - `aidlc/`、`.claude/`、`.agents/`、`aidlc.settings.json`（AI-DLC 自身の導入物。ただし `aidlc/spaces/default/intents/` の記録は参照した）。

### Packages Found

- `affective_empathy_eval` — 共有ライブラリ（wheel 対象は `src/affective_empathy_eval`） — Python 3.12 — 測定、モデル登録、保存、論文集計、rebuttal 用の再解析（`reanalysis.py`、`scoring_variants.py`）。
- `behavioral`、`v1`、`v2`、`v3` — 実験 Stage（primary、scripts、analysis、legacy） — Python。
- `scripts/` — 本番ラッパ、論文集計、論文表の生成、`scripts/rebuttal/`（30 ファイル。R1–R8、G1–G5、U0 の基盤） — Python と bash。
- `demo/` — 論文のブラウザデモ（標準ライブラリの HTTP サーバ、vanilla JS） — Python と JS。
- `tests/`（46 モジュール）、`v1/tests/`（5）、`v3/tests/`（1） — pytest。
- `tools/reporting/`（3 ファイル） — Python（小さな集計）。
- `iclr2027/` — 論文原稿（LaTeX。追跡は `iclr2027/tables/` のみ。`ICLR_2027/` と `ICLR 2027_JP/` は未追跡）。

### Build System

- **Type**: hatchling（`pyproject.toml` の `[build-system]`）。依存管理は uv（`uv.lock`）。`requirements.txt` は派生ファイル（ヘッダで明記。pass 1 の確認を再確認していない）。
- **Config Files**: `pyproject.toml`、`uv.lock`（作業ツリーで変更あり）、`requirements.txt`、`.python-version`（3.12）、`setup_env.sh`。
- **Build Dependencies**: `affective_empathy_eval` は `src/affective_empathy_eval` を wheel に入れる。Stage とスクリプトは `src/` を `PYTHONPATH` に入れて import する（`run.py` は子プロセスへ注入する）。rebuttal のスクリプトは `sys.path` を操作し、同じディレクトリの兄弟モジュール（`u0_*`）を import する（`# noqa: E402` を伴う）。G1-b のスクリプトは `v3/primary/run_rq1_state_induction.py` を `sys.path` 経由で import する。
- **Locked versions**（pass 1 の `uv.lock` の値を、今回の `grep` 対象の一部で再確認していない）: 前回の記録を「Frameworks & Libraries」に引き継いだ。

### APIs Discovered

- **CLI（統合）** — `src/affective_empathy_eval/run.py` — `--stage`、`--model-set`、`--family`、`--dry-run`、`--force` など（pass 1 の記録を引き継ぎ、今回は再確認していない）。
- **CLI（rebuttal）** — `scripts/rebuttal/*.py` — 30 ファイルのうち、`add_argument` を持つもの 22 件（`g1_common.py`、`u0_config.py`、`u0_gates.py`、`u0_model.py`、`u0_protection.py`、`u0_records.py`、`u0_runs.py`、`u0_split.py`、`u0_stats.py`、`u0_synthetic.py` は引数を持たない共通モジュール）。
  - `--run-kind {dry_run, production, cpu_test}`、`--approval-ref`、`--preflight`、`--phase {discovery, confirmation}`（G3）、`--device`、`--batch-size`、`--run-id`、`--output-root`、`--config`。
  - `r4_v1_natural_shift.py` と `r5_v1_alignment.py` は `--paper-table-tex` を持つ。既定値は `iclr2027/ICLR 2027_JP/tables/v1_internal_sharing_summary.tex`（読み取り、`register_input` を通す）。
  - `r8_appendix_supplement_tables.py` は `--out-dir` を必須とする（使用例は `iclr2027/ICLR_2027/tables`）。
- **Python 公開面** — `src/affective_empathy_eval/reanalysis.py`（`ReanalysisRun`、`load_config`、`resolve`、`sha256_file`、`pearson`、`partial_corr`、`bootstrap_corr_ci`、`shuffled_pair_null`、`within_group_permutation_p`、`ci_passes`、`gate_axis_decision`、`h1_criteria`）、`scoring_variants.py`（`ScoreVariant`、`variants_from_config`、`base_scores`、`softmax_last_axis`、`mode_onehot_last_axis`、`variant_probs`、`expected_values`、`flatness_diagnostics`）。
- **HTTP（デモ、ローカル）** — `demo/app/server.py` — 11 ルート（pass 1 の記録を引き継ぎ）。外部公開 API ではない。

### Frameworks & Libraries

- PyTorch、transformers、numpy、scipy、pandas、statsmodels、scikit-learn、POT、matplotlib、seaborn、pydantic、pyyaml、python-dotenv、openai（依存に含む。コード側の利用は未確認）。版の値は pass 1 の `uv.lock` 確認（前回の記録）を引き継ぎ、今回は再確認していない。
- rebuttal 固有: `reanalysis.py` と `scoring_variants.py` は `numpy`、`pandas`、`yaml` を使う。`u0_*` 系は `yaml` を使う。デモとは独立。

### Test Coverage

- **Test Directories**: `tests/`（`testpaths` の既定対象）、`v1/tests/`（既定の収集対象外）、`v3/tests/`（既定の収集対象外、`ls` で `test_causal_extensions.py` の存在を確認）。
- **Test Modules（rebuttal 関連、名前のみ確認）**: `test_rebuttal_g1.py`、`test_rebuttal_g1_postprocess.py`、`test_rebuttal_g1b_postprocess.py`、`test_rebuttal_g1b_prep.py`、`test_rebuttal_r2_r3.py`、`test_rebuttal_r2b.py`、`test_rebuttal_r2c.py`、`test_rebuttal_r4_r5.py`、`test_reanalysis.py`、`test_g2_positive_control.py`、`test_g3_independent_gate.py`、`test_g4_free_generation.py`、`test_g5_e4_redesign.py`、`test_u0_config.py`、`test_u0_gates.py`、`test_u0_model.py`、`test_u0_protection.py`、`test_u0_records.py`、`test_u0_runs.py`、`test_u0_split.py`、`test_u0_stats.py`、`u0_fixtures.py`。`ls tests` で `test_` を含む名前は 46 件（pass 1 の値と一致）。
- **Test Count**: 今回は実行していないので、件数は pass 1 の静的カウント（約 590）を引き継ぐ（previous scan, not re-verified）。
- **Test Frameworks**: pytest（`pyproject.toml` の `addopts = "-m 'not slow'"`、`pythonpath = ["src", "."]`）。
- **Test Results**: 未確認。作業記録（`docs/rebuttal_g2_g5_implementation/task.md`）は「全体 623 passed」と書くが、再実行していない（記録の引用）。
- **Coverage Config**: 不在（`[tool.coverage]` なし）。

### Code Quality Indicators

- **Linting**: ruff（`pyproject.toml` の `[tool.ruff]`、line-length 100、select E、F、I、UP、N）。`scripts/rebuttal/` に `# noqa: E402` が多い（`sys.path` 操作後の import）。`docs/rebuttal_g2_g5_implementation/task.md` は `r8_appendix_supplement_tables.py` の E501 13 件を未解決と記録する（実行していないので、記録の引用）。
- **CI/CD**: 未検出（`.github/`、`.gitlab-ci.yml`、`Makefile`、`Dockerfile`、`.pre-commit-config.yaml`、`tox.ini`、`noxfile.py` の不在を pass 1 で確認。今回は再確認していない）。
- **Documentation**: 日本語の docstring（目的と方針）、`README.md`、`AGENTS.md`、`CLAUDE.md`、Stage 別 README、`docs/` の作業記録（約 90 ディレクトリ）。rebuttal の作業記録は `docs/rebuttal_*` の 6 ディレクトリと `docs/decision_log.md`。

### Technical Debt Signals

- **論文表の出力先が 3 系統に分かれている**（今回の中心の確認事項）。詳しい内容は、`component-inventory.md` の「論文原稿」と `architecture.md` の「論文表の生成と読込」を参照。要点は次のとおり。
  - `iclr2027/tables/`（git 追跡、43 ファイル）。既定の `--out-dir` を持つ集計スクリプトが書く。`summarize_behavioral_aipsy.py`、`summarize_behavioral_emobank.py`、`summarize_v1_internal_sharing.py`、`summarize_v2_reorganization.py`、`summarize_v3_causal_utilization.py`、`generate_paper_results_tables.py`（既定 `REPO_ROOT/iclr2027/tables`）。
  - `iclr2027/ICLR_2027/tables/`（未追跡、45 ファイル。`._*` を除く）。論文 `iclr2027_conference_JP.tex` が `\input` で読む。書くのは `scripts/rebuttal/r8_appendix_supplement_tables.py` のみ。
  - `iclr2027/ICLR 2027_JP/tables/`（未追跡）。論文の JP 系 tex（`ICLR 2027_JP/iclr2027_conference.tex`）の `\input` 5 件が読む。書くスクリプトは見つからなかった。`r4_v1_natural_shift.py` と `r5_v1_alignment.py` の `--paper-table-tex` 既定値がここの `v1_internal_sharing_summary.tex` で、読み取り専用（再現確認の入力）。
  - **同名 43 ファイルの比較**（`iclr2027/tables/` と `ICLR_2027/tables/`）: 33 件は内容が異なり、10 件は同一（`cmp`）。`behavioral_aipsy_summary.md`、`behavioral_emobank_summary.md`、`v1_internal_sharing_summary.md` などが同一。`behavioral_aipsy_coupling.tex` は異なる。
  - **結論**: 集計スクリプトを再実行しても、論文が読む表（`ICLR_2027/tables/`）は更新されない。論文の表を変える場合は、どの系統を正とするかを決めてから、その系統のスクリプトで書き出す必要がある。
  - 補足: `iclr2027/ICLR 2027_JP/` の名前は「JP」で、同名 tex に日本語の行が 1980 行ある。ブリーフの「English tree」という記述とは一致しない。`ICLR_2027/iclr2027_conference.tex` は日本語の行が 0 行（英語版）で、`ICLR 2027_JP/iclr2027_conference.tex` とは `cmp` で別内容。
- **赤字マーク（`{\color{red}`）の数え方**（論文本文の赤字の定義。この走査では本文を編集していない）:
  - `iclr2027_conference_JP.tex` で、`\color{red}` の出現は 94 回。すべて `{\color{red}` の形で、対応する閉じ括弧（ブレース対応）が見つかった（未閉鎖 0 件）。
  - `\textcolor{red}` の出現は 16 回。
  - 赤字に関わる出現（`color{red}` の部分一致）は 110 回。`grep -c` の行数も 110 行で、1 行に 1 回。
  - 「94 行」は `{\color{red}` を含む行の数（94）と一致する。「101 ブロック」は、今回の 3 つの数え方（行、出現、ブレース対応のブロック）のどれでも再現できなかった。ブリーフの 101 がどの定義か不明。
  - `iclr2027_conference_JP_moto.tex` は 0 件。
  - 定義（今回の方法）: 行数 = `grep -c '{\\color{red}'`。出現数 = `grep -o '\\color{red}' | wc -l`。ブロック数 = `{\color{red}` を開始点として、ブレースの対応を `\` の次の文字を読み飛ばして数えた、閉じ括弧までの数。
- **作業ツリーの未コミット変更**: 11 ファイルが変更（`likelihood.py`、`run_behavioral_aipsy.py`、`v3/primary/run_rq1_state_induction.py`、`pyproject.toml`、`uv.lock`、`.gitignore`、`docs/decision_log.md`、`summarize_*.py` 3 件、`src/.../__pycache__/likelihood.cpython-312.pyc`）。未追跡の rebuttal 系は、`results/rebuttal/`（105 MB、未追跡）、`scripts/rebuttal/`、`configs/rebuttal_*`、`docs/rebuttal_*`、`src/affective_empathy_eval/reanalysis.py`、`scoring_variants.py`、`tests/` の rebuttal 系 22 件、`logs/`、`scratch/rebuttal_cpu_test/`。
  - manifest の `git_dirty_paths` は、R 系で 9 から 27 件、G 系で 20 から 60 件を記録する（件数は `manifest.json` の配列長）。HEAD だけでは再現できない run が多い。
- **結果ディレクトリに dry-run と失敗の記録が混在する**（詳しくは `component-inventory.md` の「Rebuttal Results Store」）。
- **G2 の未追跡 `dry_run` 記録の名称**: `g2_qwen_dry_*` は `--run-kind dry_run` で GPU を使う実測（τ の測定）。名前は dry だが、実モデルの値。
- **`.pyc` の追跡**: `git ls-files` で追跡された `.pyc` を pass 1 で 32 件確認（今回は `git diff --stat` で `likelihood.cpython-312.pyc` の変更を確認）。
- **ファイル更新時刻が run より後**（`stat` で確認）: `scripts/rebuttal/r2_behavioral_coupling.py`（11-12 17:12）と `r3_mode_flatness.py`（11-12 17:12）は R2・R3 の run（11-12 08:31、08:33）より後。`r2b_wordcount_control.py`（11-13 15:09）は R2b の run（11-13 06:28）より後。`g1_postprocess_behavioral.py`（11-14 00:38）は G1-a 後処理の run（11-13）より後。manifest の `git_sha` は同一で、`git_dirty_paths` が非空のため、「コードは run 時点のもの」とは言えない。
- **モデル ID の直書き**（pass 1 の記録。今回は再確認していない）: `scripts/run_candidate_space_sensitivity.py`、`scripts/rebuttal/g1_select_env_check_ids.py:47`（`MODEL_ID`）、`models/registry.py` の静的表。`AGENTS.md` の規則と食い違う。
- **文書の陳腐化**（今回の確認で判明）:
  - `docs/rebuttal_iclr2027/task.md` は「G1–G9 の承認と実施: 未」のまま。結果は G1-a、G1-b、G1 環境差、R1–R7、R2b、R2c、G2 の dry-run がある。
  - `docs/rebuttal_g2_batch_aligned_capture/task.md` は `g2_qwen_dry_006` の個別承認を未チェックにするが、結果ディレクトリ `g2_qwen_dry_006` と `_007` が存在する（manifest は completed、起動 2026-11-16 16:41 と 16:48 UTC）。
  - `docs/rebuttal_r2c_g1b_postprocess/task.md` は G1-b の GPU 本番を「未実行」とするが、`results/rebuttal/g1_scoring/g1b_qwen_001/`（manifest は completed）が存在し、`decision_log.md` は「GPU 本番 `g1b_qwen_001`」の結果を記録する。
  - `docs/rebuttal_g2_g5_implementation/pending_and_approvals.md`（2026-11-16 作成）は `upstream.s2_tolerance` と `gn2_criteria` を未確定（null）とする。一方、`configs/rebuttal_g2.yaml`（更新 2026-11-17 01:36）は `s2_tolerance: 0.0`、`gn2_criteria` の 3 値を持つ。config が新しい。
- **依存の不整合**（pass 1 の記録を引き継ぎ、今回は再確認していない）: `requirements.txt` に `statsmodels`、`tqdm`、`pytest-cov` がない。

## Handoff Summary

- **Intent-relevant finding**:
  1. **論文表の所在は 3 系統で、論文が読む表は `iclr2027/ICLR_2027/tables/` 1 系統だけ**（`iclr2027_conference_JP.tex` の `\input` の行: 3717、3718、3725、5639、5646、7520、9972、10016。根拠: `scripts/summarize_*.py` と `generate_paper_results_tables.py` の既定 `--out-dir`、`scripts/rebuttal/r8_appendix_supplement_tables.py` の `--out-dir` 必須）。集計スクリプトを再実行しても、論文の表は変わらない。
  2. **rebuttal の結果は 12 解析ディレクトリ、50 manifest**。完了 46、失敗 3、status 欠落 1（R6）。R1、R2、R2b、R2c、R3–R7、G1-a（8 モデル全部に再採点 run あり）、G1-b、G1 環境差、G2 の dry-run（5 件）が存在する。G3、G4、G5 は設定と実装だけで、結果ディレクトリがない。
  3. 赤字の数は、`{\color{red}` 94 行（=94 ブロック）と `\textcolor{red}` 16 件を合わせた 110 件（行数も 110）。ブリーフの「94 行と 101 ブロック」は、今回の定義のどれでも 101 を再現できなかった。
- **Risks / follow-up**:
  1. 論文の表を変える場合、`ICLR_2027/tables/` を書く `r8_appendix_supplement_tables.py` の変更、または `iclr2027/tables/` 系の再生成のどちらを使うか決める必要がある。現状の 33 件の差分は、どちらが正しいかを示していない。
  2. `results/rebuttal/` は 105 MB、未追跡で、`.gitignore` の対象外（`git check-ignore` が一致しない）。コミット前に扱いを決める必要がある。
  3. 作業記録（`task.md` 3 件、`implementation_plan.md`、`pending_and_approvals.md`）が結果と食い違う。引用する場合は、manifest か `summary.json` を正として確認する。
  4. 論文の数値への影響は、この走査では確認していない（結果は読み取りのみ。論文の本文は読んでいない）。
  5. dry-run と失敗の run は、解釈の対象にしない（`component-inventory.md` の「Rebuttal Results Store」の表を参照）。
  6. 深さの限界: `scripts/rebuttal/` の本体、`rebuttal_draft.md` の本文、G2 の本体（`g2_positive_control.py`）は未読。次の走査で読む候補。
  7. 作業ツリーの未コミット変更により、HEAD だけでは結果の再現ができない。
