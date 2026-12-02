# 査読回答の訂正案（2026-11-15 更新）

Written for: 論文の著者（`review.md`・`rebuttal_draft.md` を最終版にする人）。

**この文書は提案のみ。`iclr2027/ICLR_2027/review.md` と `docs/rebuttal_iclr2027/` は変更していない**（他 Intent との競合を避けるため。SHA-256 で作業の前後に変化がないことを確認）。行番号は 2026-11-15 時点。

**適用できる差分（unified diff）**: `rebuttal_patches/review.md.patch`・`rebuttal_patches/rebuttal_draft.md.patch`（基準の SHA-256・適用手順・競合確認の注意は `rebuttal_patches/README.md`）。コピー上で適用し、想定どおりの結果になることを確認済み。

全文照合の方法: (1) `review.md` の回答部（127–240 行）の数値 74 個を日本語原稿・表と照合（72 個一致、残りは 0.329 と表記の違いのみ。負の数 14 個は符号まで一致）。(2) 4 つの誤りを、`review.md` と `rebuttal_draft.md` の全行から検索し、査読者・指摘ごとに分類した。(3) `rebuttal_draft.md` は、§1〜4 の根拠メモ、§5 の日本語草案、§6 の英文案、§7 の OpenReview 用英文コメント、『最終回答』（`review.md` の回答部と同文）で構成されるため、同じ誤りが複数の節に現れる。

## 訂正候補の件数

| 誤り | 56jh | ncUV | Vt8r | 査読者に直接紐づかないメモ・共通 |
|---|---|---|---|---|
| 1. 96 ペアと 16 件の混同 | 4 | 0 | 0 | 1 |
| 2. 0.329 と 0.328 | 1 | 0 | 7 | 2 |
| 3. 入れ替え対照について『ほとんど変化しない』 | 2 | 0 | 0 | 1 |
| 4. Self→Self 陽性対照の効果量について『10⁻³ 程度』 | 4 | 0 | 5 | 6 |

ncUV への回答には、4 つの誤りのいずれも現れない（確認済み）。

---

## 1. 96 ペアと 16 件の混同

**根拠（コード・CSV・JSON・算出式）**

- `v1/data/processed/aipsy_4split_all.csv`（192 ペア。sha256 先頭 16 桁 `192b57bbb0dc27e5` が `v3/results/raw/manifest_rq3_qwen.json` の `dataset_hash` と一致）
- `v3/primary/run_rq3_path_mediation.py` L274–286（ペア単位で 96/96 に分割）、L318–390（方向推定は Discovery 全 96 ペア。Ridge α=10、ラベルは Reader の予測）、L382（介入刺激は `stratified_causal_subset(n_samples=16)` の固定値）
- 実行ログ `results/logs/production_v3_20260921_124547.log` 15:21:21『Group split on pair_id: 96 pairs Discovery (96 samples), 96 pairs Confirmation (96 samples)』、15:27:43『Discovery Result: stim_peak_layer=24, mediator_layer=3』。介入 16 件の数は、コード上の固定値で、ログには出力されない（水準 D）
- `v3/results/raw/v3_path_mediation_qwen.json` の `discovery.c_joint_profile` の最大 = 0.005493（層 3）。同 JSON の `n_intervention_samples: 192` は `args.subsample` が 0 のときの `len(df)`（データ全体の件数）で、介入件数ではない（`run_rq3_path_mediation.py` L830・L834）

**訂正理由**: 0.0055 は、方向を Discovery 96 ペア全体で推定し、層化抽出した 16 件に注入した効果の最大値である。『独立した 96 ペアに注入』は、効果の標本数が 96 に読める。また『独立』は Confirmation との分離の意味に限られ、方向推定と介入の刺激は同じ Discovery 半分である。

### 56jh への回答

**review.md 149 行**（最終回答、コメント ID: W5、指摘: 56jh W5 V3 Gate の介入位置（固定相対深度）と方向推定）

- 現在の回答文: 独立したDiscoveryデータの一部を用いた全層への介入では、prompt_endでの最大効果は0.0055でした。
- 訂正案（置き換え後の全文）: Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endでの最大効果は0.0055でした。

