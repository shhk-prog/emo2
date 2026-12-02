# アーキテクチャ

## System Overview
研究用のパッケージ（`src/affective_empathy_eval/`）と、Stage ごとのスクリプト群（`v1/`、`v2/`、`v3/`、`behavioral/`、`scripts/`）から成る。共通部品は `affective_empathy_eval` に集約され、Stage スクリプトはそれを `PYTHONPATH` 経由で読む。実行は本番ラッパ（`scripts/run_production_*.sh`）か統合 CLI（`python -m affective_empathy_eval.run`）から行う。査読対応の追加実験（G1〜G5、R1〜R8）は `scripts/rebuttal/` にあり、独立した共通基盤 U0（`u0_*.py`）と、仕様を 4 区分で持つ YAML を使う。HTTP サーバは追跡対象のコードには無い。

## Architectural Style
**モジュラーな研究コード（パッケージ＋スクリプト群）**。サービス分割やデプロイ単位は持たない。根拠: `pyproject.toml` は `src/affective_empathy_eval` だけを wheel にし、Stage スクリプトはサブプロセスで順に起動される（`run.py` の `run_command`）。

## Component Relationships

```mermaid
flowchart LR
  wrap["本番ラッパ run_production"] --> cli["統合実行CLI run.py"]
  cli --> reg["モデルレジストリ registry.py"]
  cli --> beh["行動実験 Behavioral"]
  cli --> v1["V1 表現と因果重複"]
  cli --> v2["V2 事後学習再編"]
  cli --> v3rq1["V3 RQ1 状態誘導ゲート"]
  v3rq1 -->|"GO のとき"| v3rest["V3 因果利用 RQ2 RQ3 確認的再現"]
  beh --> lik["尤度計算 likelihood.py"]
  v1 --> lik
  v2 --> lik
  v3rest --> lik
  lik --> hooks["活性化フックと介入"]
  beh --> io["結果保存 io.py"]
  v1 --> io
  v2 --> io
  v3rest --> io
  io --> store[("results raw derived")]
  g2["G2 陽性対照"] --> u0["U0 共通基盤"]
  g5["G5 E4 再設計"] --> u0
  g3["G3 独立ゲート"] --> u0
  g4["G4 自由生成"] --> u0
  u0 --> lik
  g1["G1 再採点"] --> lik
  g1 --> sv["代替スコア scoring_variants.py"]
  reanal["再解析基盤 reanalysis.py"] --> store
  paper["論文集計 paper_summary"] --> store
```

テキストによる補足（上の図の読み方）:
- 本番ラッパが統合 CLI を呼び、統合 CLI が Behavioral、V1、V2、V3 の各スクリプトを順に起動する。
- V3 は RQ1 のゲート結果が完全一致の `GO` のときだけ RQ2、RQ3、確認的再現へ進む。
- 尤度計算（`likelihood.py`）と結果保存（`io.py`）は全 Stage の共通部品。
- 追加実験（G2、G3、G4、G5）は `scripts/rebuttal/` にあり、共通基盤 U0（`u0_*.py`）を使う。U0 は `likelihood.py` の関数を呼ぶ薄いラッパ（`u0_model.py`）で、RQ1 本体は変更しない。ただし固定長のパディングで採点する `score_candidates_padded` は、`likelihood.py` と同じ手順を複製したもの（`pad_to=None` で一致することをテストで担保）。
- G1 は同じ測定プロトコルで候補ごとの summed LL とトークン数を保存し（`raw_recorder`）、代替スコア（合計の softmax、温度スイープ、最頻値）は CPU の後処理で作る。
- 再解析（`reanalysis.py`）と論文集計（`paper_summary/`）は既存の `results/` を読み、新しい出力先にだけ書く。

## Data Flow
1. 入力: `v1/data/processed/` の CSV（EmoBank 3-way、AIPsy 4-split、Phase B 統制）と、`configs/` の YAML。モデル ID と revision は `configs/models.yaml` だけが正本。
2. 測定: プロンプトを作り（`prompts.py`）、候補 JSON を結合トークン化して、条件付き対数尤度を求め（`likelihood.py`）、Softmax の期待値にする。
3. 介入: 活性化の取得、方向注入、射影除去を `models/hooks.py` と `interventions.py` で行う。生成段階のパッチは `generation_patch`（`token_index`、`layer_idx`、`direction` または `patch_tensor`）で渡す。
4. 保存: Stage の結果は `io.py` が JSON の封筒で書き、`manifests.py` がハッシュで完了判定を行う。rebuttal の run は U0 の `U0Run` が `<output_root>/<analysis>/<run_id>/` を `os.mkdir`（`exist_ok` なし）で原子的に確保し、`allocate` → `begin`（`manifest.start.json`）→ 本体の書き込み → `finish`（`manifest.json`）の順に進む。
5. 集計: `paper_summary/` と Stage ごとの `build_paper_summary.py` が `results/derived/` を読み、19 列の表を作る。

