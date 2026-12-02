# 主要数値の検証表（2026-11-15）

Written for: 論文の著者と、数値の根拠を確認する第三者。

**検証水準**: A＝生出力から独立再計算、B＝ペア単位の派生データから再計算、C＝保存済み集約値との照合のみ、D＝コード上の実行条件のみ確認、E＝未検証。

**『生出力』の意味（重要）**: A 判定の入力は、実験が保存した出力 CSV（`behavioral/results/raw/**`。刺激ごとの期待値 `r_ev` など）で、独立に実装した numpy のコードで再計算した。**トークン単位のログ・隠れ状態・モデルの再推論は含まない**（V1 の隠れ状態は保存されておらず、V3 の `raw` JSON は集約値のみ）。そのため、E1・E2 と V3 の標本ごとの値は A・B にならず、C（照合）または E（未検証）にとどまる。生ログが存在しないものを、再集計だけで A 判定にはしていない。

**コードの版**: RQ3（0.0055）の実行は commit `6ce8318`（`manifest_rq3_qwen.json`）。現在の `v3/primary/run_rq3_path_mediation.py` と `6ce8318` の差は 61 行で、H1 の再現方向を固定するコードの追加のみ（Discovery の選択・方向推定・介入のロジックは同一）。一方 `src/affective_empathy_eval/likelihood.py` は `6ce8318` と 131 行異なる（コミット済みの変更と、未コミットの 30 行。`canonicalize_prompt_candidate_boundary` ほか）。採点関数は実行時と現在で同一とは言えないため、採点に関わる値は D または C とした。

**入力データ**: `v1/data/processed/aipsy_4split_all.csv`（480 行、192 ペア）。sha256 先頭 16 桁 `192b57bbb0dc27e5` が `v3/results/raw/manifest_rq3_qwen.json` の `dataset_hash` と一致（A: 入力の完全性）。

## 1. 論文本文・図・表・査読回答の主要数値

