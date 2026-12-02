# コード構造

## パッケージとモジュールの構成
- `src/affective_empathy_eval/`（共通ライブラリ。`pyproject.toml` で wheel 化される唯一のパッケージ。約 7,300 行、`models/` と `paper_summary/` を含む）
- `v1/`、`v2/`、`v3/`、`behavioral/`（Stage ごとの `primary/` と `scripts/` と `README.md`）
- `scripts/`（本番ラッパ、集計入口、LaTeX 生成、`rebuttal/`、`jp_paper_review/`）
- `configs/`（YAML 設定 13 ファイル。モデル定義の正本は `models.yaml`）
- `tests/`、`v1/tests/`、`v3/tests/`（pytest）
- `docs/`（作業記録。`docs/decision_log.md` が仕様変更の記録。`rebuttal_*` の作業フォルダ）
- `iclr2027/`（論文。英語版 `iclr2027_conference.tex`、日本語版 `ICLR_2027/` ほか、`tables/`、`ICLR_2027/tables/`、`ICLR_2027/figures/`）
- 旧実装: `v2/src_legacy/`、`v3/src_legacy/`、`v1/scripts/legacy/`、`v2/scripts/legacy/`、`v3/scripts/legacy/`（現行の経路では使わない）

## `src/affective_empathy_eval/` のモジュール（行数）
| モジュール | 行数 | 役割 |
|---|---|---|
| `likelihood.py` | 710 | 候補の生成、尤度計算、Softmax 期待値、EMD、境界の正規化、生成段階の索引（精読） |
| `reanalysis.py` | 411 | 再解析の実行記録と統計（一部精読） |
| `run.py` | 411 | 統合 CLI（精読） |
| `statistics.py` | 426 | ブートストラップ、FDR、LMM、置換検定、derangement（精読） |
| `geometry.py` | 378 | held-out プローブ、Procrustes、RSA、相対深度、ピークと重心の解離（精読） |
| `models/registry.py` | 497 | モデルレジストリ（一部精読） |
| `models/hooks.py` | 379 | 活性化フック（一部精読） |
| `extraction.py` | 374 | 活性化の抽出（概観） |
| `data.py` | 355 | 刺激の読み込みと分割（概観） |
| `manifests.py` | 366 | マニフェストとハッシュ（概観） |
| `prompts.py` | 323 | プロンプト作成とトークン境界（概観） |
| `io.py` | 226 | 結果の保存（精読） |
| `interventions.py` / `intervention.py` | 225 / 159 | 介入（前者を一部精読。後者は概観） |
| `scoring_variants.py` | 147 | G1 の代替スコア（`base_scores`、`softmax_last_axis`、`mode_onehot_last_axis`、`variant_probs`、`flatness_diagnostics` を精読。設定の読み込みは関数一覧のみ） |

## ファイルの分類（主要なもの）
| 分類 | 主なファイル |
|---|---|
| Configuration | `configs/*.yaml`、`models/registry.py`（設定の読み込み）、`scripts/rebuttal/u0_config.py` |
| Model/Entity | `models/registry.py` の `ModelSpec`、`ModelFamilyConfig`、`manifests.py` の `RunManifest`、`ExtractionManifest`、`paper_summary/schema.py`、`u0_model.py` の `Numerics`、`u0_records.py` の記録の検証（`CodeState`、`Environment`、`ApprovalRecord`、`SplitRecord`、`StartRecord`） |
| Service/UseCase | `run.py`（統合 CLI）、`likelihood.py`、`interventions.py`、`reanalysis.py`、`v1/primary/*.py`、`v2/primary/*.py`、`v3/primary/*.py`、`behavioral/primary/*.py`、`scripts/rebuttal/g*_*.py` |
| Repository/DAO | `io.py`（結果の保存と完了判定）、`manifests.py`、`scripts/rebuttal/u0_runs.py`（rebuttal の run 確保と記録） |
| Utility/Helper | `statistics.py`、`geometry.py`、`optimal_transport.py`、`metrics.py`、`prompts.py`、`scripts/rebuttal/u0_stats.py`、`u0_split.py`、`u0_protection.py` |
| Middleware | `models/hooks.py`（PyTorch フックの管理）、`models/adapters.py`（層の取り出し） |
| Test | `tests/`、`v1/tests/`、`v3/tests/`、`u0_synthetic.py`（合成エンジン） |
| Static/Asset | `v1/prompts/*.txt`、`v1/data/processed/*.csv`、`v1/data/raw/`（原データ、読み取り専用）、`iclr2027/ICLR_2027/figures/*.pdf`（図 15 点） |
| Migration | 見当たらない（スキーマ移行は無い。ただし manifest はスキーマ版 1 から 2 への読み替え `normalize_manifest` を持つ） |