## rebuttal 実験の構造（G2〜G5）
- **設定の 4 区分**（`configs/rebuttal_g3.yaml`、`rebuttal_g4.yaml`）: `spec`（承認済みの科学的仕様。ハッシュを `spec_ref` に記録）、`experiment`（実験ごとに変えられる設定）、`upstream`（結果や決定に依存する値。未確定は `null`で、仮値を置かない）、`runtime`（環境。実行時に与える）。`required` が dry_run と production（G3 は phase 別）の必須キーを定め、`null` が残ると実行は拒否される。`u0_config.is_pending` は `None` か文字列 `"pending"` を未確定とみなし、0 や空リストは確定値として扱う。
- **起動時の検査の順序**（`u0_gates.enforce`）: (1) 未確定の必須設定（`assert_ready`。`cpu_test` は常に空）、(2) GPU の事前検査（`--approval-ref`、`SLURM_JOB_ID`、`likelihood.py` の `raw_recorder` などの機能の有無）、(3) 実行環境の固定（`experiment.environment_pin`。ホスト名と GPU 型番が完全一致）。いずれも出力先を作る前・モデルを読む前に拒否する（終了コード 3）。
- **run の状態と書き込み規則**（`u0_runs.py`）: 状態は `absent`、`allocated`、`started`、`completed`、`failed`、`invalid`。開始前の `finish`、二重の `finish` は `RunStateError`。ファイルは一時ファイルに書いてから、既存を上書きしない形で置く（`RunWriteError`）。JSON は NaN と無限大を null にする。
- **保護**（`u0_protection.py`）: 保護対象の 2 段階ダイジェスト（リスト、小ファイルの内容ハッシュ）を実行の前後で取り、メタデータだけの変化と内容の不一致を区別する。リンクが保護範囲の外へ解決される、または宙に浮く場合は拒否する。
- **分割の規則**（`u0_split.py`）: pair_id で Discovery と Confirmation に分け、互いに素・非空・重複なしを検証する。`assert_discovery_only` は、選択・推定・調整・学習の入力に Confirmation の pair_id が含まれると `ConfirmationLeakError` で拒否する。
- **記録の検証**（`u0_records.py`）: manifest はスキーマ版 2（v1 も読める）。`assert_no_reserved` が確認的な成立を表す語を値として出すことを拒否し、`scientific_verdict` は `inconclusive` か `not_applicable` に限る。`g2_additional_approval` は `ref` が空でなく、`g2_verdict_sha256` が 64 桁の 16 進であること。
- **G2 → G3 の受け渡し**: G3 の Confirmation は G2 の `g2_verdict.json`（C7 で検証）と、G2 が `established` でないときの `g2_additional_approval`（`scope: exploratory_continuation`、G3 の `run_id` と照合）を要求する。G2 は常に `inconclusive` のため、常に必要になる。
- **数値規約の二重化**: G3 の Discovery は `legacy_single`、Confirmation は `batch_aligned`（`pad_to: 320`）。このため Discovery の方向・対照・中心と Confirmation の規約は異なる。`pad_to` は G3 で使う全プロンプトの最大長 313 を 32 の倍数に切り上げた値で、超える入力があれば実行前に停止する（切り詰めない）。
- **G5 の構造**: 変換（μ、Q、s、Q_c、s_c）は Discovery の Neutral だけから学習し（PCA + 直交 Procrustes）、条件 R、O、P、OP を Confirmation で評価する。`fit_config` が未確定なら学習を拒否する（`FitConfigError`）。学習データは V1 のキャッシュ（読み取り専用。メタを検証してハッシュを記録）で、評価時の数値規約との混在を `numerics_document` に記録する。

## G3 の処理（`scripts/rebuttal/g3_independent_gate.py`）

