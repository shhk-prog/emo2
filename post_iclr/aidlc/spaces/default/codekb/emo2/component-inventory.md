# コンポーネント一覧

見出しは、深く読んだものについて scope block の `components` と完全一致させている（再スキャンの比較に使う）。「精読」は本体を読んだもの、「精読（一部）」は主な処理や、関数・docstring・例外・定数（規則）まで読んだが、処理の本体の全体ではないもの、「概観」は関数一覧や冒頭の説明だけを見たもの。

### 統合実行CLI
- **責務**: Stage の順序（Behavioral → V1 → V2 → V3）、サブプロセス起動、V3 ゲートの判定、ログ出力。
- **主なファイル**: `src/affective_empathy_eval/run.py`
- **依存**: `models/registry.py`、`io.py`、`data.py`
- **状態**: 精読

### 尤度計算とソフトマックス期待値
- **責務**: 候補 JSON（VA 81、VAD 729）の生成、結合トークン化と境界の正規化、条件付き対数尤度（token 平均）、Softmax、期待値 E[V]、E[A]（E[D]）、分布距離（EMD、W1、JSD）、V2 RQ4 の Recovery 比、生成段階の索引。
- **主なファイル**: `src/affective_empathy_eval/likelihood.py`（全 710 行）
- **依存**: `models/hooks.py`（生成段階のパッチ時だけ遅延 import）、`torch`、`scipy`、任意で `ot`
- **状態**: 精読
- **要点**: 採点トークンが 0 件の候補は `-100.0`。`raw_recorder` で summed LL とトークン数を渡せる（G1 用）。`compute_emd_va` は `ot.emd2` → `linprog` → 周辺分布の近似の順に黙って降りる。

### モデルレジストリ
- **責務**: `configs/models.yaml` からの model set の読み込み、revision と dtype の解決、アーキテクチャ次元の解決。
- **主なファイル**: `src/affective_empathy_eval/models/registry.py`（1〜273 行を精読。後半は未読）
- **依存**: `configs/models.yaml`、`transformers.AutoConfig`（外部取得）
- **状態**: 精読（一部）

### 活性化フックと介入
- **責務**: PyTorch フックの登録（取得、パッチ、方向注入、射影除去）と、中心化射影による介入の方向推定。
- **主なファイル**: `src/affective_empathy_eval/models/hooks.py`（1〜80 行）、`src/affective_empathy_eval/interventions.py`（1〜70 行）
- **依存**: `models/adapters.py`
- **状態**: 精読（一部）。`intervention.py`（単数形）は概観のみ

### 結果保存と出力先解決
- **責務**: 封筒付きの JSON 保存、既存ファイルの退避、完了判定、出力先とログの決定。
- **主なファイル**: `src/affective_empathy_eval/io.py`
- **依存**: `manifests.py`（遅延 import）
- **状態**: 精読

### 統計ユーティリティ
- **責務**: ブートストラップ CI（平均、相関、二変量）、BH の FDR、符号反転の置換検定、paired Cohen の d_z、導出置換（derangement）、LMM（ランダム傾きが失敗したら切片のみへ）、クラスタ置換検定、ファミリー間の対比較。
- **主なファイル**: `src/affective_empathy_eval/statistics.py`（全 426 行）
- **依存**: `numpy`、`pandas`、`scipy`、`statsmodels`（遅延 import）
- **状態**: 精読
- **要点**: `compute_correlation_with_ci` は n<3 で r=0、CI [−1, 1] を返す（`compute_correlation_bootstrap_ci` は NaN）。`seed=42` が既定値として直書き。

### 幾何と相対深度
- **責務**: held-out の Ridge プローブ、交差デコード、Procrustes の不一致度（共通 PCA 64 次元 → 直交回転 → 正規化 Frobenius 残差）、RSA、相対深度 `l/(L-1)`、ブロック出力の取り出し、ピークと重心の解離（net 版は正の値だけで定義し、なければ NaN）。
- **主なファイル**: `src/affective_empathy_eval/geometry.py`（全 378 行）
- **依存**: `scikit-learn`、`scipy`、`torch`（SVD）、`numpy`
- **状態**: 精読
- **要点**: PCA の `random_state=42` が直書き。`compute_peak_depth` は正の保護が無く、net 版（`compute_*_from_net`）と挙動が違う。

