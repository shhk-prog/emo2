# Dependencies

## 1. 外部依存

外部ライブラリの一覧と固定版は `technology-stack.md` を参照する。ここでは依存の関係だけを書く。

- **科学計算の核**: torch、transformers、numpy、scipy、scikit-learn、statsmodels、POT。尤度（`likelihood.py`）、活性化（`models/hooks.py`）、統計（`statistics.py`、`reanalysis.py`）が使う。
- **データ**: pandas、pyarrow、datasets（`pyproject.toml` にあり）。rebuttal の CSV の入出力は pandas を使う。
- **設定と記録**: pyyaml（`configs/*.yaml`、`registry.py`、デモ設定、rebuttal の全設定）、python-dotenv、pydantic（`schemas.py`）。
- **図と表**: matplotlib、seaborn（`scripts/rebuttal/r7_figures.py` ほか）。
- **テスト・lint**: pytest、pytest-cov、ruff（dev 依存）。
- **デモ**: 標準ライブラリのみ（`http.server`）。pyyaml を使う。

## 2. 内部依存（モジュールの import 関係）

```text
run.py ──(子プロセス)──> behavioral/primary/*.py
       ──(子プロセス)──> v1/primary/*.py ──> likelihood.py, models/hooks.py, interventions.py, io.py
       ──(子プロセス)──> v2/primary/*.py ──> likelihood.py, models/hooks.py, io.py
       ──(子プロセス)──> v3/primary/*.py ──> likelihood.py, interventions.py, io.py
       └──> models/registry.py ──> configs/models.yaml

scripts/build_all_paper_summaries.py ──> paper_summary/common.py, paper_summary/schema.py

scripts/rebuttal/r*_*.py ──> reanalysis.py（ReanalysisRun、統計）、configs/rebuttal_reanalysis.yaml
scripts/rebuttal/g1_rescore_*.py ──> reanalysis.py, scoring_variants.py, likelihood.py, models/registry.py
scripts/rebuttal/g1_postprocess_*.py ──> reanalysis.py, scoring_variants.py（CPU のみ。モデル重みは読まない）
scripts/rebuttal/g1_rescore_v3_gate.py ──> v3/primary/run_rq1_state_induction.py（sys.path 経由）
scripts/rebuttal/g1_postprocess_v3_gate.py ──> v3/primary/run_rq1_state_induction.py（sys.path 経由、evaluate_go_no_go_gate）
scripts/rebuttal/g2_positive_control.py ──> u0_*.py（U0 の共通基盤）
scripts/rebuttal/g3_independent_gate.py, g4_free_generation.py, g5_e4_redesign.py ──> u0_*.py
scripts/rebuttal/u0_*.py ──> u0_config.py <── u0_gates.py, u0_records.py, u0_runs.py（兄弟モジュールを sys.path 経由で import）
scripts/rebuttal/r8_appendix_supplement_tables.py ──> 保存済みの rebuttal 結果（読み取り）、書き込みは --out-dir
demo/app/engine.py ──> likelihood.py, models/registry.py, prompts.py
demo/app/server.py ──> demo/app/service.py ──> demo/app/engine.py
```

根拠: 各ファイルの import 文の grep（pass 1）、`run.py` の `run_command` と `PYTHONPATH` の注入、`scripts/rebuttal/*.py` の `# noqa: E402` 付き import。今回は `scripts/rebuttal/` の import 文は未再確認（docstring と引数定義のみ読了）であり、上の rebuttal の行は pass 1 の依存分析の引き継ぎである。

## 3. 循環参照と注意点

- 循環 import は今回の走査で確認していない。
- `scripts/rebuttal/g1_rescore_v3_gate.py` と `g1_postprocess_v3_gate.py` は `v3/primary/run_rq1_state_induction.py` の関数（`evaluate_go_no_go_gate`）を import する。Stage の実行スクリプトが rebuttal の再解析から依存されている（pass 1）。
- `sys.path` を操作する import が多く、実行ディレクトリによって解決結果が変わりうる。
- 兄弟モジュールの import（`import u0_config as cfgmod`）は、スクリプトのあるディレクトリが `sys.path` に入ることに依存する。

## 4. データ依存（rebuttal の入力と出力）

