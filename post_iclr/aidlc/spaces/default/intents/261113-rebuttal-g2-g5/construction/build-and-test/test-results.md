# Test Results: G2〜G5(2026-11-16)

## 最終記録と承認の経緯(2026-11-16)

- 最終結果: pytest 629 passed、3 deselected。新規コードの行カバレッジは全モジュール 80% 以上(最小 82%)。トレーサビリティは PASS(ID 31 件、未カバーなし)。
- 全体の `ruff check` の E501 13 件(既存の `r8_appendix_supplement_tables.py` に起因)は **Accept Failure**(既知の未達事項)。検証自体は PASS に変更していない(NFR4.1b は Not Met のまま)。
- 実機 GPU の経路は **Unverified** のまま。G2 の dry-run で検証する。
- 承認の経緯(日時を区別する):
  1. Build and Test の失敗の扱いについての質問に、あなたが「Accept failure」と答えた(質問への回答。メッセージ ID 2eb1e71d)。この記録は私の判断ではなく、その回答に基づく。
  2. その後、あなたが Build and Test stage の完了を承認し、上記の Accept Failure を改めて明示した(メッセージ ID 65099b43)。これは 1. とは別の、後の承認。
- 科学的未決事項は pending のまま。この承認は GPU 実行、科学的パラメータの確定、Git コミットを含まない。

## Build

| 確認 | 結果 |
|---|---|
| 新規モジュールの import | 成功 |
| `ruff check`(新規 27 ファイル) | 合格 |
| `ruff format --check`(新規 27 ファイル) | 合格 |
| `ruff check scripts/rebuttal tests`(承認済み検証コマンドの対象を含むディレクトリ全体) | **不合格**。`r8_appendix_supplement_tables.py`(別作業の既存ファイル。JP 側)の E501 13 件。`tests/` の既存ファイルにも多数のエラーがあり、いずれも今回の変更ではない。新規ファイルのエラーは 0 件 |

既存ファイルは修正していない。この不合格は合格扱いにしない。

## Unit tests

| コマンド | 結果 |
|---|---|
| `python -m pytest -q`(全体) | **629 passed、3 deselected**(開始時の基線 341 passed、3 deselected。回帰なし。新規は 288 件) |
| 新規のみ `tests/test_u0_*.py tests/test_g[2-5]_*.py` | 288 passed |
| 除外の 3 件(`-m 'not slow'` による。`pyproject.toml` の `addopts`) | `tests/test_likelihood.py::test_canonicalize_all_candidates_strict_prefix_real_tokenizer`、`tests/test_production_entrypoints.py::test_all_dispatched_commands_argparse_compatibility`、`tests/test_rebuttal_g1_postprocess.py::test_generalized_postprocess_reproduces_qwen_base_002`。いずれも既存の `slow` マークのテストで、実トークナイザや実結果を要する。今回は実行していない(基線も同じ 3 件) |

## Coverage(新規コード。測定コマンド: `pytest -q tests/test_u0_*.py tests/test_g[2-5]_*.py --cov=scripts/rebuttal --cov-report=term`)

| モジュール | 行カバレッジ |
|---|---|
| g2_positive_control | 90% |
| g3_independent_gate | 94% |
| g4_free_generation | 95% |
| g5_e4_redesign | 94% |
| u0_config / u0_gates / u0_protection / u0_records | 98% / 95% / 92% / 85% |
| u0_runs / u0_split / u0_stats / u0_synthetic / u0_model | 92% / 99% / 99% / 95% / **82%(最小)** |

全モジュールが 80% 以上。`--cov=scripts/rebuttal` の TOTAL(47%)には既存の別作業のスクリプト(g1、r1〜r8)が含まれ、新規コードの値ではない。

## 実機(GPU)

**未検証。** CPU・合成エンジンのテストの合格は、実機のモデルの検証ではない。`u0_model.HFEngine` と GPU の経路は、一度も実行していない。

## 既存資産の保護

`git status` の追跡ファイルの変更は開始時と同じ 11 件。新規コードのみ追加(`configs/`、`scripts/rebuttal/u0_*`・`g[2-5]_*`、`tests/`、`docs/rebuttal_g2_g5_implementation/`)。`results/`、`v1/results/cache`、`demo/cache` に書き込みなし。各実験の cpu_test の保護の前後比較は変化なし。

## 未コミット依存の再現(`raw_recorder`)

`src/affective_empathy_eval/likelihood.py` の未コミット差分(30 行、`raw_recorder`)に実機の経路が依存する。差分のパッチと SHA-256 を `docs/rebuttal_g2_g5_implementation/uncommitted_dependency_snapshot/` に保存した(HEAD は `bb1560c`、`likelihood.py` の SHA-256 は `0103909c…`)。コミットはしていない。提案は `build-and-test-summary.md`。
