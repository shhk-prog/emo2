# Code Structure

## 全体の配置

リポジトリ直下は次のとおり（`.gitignore` と AI-DLC 導入物を除く）。

```text
emo2/
├── src/affective_empathy_eval/   共有ライブラリ（約 7,300 行、pass 1 の値）
│   ├── run.py, likelihood.py, io.py, manifests.py, statistics.py, ...
│   ├── models/                   registry.py, adapters.py, hooks.py
│   ├── paper_summary/            schema.py（19 列）, common.py
│   └── reanalysis.py, scoring_variants.py   rebuttal 用（未追跡）
├── behavioral/  v1/  v2/  v3/    Stage ごとの primary/、scripts/、analysis/、docs/
├── scripts/                      本番ラッパ、論文集計、論文表の生成
│   └── rebuttal/                 rebuttal の R 系、G 系、U0 共通基盤（30 ファイル、未追跡）
├── tests/  v1/tests/  v3/tests/  pytest（testpaths は tests のみ）
├── configs/                      models.yaml、v1/v2/v3_experiments.yaml、scale_validation.yaml、rebuttal_*.yaml（未追跡）
├── demo/                         app/（HTTP）、scripts/、web/（画面）、configs/、cache/、data/
├── iclr2027/                     論文原稿。ICLR_2027/（未追跡）、tables/（追跡）、ICLR 2027_JP/（未追跡）
├── results/                      raw・derived・ablation・submission（追記専用）、rebuttal（未追跡、105 MB）
├── docs/                         作業記録（約 90 ディレクトリ）と decision_log.md。rebuttal_* の 6 ディレクトリ
├── tools/reporting/              小さな集計ツール 3 件
├── archive/  scratch/            旧結果と一時スクリプト（主結果の再現には使わない）。scratch/rebuttal_cpu_test/ は U0 の cpu_test の出力先
└── logs/                         未追跡の実行ログ
```

## ファイル分類

| 分類 | 代表ファイル | 備考 |
|---|---|---|
| Configuration | `configs/models.yaml`、`pyproject.toml`、`setup_env.sh`、`configs/rebuttal_*.yaml` | モデル定義の正本は models.yaml。rebuttal は仕様（spec）、設定（experiment）、未確定（upstream、null）、実行時（runtime）の 4 節 |
| Service/UseCase（測定） | `likelihood.py`（710 行）、`interventions.py`、`extraction.py`（374 行） | 尤度と介入（pass 1 の値） |
| Repository/DAO（保存） | `io.py`（226 行）、`manifests.py`（366 行）、`reanalysis.py` の `ReanalysisRun` | 結果の封筒と完了判定。rebuttal の run は `ReanalysisRun` が書く |
| Utility/Helper | `geometry.py`、`statistics.py`（426 行）、`optimal_transport.py`、`metrics.py`、`scoring_variants.py`（147 行）、`reanalysis.py` の統計関数 | 統計、幾何、スコア変換（純関数）。`scoring_variants.py` と `reanalysis.py` は今回全文を読了 |
| Model/Entity | `models/registry.py`（497 行）、`schemas.py`、`paper_summary/schema.py` | ModelSpec と 19 列スキーマ |
| Controller/Handler（CLI） | `run.py`（411 行）、`scripts/rebuttal/*.py`（30 件、argparse） | 統合 CLI と、rebuttal の CLI |
| Controller/Handler（HTTP） | `demo/app/server.py`（295 行） | 標準ライブラリの HTTP ルート 11 件 |
| Service/UseCase（デモ） | `demo/app/service.py`、`engine.py`（391 行）、`experiments.py`（681 行） | 単一ワーカーのモデル呼び出し |
| Service/UseCase（rebuttal） | `scripts/rebuttal/g*_*.py`、`r*_*.py` | 分析の本体。G 系の本番は U0 の検査を通す（G2）か、個別承認に依る（G1） |
| Test | `tests/`（46 モジュール）、`v1/tests/`（5）、`v3/tests/`（1） | 約 590 関数（静的カウント、pass 1）。rebuttal 関連は約 22 モジュール |
| Static/Asset | `iclr2027/ICLR_2027/figures/`（PDF 4 点）、`tables/`、`demo/web/` | 画像と表は binary を開いていない |
| Migration | 該当なし | データベースを持たない |

## Stage スクリプトの規模