### 再解析基盤
- **責務**: rebuttal の再解析（R1〜R8）で共有する実行記録（Git SHA、入力と出力の SHA-256、設定ハッシュ）と統計関数（ブートストラップ、置換検定、FDR など）。
- **主なファイル**: `src/affective_empathy_eval/reanalysis.py`（1〜75 行）、`src/affective_empathy_eval/scoring_variants.py`（`base_scores`、`softmax_last_axis`、`mode_onehot_last_axis`、`variant_probs`、`flatness_diagnostics`）
- **依存**: `configs/rebuttal_reanalysis.yaml`、git（外部コマンド）
- **状態**: 精読（一部）

### V3 RQ1 状態誘導ゲート
- **責務**: 状態誘導の介入と Go/No-Go 判定（`evaluate_go_no_go_gate`）、判定ファイルの出力。
- **主なファイル**: `v3/primary/run_rq1_state_induction.py`（関数一覧と 870〜970 行）
- **依存**: `configs/v3_experiments.yaml`
- **状態**: 精読（一部）

### スケール検証スクリプト
- **責務**: Mistral 7B の Base と Instruct に対する V2 相当（RQ1〜RQ4）の実行。
- **主なファイル**: `scripts/run_scale_validation.py`
- **依存**: `models/registry.py`、`v2/primary/*.py`（サブプロセス）
- **状態**: 精読

### 本番ラッパ
- **責務**: 本番 GPU 実行の入口。仮想環境の有効化、ログの `tee`、`EXTRA_ARGS` の転送。
- **主なファイル**: `scripts/run_production_v3.sh`（精読）ほか `scripts/run_production_{behavioral,v1,v2,all,reruns,scale_ablation}.sh`（概観）
- **依存**: `affective_empathy_eval.run`
- **状態**: 精読（v3 のみ）

### G2 陽性対照
- **責務**: Neutral の活性を Clinical の活性へ置換し、測定系が変化を検出できるかを確かめる（P1、S1、S2、P2、S3）。
- **主なファイル**: `scripts/rebuttal/g2_positive_control.py`（関数、docstring、例外まで）、`configs/rebuttal_g2.yaml`
- **依存**: `scripts/rebuttal/u0_*.py`（U0 共通基盤）、`results/rebuttal/g1_scoring/...`（参照記録）
- **状態**: 精読（一部）。`donor_assignment`（i 以外から非復元抽出）、`expected_sign_arrays`（期待方向の版とハッシュを照合）、`evaluate_gates`（L1 実行・品質、L2 自然差の評価可能性、L3 採用なし）、`derive_verdict`（常に `inconclusive`）、`build_g2_verdict`（C7）の規則を読んだ。経緯と本番の結果は `docs/rebuttal_g2_batch_aligned_capture/` を全文読んだ。本番 `g2_qwen_prod_001` の判定は `inconclusive`（理由 `method_unvalidated`） 追加で、`fit_directions`（RQ1 と同じ手順の ridge、ランダム方向は `control_seed_base` から）、`collect_full`（clean、P1、S1 の donor、S2 恒等、P2 の α 掃引、S3 のランダム方向）、`compute_statistics`（Δβ、回復率、自然差の n_eff・最大 leverage・分母比の 2.5% 点、符号一致率、探索的な p と Holm の表示）、`evaluate_gates`、`derive_verdict` は本体まで読んだ。G-N1 は自然差の平均の CI が 0 を含まないこと、G-N2 は n_eff・leverage・分母比の基準、G-N3 は記録のみ。統計の基準は採用していない（`statistical_criteria: not_adopted`）。1 ペアあたりの前向き計算は、clean 2、P1 1、S1 k1、S2 1、P2（α 数×2 軸）、S3（α 数×2 軸×k3）に比例する

