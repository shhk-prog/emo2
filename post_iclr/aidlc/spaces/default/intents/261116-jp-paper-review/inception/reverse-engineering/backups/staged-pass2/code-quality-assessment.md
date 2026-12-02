# Code Quality Assessment

評価は 3 段階（good / fair / poor）。根拠が取れなかった項目は「未評価」とし、評価を埋めない。

## 1. 評価の一覧

| 観点 | 評価 | 根拠 |
|---|---|---|
| 命名の明確さ | good | モジュール、関数、変数は目的を表す。docstring は日本語で目的と方針を書く（`run.py`、`reanalysis.py`、`scoring_variants.py`、`u0_gates.py`）。今回読んだ `reanalysis.py` と `scoring_variants.py` は関数名と引数名が役割を表す |
| 関数の大きさ | 未評価 | 関数長は計測していない。ファイル単位では次の 2 の大きいファイルを参照。`reanalysis.py` と `scoring_variants.py` の関数は、目視では短い（純関数が中心） |
| エラー処理 | fair | 拒否は明示的（未知 family の `KeyError`、`GateError`、revision 未指定の `ValueError`、`FileExistsError` による上書き拒否、`ReanalysisRun.__exit__` による failed の記録）。一方、rebuttal 側は `except Exception` で記録して続行する箇所が複数あり、注釈付きだが失敗の扱いが一様でない（`u0_runs.py`、`g1_common.py`、`g1_rescore_*.py`。pass 1） |
| テストの有無 | fair | `tests/` の約 590 関数（静的カウント、pass 1）。rebuttal 関連は約 22 モジュール。`v1/tests`（5 件）と `v3/tests`（1 件）は既定の pytest 収集に入らず、CLAUDE.md の記述とも食い違う。カバレッジの設定はない。今回テストは実行していない（記録の引用では、全体 623 passed） |
| 重複 | poor | 論文表の出力先が三系統（`iclr2027/tables/`、`iclr2027/ICLR_2027/tables/`、`iclr2027/ICLR 2027_JP/tables/`）。同名 43 件のうち 33 件は内容が違う。`behavioral/analysis/summarize_*` と `scripts/summarize_*` が並存。rebuttal の G1 後処理（`g1_postprocess_behavioral.py` 1064 行、`g1_postprocess_v3_gate.py` 934 行）は、再採点の補助（`g1_common.py`）と処理が重なる可能性がある（未確認） |
| 不要コード | fair | `legacy/`、`src_legacy/`、`archive/` が残る。追跡されたバイトコード（`.pyc`）も残る。`scratch/` は一時スクリプト。rebuttal の dry-run の合成結果（`20261112T…`）と失敗の run（`g1_smoke_001`、`_002`、`g1_env_qwen_base_iag03_001`）も残す（追記専用の方針による。解釈の対象にしない） |
| 文書の整合 | poor | 作業記録（`task.md` 3 件、`pending_and_approvals.md`）が、結果や config と食い違う（`developer-scan.md` の「文書の陳腐化」）。`implementation_plan.md` は R1–R7 を未決のまま残す |

## 2. 大きなファイル（500 行超、複数責務の疑い）

| ファイル | 行数 | 所見 |
|---|---|---|
| `v1/primary/run_phase_c.py` | 1837 | 因果パッチ、交換可能性、集計を含む可能性が高い。分割の候補（pass 1） |
| `v3/primary/run_confirmatory_replication.py` | 1587 | 確証的再現の全判定を 1 ファイルに持つ（pass 1） |
| `scripts/rebuttal/g3_independent_gate.py` | 1369 | discovery と confirmation の 2 段階、gate 判定、統計。単一ファイルに責務が集まる（今回の行数確認） |
| `v1/primary/run_phase_a.py` | 1339 | decodability と幾何（pass 1） |
| `scripts/rebuttal/g5_e4_redesign.py` | 1141 | 整列、置換、陽性対照、統計（今回の行数確認） |
| `v2/primary/run_rq3_causal_map.py` | 1222 | 因果マップ（pass 1） |
| `v3/primary/run_rq1_state_induction.py` | 1157 | gate の判定を含む（pass 1）。作業ツリーで未コミットの変更（+116/−17） |
| `scripts/rebuttal/g1_postprocess_behavioral.py` | 1064 | G1-a の後処理。集計と検査（今回の行数確認） |
| `scripts/rebuttal/g2_positive_control.py` | 1024 | G2 の本体（今回の行数確認） |
| `v3/primary/run_rq3_path_mediation.py` | 1033 | 媒介分析（pass 1） |
| `v2/primary/run_rq4_recovery_patching.py` | 1019 | 回復パッチ（pass 1） |
| `scripts/rebuttal/u0_model.py` | 734 | 固定 revision の読込、分割、捕捉と置換（今回の行数確認） |
| `likelihood.py` | 710 | 尤度と分布距離（pass 1） |
| `demo/app/experiments.py` | 681 | デモのフル実験管理（pass 1） |

