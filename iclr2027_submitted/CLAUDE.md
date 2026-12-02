# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

運用規約の正本は [`AGENTS.md`](AGENTS.md)（必読）。設計・実験仕様の正本はルート [`README.md`](README.md) と各 Stage の README（`behavioral/`, `v1/`, `v2/`, `v3/`）。v2 系の実装時は `.agents/rules/implementation_guidelines.md` と `v2/docs/研究案.md` も参照する。本ファイルはその要点だけを書く。

## 最重要の作業ルール（AGENTS.md より抜粋）

- 回答・`docs/` 下のドキュメントは日本語。作業ごとに `docs/<topic_in_english>/` を新規作成し、`task.md`, `implementation_plan.md`, `walkthrough.md` を置く。既存レポートは上書きしない。
- Python は必ず `.venv`（uv 管理、Python 3.12 固定）で実行する。グローバル環境に入れない。
- **GPU を使うスクリプト（モデル推論・介入）は勝手に実行しない。** コマンドを提示して許可を得る。`--dry-run` は重みを載せないので確認用に使える。
- `data/raw/` と `**/results/raw/`, `**/results/derived/` は追記専用。上書き・削除・手修正しない。再実行は別 `run_id`。
- 実験仕様（刺激・モデル・プロンプト・推論パラメータ・指標・統計モデル）の変更は `docs/decision_log.md` に記録し、主解析を置き換えず別実験/感度分析として扱う。
- 新規カスタムコードより、`src/affective_empathy_eval/` の既存関数と既存スクリプトを再利用する。
- 「モデルが感情を感じる」等の表現は使わない（自己報告・出力変位として記述）。
- 指示されていないリファクタリング・依存関係更新を混ぜない。モデル名・データパス・閾値・seed はコードにハードコードせず `configs/` に置く。
- 変更後は pytest / `ruff check` / `ruff format --check` を実行し、実行できなかった検証は理由とともに報告する。結果の解釈はログと集計に基づくもののみ。

## コマンド

```bash
./setup_env.sh                                  # または: uv venv .venv --python python3.12 && uv pip install -e ".[dev]"
source .venv/bin/activate

python -m pytest -q                             # 既定で -m 'not slow'（pyproject の addopts）
python -m pytest tests/test_likelihood.py -q    # 単一ファイル
python -m pytest tests/test_likelihood.py::test_name -q
python -m pytest -m slow                        # slow テストのみ
python -m ruff check .
python -m ruff format --check .
```

pytest は `pythonpath = ["src", "."]`、`testpaths = ["tests"]`（`v1/tests` は既定では拾わないので `python -m pytest v1/tests -q` で明示実行。`v3/tests` は現在空）。`scratch/`, `archive/`, `v2/scripts`, `v3/scripts` は収集対象外。

実験実行（GPU。実行前に必ずユーザー承認）:

```bash
bash scripts/run_production_{behavioral,v1,v2,v3}.sh cuda:0 [EXTRA_ARGS...]   # primary_small 固定
python -m affective_empathy_eval.run --stage v3 --model-set primary_small --dry-run   # 確認用
python scripts/build_all_paper_summaries.py --strict    # 論文集計（再計算なし、derived を読むだけ）
python scripts/generate_paper_results_tables.py         # iclr2027/tables/ へ LaTeX/Markdown
```

## アーキテクチャ概要

研究問い: LLM の情動関連内部表現と VA 自己報告の関係。4 Stage の証拠階層 = Behavioral（共変動）→ V1（表現と因果重複）→ V2（Base↔Instruct 再編）→ V3（層×生成段階の因果的影響）。