**rebuttal_draft.md 551 行**（§5 草案、コメント ID: W5、指摘: 56jh W5 V3 Gate の介入位置（固定相対深度）と方向推定）

- 現在の回答文: RQ3 Discovery の独立した半分で decoding 方向を全層に注入した場合も、最大 0.0055 でした。
- 訂正案（置き換え後の全文）: RQ3 の Discovery 半分（Confirmation とは分離した 96 ペア）で decoding 方向を推定し、Discovery から層化抽出した 16 件に全層で注入した場合も、最大 0.0055 でした。

**rebuttal_draft.md 1014 行**（§7 英文コメント、コメント ID: 56jh-W5、指摘: 56jh W5 V3 Gate の介入位置（固定相対深度）と方向推定）

- 現在の回答文: (injecting the decoding direction at all layers, in an independent half of RQ3 Discovery, gave at most 0.0055)
- 訂正案（置き換え後の全文）: (estimating the decoding direction on the 96 Discovery pairs, which are disjoint from the Confirmation half, and injecting it at all layers into a stratified subset of 16 Discovery stimuli gave at most 0.0055)

**rebuttal_draft.md 1194 行**（最終回答、コメント ID: W5、指摘: 56jh W5 V3 Gate の介入位置（固定相対深度）と方向推定）

- 現在の回答文: 独立したDiscoveryデータの一部を用いた全層への介入では、prompt_endでの最大効果は0.0055でした。
- 訂正案（置き換え後の全文）: Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endでの最大効果は0.0055でした。

### 査読者に直接は紐づかない記述（根拠メモ・総論・照合メモ）

**rebuttal_draft.md 324 行**（§1〜4、コメント ID: —）

- 現在の記述: - RQ3 Discovery 半分（独立 96 ペア）で、decoding 方向を prompt_end の全層に注入した効果も最大 0.0055 にとどまる。他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度。
- 訂正案: - RQ3 の Discovery 半分（Confirmation と分離した 96 ペア）で decoding 方向（Ridge、α=10）を推定し、Discovery から層化抽出した 16 件の刺激に prompt_end の全層で注入した効果は最大 0.0055 にとどまる（Qwen2.5-1.5B-Instruct、Self タスク、α=1.0）。他の 3 family の H2（decoding 方向、prompt_end）の係数も 10⁻³ 以下（4.3×10⁻⁵〜3.2×10⁻³）。

**影響範囲（同じ記述が現れる箇所の全て）**: review.md 149, rebuttal_draft.md 324, rebuttal_draft.md 551, rebuttal_draft.md 1014, rebuttal_draft.md 1194

---

## 2. 0.329 と 0.328

**根拠（コード・CSV・JSON・算出式）**

- `results/rebuttal/r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/e3_relative_to_natural.csv`（`split=all`、`median_pairwise_ratio`：最小 0.0394830、最大 0.3282163）
- `e3_pair_level_with_natural.csv` からの独立再計算 `docs/jp_paper_revision/numeric_verification/verify_relative_effect_range.py`（ペアごとの比 `intervention_magnitude/natural_magnitude` の中央値、n=192、保存値との最大差 8×10⁻¹⁵）。水準 B
- 丸め: 四捨五入 0.039–0.328。0.329 は『下限切り捨て・上限切り上げ』の外側丸めでのみ生じる。同じ文の平均の比 0.042–0.333 は四捨五入（外側丸めなら 0.334）で、方式が一貫していない。0.329 の出どころは未確認

**訂正理由**: 同じ指標・同じ集計条件で、最大値 0.32822 を 3 桁で 0.329 と表示している。四捨五入では 0.328。日本語原稿は 0.328（2026-11-14 22:30 訂正）。

### 56jh への回答

**rebuttal_draft.md 495 行**（§5 草案、コメント ID: W2、指摘: 56jh W2 スコアリング（平均トークン対数尤度の softmax）の妥当性）

