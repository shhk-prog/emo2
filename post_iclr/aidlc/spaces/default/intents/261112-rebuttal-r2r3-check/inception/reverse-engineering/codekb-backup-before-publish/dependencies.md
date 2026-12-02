# Dependencies — emo2

調査項目「2. 各モジュールの役割と依存関係」のうち依存関係を扱う。各コンポーネントの責務は `component-inventory.md`、バージョンは `technology-stack.md` を正本とする。

## 1. 外部依存（`pyproject.toml`）

### 1.1 実行時依存と実利用

「利用ファイル数」は `src/`、Stage の primary・集計スクリプト、`scripts/`、`demo/` のうち、その依存をトップレベルで import するファイル数（grep、legacy・archive は除外）。

| 依存 | 利用ファイル数 | 主な利用箇所 | 判定 |
|---|---|---|---|
| pyyaml (`yaml`) | 19 | registry、全 primary スクリプト | 必須 |
| torch | 多数 | likelihood、hooks、adapters、primary | 必須 |
| transformers | 16 | primary の `from_pretrained`、registry の `AutoConfig` | 必須（`--dry-run` では任意 import） |
| scipy | 16 | likelihood、statistics、primary | 必須 |
| scikit-learn | 12 | geometry、primary（Ridge、指標） | 必須 |
| tqdm | 6 | primary | 必須 |
| statsmodels | 2 | statistics（LMM・FDR）。FDR は未導入時に numpy 実装へフォールバック | 必須（LMM） |
| POT (`ot`) | 2 | `likelihood.py`、`optimal_transport.py` | 必須 |
| datasets | 1 | `data.py` | 必須（AIPsy 取得） |
| pydantic | 1 | `schemas.py`（本番未使用モジュール） | 実質不要（推測） |
| accelerate | 0（直接 import なし） | `device_map="auto"` 経由で transformers が利用 | 間接的に必要 |
| python-dotenv | 0 | — | 未使用 |
| openai | 0 | — | 未使用 |
| requests | 0 | — | 未使用 |
| pyarrow | 0 | — | 未使用（pandas の parquet 経由の可能性は未確認） |
| matplotlib | 0 | — | 未使用（`v2/scripts/plot_*.py` 等の legacy 系で利用の可能性。推測） |
| seaborn | 0 | — | 未使用 |
| numpy | 全域 | — | **未宣言**（torch/pandas 経由の推移的依存に依存） |

### 1.2 開発依存

`pytest>=8.0.0`, `ruff>=0.1.0`（`[project.optional-dependencies] dev`）。`pytest-cov` は含まれない。

### 1.3 `requirements.txt` との差分

`requirements.txt` は「pyproject が正本、こちらは派生」と冒頭に明記しているが、`statsmodels` と `tqdm` が欠落している。`requirements.txt` だけで環境を作ると V2 confirmatory の LMM と進捗表示が動かない（推測: `statistics.fit_sample_level_lmm` は statsmodels を要する）。

### 1.4 バージョン下限とロックの乖離

宣言は下限のみ（例 `transformers>=4.50.3`）でロックは 5.17.0、`pandas>=2.0.0` に対しロック 3.0.6。メジャー版跨ぎを下限だけで許しているため、`uv.lock` を使わずに環境を作ると挙動が変わる余地がある。

## 2. 内部依存（ライブラリ内）

```mermaid
flowchart LR
    run["run"] --> registry["models.registry"]
    run --> io["io"]
    run --> data["data"]
    io --> manifests["manifests"]
    manifests --> io
    likelihood["likelihood"] --> hooks["models.hooks"]
    hooks --> adapters["models.adapters"]
    extraction["extraction"] --> manifests
    probing["probing"] --> metrics["metrics"]
    probing --> splits["splits"]
    psc["paper_summary.common"] --> pss["paper_summary.schema"]
    init["__init__"] --> all["全モジュールを再エクスポート"]
```

テキスト代替: `run` は `models.registry`・`io`・`data` に依存。`io` と `manifests` は相互参照（`manifests` はトップレベルで `io.json_serializable_default` を import し、`io` は関数内で `manifests.is_manifest_matching` を import して循環を回避）。`likelihood` は関数内で `models.hooks` を import し、`hooks` は `adapters` に依存。`extraction` → `manifests`、`probing` → `metrics`・`splits`、`paper_summary.common` → `paper_summary.schema`。他のモジュール（`prompts`, `geometry`, `statistics`, `interventions`, `intervention`, `affect_directions`, `optimal_transport`, `controls`, `diagnostics`, `evaluation`, `schemas`）はライブラリ内依存を持たない。

