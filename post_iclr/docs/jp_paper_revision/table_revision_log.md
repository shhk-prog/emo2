# 表の修正履歴：`tables/v3_confirmatory_details.tex`

記録日: 2026-11-14（日本時間 21 時台）。作業記録: `aidlc/spaces/default/intents/261114-jp-paper-revision/`（同じ Intent の Build and Test を再開）。

対象は `tables/v3_confirmatory_details.tex` とその生成スクリプト `scripts/summarize_v3_causal_utilization.py` のみ。他の表は変更していない。

## 保存したもの

| 内容 | 場所 |
|---|---|
| 修正前の表・スクリプト・原稿・review.md | `docs/jp_paper_revision/baseline_20261114/backup/` |
| 修正前後の差分 | `docs/jp_paper_revision/baseline_20261114/diffs/` |
| 作業前のリポジトリ全体の SHA-256（6,958 件） | `docs/jp_paper_revision/baseline_20261114/sha256_before.txt` |
| 作業前の git 状態 | `baseline_20261114/git_status_before.txt`、`git_head.txt` |

## 修正の一覧

| 項目 | 記録内容 |
|---|---|
| ファイル | `iclr2027/ICLR_2027/tables/v3_confirmatory_details.tex`（生成物）、`scripts/summarize_v3_causal_utilization.py`（生成元） |
| 修正日時 | 2026-11-14 21 JST |
| 対応 Reviewer | Vt8r Q4（review.md 修正17・修正18）。H2 の記号は F-3（Vt8r W1 に隣接する記号の整理） |

### 1. キャプション末尾（表ラベル `tab:v3_confirmatory_details`）

- 修正前: 「H1のdirectionはQwen Discovery終了後、replication-family outcomesを評価する前にfreezeした。」
- 修正後（赤字）: 「H1の符号付き方向基準は、Qwen Discoveryで観測された方向に合わせて、他のファミリーの再現結果を算出した後に導入した事後的な基準であり、事前に固定したものではない。」
- 理由: 著者回答（Vt8r Q4）は、符号付き基準が再現結果の算出後に導入されたと認めている。`docs/decision_log.md` と commit `cfc091a`（2026-09-25 14:43 JST）も同じ記録を持つ。旧記述はこの回答と矛盾していた。
- 表示方法: `\caption[V3 cross-family replication details]{... {\color{red}...}}`。赤字は本題にだけ置き、目次・図表一覧に使う短い題には赤字を入れない。**LaTeX 未導入のため、この書き方が実際に機能するかは未検証**（PDF 確認待ち）。

### 2. Note の H1 記述

- 修正前: 「H1では、Qwen Discoveryで観測されたspatial dissociationのdirectionを、Llama、Gemma、OLMoのoutcomeを評価する前にfreezeし、…評価した。H1のdirectional dissociationはValenceにおいてLlama 3.2およびOLMo 2で再現された（PASS）が、Arousalでは再現されず、3 families全体での一貫した解離は支持されなかった。」
- 修正後（赤字）: 符号付き基準は他ファミリーの結果の算出後に導入した。事前に固定された基準ではなく、結果は確認的証拠ではなく探索的な観察として扱う。この基準では Valence で Llama 3.2・OLMo 2 が基準を満たし、Arousal では満たさず、Gemma 3 は両軸とも満たさない。元の符号なし基準では 3 系列とも満たさない。Qwen の空間的乖離が他のファミリーで再現されたとは言えない。
- 理由: 同上。「再現された」という断定の撤回。
- 根拠の状態: 「元の符号なし基準で 3 系列とも不合格」は review.md（著者回答 Vt8r Q4）と日本語原稿の本文（9752 行付近）にある記述で、**一次データとの照合は未実施**（U-2）。Gemma 3 の記述は表の値（全て FAIL）で確認済み。
- 取り下げた記述: 修正前の「再現された」という断定。「Valence での LlamaとOLMo の合格は因果ピークが第 0 層にあることによる」という review.md の記述は、表で確認できないため Note には入れていない。

### 3. H2 行のラベル（Llama・Gemma・OLMo の各 2 行、計 6 行）

- 修正前: `H2: Sufficiency ($\beta_1$)`
- 修正後（赤字）: `H2: Sufficiency ({\color{red}$\gamma$})`、および Note に「H2の記号γは、本文Criterion 1の介入傾きである」を追加。
- 理由: 本文の定義（F-3）に合わせる。下の「F-3」を参照。数値・判定は変更していない。