### G5 E4 再設計
- **責務**: 絶対状態の置換（R、O、P、OP の条件）と、Self → Self の陽性対照、random donor と恒等置換の sham。
- **主なファイル**: `scripts/rebuttal/g5_e4_redesign.py`（関数、docstring、例外まで）、`configs/rebuttal_g5.yaml`（先頭 60 行）
- **依存**: `scripts/rebuttal/u0_*.py`、`v1/results/cache/qwen_instruct/`（読み取り専用）
- **状態**: 精読（一部）。変換の学習（Discovery の Neutral だけ。PCA + 直交 Procrustes、`FitConfigError`）、条件 R、O、P、OP、安定性の検査、恒等性の事前検査（`IdentityCheckError`）、陽性対照の状態（区間の位置だけで決め、数値基準は置かない）の規則を読んだ。本番 `g5_qwen_prod_001` は完了の記録が無い（`manifest.json` と `summary.json` が無く、`run.log` は恒等性検査で終わる） 追加で、`fit_transforms`（Discovery の Neutral から μ、PCA 基底、直交 Procrustes のスケールと回転。P と OP の 2 系統）、`apply_transform`（R、O、P、OP。部分空間の外の成分は `outside_subspace` で保持か破棄）、`stability_check`（Discovery 内の分割での回転角、スケール幅、保持残差の基準）、`random_donors`（自分を含めない非復元抽出）、`compute_statistics`（Δβ と整列効果、`e4_ratio_descriptive`）、`pc_status`（`detected`、`reverse_direction_observed`、`not_detected`、`not_evaluable`）、`condition_verdicts`（常に `inconclusive`。Self→Self が検出されなければ `sensitivity_limited`、変換が不安定なら `exploratory_only`）、`evaluate_gates`（E-1〜E-5）は本体まで読んだ

### G3 独立ゲート
- **責務**: 発見（discovery）と確認（confirmation）の分割で、層と方向を独立に選び、確認で評価するゲート。
- **主なファイル**: `scripts/rebuttal/g3_independent_gate.py`（`cv_r2_by_layer`、`select_layer`、`fit_cell_directions`、`evaluate_cell_on_pair`、`evaluate_gates`、`derive_verdict`、`validate_constraints` を精読。`_run_discovery`、`_run_confirmation`、`identity_check` は関数一覧のみ）、`configs/rebuttal_g3.yaml`（全文）
- **依存**: `scripts/rebuttal/u0_*.py`、`affective_empathy_eval.interventions`
- **状態**: 精読（一部）
- **要点**: Discovery は leave-one-emotion-out の CV で層と ridge の α を選ぶ（R² は α の選択に対して楽観的）。判定は常に `inconclusive`（`method_unvalidated`）。

### G4 自由生成
- **責務**: 自由生成（greedy、50 トークン）の厳格な JSON 抽出と、固定候補の期待値との比較（一致率、相関、欠測の代入シナリオ）。
- **主なファイル**: `scripts/rebuttal/g4_free_generation.py`（`extract_strict_v1`、`impute`、`metric_functions`、`analyze` を精読。生成と実行の部分は関数一覧のみ）、`configs/rebuttal_g4.yaml`（全文）
- **依存**: `scripts/rebuttal/u0_*.py`
- **状態**: 精読（一部）

### G1 再採点
- **責務**: 保存済みの生データの再採点（behavioral、V3 gate）と環境比較。代替スコアは CPU の後処理。
- **主なファイル**: `scripts/rebuttal/g1_*.py`（全 7 ファイル）、`src/affective_empathy_eval/scoring_variants.py`、`configs/rebuttal_g1_scoring.yaml`（全文）
- **依存**: `scripts/rebuttal/g1_common.py`
- **状態**: 精読（一部）。全 7 ファイルの関数、docstring、例外まで読んだ。`g1_postprocess_behavioral.py` は冒頭の説明（全文）、`g1_common.py` は構造チェック・環境の記録・GPU 前確認の定義、`g1_rescore_*.py` は主解析と同じ採点関数を呼ぶ構造。処理の中身（数式の実装、bootstrap の詳細）は読んでいない 追加で、`g1_postprocess_behavioral.py` の 139〜510 行（`variant_columns`、`coupling_rows`、`summarize_variant`、`identity_check`、`_compare_one`、`sign_significance_table`）は本体まで読んだ。8 モデルの保存済み `raw_scores.npz` と、後処理の `summary.json` も読んだ（平坦化と符号の感度は business-overview.md の表）。`score_sensitivity` は同じ run の mean-softmax との比較、`primary_reproducibility` は主解析の CSV との比較で、評価不能（値や CI が有限でない）は逆転・消失・出現に数えない

