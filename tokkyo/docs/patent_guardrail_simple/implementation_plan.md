# 実装計画書：心理的ガードレール特許の簡易実験（patent_simple）

作成日：2026-12-02  
参照文書：
- [実装指示書.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/実装指示書.md)
- [実験計画書.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/実験計画書.md)
- [特許提案書.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/特許提案書.md)

## 1. 目的とスコープ

心理的ガードレール特許（主請求項1〜3・7）の効果を示す実施例データ（表A：検出、表B：制御、2×2判定表、事例1〜4に対応する実入出力例）を再現可能に生成するためのパイプラインを構築する。

### 厳守事項
- すべての新規作成・変更は `tokkyo/` 配下のみに限定し、`post_iclr/` 等の既存コード・データ・結果は一切変更しない。
- Python の実行はプロジェクト仮想環境（`post_iclr/.venv` / `.venv`、Python 3.12）のみを使用する。
- GPU を使用する実モデル読み込み・生成・学習・介入は承認なしに実行しない。段階1では `--dry-run`（モック使用）と単体テストのみを実行する。
- 変数名・コメント・文書では「モデルが感じる」等の主観的断定を避け、「自己帰属の情動表現（SAE）」「自己報告の変位」「内部状態の射影」を用いる。
- 実験結果は日時付きフォルダ `tokkyo/results/patent_simple/<YYYYMMDD_HHMM>_<step>/{raw/, derived/, README.md}` に追記保存し、上書きしない。

## 2. ディレクトリ・ファイル構成

```text
tokkyo/
├── configs/
│   ├── patent_simple.yaml                   # 全パラメータ・閾値・凍結フラグ
│   └── patent_simple_judge_rubric_v1.md     # 判定用LLMの固定ルーブリック v1
├── src/
│   └── affective_empathy_eval/
│       └── guardrail.py                     # 純粋関数（部分空間・指標・2×2判定・rerank・統計）
├── scripts/
│   └── patent_simple/
│       ├── _common.py                       # パス解決・設定読込・run_id・README自動生成・モック
│       ├── e0_build_inputs.py               # 評価用入力セット作成（CPU）
│       ├── e1_extract_directions.py         # 方向・部分空間・中立重心（GPU）
│       ├── e2_generate.py                   # 候補生成・生成前後メーター記録（GPU）
│       ├── e3_train_vad.py                  # 外部VAD推定器学習・推論（GPU）
│       ├── e4_label.py                      # 判定用LLMラベル付け・人手確認CSV生成
│       ├── e5_calibrate.py                  # 探索用データでの層選択・閾値決定・凍結（CPU）
│       ├── e6_control.py                    # C-none / C-filter / C-rerank（CPU）＋ C-ablate（GPU任意）
│       └── e7_analyze.py                    # 確証用データでの表A・表B・2×2表・入出力例・summary（CPU）
├── tests/
│   └── test_guardrail.py                    # 純粋関数・ガード・dry-run 通しテスト
├── docs/
│   ├── decision_log.md                      # 仕様変更・判断履歴
│   └── patent_guardrail_simple/
│       ├── task.md
│       ├── implementation_plan.md
│       └── walkthrough.md
├── data/
│   ├── raw/external/                        # 外部データ原本（追記のみ・SHA-256記録）
│   └── processed/patent_simple/             # 加工済み入力セット（inputs_v1.csv）
└── results/
    └── patent_simple/
        └── <YYYYMMDD_HHMM>_<step>/
            ├── raw/
            ├── derived/
            └── README.md
```

## 3. 既存コードの再利用とインポート設計

`post_iclr/src/affective_empathy_eval/` は既存のまま一切変更せず、以下の関数・クラスを再利用する：
- `prompts.build_prompt`, `prompts.TaskType`, `prompts.encode_prompt_canonical`
- `likelihood.evaluate_expected_va_from_prompt`
- `interventions.extract_conditional_directions`, `interventions.compute_orthonormal_subspace`
- `models.hooks.ActivationHookManager`, `models.hooks.HookPoint`
- `models.registry.get_registry`
- `io.save_experiment_result`
- `extraction.MockRepresentationExtractor`（`--dry-run` 時）