- 現在の回答文: 効果の大きさは自然変化量との比（V1: 0.039–0.329、R4。
- 訂正案（置き換え後の全文）: 効果の大きさは自然変化量との比（V1: 0.039–0.328、R4。

### Vt8r への回答

**review.md 204 行**（最終回答、コメント ID: W1、指摘: Vt8r W1 スコアリングで介入効果が小さく見える・固定閾値）

- 現在の回答文: V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.329でした。
- 訂正案（置き換え後の全文）: V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.328でした。

**review.md 212 行**（最終回答、コメント ID: Q1、指摘: Vt8r Q1 代替スコアで主要な結論は維持されるか（自然変化量に対する相対効果））

- 現在の回答文: 自然な刺激変化に対する相対的な効果については、V1で0.039–0.329、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。
- 訂正案（置き換え後の全文）: 自然な刺激変化に対する相対的な効果については、V1で0.039–0.328、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。

**rebuttal_draft.md 678 行**（§5 草案、コメント ID: W1、指摘: Vt8r W1 スコアリングで介入効果が小さく見える・固定閾値）

- 現在の回答文: V1 の介入の大きさは、自然な Clinical–Neutral 変化量との比で 0.039–0.329（R4。
- 訂正案（置き換え後の全文）: V1 の介入の大きさは、自然な Clinical–Neutral 変化量との比で 0.039–0.328（R4。

**rebuttal_draft.md 712 行**（§5 草案、コメント ID: Q1、指摘: Vt8r Q1 代替スコアで主要な結論は維持されるか（自然変化量に対する相対効果））

- 現在の回答文: - **自然変化量に対する相対値（質問の後半）**: V1 は R4 で 0.039–0.329（Table 21 のピーク層、ペアごとの比の中央値、8 モデル・課題）、V3 Gate の Sufficiency は自然変位の 1.8%（V）・0.2%（A）（R1）です。
- 訂正案（置き換え後の全文）: - **自然変化量に対する相対値（質問の後半）**: V1 は R4 で 0.039–0.328（Table 21 のピーク層、ペアごとの比の中央値、8 モデル・課題）、V3 Gate の Sufficiency は自然変位の 1.8%（V）・0.2%（A）（R1）です。

**rebuttal_draft.md 1101 行**（§7 英文コメント、コメント ID: Vt8r-Q1、指摘: Vt8r Q1 代替スコアで主要な結論は維持されるか（自然変化量に対する相対効果））

- 現在の回答文: V3 gate: the NO_GO verdict held under all 12 scoring variants for one model, with the pre-specified absolute thresholds and directions fixed to those estimated under the primary score; this does not show that the intervention is ineffective. Relative to the natural Clinical-Neutral change: for the gate the sufficiency point estimate is 1.8% (V) and 0.2% (A) of it; for V1, the per-pair ratio of the intervention magnitude to the natural Clinical-Neutral change, taken as the median over pairs at the peak layer of Table 21, is 0.039-0.329 across the 8 models and tasks (a separate post-hoc computation). We have not repeated this normalization for the alternative scores.
- 訂正案（置き換え後の全文）: V3 gate: the NO_GO verdict held under all 12 scoring variants for one model, with the pre-specified absolute thresholds and directions fixed to those estimated under the primary score; this does not show that the intervention is ineffective. Relative to the natural Clinical-Neutral change: for the gate the sufficiency point estimate is 1.8% (V) and 0.2% (A) of it; for V1, the per-pair ratio of the intervention magnitude to the natural Clinical-Neutral change, taken as the median over pairs at the peak layer of Table 21, is 0.039-0.328 across the 8 models and tasks (a separate post-hoc computation). We have not repeated this normalization for the alternative scores.

**rebuttal_draft.md 1319 行**（最終回答、コメント ID: W1、指摘: Vt8r W1 スコアリングで介入効果が小さく見える・固定閾値）

- 現在の回答文: V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.329でした。
- 訂正案（置き換え後の全文）: V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.328でした。

**rebuttal_draft.md 1359 行**（最終回答、コメント ID: Q1、指摘: Vt8r Q1 代替スコアで主要な結論は維持されるか（自然変化量に対する相対効果））