## 数値・判定の不変性

1. 修正前のスクリプトを `results/derived/paper_summary/tables/table_v3_4_confirmatory.csv`（36 行）に適用すると、現行の表と**バイト単位で一致**した（生成の再現性を確認）。
2. 修正後のスクリプトで再生成した表と、修正前の表を、ラベルと空白を除いて比較すると、本体 39 行（`\multirow`・`&` 行・`\midrule`）が**完全に一致**した。差分は、キャプション、Note、H2 のラベル、先頭のコメント行だけである。
3. 波括弧の対応: 0。
4. 再生成は `--only confirmatory_details` で、この表だけを書き出した。`v3_gate_decision.tex`、`v3_causal_utilization_summary.tex/.md` など他のファイルは書き換えていない。

## 生成スクリプトでの履歴の保持

- `generate_confirmatory_details_table` の冒頭に、修正日時・Reviewer・修正前の文言をコメントで埋め込んだ。
- 生成される `.tex` の先頭にも、修正前の文言を `%` コメントとして出力する。再生成しても履歴は残る。
- 赤字の文言は生成関数の文字列に直接入っている。再生成で旧記述が復活することはない。
- `main()` に `--only confirmatory_details` を追加した（他の表を書き換えずにこの表だけを再生成するため）。

## F-3：γ・S・β₁の照合結果

| 確認項目 | 本文（Appendix の定義） | 生成元のコード | 結果 |
|---|---|---|---|
| γ の定義 | 各ペアについて、doseα と Self-Report shift の線形回帰の傾き。式は Σ(α−ᾱ)(ΔY−ΔȲ)/Σ(α−ᾱ)²。Valence・Arousal でそれぞれ sample-level の傾きをブートストラップし、平均と 95% CI を出す | `interventions.estimate_interventional_slope`: 傾き = Cov(d, y)/Var(d)。最小二乗の式で、本文と一致 | 式は一致 |
| 従属変数 | ΔY = patched − clean（符号付き） | `shift = patched − clean`（符号付き）。Gate は `run_rq1_state_induction.py` 557 行、再現解析は `run_confirmatory_replication.py` 703 行 | 一致 |
| 平均の取り方 | sample-level の傾きの平均と bootstrap CI | Gate: sample-level の傾きを `compute_bootstrap_ci`（B=1000、seed 42）。再現解析: dose ごとの平均 shift の傾きを bootstrap（B=1000、seed 42/43）。OLS は y について線形で、全サンプルが同じ α を持つため、傾きの平均と平均の傾きは一致する | 推定対象は一致（CI の乱数は異なる） |
| 判定基準 | CI の下限 > 0.1 | `slope_ci_lower > min_sufficiency_slope`（設定値 0.1） | 一致 |
| 正規化 | **本文の定義に記述なし** | `hidden_std` で正規化した dose を注入（`estimate_interventional_slope` の docstring は「one-SD normalized intervention dose」） | **本文に正規化の記述がない**。γ の単位は「1 SD 相当の注入あたりの shift」 |
| 方向の推定 | Gate（RQ1）と再現解析（H2）で本文の記述が異なる | Gate は Qwen の RQ1 の方向、再現解析は各 fold の Ridge(α=10) による方向 | **同じ γ でも、方向の推定法が Gate と再現解析で異なる**（比較時の限定事項） |
| β₁ の定義 | **原稿内に定義なし。** 本文の β は偏関連 β(l,t) | β₁ はスクリプトの表記のみ | β₁ は定義のない記号。γ に置き換えた（上記 3.） |
| S の定義 | S = E_aff − max(Ē_rand, Ē_⊥)（α=1） | 表 `v3_gate_decision.tex` の Specificity 列の CI 下限 | S は傾きではない。**Specificity 列の見出し「β₁」は誤り** |

結論:

- γ（本文）と、再現解析 H2 の「β₁」は、同じ推定関数による同じ量である。**値の一致だけでなく、式・従属変数・判定基準が一致することを、コードで確認した。**
- Gate の Sufficiency 列も γ である。Specificity 列は S であり、傾きの β₁ とは別の量である。
- 未解決: ① 本文に正規化（hidden_std）の記述がない。② Gate と再現解析で方向の推定法が異なる。