**循環参照**: `io` ↔ `manifests` の 1 組のみ（関数内 import で実行時循環を回避）。

**`__init__.py` の副作用**: `import affective_empathy_eval` は全モジュールを eager import するため、`torch`, `sklearn`, `statsmodels` 等も読み込まれる（`__init__.py` L8–186）。サブモジュールを直接 import する Stage スクリプトはこの影響を受けない。

## 3. Stage スクリプト → ライブラリ

import しているファイル数（Stage の primary・集計、`scripts/`、`demo/` が対象）。

| ライブラリモジュール | 利用ファイル数 | 主な利用 Stage |
|---|---|---|
| `models.registry` | 20 | 全 Stage、`scripts/run_scale_validation.py`、demo |
| `manifests` | 14 | 全 Stage |
| `io` | 14 | 全 Stage |
| `likelihood` | 12 | 全 Stage、demo |
| `statistics` | 11 | Behavioral 集計、V1、V2、V3 |
| `geometry` | 9 | V1、V2、V3 |
| `data` | 9 | Behavioral、V1、V3 |
| `prompts` | 9 | 全 Stage、demo |
| `models.hooks` | 8 | V1、V2、V3、demo |
| `models.adapters` | 8 | V1、V2、V3、demo |
| `interventions` | 6 | V2 RQ3、V3 全 4 本、demo |
| `paper_summary.schema` / `.common` | 5 | Stage 別 `build_paper_summary.py` 4 本、`scripts/build_all_paper_summaries.py` |
| `affect_directions` | 3 | Behavioral AIPsy、V1 Phase C |
| `intervention` | 2 | V1 Phase C、E6 |
| `controls`, `diagnostics`, `evaluation`, `extraction`, `metrics`, `optimal_transport`, `probing`, `schemas`, `splits` | 0 | なし |

## 4. ファイル・設定への依存

| 依存元 | 依存先 | 種類 |
|---|---|---|
| `models.registry` | `configs/models.yaml` | `Path(__file__).parents[2]` 基準（CWD 非依存） |
| 各 primary スクリプト | `configs/v{1,2,3}_experiments.yaml`, `configs/models.yaml` | `--config` 既定値が相対パス（CWD 依存） |
| `run.py` | `v1/data/processed/*.csv`, `v3/results/derived/v3_gate_decision.json`, `results/logs/` | 相対パス（CWD 依存） |
| `io.resolve_output_dirs` / `resolve_log_dir` | `{stage}/results/...`, `results/ablation/{model_set}/...` | 相対パス（CWD 依存） |
| V3 primary | YAML `output.raw_dir` / `derived_dir` | `resolve_output_dirs` を経由しない |
| `demo/app/*` | `results/derived/paper_summary/`, `demo/cache/`, `demo/configs/demo.yaml` | `demo/` を `sys.path` に入れて `app.*` を import |
| `configs/scale_validation.yaml` | — | 参照元なし |

## 5. Stage 間依存

```mermaid
flowchart LR
    DATA["v1/data/processed"] --> BH["Behavioral"]
    DATA --> V1["V1"]
    DATA --> V2["V2"]
    DATA --> V3["V3"]
    V1P["V1 prepare_v1_phase_b_controls"] --> V1
    V3R1["V3 RQ1 gate JSON"] --> V3R2["V3 RQ2 / RQ3 / Confirmatory"]
    V3R2D["V3 RQ2 causal sites"] --> V3C["V3 Confirmatory frozen sites"]
    BH --> AGG["paper_summary"]
    V1 --> AGG
    V2 --> AGG
    V3 --> AGG
```

テキスト代替: 全 Stage が `v1/data/processed/` の CSV を共有する。V1 は Phase B 統制 CSV を事前生成する。V3 は RQ1 のゲート JSON が後続の実行可否を決め、Confirmatory は Qwen discovery で凍結したサイト（`frozen_confirmatory_sites.json`, `configs/v3_experiments.yaml` の `selection_source: "qwen_discovery_frozen"`）を使う。4 Stage の derived は論文集計に集約される。Behavioral → V1 → V2 → V3 の実行順は本番の推奨順で、コード上のデータ依存は Stage 間には無い（推測: V3 の frozen ファイル以外に他 Stage の成果物を読む箇所は確認していない）。
