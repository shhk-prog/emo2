# Architecture

## Architecture Analysis

### System Overview

emo2 は Python 3.12 の研究基盤である。中核は共有ライブラリ `src/affective_empathy_eval/` で、その上に 4 つの Stage（`behavioral/`、`v1/`、`v2/`、`v3/`）の実験スクリプトが載る。統合 CLI（`run.py`）は Stage を子プロセスとして順に起動する。結果は `results/` に保存され、論文集計（`paper_summary`）がそれを 19 列の共通スキーマに揃えて論文の表を生成する。

付随して、論文原稿（`iclr2027/`）、rebuttal の再解析（`scripts/rebuttal/`、`src/affective_empathy_eval/reanalysis.py`、`scoring_variants.py`）、ブラウザデモ（`demo/`）がある。rebuttal は、既存の保存結果を読む CPU の再解析と、GPU を使う再採点（G1-a、G1-b、G2 の dry-run）の 2 種類を持つ。GPU を使う実行は U0 共通基盤の事前検査を通る。

### Architectural Style

ハイブリッド型のバッチパイプラインである。Web サービスではない。

- 実行の単位は「Stage × モデル family × Base/Instruct」で、各 Stage は独立した実行スクリプトとして起動できる（根拠: `run.py` の `run_behavioral` / `run_v1` / `run_v2` / `run_v3` が `subprocess` で起動、`README.md` §7.3。previous scan, not re-verified）。
- 共有ライブラリ層（測定、モデル登録、保存）は Stage 間で共通に使う（根拠: `src/affective_empathy_eval/__init__.py` の再公開、各 `primary/*.py` の import）。
- 永続化は、JSON の封筒（`execution_success`、`stage`、`experiment_id`、`completed_at`、`results`）を `results/raw` と `results/derived` に書く。完了判定は manifest の model hash と config hash の一致で行う（根拠: `README.md` §4.6、`io.py` の `is_experiment_completed`。previous scan）。
- rebuttal の実行は、run ごとに新しいディレクトリ（`results/rebuttal/<analysis>/<run_id>/`）に manifest を残す。`ReanalysisRun` が入力と出力の SHA-256、Git SHA（未コミット変更の一覧を含む）、コマンド、設定の内容ハッシュを記録する（根拠: `src/affective_empathy_eval/reanalysis.py` の `ReanalysisRun.finish`、今回読了）。
- デモは標準ライブラリ `http.server` の単一プロセスで、モデル呼び出しは単一ワーカースレッドに限る（根拠: `demo/app/server.py` の `ThreadingHTTPServer`、`CLAUDE.md` の記述。previous scan）。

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
  PS --> TAB1["iclr2027 tables"]
  DER --> R8["r8 appendix tables"]
  R8 --> TAB2["ICLR_2027 tables"]
  TAB2 --> PAPER["論文 JP tex"]
  TAB1 --> PAPER
  RB["再解析基盤 reanalysis.py"] --> RBR["results rebuttal"]
  SV["採点バリアント scoring_variants.py"] --> RB
  U0["U0共通基盤 scripts rebuttal"] --> RBR
  RCFG["Rebuttal Configs"] --> U0
  RCFG --> RB
  DEMO["デモサーバ server.py"] --> LIK
  DEMO --> DCACHE["demo cache"]
