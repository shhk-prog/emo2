# 査読者3名への改訂版反映報告（Final Revision Responses）

基準原稿：[overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex](file:///mnt/nas/home/hiromi/src/emo2/iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex)  
査読・回答記録：[ICLR_2027/review2.md](file:///mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/review2.md)

---

# 1. Reviewer 56jh への回答

## 1-A. 日本語版（原稿の反映箇所・行番号つき）

Reviewer 56jh 先生の建設的なご指摘に改めて感謝申し上げます。前回の回答でお約束した追加解析・図表の追加・主張の限定を改訂版原稿（赤字・緑字箇所）に以下の通り反映いたしました。

### **W1. 図の追加と配置（Lack of figures）**
- **反映箇所**：
  - **本文 §3.1 図1（`fig:reader_self_scatter`、462〜473行）**：8モデルにわたるAIPsy-Affect 192対照ペアのReader–Self変化量（$\Delta R$ vs. $\Delta S$）の散布図（Valence）を本文に新設しました（Arousalの散布図は付録E 図 `fig:reader_self_scatter_arousal`、3599〜3614行に配置）。
  - **本文 §3.2 図2（`fig:v1_layer_profiles`、504〜518行）**：4モデルファミリー（Base/Instruct）の層別デコード可能性プロファイル（$R^2$）とE3の層別因果シフト（$\times 10^{-3}$）を上下2段にまとめた図を本文に新設しました（Arousalを含む全8モデル・全パネルは付録I 図 `fig:v1_layer_profiles_full` / `fig:v1_layer_profiles_full_b`、5804〜5824行に配置）。
  - **本文 §2.4（253〜264行）および付録C 図（`fig:overall_framework_main`、1232〜1328行）**：4段階の実験フレームワーク全体図（2行×2列に再設計）を整備しました。10ページの本文上限を厳守するため、図本体は付録C先頭に置き、本文§2.4に4段階の移行関係の要約と図への参照を明記しました。
  - **本文 §3.4（719行）および付録P 図（`fig:v3_spatiotemporal_map` / `fig:v3_spatiotemporal_map_full`、8796〜8818行）**：V3の生成段階×層の因果変位マップ（層別最大値の要約図および全層×全生成段階のヒートマップ）を新設し、本文§3.4にピーク層・相対深度（Valence：L20・0.741・`pre_V`、Arousal：L21・0.778・`pre_A`）とGate層（L14・0.519）の関係を明記しました。

### **W2. 出力確率推定・採点手続きの妥当性（Validity of the scoring procedure）**
- **反映箇所**：
  - **本文 §2.4（233〜242行）および付録C（`app:sequence_likelihood`、2316〜2350行）**：候補トークン平均対数尤度に対する単位温度Softmaxが、等候補長 $m$ の下で系列対数尤度総和に対する温度 $T=m$ のSoftmaxと等価であること、およびこの正規化が候補分布を大きく平坦化すること（Qwen Baseの729状態空間で平均エントロピー $6.590$ nat、一様分布 $6.592$ nat）を明記しました。
  - **本文 §3.1（441行）および付録E（`sec:behavioral-results`、3854〜3878行）**：Qwen Baseにおける主解析（0.809 / 0.866）、系列対数尤度総和（0.880 / 0.911）、最頻値（0.441 / 0.442）の比較と、検証を終えた8モデル中4モデルでの代替採点感度分析の結果および未検証範囲の限界を追記しました。
  - **本文 §3.4（637行）および付録Q（`sec:v3-gate-quantitative`、10320〜10332行）**：介入効果の絶対値だけでなく自然なClinical–Neutral変位に対する相対比（V1では比の中央値 0.039–0.328、V3 GateのSufficiency点推定では自然変位の 1.8%［Valence］および 0.2%［Arousal］）を追記しました。さらに、V3 Gateについて96通りの閾値設定および12通りの代替採点方式すべてで `NO_GO` となることを確認した事後感度分析を追記しました。

### **W3. 行動的連動と感情カテゴリー・課題非特異的成分の交絡（Confounding with emotion category）**
- **反映箇所**：
  - **要旨（93行）、本文 §3 表1（356行）、§3.1 見出しおよび本文（403〜425行）、考察 §4（784行）、結論 §6（852行）**：Reader–Selfの結合を「共有された情動特異的処理の証拠」ではなく、「課題非特異的な応答成分を大きく含む記述的な行動的共変動（descriptive behavioral covariation）」として位置づけ直しました。
  - **本文 §3.1（425行）および付録E（3887行）**：事後統制解析として、(i) 感情カテゴリー統制偏相関（0.543–0.927）、(ii) 感情カテゴリー×ドメイン48セル統制偏相関（0.483–0.940）、(iii) Writer変化量統制偏相関（$-0.153$〜$0.432$ に低下、16条件中2条件で95%CIが0を含む）、(iv) Neutral刺激単独での高相関、(v) Clinical–Neutralペア入れ替え対照（入れ替え後の相関は 0.60–0.94 で、対応ありより低下したのは16条件中4条件にとどまり、差は $-0.17$〜$+0.03$）、(vi) 語数差調整の結果をすべて明記しました。

### **W4. 表現の不整合とタスク間因果転移（Representational misalignment and cross-task causal transfer）**
- **反映箇所**：
  - **本文 §3 表1（361〜372行）、§3.2（490行、539〜551行）、考察 §4（784〜788行）**：表1のV1の知見を「部分的」から「判定不能（Inconclusive）」へ修正し、「中間的な構造を支持する」という結論を撤回しました。また、直接交差デコードの大きな負の $R^2$（Qwen Base Valenceで $-52.9$）がタスク別標準化後に約 $-4.7$ へ改善すること、およびTable 19の層選択が整列改善量に基づく事後選択であることを明記しました。
  - **本文 §3.2（539行）および付録H E4（5492行）**：(1) E4で注入するReader差分とSelf差分のコサイン類似度（対応刺激 0.571–0.957、ランダム 0.069–0.143）、(2) 同一タスク内のSelf→Self陽性対照の効果が極めて小さいこと（中央値 $5.4\times 10^{-4}$、範囲 $6\times 10^{-5}$〜$2.7\times 10^{-3}$）、(3) Mahalanobis距離によるoff-manifold簡易診断（実在Self状態の95パーセンタイル超がQwen Baseで34%、Gemma Instructで67%、ランダム対照で69–92%）、および(4) Discovery分割で整列を学習した上での絶対状態置換と陽性対照による検証は未実施であり今後の課題であることを明記しました。

### **W5. State Induction Gateの介入部位と方向推定法（Gate intervention site and direction estimation）**
- **反映箇所**：
  - **本文 §3.4（627〜648行）および付録Q（10321行）**：Gateの介入部位（L14、相対深度0.519、`prompt_end`）がコード上の既定値であり外部で事前登録されたものではないこと、またRQ1（符号化方向）とRQ2（復号方向）の方向推定法が異なることを明記しました。その上で、Gateの `NO_GO` の結論を「指定した部位・RQ1の符号化方向・介入手順・判定基準の下での不成立」に厳密に限定しました。
  - **本文 §3.4（648〜673行）、限界 §5（833行）、付録P（`app:v3-rq3`）**：Discoveryデータ（96ペア中16件のin-sample注入）での `prompt_end` 最大効果（0.0055、L3）および再実行間の層局在化の再現性検証（H100 NVLで0.0053［L3］、H100で0.0055［L6］）、ならびに `pre_V`/`pre_A`（相対深度0.74–0.78、$n=15$、ランダム対照なし）の探索的限界を明記しました。

### **W6. 付録Qの定量結果の欠落とteacher forcingの限界（Missing Appendix Q and teacher forcing）**
- **反映箇所**：
  - **付録Q（`sec:v3-gate-quantitative`、10273〜10332行）および表 `tab:v3_gate_decision`**：欠落していたV3 Gateの定量結果表および全指標の点推定値・95%信頼区間・閾値・合否判定（Sufficiency：Valence $0.00129\,[0.00043, 0.00212]$ / Arousal $0.00017\,[-0.00005, 0.00039]$、Specificity：$-0.00147\,[-0.00248, -0.00044]$ / $-0.00011\,[-0.00042, 0.00022]$、Endogenous Attenuation Ratio：$-0.0075\,[-0.0366, 0.0216]$ / $0.0082\,[0.0013, 0.0162]$、Topic TVD：$0.0036\,[0.0031, 0.0043]$ / $0.0039\,[0.0033, 0.0045]$）を完全に復元し、表見出しの記号（$\gamma, S$）も本文と整合させました。また、追加の探索的本番評価（G2：陽性対照、G3：新部位選択でのゲート再評価、G4：自由生成との対応、10348〜10366行）も付録Qに開示しました。
  - **本文 §3.4（728行）および限界 §5（801〜810行）**：生成段階解析が固定標準応答 $(5, 5)$ のteacher-forced軌跡に依存すること（`pre_V` までは共通接頭辞だが `pre_A` 以降は固定先行トークンに依存すること）、および `stage-position invariance` はトークン位置の一致を確認したものにすぎず自由生成での因果構造を保証しないことを明記しました。

### **W7. 実用的心理ガードレールへの適用（Application to practical guardrails）**
- **反映箇所**：
  - **要旨（104行）、考察 §4（788行）、限界 §5（810行）、結論 §6（852行）、付録A（959行）、付録S（10798行）**：本研究が選択的介入のための「機構的基盤を与える（provides a mechanistic basis）」という主張をすべて撤回し、本研究は選択的制御や心理的ガードレールを実証・確立したものではなく、行動的共変動・デコード可能性・因果的利用を別個に評価するための枠組みを提示し将来の検討を動機づけるものであることを明記しました。

---

## 1-B. 英語版（OpenReview 投稿用テンプレート：Reviewer 56jh 宛）

```markdown
Dear Reviewer 56jh,

We sincerely thank you again for your constructive feedback. We have uploaded the revised manuscript, in which all revisions corresponding to our rebuttal promises are highlighted. Below is a point-by-point summary of where and how your comments have been incorporated into the revised paper:

- **W1 (Addition of figures):**
  - **Main Text, Section 3.1, Figure 1 (`fig:reader_self_scatter`)**: Added the scatter plots of stimulus-wise Reader vs. Self changes ($\Delta R$ vs. $\Delta S$) across the 192 matched Clinical–Neutral pairs in AIPsy-Affect for Valence across all 8 models (with Arousal scatter plots in **Appendix E, Figure `fig:reader_self_scatter_arousal`**).
  - **Main Text, Section 3.2, Figure 2 (`fig:v1_layer_profiles`)**: Added the layer-wise held-out decodability ($R^2$) profiles and E3 layer-wise causal shift profiles ($\times 10^{-3}$) across model families and Base/Instruct variants (with full 8-model Valence and Arousal panels in **Appendix I, Figures `fig:v1_layer_profiles_full` and `fig:v1_layer_profiles_full_b`**).
  - **Main Text, Section 2.4 & Appendix C (`fig:overall_framework_main`)**: Added the redesigned four-stage experimental framework diagram in Appendix C and summarized the stage progression with an explicit pointer in Section 2.4 to stay within the 10-page main-text limit.
  - **Main Text, Section 3.4 & Appendix P (`fig:v3_spatiotemporal_map`, `fig:v3_spatiotemporal_map_full`)**: Added the V3 layer $\times$ generation-stage causal displacement summary plot and full heatmaps in Appendix P, and reported the exact peak locations (Valence: L20, depth 0.741 at `pre_V`; Arousal: L21, depth 0.778 at `pre_A`) relative to the Gate layer (L14, depth 0.519) in Section 3.4.

- **W2 (Validity of the scoring procedure, flattening, and relative effect sizes):**
  - **Main Text, Section 2.4 & Appendix C (`app:sequence_likelihood`)**: Explicitly documented the mathematical equivalence between unit-temperature softmax over token-mean log-likelihoods and temperature-$T=m$ softmax over summed sequence log-likelihoods under equal candidate length $m$ ($m \in [10, 17]$), together with the resulting entropy flattening ($6.590$ nats vs. $6.592$ nats for uniform in Qwen Base's 729-state space).
  - **Main Text, Section 3.1 & Appendix E (`sec:behavioral-results`)**: Added the alternative-scoring sensitivity analysis for Qwen Base (main analysis $0.809/0.866$, summed sequence log-likelihood $0.880/0.911$, mode $0.441/0.442$) and noted the verified 4-of-8 model scope.
  - **Main Text, Section 3.4 & Appendix Q (`sec:v3-gate-quantitative`)**: Reported intervention effect sizes relative to natural Clinical–Neutral shifts (median ratio $0.039$–$0.328$ in V1; $1.8\%$ for Valence and $0.2\%$ for Arousal in V3 Gate Sufficiency), as well as the post-hoc sensitivity checks across 96 threshold settings and 12 scoring variants (all yielding `NO_GO`).

- **W3 (Confounding with emotion category and task-nonspecific covariation):**
  - **Abstract, Section 3 (Table 1 & Section 3.1), Section 4 (Discussion), Section 6 (Conclusion), and Appendix E**: Reframed the Reader–Self behavioral finding as *descriptive behavioral covariation containing a substantial task-nonspecific component* rather than evidence of shared affect-specific processing.
  - **Section 3.1 & Appendix E**: Added all six post-hoc control analyses: (i) emotion-category partial correlations ($0.543$–$0.927$), (ii) 48 emotion $\times$ domain cell partial correlations ($0.483$–$0.940$), (iii) Writer-change-controlled partial correlations (dropping to $-0.153$ to $0.432$, with 2 of 16 CIs including zero), (iv) high correlation on Neutral stimuli alone, (v) randomly re-paired Clinical–Neutral controls (where correlations decreased relative to matched pairs in only 4 of 16 conditions, with matched-minus-shuffled differences of $-0.17$ to $+0.03$), and (vi) word-count adjustments.

- **W4 (Representational misalignment and cross-task causal transfer in E4):**
  - **Section 3 (Table 1 & Section 3.2), Section 4 (Discussion), and Appendix H (`app:v1-e4`)**: Revised the V1 cross-task causal finding in Table 1 from "Partially" to **"Inconclusive"** and withdrew the claim supporting an "intermediate mechanism."
  - **Section 3.2 & Appendix H**: Added the post-hoc standardization analysis showing that Qwen Base Valence Reader$\rightarrow$Self $R^2$ improves from $-52.9$ to $-4.7$ after task-specific standardization (and noted the post-hoc layer selection in Table 19). Added the E4 diagnostics: cosine similarity between Reader and Self difference vectors ($0.571$–$0.957$ for matched vs. $0.069$–$0.143$ for random), the weak within-task $\text{Self}\rightarrow\text{Self}$ positive control (median $5.4\times 10^{-4}$, range $6\times 10^{-5}$ to $2.7\times 10^{-3}$), the Mahalanobis off-manifold diagnostic ($34\%$ in Qwen Base, $67\%$ in Gemma Instruct, $69$–$92\%$ for random controls), and explicitly stated aligned absolute-state replacement with positive-control validation as future work.

- **W5 (V3 Gate site selection and direction estimation):**
  - **Section 3.4, Section 5 (Limitations), Appendix P (`app:v3-rq3`), and Appendix Q**: Clarified that the Gate site (L14, relative depth $0.519$, `prompt_end`) was a code default rather than an externally preregistered site, and distinguished the RQ1 encoding direction from the RQ2 decoding direction. Restricted the Gate conclusion strictly to the tested site, direction-estimation method, intervention procedure, and thresholds, and reported the post-hoc all-layer Discovery checks (`prompt_end` max $0.0055$ at L3, rerun comparisons across H100/H100 NVL, and `pre_V`/`pre_A` peaks at relative depth $0.74$–$0.78$).

- **W6 (Restoration of Appendix Q quantitative results and teacher-forcing limitations):**
  - **Appendix Q (`sec:v3-gate-quantitative`, Table `tab:v3_gate_decision`)**: Fully restored the missing quantitative table and text reporting all point estimates, 95% CIs, thresholds, and pass/fail decisions for Sufficiency, Specificity, Endogenous Attenuation Ratio, and Topic TVD, and harmonized the table header notation ($\gamma, S$) with the main text. We also documented the additional exploratory evaluations (G2 positive-control patching, G3 gate re-evaluation, and G4 free-generation comparison) in Appendix Q (`sec:v3-extra-runs`).
  - **Section 3.4 & Section 5 (Limitations)**: Explicitly stated that the generation-stage analysis is conditioned on a fixed teacher-forced canonical JSON trajectory (shared prefix only up to `pre_V`, with `pre_A` and subsequent stages conditioned on fixed preceding tokens) and that `stage-position invariance` only verifies token-index consistency rather than natural free-generation dynamics.

- **W7 (Connection to practical psychological guardrails):**
  - **Abstract, Section 4 (Discussion), Section 5 (Limitations), Section 6 (Conclusion), Appendix A, and Appendix S**: Withdrew all claims that our study "provides a mechanistic basis/foundation" for selective psychological guardrails, and clarified that our findings do not demonstrate selective intervention in natural dialogue or beyond 1–1.5B numerical rating tasks, serving instead as an evaluation framework motivating future work.
```

---

# 2. Reviewer ncUV への回答

## 2-A. 日本語版（原稿の反映箇所・行番号つき）

Reviewer ncUV 先生の丁寧なご査読と重要なご指摘に深く感謝申し上げます。論文構成、用語の操作的定義、Base–Instruct比較の動機、本研究の新規性の範囲、および「Self-Report」の用語に関して、改訂版原稿に以下の通り反映いたしました。

### **W1. 図表の追加と主要用語・仮説の操作的定義の明確化（Figures/tables and unclear terminology）**
- **反映箇所**：
  - **本文 §2.5（271〜279行、赤字および緑字）**：Methods（実験設定）の§2.5に、査読者ご指摘の主要用語および4つの競合仮説の操作的定義を明記しました（付録H `app:v1-e4` および付録L `app:v2-methods` の定義とも完全に対応させています）：
    - **Causally Interchangeable Code**：あるタスクから得た差分表現を別のタスクに注入したときに、同一タスク内の注入と同程度の出力変化が生じること。
    - **Erasure**：post-training後に、感情関連情報のデコード可能性が失われること。
    - **Uniform Relocation**：情報または因果効果のピークが、一様に深い層へ移動すること。
    - **Reader–Self Separation**：両課題の表現上の共有が減少すること。
    - **Recoverable Bottleneck**：Base由来の表現を移植することで、変化した評定分布が回復すること。
  - **本文 §3 表1（374〜388行）および §3.3（560行、587行）**：ご指摘いただいたV2の文を改訂し、「検討したInstructモデルでは、情動関連情報は引き続きデコード可能であったが、そのデコード可能性の程度はモデルと軸によって異なり、Qwen Valenceでは低下が見られた。したがって、結果は、情動関連情報がモデル系列全体で一様に失われたという解釈（Erasure）を支持しない。ただし、観察されたBase–Instruct間の差異の機構を十分に特徴づけているわけではない」と明記しました。
  - **図表の追加**：本文§3に主要結果の要約表（表1 `tab:main-key-results`）、Reader–Self変化量の散布図（図1 `fig:reader_self_scatter`）、V1の層別デコード可能性・因果シフトプロファイル（図2 `fig:v1_layer_profiles`）を配置し、全体枠組み図（付録C `fig:overall_framework_main`）やV3時空間マップ（付録P `fig:v3_spatiotemporal_map`）への明確な案内を追加しました。

### **W2. データセット・タスク形式・モデル規模の限界（Limited datasets and tasks）**
- **反映箇所**：
  - **本文 §5 限界（797〜810行）**：本研究の評価が2つのデータセット（EmoBankおよびAIPsy-Affect）、数値評定課題、および4モデルファミリーの1–1.5Bパラメータ規模のモデルに限定されており、異なる情動的状況、自然対話、他の課題形式、およびより大規模なモデルへの一般化は確立されていないことを明記しました（また、不完全なスケール拡張解析は実証結果として扱っていません）。

### **W3. Base–Instruct比較の動機と結果の位置づけ（Motivation and results of the Base–Instruct comparison）**
- **反映箇所**：
  - **本文 §1 はじめに（130〜136行）および付録L（`app:v2-methods`）**：Base–Instruct比較の出発点となった観察事実を序論に明記しました。具体的には、EmoBankにおいて一部のInstructモデルのSelf評定が完全な中立値 `(5, 5, 5)` に集中した（Qwen Instructで **41.4%**、OLMo Instructで **76.9%** であったのに対し、Baseモデルでは約 **0〜1.5%**、Llama InstructおよびGemma Instructでは **0%**）という観察から出発し、この出力変化が「情報の消失（Erasure）」によるものか、「情報は残存しつつ表現・読み出し・利用が変化した」ことによるものかを区別するためにV2の4仮説を検証したという論理構成に再編しました。
  - **本文 §3.3（560〜604行）**：結果として、一様な情報消失（Erasure、ただしQwen Valenceでは低下）や一様な深層移動（Uniform Relocation）、一様な共有低下（Reader–Self Separation）、Base表現移植による一様な回復（Recoverable Bottleneck）はいずれも支持されず、Valenceのタスク依存成分（Post-training $\times$ Task、$q=0.044$）のみが支持されたこと、したがって現在の結果は両者の機構差を完全に特定するものではなく、単純な情報消失や一様な再配置では説明できないことを示すにとどまる旨を明記しました。

### **Q1. 本研究の新規性と先行研究との違い（Novelty of this study）**
- **反映箇所**：
  - **本文 §1 はじめに（158〜177行）および付録B（`関連研究`、988〜1020行）**：先行研究との違いと本研究の限定された貢献を明記しました。具体的には、(1) 同一刺激に対して指示文の視点のみが異なる2課題（他者情動の予測と自己参照的評定）を独立に誘発し、行動的対応・内部表現・因果的利用の3水準で比較した点に特徴があること、(2) 追加統制解析により行動的共変動には大きな課題非特異的成分が含まれることが判明したため、本研究の貢献は「両課題が同一の情動機構を共有することの証明」ではなく、「行動的共変動、情動関連情報のデコード可能性、および因果的利用が互いに同一視できない別個の証拠水準であることを統制比較によって示した点」にあることを明確化しました。

### **Q2. 「Self-Report」の用語選択とロールプレイとの違い（The term "Self-Report" and role-play）**
- **反映箇所**：
  - **本文 §2.1（196〜210行、赤字および緑字）**：
    1. 本稿における `Self-Report` を、**「自己参照的情動評定（self-referential affect rating）」**、すなわち同一刺激に対する自己言及的な情動評定の出力形式を指す操作的な名称として用いること、またモデルが主観的感情や特権的な内省的アクセスを持つことを意味しないことを明記しました（205〜210行）。
    2. Reader、Self、Writerが同一の刺激と回答形式を用い、指示文の視点のみを変えていること（具体的なプロンプト全文は付録C `app:prompt_design` に記載）、Self条件は特定のペルソナを明示的に指示するものではないものの、指示文による条件付けを通常の予測やロールプレイから区別する実験的検証は行っておらず、ロールプレイを指示する独立した対照条件も実施していないことを明記しました（196〜203行）。

---

## 2-B. 英語版（OpenReview 投稿用テンプレート：Reviewer ncUV 宛）

```markdown
Dear Reviewer ncUV,

We sincerely thank you for your thorough review and valuable suggestions regarding the organization, terminology, motivation for the Base–Instruct comparison, novelty, and operational framing of "Self-Report." Below we summarize how each of your comments has been incorporated into the revised manuscript:

- **W1 (Addition of figures/tables and operational definitions of key terms in Methods):**
  - **Main Text, Section 2.5**: Added explicit operational definitions of the key terms and competing hypotheses directly in the Methods section (cross-referenced with **Appendix H, `app:v1-e4`** and **Appendix L, `app:v2-methods`**):
    - *Causally Interchangeable Code*: injecting a difference representation obtained from one task into another task produces an output change comparable to within-task injection.
    - *Erasure*: decodability of affect-relevant information is lost after post-training.
    - *Uniform Relocation*: the peak of decodable information or causal effect shifts uniformly toward deeper layers.
    - *Reader–Self Separation*: representational sharing between Reader and Self decreases.
    - *Recoverable Bottleneck*: transplanting Base-derived representations restores the altered rating distribution.
  - **Main Text, Section 3 (Table 1, Figure 1, Figure 2)**: Added visual figures directly to the main text (Figure 1: Reader–Self change scatter plots across models; Figure 2: V1 layer-wise decodability and causal-shift profiles) along with Table 1 summarizing the findings across all four stages, and clear pointers to the framework diagram (**Appendix C, Figure `fig:overall_framework_main`**) and V3 spatiotemporal maps (**Appendix P, Figure `fig:v3_spatiotemporal_map`**).
  - **Main Text, Section 3 (Table 1 & Section 3.3)**: Revised the quoted V2 statement to explicitly note that while affect-relevant information remained decodable in most Instruct models, decodability decreased in Qwen Valence, and that our results rule out uniform Erasure across families without fully characterizing the underlying mechanism of the Base–Instruct differences.

- **W2 (Limitations regarding datasets, task format, and model scale):**
  - **Main Text, Section 5 (Limitations)**: Explicitly stated that our evaluation is restricted to two datasets (EmoBank and AIPsy-Affect), a numerical rating format, and 1–1.5B parameter models across four families, and that generalization to broader affective situations, natural dialogue, alternative task formats, and larger models has not been established. Incomplete scale-extension checks are not treated as empirical results.

- **W3 (Motivation and interpretation of the Base–Instruct comparison):**
  - **Main Text, Section 1 (Introduction) & Section 3.3**: Restructured the motivation around the starting empirical observation: on EmoBank, Self ratings concentrated on the exact neutral value `(5, 5, 5)` for **41.4%** of stimuli in Qwen Instruct and **76.9%** in OLMo Instruct, compared with **0–1.5%** in Base models and **0%** in Llama Instruct and Gemma Instruct. Because this output-level shift alone cannot distinguish whether affect-relevant information was lost or whether its representation, readout, or utilization changed, we formulated and tested the four competing hypotheses in V2. We also revised Section 3.3 heading and text to clarify that while uniform erasure and uniform relocation are not supported, the exact mechanism of Base–Instruct differences remains open.

- **Q1 (Clarification of novelty and distinction from prior work):**
  - **Main Text, Section 1 (Introduction) & Appendix B (Related Work)**: Clarified how our work differs from prior studies on empathetic generation, emotion probing, and introspection by comparing other-directed affect prediction and self-referential affect rating on identical stimuli under instructions that differ only in perspective across behavioral, representational, and causal levels. We explicitly stated that because the behavioral coupling contains a large task-nonspecific component, our contribution is not to establish a shared affective mechanism, but to demonstrate through controlled comparisons that behavioral covariation, decodability, and causal utilization constitute distinct levels of evidence that cannot be equated.

- **Q2 (Terminology of "Self-Report" and distinction from role-play):**
  - **Main Text, Section 2.1**:
    1. Explicitly defined *Self-Report* in this paper as an operational label for **self-referential affect rating**—the output format of numerically rating the model's response to a stimulus—without implying subjective emotional experience or privileged introspective access.
    2. Clarified that Reader, Self, and Writer use identical stimuli and output schemas while varying only the instructed perspective (full prompts in **Appendix C, `app:prompt_design`**), and explicitly stated that although the Self prompt does not specify a persona, we have not experimentally distinguished instruction-conditioned rating from ordinary prediction or role-play, nor did we run a separate role-play control condition.
```

---

# 3. Reviewer Vt8r への回答（11/15 再コメントへの対応を含む）

## 3-A. 日本語版（原稿の反映箇所・行番号つき）

Reviewer Vt8r 先生の的確なご指摘、ならびに11月15日の追加コメントに心より感謝申し上げます。ご指摘いただいた採点手続きによる分布の平坦化、Gate閾値の較正不全、E4陽性対照（Self→Self）の検出力不足、Writer統制後の偏相関による行動的結合の弱まり、およびH1符号基準の事後性について、すべてご指摘の通り限界として認め、改訂版原稿で過度な主張の撤回と定量データの完全開示を行いました。

### **W1 & 再コメント R1・R2（採点による効果の縮小・エントロピー平坦化・固定閾値の較正問題）**
- **反映箇所**：
  - **本文 §2.4（233〜242行）および付録C（`app:sequence_likelihood`、2316〜2350行）**：等候補長 $m$（モデル・候補空間により $m \in \{10, 12, 15, 17\}$）の下で平均対数尤度の単位温度Softmaxが系列対数尤度総和の温度 $T=m$ Softmaxと等価であり、候補分布を強く平坦化すること（Qwen Base 729候補空間で平均エントロピー $6.590$ nat vs. 一様分布 $6.592$ nat）を明記しました。
  - **本文 §3.4（637行）、限界 §5（810行）、および付録Q（10320〜10332行）**：V3 GateのSufficiency閾値 $0.1$ が対象モデルの自然なClinical–Neutral変位（Valence $0.072$、Arousal $0.085$）を上回っており、測定尺度に対して適切に較正されていなかったことを明記しました。あわせて、自然変位に対する介入効果の相対比（V1では比の中央値 $0.039$–$0.328$［再集計により上限を0.329から0.328へ精密化］、V3 GateのSufficiency点推定では自然変位の $1.8\%$［Valence］および $0.2\%$［Arousal］）、ならびに元の採点での96通りの閾値設定および12通りの代替採点方式（いずれも両軸とも `NO_GO`）を追記しました。

### **W2 & Q3 & 再コメント R4（否定的結果の解釈・Self→Self陽性対照・中間機構および座標不整合主張の撤回・teacher forcing）**
- **反映箇所**：
  - **本文 §3 表1（361〜372行）、§3.2（539〜551行）、考察 §4（784〜788行）、結論 §6（852行）**：「部分的に共有された中間的な機構を支持する」という結論を完全に撤回し、表1の判定を「判定不能（Inconclusive）」に改めました。
  - **本文 §3.2（539行）、限界 §5（810行）、および付録H E4（5492行）**：同一タスク内のSelf→Self陽性対照の効果が中央値 $5.4\times 10^{-4}$（16条件の範囲 $6\times 10^{-5}$〜$2.7\times 10^{-3}$）にとどまり、現在の介入部位と測定手続きが因果転移を検出する十分な感度を持たなかったことを明記しました。また、E4のコサイン類似度（対応 0.571–0.957、ランダム 0.069–0.143）、Mahalanobis距離によるoff-manifold診断（Qwen Base 34%、Gemma Instruct 67%、ランダム 69–92%）、およびDiscovery分割で学習した整列・オフセット補正後の絶対状態置換は未実施であり今後の課題であることを明記しました。
  - **付録N V2考察（7826〜7828行）**：V2のProcrustes整列パッチングの結果のみから「Base–Instruct間の差異を単純な線形座標の不整合として説明することはできない」と述べていた強い主張を撤回し、本手法で検証した線形直交写像と単一部位パッチングの範囲では分布差が解消されなかったという記述に限定しました。
  - **本文 §3.4（728行）および限界 §5（801〜810行）**：生成段階解析が固定された中立JSON応答 $(5, 5)$ のteacher-forced軌跡上の探索的知見であり、自由生成や自然対話における選択的制御を示すものではないことを明記しました。

### **Q1 & 再コメント R3・R5（代替採点での結論の持続性・Writer統制後の偏相関・方向の固定）**
- **反映箇所**：
  - **本文 §3.1（425〜441行）および付録E（3854〜3887行）**：(1) Writer変化量を統制するとReader–Self偏相関が大幅に低下し（主解析16条件で $-0.153$〜$0.432$、うち2条件で95%CIが0を含む）、ペア入れ替え対照でも16条件中4条件しか低下しないため、行動的結合は課題非特異的成分を大きく含む記述的共変動にすぎないこと、(2) 代替採点の検証は8モデル中4モデルにとどまり、効果量が採点方式に強く依存すること（Qwen Base：主解析 $0.809/0.866$、系列対数尤度総和 $0.880/0.911$、最頻値 $0.441/0.442$）を明記しました。
  - **本文 §3.4（637〜648行）および付録Q（10321行）**：V3 Gateの代替採点12方式の評価では介入方向を主解析の推定方向に固定しており、代替スコアごとに方向を再推定した検証は行っていないことを明記しました。

### **Q2（陽性対照による較正と付録QのGate推定値・信頼区間の復元）**
- **反映箇所**：
  - **付録Q（`sec:v3-gate-quantitative`、10273〜10332行、表 `tab:v3_gate_decision`）および本文 §3.4（637行）**：欠落していた付録QのGate結果表および全4指標（Sufficiency、Specificity、Endogenous Attenuation Ratio、Topic TVD）の点推定値・95%信頼区間・閾値・判定結果を完全に復元しました。また、有効な陽性対照による測定感度の較正が欠如している限界を本文§3.4・§5および付録Qに明記し、追加の探索的評価（G2：L14活性置換による陽性対照［95%CIが0を含みinconclusive］、G3：新部位選択でのゲート再評価、G4：自由生成384件との比較、10348〜10366行）も付録Qに透明に報告しました。

### **Q4 & 再コメント R6（H1再現基準の符号の不整合と事後性の開示）**
- **反映箇所**：
  - **本文 §3.4（689行）、付録P（`app:v3-confirmatory`、9904〜9959行）、付録Q（10342行、表 `tab:v3_confirmatory_details`）、および付録R V3考察（10422行、10442行）**：
    1. 付録Pの定義と実装の記述を整合させ、符号付き方向性基準（$\tilde{\Delta}_{\mathrm{dissoc}} = s_{\mathrm{disc}} \cdot \Delta_{\mathrm{dissoc}}$）が**他の再現ファミリーの結果を算出した後に事後的に導入されたものであり、事前固定されていなかったこと**を明記しました。
    2. **元の符号なし基準**（3ファミリーすべてでValence・Arousalとも不成立）と**事後の符号付き基準**（ValenceでLlama 3.2とOLMo 2のみ通過、Gemma 3とArousalは不成立）の両方の結果を併記しました。
    3. Llama 3.2とOLMo 2のValenceにおける通過は因果ピークが第0層にあることに由来し、Qwenの相対深度約0.74–0.78のピークとは質的に異なるため、**深さの空間的乖離は他ファミリーで再現されておらず、Qwenのみの探索的知見である**と明記しました。

---

## 3-B. 英語版（OpenReview 投稿用テンプレート：Reviewer Vt8r 宛）

```markdown
Dear Reviewer Vt8r,

Thank you very much for your insightful review and your candid follow-up comment on November 15. We fully agree that the additional checks confirm the methodological limitations you raised—specifically regarding score flattening, the uncalibrated Gate threshold, the weak $\text{Self}\rightarrow\text{Self}$ positive control, the reduction of behavioral coupling after controlling for Writer, and the post-hoc nature of the H1 sign criterion. In the revised manuscript, we have substantially narrowed our claims to match what the evidence strictly supports and fully documented all quantitative results and limitations:

- **W1 & Follow-up R1, R2 (Score flattening, entropy, and uncalibrated Gate threshold):**
  - **Main Text, Section 2.4 & Appendix C (`app:sequence_likelihood`)**: Documented the exact equivalence between unit-temperature softmax over token-mean log-likelihoods and temperature-$T=m$ softmax over summed sequence log-likelihoods ($m \in \{10, 12, 15, 17\}$), and reported the resulting entropy flattening ($6.590$ nats vs. $6.592$ nats for uniform in Qwen Base's 729-state space).
  - **Main Text, Section 3.4, Section 5 (Limitations), & Appendix Q (`sec:v3-gate-quantitative`)**: Explicitly stated that the V3 Sufficiency threshold ($0.1$) exceeded the target model's natural Clinical–Neutral shifts ($0.072$ for Valence, $0.085$ for Arousal) and was therefore uncalibrated. Reported intervention effects relative to natural Clinical–Neutral shifts (median ratio $0.039$–$0.328$ in V1; $1.8\%$ for Valence and $0.2\%$ for Arousal in V3 Gate Sufficiency), along with the 96 threshold settings and 12 scoring variants (all yielding `NO_GO`).

- **W2, Q3, & Follow-up R4 (Weak $\text{Self}\rightarrow\text{Self}$ positive control, withdrawal of "intermediate mechanism" and coordinate-mismatch claims, and teacher forcing):**
  - **Main Text, Section 3 (Table 1 & Section 3.2), Section 4 (Discussion), & Section 6 (Conclusion)**: Withdrew the claim supporting an "intermediate mechanism" between fully shared and independent circuits, and revised the Table 1 finding for cross-task causal interchangeability to **"Inconclusive."**
  - **Main Text, Section 3.2, Section 5 (Limitations), & Appendix H (`app:v1-e4`)**: Explicitly reported that the within-task $\text{Self}\rightarrow\text{Self}$ positive control yielded effects with a median magnitude of only $5.4\times 10^{-4}$ (range $6\times 10^{-5}$ to $2.7\times 10^{-3}$ across 16 conditions), showing that the setup lacked sufficient sensitivity at the tested site to detect causal transfer. Also reported the E4 difference-vector cosine similarities ($0.571$–$0.957$ matched vs. $0.069$–$0.143$ random), Mahalanobis off-manifold diagnostics ($34\%$ in Qwen Base, $67\%$ in Gemma Instruct, $69$–$92\%$ random), and stated that training-only aligned state replacement with a validated positive control remains unverified future work.
  - **Appendix N (`sec:v2-discussion`)**: Withdrew the claim that Base–Instruct differences "cannot be explained by a simple linear coordinate mismatch," restricting the statement to the tested linear Procrustes single-site patching procedure.
  - **Main Text, Section 3.4 & Section 5 (Limitations)**: Explicitly restricted the generation-stage findings to exploratory observations along a fixed teacher-forced canonical JSON trajectory (`pre_V` shares the prefix, whereas `pre_A` and later stages depend on fixed preceding tokens).

- **Q1 & Follow-up R3, R5 (Alternative scoring scope, Writer-controlled partial correlations, and fixed intervention directions):**
  - **Abstract, Section 3 (Table 1 & Section 3.1), Section 4 (Discussion), Section 6 (Conclusion), & Appendix E (`sec:behavioral-results`)**: Reframed the behavioral coupling result as *descriptive covariation containing a large task-nonspecific component*, explicitly reporting in Section 3.1 and Appendix E that controlling for Writer changes reduces the partial correlations to $-0.153$ to $0.432$ (with 95% CIs including zero in 2 of 16 conditions) and that random Clinical–Neutral re-pairing reduces correlations in only 4 of 16 conditions.
  - **Main Text, Section 3.1 & Section 3.4**: Explicitly stated that alternative-scoring re-analyses for behavioral coupling cover only 4 of the 8 models (with Qwen Base correlations varying from $0.809/0.866$ under mean-token softmax and $0.880/0.911$ under summed sequence log-likelihoods to $0.441/0.442$ under mode scoring), and that the 12 alternative-scoring checks for the V3 Gate kept the intervention directions fixed to those estimated under the original scoring rather than re-estimating directions per score.

- **Q2 (Restoration of Appendix Q Gate table and positive-control limitations):**
  - **Appendix Q (`sec:v3-gate-quantitative`, Table `tab:v3_gate_decision`)**: Restored the complete table and text reporting all V3 Gate point estimates, 95% CIs, thresholds, and pass/fail outcomes (Sufficiency $\gamma$: Valence $0.00129\,[0.00043, 0.00212]$, Arousal $0.00017\,[-0.00005, 0.00039]$; Specificity $S$: $-0.00147\,[-0.00248, -0.00044]$, $-0.00011\,[-0.00042, 0.00022]$; Endogenous Attenuation Ratio: $-0.0075\,[-0.0366, 0.0216]$, $0.0082\,[0.0013, 0.0162]$; Topic TVD: $0.0036\,[0.0031, 0.0043]$, $0.0039\,[0.0033, 0.0045]$), and transparently reported the additional exploratory runs (G2 full activation replacement at L14, G3 re-evaluated gate under Discovery-based site selection, and G4 free-generation comparison, all inconclusive) in **Appendix Q (`sec:v3-extra-runs`)**.

- **Q4 & Follow-up R6 (H1 sign criterion and Qwen-only depth dissociation):**
  - **Main Text, Section 3.4, Appendix P (`app:v3-confirmatory`), Appendix Q (Table `tab:v3_confirmatory_details`), & Appendix R (`sec:v3-discussion`)**: Explicitly disclosed that the sign-aligned H1 criterion was introduced *post hoc* after computing the replication results, reported outcomes under both the original unsigned criterion (0/3 families passing) and the post-hoc sign-aligned criterion (Llama 3.2 and OLMo 2 passing for Valence only due to layer-0 causal peaks), and stated that the depth dissociation is an exploratory Qwen-only observation that did not replicate across families.
```