| # | 数値・主張（位置） | 生成コード・関数・実行条件 | 入力・分割・標本数 | 集計式・正規化・符号・単位 | 検証（スクリプト・結果） | 水準 |
|---|---|---|---|---|---|---|
| 1 | Reader–Self 変化量の相関 r = 0.56–0.93（本文 4.1、Figure 2、Table 14）。Qwen Base V 0.809 など | `scripts/rebuttal/r2_behavioral_coupling.py`、`r7_figures.py`（`pearson`） | `behavioral/results/raw/aipsy_4split/behavioral_aipsy_<model>_4split.csv`、192 ペア | Δ=clinical−neutral の期待値（1–9 尺度）、ペアごとの Pearson | `verify_fig1_raw.py`: 8 モデル×V/A の 16 値を numpy で再計算。最大差 9×10⁻¹⁶ | **A** |
| 2 | 感情カテゴリー統制の偏相関 0.543–0.927、感情×ドメイン 48 セル 0.483–0.940、Writer 統制 −0.153〜0.432（本文、Table 15） | `r2_behavioral_coupling.py`（残差化した相関） | 同上。dummy: `target_emotion`、`target_emotion｜domain`、`domain_label`、Writer の Δ | 偏相関＝切片つき OLS 残差の Pearson | `verify_r2_controls.py`: 全解析（3 軸×8 モデル×6 種）が r2_long.csv と最大差 1×10⁻¹⁵ | **A** |
| 3 | 偏相関の 95% CI の下限 > 0（回答 56jh W3） | 同（ペア単位ブートストラップのパーセンタイル、n_boot は `configs/rebuttal_reanalysis.yaml`） | 同上 | パーセンタイル CI | `verify_r2_bootstrap_ci.py`: 再計算は乱数のため近似（下限の差は最大 0.014・0.049）。16 条件すべてで下限 > 0 | **A**（近似） |
| 4 | 入れ替え対照: 入れ替え後の相関 0.60–0.94、対応あり−入れ替え後の差 −0.17〜+0.03、差>0 は 16 条件中 4 条件（本文・付録） | `reanalysis.shuffled_pair_null`（Reader と Self に同じ置換、n_shuffle=2000） | 同上 | 入れ替え後の相関の平均（V・A の 16 条件） | `verify_r2_controls.py`（n_shuffle=20000）: 0.599–0.942、−0.169〜+0.028、4 条件。乱数のため保存値との差は最大 1×10⁻³ | **A** |
| 5 | 語数差調整で相関の変化は小さい（回答 56jh W3、本文は定性的） | `r2c_wordcount_recomputed.py` | 同上 | 調整前後の Δr | `results/rebuttal/r2c_wordcount_recomputed/r2c_wide.csv` の最大 ｜Δr｜: words 0.026・0.033、stored_word_count 0.036・0.052 を確認のみ | C |
| 5b | EmoBank の Self 評定が (5,5,5) に集中: Qwen Instruct 41.4%、OLMo Instruct 76.9%、Base 約 0–1.5%、Llama・Gemma Instruct 0%（本文 1、付録） | `behavioral/analysis/summarize_behavioral_emobank.py` L147–166（最頻値 g 列が全軸 5 の割合） | `behavioral/results/raw/emobank_3way/*.csv`、1000 刺激 | 最頻値(V,A,D)=(5,5,5) の行の割合 | `verify_neutral_rates.py`: 41.4%、76.9%、0.0–1.5% を再現 | **A** |
| 5c | AIPsy 4-split の (5,5,5) 集中（`rebuttal_draft.md` §5・§7 の ncUV W3 草案: OLMo Instruct 26.9–42.1%、30.2%） | 同上 | `behavioral/results/raw/aipsy_4split/*.csv`、480 刺激 | 最頻値 (5,5,5) の割合（Writer/Reader/Self） | `verify_neutral_rates.py`: OLMo Instruct は Writer 26.9%、Reader 42.1%、Self 30.2%（原稿本文にはなく、査読回答の草案のみ） | **A** |
| 6 | 全候補のトークン長が等しく、平均対数尤度の softmax は T=m の softmax と等価。候補長 10/12/15/17（Methods、付録） | `src/affective_empathy_eval/likelihood.py` `compute_sequence_likelihoods_for_candidates`（L584–595: 候補トークンの対数確率の合計を候補トークン数で割る。L416–438 で normalize_length=True・T=1.0 に固定）。実行時の commit は各 manifest に記録（`token_mean`）。詳細は `scoring_definition_verification.md` | 候補空間（729 VAD、81 VA） | 平均 = 総和/m、softmax(x/m)。EOS は付与しない、`add_special_tokens=False` | 実行時の commit（Behavioral `8326758`、V3 `6ce8318` ほか）の実装を git で確認。採点関数は `8326758` 以降と HEAD で同一、`6ce8318` との差は境界の正規化のみで、chat プロンプトでは恒等（4 つのトークナイザで確認）。候補長 m は、2026-11-15 に全刺激で確認（`verify_candidate_lengths.py`: 106,560 プロンプト×全候補、違反 0。V1 の個別スクリプトのプロンプトは対象外） | 実装は D（確定。V3 を実行時の版で再計算してはいない）／候補長の等長性は A（対象範囲内） |
| 7 | 平均エントロピー 6.590 nat（一様 ln729=6.592）（Qwen Base）（本文 2、付録） | `r3_mode_flatness.py` | Qwen Base 729 候補 | 候補分布のエントロピー | 保存結果 `results/rebuttal/r3_mode_flatness/` との照合のみ（生出力 CSV に確率分布は保存されていない） | C |
| 8 | 代替スコア: 総和 0.880/0.911、最頻値 0.441/0.442、主解析 0.809/0.866（本文 4.1、回答） | G1 の再採点（`scripts/rebuttal/g1_rescore_behavioral.py` と後処理） | 8 モデル中 4 モデル（Qwen Base ほか） | Reader–Self Δ 相関 | 主解析の 0.809/0.866 は #1 で A。代替スコア値は保存された G1 結果との照合のみ | 主解析 A／代替 C |
| 9 | E1 デコード R²（図 2 上段、付録 Table 21 ほか） | `v1/primary/*`（Ridge、held-out）、`v1/scripts/build_paper_summary.py` | V1 の隠れ状態（**未保存**）。派生 CSV `v1/results/derived/v1_phase_a/<model>/e1_emobank_decodability.csv` | held-out R²（層別） | `verify_fig2.py`: 図データ CSV が派生 CSV と全点一致（E1 688 点）。隠れ状態がないため、R² 自体の再計算は不可 | C（一次は **E**） |
| 10 | E2 直接デコード R² −52.9→−4.7（標準化）、Reader 最良層 −9.6→−2.8（回答 56jh W4、Table 19・25） | `scripts/rebuttal/r5_v1_alignment.py` | `r5_v1_alignment/20261112T083215Z_…/e2_decomposition.csv` | 層・標準化の事後選択 | 保存済み集約値との照合（Table 19 の再現チェックも一致）。隠れ状態なし | C（一次は **E**） |
| 11 | E3 層別因果効果の大きさ（図 2 下段） | `v1/primary` の E3、`build_paper_summary.py` | `v1/results/derived/v1_phase_c_prompt_end/<model>/e3_causal_map_pair_level.csv` | ペア平均の (ΔV,ΔA) のノルム（`magnitude=√(mean ΔV²+mean ΔA²)`） | `verify_e3_e4_pairlevel.py`: 8 モデルで集約 CSV と最大差 1×10⁻¹⁶（344 点）。方式は 6 通りから最良一致を選んだ | **B** |
| 12 | E4 の matched/random/Self→Self（層×α の平均）、Self→Self の絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下 | `r6_corrections.py` L45–77（`is_confirmatory` の α=1 行） | `e4_interchangeability_pair_level.csv`、primary 層、n=96 ペア | ペア平均の `aligned_self_self_shift_{V,A}` | `verify_e3_e4_pairlevel.py`（全 8 モデル）と `verify_self_self_effect.py`: 中央値 5.37×10⁻⁴、範囲 6.0×10⁻⁵〜2.7×10⁻³、Qwen Base 7.6×10⁻⁵・6.0×10⁻⁵。保存値との最大差 9×10⁻¹⁷ | **B** |
| 13 | cosine 0.571–0.957（対応）／0.069–0.143（ランダム）、Mahalanobis 34%・67%・69–92% | `e4_injection_vector_diagnostics.csv` を作る r6 のコード | V1 E4 の注入ベクトル | cosine、縮小共分散の Mahalanobis | 保存済み集約値との照合のみ | C |
| 14 | V1 の相対効果の範囲 0.039–0.328（査読回答は 0.329） | `scripts/rebuttal/r4_v1_natural_shift.py` | `results/rebuttal/r4_v1_natural_shift/20261112T083211Z_…/e3_pair_level_with_natural.csv`、n=192 | ペアごとの比 intervention/natural の中央値、Table 21 のピーク層 | `verify_relative_effect_range.py`: 最小 0.03948、最大 0.32822。保存値との最大差 8×10⁻¹⁵。四捨五入 0.328（0.329 は外側丸めのみ） | **B** |
| 15 | Gate の部位 L14、相対深度 0.519、prompt_end | `v3/primary/run_rq1_state_induction.py`、`configs/v3_experiments.yaml`（要求深度 0.5） | RQ1: 192 ペアを 134/58 に分割（実行ログ 12:34:09『134 pairs train, 58 pairs test』） | 解決された深度 0.5185＝14/27 | JSON `resolved_relative_depth: 0.5185…` と実行ログで確認 | D／C |
| 16 | Gate の γ（Sufficiency）= 0.00129 [0.00043, 0.00212]／0.00017 [−0.00005, 0.00039] | `run_rq1_state_induction.py`、`estimate_interventional_slope` | テスト 58 ペア。α=−1, −0.5, 0, 0.5, 1 | 符号付き shift の用量 α に対する OLS 傾き。方向は encoding（Ridge α=1）。用量は σ_h 単位 | `v3/results/raw/v3_rq1_gate_qwen.json` の `dose_response_{v,a}`（5 点）から OLS を再計算し、傾き 0.00128757・0.00016890 が一致。**CI は標本ごとの値が未保存のため再計算できず C** | 点推定 **B**／CI C |
| 17 | Gate の S（Specificity）−0.00147 [−0.00248, −0.00044]、AR、TVD、判定 NO_GO | 同 | 同 | S = E_aff − max(E_rand, E_perp)、閾値は設定 | 保存済み集約値と原稿・表・査読回答が一致（水準 C）。標本ごとの値は未保存 | C |
| 18 | 12 方式すべてで NO_GO、96 設定で GO なし、自然変位 0.072/0.085、相対効果 1.8%/0.2%（付録） | `g1_rescore_v3_gate.py`、`g1_postprocess_v3_gate.py` | G1 の出力（`results/rebuttal/g1_scoring/`） | 自然変位は RQ1 テスト 58 行の ｜clean_aff−clean_neu｜ の平均 | 保存済み集約値との照合のみ（G1 の標本ごとの値は未再計算） | C |
| 19 | 0.0055（prompt_end の全層注入の最大効果。本文 4.4、付録、回答 56jh W5） | `v3/primary/run_rq3_path_mediation.py` L303–450（`c_gen_profile`） | Discovery 96 ペアで方向推定（Ridge α=10、ラベル＝Reader の予測）、層化抽出 16 件に注入 | α=1.0（σ 単位）、Self プロンプト、`prompt_end`、Qwen2.5-1.5B-Instruct | JSON `discovery.c_joint_profile` の最大 0.005493（層 3）を再確認。条件はコードと実行ログ（15:21:21 に 96/96 分割。介入 16 件の数は固定値でログに出ない） | 値 **B**／条件 D |
| 20 | 96 ペアと 16 件 | 同 L274–286（分割）、L382（`stratified_causal_subset(n_samples=16)`） | 実行ログ『96 pairs Discovery (96 samples), 96 pairs Confirmation (96 samples)』 | — | 96＝方向推定、16＝介入刺激。分割はログで確認、16 はコードのみ | 分割 A（ログ）／16 は D |
| 21 | マップの n=15、ピーク（Valence: L20・0.741・pre_V・0.0327、Arousal: L21・0.778・pre_A・0.0570）（図 4、本文 4.4） | `v3/primary/run_rq2_spatiotemporal_maps.py` L355、`configs/v3_experiments.yaml` L55（`n_causal_samples: 15`） | `v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json`（`n_map_samples` 192、`n_causal_intervention_samples` 15） | `C_V`, `C_A` 配列（層×段階）のピーク | `verify_v3_maps_h1.py`: `C_V` 最大 0.03266（層 20、pre_V）、`C_A` 最大 0.05703（層 21、pre_A）。15 件は実行ログ 12:56:59『Selected 15 emotion-stratified samples』 | **B**（n は実行ログ） |
| 22 | `n_intervention_samples: 192` の意味 | `run_rq3_path_mediation.py` L830（`n_intervention = args.subsample if >0 else len(df)`）、L834、L857 | `manifest_rq3_qwen.json`（`n_intervention_samples: 192`、`config.subsample: 0`） | — | **介入件数ではなく、データ全体の件数（subsample=0 のとき len(df)）**。ラベルが紛らわしい | D（確定） |
| 23 | H1: 符号付き基準は事後導入。符号なし（リテラル）基準では 0/6。符号付きは Llama V・OLMo V で合格、因果ピークは第 0 層 | `v3/primary/run_confirmatory_replication.py`（`compute_layer_dissociation`、符号は Qwen Discovery の `delta_d_peak` の符号）、`run_rq3_path_mediation.py` の `h1_replication_direction` | 各ファミリー 192 ペア、**H1 は層化抽出 25 件**（`n_intervention_samples: 25`、`sample_ids`） | Δ=d_C*−d_D*、符号 s を掛けた sΔ の CI 下限>0 | JSON `h1_dissociation` の判定を `r6 h1_replication_two_criteria.csv` と照合（C）。**d_peak_D は『介入標本 25 件に絞った』プロファイルで計算され、保存されている `d_profile_full_n` は全 192 件の別のプロファイルのため、再計算できない**（`run_confirmatory_replication.py` L860–879） | C／コード D |
| 24 | H2 の Sufficiency 係数 γ（表 37。Llama 0.0032/0.0018 ほか。範囲 4.3×10⁻⁵〜3.2×10⁻³） | 同（`estimate_interventional_slope`、bootstrap seed 43、n_boot 1000）。方向は decoding（Ridge α=10） | 25 件 | 用量に対する OLS 傾き。Gate の γ（encoding、Ridge α=1）とは別の推定 | 保存済み集約値との照合（C）。標本ごとの shift は未保存 | C |
| 25 | H3（媒介減衰）・H4（時間的対比）（表 37） | 同 | 同 | 媒介減衰＝自然変位−除去後、比は有効標本（n_valid_ratio=4 など）のみ | 保存済み集約値との照合のみ | C |
| 26 | PDF の図番号で: Figure 1（フレームワーク図）、Figure 2（Reader–Self 散布図、r）、Figure 3（層別プロファイル）、Figure 4（V3 マップ）、補足表 Table 15・25 | `scripts/rebuttal/r7_figures.py`、`r8_appendix_supplement_tables.py` | 入力ハッシュ: `results/rebuttal/r7_figures/20261112T082528Z_…/manifest.json`（Figure 3 の 2 CSV のハッシュは現在のファイルと一致） | — | Figure 1: 数値なし。Figure 2: A（#1）。Figure 3: E1 部分 C／E3 部分 B（`verify_fig2.py`）。Figure 4: B（#21）。Table 15: A（#2）。Table 25: C（`e2_decomposition.csv` の書式化） | Figure 2・Table 15 A／Figure 4 B／Figure 3・Table 25 C |

