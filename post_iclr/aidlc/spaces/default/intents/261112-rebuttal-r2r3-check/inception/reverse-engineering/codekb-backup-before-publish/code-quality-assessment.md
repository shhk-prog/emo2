# Code Quality Assessment — emo2

調査項目「4. テストの構成とカバレッジ状況」と「5. 技術的課題と改善候補」に対応する。数値は 2026-11-12 に `.venv`（Python 3.12.3）で実行した結果で、作業ツリーは変更していない（テストは `-p no:cacheprovider` で実行し、実行後に新規・変更ファイルが無いことを確認）。

## 1. テストの構成

### 1.1 テストディレクトリ

| 場所 | ファイル数 | 収集 | 実行結果 |
|---|---|---|---|
| `tests/` | テスト 25 + ハーネス `run_all_v3_dryruns.py`（`test_` 接頭辞でないため収集外） | 既定 `testpaths` | **175 passed, 2 deselected（slow）, 5 warnings, 43.78s**（wall 46.1s） |
| `v1/tests/` | 5 | 既定外。明示指定で実行 | **15 passed, 2.13s** |
| `v3/tests/` | 1 | 既定外 | **収集エラー 1**: `ModuleNotFoundError: No module named 'v3.src'`（L18。旧 `v3/src/` は `v3/src_legacy/` に改名済み） |