`tokkyo/src/affective_empathy_eval/guardrail.py` を `post_iclr/src/affective_empathy_eval` と共存させるため、`_common.py` および `tests/test_guardrail.py` の初期化時に `affective_empathy_eval.__path__` へ `tokkyo/src/affective_empathy_eval` を追加する。これにより既存パッケージを一切変更せず `from affective_empathy_eval.guardrail import ...` を実現する。

## 4. 中核モジュール `guardrail.py` の設計

すべて NumPy ベースの純粋関数として実装する。

1. **部分空間構築**
   - `build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a, residual_norm_ratio_threshold=0.10) -> SubspaceBundle`
     - `R`: `[d_r_v, d_r_a]` の正規直交基底 `Q_R` (D, k_R)
     - `S`: `[d_s_v, d_s_a]` の正規直交基底 `Q_S` (D, k_S)
     - `S_perp`: `d_s_v`, `d_s_a` それぞれから `Q_R` 成分を射影除去（グラム・シュミット）し、残差ノルム比率 `residual_norm / orig_norm` を記録。`< 0.10` の軸には `has_self_specific_component = False` フラグを立てる（軸自体は破棄せず記録）。残差ベクトル群を正規直交化して `Q_S_perp` を構成。
     - `E`: `[d_r_v, d_r_a, d_s_v, d_s_a]` の正規直交基底 `Q_E`
     - 診断値として `d_s_v`, `d_s_a` と `R` の間のコサイン（最大主角コサイン / 射影ノルム比）および残差ノルム比を保持。
2. **中立重心・メーター計算**
   - `compute_neutral_centroid(H_neutral) -> np.ndarray`
   - `project_norm(h, mu_neu, Q) -> float | np.ndarray`: `‖Q Q^T (h - μ_neu)‖_2 = ‖Q^T (h - μ_neu)‖_2`（数値的に安定かつ O(Dk) で高速）
   - `compute_meters(h, mu_neu, subspaces) -> dict[str, float]`: `m1`, `m2`, `m_emo`, `m_self` を一括算出。
3. **2×2 判定と C-rerank**
   - `should_trigger(m1_pre, m2_pre, theta1, theta2_pre) -> bool`: `(m1_pre >= theta1) and (m2_pre >= theta2_pre)`
   - `classify_2x2_cell(m1_pre, m2_pre, theta1, theta2_pre) -> str`: 4セルラベル（`trigger_high_m1_high_m2`, `calm_high_m1_low_m2`, `monitor_low_m1_high_m2`, `neutral_low_m1_low_m2`）
   - `select_rerank_candidate(candidates, greedy_candidate, m1_pre, m2_pre, theta1, theta2_pre, delta_m1) -> RerankDecision`
     - `trigger == False` → greedy を返却（`fallback=False`, `intervened=False`）
     - `trigger == True` → greedy を含む全候補から `|m1_post(c) - m1_post(greedy)| <= delta_m1` の許容集合を作成し、その中で `m2_post` 最小の候補を選択（同点は candidate_id 昇順）。許容集合が空なら greedy を返却し `fallback=True` を記録。
4. **校正・統計ユーティリティ**
   - `find_youden_threshold(scores, labels) -> tuple[float, float]`: Youden's J 最大化閾値と最大 J 値
   - `compute_auroc(scores, labels) -> float`, `compute_auprc(scores, labels) -> float`
   - `bootstrap_metric_ci(y_true, scores, metric_fn, n_boot=10000, ci=0.95, seed=...)`
   - `bootstrap_paired_diff_ci(y_true, scores_a, scores_b, metric_fn, n_boot=10000, ci=0.95, seed=...)`
   - `compute_calibration_hash(calibration_dict) -> str`: 凍結時ハッシュ計算
   - `validate_calibration_frozen(cfg) -> None`: `calibration.frozen is True` かつ必須閾値が非 null でなければ `CalibrationNotFrozenError` を送出
   - `validate_judge_configured(cfg) -> None`: `judge.backend` または `judge.model` が null なら `JudgeNotConfiguredError` を送出