## 2. 丸め処理と有効桁数

- 相対効果（#14）: 3 桁の四捨五入で 0.039–0.328。査読回答の 0.329 は、最大値 0.32822 を切り上げた表示（同じ文の平均の比 0.042–0.333 は四捨五入）。
- Self→Self（#12）: 5.37×10⁻⁴ → 5.4×10⁻⁴（2 桁）。以前 5.5×10⁻⁴ と誤記したのは 9 番目の値で、中央値ではなかった（訂正済み）。
- 入れ替え対照（#4）: 0.599→0.60、0.942→0.94、−0.169→−0.17、+0.028→+0.03。

## 3. 実行時ログの有無（コードからの推定と区別）

| 実行 | 実行時ログ | 内容 |
|---|---|---|
| RQ3（0.0055、Discovery 96/Confirmation 96） | **あり** `results/logs/production_v3_20260921_124547.log`（15:21〜15:29） | 分割 96/96、モデルの revision `989aa798…`、mediator layer 3。介入 16 件の数はログに出ない |
| RQ2 マップ（n=15） | **あり**（同ログ 12:56:59） | 『Selected 15 emotion-stratified samples』 |
| RQ1 Gate | **あり**（同 12:34:09、別ログ 12:46:20） | 134/58 の分割 |
| 確認的再現（H1〜H4、25 件） | 同ログに実行行あり（15:29:19〜）。サンプル数の行はない | JSON の `n_intervention_samples: 25` |
| 行動 Stage・V1・V2 | `results/logs/run_behavioral_*.log` ほか（件数の行は未確認） | 生出力 CSV は存在 |
| G1・r2〜r8 の再分析 | 各 run の `manifest.json`（git_sha、入力ハッシュ） | `results/rebuttal/**/manifest.json` |

