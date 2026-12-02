# Architecture — emo2

## Architecture Analysis

### System Overview

emo2 は **単一リポジトリのバッチ型研究パイプライン** である。中心に共有ライブラリ `affective_empathy_eval`（`src/`）があり、その周りに Stage ごとの実験スクリプト（`behavioral/`, `v1/`, `v2/`, `v3/` の `primary/`）、集計・本番ラッパ（`scripts/`）、設定（`configs/`）、研究デモ（`demo/`）が配置される。サーバや DB は持たず、入力は CSV、出力は JSON/CSV ファイル、制御は CLI 引数と YAML で行う。

### Architectural Style

**モジュラーモノリス + サブプロセス・オーケストレーション（バッチパイプライン）**。根拠:

- 統合 CLI `run.py` は各 Stage の primary スクリプトを `subprocess.run` で順に起動し、`src/` を `PYTHONPATH` 先頭に注入する（`src/affective_empathy_eval/run.py` L116–126）
- Stage スクリプトは import 可能なパッケージではなく独立した実行ファイルで、ライブラリ関数を import して使う（import しているスクリプト数: `models.registry` 20, `manifests` 14, `io` 14, `likelihood` 12 ファイル。対象は Stage の primary・集計スクリプト、`scripts/`、`demo/`）
- Stage 間の受け渡しはファイル経由（例: V3 RQ1 → `v3/results/derived/v3_gate_decision.json` → `run.py` のゲート判定）
- 外部サービスは Hugging Face Hub（モデル・トークナイザー取得）のみ（推測: `from_pretrained` 経由。ネットワーク呼び出しのコードは他に見当たらない）

### Component Relationships

```mermaid
flowchart TD
    subgraph Entry["入口"]
        SH["scripts/run_production_*.sh"]
        CLI["affective_empathy_eval.run"]
        SV["scripts/run_scale_validation.py"]
        DEMO["demo/app/server.py"]
    end
    subgraph Stages["Stage スクリプト"]
        BH["behavioral/primary"]
        V1["v1/primary + phase_c"]
        V2["v2/primary"]
        V3["v3/primary"]
    end
    subgraph Lib["affective_empathy_eval"]
        REG["models.registry"]
        ADP["models.adapters"]
        HK["models.hooks"]
        LK["likelihood"]
        PR["prompts"]
        DT["data"]
        IV["interventions / intervention"]
        GE["geometry"]
        ST["statistics"]
        IO["io"]
        MF["manifests"]
        PS["paper_summary"]
    end
    subgraph Agg["集計"]
        BPS["*/build_paper_summary.py"]
        ALL["scripts/build_all_paper_summaries.py"]
        TEX["scripts/generate_paper_results_tables.py"]
    end
    CFG["configs/*.yaml"]
    CSV["v1/data/processed/*.csv"]
    RES["*/results/raw, derived"]
    PAPER["results/derived/paper_summary"]
    LTX["iclr2027/tables"]

    SH --> CLI
    CLI --> BH
    CLI --> V1
    CLI --> V2
    CLI --> V3
    CLI --> SV
    SV --> V2
    BH --> LK
    V1 --> HK
    V2 --> HK
    V3 --> HK
    BH --> REG
    V1 --> REG
    V2 --> REG
    V3 --> REG
    V1 --> IV
    V2 --> IV
    V3 --> IV
    V1 --> GE
    V2 --> GE
    V2 --> ST
    V3 --> ST
    LK --> HK
    HK --> ADP
    LK --> PR
    REG --> CFG
    BH --> DT
    V3 --> DT
    DT --> CSV
    BH --> IO
    V2 --> IO
    V3 --> IO
    IO --> MF
    IO --> RES
    RES --> BPS
    BPS --> PS
    BPS --> ALL
    ALL --> PAPER
    PAPER --> TEX
    TEX --> LTX
    DEMO --> LK
    DEMO --> HK
    DEMO --> PAPER
```