```mermaid
flowchart TD
  split["pair_id で Discovery と Confirmation に分割 split_seed 20261117"] --> disc["Discovery: 隠れ状態を全層で取得"]
  disc --> cv["層ごとの CV R2 leave-one-emotion-out、Ridge alpha 5 通り"]
  cv --> sel["R2 最大の層を選ぶ 同点は lowest_layer"]
  sel --> dir["方向 d_V d_A と対照 random 5 orthogonal 5 を推定"]
  dir --> fz["selected_config.json に固定"]
  fz --> conf["Confirmation: セルごとに評価"]
  conf --> cell["傾き 特異性 必要性 話題 TVD"]
  cell --> legacy["旧 Gate の判定は記述的"]
  g2v["G2 の g2_verdict と追加承認"] --> conf
  legacy --> verdict["summary.json: inconclusive"]
```

テキストによる補足: 分割は pair_id 単位で、Discovery の中だけで層と ridge の α を選ぶ（交差検証は pair_id のソート順の KFold で、8 分割はちょうど 1 感情ずつになる）。報告する R² は α の選択に対して楽観的で、汎化の証拠ではない。Confirmation は 4 つのセル（`prompt_end` の V と A、`pre_V` の V、`pre_A` の A）を評価し、1 ペア 1 セルごとに、注入の傾き、random・直交対照との特異性、中心化した部分空間除去による自然差の減衰（自然差が 0.05 以下なら None）、話題 TVD（`prompt_end` のみ）を RQ1 と同じ定義で計算する。判定は `derive_verdict` が `inconclusive`（`method_unvalidated` と、実行品質のゲートの失敗）だけを返す。

## G4 の処理（`scripts/rebuttal/g4_free_generation.py`）
- 384 入力（192 ペア × Neutral と Clinical）を chat 形式で greedy 生成し（最大 50 トークン、再試行なし）、`extract_strict_v1` で最初の完全な JSON オブジェクトから valence と arousal を取る（欠落、bool、小数、範囲外は失敗。修復しない）。
- 同じ入力の固定候補（81 候補）の期待値と比べる。指標は Spearman、argmax の完全一致と ±1 一致、差（Clinical − Neutral）の符号一致と相関。失敗は、成功例のみ、保守的（失敗を不一致とする）、欠測の代入シナリオ 4 種（`min_value`、`max_value`、`midpoint`、`fixed_mirror`）で併記し、どれも主結果にしない。相関が定義できないとき（3 件未満、または一定）は 0 にせず None。

## G1 の後処理（`scripts/rebuttal/g1_postprocess_*.py`）
- 保存済みの summed LL とトークン数から、`mean_softmax`（主解析の再現。検証用）、`sum_softmax`、`mode`、`sum_softmax_T<温度>` を作る。`identity_check` が、全候補が同長 m のとき softmax(L/m, T=1) = softmax(L, T=m) となることを確認する。
- Behavioral は ΔR と ΔS の相関（ペア bootstrap）、Writer 対照、感情カテゴリーを統制した偏相関まで再計算する。符号・有意性の比較は 2 種類に分ける: `score_sensitivity`（同一 run の mean-softmax との比較）と `primary_reproducibility`（同じ読み出し方式同士の run 間比較）。評価不能（NaN・無限）は `NA` とし、符号逆転・消失・出現に数えない。
- V3 Gate は 8 つの量と判定を組み直し、GPU 本番の `rq1_results.json` と 1e-6 以内で一致し、判定が完全一致することを検査する。非再現は終了コード 2、検証不合格は `verification_failed`（終了コード 1）。方向 d_V、d_A は主解析のものに固定している。
- G1 の GPU 側（`g1_rescore_*.py`）は、主解析と同じ採点関数（`evaluate_aipsy_stimuli`、`run_real_state_induction`）をそのまま呼び、`raw_recorder` だけを足す。モデルは bfloat16（CUDA）か float32（CPU）で読み、`from_pretrained` を素通しで包んで実際の dtype と attention 実装を記録する。

## Interaction Diagrams

### 本番実行（V3）の処理の流れ

```mermaid
sequenceDiagram
  participant Op as 研究者
  participant Sh as run_production_v3.sh
  participant Cli as run.py
  participant Rq1 as RQ1 状態誘導
  participant Gate as v3_gate_decision.json
  participant Rest as RQ2 RQ3 確認的再現
  Op->>Sh: bash run_production_v3.sh cuda:0
  Sh->>Cli: python -m affective_empathy_eval.run --stage v3
  Cli->>Rq1: subprocess 起動
  Rq1->>Gate: 判定を書き出す
  Cli->>Gate: v3_gate_allows_continuation で読む
  alt 判定が GO
    Cli->>Rest: 順に実行
  else それ以外
    Cli-->>Op: 終了コード 2 で停止
  end
```