- 現在の回答文: 自然な刺激変化に対する相対的な効果については、V1で0.039–0.329、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。
- 訂正案（置き換え後の全文）: 自然な刺激変化に対する相対的な効果については、V1で0.039–0.328、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。

### 査読者に直接は紐づかない記述（根拠メモ・総論・照合メモ）

**rebuttal_draft.md 99 行**（§1〜4、コメント ID: —）

- 現在の記述: - V1 の相対値 [正式再計算: R4 `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/`、`e3_relative_to_natural.csv`、全 192 ペア]: 同じ 729 空間・同じプロンプトで、Table 21 のピーク層での介入の大きさ（ペアごとの比の中央値）÷ 自然 |C−N| は 0.039–0.329 だった（平均の大きさの比は 0.042–0.333）。
- 訂正案: - V1 の相対値 [正式再計算: R4 `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/`、`e3_relative_to_natural.csv`、全 192 ペア]: 同じ 729 空間・同じプロンプトで、Table 21 のピーク層での介入の大きさ（ペアごとの比の中央値）÷ 自然 |C−N| は 0.039–0.328 だった（平均の大きさの比は 0.042–0.333）。

**rebuttal_draft.md 791 行**（§6、コメント ID: Q4）

- 現在の記述: | V1 の介入の大きさ ÷ 自然変化量（0.039–0.329）、Table 21 の再現 | `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/e3_relative_to_natural.csv`、`summary.json`、`manifest.json` | 8 モデルの V1。
- 訂正案: | V1 の介入の大きさ ÷ 自然変化量（0.039–0.328）、Table 21 の再現 | `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/e3_relative_to_natural.csv`、`summary.json`、`manifest.json` | 8 モデルの V1。

**影響範囲（同じ記述が現れる箇所の全て）**: review.md 204, review.md 212, rebuttal_draft.md 99, rebuttal_draft.md 495, rebuttal_draft.md 678, rebuttal_draft.md 712, rebuttal_draft.md 791, rebuttal_draft.md 1101, rebuttal_draft.md 1319, rebuttal_draft.md 1359

---

## 3. 入れ替え対照について『ほとんど変化しない』

**根拠（コード・CSV・JSON・算出式）**

- `scripts/rebuttal/r2_behavioral_coupling.py`、`src/affective_empathy_eval/reanalysis.py` `shuffled_pair_null`（Reader と Self に同じ置換、n_shuffle=2000）、保存結果 `results/rebuttal/r2_behavioral_coupling/20261112T083127Z_bb1560c_b9bc01dc_96110ab5/r2_long.csv`（`shuffle_null_mean`、`matched_minus_shuffle_null_mean`）
- 生出力 CSV `behavioral/results/raw/aipsy_4split/*.csv` からの独立再計算 `numeric_verification/verify_r2_controls.py`（n_shuffle=20000）: 入れ替え後の相関 0.599–0.942、差（対応あり−入れ替え後の平均）−0.169〜+0.028、差>0 は 16 条件中 4 条件（保存値と同じ）。水準 A（生出力 CSV。トークン単位の生ログではない）

**訂正理由**: 『ほとんど変化しない』は、条件によって相関が低下する（最大 0.17 高くなる／0.03 低くなる、符号は『対応あり−入れ替え後』）事実と合わず、日本語原稿は『低下する条件はあったが、一様には消失しなかった』に訂正済み。

### 56jh への回答

**review.md 141 行**（最終回答、コメント ID: W3、指摘: 56jh W3 行動結合が感情特異的な対応を分離できていない（交絡））

- 現在の回答文: また、Neutral刺激のみでもReaderとSelfの評定は高く相関し、Clinical–Neutralの対応をランダムに入れ替えても相関はほとんど変化しませんでした。
- 訂正案（置き換え後の全文）: また、Neutral刺激のみでもReaderとSelfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。

**rebuttal_draft.md 1166 行**（最終回答、コメント ID: W3、指摘: 56jh W3 行動結合が感情特異的な対応を分離できていない（交絡））