rebuttal の run は、既存の結果を読み、新しい run ディレクトリに書く。入力は `configs/rebuttal_*.yaml` の glob で指定し、`ReanalysisRun.register_input` で SHA-256 を記録する。

| 下流（rebuttal） | 上流（読む） | 書く先 |
|---|---|---|
| R1 | `v3/results/raw/v3_rq1_results.json`、`v3/results/archive/…json`（replicate）、`v3/results/raw/v3_path_mediation_qwen.json`、`configs/v3_experiments.yaml` | `results/rebuttal/r1_v3_gate/` |
| R2、R3 | `behavioral/results/raw/aipsy_4split/behavioral_aipsy_{model}_4split.csv`、`behavioral/results/derived/aipsy_4split_summary/*.csv`、`configs/models.yaml` | `results/rebuttal/r2_*/`、`r3_*/` |
| R2b、R2c | R2 の long CSV（`results/rebuttal/r2_*/`）、`behavioral` の raw CSV（R2c は本文から語数を再計算する） | `results/rebuttal/r2b_*/`、`r2c_*/` |
| R4、R5 | `v1/results/cache/{model}/baselines_n192.npz`、`hidden_states_n192.npz`、`v1/results/derived/v1_phase_c_prompt_end/{model}/*.csv`、`v1/results/derived/v1_phase_a/{model}/*.csv`、`v1/data/processed/aipsy_4split_all.csv`、`iclr2027/ICLR 2027_JP/tables/v1_internal_sharing_summary.tex`（R4 と R5 の既定値。再現の基準） | `results/rebuttal/r4_*/`、`r5_*/` |
| R6 | `v1/results/derived/v1_phase_c_prompt_end/{model}/e4_interchangeability_results.csv`、`v3/results/derived/v3_cross_model_replication_summary.json`、`v3/results/derived/frozen_h1_replication_direction.json` | `results/rebuttal/r6_corrections/` |
| R7 | `behavioral/results/raw/aipsy_4split/*`、`results/derived/paper_summary/figure_data/*.csv`、`v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json` | `results/rebuttal/r7_figures/` |
| R8 | `results/rebuttal/` の保存結果（読み取り） | `iclr2027/ICLR_2027/tables/`（`--out-dir`） |
| G1-a、G1-b（GPU） | `v1/data/processed/aipsy_4split_all.csv`、`behavioral/results/raw/...`、`v3/results/raw/v3_rq1_results.json`、`configs/models.yaml` | `results/rebuttal/g1_scoring/` |
| G1-a、G1-b（後処理、CPU） | 上の G1 の run（summed LL、トークン数）、`configs/rebuttal_g1_scoring.yaml` | `results/rebuttal/g1_scoring/g1*_post_*` |
| G1 環境差 | `configs/rebuttal_g1_env_check_ids.txt`、主解析の CSV、G1 本番と別 GPU の run | `results/rebuttal/g1_env_comparison/` |
| G2（dry-run） | `v1/data/processed/aipsy_4split_all.csv`、`results/rebuttal/g1_scoring/g1b_qwen_001/v3_gate/qwen/records.csv`（pair 集合の検証）、`configs/models.yaml`、`configs/rebuttal_g2.yaml` | `results/rebuttal/g2_positive_control/` |

- 出力側の依存（rebuttal の結果を、論文が読む）: `r8_appendix_supplement_tables.py` が `ICLR_2027/tables/` を書き、JP の tex が `\input` で読む（`architecture.md` の「論文表の生成と読込」）。
- G3、G4、G5 は、上流の G2 の `g2_verdict.json`（G3 のみ）と、未確定の `upstream` の値（null）に依存する。仕様の承認と未確定の値の固定が、run の前提になる。

## 5. 依存の不整合

- `requirements.txt` と `pyproject.toml` の差: `requirements.txt` には `statsmodels`、`tqdm`、`pytest-cov` がない（pass 1）。
- `uv.lock` は作業ツリーで変更済み（未コミット）。
- `tests/__pycache__/*.pyc` と `src/.../__pycache__/*.pyc` が Git に追跡されている（pass 1 は 32 件。今回は `likelihood.cpython-312.pyc` の変更を確認）。
