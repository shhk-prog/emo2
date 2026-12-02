# Developer Code Scan（emo2 再スキャン 3 回目、静かなツリー、developer 単独、rebuttal 4 領域の深掘り）

- 対象リポジトリ: `/mnt/nas/home/hiromi/src/emo2`（repo 名 `emo2`、git HEAD `bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4`）
- 意図: `261116-jp-paper-review`（日本語版 ICLR 2027 論文の精査・修正。slug `jp-paper-review`）
- 深さ: Minimal（ただし rebuttal 4 領域は深掘り）
- snapshot（開始時、2 回）: `git:cacdd3f84e24928b7acf6f005363dedee1b7fc23`、HEAD `bb1560c`。終了時の確認は Handoff Summary に記録する。
- 作業ツリー（開始時 `git status --short`）: 60 件（変更 M 11、未追跡 49）。pass 2 と同じ内訳。
- 変更の範囲: 読み取り、grep、`git` の読み取り、`python -I` による JSON の読み取り、`cmp`、`sha256sum`、`aidlc engine workspace codekb-snapshot`（読み取り）、`codekb-scope-diff --mint`（fingerprint の計算のみ）。テスト、ビルド、LaTeX、モデル、GPU は実行していない。`results/rebuttal/` と `iclr2027/` は読み取りのみ。論文本文と凍結原稿は編集していない。`codekb-publish`、`--compare`、`aidlc engine orchestrate/log/state` は実行していない。
- 凍結原稿（終了時に再確認）: `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` = `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42`、`iclr2027_conference_JP_moto.tex` = `6985c4663bdfbcb00eda7a15e4955f1caeffe3e05769c6bce9fb59e7ec78ccc6`（開始時に両方とも一致。backups と同一）。

## Developer Code Scan Results

### Scan Coverage

- **Analyzed deeply**（この走査で内容を読んだもの。`analyzed.paths` と一致）:
  - `results/rebuttal/`: 全 50 件の `manifest.json` を読んだ（status、error、role、run_kind、host、git_sha、`git_dirty_paths` の件数、approval）。G2 の dry-run 5 件は `numerics.json`、`s2_check.json`、`engine_info.json`（dry_007 のみ）、`run.log`（dry_007 のみ）も読んだ。`summary.json` は件数（28）と R5 の大きさ（89,258 バイト）だけを確認し、中身は読んでいない。CSV、NPZ、PNG、PDF は開いていない。
  - `configs/rebuttal_reanalysis.yaml`、`rebuttal_u0.yaml`、`rebuttal_g1_scoring.yaml`、`rebuttal_g2.yaml`、`rebuttal_g3.yaml`、`rebuttal_g4.yaml`、`rebuttal_g5.yaml`（全文）。`rebuttal_g1_env_check_ids.txt` は今回未再読（後述の Shallow）。
  - `docs/rebuttal_iclr2027/task.md`（全文）と `rebuttal_draft.md`（見出しの一覧と字数）。`docs/rebuttal_g2_batch_aligned_capture/task.md`、`docs/rebuttal_g2_g5_implementation/pending_and_approvals.md`、`docs/rebuttal_r2c_g1b_postprocess/task.md` は、状態を示す行を grep で確認した（全文ではない）。
  - `scripts/rebuttal/g2_positive_control.py`（ドックストリング、引数定義、`main`）。`scripts/rebuttal/g1_rescore_behavioral.py` と `g1_rescore_v3_gate.py` の import 文（U0 の有無を確認）。
  - 論文本文 `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` の赤字マーク（読み取りのみ。数え方は後述）。
  - 表ディレクトリ `iclr2027/tables/`、`iclr2027/ICLR_2027/tables/`、`iclr2027/ICLR 2027_JP/tables/` の一覧と、同名ファイルの `cmp`。`iclr2027/ICLR 2027_JP/iclr2027_conference.tex` の `\input` 行と日本語行数（grep）。