### 追加の変更案 B（未承認・未実施）

`tables/v3_causal_utilization_summary.tex`・`.md` は、旧い表の文言（「評価する前にfreezeした」、見出しの β₁）を含む。`--only` では書き換えていない。再生成するか、この表の変更を反映するかは、承認後に行う。

## 2026-11-14 22 時台の追記（人の承認に基づく）

### G. `tables/v3_gate_decision.tex`（F-3 の承認を受けた訂正）

| 項目 | 記録内容 |
|---|---|
| ファイル | `iclr2027/ICLR_2027/tables/v3_gate_decision.tex`（生成物）、`scripts/summarize_v3_causal_utilization.py`（`generate_gate_table`） |
| 修正位置 | 表ラベル `tab:v3_gate_decision`、列見出し 2 か所、Note 末尾 |
| 修正前 | 見出し `Sufficiency ($\beta_1$)`、`Specificity ($\beta_1$)`。Note に記号の対応の記述なし |
| 修正後（赤字） | `Sufficiency ($\gamma$)`、`Specificity ($S$)`。Note 末尾に「Sufficiency列のγは本文Criterion 1の介入傾き、Specificity列のSは本文Criterion 2の特異性スコアであり、いずれも列の値は信頼区間の下限である」を追加 |
| 修正理由 | Specificity は S であり、傾き（β₁）ではない。Sufficiency は本文の γ と同じ量。本文の β は偏関連 β(l,t) で別の量 |
| 対応 Reviewer | F-3（Vt8r W1・Q2 に隣接する記号の訂正）。review.md の修正番号には直接の対応なし |
| 修正日時 | 2026-11-14 22 JST |
| 検証結果 | 数値・判定の不変: 修正前のスクリプトが現行の表をバイト単位で再現し、修正後の表とは、Valence・Arousal の本体の行が（空白を除いて）完全に一致。波括弧の対応 0。PDF 確認は未実施 |
| 修正前の保存 | `baseline_20261114/backup/v3_gate_decision.tex.before_regen`（SHA-256 が作業前のハッシュと一致することを確認）、差分は `baseline_20261114/diffs/v3_gate_decision.tex.diff` |

再生成は `--only gate_decision` で、この表だけを書き出した。

### H. Methods への明記（F-3 の追記）

原稿の付録「RQ1：十分性と用量反応」の末尾（γ の定義の直後）に、赤字で次を追記した（修正日時 2026-11-14 22:00、修正前: 新規挿入）。

- 注入は h' = h + α·σ_h·d̂。σ_h は訓練データの隠れ状態を方向 d̂ へ射影した値の標準偏差。γ は 1 標準偏差に相当する注入あたりの shift の変化。
- γ の推定式・従属変数（符号付き shift）・判定基準は Gate と H2 で同一。
- 方向の推定法は異なる。Gate は Ridge(正則化1.0)で隠れ表現を目的変数とする encoding 方向、H2 は Reader の評定を目的変数とする Ridge(正則化10)の decoding 方向。両者の γ の大きさを直接比較してはならない。
- 根拠: `interventions.py`（`apply_direction_intervention`、`extract_conditional_directions`）、`run_rq1_state_induction.py`（`h_std_v`、`extract_conditional_directions`）、`run_confirmatory_replication.py`（`Ridge(alpha=10.0)`）。

### I. U-4：強い主張の訂正（`iclr2027_conference_JP.tex`）

すべて赤字、修正日時 2026-11-14 22:00、修正前の文をコメントで保存。数値を含まない。Reviewer は 56jh W3、Vt8r W1、ncUV Q1（review.md 修正08・12・20・23）。

| 箇所 | 修正前 | 修正後 |
|---|---|---|
| 結論（§6 冒頭） | 「…は強い行動的連動を示し、」 | 「…は、課題非特異的な成分を大きく含む記述的な行動的共変動を示し、」 |
| §5 考察の冒頭 | 「行動的に強く連動し、…」 | 「変化は正に共変し、…ただし、この行動的共変動は課題非特異的な成分を大きく含み、共有された情動特異的処理の直接的な証拠ではない」 |
| §4.1 のまとめ文 | 「強い出力レベルの共変だけでは、…」 | 「出力レベルの共変だけでは、…」 |
| 付録 Behavioral の考察 | 「この強いReader--Self couplingを、…」 | 「このReader--Self couplingを、…」 |
| 付録 Behavioral から V1 への接続 | 「…が強く共変動することが示された。」 | 「…の変化が、課題非特異的な成分を含む記述的な意味で共変動することが示された。」 |
| 付録 V1 の考察 | 「ReaderとSelfは非常に強くcoupleしているにもかかわらず、」 | 「…の水準ではReaderとSelfの変化は正に共変している（ただし課題非特異的な成分を大きく含む）にもかかわらず、」 |

