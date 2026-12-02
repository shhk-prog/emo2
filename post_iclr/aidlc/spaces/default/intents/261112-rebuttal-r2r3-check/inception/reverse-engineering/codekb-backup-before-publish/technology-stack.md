# Technology Stack — emo2

## 言語・ランタイム

| 項目 | バージョン | 出典 |
|---|---|---|
| Python | `>=3.12,<3.13`（venv は 3.12.3） | `pyproject.toml`, `.python-version`, `.venv/bin/python --version` |
| Bash | 本番ラッパ 7 本・保守スクリプト | `scripts/*.sh` |
| JavaScript（vanilla、ビルドなし） | — | `demo/web/js/` |
| LaTeX | ICLR 2027 テンプレート | `iclr2027/` |

## ビルド・環境

| 項目 | 内容 |
|---|---|
| パッケージング | hatchling（`[tool.hatch.build.targets.wheel] packages = ["src/affective_empathy_eval"]`） |
| 環境管理 | uv（`uv.lock`、`./setup_env.sh` または `uv venv .venv --python python3.12 && uv pip install -e ".[dev]"`）。uv が無い場合 `python3 -m venv` |
| パッケージ名 / 版 | `affective_empathy_eval` 0.3.0（`pyproject.toml`、`__init__.__version__`）。manifest 用 `DEFAULT_CODE_VERSION = "2.3.0"` は別系統の版番号 |
| 実行環境 | 共有 GPU サーバ（H200 級、SLURM / fairshare。ワークスペース `CLAUDE.md`）。`--device` 既定は CLI が `cpu`、本番 bash が `cuda:0` |
| 推論 dtype | `bfloat16`（`configs/models.yaml` の `inference_dtype`） |

## 主要ライブラリ（ロック版）

バージョンは `uv.lock` の値。`.venv` の実インストール版が異なるものは併記した。

| ライブラリ | 宣言 | ロック版 | 用途 |
|---|---|---|---|
| torch | `>=2.2.0` | 2.14.0（venv `2.14.0+cu130`） | 推論・forward hook |
| transformers | `>=4.50.3` | 5.17.0 | `AutoModelForCausalLM`, `AutoTokenizer`, `AutoConfig` |
| accelerate | `>=0.29.0` | 1.15.0 | `device_map`（Behavioral AIPsy） |
| numpy | 未宣言（推移的） | 2.5.3 | 数値計算全般 |
| pandas | `>=2.0.0` | 3.0.6（venv 3.0.5） | CSV・表 |
| scipy | `>=1.12.0` | 1.18.1 | 統計検定、Wasserstein、距離 |
| scikit-learn | `>=1.4.0` | 1.9.1 | Ridge プローブ、GroupKFold、指標 |
| statsmodels | `>=0.14.0` | 0.15.0 | LMM、FDR |
| POT | `>=0.9.0` | 0.9.7.post1 | 2D 最適輸送（`optimal_transport.py`） |
| datasets | `>=2.0.0` | — | `data.py` の AIPsy 読み込み |
| pyyaml | `>=6.0` | 6.0.3 | 設定 |
| pydantic | `>=2.0.0` | 2.13.5 | `schemas.py`（本番未使用） |
| tqdm | `>=4.66.0` | — | 進捗表示（6 ファイル） |
| pytest（dev） | `>=8.0.0` | 9.1.1 | テスト |
| ruff（dev） | `>=0.1.0` | 0.16.8 | lint・format |

「—」は今回ロック版を確認していないもの。

## 宣言されているが本番コードから import されない依存

`python-dotenv`, `openai`, `requests`, `pyarrow`, `matplotlib`, `seaborn`（`src/`, Stage の primary・集計、`scripts/`, `demo/` を grep して 0 件）。legacy スクリプトや推移的利用の可能性がある（推測）。詳細と影響は `dependencies.md`。

## 開発ツール設定

| ツール | 設定 |
|---|---|
| Ruff | `line-length = 100`, `target-version = "py312"`, `select = ["E","F","I","UP","N"]`, `ignore = []`, `exclude` なし |
| pytest | `addopts = "-m 'not slow'"`, `testpaths = ["tests"]`, `pythonpath = ["src", "."]`, `norecursedirs = ["scratch","archive","v2/scripts","v3/scripts",".venv",".git"]`, `markers = ["slow"]`, Deprecation/Runtime/User 警告を無視 |
| カバレッジ | 設定なし、pytest-cov 未導入 |
| CI | なし |
| 型検査 | 設定なし（mypy/pyright 無し）。`# type: ignore` が一部にある |

## 外部サービス・データ

| 対象 | 使い方 |
|---|---|
| Hugging Face Hub | モデル・トークナイザー・config の取得（pinned revision、`trust_remote_code=True` 指定箇所 26） |
| EmoBank / AIPsy-Affect | `v1/data/processed/` の CSV（原データは `v1/data/raw/`、追記専用） |
| ルート `.env`（ワークスペース共通） | ワークスペース `CLAUDE.md` は API キーの置き場とするが、emo2 の本番コードは `load_dotenv` を呼ばない |
