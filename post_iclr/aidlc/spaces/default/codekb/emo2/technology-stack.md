# 技術スタック

## 言語と実行環境
- **Python 3.12**（`.python-version`、`pyproject.toml` の `requires-python = ">=3.12,<3.13"`）。依存は `.venv`（uv）に入る。システムの Python には `pandas` などが入っていない（スキャン中に `python3` で確認）。
- **Bash**（本番ラッパ、`set -euo pipefail`）
- **YAML**（設定）、**LaTeX**（論文。`iclr2027/`）、**Markdown**（文書）
- 本番ハードウェア: 共有 GPU サーバ（SLURM）。G2 の環境固定は `NVIDIA H100 NVL`（ホスト `iag-03`、`configs/rebuttal_g2.yaml`）。G2 本番は torch 2.14.0+cu130、ドライバ 580.159.04、モデルは bf16・sdpa で約 37 分（`docs/rebuttal_g2_batch_aligned_capture/g2_production_record.md`）。G1-b の GPU 実行は a6000 を使う案（`docs/rebuttal_r2c_g1b_postprocess/walkthrough.md`）。
- NAS（NFS）にファイルがあり、更新時刻が現在より約 18〜19 分遅れる。

## フレームワークとライブラリ（`uv.lock` の作業ツリーの版）
| 種別 | パッケージ | 版 | 用途 |
|---|---|---|---|
| 深層学習 | torch | 2.14.0 | モデル推論、活性化、`geometry.py` の SVD |
| 深層学習 | transformers | 5.17.0 | トークナイザ、モデル、`AutoConfig` |
| 深層学習 | accelerate | 1.15.0 | 読み込み補助 |
| データ | datasets | 5.0.1 | AIPsy の取得 |
| 数値 | numpy | 2.5.3 | 配列計算 |
| 数値 | scipy | 1.18.1 | 統計、距離、`linprog`、`ndimage.label`（クラスタ置換） |
| 数値 | pandas | 3.0.6 | 表データ |
| 統計 | scikit-learn | 1.9.1 | 交差検証、Ridge、PCA、`KFold` |
| 統計 | statsmodels | 0.15.0 | 混合効果モデル、`multipletests` |
| 輸送 | POT | 0.9.7.post1 | 最適輸送（`ot.emd2`。無ければ `linprog` に降りる） |
| 設定 | pyyaml | 6.0.3 | YAML |
| 検証 | pydantic | 2.13.5 | 型の検証（利用箇所は未確認） |
| 可視化 | matplotlib | 3.11.2、seaborn 0.13.2 | 図（R7 が 3 図を生成。`ICLR_2027/figures/` に 15 個の PDF） |
| I/O | pyarrow | 25.0.1 | Arrow データ |
| 補助 | tqdm | 4.70.1、python-dotenv | 進捗、環境変数 |
| 外部 API | openai | 3.16.0 | 依存のみ（使用箇所は未確認） |

## rebuttal 実験の技術的な作り（`scripts/rebuttal/` のコードから読んだ範囲）
- **run の記録**: `u0_runs.py` が run の状態（absent、allocated、started、completed、failed、invalid）を持ち、`os.mkdir` の原子的な確保で既存の run_id を拒否する。manifest はスキーマ v2。`u0_records.assert_no_reserved` が `established`、`GO` などの予約語を拒否し、`scientific_verdict` は `inconclusive` か `not_applicable` に限る。
- **保護**: `u0_protection.py` が 2 段のダイジェストとシンボリックリンクの検査で、既存の結果の前後比較をする。
- **分割**: `u0_split.py` の `assert_discovery_only` が、Confirmation のデータが Discovery に漏れると `ConfirmationLeakError` を出す。
- **設定の未確定**: `u0_config.is_pending`（`None` または `"pending"`）と `assert_ready`（`PendingConfigError`）で、未確定の設定のまま本番に進めない。
- **GPU 前提**: `u0_gates.py` が SLURM ジョブ ID、承認参照、環境固定（GPU 型番）を要求し、違反は型付きの `GateError`（終了コード 3）。
- **数値の固定**: `u0_model.Numerics`（`batch_aligned`、`pad_to`、dtype、sdpa）と `score_candidates_padded`。
- **合成エンジン**: `u0_synthetic.SyntheticEngine` で、モデルなしに実行経路を CPU で試せる。

## 論文のビルド（`iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`）
- pdfLaTeX と BibTeX（Overleaf の既定の組み方）。日本語は `CJKutf8`（`\begin{CJK*}{UTF8}{min}`）。スタイルは `iclr2027_conference.sty`、`natbib.sty`、`fancyhdr.sty`。
- 使うパッケージ: `hyperref`（`hidelinks`）、`tabularx`、`booktabs`、`multirow`、`graphicx`、`tikz`（`arrows.meta`、`calc`）、`xcolor`。
- 表は `tables/*.tex` を `\input` で読み、図は `figures/` の PDF を `\includegraphics` で読む。表は `booktabs` の `tabular` または `tabularx` で、`multirow` と `cmidrule` を多用する。`iclr2027/tables/` は 43 個、`ICLR_2027/tables/`（45 ファイル）は日本語版の改訂を含む複製で（英語版 `ICLR_2027/iclr2027_conference.tex` も 5 つの表をここから読む）、別名のファイルが同じ `\label` を共有するものがある。手元での測定は `scratch/jp_paper_review_build/` で行う（別の記録）。

## ビルドとパッケージ管理
- **ビルド**: hatchling（PEP 517）。wheel は `src/affective_empathy_eval` のみ。
- **依存管理**: uv（`uv.lock`）。`requirements.txt` は手動で同期する派生ファイル（`statsmodels` と `tqdm` を欠く）。
- **セットアップ**: `setup_env.sh`、または `uv venv .venv --python python3.12` と `uv pip install -e ".[dev]"`。

## テストと品質
- **テスト**: pytest 9.1.1（`pyproject.toml` の `addopts = "-m 'not slow'"`）。`docs/` の記録では、G2 の実装後に全体 649 passed。新規コードの行カバレッジは 82% 以上（G2〜G5 の実装時に `pytest-cov` を追加）。この scan ではテストを実行していない。
- **Lint と整形**: ruff 0.16.8（`line-length = 100`、`select = E, F, I, UP, N`）。`scripts/rebuttal/r8_appendix_supplement_tables.py` に E501 が 13 件あり、全体の `ruff check` は不合格（`docs/rebuttal_g2_g5_implementation/task.md`）。
- **カバレッジ**: 設定なし（`pytest-cov` は dev 依存のみ）
- **CI**: 追跡対象に見当たらない