```

テキスト代替: 統合 CLI は 4 つの Stage を起動する。各 Stage は尤度計算と（V1 以降）活性化フック・介入を使い、保存と完了判定を経て `results/` に書く。`results/derived` は論文集計に入り、論文の表になる。論文の表の入力は 2 系統（`iclr2027/tables`、`ICLR_2027/tables`）で、後者は `r8_appendix_supplement_tables.py` が書き、論文の JP tex が読む。rebuttal 側は、再解析基盤と採点バリアントが CPU で保存済み結果を読んで `results/rebuttal` に書き、U0 共通基盤は GPU を使う実行の前検査と記録を担う。rebuttal の設定は `configs/rebuttal_*.yaml` にある。デモサーバは尤度計算を呼び、結果を `demo/cache` に残す。

### Data Flow

1. 入力: 刺激 CSV（`v1/data/processed/`）とモデル定義（`configs/models.yaml`）。
2. 測定: プロンプトを組み、候補 JSON（81 または 729）の条件付き対数尤度を計算し、Softmax 期待値 E[V]、E[A] を得る（`likelihood.py`）。V1 以降は隠れ状態の取得と介入（加算、部分空間除去）を行う（`models/hooks.py`、`interventions.py`）。
3. 保存: 封筒形式の JSON を `results/raw` に書き、要約を `results/derived` に書く。失敗・拒否・パース不能も削除せず理由付きで残す（AGENTS.md §1.3）。
4. 集計: `paper_summary` が derived を読み、19 列の CSV と LaTeX 表を作る（`scripts/build_all_paper_summaries.py`、`scripts/generate_paper_results_tables.py`）。集計は再計算をしない。
5. rebuttal（CPU）: R2、R3、R4、R5、R6、R7 と R2b、R2c、G1 の後処理は、既存の `behavioral/results/raw/`、`v1/results/derived/`、`v3/results/` を読み、結果を `results/rebuttal/<analysis>/<run_id>/` に書く。既存ファイルは変更しない（`ReanalysisRun` の `_target` が上書きを拒否する）。
6. rebuttal（GPU）: G2 の dry-run は U0 の承認検査を通してから、モデルを固定 revision で読み込み、活性化の置換結果を保存する。G1-a と G1-b の再採点（`g1_rescore_*.py`）は U0 を import せず、`reanalysis`、`scoring_variants`、`likelihood`、`registry` を使い、候補ごとの summed log-likelihood（`raw_scores.npz`）を保存する（`developer-scan.md` の pass 1 依存分析の引き継ぎ。今回は import 文の再確認をしていない）。後処理（CPU）は保存済みの値から代替スコアを作る。
7. 論文: 論文原稿は表を `\input` で読む。

### Key Design Decisions

- モデル定義の一元化: `configs/models.yaml` が唯一の正本で、未知 family は `KeyError` にする（Qwen へ落とさない）。本番は revision 必須（根拠: `models/registry.py`、`configs/models.yaml`。previous scan）。
- 測定の固定プロトコル: `normalize_length: true` と `temperature: 1.0` を `validate_sequence_likelihood_protocol` で強制する（根拠: `likelihood.py` の関数一覧、`README.md` §4.2）。rebuttal の G1 は同じプロトコルで再計算し、summed log-likelihood とトークン数を追加保存する（`configs/rebuttal_g1_scoring.yaml` の冒頭）。
- 追記専用の結果: `save_experiment_result` は既存ファイルを消す前に親が `raw`、`derived`、`dry_run` ならアーカイブへコピーする。`--dry-run` の出力は `dry_run/` に隔離する（根拠: `README.md` §4.6。previous scan）。
- 主解析と感度分析の分離: rebuttal の再解析は既存結果を読むだけで、`role` を `rebuttal_sensitivity_or_supplementary_analysis`、`replaces_primary_analysis` を false として manifest に記録する（根拠: `reanalysis.py` の `finish`、今回読了）。
- GPU 実行の事前検査: U0 基盤は承認の記録と SLURM ジョブ ID がなければ、出力先を作る前に拒否する（根拠: `scripts/rebuttal/u0_gates.py` の docstring。pass 1 の読了の引き継ぎ）。
- 未確定値は null で置き、仮値を置かない: `configs/rebuttal_g3.yaml`、`g4`、`g5` の `upstream` は全部 null。dry-run と本番の起動時に拒否する（`configs/rebuttal_g2.yaml` の `upstream` の値は 2026-11-17 に確定して、null ではない）。
- 実行環境の固定: G2 の dry-run と本番は、`experiment.environment_pin`（host `iag-03`、NVIDIA H100 NVL）と一致する環境だけで起動できる。別の GPU の結果は直接プールしない（`configs/rebuttal_g2.yaml` のコメント）。
- 数値計算の規約（G2）: 置換用の活性を、尤度計算と同じ形（81 候補のバッチ、固定長 `pad_to: 320`）の前向き計算の中で取る（`capture_mode: batch_aligned`）。旧方式（`legacy_single`）の値とは直接プールしない（`configs/rebuttal_g2.yaml`、`docs/rebuttal_g2_batch_aligned_capture/task.md`）。
- 論文の表の所在: 二系統（後述の Improvement Opportunities）。

### Improvement Opportunities

- 論文の表の出力先を一本化する。現状は集計スクリプトの既定 `iclr2027/tables/`（追跡）と、論文が読む `iclr2027/ICLR_2027/tables/`（未追跡）が並存し、さらに `iclr2027/ICLR 2027_JP/tables/`（未追跡）が R4、R5 の再現入力として使われる。同名 43 件のうち 33 件は内容が異なる（`developer-scan.md` を参照）。
- モデル ID の直書きを `configs/models.yaml` へ寄せる。対象は `scripts/run_candidate_space_sensitivity.py`（既定値）、`scripts/rebuttal/g1_select_env_check_ids.py`（`MODEL_ID`）、`models/registry.py` の層数・次元の静的表（pass 1 の記録。今回は再確認していない）。
- 巨大な stage スクリプトと rebuttal スクリプトを、測定・保存・統計の共有関数へ分割する（`g3_independent_gate.py` 1369 行、`g5_e4_redesign.py` 1141 行、`g2_positive_control.py` 1024 行、`g1_postprocess_behavioral.py` 1064 行）。
- `sys.path` を操作する import（`# noqa: E402` が多数）を、パッケージ化された import に置き換える。rebuttal の `u0_*` の兄弟 import は、スクリプトのディレクトリが `sys.path` に入ることに依存する。
- 作業記録と結果の食い違いの解消（`docs/rebuttal_iclr2027/task.md`、`docs/rebuttal_g2_batch_aligned_capture/task.md`、`docs/rebuttal_r2c_g1b_postprocess/task.md`、`pending_and_approvals.md`）。
- legacy 系ディレクトリ（`src_legacy/`、`legacy/`、`archive/`）の扱いを決める（pass 1 の記録）。
- `requirements.txt` と `pyproject.toml` の依存を揃える（pass 1 の記録）。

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