## `scripts/rebuttal/` の構成（約 1.6 万行、全 30 ファイル）
読んだ深さ: 冒頭の説明は全ファイル。関数、docstring、例外、定数（規則）まで読んだのは全ファイル。処理の本体まで読んだのは G3、G4、`u0_model.py`（`Numerics`、`build_joint_batch`、`score_candidates_padded`、`split_pairs_rq1`）、`u0_stats.py`（冒頭 110 行）、`u0_gates.py`（`enforce` ほか）、`g1_postprocess_behavioral.py` の冒頭の説明、`r3_mode_flatness.py` の冒頭と出力。それ以外の本体（約 1 万行）は、規則と契約は読んだが、処理の中身は読んでいない。
- **G1（再採点）**: `g1_common.py`（モデル解決、記録のコレクタ、環境の記録、構造チェック）、`g1_rescore_behavioral.py`、`g1_rescore_v3_gate.py`（GPU。主解析と同じ採点関数を呼び、`raw_recorder` だけを足す）、`g1_postprocess_behavioral.py`（1,064 行）、`g1_postprocess_v3_gate.py`（934 行）、`g1_env_compare.py`（3 者比較。事前記録の基準を機械的に適用）、`g1_select_env_check_ids.py`（最大 40 刺激を等間隔に選ぶ）
- **G2〜G5（追加実験）**: `g2_positive_control.py`（1,024 行。P1、S1、S2、P2、S3。`donor_assignment`、`collect_dry_run`、`collect_full`、`compute_statistics`、`evaluate_gates`〈L1 実行・品質、L2 自然差の評価可能性、L3 採用なし〉、`build_g2_verdict`）、`g3_independent_gate.py`（1,783 行）、`g4_free_generation.py`（912 行）、`g5_e4_redesign.py`（1,278 行。`fit_transforms`、`apply_transform`〈条件 R、O、P、OP〉、`stability_check`、`random_donors`、`identity_precheck`、`pc_status`、`condition_verdicts`）
- **R1〜R8（CPU の再解析）**: `r1_v3_gate_tables.py`（Gate の結果表と閾値感度）、`r2_behavioral_coupling.py`（`analyze_model`。ペア入れ替えの null、感情カテゴリー内の入れ替え）、`r2b_wordcount_control.py`（語数の偏相関、条件 C0〜C4）、`r2c_wordcount_recomputed.py`（本文から数えた語数、文字数、文数）、`r3_mode_flatness.py`、`r4_v1_natural_shift.py`（介入効果を自然差で割った比、論文 Table 21 の再現）、`r5_v1_alignment.py`（E2 の分解、E4 注入ベクトルの診断、Mahalanobis）、`r6_corrections.py`（Table 22 を Primary 行で作り直し、H1 を 2 つの基準で集計）、`r7_figures.py`（図 3 枚）、`r8_appendix_supplement_tables.py`（付録の補足表 2 つ）
- **U0（共通基盤）**: `u0_config.py`、`u0_gates.py`、`u0_model.py`（`HFEngine`、`Numerics`）、`u0_protection.py`、`u0_records.py`、`u0_runs.py`（`U0Run` の `allocate` → `begin` → `finish`）、`u0_split.py`、`u0_stats.py`、`u0_synthetic.py`（`SyntheticEngine`）

## コードのパターン
- **Stage ごとのエントリスクリプト**: 各 `primary/*.py` が `argparse` で引数を受け、共通フラグ（`--models-config`、`--model-set`、`--device`、`--dry-run`、`--force`）を持つ。
- **結果の封筒**: JSON に `execution_status`、`execution_success`、`stage`、`experiment_id`、`completed_at`、`results` を置く（`io.py`）。
- **再開判定**: マニフェストのハッシュ照合で完了を判定し、一致した結果だけをスキップする。
- **設定の注入**: 閾値と seed は YAML から読む。ただし一部は関数シグネチャや `gate_cfg.get(..., 既定値)` に既定値が残る（[code-quality-assessment.md](code-quality-assessment.md) を参照）。`geometry.py` の PCA に `random_state=42`、`statistics.py` の `seed=42` が既定値として直書きされている。
- **rebuttal の run の共通形**: `parse_args` → `preflight_report`（未確定の `null` を検査。モデルも出力先も作らない）→ `execute`（`enforce` → run を確保 → 本体 → 保存物のハッシュ）。`--run-kind cpu_test|dry_run|production`。dry-run には合成エンジン（`u0_synthetic.py`）がある。
- **例外の型による拒否**: `GateError`（コード付き。`approval_ref_missing`、`slurm_job_missing`、`runtime_capability_missing`、`environment_pin_mismatch`）、`PendingConfigError`、`ConfigError`、`RunExistsError`、`RunWriteError`、`RunStateError`、`PadToTooSmallError`、`IdentityCheckError`、`FitConfigError`、`SplitError`、`ConfirmationLeakError`、`ProtectionError`、`RecordError`、`StatsError`。
- **二重の実装**: `interventions.py` と `intervention.py` が並存する。`compute_prompt_hash` が `prompts.py` と `manifests.py` に二つある。尤度の採点手順が `likelihood.py` と `u0_model.py` の `score_candidates_padded` に二つある（後者は固定長 `pad_to` 用で、`pad_to=None` で一致することをテストで担保）。ピーク深度の関数が `compute_peak_depth`（正の保護なし）と `compute_decodability_peak`、`compute_causal_peak_from_net`（全層が 0 以下なら NaN）の二系統ある。`r1`〜`r6` の `stable_rng`、`pair_clinical_neutral`、`eta_squared` など、再解析の補助関数が複数のスクリプトに重複して定義されている（`r2` と `r3` の `stable_rng`、`r2` と `r2b` の `eta_squared` など）。