テキスト代替: 入口（本番 bash → 統合 CLI、または scale validation スクリプト、デモサーバ）が Stage スクリプトを起動する。Stage スクリプトはライブラリの registry（`configs/models.yaml`）でモデルを解決し、likelihood（prompts・hooks を利用）で尤度を測り、hooks/adapters と interventions で介入し、geometry/statistics で解析し、io/manifests で `*/results/{raw,derived}` に保存する。集計層は derived を読み、paper_summary スキーマで 19 列表に揃え、`results/derived/paper_summary/` と `iclr2027/tables/` を生成する。デモは likelihood/hooks と paper_summary 成果物を読む。

### Data Flow

1. **入力**: `v1/data/processed/*.csv`（EmoBank 3-way、AIPsy 4-split、Phase B 統制）。V3 は `load_v3_matched_pair_table` で clinical–neutral 192 pair を wide 化（`data.py` L220、`configs/v3_experiments.yaml`）
2. **プロンプト構築**: `prompts.build_prompt`（Base は plain、Instruct は chat template）
3. **測定**: `likelihood.compute_sequence_likelihoods_for_candidates` が prompt+candidate を joint tokenize（`canonicalize_prompt_candidate_boundary` で末尾空白を候補側へ移動し strict prefix を検証）、候補トークンの token-mean 対数尤度を計算し Softmax（T=1.0）で確率化（`likelihood.py` L441–608）
4. **介入**: `generation_patch` 指定時は `ActivationHookManager` で層・token 位置にパッチ/方向注入（同 L519–572）。V3 の段階位置は `resolve_joint_stage_index` で絶対 token に変換し、範囲外はエラー（L388–413）
5. **保存**: `io.save_experiment_result` が封筒（`execution_success`, `stage`, `experiment_id`, `completed_at`, `results`）付き JSON を一時ファイル経由で原子的に置換し、既存ファイルは事前に `archive/` へコピー（`io.py` L38–76, L129–147）
6. **再開判定**: `is_experiment_completed` が `execution_success` と manifest の model/config hash を照合（`io.py` L79–126）
7. **集計**: Stage 別 `build_paper_summary.py` → `scripts/build_all_paper_summaries.py`（`--strict`）→ `scripts/generate_paper_results_tables.py`

### Key Design Decisions

既存コードから読み取れる設計判断と、そのトレードオフを記録する。「却下された代替案」は README・decision_log に明記があるもの以外は **推測** として示す。

#### ADR-RE-1: 自由生成ではなく候補尤度で VA を測る
- **Context**: 自己報告をパース可能・再現可能な形で得る必要がある（`AGENTS.md` §2.4、`README.md` §4.2）
- **Decision**: 候補 JSON の条件付き対数尤度 → Softmax 期待値。プロトコル（`normalize_length: true`, `temperature: 1.0`）は `validate_sequence_likelihood_protocol` で固定
- **Consequences**: 生成のゆらぎとパース失敗を排除できる一方、候補数（729/81）に比例して計算量が増え、BPE 境界問題への対処（`canonicalize_prompt_candidate_boundary`）が必要になった。729 空間と 81 空間の絶対値は比較できない
- **Alternatives Rejected**: 自由生成＋JSON パース（`schemas.py` の `parse_affective_state` が残存。推測: 初期実装の名残）、`require_strict_prefix=False` の LCP フォールバック（`docs/decision_log.md` で分母が曖昧になるとして却下）
- **Security/Compliance**: 外部 API を使わないため秘密情報の送信は無い。HF からの取得時に `trust_remote_code=True` が 26 か所で指定されており、リモートコード実行のリスクは pinned revision に依存する

#### ADR-RE-2: Stage をサブプロセスで分離実行する
- **Context**: 長時間の GPU ジョブを Stage・モデル単位で再開・切り分けしたい（`README.md` §7）
- **Decision**: `run.py` が primary スクリプトを順に `subprocess.run` し、非ゼロ終了で `sys.exit`
- **Consequences**: スクリプト単体実行・障害切り分けが容易でプロセスごとに GPU メモリが解放される（推測）。一方で引数の受け渡しが文字列ベースになり、dispatch した引数がサブスクリプトで未定義という不整合が起き得る（そのため slow テスト `test_all_dispatched_commands_argparse_compatibility` がある）。全スクリプトが CWD=リポジトリルートを前提とする
- **Alternatives Rejected（推測）**: 単一プロセス内で関数呼び出し（メモリ解放と再開の粒度が粗くなる）、ワークフローエンジン（Snakemake 等。依存追加になる）
- **Security/Compliance**: 引数はリスト渡しで shell を経由しないため、コマンドインジェクションの余地は小さい