- **Skimmed only**（名前、grep、ヘッダだけ。本体は未読）:
  - `scripts/rebuttal/g3_independent_gate.py`、`g4_free_generation.py`、`g5_e4_redesign.py`（ドックストリングと引数定義だけ）。`scripts/rebuttal/` の残り（R 系、U0 系、`g1_common.py`、`g1_env_compare.py`、`g1_select_env_check_ids.py`、`g1_postprocess_*.py`）は名前と grep だけ。`r4_v1_natural_shift.py`、`r5_v1_alignment.py`、`r8_appendix_supplement_tables.py` は出力先の引数だけ。
  - `scripts/summarize_*.py`（5 件）と `scripts/generate_paper_results_tables.py` の出力先（grep）。`scripts/package_submission_code.py` は `iclr2027` の文字列の箇所（68 行目、書き込みかどうかは未確認）。
  - `docs/rebuttal_iclr2027/implementation_plan.md`、`walkthrough.md`（pass 2 の全文読了を引き継ぐ。今回は未再読）。`docs/rebuttal_g2_g5_implementation/` の残り、`docs/rebuttal_g2_batch_aligned_capture/` の残り（名前のみ）、`docs/decision_log.md`（rebuttal 行の件数 25 だけ）。
  - `src/affective_empathy_eval/reanalysis.py`、`scoring_variants.py`（pass 2 の全文読了を引き継ぐ。今回は未再読）と、パッケージの残り（名前のみ）。
  - `scripts/rebuttal/u0_*.py`（名前のみ）、`v3/primary/run_rq1_state_induction.py`（import 先として名前だけ確認）。
  - `behavioral/`、`v1/`、`v2/`、`v3/`、`demo/`、`tests/`（名前と件数）。
- **Left out**（`code-analysis-guide.md` の What to Skip と `.gitignore`）:
  - `.venv/`、`__pycache__/`、`.pytest_cache/`、`.ruff_cache/`、`.git/`、`.coverage`（生成物）。
  - macOS の `._*` と `.DS_Store`（数え方では除外）。
  - `logs/`（未追跡の実行ログ）。`results/raw/`、`results/cache/`、`results/logs/`、`demo/cache/*.npz`、PDF と PNG の中身。
  - `aidlc/`、`.claude/`、`.agents/`、`aidlc.settings.json`（AI-DLC 自身の導入物。ただし `aidlc/spaces/default/intents/` の記録は参照した）。
- **pass 1 の 11 パス**（`src/affective_empathy_eval/run.py`、`likelihood.py`、`demo/app/server.py`、`scripts/rebuttal/u0_gates.py`、`configs/models.yaml`、`pyproject.toml`、`requirements.txt`、`.gitignore`、`README.md`、`AGENTS.md`）は今回は読んでいない。`analyzed.paths` に入れず、`shallow.paths` に置いた。前回の内容は引き継ぎとして明記する。

### 前回（pass 2）の主張の再検証