テキストによる補足: 研究者が本番ラッパを実行する。統合 CLI が RQ1 を起動し、ゲートファイルを読む。判定が `GO` なら RQ2、RQ3、確認的再現を順に実行する。それ以外は終了コード 2 で停止する。`--force-after-no-go` を付けた時だけ明示的に続行する。

### 尤度の一回の計算

```mermaid
sequenceDiagram
  participant Stage as Stage スクリプト
  participant Lik as compute_sequence_likelihoods_for_candidates
  participant Tok as トークナイザ
  participant Mdl as モデル
  Stage->>Lik: プロンプトと候補 JSON 群
  Lik->>Tok: 末尾空白を候補側へ移し、結合してトークン化
  Lik->>Mdl: 候補をバッチにして前向き計算
  Mdl-->>Lik: logits
  Lik-->>Stage: 平均対数尤度と Softmax 確率
```

テキストによる補足: Stage スクリプトが候補群を渡す。尤度計算はプロンプト末尾の空白を候補側へ移して結合トークン化し（BPE の境界の不一致を防ぐ。完全な文字列は変えない）、バッチで前向き計算し、候補トークンの対数確率の合計を候補トークン数で割り、温度 1.0 の Softmax で確率にする。採点トークンが 0 件の候補は `-100.0` になる。`raw_recorder` を渡すと、合計・トークン数・平均を 1 回だけ記録する。

### G1 再採点の流れ

```mermaid
flowchart LR
  gpu["GPU 本番 run: 同じプロトコルで再計算"] --> raw["raw_scores.npz: summed LL とトークン数"]
  raw --> post["CPU 後処理: g1_postprocess_*.py"]
  post --> var["mean_softmax / sum_softmax / mode / 温度スイープ"]
  var --> out["results/rebuttal/g1_scoring/run_id/"]
```

テキストによる補足: G1 の GPU 実行は主解析と同じ測定プロトコル（token 平均、T=1）で採点し、候補ごとの summed LL を保存する。代替スコアはすべて保存済みの値からの CPU 計算で、事後の感度分析として扱い、主解析を置き換えない。全候補が同じ長さ m のとき、平均の softmax は合計の softmax を温度 m にしたものと等価である（`r3_mode_flatness.py` の説明）。

## Key Design Decisions
- **尤度を主測定にする**: 自由生成を使わず、候補の条件付き尤度から期待値を出す（`AGENTS.md` 2.4、`README.md` §4.2）。
- **プロトコルの固定**: token 平均（`normalize_length: true`）と温度 1.0 は `validate_sequence_likelihood_protocol` が固定測定として検証する。
- **空間を二つに分ける**: Behavioral と V1 は VAD 729、V2 と V3 は VA 81。両空間の絶対値は比べない（`README.md` §3）。
- **層は相対深度で比べる**: `d = l / (L-1)`（`geometry.py` の `compute_relative_depth`）。V3 の生成段階は joint sequence 上の絶対 token（`likelihood.py` の `resolve_joint_stage_index`。範囲外はエラーで、丸めない）。
- **完了判定と上書き防止**: Stage の結果は、マニフェストのモデル・設定ハッシュ一致で完了を判定し、既存結果は `archive/` へ退避してから置換する（`io.py`）。rebuttal の run は上書きできない（既存の `run_id` は `RunExistsError`）。
- **デコード可能性と因果効果の解離は正の値でだけ定義**: `geometry.py` の net 版は、全層で R² ≤ 0 または C_net ≤ 0 のとき NaN を返し、「最も悪くない層」を採らない。
- **β は自然差 n 自身の符号を使う**（`u0_stats.beta`）: 期待方向の符号は使わない。自然差が感情によらない一方向のシフトを多く含むと、期待した感情方向の再現とは別の量になる（G2 の `interpretation_constraints`）。
- **定義できない値は 0 にしない**: G3、G4、R の相関は None（理由付き）か NaN を返す（`statistics.compute_correlation_with_ci` は例外）。

## Improvement Opportunities
- モデル ID と次元の直書きを `configs/models.yaml` に寄せる（`registry.py` の `KNOWN_MODEL_DIMS`）。
- ゲートの閾値を一つの設定に統一する。現在は 4 か所に同じ値がある（[code-quality-assessment.md](code-quality-assessment.md) の負債 2）。
- 未コミットの rebuttal 一式をコミットし、run の Git SHA と一致させる。
- 詳細と優先度は [code-quality-assessment.md](code-quality-assessment.md) に記録する。
