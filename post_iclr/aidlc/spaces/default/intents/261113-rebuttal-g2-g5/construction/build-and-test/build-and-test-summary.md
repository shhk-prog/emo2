# Build and Test Summary: G2〜G5(U0〜U4)

## 全体の状況

- ビルド: 新規コードは import でき、新規ファイルの ruff は合格。ディレクトリ全体の `ruff check` は既存の別作業のファイルで不合格(今回の変更とは分離して記録)。
- テスト: 全体 629 passed、3 deselected(既存の slow マーク)。新規 288 件合格。回帰なし。
- カバレッジ: 新規コードは全モジュール 80% 以上(最小 82%)。
- 実機(GPU): **未検証**。

## テスト種別

単体(Unit ごと、`unit-test-instructions.md`)、統合(`integration-test-instructions.md`、CLI の cpu_test)。性能・セキュリティは、該当する NFR の測定目標がないため作成しない(Standard)。

## カバレッジの期待

各 Unit・各モジュールで 80% 以上(NFR4.2。新規コードに対して)。基準は下げていない。

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| NFR4.1a | u0 `security-requirements.md` NFR4.1 | 全体の `pytest -q` が合格し、基線(341 passed、3 deselected)に回帰がない | 629 passed、3 deselected。回帰なし | `test-results.md` Unit tests | build-and-test | Met |
| NFR4.1b | 同 NFR4.1(`ruff check`、`ruff format --check`) | 検証コマンドの `ruff check` が合格 | 新規 27 ファイルは合格。`scripts/rebuttal` 全体は既存の `r8_appendix_supplement_tables.py` の E501 13 件で不合格 | `test-results.md` Build | build-and-test(原因は今回の範囲外の既存ファイル。修正は別作業) | Not Met |
| NFR4.2 | 同 NFR4.2 | 新規コードの行カバレッジ 80% 以上 | 全モジュール 82〜99%(最小 u0_model 82%) | `test-results.md` Coverage | build-and-test | Met |
| NFR4.3〜4.6 | 同 | テスト分類、manifest・run_id・config・承認ゲートの検証 | 各 `tests/test_u0_*.py`、`tests/test_g*.py` で合格 | `test-results.md` | build-and-test | Met |
| CI-1 | Testing Contract「CI で実行」 | — | — | — | — | N/A(plan が CI Pipeline を実行しない) |
| GPU-1 | 実機のモデルの経路(`u0_model.HFEngine`、GPU)での動作 | dry-run が実機で完走し、manifest が検証に通る | 未実行(GPU 不許可) | なし | ユーザーの個別承認による dry-run(この plan の後続 stage にはない) | **Unverified** |

## 準備状況

- build-ready: はい(新規コード)。
- test-ready: はい(CPU)。
- GPU 実行の準備: G2 dry-run は、`--device`、承認参照、srun があれば起動できる。G3〜G5 は未確定の値の決定が先。
- deployment-ready: 該当しない。

## 未コミット依存の完全再現に必要な差分保存(提案。コミットはしていない)

実機の経路は `likelihood.py` の `raw_recorder`(未コミット、30 行)に依存する。manifest はファイルのハッシュと `git diff HEAD` のハッシュを記録するが、HEAD からの差分そのものは残らない。再現の方法の案:

1. **推奨: 依存の変更だけを別コミット**にする(あなたが実行)。`git add src/affective_empathy_eval/likelihood.py` を単独でコミットすれば、`git_sha` と一致する。ただし `likelihood.py` の差分は `raw_recorder` のみ(30 行)であることを確認済み。他の未コミット変更(`decision_log.md`、JP 側ほか)は混ぜない。
2. 暫定: 保存済みのパッチ `docs/rebuttal_g2_g5_implementation/uncommitted_dependency_snapshot/likelihood.py.patch`(SHA-256 `b9edc95d…`)と HEAD `bb1560c` の組で、`git apply` により再現できる。各 run の manifest の `code_files` の `likelihood.py` の SHA-256(`0103909c…` と一致するはず)で照合する。
3. 各 run の manifest の `uncommitted_code_dependencies` に、未コミットの依存が自動で記録される。

## 既知の制限・残る項目

- 実機 GPU は未検証(GPU-1)。最初の dry-run が初の確認。
- NFR4.1b: 既存ファイルの ruff エラー 13 件(今回の範囲外)。
- 科学的判断の確認待ち(`pending_and_approvals.md` の 3)と、config の未確定値は、確定していない。