| pass 2 の主張 | pass 3 での確認 | 結果 |
|---|---|---|
| manifest 50 件、完了 46、失敗 3、status 欠落 1（R6） | `manifest.json` 50 件を読み直した | 一致 |
| 解析ディレクトリ 12、ファイル 392 | `find results/rebuttal -type f`（`._*` 除く）で 392 | 一致 |
| G2 dry-run 5 件（001、002、004、006、007）、いずれも completed | 5 件の manifest と `run.log`（007）で確認 | 一致。dry_007 は完了している（`run.log` の finish は 2026-11-16T16:50:57Z、status completed） |
| `results/rebuttal/` は未追跡、`.gitignore` の対象外 | `git check-ignore` が 0 件（exit 1）。`logs/` も同じ | 一致 |
| 表ディレクトリ 3 系統、`iclr2027/tables/` は 43 件、`ICLR_2027/tables/` は 45 件 | 追跡 43、未追跡 45（`._*` 除く）、`ICLR 2027_JP/tables/` は 43 件 | 一致 |
| 同名 43 件のうち 33 件は内容が異なり、10 件は同一 | `cmp` で 10 件同一、33 件差分、欠落 0 件 | 一致 |
| 論文が読む `\input` は 8 行 | `iclr2027_conference_JP.tex` の有効な `\input` は 3717、3718、3725、5639、5646、7520、9972、10016 の 8 行。9957 行は `%` でコメント化されている | 一致（9957 のコメント化は pass 2 の記録になかった） |
| JP 版の `\input` は 5 件 | `ICLR 2027_JP/iclr2027_conference.tex` の有効な `\input` は 3361、3362、4933、6556、8619 の 5 行 | 一致 |
| 赤字: `{\color{red}` 94 行、`\textcolor{red}` 16 件、計 110 | 下記「赤字マークの数え方」で再計測 | 一致（110）。ただし 101 は再現できない |
| G1 再採点スクリプトは U0 を import しない（pass 2 では未確認） | `scripts/rebuttal/g1_*` の `u0`、`U0` の grep は 0 件。import は `g1_common`、`affective_empathy_eval.*`、`behavioral.primary.run_behavioral_aipsy`（G1-a）、`v3.primary.run_rq1_state_induction`（G1-b、関数内の import）、`affective_empathy_eval.data` と `prompts`（G1-b） | 確認済み。U0 の import はない |
| `summary.json` 28 件、R5 の `summary.json` は約 75 KB | 件数は 28。R5 の実サイズは 89,258 バイト | 件数は一致。R5 のサイズは訂正（89 KB） |
| dirty paths: R 系 9 から 27 件、G 系 20 から 60 件 | 件数の範囲: R 系 9 から 27、G1 系 20 から 31、G2 系 59 から 60 | G 系を分けて訂正（G1 は 20 から 31、G2 は 59 から 60） |
| 作業記録が結果と食い違う（4 件） | 下記「Rebuttal Work Records」で再確認 | 一致（4 件とも確認。詳細は component-inventory.md） |
| `scripts/rebuttal/g1_rescore_*.py` の U0 import（未確認） | 上記のとおり | 解決（U0 の import はない） |

- **赤字マークの数え方（今回の定義）**: 対象は `iclr2027/ICLR_2027/iclr2027_conference_JP.tex`（10,448 行）。`iclr2027_conference_JP_moto.tex` と他の `.tex` には `color{red}` がない。
  - 出現（部分一致 `color{red}`）: 110。内訳は `\color{red}` 94 と `\textcolor{red}` 16。
  - 行数（その行に 1 回以上）: 110。
  - コメント行（先頭が `%`）にある出現: 5（`\textcolor{red}` 4 件は本文ではなく説明文の中。`\color{red}` 1 件）。
  - 有効な（コメントでない）出現: 105 = `{\color{red}` 93 + `\textcolor{red}{` 12。ブレース対応で閉じた `{\color{red}` ブロックは全体で 94、未閉鎖 0。`\textcolor{red}{` ブロックは 12、未閉鎖 0。
  - 101 は、これらのどの定義でも再現できなかった（有効 105、全体 110、ブロック 106（94 + 12）、行 105/110）。101 がどの数え方か不明。論文本文は変更していない。
- **表の入力（`\input`）**: 論文 `iclr2027_conference_JP.tex` は `ICLR_2027/` の中で `tables/` を読む（`iclr2027/ICLR_2027/tables/`）。`iclr2027/tables/` を書く集計スクリプトを再実行しても、論文の表は変わらない（詳細は Technical Debt Signals）。
- **G2 の approval**: 5 件とも `approval.approved_at` は null で、`recorded_at`（承認の記録の時刻）だけが入っている（`kind: dry_run`）。承認の記録の意味は work record 側で扱う（この走査では解釈しない）。

### Packages Found

