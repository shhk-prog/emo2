# Architecture

## Architecture Analysis

### System Overview

emo2 は Python 3.12 の研究基盤である。中核は共有ライブラリ `src/affective_empathy_eval/` で、その上に 4 つの Stage（`behavioral/`、`v1/`、`v2/`、`v3/`）の実験スクリプトが載る。統合 CLI（`run.py`）は Stage を子プロセスとして順に起動する。結果は `results/` に保存され、論文集計（`paper_summary`）がそれを 19 列の共通スキーマに揃えて論文の表を生成する。付随して、論文原稿（`iclr2027/`）、rebuttal の再解析（`scripts/rebuttal/`、`reanalysis.py`）、ブラウザデモ（`demo/`）がある。

### Architectural Style

ハイブリッド型のバッチパイプラインである。Web サービスではない。

- 実行の単位は「Stage × モデル family × Base/Instruct」で、各 Stage は独立した実行スクリプトとして起動できる（根拠: `run.py` の `run_behavioral` / `run_v1` / `run_v2` / `run_v3` が `subprocess` で起動、`README.md` §7.3）。
- 共有ライブラリ層（測定、モデル登録、保存）は Stage 間で共通に使う（根拠: `src/affective_empathy_eval/__init__.py` の再公開、各 `primary/*.py` の import）。
- 永続化は、JSON の封筒（`execution_success`、`stage`、`experiment_id`、`completed_at`、`results`）を `results/raw` と `results/derived` に書く。完了判定は manifest の model hash と config hash の一致で行う（根拠: `README.md` §4.6、`io.py` の `is_experiment_completed`）。
- デモは標準ライブラリ `http.server` の単一プロセスで、モデル呼び出しは単一ワーカースレッドに限る（根拠: `demo/app/server.py` の `ThreadingHTTPServer`、`CLAUDE.md` の記述）。

### Component Relationships

```mermaid
flowchart LR
  CLI["統合CLI run.py"] --> BEH["Behavioral段"]
  CLI --> V1["V1段"]
  CLI --> V2["V2段"]
  CLI --> V3["V3段"]
  BEH --> LIK["尤度計算 likelihood.py"]
  V1 --> LIK
  V2 --> LIK
  V3 --> LIK
  V1 --> HOOK["活性化フックと介入"]
  V2 --> HOOK
  V3 --> HOOK
  LIK --> REG["モデル登録 registry.py"]
  HOOK --> REG
  REG --> CFG["設定ファイル models.yaml"]
  BEH --> IO["保存と完了判定 io.py"]
  V1 --> IO
  V2 --> IO
  V3 --> IO
  IO --> DER["results raw と derived"]
  DER --> PS["論文集計 paper_summary"]
  PS --> TAB["iclr2027 tables"]
  PAPER["論文原稿 ICLR_2027"] --> TAB
  RB["再解析基盤 reanalysis.py"] --> DER
  U0["U0共通基盤 scripts rebuttal"] --> RBR["results rebuttal"]
  RB --> RBR
  DEMO["デモサーバ server.py"] --> LIK
  DEMO --> DCACHE["demo cache"]
```

テキスト代替: 統合 CLI は 4 つの Stage を起動する。各 Stage は尤度計算と（V1 以降）活性化フック・介入を使い、保存と完了判定を経て `results/` に書く。`results/derived` は論文集計に入り、論文の表（`iclr2027/tables` または `ICLR_2027/tables`）になる。rebuttal 側は再解析基盤と U0 共通基盤が `results/rebuttal` に書く。デモサーバは尤度計算を呼び、結果を `demo/cache` に残す。

### Data Flow

1. 入力: 刺激 CSV（`v1/data/processed/`）とモデル定義（`configs/models.yaml`）。
2. 測定: プロンプトを組み、候補 JSON（81 または 729）の条件付き対数尤度を計算し、Softmax 期待値 E[V]、E[A] を得る（`likelihood.py`）。V1 以降は隠れ状態の取得と介入（加算、部分空間除去）を行う（`models/hooks.py`、`interventions.py`）。
3. 保存: 封筒形式の JSON を `results/raw` に書き、要約を `results/derived` に書く。失敗・拒否・パース不能も削除せず理由付きで残す（AGENTS.md §1.3）。
4. 集計: `paper_summary` が derived を読み、19 列の CSV と LaTeX 表を作る（`scripts/build_all_paper_summaries.py`、`scripts/generate_paper_results_tables.py`）。集計は再計算をしない。
5. 論文: 論文原稿は表を `\input` で読む。

### Key Design Decisions

- モデル定義の一元化: `configs/models.yaml` が唯一の正本で、未知 family は `KeyError` にする（Qwen へ落とさない）。本番は revision 必須（根拠: `models/registry.py`、`configs/models.yaml`）。
- 測定の固定プロトコル: `normalize_length: true` と `temperature: 1.0` を `validate_sequence_likelihood_protocol` で強制する（根拠: `likelihood.py` の関数一覧、`README.md` §4.2）。
- 追記専用の結果: `save_experiment_result` は既存ファイルを消す前に親が `raw`、`derived`、`dry_run` ならアーカイブへコピーする。`--dry-run` の出力は `dry_run/` に隔離する（根拠: `README.md` §4.6）。
- 主解析と感度分析の分離: rebuttal の再解析は既存結果を読むだけで、出力は新しい run ディレクトリに作り、manifest に Git SHA、入力と出力の SHA-256 を残す（根拠: `reanalysis.py` の docstring）。
- GPU 実行の事前検査: U0 基盤は `--approval-ref` と SLURM ジョブ ID がなければ、出力先を作る前に拒否する（根拠: `scripts/rebuttal/u0_gates.py` の docstring）。
- 論文の表の所在: 表の生成先は二系統に分かれている（後述の Improvement Opportunities）。

