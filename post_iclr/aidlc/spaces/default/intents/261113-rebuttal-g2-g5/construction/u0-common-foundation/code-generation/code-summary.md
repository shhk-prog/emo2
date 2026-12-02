# Code Summary: U0 共通基盤(と、一括実装の G2〜G5)

2026-11-16 に、承認済みの一括実装計画(`docs/rebuttal_g2_g5_implementation/implementation_plan.md`)に従って実装した。承認: 計画の承認、NFR4.12 の改訂と C6 への `sensitivity_limited` の追加の承認、現在の U0 計画の版での実装(2026-11-16 の承認)。GPU は実行していない。

## 作成したファイル

| 区分 | ファイル |
|---|---|
| config | `configs/rebuttal_u0.yaml`、`configs/rebuttal_g2.yaml`〜`rebuttal_g5.yaml` |
| 共通(U0) | `scripts/rebuttal/u0_records.py`、`u0_runs.py`、`u0_protection.py`、`u0_split.py`、`u0_gates.py`、`u0_stats.py` |
| 共通(追加) | `scripts/rebuttal/u0_config.py`(4 セクションと pending の検査)、`u0_model.py`(固定 revision のモデル、RQ1 と同じ分割、活性の捕捉・置換、生成段階の位置)、`u0_synthetic.py`(cpu_test 用の合成世界) |
| 実験 | `scripts/rebuttal/g2_positive_control.py`、`g3_independent_gate.py`、`g4_free_generation.py`、`g5_e4_redesign.py` |
| テスト | `tests/test_u0_{records,runs,protection,split,gates,stats,config,model}.py`、`tests/test_g{2,3,4,5}_*.py`、`tests/u0_fixtures.py`、`tests/conftest.py` |
| 文書 | `docs/rebuttal_g2_g5_implementation/`(承認の原資料の確認、実装計画、GPU 実行コマンド、未確定設定と承認の一覧、作業記録) |

## 変更していないもの

既存のファイル、結果、未コミットの変更。`pyproject.toml` と `uv.lock`(`pytest-cov` は承認済みで導入済みのまま)。`git status` の追跡ファイルの変更は、実装前と同じ(`.gitignore`、`behavioral/primary/run_behavioral_aipsy.py`、`docs/decision_log.md`、`pyproject.toml`、`scripts/summarize_*.py`、`src/affective_empathy_eval/likelihood.py` と pyc、`uv.lock`、`v3/primary/run_rq1_state_induction.py`)。`docs/decision_log.md` は編集していない。反映の文面案は下にある。

## 各層(test-after のステップ)

- データモデル: `u0_records.py`。テスト: `test_u0_records.py`。
- 保存・データアクセス: `u0_runs.py`、`u0_protection.py`。テスト: `test_u0_runs.py`、`test_u0_protection.py`。
- ビジネスロジック A: `u0_split.py`、`u0_gates.py`(`u0_config.py` を含む)。テスト: `test_u0_split.py`、`test_u0_gates.py`、`test_u0_config.py`。
- ビジネスロジック B: `u0_stats.py`。テスト: `test_u0_stats.py`。
- モデルの窓口と合成世界: `u0_model.py`、`u0_synthetic.py`。テスト: `test_u0_model.py`。
- API / endpoint、Frontend: 該当なし(U0 はライブラリ。実験の入口は各スクリプトの CLI)。

## 検証の結果(2026-11-16)

| 項目 | 結果 |
|---|---|
| 新規テスト | 282 件が合格(U0 共通 140、G2 19、G3 39、G4 41、G5 43) |
| 全体の `pytest -q` | 623 passed、3 deselected(実装前の基線 341 passed、3 deselected + 新規 282) |
| 新規コードの行カバレッジ | 93%(各モジュール 82% 以上)。測定コマンドは `unit-test-instructions.md` と同じ。データは `scratch/g2g5_cov/` |
| 新規 27 ファイルの `ruff check`、`ruff format --check` | 合格 |
| 承認済みの検証コマンドの `ruff check` | `scripts/rebuttal/r8_appendix_supplement_tables.py`(別の作業のファイル)の 13 件の E501 で不合格。今回の追加分は合格 |
| `raw_recorder=None` の回帰 | `tests/test_rebuttal_g1.py`、`tests/test_rebuttal_g1b_prep.py`、`tests/test_likelihood.py` は変更せずに合格 |
| 各実験の CLI(cpu_test) | G2、G3(discovery、confirmation)、G4、G5 が最後まで通り、manifest が検証に通り、保護の前後比較は変化なし |
| 実機のモデル | **未実行**(GPU 不許可)。実機の経路は dry-run で最初に確認する |

## 計画との差

- 承認済みの統合計画で追加したモジュール(`u0_config.py`、`u0_model.py`、`u0_synthetic.py`)と、`tests/conftest.py`(`scripts/rebuttal` を import できるようにするだけ)を加えた。
- NFR4.12 の改訂(承認済み)に従い、H2、H3、U1-O1 の未解決は、実装を止めず、config の `pending` と、dry-run・本番の起動拒否で管理している。
- 実装時に決めた細部は `docs/rebuttal_g2_g5_implementation/pending_and_approvals.md` の 3 に一覧している。

## `docs/decision_log.md` への反映の文面案(編集はしていない)

2026-11-16: G2〜G5 の一括実装を完了した(GPU 未実行)。確認的判定は復活させていない。未確定値は config の pending で管理し、dry-run と本番の起動時に拒否する。G3 の pre_V / pre_A では topic TVD を評価しない(prompt_end でだけ定義されるため)。仕様に細部がなかった実装上の選択は `docs/rebuttal_g2_g5_implementation/pending_and_approvals.md` の 3 に記録。