- 現在の回答文: また、Neutral刺激のみでもReaderとSelfの評定は高く相関し、Clinical–Neutralの対応をランダムに入れ替えても相関はほとんど変化しませんでした。
- 訂正案（置き換え後の全文）: また、Neutral刺激のみでもReaderとSelfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。

### 査読者に直接は紐づかない記述（根拠メモ・総論・照合メモ）

**review.md 746 行**（照合・整理メモ、コメント ID: Q4）

- 現在の記述: > Positive Reader–Self change correlations were observed across the primary model conditions. However, additional controls substantially qualified their interpretation. Correlations remained positive after controlling for emotion category and domain, but decreased markedly after controlling for Writer changes. High correlations were also observed for Neutral stimuli, and random reassignment of Clinical–Neutral pair correspondence produced little change. These findings indicate that the observed coupling includes a substantial task-nonspecific response component and should be interpreted as descriptive covariation rather than direct evidence of shared affect-specific processing.
- 訂正案: (英文案。入れ替え後の相関は 0.60–0.94 で、対応ありより低くなったのは 16 条件中 4 条件、差（対応あり−入れ替え後の平均）は −0.17 から +0.03。一様には消失しなかった、と書き換える)

**影響範囲（同じ記述が現れる箇所の全て）**: review.md 141, review.md 746, rebuttal_draft.md 1166

---

## 4. Self→Self 陽性対照の効果量について『10⁻³ 程度』

**根拠（コード・CSV・JSON・算出式）**

- `v1/results/derived/v1_phase_c_prompt_end/<model>/e4_interchangeability_pair_level.csv`（`aligned_self_self_shift_{V,A}`、primary 層・α=1、n=96 ペア）からの独立再計算 `numeric_verification/verify_self_self_effect.py`: 絶対値の中央値 5.37×10⁻⁴、範囲 6.0×10⁻⁵〜2.7×10⁻³（16 条件）、Qwen Base は 7.6×10⁻⁵・6.0×10⁻⁵（保存値との最大差 9×10⁻¹⁷）。水準 B
- primary 層の選び方: `scripts/rebuttal/r6_corrections.py` L45–77（`is_confirmatory=True` の α=1 行）。保存結果 `results/rebuttal/r6_corrections/20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0/table22_e4_primary.csv`

**訂正理由**: 『10⁻³ 程度』は、中央値 5.4×10⁻⁴ より約 2 倍大きく、Qwen Base（10⁻⁴ 以下）との差を隠す。日本語原稿は中央値と範囲の記述に訂正済み。

### 56jh への回答

**review.md 145 行**（最終回答、コメント ID: W4、指摘: 56jh W4 クロスタスク因果転移が表現の不整合を考慮していない）

- 現在の回答文: しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は (10^{-3}) 程度にとどまりました。
- 訂正案（置き換え後の全文）: しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。

**rebuttal_draft.md 539 行**（§5 草案、コメント ID: W4、指摘: 56jh W4 クロスタスク因果転移が表現の不整合を考慮していない）

- 現在の回答文: - 第三に、より根本的な問題として、E4 の同じタスク内の陽性対照（Self→Self）の効果も 10⁻³ 程度で、測定系にこの位置での介入を検出する感度がありませんでした。
- 訂正案（置き換え後の全文）: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

- 備考: 根拠メモ・草案内の記述

**rebuttal_draft.md 1003 行**（§7 英文コメント、コメント ID: 56jh-W4、指摘: 56jh W4 クロスタスク因果転移が表現の不整合を考慮していない）