## 3. 技術的負債のシグナル

- TODO、FIXME、HACK: 走査したソース（`src/`、`scripts/`、各 stage の `primary/`、`demo/app/`、`demo/scripts/`）では 0 件（pass 1）。`scripts/rebuttal/` の TODO は今回 grep していない。
- lint 抑制: `# noqa: E402`（`sys.path` 操作後の import）が `scripts/rebuttal/` を中心に多数。`# type: ignore` は stage スクリプトの任意依存 import に付く（pass 1）。`scripts/` で 36 件、`tests/` で 18 件（前回の数。種別は未分類）。
- 直書き: モデル ID が `configs/models.yaml` 以外にある（`scripts/run_candidate_space_sensitivity.py:267`、`scripts/rebuttal/g1_select_env_check_ids.py:47`（`MODEL_ID = "Qwen/Qwen2.5-1.5B"`）、`models/registry.py` の静的表）。`AGENTS.md` の規則に反する（pass 1。今回 `scripts/rebuttal/g1_select_env_check_ids.py` の行は未再確認）。
- 絶対パス: `/mnt/` の直書きは `scripts/package_submission_code.py` の走査ルートのみ（pass 1）。
- 認証情報らしき文字列: 走査範囲では見つからなかった（pass 1）。

## 4. rebuttal の検証と再現性（今回確認）

- **manifest の完全性**: 50 件中、`status` と `error` がない `r6_corrections` の 1 件を除き、49 件に `status` がある（completed 46、failed 3）。失敗の 3 件は残っている（`g1_smoke_001`、`g1_smoke_002`、`g1_env_qwen_base_iag03_001`）。
- **再現の検査**: R2 の `summary.json` は保存値との一致（`reproduction.all_r_match: true`、最大差 1.3e-15）。R2b、R2c、G1-b の後処理は `all_checks_passed: true`（`g1b_post_qwen_001`、58 テスト行、`reproducibility_verified_against_same_run_rq1_results: true`）。`g1_post_qwen_base_003` は `runtime_environment_recorded` で不合格（残す）。
- **変換の追跡**: `g1_post_qwen_base_001` は変換名が重複したため無効（残す）。`_002` が正式（`decision_log.md` の 2026-11-13 の行）。
- **dry-run の混在**: `g1_scoring/20261112T131503Z_…`、`20261112T131538Z_…` は `dry_run: true` の合成記録。名前は本番に見えるため、解釈の対象にしない。
- **時刻の異常**: R1 の `replicate_1.completed_at` が 2026-09-21 で、実行日（2026-11-12）より前。R6 の summary の「基準は 2026-09-25 に導入、replication の完了は 2026-09-21」も同様。`walkthrough.md` は NFS サーバの時刻がホストより約 18 分遅れると記す（日単位の差には影響しないとする）。日付の正誤は未確認。
- **作業ツリーの変更**: manifest の `git_dirty_paths` は R 系で 9–27 件、G 系で 20–60 件。コードが run 時点と同じかは、ファイルの更新時刻からは確認できない（`component-inventory.md` の既知の注意点を参照）。

## 5. CI/CD と静的検査

- CI/CD: なし。`.github/`、`Makefile`、`Dockerfile`、`.pre-commit-config.yaml` は不在（pass 1）。
- 静的検査: ruff の設定あり（line-length 100、select E、F、I、UP、N）。今回は実行していない。作業記録は `scripts/rebuttal/r8_appendix_supplement_tables.py` の E501 13 件を未解決と記録する（記録の引用）。
- 型: 型ヒントは広く使われるが、型検査器の設定はない（pass 1）。

## 6. 文書

- ルート `README.md`、`AGENTS.md`、`CLAUDE.md`、Stage ごとの `README.md` がある（pass 1）。
- `docs/` に作業記録が約 90 ディレクトリ。`docs/decision_log.md` に仕様変更を記録する運用（rebuttal の行は 2026-11-12 から 11-14 に約 25 行）。
- 文書間の食い違い: `CLAUDE.md` の `v3/tests` の記述（前述）。rebuttal の作業記録（前述）。
- rebuttal の草稿 `rebuttal_draft.md`（1421 行、233 KB）は、査読者ごとの草案、G1 の英文案、OpenReview 用の英文を含む。本文は今回未読。

## 7. 総合所見

研究の測定プロトコルと結果の追跡（追記専用、manifest、pinned revision、失敗の残存）は、実験コードとして丁寧に設計されている。`ReanalysisRun` は上書きと入力の書き換えを拒否し、例外で終わった run も記録する。

一方、論文表の出力先の分裂（三系統）、Stage スクリプトと rebuttal スクリプトの肥大化、モデル ID の直書き、テストの収集範囲の狭さ、作業記録と結果の食い違いが、再現性と保守の主な課題である。rebuttal の結果は、manifest と `summary.json` を正として引用し、作業記録は引用の根拠にしない。
