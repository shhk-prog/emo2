# walkthrough: 書式変更の復元結果

## 復元
- 対象: tests/run_all_v3_dryruns.py と tests/test_*.py 20本、計21ファイル（一覧は docs/acceptance_experiment_plan/restore_backup/target_files.txt）。
- 事前に差分（+532/-261 行）を tests_format_changes.patch に保存。復元を取り消すには `git apply docs/acceptance_experiment_plan/restore_backup/tests_format_changes.patch`。
- 全21ファイルで ast.dump が HEAD と一致 → 差分は書式のみで、テスト内容の変更は失われていない。
- 復元後、tests/ の追跡済み変更はなし。他の変更ファイル11件（.gitignore, configs/models.yaml, docs/decision_log.md, pyproject.toml, uv.lock, likelihood.py ほか）、未追跡の G6 関連、results/ は未変更。

## 検証
- `python -m pytest -q`: 878 passed, 1 skipped, 3 deselected（slow）, 5 warnings（statsmodels の収束警告のみ）, 181秒。
- `ruff check`（復元した21ファイル）: 184件。HEAD と同一ファイルなので既存の指摘（I001, N806, UP015, E741 など）であり、今回の復旧で増減していない。
- `ruff format --check`（同21ファイル）: 21件が整形対象。HEAD の状態がそもそも ruff format 非準拠で、今回の誤整形はこれを揃えようとした結果。リポジトリ全体でも 319 ファイルが同様で、全体 `ruff check` は 7701 件。いずれも既存。
- 変更中の非テスト6ファイルの ruff check 件数（現在 / HEAD）: run_behavioral_aipsy 21/21, likelihood 18/18, run_rq1_state_induction 111/111, summarize_behavioral_aipsy 68/65, summarize_v1_internal_sharing 71/69, summarize_v3_causal_utilization 66/58。後ろ3つは HEAD より多く、今回の作業（復元）とは無関係の先行変更による増加。未対応。

## レビュー状況
- Code Generation の第二者レビュー（aidlc-architecture-reviewer-agent、reviewer_max_iterations: 2）は **未実施**。レビュー依頼も判定も記録していない。
- レビュー設定は変更していない（Review Override は空のまま）。