- 現在の回答文: We decomposed the failure as you suggested. (1) The large negative direct-transfer R^2 in V1 is mainly due to task offset/scale mismatch and overfitting of a full-dimensional probe. At the layer used in Table 19 for Qwen Base valence (layer 15, the layer with the maximum alignment gain, chosen post hoc), per-task standardization alone raises R^2 from -52.9 to -4.7, and the within-task R^2 of the same probe is itself negative (-0.988 / -0.971). At the Reader decodability peak layer of E1 (layer 22; chosen without looking at the alignment gain, but on the same EmoBank data, so it is also a data-dependent choice and not a pre-specified or independent layer) the corresponding values are -9.6 (raw) and -2.8 (per-task standardized). Because Table 19 selected its layer by maximum gain, its gain is inflated; we will replace it with a version at the E1 peak layer. (2) E4 injects the within-pair difference (Clinical minus Neutral), so the task mean offset cancels by construction. Consistently, the cosine between the injected Reader difference and the Self difference at the Primary layer was 0.571-0.957 for matched pairs (smallest for Gemma Instruct) and 0.069-0.143 for random donors (8 models), and it stays close to the raw value after Procrustes alignment. (3) More fundamentally, the within-task positive control of E4 (Self to Self) also has an effect of only about 1e-3, so the measurement could not detect an intervention at this position. The E4 null is therefore indeterminate; it is not evidence against interchangeability.
- 訂正案（置き換え後の全文）: We decomposed the failure as you suggested. (1) The large negative direct-transfer R^2 in V1 is mainly due to task offset/scale mismatch and overfitting of a full-dimensional probe. At the layer used in Table 19 for Qwen Base valence (layer 15, the layer with the maximum alignment gain, chosen post hoc), per-task standardization alone raises R^2 from -52.9 to -4.7, and the within-task R^2 of the same probe is itself negative (-0.988 / -0.971). At the Reader decodability peak layer of E1 (layer 22; chosen without looking at the alignment gain, but on the same EmoBank data, so it is also a data-dependent choice and not a pre-specified or independent layer) the corresponding values are -9.6 (raw) and -2.8 (per-task standardized). Because Table 19 selected its layer by maximum gain, its gain is inflated; we will replace it with a version at the E1 peak layer. (2) E4 injects the within-pair difference (Clinical minus Neutral), so the task mean offset cancels by construction. Consistently, the cosine between the injected Reader difference and the Self difference at the Primary layer was 0.571-0.957 for matched pairs (smallest for Gemma Instruct) and 0.069-0.143 for random donors (8 models), and it stays close to the raw value after Procrustes alignment. (3) More fundamentally, the within-task positive control of E4 (Self to Self) also has an effect of only a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so the measurement could not detect an intervention at this position. The E4 null is therefore indeterminate; it is not evidence against interchangeability.

**rebuttal_draft.md 1182 行**（最終回答、コメント ID: W4、指摘: 56jh W4 クロスタスク因果転移が表現の不整合を考慮していない）

- 現在の回答文: しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は (10^{-3}) 程度にとどまりました。
- 訂正案（置き換え後の全文）: しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。

### Vt8r への回答

**review.md 208 行**（最終回答、コメント ID: W2、指摘: Vt8r W2 陰性結果の代替説明（座標差・オフセット・分布外））

- 現在の回答文: さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が (10^{-3}) 程度にとどまった点です。
- 訂正案（置き換え後の全文）: さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。

**rebuttal_draft.md 696 行**（§5 草案、コメント ID: W2、指摘: Vt8r W2 陰性結果の代替説明（座標差・オフセット・分布外））

- 現在の回答文: - 最も重要な点として、E4 の同じタスク内の陽性対照も 10⁻³ 程度であり、この位置・この測定では交換可能性について判定する力がありませんでした。
- 訂正案（置き換え後の全文）: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

- 備考: 根拠メモ・草案内の記述

**rebuttal_draft.md 1090 行**（§7 英文コメント、コメント ID: Vt8r-W2、指摘: Vt8r W2 陰性結果の代替説明（座標差・オフセット・分布外））