## 4. 未検証と、追加で必要になる作業

- **E**（未検証）: E1・E2 の R²、V3 の標本ごとの値（Gate の CI・S・AR・TVD、H1〜H4 の CI・p・FDR 補正の q 値、H1 の `d_peak_D`）、代替スコアの標本ごとの値。保存されていない（隠れ状態、標本ごとの shift）ため、**再計算には GPU 実験の再実行が必要**。再実行は、計画提示と承認の後に行う（今回は実行していない）。
- p 値・FDR（E4 の `q_fdr` など）: 集約値との照合のみ（C）。ブートストラップの CI は #3 で近似再計算したが、他の CI は未再計算。
- 採点関数の版: 実行時（commit `6ce8318`）と現在で `likelihood.py` が異なる。実行時の版で再計算できるかは未確認（D）。
- 0.329 の出どころ、15 件（マップ）と 16 件（0.0055）が同じ抽出方式かどうか（件数の定義は別のコード）: 未確認。
- 行動 Stage の生出力 CSV 自体が、記録された実行（`run_behavioral_*.log`）の出力であることの確認（ハッシュの突き合わせ）: 一部のみ（r7 の manifest の入力ハッシュ）。

## 追記（2026-11-15、H100 再実行の結果の反映）

- 行 19（0.0055、prompt_end の全層注入の最大効果）: 水準 B に加え、**実行時 commit 6ce8318・H100 での再実行（1 回）**を実施。最大効果は 0.005519（層 6）で、**丸め値 0.0055 は一致**。ただし**最大を与える層は不一致**（既存は層 3）、c_joint の 28 層プロファイルの相関は 0.79、mediator_layer は 3→6。**完全再現は未達**（`gpu_verification_runs/rq3_rerun_analysis.md`）。16 件の ID は、導出と再実行ログが完全一致（ログによる確認は初）。
- 原稿・査読回答の数値は変更していない。層別の主張（mediator は L3、最大効果は層 3）は、再現していない。