§4.1 の冒頭（相関の範囲の導入部）は、確認の結果、すでに修正済み（「主要なモデル条件において観測された」、見出しの訂正）で、追加の変更はしていない。事実の記述である「変化連動（change coupling）は全 Primary 条件で正であった」「r = 0.56–0.93」は、強さの主張を含まないため残した。

## ruff の記録

| 時点 | E501 | その他 | 合計 |
|---|---|---|---|
| 修正前 | 49 | 9（F541 7、N806 1、I001 1） | 58 |
| 途中（コメントを分割する前） | 69 件のうち大半が E501 | 同じ | 69 |
| 現在 | 51 | 9（同じ） | 60 |

増えた E501 は、赤字の文言を直接書いた表の文字列（キャプション・見出し・Note）に由来する。コメントの長い行は、`_tex_comment` で句読点ごとに分割し、連結すると元の文言に戻ることを確認した。表の文字列は、生成される LaTeX の 1 行を保つため分割していない。既存の違反の整理は、指示にないため行っていない。

## 他の Intent の変更の記録（変更・復元はしていない）

作業前のハッシュとの比較（`baseline_20261114/changed_files_after_U4.txt`）で、`261113-rebuttal-g2-g5` に次の変更が見つかった。原因は断定できない。この作業では、どれも編集していない。

- 監査ログ `audit/h200-01-db6e9e0ddfa4.md`（更新）
- `construction/u0-common-foundation/code-generation/code-generation-questions.md`（新規）
- エンジンの状態ファイル（`.aidlc-engine/` 配下。active-directive、hooks-health、human-turn など）と `source-review/` の tsv（新規）

ほかに、`aidlc/.aidlc-sessions/` のメッセージ・利用履歴の更新と、`.ruff_cache`（私の ruff 実行による）の更新がある。意図した変更は、原稿・表 2 件・生成スクリプト・この記録・この Intent の状態と監査ログである。

## 検証結果

| 項目 | 状態 |
|---|---|
| 静的検証 T1〜T9 | 合格（赤字ブロック 70 件） |
| 数値・判定の不変性 | 確認済み（上記） |
| ruff（`scripts/summarize_v3_causal_utilization.py`） | 修正前 58 件、修正後 69 件。増えた 11 件は、コメントの長い行（E501）。既存の違反は未整理 |
| LaTeX のコンパイル・PDF 確認 | **未実施**（LaTeX 未導入）。キャプションの `[短い題]` と赤字が正しく表示されるかは未検証 |

## 案B：`v3_causal_utilization_summary.md` と `.tex`（条件付き承認、2026-11-14 22 時台）

### `v3_causal_utilization_summary.md`（修正した）

| 項目 | 記録内容 |
|---|---|
| ファイル | `iclr2027/ICLR_2027/tables/v3_causal_utilization_summary.md`（生成物）、生成元 `generate_markdown_summary` |
| 修正位置 | 「3. Confirmatory Replication Matrix」の表の見出し（H2 の列） |
| 修正前 | `H2 (Sufficiency $\beta_1 > 0.10$)` |
| 修正後 | `H2 (Sufficiency $\gamma > 0.10$)`。直前に HTML コメントで修正前の見出しを保存 |
| 修正理由 | F-3。`v3_confirmatory_details.tex` の H2 の記号を γ に訂正したことに合わせる |
| 修正日時 | 2026-11-14 22 JST |
| 検証結果 | 修正前のスクリプトが現行の `.md` をバイト単位で再現。修正後は、見出しとコメント以外が同一。差分は `baseline_20261114/diffs/v3_causal_utilization_summary.md.diff`、修正前は `backup/v3_causal_utilization_summary.md.before` |

再生成は `--only summary_md` で、`.md` だけを書き出した。