### 再解析 R1〜R8
- **責務**: 保存済みの結果だけを読む CPU の再解析。V3 Gate の閾値感度（R1）、行動結合（R2、R2b、R2c）、最頻値と平坦化（R3）、V1 の自然差に対する相対値（R4）、V1 の幾何の分解（R5）、補正（R6）、図（R7）、付録の補足表（R8）。
- **主なファイル**: `scripts/rebuttal/r1_*.py`〜`r8_*.py`（全 10 ファイル）
- **依存**: `reanalysis.py`、`statistics.py`、`configs/rebuttal_reanalysis.yaml`
- **状態**: 精読（一部）。全ファイルの関数と docstring まで読んだ。R3 は冒頭と出力の要約と表の先頭も読んだ。`r1_v3_gate_tables.py` と `r6_corrections.py` は全文を読んだ（R1 は 4 基準の再計算と、閾値を自然変位の割合に置き換える感度分析で、保存された判定との一致を検査する。R6 は Primary 行と投稿版の行の違いと、H1 の 2 つの基準）。R1 と R6 の `summary.json` も読んだ。他の処理の中身は読んでいない

### 設定ファイル群
- **責務**: モデル定義（`models.yaml`）、実験パラメータ（`v1_experiments.yaml`、`v2_experiments.yaml`、`v3_experiments.yaml`、`scale_validation.yaml`）、rebuttal の仕様（`rebuttal_*.yaml`）。
- **主なファイル**: `configs/*.yaml`
- **依存**: 各スクリプトが読む
- **状態**: 精読（`models.yaml`、`scale_validation.yaml`、`v3_experiments.yaml`、`rebuttal_u0.yaml`、`rebuttal_g2.yaml`、`rebuttal_g5.yaml`）。`v1_experiments.yaml` と `v2_experiments.yaml` は概観

### Rebuttal Configs
- **責務**: 査読対応の実験の仕様。G1（再採点）、G3（独立ゲート）、G4（自由生成）、再解析 R1〜R7 の入力と規則。
- **主なファイル**: `configs/rebuttal_g1_scoring.yaml`、`configs/rebuttal_g3.yaml`、`configs/rebuttal_g4.yaml`、`configs/rebuttal_reanalysis.yaml`（いずれも全文）、`configs/rebuttal_g1_env_check_ids.txt`（概観）
- **依存**: `scripts/rebuttal/*`、`configs/models.yaml`、`configs/v3_experiments.yaml`（閾値の写しを実行時に照合）
- **状態**: 精読
- **要点**: G3 の Discovery は `legacy_single`、Confirmation は `batch_aligned`（`pad_to: 320`）。G1 の候補長は Qwen・Llama・OLMo が VAD 17、Gemma が 15。G4 の抽出規則は SHA-256 で固定。