テキスト代替: 研究者が統合 CLI を実行する。CLI はモデル登録から固定 revision を得て、Stage スクリプトを子プロセスで起動する。Stage は尤度計算で期待値を求め、結果を保存する。V3 では RQ1 の gate が GO のときだけ後続を進め、そうでなければ終了コード 2 で止まる（previous scan の記述を引き継ぎ、今回は `run.py` の本体を読んでいない）。

### 論文表の生成と読込

```mermaid
sequenceDiagram
  participant D as results derived
  participant P as build_all_paper_summaries
  participant G as generate_paper_results_tables
  participant T as iclr2027 tables
  participant X as r8 appendix tables
  participant A as ICLR_2027 tables
  participant J as 論文 JP tex
  P->>D: 各 Stage の derived を読む（再計算しない）
  P->>P: 19 列スキーマで検証
  G->>T: 既定 out-dir へ LaTeX と Markdown を書く
  X->>A: out-dir を指定して書く（--out-dir 必須）
  J->>A: \input で読む（3717、3718、3725、5639、5646、7520、9972、10016 行）
  Note over T,J: T の再生成は J の表を変えない
```

テキスト代替: 集計は derived を読み、19 列で検証する。`generate_paper_results_tables` と各 `summarize_*` は既定で `iclr2027/tables/`（追跡）に書く。`r8_appendix_supplement_tables` は `--out-dir` で指定した `iclr2027/ICLR_2027/tables/` に書く。論文の JP tex は `ICLR_2027/tables/` を読むため、前者を再生成しても論文の表は変わらない（`developer-scan.md` の確認による。論文本文は読んでいない）。

### rebuttal の CPU 再解析（既存結果の読み取りだけ）

```mermaid
sequenceDiagram
  participant D as 研究者
  participant G as rebuttal スクリプト
  participant Y as configs rebuttal yaml
  participant B as ReanalysisRun
  participant S as scoring_variants
  participant O as results rebuttal
  D->>G: --config で yaml を指定して実行
  G->>Y: load_config（内容の SHA-256 を取る）
  G->>B: start（run_id と出力先。既存なら拒否）
  B->>G: register_input（入力の SHA-256）
  G->>S: 採点バリアントの確率と期待値（G1 の後処理）
  G->>B: write_csv、write_json（出力の SHA-256）
  B->>O: 新しい run ディレクトリに書く
  B->>O: finish で manifest.json を書く
```

テキスト代替: rebuttal のスクリプトは `--config` の yaml を読み、`ReanalysisRun` で新しい run ディレクトリを作る。入力は登録して SHA-256 を残し、出力は書くたびに SHA-256 を記録する。G1 の後処理は `scoring_variants` で確率を求める。既に存在する出力先と出力ファイルには書かない。完了時に manifest を書き、例外で終わった場合は `status: failed` の manifest を残す（`reanalysis.py` の `__exit__`）。

### rebuttal の GPU 実行（U0 の検査を通す）

```mermaid
sequenceDiagram
  participant D as 研究者
  participant G as g2 スクリプト
  participant U as U0 gates
  participant M as U0 model
  participant O as results rebuttal
  D->>G: --run-kind dry_run --approval-ref ...
  G->>U: 環境の固定と承認の記録を確認
  alt 不足、または環境が一致しない
    U-->>G: 拒否（出力先を作らない）
  else 揃っている
    G->>M: 固定 revision のモデルを読み、batch_aligned で捕捉
    M-->>G: 活性と尤度
    G->>O: 新しい run ディレクトリに manifest と記録を書く
  end
```

テキスト代替: GPU を使う G2 の実行は、まず U0 の承認と環境の固定（`iag-03`、H100 NVL）を確認する。不足していれば出力先を作らずに拒否する。揃っていれば、固定 revision のモデルを読み、置換用の活性を尤度計算と同じバッチ形で捕捉して、結果と manifest を新しい run ディレクトリに書く。G1-a と G1-b の再採点は、U0 の承認検査を通らない（`g1_rescore_*.py` の import に U0 がないことを pass 1 で確認。今回は import 文を再確認していない）。このため、G1 の GPU 実行の承認は U0 の検査ではなく、作業記録上の個別承認に依る。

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

テキスト代替: ブラウザは `POST /api/measure` を送る。サーバは DemoService に依頼し、DemoEngine の単一ワーカーが尤度計算で期待値を求める。結果は JSON でブラウザに返る。モデル呼び出しは単一ワーカーに限るため、並列化しても速くならない（`demo/` の記述。previous scan）。