### `v3_causal_utilization_summary.tex`（変更していない。判断が必要）

- この `.tex` は、現行の生成スクリプトでは再現できない。修正前のスクリプトで生成し直すと、キャプションと Note が英語から日本語に変わるなど、旧記述の訂正を超える差分（8 か所以上）が出る。
- 原稿は `% \input{tables/v3_causal_utilization_summary.tex}`（コメントアウト）で、この `.tex` を読み込んでいない。
- 旧記述は、確認用 `.tex` の中に、Gate 表の見出しの β₁、H2 の行の β₁、確認用の表の Note の「評価する前に freeze」の英語版として残る。
- 案B の条件（変更は旧記述の訂正に限定）のもとでは、全体を再生成できない。選択肢は次の 3 つ。
  1. そのまま残す（原稿が使っておらず、影響なし。ただし旧記述が残る）。
  2. 全体を再生成する（旧記述は解消するが、英語キャプションが日本語に変わる。承認が必要）。
  3. この `.tex` を、原稿で使っていない旧版として退避または削除する（人の判断）。

### `v3_causal_utilization_summary.tex` の扱いの決定（人の決定 2026-11-14、案B の選択肢 1）

「そのまま残す」を採用した。変更していない。次の状態を記録する。

- **旧版**: 現行の生成スクリプトでは再現できない。英語のキャプションと Note を持つ。
- **現在の論文では非参照**: 原稿は `% \input{tables/v3_causal_utilization_summary.tex}`（コメントアウト）。
- **最新の修正と未同期**: Gate 表の見出し（β₁）、H2 の行ラベル（β₁）、確認用の表の Note・キャプション（「評価する前に freeze した」）に、旧記述が残る。
- この `.tex` を論文に使う場合は、使う前に再生成（または訂正）が必要。

## 原稿本文の追加訂正（2026-11-14 22:30、人の承認 6b4da6e0 に基づく）

| 箇所 | 修正前 | 修正後（赤字） | 根拠 |
|---|---|---|---|
| §結果（Gate 後の相対効果の小節） | 比の中央値で 0.039--0.329 | 0.039--0.328 | `r4 e3_relative_to_natural.csv`（split=all）の `median_pairwise_ratio` は 0.03948〜0.32822。review.md は 0.329 で一致しない。生ログからの再計算は未実施 |
| §4.1 のまとめ、付録 Behavioral（項目 (v)） | 対応を入れ替えても相関はほとんど変化しなかった | 入れ替え後の相関 0.60--0.94、対応ありより低いのは 16 条件中 4 条件（最大差 0.03）、一様には消失しなかった | `r2_long.csv`（`shuffle_null_mean`、`matched_minus_shuffle_null_mean`） |
| §4.2 のまとめ、付録 E4 の事後解析 | Self→Self の効果は 10⁻³ 程度／約 10⁻³ | 絶対値の中央値 5.4×10⁻⁴、16 条件の範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる（Qwen Base は 10⁻⁴ 以下） | `r6 table22_e4_primary.csv` の `self_to_self` |

- 中央値は、初稿で 5.5×10⁻⁴ と誤った（9 番目の値を中央値と取り違えた）。16 条件の中央値は 5.37×10⁻⁴ で、5.4×10⁻⁴ に訂正した。
- 修正前の文は、各ブロックのコメントに保存した（「旧文」の行）。静的検証 T1〜T9 は合格。
- 0.0055（RQ3 Discovery の全層注入の最大効果）の介入位置・方向・ペア数は、未確認のまま残す。値は `c_joint_profile` の最大値として一致したが、条件の記録は保存ファイルにない。

## 表14・19相当の修正（人の条件付き承認 3b085b1a、2026-11-15 00:15）

### 方針と、生成スクリプトでは再生成できなかった理由

- 原稿が読み込む `behavioral_aipsy_summary.tex` と `v1_internal_sharing_summary.tex` は、現行の生成スクリプト（`summarize_behavioral_aipsy.py`、`summarize_v1_internal_sharing.py`）の出力と一致しない（キャプションと Note が英語の旧版。差分は 363 行・1031 行）。再生成すると旧記述の訂正を超える変更（英語から日本語への置換など）が出るため、**この 2 つの表は再生成せず、該当箇所だけを直接修正した**。
- 追加する数値は、保存済みの解析結果を書式化するだけの新しい生成スクリプト `scripts/rebuttal/r8_appendix_supplement_tables.py` で補足表に分離し、既存の表の数値は変更しなかった。
- 現行の生成スクリプトにも、同じ訂正を日本語で反映した（再生成しても訂正が失われないように）。生成スクリプトの出力は、訂正の箇所だけが修正前と異なることを確認した（Note 1 行、E2 のキャプション・Note）。ただし、この出力を `tables/` に書き込んではいない（原稿が使う英語版と異なるため）。

