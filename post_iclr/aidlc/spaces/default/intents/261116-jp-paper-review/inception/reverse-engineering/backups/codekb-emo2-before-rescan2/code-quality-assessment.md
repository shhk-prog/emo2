# Code Quality Assessment

評価は 3 段階（good / fair / poor）。根拠が取れなかった項目は「未評価」とし、評価を埋めない。

## 1. 評価の一覧

| 観点 | 評価 | 根拠 |
|---|---|---|
| 命名の明確さ | good | モジュール、関数、変数は目的を表す。docstring は日本語で目的と方針を書く（`run.py`、`reanalysis.py`、`u0_gates.py`） |
| 関数の大きさ | 未評価 | 関数長は計測していない。ファイル単位では次の 2 の大きいファイルを参照 |
| エラー処理 | fair | 失敗の拒否は明示的（未知 family の `KeyError`、`GateError`、revision 未指定の `ValueError`）。一方、rebuttal 側は `except Exception` で記録して続行する箇所が複数あり、注釈付きだが失敗の扱いが一様でない（`u0_runs.py`、`g1_common.py`、`g1_rescore_*.py`） |
| テストの有無 | fair | `tests/` に約 590 関数（静的カウント）。尤度、モデル登録、保存、統計、rebuttal の各ゲートを覆う。一方、`v1/tests`（5 件）と `v3/tests`（1 件）は既定の pytest 収集に入らず、CLAUDE.md の記述とも食い違う。カバレッジの設定はない |
| 重複 | poor | 論文表の出力先が二系統（`iclr2027/tables/` と `iclr2027/ICLR_2027/tables/`）。`behavioral/analysis/summarize_*` と `scripts/summarize_*` が並存。stage の `build_paper_summary.py` と集計スクリプトの役割が重なる |
| 不要コード | fair | `legacy/`、`src_legacy/`、`archive/` が残る。追跡されたバイトコード（`.pyc` 32 件）も残る。`scratch/` は一時スクリプト |

## 2. 大きなファイル（500 行超、複数責務の疑い）

| ファイル | 行数 | 所見 |
|---|---|---|
| `v1/primary/run_phase_c.py` | 1837 | 因果パッチ、交換可能性、集計を含む可能性が高い。分割の候補 |
| `v3/primary/run_confirmatory_replication.py` | 1587 | 確証的再現の全判定を 1 ファイルに持つ |
| `v1/primary/run_phase_a.py` | 1339 | decodability と幾何 |
| `v2/primary/run_rq3_causal_map.py` | 1222 | 因果マップ |
| `v3/primary/run_rq1_state_induction.py` | 1157 | gate の判定を含む |
| `v2/primary/run_rq4_recovery_patching.py` | 1019 | 回復パッチ |
| `v3/primary/run_rq3_path_mediation.py` | 1033 | 媒介分析 |
| `likelihood.py` | 710 | 尤度と分布距離 |
| `demo/app/experiments.py` | 681 | デモのフル実験管理 |
| `behavioral/primary/run_behavioral_emobank.py` | 666 | 行動の測定 |

## 3. 技術的負債のシグナル

- TODO、FIXME、HACK: 走査したソース（`src/`、`scripts/`、各 stage の `primary/`、`demo/app/`、`demo/scripts/`）では 0 件。
- lint 抑制: `# noqa: E402`（`sys.path` 操作後の import）が `scripts/rebuttal/` を中心に多数。`# type: ignore` は stage スクリプトの任意依存 import に付く。
- 直書き: モデル ID が `configs/models.yaml` 以外にある（`scripts/run_candidate_space_sensitivity.py:267`、`scripts/rebuttal/g1_select_env_check_ids.py:47`、`models/registry.py` の静的表）。AGENTS.md の規則に反する。
- 絶対パス: `/mnt/` の直書きは `scripts/package_submission_code.py` の走査ルートのみ（意図的）。
- 認証情報らしき文字列: 走査範囲では見つからなかった。

## 4. CI/CD と静的検査

- CI/CD: なし。`.github/`、`Makefile`、`Dockerfile`、`.pre-commit-config.yaml` は不在。
- 静的検査: ruff の設定あり（line-length 100、select E、F、I、UP、N）。実行結果は今回確認していない（本走査はテストと lint を実行していない）。
- 型: 型ヒントは広く使われるが、型検査器の設定はない。

## 5. 文書

- ルート `README.md`、`AGENTS.md`、`CLAUDE.md`、Stage ごとの `README.md` がある。
- `docs/` に作業記録が約 90 ディレクトリ。`docs/decision_log.md` に仕様変更を記録する運用。
- 文書間の食い違い: `CLAUDE.md` の `v3/tests` の記述（前述）。

## 6. 総合所見

研究の測定プロトコルと結果の追跡（追記専用、manifest、pinned revision）は、実験コードとして丁寧に設計されている。一方、Stage スクリプトの肥大化、論文表の出力先の分裂、モデル ID の直書き、テストの収集範囲の狭さが、再現性と保守の主な課題である。