### Improvement Opportunities

- 論文の表の出力先を一本化する。現状は集計スクリプトの既定 `iclr2027/tables/`（追跡）と、論文が読む `iclr2027/ICLR_2027/tables/`（未追跡）が並存する。
- モデル ID の直書きを `configs/models.yaml` へ寄せる。対象は `scripts/run_candidate_space_sensitivity.py`（既定値）、`scripts/rebuttal/g1_select_env_check_ids.py`（`MODEL_ID`）、`models/registry.py` の層数・次元の静的表。
- 巨大な stage スクリプト（1000 行超が 7 件）を、測定・保存・統計の共有関数へ分割する。
- `sys.path` を操作する import（`# noqa: E402` が多数）を、パッケージ化された import に置き換える。
- legacy 系ディレクトリ（`src_legacy/`、`legacy/`、`archive/`）の扱いを決める。
- `requirements.txt` と `pyproject.toml` の依存を揃える。

## Interaction Diagrams

### 本番 Stage の実行（V3 の例）

```mermaid
sequenceDiagram
  participant U as 研究者
  participant C as 統合CLI
  participant R as モデル登録
  participant S as Stageスクリプト
  participant L as 尤度計算
  participant I as 保存と完了判定
  U->>C: stage v3 と model-set primary_small
  C->>R: resolve_models_from_args
  R-->>C: 固定 revision を持つ family 設定
  C->>S: 子プロセス起動（PYTHONPATH に src）
  S->>L: 81 候補の条件付き尤度
  L-->>S: E[V] と E[A]
  S->>I: save_experiment_result
  C->>C: v3_gate_allows_continuation
  alt RQ1 の gate が GO
    C->>S: RQ2、RQ3、Confirmatory
  else GO ではない
    C-->>U: 終了コード 2
  end
```

テキスト代替: 研究者が統合 CLI を実行する。CLI はモデル登録から固定 revision を得て、Stage スクリプトを子プロセスで起動する。Stage は尤度計算で期待値を求め、結果を保存する。V3 では RQ1 の gate が GO のときだけ後続を進め、そうでなければ終了コード 2 で止まる。

### 論文表の生成と読込

```mermaid
sequenceDiagram
  participant D as results derived
  participant P as build_all_paper_summaries
  participant G as generate_paper_results_tables
  participant T as iclr2027 tables
  participant X as r8 appendix tables
  participant J as 論文 JP tex
  P->>D: 各 Stage の derived を読む（再計算しない）
  P->>P: 19 列スキーマで検証
  G->>T: LaTeX と Markdown を書く（既定の out-dir）
  X->>J: ICLR_2027 tables に書く
  Note over J: tables を入力として読む
```

テキスト代替: 集計は derived を読み、19 列で検証する。`generate_paper_results_tables` は既定で `iclr2027/tables/` に書き、`r8_appendix_supplement_tables` は `iclr2027/ICLR_2027/tables/` に書く。論文の tex は `ICLR_2027/tables/` を読むため、前者を再生成しても論文の表は変わらない。

### rebuttal の再解析（GPU 実行の場合）

```mermaid
sequenceDiagram
  participant D as 研究者
  participant G as rebuttal スクリプト
  participant U as U0 gates
  participant V as scoring_variants
  participant B as ReanalysisRun
  participant O as results rebuttal
  D->>G: configs rebuttal の yaml で実行
  G->>U: approval-ref と SLURM ジョブ ID を確認
  alt 不足している
    U-->>G: GateError（出力先を作らず拒否）
  else そろっている
    G->>V: 採点バリアントの確率
    G->>B: 実行記録（git SHA、入力と出力の SHA-256）
    B->>O: 新しい run ディレクトリにだけ書く
  end
```

テキスト代替: GPU を使う rebuttal 実行は、まず U0 gates で承認の記録と SLURM ジョブ ID を確認する。不足していれば出力先を作らずに拒否する。そろっていれば採点バリアントで確率を求め、再解析の run として manifest 付きで新しい run ディレクトリに書く。

### デモでの計測リクエスト

```mermaid
sequenceDiagram
  participant B as ブラウザ
  participant S as デモサーバ server.py
  participant V as DemoService
  participant E as DemoEngine 単一ワーカー
  participant L as 尤度計算
  B->>S: POST /api/measure
  S->>V: 計測を依頼
  V->>E: 単一ワーカーへ投入
  E->>L: 期待値の評価
  L-->>E: E[V] と E[A]
  E-->>V: 結果
  V-->>S: JSON
  S-->>B: 応答
```

テキスト代替: ブラウザは `POST /api/measure` を送る。サーバは DemoService に依頼し、DemoEngine の単一ワーカーが尤度計算で期待値を求める。結果は JSON でブラウザに返る。モデル呼び出しは単一ワーカーに限るため、並列化しても速くならない（`demo/` の記述）。