### 表14相当 `tables/behavioral_aipsy_summary.tex`（Note）

| 項目 | 記録内容 |
|---|---|
| 修正位置 | RQ4 の Reader–Self 結合の表の Note（最初の 2 文） |
| 修正前 | 「Strong positive Reader–Self change coupling was observed … This indicates that changes … consistently covary at the output level under controlled stimulus manipulations.」 |
| 修正後（赤字） | 正の結合が観測されたが、感情カテゴリー・感情×ドメインを統制しても正のまま残り、Writer 統制後に −0.153〜0.432 に大きく低下する。課題非特異的な成分を大きく含み、記述的な共変動として読む |
| 対応 | Reviewer 56jh W3、review.md 修正08 |
| 補足表 | `tables/behavioral_aipsy_coupling_controls.tex`（新規、`tab:behavioral_aipsy_coupling_controls`）。8 モデル × V/A の Δ 相関と、感情・感情×ドメイン・Writer 統制後の偏相関と 95%CI。出典 `r2_long.csv` |
| 数値の変更 | 既存の表の数値は変更なし。補足表の数値は保存結果の書式化のみ |

### 表19相当 `tab:v1_shared_geometry`（`tables/v1_internal_sharing_summary.tex` のキャプションと Note）

| 項目 | 記録内容 |
|---|---|
| 修正位置 | E2 の表のキャプション末尾、Note 末尾 |
| 修正前 | キャプションに追記なし。Note 末尾: 「Performance generally improved after Procrustes alignment, consistent with the two tasks having representational geometries that are partially alignable through a linear transformation.」 |
| 修正後（赤字） | 層は整列改善量が最大の層を事後選択したものと開示。改善は記述的で、層の選択とタスクごとのオフセット・スケールに依存し、共有された座標系や機構を示さない |
| 対応 | Reviewer 56jh W4、Vt8r W2・Q3、review.md 修正10 |
| 補足表 | `tables/v1_e2_standardized_supplement.tex`（新規、`tab:v1_e2_standardized_supplement`）。8 モデル × V/A について、Table 19 の層と Reader のデコード最良層での直接 R² とタスク別標準化後の R²。出典 `e2_decomposition.csv` |
| 数値の変更 | 既存の表の数値は変更なし |

### 共通

- 修正前のファイルは `baseline_20261114/backup/`（`*.before`）、差分は `baseline_20261114/diffs/`。
- 同内容の旧版が `tables/` に複数ある（`behavioral_aipsy_rq4_coupling.tex`、`v1_shared_geometry.tex` など）。原稿は読み込まないため変更していない。
- キャプションの赤字が目次・図表一覧に与える影響は、PDF 未確認（LaTeX 未導入）。
- ruff: 新しい生成スクリプトの E501 が 9 件（TeX の長い文字列）。`ruff format` は適用済み。
- 生ログからの再計算は未実施。補足表の数値は保存済みの解析結果の書式化である。

## 最終のハッシュ比較（2026-11-15）の記録

`baseline_20261114/changed_files_final_2026-11-15.txt` に、作業前のハッシュ（6,958 件）との差を保存した。