#### ADR-RE-3: モデル定義を `configs/models.yaml` に一元化する
- **Context**: モデル ID・revision・dtype のハードコードを禁止する規約（`AGENTS.md` §1.5、`configs/models.yaml` 冒頭コメント）
- **Decision**: `models/registry.py` の `load_model_set` / `resolve_models_from_args` が唯一の解決経路。未知 family は `KeyError`
- **Consequences**: 再現性（pinned revision）が担保される。ただし `KNOWN_MODEL_DIMS` に 28 件のモデル ID がフォールバック用に残り、CLI override 時は revision が外れる（`code-quality-assessment.md` 参照）
- **Alternatives Rejected**: Qwen 既定へのフォールバック（`resolve_single_model_from_args` の例外メッセージで明示的に無効化）
- **Security/Compliance**: revision 固定はサプライチェーン上の改ざん耐性にも寄与する

#### ADR-RE-4: 結果を追記専用にし、上書き前に archive へ退避する
- **Context**: 結果は記録であり、再実行は別 `run_id`（`AGENTS.md` §1.3、`README.md` §4.6）
- **Decision**: `save_experiment_result` が既存ファイルを `archive/` へコピーしてから原子的に置換。`--dry-run` は `dry_run/` に隔離
- **Consequences**: 破損と取り違えを防げるが、同一パスへの再保存では最新版のみが元の場所に残る（履歴は archive 側）。`archive/` が大きく膨らむ（リポジトリ直下 `archive/` に 2,700 件超の追跡ファイル）
- **Alternatives Rejected（推測）**: run_id ごとのディレクトリ分離（V3 の gate ファイルなど固定パス参照と両立しにくい）

### Improvement Opportunities

提案のみ（実装しない）。優先度付きの一覧は `code-quality-assessment.md` を正本とする。

- V3 primary を `resolve_output_dirs` に揃え、`model_set` ごとの出力分離を他 Stage と同じ規則にする
- 本番経路で使われないライブラリモジュール（9 個）を legacy として分離し、公開 API を縮小する
- CWD 依存の相対パスをリポジトリルート基準の解決に揃える（`registry.py` は既に `Path(__file__).parents[2]` を使っている）

## Interaction Diagrams

### 1. V3 Stage 実行（統合 CLI → primary → likelihood/hooks → io 保存 → ゲート）

```mermaid
sequenceDiagram
    participant U as 研究者
    participant SH as run_production_v3.sh
    participant CLI as affective_empathy_eval.run
    participant RQ1 as v3/primary/run_rq1_state_induction.py
    participant REG as models.registry
    participant LK as likelihood
    participant HK as models.hooks
    participant IO as io
    participant FS as v3/results
    participant RQ2 as RQ2 / RQ3 / Confirmatory

    U->>SH: bash run_production_v3.sh cuda:0
    SH->>CLI: --stage v3 --model-set primary_small
    CLI->>CLI: resolve_log_dir and log dataset inventory
    CLI->>RQ1: subprocess with PYTHONPATH=src
    RQ1->>REG: resolve_instruct_target_from_args
    REG-->>RQ1: family_id and instruct model_id
    RQ1->>LK: compute_sequence_likelihoods_for_candidates
    LK->>HK: ActivationHookManager inject or patch
    HK-->>LK: patched forward logits
    LK-->>RQ1: log likelihoods and probs over 81 VA
    RQ1->>RQ1: evaluate_go_no_go_gate with bootstrap CI
    RQ1->>IO: save_experiment_result
    IO->>FS: archive existing then atomic replace raw JSON
    RQ1->>FS: write derived/v3_gate_decision.json
    RQ1-->>CLI: exit code 0
    CLI->>FS: read v3_gate_decision.json
    alt decision is exactly GO or force-after-no-go
        CLI->>RQ2: run RQ2 then RQ3 then Confirmatory
    else NO_GO
        CLI-->>U: exit code 2
    end
```

