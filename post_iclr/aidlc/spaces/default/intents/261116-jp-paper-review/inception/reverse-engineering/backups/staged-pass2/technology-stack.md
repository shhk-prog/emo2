# Technology Stack

注: 版の値は pass 1 で `uv.lock` と `pyproject.toml` を確認した記録の引用である（previous scan, not re-verified。今回の走査では `uv.lock` の版を再確認していない）。

## 言語と実行環境

| 項目 | 内容 | 根拠 |
|---|---|---|
| 言語 | Python 3.12（3.12 系に固定） | `.python-version`、`pyproject.toml` の `requires-python`（pass 1） |
| 環境管理 | uv（`.venv`）。`setup_env.sh` は uv がなければ `python3 -m venv` を使う | `setup_env.sh`、`README.md` §5（pass 1） |
| ビルド | hatchling（wheel は `src/affective_empathy_eval`） | `pyproject.toml`（pass 1） |
| 補助言語 | Bash（本番ラッパ）、JavaScript（デモ画面、vanilla）、LaTeX（論文） | `scripts/run_production_*.sh`、`demo/web/js/`（pass 1） |
| 実行環境 | 共有 GPU サーバ（H200 クラス、SLURM）。本番は `cuda:0`。rebuttal の G2 は `iag-03`（NVIDIA H100 NVL）に固定 | `AGENTS.md`、`CLAUDE.md`、`configs/rebuttal_g2.yaml` の `environment_pin`（今回読了） |

## ライブラリ（`uv.lock` の固定版、pass 1 の記録）

| ライブラリ | 固定版 | pyproject の下限 | 用途 |
|---|---|---|---|
| torch | 2.14.0 | 2.2.0 | 推論、活性化フック |
| transformers | 5.17.0 | 4.50.3 | モデルとトークナイザ |
| accelerate | 1.15.0 | 0.29.0 | 読込補助（前回の lock 確認） |
| numpy | 2.5.3 | （間接） | 数値計算 |
| scipy | 1.18.1 | 1.12.0 | 分布、統計検定 |
| statsmodels | 0.15.0 | 0.14.0 | 混合効果モデル（confirmatory LMM） |
| scikit-learn | 1.9.1 | 1.4.0 | 交差検証、分類器 |
| pandas | 3.0.6 | 2.0.0 | 表データ |
| datasets | 5.0.1 | （pyproject にあり） | データ（前回の lock 確認） |
| pyarrow | 25.0.1 | （pyproject にあり） | データ（前回の lock 確認） |
| pydantic | 2.13.5 | 2.0.0 | 入力のスキーマ |
| POT | 0.9.7.post1 系（sdist 名から） | 0.9.0 | 最適輸送（EMD） |
| matplotlib | 3.11.2 | 3.8.0 | 図 |
| seaborn | 0.13.2 | 0.13.0 | 図 |
| pyyaml | 6.0.3 | 6.0 | 設定の読込（rebuttal の全設定を含む） |
| python-dotenv | 1.2.3 | 1.0.0 | `.env` の読込 |
| openai | 3.16.0 | 1.0.0 | 依存に含むが、コード側の利用は未確認 |
| pytest | 9.1.1 | 8.0.0（dev） | テスト |
| ruff | 0.16.8 | 0.1.0（dev） | lint と format |

注: 表の値は前回の走査の記録。「（間接）」は pyproject に直接の指定がない項目。

## モデル・計算基盤

- 対象モデル: Qwen 2.5（1.5B）、Llama 3.2（1B）、Gemma 3（1B）、OLMo 2（1B）の Base–Instruct 対（`primary_small`）。補助に Mistral 7B（`scale_validation`）、3B と 7B の ablation 集合。
- 推論精度: `bfloat16`（model set 単位、前回の記録）。
- 再現性: モデルは pinned revision（コミット SHA）で読む。`main` 追従は本番で禁止（`configs/models.yaml`、`AGENTS.md`）。rebuttal の G2 は、実行環境も固定する（`environment_pin`）。
- 候補空間: VA 81、VAD 729 の JSON 候補。rebuttal の G1 は、summed log-likelihood を `float32`（G1-a）と `float64`（G1-b）で保存する（`configs/rebuttal_g1_scoring.yaml`）。
- 数値計算の規約（G2）: `capture_mode: batch_aligned`、`pad_to: 320`（全 192 ペアの結合列の最大長 313 を 32 の倍数に切り上げた値）。`configs/rebuttal_g2.yaml` の `numerics`。

## 補助ツールとサービス

- Hugging Face（モデルの取得。ローカル読込、固定 revision）。
- デモ: 標準ライブラリ `http.server`（追加の Web フレームワークなし）。
- 論文: LaTeX（ICLR 2027 のテンプレート、`.sty`、`.bst`）。
- 外部 API: 使用しない（`u0_gates.py` の記述、pass 1）。
- CI/CD: なし（`.github/`、`Makefile`、`Dockerfile`、pre-commit は不在。pass 1）。
- SLURM: GPU 実行の承認と記録に使う（U0 の `slurm_env_keys`: `SLURM_JOB_ID`、`SLURM_JOB_PARTITION`、`SLURM_JOB_NODELIST`）。

## 不整合（要確認）

- `requirements.txt` は `statsmodels` と `tqdm`、`pytest-cov` を含まない。`pyproject.toml` は `statsmodels` と `tqdm` を含む（pass 1）。
- `pyproject.toml` の下限指定と `uv.lock` の固定版は一致しない（下限は保守的、実際の版は lock に従う）。
- `uv.lock` は作業ツリーで変更済み（未コミット）。
- 作業ツリーの未コミットの Python ファイル（`likelihood.py`、`run_behavioral_aipsy.py`、`run_rq1_state_induction.py`）が結果の一部に影響する可能性（`git_dirty_paths` の記録）。
