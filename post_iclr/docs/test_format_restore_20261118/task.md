# task: 誤って書式変更された既存テスト21ファイルの復元

- [x] 差分を保存（docs/acceptance_experiment_plan/restore_backup/tests_format_changes.patch、対象一覧 target_files.txt）
- [x] 21ファイルすべてで AST が HEAD と一致することを確認（実質変更なし、書式のみ）
- [x] 対象21ファイルのみ HEAD へ復元（git restore --source=HEAD --worktree）
- [x] pytest 再実行
- [x] ruff 再実行（対象範囲）
- [x] Code Generation 第二者レビューは「未実施」と記録
- [ ] 第二者レビュー（人手レビューまたは監査可能な例外承認）— 未実施・要判断
- GPU 実行・SLURM 投入: 行っていない