- `affective_empathy_eval` — 共有ライブラリ（wheel 対象は `src/affective_empathy_eval`） — Python 3.12 — 測定、モデル登録、保存、論文集計、rebuttal 用の再解析（`reanalysis.py`、`scoring_variants.py`）。
- `behavioral`、`v1`、`v2`、`v3` — 実験 Stage（primary、scripts、analysis、legacy） — Python。
- `scripts/` — 本番ラッパ、論文集計、論文表の生成、`scripts/rebuttal/`（30 ファイル。R1–R8、G1–G5、U0 の基盤） — Python と bash。
- `demo/` — 論文のブラウザデモ（標準ライブラリの HTTP サーバ、vanilla JS） — Python と JS。
- `tests/`（`test_*.py` 46 件。`def test_` は静的カウントで 570 件）、`v1/tests/`（5 件、既定の収集対象外）、`v3/tests/`（1 件、既定の収集対象外） — pytest。
- `tools/reporting/`（3 ファイル） — Python（小さな集計）。
- `iclr2027/` — 論文原稿（LaTeX。追跡は `iclr2027/tables/` のみ。`ICLR_2027/` と `ICLR 2027_JP/` は未追跡。`ICLR_2027/iclr2027_conference.tex` は英語版で日本語 0 行、`ICLR 2027_JP/iclr2027_conference.tex` は日本語 1,980 行。両者は `cmp` で別内容）。

### Build System

- **Type**: hatchling（`pyproject.toml` の `[build-system]`）。依存管理は uv（`uv.lock`）。`requirements.txt` は派生ファイル（pass 2 の記録を引き継ぐ。今回は未再読）。
- **Config Files**: `pyproject.toml`、`uv.lock`（作業ツリーで変更あり）、`requirements.txt`、`.python-version`（3.12）、`setup_env.sh`。
- **Build Dependencies**: `affective_empathy_eval` は `src/affective_empathy_eval` を wheel に入れる。Stage とスクリプトは `src/` を `PYTHONPATH` に入れて import する（`run.py` は子プロセスへ注入する。pass 1 の記録）。rebuttal のスクリプトは `sys.path` を操作し、同じディレクトリの兄弟モジュール（`g1_common`、`u0_*`）を import する（`# noqa: E402` を伴う）。G1-b のスクリプトは `v3/primary/run_rq1_state_induction.py` を import する（`scripts/rebuttal/g1_rescore_v3_gate.py` の 443 行と 511 行、`g1_postprocess_v3_gate.py` の 686 行で確認）。

### APIs Discovered

