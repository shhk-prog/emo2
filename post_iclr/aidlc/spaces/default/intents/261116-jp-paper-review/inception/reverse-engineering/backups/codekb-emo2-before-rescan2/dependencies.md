# Dependencies

## 1. 外部依存

外部ライブラリの一覧と固定版は `technology-stack.md` を参照する。ここでは依存の関係だけを書く。

- **科学計算の核**: torch、transformers、numpy、scipy、scikit-learn、statsmodels、POT。尤度（`likelihood.py`）、活性化（`models/hooks.py`）、統計（`statistics.py`、`reanalysis.py`）が使う。
- **データ**: pandas、pyarrow（`pyproject.toml` にあり）、datasets（pyproject にあり）。
- **設定と記録**: pyyaml（`configs/*.yaml`、`registry.py`、デモ設定）、python-dotenv、pydantic（`schemas.py`）。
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
scripts/rebuttal/g1_*.py ──> reanalysis.py, scoring_variants.py, likelihood.py, models/registry.py
scripts/rebuttal/u0_*.py ──> u0_config.py <── u0_gates.py, u0_records.py（兄弟モジュールを sys.path 経由で import）
scripts/rebuttal/g1_rescore_v3_gate.py ──> v3/primary/run_rq1_state_induction.py（sys.path 経由）
demo/app/engine.py ──> likelihood.py, models/registry.py, prompts.py
demo/app/server.py ──> demo/app/service.py ──> demo/app/engine.py
```

根拠: 各ファイルの import 文の grep、`run.py` の `run_command` と `PYTHONPATH` の注入、`scripts/rebuttal/*.py` の `# noqa: E402` 付き import。

## 3. 循環参照と注意点

- 循環 import は今回の走査で確認していない。
- `scripts/rebuttal/g1_rescore_v3_gate.py` と `g1_postprocess_v3_gate.py` は `v3/primary/run_rq1_state_induction.py` の関数（`evaluate_go_no_go_gate`）を import する。Stage の実行スクリプトが rebuttal の再解析から依存されている。
- `sys.path` を操作する import が多く、実行ディレクトリによって解決結果が変わりうる。
- 兄弟モジュールの import（`import u0_config as cfgmod`）は、スクリプトのあるディレクトリがカレントの `sys.path` に入ることに依存する。

## 4. 依存の不整合

- `requirements.txt` と `pyproject.toml` の差: `requirements.txt` には `statsmodels`、`tqdm`、`pytest-cov` がない。
- `uv.lock` は作業ツリーで変更済み（未コミット）。
- `tests/__pycache__/*.pyc` と `src/.../__pycache__/*.pyc` が Git に追跡されている（32 件）。
