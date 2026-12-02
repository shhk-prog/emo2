# Code Structure

## 全体の配置

リポジトリ直下は次のとおり（`.gitignore` と AI-DLC 導入物を除く）。

```text
emo2/
├── src/affective_empathy_eval/   共有ライブラリ（約 7,300 行）
│   ├── run.py, likelihood.py, io.py, manifests.py, statistics.py, ...
│   ├── models/                   registry.py, adapters.py, hooks.py
│   ├── paper_summary/            schema.py（19 列）, common.py
│   └── reanalysis.py, scoring_variants.py   rebuttal 用（未追跡）
├── behavioral/  v1/  v2/  v3/    Stage ごとの primary/、scripts/、analysis/、docs/
├── scripts/                      本番ラッパ、論文集計、rebuttal（scripts/rebuttal/ 約 30 件）
├── tests/  v1/tests/  v3/tests/  pytest（testpaths は tests のみ）
├── configs/                      models.yaml、v1/v2/v3_experiments.yaml、rebuttal_*.yaml
├── demo/                         app/（HTTP）、scripts/、web/（画面）、configs/、cache/、data/
├── iclr2027/                     論文原稿（ICLR_2027/ は未追跡、tables/ は追跡）
├── results/                      raw・derived・ablation・rebuttal・submission（追記専用の結果）
├── docs/                         作業記録（約 90 ディレクトリ）と decision_log.md
├── tools/reporting/              小さな集計ツール 3 件
├── archive/  scratch/            旧結果と一時スクリプト（主結果の再現には使わない）
└── logs/                         未追跡の実行ログ
```

## ファイル分類

| 分類 | 代表ファイル | 備考 |
|---|---|---|
| Configuration | `configs/models.yaml`、`pyproject.toml`、`setup_env.sh` | モデル定義の正本は models.yaml |
| Service/UseCase（測定） | `likelihood.py`（710 行）、`interventions.py`、`extraction.py`（374 行） | 尤度と介入 |
| Repository/DAO（保存） | `io.py`（226 行）、`manifests.py`（366 行） | 結果の封筒と完了判定 |
| Utility/Helper | `geometry.py`、`statistics.py`（426 行）、`optimal_transport.py`、`metrics.py` | 統計と幾何 |
| Model/Entity | `models/registry.py`（497 行）、`schemas.py`、`paper_summary/schema.py` | ModelSpec と 19 列スキーマ |
| Controller/Handler（CLI） | `run.py`（411 行） | 統合 CLI |
| Controller/Handler（HTTP） | `demo/app/server.py`（295 行） | 標準ライブラリの HTTP ルート 11 件 |
| Service/UseCase（デモ） | `demo/app/service.py`、`engine.py`（391 行）、`experiments.py`（681 行） | 単一ワーカーのモデル呼び出し |
| Test | `tests/`（46 モジュール）、`v1/tests/`（5）、`v3/tests/`（1） | 約 590 関数（静的カウント） |
| Static/Asset | `iclr2027/ICLR_2027/figures/`（PDF 4 点）、`tables/`、`demo/web/` | 画像と表は binary を開いていない |
| Migration | 該当なし | データベースを持たない |

## Stage スクリプトの規模

| Stage | ファイル（行数） |
|---|---|
| Behavioral | `run_behavioral_emobank.py`（666）、`run_behavioral_aipsy.py`（574） |
| V1 | `run_phase_a.py`（1339）、`run_phase_b.py`（778）、`run_phase_c.py`（1837） |
| V2 | `run_rq1_rq2_cross_decoding.py`（783）、`run_rq3_causal_map.py`（1222）、`run_rq4_recovery_patching.py`（1019）、`run_confirmatory_analysis.py`（823） |
| V3 | `run_rq1_state_induction.py`（1157）、`run_rq2_spatiotemporal_maps.py`（822）、`run_rq3_path_mediation.py`（1033）、`run_confirmatory_replication.py`（1587） |

## 観察されたパターン

- 統合 CLI は子プロセスで Stage を起動し、`PYTHONPATH` に `src/` を注入する（根拠: `run.py` の docstring と `run_command`）。
- 本番の入力件数は、手書きせず実行時に CSV を読んでログする（根拠: `run.py` の `PRODUCTION_DATASET_INVENTORY`）。
- 結果ファイルは JSON 封筒で、ログは `resolve_log_dir` が決める場所に書く（根拠: `io.py`、`README.md` §4.6）。
- rebuttal 用の `scripts/rebuttal/` は `u0_*` の共通基盤（config、gates、model、protection、records、runs、split、stats、synthetic）の上に、`g*_*`、`r*_*` の個別スクリプトを置く。個別スクリプトは同一ディレクトリの兄弟モジュールを `sys.path` 操作後に import する。
- 例外処理は「記録だけで続行する」形の `except Exception` がある（`u0_runs.py`、`g1_common.py`、`g1_rescore_*.py`）。失敗を記録する意図の明示的な注釈が付いている。

## 注意点

- `v1/tests` と `v3/tests` は pytest の既定 `testpaths` に入らない。明示的に指定する必要がある。
- `CLAUDE.md` は `v3/tests` を「現在空」とするが、`v3/tests/test_causal_extensions.py` が存在する。
- `results/derived/` の中身（`paper_summary` の CSV 群）は読んでいない。