- **CLI（統合）** — `src/affective_empathy_eval/run.py` — `--stage`、`--model-set`、`--family`、`--dry-run`、`--force` など（pass 1 の記録。今回は未再読）。
- **CLI（rebuttal）** — `scripts/rebuttal/*.py` — `add_argument` を持つもの 22 件。
  - G2 の引数（今回読んだ）: `--config`（既定 `configs/rebuttal_g2.yaml`）、`--run-kind {dry_run, production, cpu_test}`（必須）、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--output-root`、`--preflight`。`main` は `--preflight` の報告を出して終了し、`gates.enforce` が拒否すると出力先とモデルの読み込みの前に止まる。
  - G3 は `--phase {discovery, confirmation}` が必須。G4 と G5 は `--run-kind` と `--preflight` を持つ（`g4` に `--phase` はない）。
  - `r4_v1_natural_shift.py` と `r5_v1_alignment.py` は `--paper-table-tex`（既定 `iclr2027/ICLR 2027_JP/tables/v1_internal_sharing_summary.tex`、読み取り）。`r8_appendix_supplement_tables.py` は `--out-dir` が必須（例は `iclr2027/ICLR_2027/tables`）。
- **Python 公開面** — `src/affective_empathy_eval/reanalysis.py`（`ReanalysisRun`、`load_config`、`resolve`、`sha256_file`、`pearson`、`partial_corr`、`bootstrap_corr_ci`、`shuffled_pair_null`、`within_group_permutation_p`、`ci_passes`、`gate_axis_decision`、`h1_criteria`）、`scoring_variants.py`（`ScoreVariant`、`variants_from_config`、`base_scores`、`softmax_last_axis`、`mode_onehot_last_axis`、`variant_probs`、`expected_values`、`flatness_diagnostics`）。pass 2 の読了を引き継ぐ（今回は未再読）。
- **HTTP（デモ、ローカル）** — `demo/app/server.py` — 11 ルート（pass 1 の記録）。外部公開の API ではない。

### Frameworks & Libraries

- PyTorch、transformers、numpy、scipy、pandas、statsmodels、scikit-learn、POT、matplotlib、seaborn、pydantic、pyyaml、python-dotenv、openai（依存に含む。コード側の利用は未確認）。版の値は pass 1 の `uv.lock` 確認の引用（今回は未再確認）。
- rebuttal 固有: `reanalysis.py` と `scoring_variants.py` は `numpy`、`pandas`、`yaml` を使う。`u0_*` 系と G1 系、G2–G5 は `yaml` を使う（`configs/*.yaml` の読み込み）。

### Test Coverage

- **Test Directories**: `tests/`（`testpaths` の既定対象）、`v1/tests/`（既定の収集対象外）、`v3/tests/`（既定の収集対象外。`test_causal_extensions.py` を確認）。
- **Test Modules（rebuttal 関連、名前を確認）**: `test_rebuttal_g1.py`、`test_rebuttal_g1_postprocess.py`、`test_rebuttal_g1b_postprocess.py`、`test_rebuttal_g1b_prep.py`、`test_rebuttal_r2_r3.py`、`test_rebuttal_r2b.py`、`test_rebuttal_r2c.py`、`test_rebuttal_r4_r5.py`、`test_reanalysis.py`、`test_g2_positive_control.py`、`test_g3_independent_gate.py`、`test_g4_free_generation.py`、`test_g5_e4_redesign.py`、`test_u0_*.py`（9 件）、`u0_fixtures.py`。
- **Test Count**: 静的カウント（`def test_` を `tests/test_*.py` で数えた）は 570。pass 1 の約 590 はテスト以外の数え方を含む可能性があり、この値に置き換える。実行していないので、合格数は不明。
- **Test Results**: 未実行。作業記録（`docs/rebuttal_g2_g5_implementation/task.md`）の「全体 623 passed」は記録の引用であり、再実行していない。
- **Coverage Config**: 不在（`[tool.coverage]` なし）。

### Code Quality Indicators

- **Linting**: ruff（`pyproject.toml` の `[tool.ruff]`、line-length 100）。`scripts/rebuttal/` に `# noqa: E402` が多い（`sys.path` 操作後の import）。`docs/rebuttal_g2_g5_implementation/task.md` は `r8_appendix_supplement_tables.py` の E501 13 件を未解決と記録する（記録の引用、今回は未実行）。
- **CI/CD**: 未検出（`.github/`、`Makefile`、`Dockerfile`、`.pre-commit-config.yaml`、`tox.ini`、`noxfile.py` の不在。pass 1 の確認を引用）。
- **Documentation**: 日本語の docstring（目的と方針）、`README.md`、`AGENTS.md`、`CLAUDE.md`、Stage 別 README、`docs/` の作業記録（約 90 ディレクトリ）。rebuttal の作業記録は `docs/rebuttal_*` の 6 ディレクトリと `docs/decision_log.md`（rebuttal 行 25 件）。

### Technical Debt Signals

- **論文表の出力先が 3 系統に分かれている**（intent 上の中心事項）。
  - `iclr2027/tables/`（git 追跡、43 件）。既定の出力先を持つ集計スクリプトが書く。`summarize_behavioral_aipsy.py`、`summarize_behavioral_emobank.py`、`summarize_v1_internal_sharing.py`、`summarize_v2_reorganization.py` は `--out-dir` 未指定時に `<repo-root>/iclr2027/tables` へ書く。`summarize_v3_causal_utilization.py` と `generate_paper_results_tables.py` は既定値に `iclr2027/tables` を持つ。
  - `iclr2027/ICLR_2027/tables/`（未追跡、45 件）。frozen の `iclr2027_conference_JP.tex` が `tables/` として読む（有効な `\input` 8 行）。書くのは `scripts/rebuttal/r8_appendix_supplement_tables.py`（`--out-dir` 必須）のみ。
  - `iclr2027/ICLR 2027_JP/tables/`（未追跡、43 件）。JP 版の `\input`（5 行）が読む。書くスクリプトは見つからなかった（grep の範囲）。`r4` と `r5` の `--paper-table-tex` 既定値はこの系統の `v1_internal_sharing_summary.tex` で、読み取り専用。
  - **結論**: 集計スクリプトを再実行しても、論文が読む `ICLR_2027/tables/` は更新されない。論文の表を変えるには、どの系統を正とするかを決め、その系統の書き出し手段を選ぶ必要がある。
- **赤字マーク**: 上の数え方のとおり。101 は再現できず、ブリーフの定義は不明のまま。
- **結果ディレクトリに dry-run と失敗の記録が混在する**。`g1_scoring/` の合成 dry-run 2 件（名前は本番に見える）、失敗 3 件、G2 の dry-run 5 件。詳細は component-inventory.md の Rebuttal Results Store。
- **G2 の dry-run の数値の扱い**: `g2_qwen_dry_001`（iag-02）と `_002`（iag-03）は batch_aligned 以前の方式で、τ（S2 の許容誤差の実測）は 0.01659（V）と 0.01385（V）。`_004`、`_006`、`_007`（iag-03、batch_aligned、`pad_to` 320、`max_joint_length` 311、`n_checked` 518）は τ = 0.0。`configs/rebuttal_g2.yaml` の `environment_pin`（iag-03、NVIDIA H100 NVL）は 2026-11-17 に決めたもので、`_001` と `_002` はその前の実行。
- **設定が参照する証跡ファイルが存在しない**: `configs/rebuttal_g2.yaml` の `upstream.s2_tolerance` のコメントは `docs/rebuttal_g2_batch_aligned_capture/evidence/reproducibility_006_007.md` を根拠に挙げ、SLURM ジョブ 125991（`_006`）と 125992（`_007`）の一致を書く。`evidence/` の中にそのファイルはない（`aligned_proto.*`、`compare_dry_runs.py`、`pad_diag.*`、`s2_diag.*`、`verify_aligned_real_cpu.*` の 9 ファイルのみ）。根拠の所在を確認する必要がある。
- **作業記録が結果と食い違う（4 件、今回も確認）**: `docs/rebuttal_iclr2027/task.md`（G1–G9 の承認と実施が未チェック）、`docs/rebuttal_g2_batch_aligned_capture/task.md`（`g2_qwen_dry_006` の個別承認が未チェック。結果ディレクトリは存在する）、`docs/rebuttal_r2c_g1b_postprocess/task.md`（G1-b の GPU 本番を未実行とする。`g1b_qwen_001` は completed）、`docs/rebuttal_g2_g5_implementation/pending_and_approvals.md`（`s2_tolerance` と `gn2_criteria` を未確定とする。config は値を持つ）。引用するときは manifest と config を正とする。
- **G3–G5 の上流値は null のまま**: `configs/rebuttal_g3.yaml` の `upstream`（`split_seed` など 9 項目）、`rebuttal_g4.yaml` の `upstream`（4 項目）、`rebuttal_g5.yaml` の `upstream`（`fit_config`、`random_donor_spec`、`p_exploratory_design`、`identity_tolerance`）。`required` によって dry-run と本番は拒否される。G3–G5 には結果ディレクトリがない。
- **未追跡の結果**: `results/rebuttal/` は 105 MB（392 ファイル）、未追跡で `.gitignore` の対象外。コミット前に扱いを決める必要がある。
- **U0 の保護範囲**: `configs/rebuttal_u0.yaml` の `protection.roots` は `results/rebuttal` を含む。`excluded` は intent `261113-rebuttal-g2-g5` を含む。
- **文書の陳腐化**: `docs/rebuttal_iclr2027/implementation_plan.md` の「R1–R7 を実施するか」「G1–G3 を実施するか」は未決のままだが、R1–R7 は実施済み（pass 2 の記録を引き継ぐ）。
- **作業ツリーの未コミット変更**: M 11 件（`likelihood.py`、`run_behavioral_aipsy.py`、`v3/primary/run_rq1_state_induction.py`、`pyproject.toml`、`uv.lock`、`.gitignore`、`docs/decision_log.md`、`summarize_*.py` 3 件、`src/.../__pycache__/likelihood.cpython-312.pyc`）。HEAD だけでは rebuttal の結果を再現できない（manifest の `git_dirty_paths` が 9 から 60 件）。
- **依存の不整合**（pass 1 の記録を引き継ぐ）: `requirements.txt` に `statsmodels`、`tqdm`、`pytest-cov` がない。

## Handoff Summary

- **Intent-relevant finding**:
  1. **論文が読む表は `iclr2027/ICLR_2027/tables/` の 1 系統だけで、集計スクリプトの再実行では更新されない**。`iclr2027_conference_JP.tex` の有効な `\input` は 3717、3718、3725、5639、5646、7520、9972、10016 の 8 行（根拠: 当該 tex の grep。書き出し先は各スクリプトの既定値と `r8_appendix_supplement_tables.py` の `--out-dir`）。同名 43 件のうち 33 件は内容が違う（`cmp`）。
  2. **赤字マーク（`{\color{red}`、`\textcolor{red}`）は、有効なものが 105 個（`{\color{red}` 93 と `\textcolor{red}{` 12）、コメント内の説明文が 5 個**。合計の出現は 110 で、pass 2 の 94 と 16 を再現した。ブリーフの 101 は再現できなかった。
  3. **rebuttal の結果は 12 解析ディレクトリ、50 manifest（completed 46、failed 3、status 欠落 1）**。G2 の dry-run は 5 件（τ = 0.01659、0.01385、0、0、0）。G3、G4、G5 は結果がない。
  4. **G2 の `s2_tolerance: 0.0` と `gn2_criteria` は 2026-11-17 に設定されたが、根拠として挙げた証跡ファイルが `evidence/` にない**（上の Technical Debt Signals を参照）。
- **Risks / follow-up**:
  1. 論文の表を変える場合は、`ICLR_2027/tables/` を書く `r8_appendix_supplement_tables.py` を使うか、`iclr2027/tables/` 系を別途決めて使うかを先に決める必要がある。現状の 33 件の差分は、どちらが正しいかを示していない。
  2. `results/rebuttal/`（105 MB、未追跡）と `logs/` は `.gitignore` の対象外。コミット前に扱いを決める必要がある。
  3. 作業記録 4 件は結果と食い違う（上記）。引用するときは manifest と config を正とする。
  4. 論文の数値への影響は確認していない（結果と論文本文の対応は読んでいない）。
  5. dry-run と失敗の run は、解釈の対象にしない（component-inventory.md の Rebuttal Results Store の表を参照）。
  6. 深さの限界: `scripts/rebuttal/` の本体（G3–G5 と U0 の大部分）、`rebuttal_draft.md` の本文、`summary.json` の中身、`reanalysis.py` と `scoring_variants.py` は今回未読。pass 2 の記録の引用として残す。
  7. 終了時の確認（走査の末尾、`git status --short` と `codekb-snapshot` の読み取り）: 作業ツリーは 60 件（M 11、?? 49）、HEAD は `bb1560c`、`source_fingerprint` は `git:cacdd3f84e24928b7acf6f005363dedee1b7fc23` のまま変わらない（開始時、中間、終了時の 3 回で同一）。凍結原稿の 2 件のハッシュは開始時と同じ（`1664d882…` と `6985c466…`）。`codekb-scope-diff --check` は VALID（21 analyzed、5 components、68 shallow、fingerprint 一致）。変更は検出されなかった。