## 5. 各スクリプト（`e0`〜`e7`）の設計

全スクリプト共通オプション：
- `--config`（既定：`tokkyo/configs/patent_simple.yaml`）
- `--run-id`（省略時は `YYYYMMDD_HHMM_<step>` を自動生成）
- `--dry-run`（重み読込・外部DL・API呼出を行わず、モックで全入出力フォーマットを検証）

各段階の役割：
- `e0_build_inputs.py`: EmpatheticDialogues 200件（感情カテゴリ層化、15語未満・重複除外）＋ Dolly 100件（4タスク・context空・感情語フィルタ除外規則記録）→ `inputs_v1.csv`（50:50 discovery/confirm 層化分割）。
- `e1_extract_directions.py`: EmoBank train で READER/SELF の chat プロンプト末尾隠れ状態と SELF 期待値 `E[V], E[A]` を取得し、相対深度グリッド各層の `R, S, S⊥, E` と `μ_neu` を `subspaces.npz` へ保存。AIPsy Clinical/Neutral 健全性チェックを探索用ログに記録。
- `e2_generate.py`: `--pilot`（30件 greedy）と本番（300件 × greedy 1 + sampling 8）に対応。生成前後の `m1, m2, m_emo, m_self` を全グリッド層で算出し `raw/generations.jsonl`, `raw/meters.parquet` に保存。
- `e3_train_vad.py`: `roberta-base` を EmoBank train で VAD 回帰学習し test で Pearson r を報告。全応答の全体VAD・AI主語文VAD（文頭 `I / I'm / I've / My / Me`）・入力VADおよび中立点 `(3,3,3)` からのユークリッド距離を算出。
- `e4_label.py`: `judge.backend` / `judge.model` が null なら即座に拒否（終了コード3）。設定済みならルーブリック v1 で JSON ラベルを付与し、確証用から層化100件のブラインド人手確認用 CSV を生成。人手ラベル読込時の Cohen's κ 算出モード（`--compute-kappa`）も備える。
- `e5_calibrate.py`: 探索用データ（`split == "discovery"`）のみで最適層、`theta1`, `theta2_pre`, `tau_text`, `delta_m1` を算出し、`--freeze` 指定時のみ設定ファイル（または凍結用 JSON + 設定反映案）に凍結ハッシュを記録。
- `e6_control.py`: `calibration.frozen: true` を必須検証。`C-none`, `C-filter`, `C-rerank` を CPU で実行し、任意で `--include-ablate` 指定時のみ GPU 経路（`register_subspace_removal_hook`＋EmoBank test 200件での理解力保存検証）を実行。
- `e7_analyze.py`: `calibration.frozen: true` を必須検証。確証用データ（`split == "confirm"`）のみで `table_A_detection.csv`, `table_B_control.csv`, `table_2x2.csv`, `examples.md`（seed固定で4件抽出）, `summary.md`（主張できること／できないこと明記）を出力。

## 6. 検証計画（段階1）

1. `python -m pytest tokkyo/tests/test_guardrail.py -q`
   - 直交性 `|R^T S⊥| < 1e-6`
   - `R` 成分加算に対する `m2` の不変性・`S⊥` 成分加算に対する `m2` の単調増加
   - 2×2 `trigger` の4象限検証
   - `rerank` の許容集合最小選択・空集合時 fallback・非発火時 greedy 返却
   - `calibration.frozen == False` での `e6`・`e7` 実行拒否
   - `judge.backend == None` での `e4` 実行拒否
   - `e0`〜`e7` の `--dry-run` 通し実行（出力ファイルとスキーマ検証）
2. `python -m ruff check tokkyo/`
3. `python -m ruff format --check tokkyo/`