- **この作業の意図した変更**: 原稿 `iclr2027_conference_JP.tex`、表 `v3_confirmatory_details.tex`・`v3_gate_decision.tex`・`v3_causal_utilization_summary.md`・`behavioral_aipsy_summary.tex`・`v1_internal_sharing_summary.tex`、新規の表 2 件（`behavioral_aipsy_coupling_controls.tex`・`v1_e2_standardized_supplement.tex`）、新規の図 4 件（`figures/`）、生成スクリプト 3 件の修正と新規 1 件（`r8_appendix_supplement_tables.py`）、`docs/jp_paper_revision/` の記録、この Intent の `aidlc-state.md`。
- **この作業が編集していないのに変わっていたもの（原因は未確認。変更・復元はしていない）**:
  - `pyproject.toml`（`pytest-cov>=5.0.0` が dev の依存に追加）と `uv.lock`（52 行追加・1,514 行削除）。更新時刻は 2026-11-14 21:41。作業開始時の git 状態には現れていなかった。
  - `261113-rebuttal-g2-g5` の `code-generation-plan.md`（更新）、`code-generation-questions.md`（新規）、エンジンの状態ファイル。
  - `aidlc/.aidlc-sessions/` のメッセージ・pid、`.ruff_cache`（私の ruff 実行による。最終比較では `.ruff_cache` を除外したため、作業前の一覧との差に「削除」363 件が出るが、実体は `.ruff_cache` の入れ替えと `aidlc/.aidlc-sessions` の一時ファイル）。
- 並行する別の作業によるものと思われるが、確認はできていない。

## PDF 表示の修正による表の変更（2026-11-15 02:15、`v3_gate_decision.tex`・`v3_confirmatory_details.tex`、表 36・37）

- 理由: PDF 検証（`pdf_check/report.md`）で、表 36（Gate 判定）が本文幅を約 38 pt、表 37（H1–H4 詳細）が約 59 pt 超え、右余白にはみ出した。
- 変更: 生成スクリプト `scripts/summarize_v3_causal_utilization.py` を修正し、`tabular` を `\resizebox{\linewidth}{!}{...}` で囲んだ。`--only gate_decision` と `--only confirmatory_details` で再生成した。表のファイル内に `% [LAYOUT-FIX 2026-11-15 02:15 …]` と `% 修正前: tabular を \resizebox なしで直接配置` のコメントを残した。
- 不変: 数値・判定・文言・ラベル・赤字（見出しの記号、キャプション、Note、H2 行ラベル）は変更していない。再生成の前後の差分は、コメント 3 行・`\resizebox` の開始行・`\end{tabular}}` の 8 行のみ（`baseline_20261115/backup_pdffix/` に修正前のファイルを保存）。
- 確認: 再コンパイルで両表とも本文の余白内に収まった（表 36 は 115 ページ、表 37 は 116 ページ）。
- 表 2（`tabularx`、本文）の赤字セルは、`\footnotesize` と `\newline` による改行指定に変更した（旧文は原稿のコメントに保存）。表のファイルではなく原稿内の表。

## 本文の表のレイアウト修正（2026-11-15 02:21、PDF 表示の修正）

数値・文言・ラベルは不変。修正前のコードは、原稿の `[LAYOUT-FIX]` ブロックに保存した（`baseline_20261115/backup_pdffix2/` にも修正前の原稿）。
- Table 1（`tab:main-stage-overview`）: 第 1 列 1.25 cm→1.45 cm（『Behavioral』が 3.7 pt はみ出していたため）。
- `tab:dataset_usage`: 第 1 列 1.3 cm→1.5 cm（2.3 pt）。
- Table 6（`tab:primary_models`）: `\tabcolsep` 3.5 pt、第 1 列 1.8 cm→2.0 cm、モデル ID の『/』の後に `\allowbreak`（31.9・26.5・2.2 pt）。

## 補足表 2 本のキャプションの赤字化（2026-11-15 02:55、`behavioral_aipsy_coupling_controls.tex`・`v1_e2_standardized_supplement.tex`）

- 理由: PDF 検証で、キャプションが黒で表示された（表の環境が赤字ブロックの外で組版されるため）。
- 変更: 生成スクリプト `scripts/rebuttal/r8_appendix_supplement_tables.py` を修正し、`\caption{…}` の本文を `\textcolor{red}{…}` で囲んで再生成した。文言・ラベル・番号・数値は不変。表のファイルに `% 再修正日時` と `% 修正前: キャプション本文に赤字の指定なし` のコメントを残した（再生成の前後の差分は各 4 行）。修正前のファイルは `baseline_20261115/backup_pdffix3/`。
- 確認: PDF で Table 15（p.50）・Table 25（p.70）のキャプションが赤であることを確認した。

## 最新の保存先（2026-11-15 03:20）

表の修正後の PDF とログは `pdf_check/after_fix3/`。上の各節の『PDF 表示は未確認』『PDF の表示確認』は当時の記述で、2026-11-15 に PDF 組版の検証を完了した。生ログからの一次再計算は未了。