- 現在の回答文: We agree: the failure first shows a limit of our intervention method. Coordinates: E4 injects a difference, so offsets cancel; the injected vector already has a high cosine with the Self difference in raw coordinates (matched 0.571-0.957, random donors 0.069-0.143; Primary layer, 8 models), so we expect little room for improvement by alignment (an aligned E4 has not been run). Off-manifold: using a Mahalanobis distance (a rough indicator that depends strongly on shrinkage), the share of matched injections beyond the 95th percentile of real Self states is 6-10% in 5 of 8 models, but 34% for Qwen Base and 67% for Gemma Instruct, and other models also leave the distribution, so "mostly on-distribution" cannot be claimed. Random donors go further out (69-92%), so the comparison conditions are not matched. Most importantly, the within-task positive control of E4 is also about 1e-3, so this position and measurement cannot decide interchangeability.
- 訂正案（置き換え後の全文）: We agree: the failure first shows a limit of our intervention method. Coordinates: E4 injects a difference, so offsets cancel; the injected vector already has a high cosine with the Self difference in raw coordinates (matched 0.571-0.957, random donors 0.069-0.143; Primary layer, 8 models), so we expect little room for improvement by alignment (an aligned E4 has not been run). Off-manifold: using a Mahalanobis distance (a rough indicator that depends strongly on shrinkage), the share of matched injections beyond the 95th percentile of real Self states is 6-10% in 5 of 8 models, but 34% for Qwen Base and 67% for Gemma Instruct, and other models also leave the distribution, so "mostly on-distribution" cannot be claimed. Random donors go further out (69-92%), so the comparison conditions are not matched. Most importantly, the within-task positive control of E4 is also a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so this position and measurement cannot decide interchangeability.

**rebuttal_draft.md 1119 行**（§7 英文コメント、コメント ID: Vt8r-Q3、指摘: Vt8r Q3 整列・オフセット補正で因果転移は改善するか）

- 現在の回答文: Not shown yet. As explained in our answer to W2, E4 injects within-pair differences, so offset correction cannot matter in principle, and the change of the injected vector under Procrustes alignment is small (checked on cached data). Offset correction and Procrustes alignment are meaningful for absolute-state replacement, which should be evaluated with within-task replacement as a positive control. We have not run this experiment, so we cannot say whether alignment or offset correction improves causal transfer. It is future work, and the E4 null remains indeterminate (the within-task positive control is itself about 1e-3).
- 訂正案（置き換え後の全文）: Not shown yet. As explained in our answer to W2, E4 injects within-pair differences, so offset correction cannot matter in principle, and the change of the injected vector under Procrustes alignment is small (checked on cached data). Offset correction and Procrustes alignment are meaningful for absolute-state replacement, which should be evaluated with within-task replacement as a positive control. We have not run this experiment, so we cannot say whether alignment or offset correction improves causal transfer. It is future work, and the E4 null remains indeterminate (the within-task positive control is itself a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base)).

**rebuttal_draft.md 1337 行**（最終回答、コメント ID: W2、指摘: Vt8r W2 陰性結果の代替説明（座標差・オフセット・分布外））

- 現在の回答文: さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が (10^{-3}) 程度にとどまった点です。
- 訂正案（置き換え後の全文）: さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。

### 査読者に直接は紐づかない記述（根拠メモ・総論・照合メモ）

**review.md 801 行**（照合・整理メモ、コメント ID: Q4）

- 現在の記述: > The tested Reader-to-Self difference-vector interventions did not show robust specificity relative to random-transfer controls. However, the same-task Self-to-Self positive-control interventions also produced effects of approximately 10⁻³, indicating limited sensitivity of the present intervention and measurement procedure. Consequently, these results do not establish whether the affect-relevant representations are causally interchangeable across tasks.
- 訂正案: > The tested Reader-to-Self difference-vector interventions did not show robust specificity relative to random-transfer controls. However, the same-task Self-to-Self positive-control interventions also produced effects of approximately 10⁻³, indicating limited sensitivity of the present intervention and measurement procedure. Consequently, these results do not establish whether the affect-relevant representations are causally interchangeable across tasks.

**rebuttal_draft.md 40 行**（§1〜4、コメント ID: —）

- 現在の記述: V1 効果 1e-3 vs V3 閾値 0.1/0.05。
- 訂正案: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

**rebuttal_draft.md 234 行**（§1〜4、コメント ID: —）