### Rebuttal Results Store
- **責務**: `results/rebuttal/<analysis>/<run_id>/` に保存された追加実験の出力（追記専用）。
- **主なファイル**: 解析ごとに G1（`g1_scoring/`。34 個の run）、G2〜G5、R1〜R7、`g1_env_comparison/`。サイズは G1 が 98MB、G3 が 48MB、G2 が 4.8MB、G5 が 1.5MB、他は 3MB 以下
- **依存**: 各スクリプトの出力。manifest に入力・出力のハッシュ
- **状態**: 精読（一部）。読んだのは、G2・G3・G4 の本番 `summary.json`、`g2_verdict.json`、G2 の `results_table.csv` と `records.csv` の先頭、G4 の `parse_summary.json` と `comparison_table.csv` の先頭、G5 の `manifest.start.json` と `run.log`、R3 の `summary.json`、`r3_flatness.csv`、`r3_mode_stuck.csv` の先頭。生データの本体（`raw_va.npz`、`discovery_hidden.npz` など）は開いていない 追加で、G1 の `raw_scores.npz`（8 モデル。形状 (480, 3, 729)、`n_scored_tokens` は Qwen・Llama・OLMo が 17、Gemma が 15 で固定）と `raw_va.npz`（V3 gate、2182×81）、G3 の `discovery_hidden.npz`（96 ペア×28 層×1536 次元、位置 3 種×aff・neu）の形状と範囲、`selected_config.json`（選ばれた層と ridge の α。prompt_end は L20、pre_V は L20〜21、pre_A は L26。cv_r2 は 0.44〜0.94）、G5 の `transforms.npz` の形状を、読み取りだけで開いた

### Rebuttal Work Records
- **責務**: 追加実験の計画、承認、結果の記録（`docs/rebuttal_*/`）。
- **主なファイル**: `docs/rebuttal_iclr2027/`、`docs/rebuttal_g2_batch_aligned_capture/`、`docs/rebuttal_g2_g5_implementation/`、`docs/rebuttal_r2c_g1b_postprocess/`
- **依存**: `docs/decision_log.md`
- **状態**: 精読（`rebuttal_iclr2027/rebuttal_draft.md`（約 23 万バイト）は冒頭の 2.5KB のみ。ほかの 19 ファイルは全文）。承認の経緯は `approval_evidence.md`、実行コマンドと見積りは `gpu_run_commands.md`、未確定値は `pending_and_approvals.md`

### U0 共通基盤
- **責務**: rebuttal の共通基盤。設定の検証、ゲート（GPU 前提、環境固定、承認）、run の記録（manifest、保護スナップショット）、分割、統計、合成エンジン、固定 revision のモデル読込と活性の置換。
- **主なファイル**: `scripts/rebuttal/u0_config.py`、`u0_gates.py`、`u0_runs.py`、`u0_records.py`、`u0_protection.py`、`u0_split.py`、`u0_stats.py`、`u0_model.py`、`u0_synthetic.py`
- **依存**: `configs/rebuttal_u0.yaml`、`transformers`
- **状態**: 精読（一部）。`u0_model.py`（`Numerics`、`build_joint_batch`、`score_candidates_padded`、`split_pairs_rq1`）、`u0_stats.py`（冒頭 110 行）、`u0_gates.py`（`check_gpu_preconditions`、`check_environment_pin`、`enforce`）は処理まで読んだ。`u0_config.py`、`u0_runs.py`、`u0_records.py`、`u0_protection.py`、`u0_split.py`、`u0_synthetic.py` は関数、docstring、例外（規則）まで読んだ。処理の中身は読んでいない 追加で、`u0_runs.py`（全文）、`u0_protection.py`（全文）、`u0_records.py`（全文）は本体まで読んだ。run は `os.mkdir` で確保され、`manifest.start.json` と `manifest.json` は各 1 度だけ原子的に新規作成される。`finish` は保護の検査が無いと成功にならず、`extra` による予約項目の上書きを拒否する。`U0Run.__exit__` は例外のときだけ `failed` の manifest を書く。`EXPERIMENT_IDS`（g2、g3、g4、g5、u0_check）と判定の値域は定数で固定されている