テキスト代替: 本番 bash が統合 CLI を起動し、CLI は RQ1 スクリプトをサブプロセスで実行する。RQ1 は registry でモデルを解決し、likelihood と hooks で介入下の 81 VA 確率を測り、ゲートを評価して raw JSON（io 経由）と `v3_gate_decision.json` を保存する。CLI はゲートファイルを読み、完全一致の `GO` か `--force-after-no-go` の場合のみ RQ2→RQ3→Confirmatory を続け、それ以外は終了コード 2 で止める。

### 2. 再開判定と保存（各 primary スクリプト共通パターン）

```mermaid
flowchart LR
    A["primary スクリプト起動"] --> B{"--force 指定?"}
    B -- "yes" --> E["計算を実行"]
    B -- "no" --> C{"結果 JSON あり かつ execution_success"}
    C -- "no" --> E
    C -- "yes" --> D{"manifest の model と config hash が一致"}
    D -- "no" --> E
    D -- "yes" --> S["スキップ"]
    E --> F["save_experiment_result"]
    F --> G["既存ファイルを archive へコピー"]
    G --> H["一時ファイルに書いて os.replace"]
    H --> I["create_run_manifest"]
```

テキスト代替: `--force` なら常に再計算。そうでなければ結果 JSON の存在と `execution_success`、manifest のハッシュ一致を順に確認し、全て満たすときだけスキップする。計算後は既存ファイルを archive に退避し、一時ファイル経由で原子的に置換して manifest を作る（`io.py` L38–126、`manifests.py` L165 以降）。

### 3. 論文集計（再計算なし）

```mermaid
flowchart LR
    D1["behavioral/results/derived"] --> B1["behavioral/analysis/build_paper_summary.py"]
    D2["v1/results/derived"] --> B2["v1/scripts/build_paper_summary.py"]
    D3["v2/results/derived"] --> B3["v2/scripts/build_paper_summary.py"]
    D4["v3/results/raw and derived"] --> B4["v3/scripts/build_paper_summary.py"]
    B1 --> M["scripts/build_all_paper_summaries.py --strict"]
    B2 --> M
    B3 --> M
    B4 --> M
    M --> P["results/derived/paper_summary 19 列"]
    P --> T["scripts/generate_paper_results_tables.py"]
    T --> L["iclr2027/tables LaTeX と Markdown"]
```

テキスト代替: 4 Stage の derived（V3 は raw も）を Stage 別の集計スクリプトが読み、マスター集計が `PAPER_SUMMARY_COLUMNS` の 19 列で検証して `results/derived/paper_summary/` に書く。LaTeX 生成スクリプトがそこから `iclr2027/tables/` を作る（`README.md` §8）。

### 4. デモのライブ測定

```mermaid
sequenceDiagram
    participant B as ブラウザ
    participant S as demo/app/server.py
    participant SV as demo/app/service.py
    participant E as demo/app/engine.py
    participant LK as likelihood and prompts

    B->>S: POST /api/measure
    S->>SV: validate request
    alt live mode
        SV->>E: enqueue to single worker thread
        E->>LK: build_prompt and likelihood
        LK-->>E: probabilities
        E-->>SV: result with prompt_hash
    else cache mode with --no-model
        SV-->>SV: read demo/cache
    end
    SV-->>S: payload
    S-->>B: JSON response
```

テキスト代替: ブラウザの測定リクエストをサーバが受け、ライブモードでは単一ワーカースレッドのエンジンがライブラリの prompts/likelihood で計算し、`--no-model` ではキャッシュから返す（`CLAUDE.md` demo 節、`demo/app/server.py` L129–165。service/engine の内部は浅い確認のみ）。