| Stage | ファイル（行数） |
|---|---|
| Behavioral | `run_behavioral_emobank.py`（666）、`run_behavioral_aipsy.py`（574） |
| V1 | `run_phase_a.py`（1339）、`run_phase_b.py`（778）、`run_phase_c.py`（1837） |
| V2 | `run_rq1_rq2_cross_decoding.py`（783）、`run_rq3_causal_map.py`（1222）、`run_rq4_recovery_patching.py`（1019）、`run_confirmatory_analysis.py`（823） |
| V3 | `run_rq1_state_induction.py`（1157）、`run_rq2_spatiotemporal_maps.py`（822）、`run_rq3_path_mediation.py`（1033）、`run_confirmatory_replication.py`（1587） |

## rebuttal スクリプトの規模（今回確認した行数）

| 群 | ファイル（行数） |
|---|---|
| R 系 | `r1_v3_gate_tables.py`（334）、`r2_behavioral_coupling.py`（565）、`r2b_wordcount_control.py`（596）、`r2c_wordcount_recomputed.py`（405）、`r3_mode_flatness.py`（520）、`r4_v1_natural_shift.py`（539）、`r5_v1_alignment.py`（617）、`r6_corrections.py`（210）、`r7_figures.py`（208）、`r8_appendix_supplement_tables.py`（190） |
| G1 系 | `g1_common.py`（469）、`g1_env_compare.py`（198）、`g1_postprocess_behavioral.py`（1064）、`g1_postprocess_v3_gate.py`（934）、`g1_rescore_behavioral.py`（443）、`g1_rescore_v3_gate.py`（649）、`g1_select_env_check_ids.py`（159） |
| G2–G5 | `g2_positive_control.py`（1024）、`g3_independent_gate.py`（1369）、`g4_free_generation.py`（797）、`g5_e4_redesign.py`（1141） |
| U0 | `u0_config.py`（152）、`u0_gates.py`（351）、`u0_model.py`（734）、`u0_protection.py`（225）、`u0_records.py`（325）、`u0_runs.py`（573）、`u0_split.py`（148）、`u0_stats.py`（271）、`u0_synthetic.py`（196） |

## 観察されたパターン

- 統合 CLI は子プロセスで Stage を起動し、`PYTHONPATH` に `src/` を注入する（根拠: `run.py` の docstring と `run_command`。pass 1 の読了の引き継ぎ）。
- 本番の入力件数は、手書きせず実行時に CSV を読んでログする（根拠: `run.py` の `PRODUCTION_DATASET_INVENTORY`。pass 1）。
- 結果ファイルは JSON 封筒で、ログは `resolve_log_dir` が決める場所に書く（根拠: `io.py`、`README.md` §4.6。pass 1）。
- rebuttal の run は、`ReanalysisRun.start` で出力先を新規作成し（既存なら `FileExistsError`）、`register_input` で入力の SHA-256 を取り、`write_csv`、`write_json`、`write_text` で出力を書き、`finish` で manifest を書く。例外で終わった run は `status: failed` の manifest を残す（根拠: `reanalysis.py` の `__enter__`、`__exit__`、`finish`、今回読了）。
- 同じ概念の JSON 書き出しは `sanitize_json` を通し、NaN と inf を null にする（`allow_nan=False` と併用）。
- rebuttal のスクリプトは `sys.path` 操作の後で import し、同じディレクトリの兄弟モジュール（`u0_*`）を使う。`# noqa: E402` を伴う。
- 例外処理は「記録だけで続行する」形の `except Exception` がある（`u0_runs.py`、`g1_common.py`、`g1_rescore_*.py`。pass 1 の記録。今回は未確認）。失敗を記録する意図の明示的な注釈が付いている。
- 設定の未確定値は null で置き、dry-run と本番の起動時に検査する（`configs/rebuttal_g3.yaml`、`g4`、`g5` の `required` 節、`configs/rebuttal_g2.yaml` の `required` 節）。

## 注意点

- `v1/tests` と `v3/tests` は pytest の既定 `testpaths` に入らない。明示的に指定する必要がある。
- `CLAUDE.md` は `v3/tests` を「現在空」とするが、`v3/tests/test_causal_extensions.py` が存在する（pass 1 の記録。今回 `ls` で確認）。
- `results/derived/` の中身（`paper_summary` の CSV 群）は読んでいない。
- `results/rebuttal/` は未追跡で、`git check-ignore` が無視対象と判定しない（今回確認）。コミット時に大きな NPZ が入るおそれがある（G1 の `raw_scores.npz`、`g1_scoring/` が 98 MB）。
- `scripts/rebuttal/` の本体（`g2_positive_control.py` など）は、今回の走査では未読。