## 訂正と更新（2026-11-16、人の指示 6c90ec3d）

上の『追記（2026-11-15、H100 再実行の結果の反映）』の行 19 の記述は、次のとおり**置き換える**（元の追記は削除せず残す）。

- 行 19（0.0055、prompt_end の全層注入の最大効果）: **元の実験（2026-09-21、H200＝著者確認情報）: 0.005492694（約 0.0055）、層 L3、stimulus_peak_layer L24。論文の元の実験の数値として保持。**
- **正式採用の追加検証（iag-03、NVIDIA H100 NVL、2026-11-16、ジョブ 125992、commit 6ce8318、seed 42、診断 PASS）: 0.00526595（約 0.0053）、層 L3、L24。** 最大層は一致、効果量は同程度、数値は一致しない。28 層の c_joint の最大絶対差 0.001865（L5）、相関 0.88。完全再現は未達（水準: 追加検証、B に準ずる）。
- 非採用の再実行（iag-02、H100、2026-11-15）: 0.005518698（L6）。研究記録に保存（`gpu_verification_runs/rq3_6ce8318_20261115/`）。
- 取り下げ: 『再実行で丸め値 0.0055 が一致』（B の値。非採用）、『元の実験も H100 と推定』。**H200 は著者確認情報で、実行ログによる独立確認は未了（元ログの GPU 総メモリは H100 NVL 級）。**
- 原稿・査読回答の 0.0055 は変更していない（元の実験の数値）。0.0053 は『追加検証』として区別して原稿に追記した。

## 訂正（2026-11-16、人の指示 04f3b2fc）

上の『訂正と更新（6c90ec3d）』の『元の実験（H200＝著者確認情報）』『H200 は著者確認情報で、独立確認は未了』は**訂正**する。

- **元の実験 A（2026-09-21）の使用 GPU は個別には未確定**（研究全体では主に H200、一部に iag-02・iag-03 の H100 系 GPU も使用。A がどれかは未確認）。H200・H100 のいずれとも断定しない。元のログの OOM 警告の総メモリ 99,949,674,496 バイトは H100 系の報告値と一致するが、型番を確定する証拠ではない。
- 行 19: A 0.005492694（約 0.0055、L3）、C（iag-03、NVIDIA H100 NVL、正式な追加検証）0.00526595（約 0.0053、L3）、B（iag-02、NVIDIA H100、保持）0.005518698（L6）。C の採用は B・C の結果確認後の判断で、事前基準ではない。差の原因は未特定で、特定の GPU 機種差に帰属させない。