### 論文原稿
- **責務**: 投稿論文の日本語改訂版。赤字（`{\color{red} ...}`）の中に修正日時・対応する査読指摘・修正前の文をコメントで残す規約。
- **主なファイル**: `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`（全文）。表 `iclr2027/tables/`（38 ファイルの `\label` を一覧し、5 ファイルの構造と数値を読んだ）。ほかに英語版 `iclr2027/iclr2027_conference.tex`、`iclr2027/ICLR_2027/iclr2027_conference_JP.tex`、`..._JP_moto.tex`、`review.md`、`review2.md`
- **依存**: `iclr2027/tables/*.tex`（`\input` で読む表）、`figures/`、`iclr2027_conference.bib`、`math_commands.tex`
- **状態**: 精読（`..._JP_rev.tex` のみ）。構成は、要旨、はじめに、実験設定、結果（Behavioral、V1、V2、V3）、考察、限界、結論、付録（背景、関連研究、全体設計、各 Stage の方法と結果）。表は 5 ファイル（`v3_gate_decision.tex`、`v3_confirmatory_details.tex`、`v2_reorganization_summary.tex`、`behavioral_aipsy_coupling.tex`、`v1_shared_geometry.tex`）の体裁と数値を読んだ。他の表の中身、図 15 点の中身（名前とサイズのみ）、英語版、他の `.tex` は未読 追加で、`iclr2027/tables/` と `ICLR_2027/tables/` の差分（7 表）、`iclr2027/ICLR_2027/iclr2027_conference.tex`（英語版。9,933 行）の入力と構成を確認した。英語版は 5 つの表を `ICLR_2027/tables/` から読み、日本語版の赤字が一部の表に入っている（本文は未読）

### 行動実験 Behavioral
- **責務**: EmoBank と AIPsy に対する出力レベルの評価と要約。
- **主なファイル**: `behavioral/primary/run_behavioral_emobank.py`、`run_behavioral_aipsy.py`、`behavioral/analysis/*.py`
- **依存**: `affective_empathy_eval`
- **状態**: 概観

### V1 表現と因果重複
- **責務**: Phase A（幾何と probing）、Phase B（意味統制）、Phase C（因果マップと交換可能性）、E6（課題特異化）。
- **主なファイル**: `v1/primary/run_phase_a.py`、`run_phase_b.py`、`run_phase_c.py`、`v1/primary/phase_c/*.py`
- **依存**: `affective_empathy_eval`、`v1/data/processed/`
- **状態**: 概観

### V2 事後学習再編
- **責務**: 幾何の再編、クロス復号、因果マップ、分布回復パッチング、確認的 LMM。
- **主なファイル**: `v2/primary/*.py`、`v2/scripts/*.py`
- **依存**: `affective_empathy_eval`
- **状態**: 概観

### V3 因果利用
- **責務**: RQ2 の時空間マップ、RQ3 の経路媒介、確認的再現（Llama、Gemma、OLMo）。
- **主なファイル**: `v3/primary/run_rq2_spatiotemporal_maps.py`、`run_rq3_path_mediation.py`、`run_confirmatory_replication.py`
- **依存**: `affective_empathy_eval`、`v3/results/derived/`
- **状態**: 概観

### 論文集計
- **責務**: 19 列スキーマへの集約、統計表の出力、LaTeX と Markdown の生成（`results/derived` を読む）。
- **主なファイル**: `src/affective_empathy_eval/paper_summary/`、`scripts/build_all_paper_summaries.py`、`scripts/generate_paper_results_tables.py`、各 Stage の `scripts/build_paper_summary.py`
- **依存**: `results/derived/`、`iclr2027/tables/`（出力先）
- **状態**: 概観

### 評価指標と最適輸送ほか
- **責務**: 最適輸送、指標、方向推定、プロービング、抽出、対照。
- **主なファイル**: `src/affective_empathy_eval/optimal_transport.py`、`metrics.py`、`affect_directions.py`、`probing.py`、`extraction.py`、`controls.py`
- **依存**: `numpy`、`scikit-learn`、`POT`
- **状態**: 概観

### JP論文レビュー支援
- **責務**: 日本語原稿の赤字修正の検査（対応表、移動ログ、ハッシュ、英語差分）。
- **主なファイル**: `scripts/jp_paper_review/checks.py`、`__init__.py`
- **依存**: `tests/test_jp_paper_review_checks.py`
- **状態**: 概観

### テスト群
- **責務**: 単体テストと回帰テスト（pytest）。
- **主なファイル**: `tests/`（約 50 ファイル）、`v1/tests/`（5）、`v3/tests/`（1）
- **依存**: `pyproject.toml` の pytest 設定
- **状態**: 概観（テスト関数の数と `skip` の検索のみ。件数は `docs/` の記録から、全体 649 passed など）