- **共有ライブラリ** `src/affective_empathy_eval/`（パッケージ名 `affective_empathy_eval`）:
  - `run.py`: 統合 CLI。Stage ごとに各 `*/primary/*.py` をサブプロセスで順に呼び、`src/` を `PYTHONPATH` に注入する。V3 は RQ1 の gate (`v3_gate_decision.json`) が完全一致 `GO` でないと後続を止める（終了コード 2）。
  - `likelihood.py`: 主測定。自由生成ではなく候補 JSON の条件付き対数尤度→Softmax 期待値 E[V], E[A]。Behavioral/V1 は 9³=729 VAD、V2/V3 は 9²=81 VA。両空間の絶対値は比較しない。プロトコル（`normalize_length: true`, `temperature: 1.0`）は `validate_sequence_likelihood_protocol` が強制。
  - `models/registry.py`: `configs/models.yaml` が model ID・pinned revision・dtype の唯一の正本。コードに model ID をハードコードしない。未知 family は `KeyError`（Qwen にフォールバックしない）。本番は revision 必須。
  - `models/hooks.py`, `interventions.py`: 活性化フック（パッチ、方向注入、部分空間除去）。
  - `io.py`: `resolve_output_dirs` / `resolve_log_dir` / `save_experiment_result` / `is_experiment_completed`。`primary_small` は `{stage}/results/{raw,derived}`、それ以外の model set は `results/ablation/{model_set}/`。`--dry-run` は末尾に `dry_run/` を付けて隔離。完了判定は manifest の model/config hash 一致時のみスキップ、`--force` で再計算。
  - `paper_summary/schema.py`: 論文集計の共通 19 列スキーマ（`PAPER_SUMMARY_COLUMNS`）。
- **Stage ディレクトリ** `behavioral/`, `v1/`, `v2/`, `v3/`: `primary/` に実験エントリスクリプト、`scripts/build_paper_summary.py`（Behavioral は `analysis/`）に論文集計。`src_legacy/`, `legacy/` は旧実装。
- **設定**: `configs/{models,v1_experiments,v2_experiments,v3_experiments,scale_validation}.yaml`。
- **データ**: `v1/data/processed/` の CSV（EmoBank 3-way、AIPsy 4-split、Phase B 統制）を全 Stage が参照。件数は実行時ログが正本。
- **層・位置の規約**: 層は相対深度 d = l/(L-1) で比較。V1/V2 の介入位置は prompt-end。V3 は joint sequence 上の絶対 token で、YAML の `response_start` は実行時 `candidate_start` に正規化される（詳細は README §4.3）。
- **モデル集合**: `primary_small`（Qwen2.5-1.5B / Llama-3.2-1B / Gemma-3-1B / OLMo-2-1B の Base–Instruct 対）が主。`scale_validation`（Mistral 7B）と `scale_3b`/`scale_7b` は成果物を物理分離した補助解析。

## その他

- `scripts/README.md`: 本番ラッパと集計入口の一覧。
- `iclr2027/`: 論文 LaTeX（`iclr2027_conference2.tex` は旧稿）。再実行前の数値を本文に入れない。
- `demo/`: 論文のブラウザデモ（未追跡。stdlib サーバ + vanilla JS、primary_small の 8 モデル）。使い方は `demo/README.md`、発表原稿は `demo/TALK_SCRIPT.md`（論文の節・数値と対応）、仕様は `demo/SPEC.md`、テストは `tests/test_demo_{service,experiments,web}.py`（`demo/` を `sys.path` に入れて `app.*` を import。モデル不要）。先行研究・研究マップ・心理ガードレールの文面は `demo/web/js/{related,guardrails}.js`。
  - `.venv/bin/python demo/app/server.py --no-model` は GPU 不要（論文データと事前計算のみ）。`--device cuda:0 --preload` はライブ計算、`--enable-experiments` を足すと画面からフル実験を起動できる（いずれも GPU）。
  - モデル呼び出しは `demo/app/engine.py` の単一ワーカースレッドに限定する。デモ専用の α（|α|>1）と合計尤度の表示は「デモ専用（主解析外）」と表示し、保存しない。プロンプト条件は `demo/app/protocols.py`（論文で評価した組だけ）。
  - フル実験（`demo/app/experiments.py`, `demo/scripts/run_experiments.py`）は論文の Stage スクリプトを `run.py` と同じ引数で動かし、出力を `demo/cache/experiments/<実験>/<モデル>/<run_id>/` に隔離する。`results/` や `*/results/` には書かせない。画面では「デモ再計算」として論文値と別の図に出す。Behavioral は 1 モデル約 36 分。GPU 律速なので並列数を増やしても速くならない。
- `scratch/`, `archive/`: 一時スクリプトと旧結果。主結果の再現には使わない。