## 論文のファイル構成（`iclr2027/`）
- 表: `iclr2027/tables/*.tex`（38 ファイルの `.tex` と `.md`。2026-09-25 の生成）と、日本語版の複製 `iclr2027/ICLR_2027/tables/`（`behavioral_aipsy_coupling_controls.tex`、`v1_e2_standardized_supplement.tex` が追加で、複数ファイルが元と異なる）。`iclr2027/ICLR 2027_JP/` にも `tables/` と `図` がある。
- 同じ内容の表が別名で複数ある。`tables/` の 38 個の `.tex` の先頭の `\label` は 23 種類で（要約ファイルは複数の `\label` を持つため、実際はさらに多い）、例えば `behavioral_aipsy_coupling.tex`、`behavioral_aipsy_rq4_coupling.tex`、`table_behavioral_aipsy_rq4_coupling.tex` は同じ `tab:behavioral_aipsy_rq4_coupling` を、`behavioral_aipsy_summary.tex`、`behavioral_aipsy_sensitivity.tex`、`table_behavioral_aipsy_rq1_sensitivity.tex` は同じ `tab:behavioral_aipsy_rq1_sensitivity` を定義する（同時に `\input` すると `\label` が重複する）。
- 図: `iclr2027/ICLR_2027/figures/` に 15 点の PDF（各 18〜49KB）。`fig1_*`、`fig2_*`、`fig3_*` は元の図、`r9_*`〜`r11_*` は改訂で作り直した図（印刷幅の版、全幅の版、7 pt 版）。`r11_fig4_v3_summary_v2.pdf` は 1 ページ、404 × 128 pt。
- 本文: 英語版 `iclr2027_conference.tex`（463 行）、日本語版 `ICLR_2027/iclr2027_conference_JP.tex`（10,447 行）、改訂版 `..._JP_rev.tex`、元の版 `..._JP_moto.tex`、査読 `review.md`、`review2.md`。

## 依存関係（主要なもの）
- `run.py` → `models/registry.py`（`resolve_models_from_args`）、`io.py`（`resolve_log_dir`）、`data.py`（`describe_loaded_frame`）。Stage スクリプトはサブプロセス起動で呼ぶため、import 依存は無い。
- `likelihood.py` → `models/hooks.py`（生成段階のパッチ時だけ遅延 import）。外部は `numpy`、`torch`、`scipy`（`cdist`、`wasserstein_distance`、`linprog`）、任意で `ot`。
- `geometry.py` → `sklearn`（`Ridge`、`PCA`）、`scipy`（`pdist`、`spearmanr`）、`torch`（SVD）。パッケージ内部への依存は無い。
- `statistics.py` → `numpy`、`pandas`、`scipy`、`statsmodels`（遅延 import）。パッケージ内部への依存は無い。
- `io.py` → `manifests.py`（`is_experiment_completed` の中で遅延 import）。
- `scripts/rebuttal/g2〜g5` → `u0_config`、`u0_gates`、`u0_model`、`u0_protection`、`u0_records`、`u0_runs`、`u0_stats`、`u0_synthetic`（G5 はさらに `u0_split`）。`sys.path` に `scripts/rebuttal/` を入れて import する。
- `g3_independent_gate.py` → `affective_empathy_eval.interventions`（`extract_conditional_directions`、`compute_orthonormal_subspace`）、`u0_model`（`TEMPLATE_CANDIDATE_INDEX`）。
- `g1_postprocess_behavioral.py` → `g1_common`、`r2_behavioral_coupling`（`pair_clinical_neutral`、`stable_rng`）、`reanalysis`、`scoring_variants`、`statistics`。
- `scripts/rebuttal/r3_mode_flatness.py` → `likelihood.py`（候補生成と境界処理）、`reanalysis.py`、`statistics.py`、`affect_directions.py`。
- `r4`、`r5` → `v1/primary/run_phase_c.py` と同じ手順のペア並び、`v2/primary/run_rq4_recovery_patching.py` と同じ PCA-Procrustes（コードは複製）。`r4` は論文 Table 21 を `.tex` から読んで照合する（`parse_table21`）。
- `v3/primary/run_rq1_state_induction.py` → `configs/v3_experiments.yaml`（`gate_criteria`）。ゲートの判定ファイル `v3/results/derived/v3_gate_decision.json` を `run.py` が読む。
- `reanalysis.py` → `configs/rebuttal_reanalysis.yaml`（読み取り専用の結果を入力とする）。

循環参照: `likelihood.py`、`geometry.py`、`statistics.py`、`io.py` の import と、G3、G4、G1 後処理の import を読んだ範囲では検出されなかった。他のモジュールは import 文を確認していない。