実行コマンド:

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/python -m pytest v1/tests -q -p no:cacheprovider
.venv/bin/python -m pytest v1/tests v3/tests -q -p no:cacheprovider   # v3 で収集エラー
```

警告 5 件はすべて `tests/test_confirmatory_pipeline.py::test_v2_confirmatory_analysis_dry_run` の statsmodels 由来（`SingularMatrixWarning` 3、`ConvergenceWarning` 2）。dry-run の合成データで LMM の乱効果分散が境界に張り付いたもの（推測）。

slow テスト 2 件は未実行（Hugging Face から Qwen2.5 トークナイザーを取得する `tests/test_likelihood.py:613`、全 dispatch コマンドの argparse 互換を検査する `tests/test_production_entrypoints.py:100`）。

### 1.2 テストとモジュールの対応（静的）

| テストファイル | 件数（`def test_`） | 対象 |
|---|---|---|
| `test_likelihood.py` | 22（うち slow 1） | `likelihood`, `prompts`, `data` |
| `test_pre_production_fixes.py` | 25 | `geometry`, `interventions`, `likelihood`, `manifests`, `statistics`, Behavioral 集計、V1 `summarize_phase_c.py` |
| `test_model_registry_and_adapters.py` | 14 | `models.registry`, `models.adapters`, `data`, `run` |
| `test_rq3_net_causal_effect.py` | 14 | `geometry`, `interventions`, `prompts` |
| `test_demo_service.py` / `test_demo_experiments.py` / `test_demo_web.py` | 9 / 8 / 2 | `demo/app/*`, `demo/scripts/build_replay_data.py` |
| `test_paper_summary_invariants.py` | 8 | `paper_summary.schema` と既存成果物 |
| `test_refinement_suite.py` | 8 | `geometry`, `likelihood`, `manifests`, `models.hooks`, `statistics` |
| `test_interventions.py` | 7 | `interventions` |
| `test_confirmatory_pipeline.py` | 6 | `geometry`, `likelihood`, `prompts`、V2 confirmatory dry-run |
| `test_v3_interventions_sanity.py` | 6 | `models.adapters`, `models.hooks` |
| `test_geometry.py`, `test_statistics.py`, `test_phase_c_tokenization_and_anchors.py` | 5 / 5 / 5 | 各モジュール |
| `test_io_modular.py`, `test_execution_skip_caching.py`, `test_production_entrypoints.py`（slow 1） | 4 / 4 / 4 | `io`, `run`、Behavioral・V1・V3 primary の引数・スキップ |
| `test_v1_refinements.py`, `test_v1_token_and_probe_alignment.py`, `test_v3_causal_extensions.py`, `test_v3_prerun_fixes.py` | 4 / 4 / 4 / 4 | `statistics`, `likelihood`, `optimal_transport`, `data`, `run` |
| `test_behavioral_coupling.py`, `test_behavioral_specificity.py`, `test_models_hooks.py` | 3 / 1 / 1 | `statistics`、Behavioral AIPsy 集計、`models.hooks` |

テストの性格: 大半はモデル重みを使わない単体テストと、primary スクリプトの `--dry-run` / 引数構築を検査する結合テスト。多くのテストファイル名（`pre_production_fixes`, `refinement_suite`, `v3_prerun_fixes` など）は過去の修正作業単位で、対象モジュール単位ではない。

### 1.3 カバレッジ

**計測不可（pytest-cov 未導入）**。`pyproject.toml` にカバレッジ設定も無い。以下は静的な対応付けによる推定である。

| 区分 | モジュール | 既定スイートからの直接テスト |
|---|---|---|
| 本番経路・テストあり | `run`, `likelihood`, `io`, `manifests`, `prompts`, `data`, `geometry`, `statistics`, `interventions`, `models.registry`, `models.adapters`, `models.hooks`, `paper_summary.schema` | あり |
| 本番経路・既定テストなし | `intervention`（V1 Phase C/E6 の `PyTorchActivationPatcher`）, `affect_directions`, `paper_summary.common` | 無し（`intervention` は `v1/tests` のみ） |
| 本番未使用・テストあり | `optimal_transport` | あり |
| 本番未使用・テストなし（既定） | `controls`, `diagnostics`, `evaluation`, `extraction`, `metrics`, `probing`, `schemas`, `splits` | 無し（`metrics`, `probing`, `schemas` は `v1/tests` のみ） |
| Stage primary スクリプト | 19 本 | dry-run・引数構築・スキップ判定のみ。実モデル経路（`run_real_*` 系）は GPU 前提のため自動テスト対象外 |

推定: ライブラリの本番経路 16 モジュール中 13 モジュールは既定スイートで直接テストされる。行カバレッジは未知であり、org 既定の 80% 行カバレッジ下限（`mvp`/`feature` 等のスコープで適用）への適合は判断できない。

## 2. 静的解析（Ruff）

設定: `pyproject.toml` `[tool.ruff]`（line-length 100, select `E,F,I,UP,N`, `exclude` なし）。`exclude` が無いため `archive/`・legacy を含む全 1,008 ファイルが対象になる。

### 2.1 `ruff check .`

**4,967 件**（自動修正可能 1,074 件、unsafe 込みでさらに 68 件）。

| ルール | 件数 | ルール | 件数 |
|---|---|---|---|
| E501 line-too-long | 2,776 | E402 import 位置 | 78 |
| N806 関数内大文字変数 | 556 | F541 f-string 置換なし | 75 |
| I001 import 順 | 280 | E701 1 行複文 | 65 |
| F401 未使用 import | 245 | F841 未使用変数 | 61 |
| UP006 PEP 585 | 230 | N803 引数名 | 37 |
| E741 曖昧な変数名 | 196 | F811 再定義 | 22 |
| UP045 / UP015 / UP035 | 98 / 95 / 93 | F821 未定義名 | 8（すべて archive・legacy 内） |

ディレクトリ別: `src` 479、`tests` 205、`behavioral` 96、`v1/primary` 382、`v2/primary` 479、`v3/primary` 514、`scripts` 401、`demo` 0。

`src` の内訳: E501 140, UP006 83, UP045 76, N806 46, UP035 36, I001 25, F401 24, N803 22, UP007 10, UP017 5, UP015 4, E731 3, E402 2, N812 1, F841 1, UP028 1。

本番コード（archive・legacy 以外）で意味のある指摘: `F811` 9 件（Stage スクリプトの関数内で manifest 関数を再 import）、`E722` bare except 4 件（`scripts/summarize_behavioral_aipsy.py:52`, `v2/scripts/dump_tables.py` 3 件）。`F821`（未定義名）は本番コードに 0 件。

### 2.2 `ruff format --check .`

**222 ファイル要整形 / 786 ファイル整形済み**。`src` 21/27、`tests` 21/26、`behavioral` 4/7、`v1/primary` 7/10、`v2/primary` 4/5、`v3/primary` 4/5、`scripts` 15/17 が要整形。`demo` は 13 ファイルすべて整形済み。

`CLAUDE.md` は変更後に `ruff check` と `ruff format --check` を実行するよう求めているが、現状のベースラインは両方とも失敗する。

## 3. 品質指標（3 段階評価）

| 観点 | 評価 | 根拠 |
|---|---|---|
| 命名の明確さ | good | 関数名が処理を表す（`resolve_joint_stage_index`, `canonicalize_prompt_candidate_boundary`）。N806 は数式由来の `X_train` 等 |
| 関数の大きさ | fair | ライブラリは概ね短い。primary スクリプトは 1,000 行超が 7 本（最大 `v1/primary/run_phase_c.py` 1,837 行） |
| エラー処理 | good | 境界外 index・未知 family・プロトコル逸脱は例外で即失敗（`resolve_joint_stage_index`, `load_model_set`, `validate_sequence_likelihood_protocol`）。`io.is_experiment_completed` と `archive_existing_file` は広い `except Exception` で警告して続行 |
| テストの存在 | fair | ライブラリ中核は既定テストあり。カバレッジ不明、`v3/tests` 破損、V1 介入 API は既定テスト無し |
| 重複 | fair | 2 系統の介入 API、2 つの `compute_prompt_hash`、2 つの FDR 関数、2 つの RSA 関数 |
| デッドコード | poor | 本番未使用モジュール 9 個、legacy ディレクトリ多数、F401 245 件 |
| ドキュメント | good | README 群・`AGENTS.md`・作業記録・日本語 docstring が充実。一部に現状との不一致あり（§5） |
| CI/CD | poor | パイプライン・pre-commit・Makefile が無い |

## 4. 技術的負債シグナル

- TODO/FIXME/HACK コメント: 本番コードに 0 件
- `noqa` / `type: ignore`: `src` と Stage primary に計 25 か所
- ハードコード: `KNOWN_MODEL_DIMS` に 28 モデル ID（`models/registry.py` L11–45）
- 巨大ファイル（>500 行・多責務）: Stage primary 19 本中 12 本が 700 行超（V1 Phase A/B/C/E6、V2 4 本、V3 4 本）
- git 管理下の生成物: `__pycache__/*.pyc` 32 件、`demo/cache/examples_qwen.json.bak_20261011T160223Z`
- 秘密情報: ハードコードされた鍵は確認されない。`v1/.env.example` のみ追跡

## 5. 技術的課題と改善候補（優先度順）

**すべて提案であり、本スキャンでは実装していない。** 実験仕様（刺激・モデル・プロンプト・推論パラメータ・指標・統計モデル）に触れるものは、着手時に `docs/decision_log.md` へ記録し主解析を置き換えないことが前提（`CLAUDE.md`）。results 配下は追記専用のため、成果物の修正・削除は含めない。

### P1（再現性・正しさに関わる）

| # | 課題 | 根拠 | 改善候補 |
|---|---|---|---|
| P1-1 | CLI の `--base-model` / `--instruct-model` override で pinned revision が外れる | `models/registry.py` L491–495（`ModelSpec(model_id=..., format=...)` で revision を渡さない） | override 時は revision を必須にするか明示的にエラーにする。合わせて manifest に `None` を `"main"` と記録する 20 か所を見直す |
| P1-2 | V3 primary が `resolve_output_dirs` を使わず、`--model-set` を変えても出力先が `v3/results/` のまま。`get_registry()` を model_set 無指定で呼ぶ | `v3/primary/run_rq1_state_induction.py` L891–899, L927（他の V3 primary も同じ構成と推測） | V2 と同じ出力解決に揃え、registry 呼び出しに `args.model_set` を渡す。現在は primary_small 以外で V3 を回す運用が無いため影響は潜在的（推測） |
| P1-3 | V3 ゲートファイルが family 非依存の単一パス | 同 L925, L1032（`derived_dir / "v3_gate_decision.json"`） | `--family` を変えて RQ1 を回すと derived 側の判定が上書きされる（family 別の記録は raw 側 `v3_rq1_gate_{family}.json` に残る）。複数 family を並行実行すると `run.py` が別 family の判定を読む余地がある（推測）。family 名入りのパスにするか、内容の family を照合する |
| P1-4 | `resolve_architecture_dims` と `get_family_by_model_id` の部分文字列一致フォールバック | `models/registry.py` L96–99, L375–376 | 未登録 ID が類似 ID の次元・family に誤解決され得る。完全一致以外は `KeyError` にする（未知 family を Qwen に落とさない既存方針と一貫させる） |
| P1-5 | `compute_prompt_hash` が 2 種類（`manifests` は先頭 16 桁、`prompts` は 64 桁） | `manifests.py` L160–162, `prompts.py` L52–54。Stage は前者、demo は後者 | 名前を分けるか一本化する。manifest 照合での取り違えを防ぐ |

### P2（保守性・検証基盤）

| # | 課題 | 根拠 | 改善候補 |
|---|---|---|---|
| P2-1 | カバレッジが計測できない | pytest-cov 未導入、設定なし | dev 依存に `pytest-cov` を追加し、`--cov=affective_empathy_eval` をオプションで実行できるようにする（依存追加は指示時のみ） |
| P2-2 | CI が無い | `.github/` 等なし | GPU 不要の既定 pytest と `ruff check src tests` を CI で回す。GPU ジョブは対象外 |
| P2-3 | `v3/tests/test_causal_extensions.py` が収集不能 | `ModuleNotFoundError: v3.src` | `src_legacy` への参照に直すか、`tests/test_v3_causal_extensions.py` と重複するなら legacy 扱いにする |
| P2-4 | Ruff ベースラインが大量に失敗し、規約の「変更後に ruff を通す」が機能しない | §2 | `[tool.ruff] extend-exclude` に `archive`, `scratch`, `**/legacy`, `**/src_legacy` を入れ、本番コードだけをベースライン化する。整形の一括適用は無関係な差分を生むため別作業にする |
| P2-5 | 本番未使用のライブラリモジュール 9 個 | `component-inventory.md` | legacy サブパッケージへ移すか削除候補として整理し、`__init__.py` の再エクスポートを縮小する。`v1/tests` の扱いも合わせて決める |
| P2-6 | 介入 API の 2 系統（`intervention` / `interventions`）と重複ユーティリティ | §3 | V1 Phase C/E6 の `PyTorchActivationPatcher` を `models.hooks` ベースに寄せるかを検討。数値互換が必要なため、実施時は決定ログに記録 |
| P2-7 | 依存宣言の乖離 | `dependencies.md` §1 | `requirements.txt` に `statsmodels`・`tqdm` を追加、numpy を明示宣言、未使用依存（`openai`, `requests`, `python-dotenv`, `seaborn` など）の要否を確認 |
| P2-8 | `configs/scale_validation.yaml` が未参照で、記載データパスも存在しない | grep、`ls data` | 削除するか、`run_scale_validation.py` が読むように整合させる |

### P3（衛生・文書）

| # | 課題 | 根拠 | 改善候補 |
|---|---|---|---|
| P3-1 | `__pycache__/*.pyc` 32 件と `.bak` ファイルが追跡されている | `git ls-files` | `git rm --cached` で追跡を外す（`.gitignore` には既に記載） |
| P3-2 | 文書と現状の不一致 | `CLAUDE.md` の「`v3/tests` は現在空」「`demo/` は未追跡」は事実と異なる | `CLAUDE.md` を現状に合わせる |
| P3-3 | CWD 依存の相対パス | `run.py`, `io.py`, primary の `--config` 既定値 | `registry.py` と同じくリポジトリルート基準で解決する。README で「ルートから実行」を明記する案でもよい |
| P3-4 | `import affective_empathy_eval` が torch 等を eager import | `__init__.py` L8–186 | 遅延 import（`__getattr__`）にして軽量にする |
| P3-5 | 1,000 行超の primary スクリプト 7 本 | `code-structure.md` | dry-run 用モック・保存・統計部分を関数単位に切り出す（実験仕様は変えない） |
| P3-6 | デモサーバに認証が無い | `demo/app/server.py`、既定 `127.0.0.1` | `--host` を外部公開する場合は `--enable-experiments`（GPU ジョブ起動）を併用しない注意書きを README に追加 |
| P3-7 | `trust_remote_code=True` が 26 か所 | grep | 対象 4 ファミリーは transformers 標準実装で動くため不要の可能性がある（推測）。外す場合は数値同一性を確認 |
| P3-8 | 作業記録の三点セット欠落 | `docs/` 87 ディレクトリ中 11 で `task.md`/`implementation_plan.md`/`walkthrough.md` のいずれかが欠ける（`docs/archive/`, `docs/infrastructure/` を含む。うち 5 ディレクトリは macOS 生成物以外のファイルが無い） | 規約上の必須ではあるが既存レポートは上書きしない方針のため、補完は任意 |