- 現在の記述: - **陽性対照が機能していない**: Self→Self（α=1）の効果も ±2.7×10⁻³ 程度で、Transfer Ratio は全行で計算不能（|E[S→S]|<0.05、paper.txt 4740–4745）。
- 訂正案: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

**rebuttal_draft.md 324 行**（§1〜4、コメント ID: —）

- 現在の記述: 他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度。
- 訂正案: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

**rebuttal_draft.md 391 行**（§1〜4、コメント ID: —）

- 現在の記述: | 5 | **E4 の陽性対照が 10⁻³ で感度がない** | C-2 | E4 を「判定不能」に格下げする |
- 訂正案: （該当の『10⁻³ 程度』を、『絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下）』に置き換える）

**rebuttal_draft.md 925 行**（General Response、コメント ID: GR-2）

- 現在の記述: Planned revisions: (i) report alternative scores (summed log-likelihood, temperature sweep, mode) next to the primary score and rewrite Appendix C.8.1, whose explanation was inaccurate; (ii) restore all V3 gate estimates and CIs in Appendix Q; (iii) weaken the interpretation of the behavioral coupling, which contains a large task-non-specific component (56jh-W3), and of the E4 null, which is indeterminate because its own within-task positive control is only about 1e-3; (iv) add data figures and define terms in Methods; (v) weaken "provides a mechanistic basis for selective interventions".
- 訂正案: Planned revisions: (i) report alternative scores (summed log-likelihood, temperature sweep, mode) next to the primary score and rewrite Appendix C.8.1, whose explanation was inaccurate; (ii) restore all V3 gate estimates and CIs in Appendix Q; (iii) weaken the interpretation of the behavioral coupling, which contains a large task-non-specific component (56jh-W3), and of the E4 null, which is indeterminate because its own within-task positive control is only a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base); (iv) add data figures and define terms in Methods; (v) weaken "provides a mechanistic basis for selective interventions".

**影響範囲（同じ記述が現れる箇所の全て）**: review.md 145, review.md 208, review.md 801, rebuttal_draft.md 40, rebuttal_draft.md 234, rebuttal_draft.md 324, rebuttal_draft.md 391, rebuttal_draft.md 539, rebuttal_draft.md 696, rebuttal_draft.md 925, rebuttal_draft.md 1003, rebuttal_draft.md 1090, rebuttal_draft.md 1119, rebuttal_draft.md 1182, rebuttal_draft.md 1337

---

## 5. 日本語原稿との整合の確認（上の 4 件以外）

| 項目 | 結果 |
|---|---|
| 回答中の数値 74 個 | 72 個が原稿に存在。残りは `0.329`（上記 2）と表記の違いのみの `(10^{-3})` |
| 負の数 14 個 | 符号まで一致 |
| ncUV W2・56jh W7 の限界（2 データセット、数値評定、自然対話、1–1.5B） | 原稿の限界の節に記載あり |
| 付録 Q の数値（γ・S・AR・TVD と信頼区間） | 原稿・表と一致。γ の点推定は `v3/results/raw/v3_rq1_gate_qwen.json` の用量反応（α=−1〜1 の 5 点）から OLS で再計算して一致（0.00128757、水準 B）。信頼区間・S・AR・TVD は保存済み集約値との照合（水準 C） |
| 語数差調整が『小さい』（56jh W3） | `results/rebuttal/r2c_wordcount_recomputed/` で調整前後の差は最大 0.03（words）〜0.05（stored_word_count）。原稿は数値なしの定性的記述。水準 C |
| 『サンプル数 15』（56jh W5） | 図 4（マップ）の介入標本 15 件（`configs/v3_experiments.yaml` L55 `n_causal_samples: 15`、実行ログ 12:56:59『Selected 15 emotion-stratified samples』）で正しい。0.0055 の介入は 16 件（別のコード）で、混同しないこと |

## 6. 同じ誤りを含む原稿側の候補（日本語原稿）

日本語原稿には、上の 4 件の誤りは残っていない（訂正済み）。原稿側の表現の見直し候補は `manuscript_wording_candidates.md` に別に整理した。

