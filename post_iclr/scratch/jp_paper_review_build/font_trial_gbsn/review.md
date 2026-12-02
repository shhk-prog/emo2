
# 査読者レビュー
#### **Official Review of Submission40848 by Reviewer 56jh**

Official Reviewby Reviewer 56jh23 Oct 2026, 07:08 (modified: 06 Nov 2026, 21:32)EveryoneRevisions

**Paper Summary:**

This paper investigates whether LLMs use shared internal representations and causal mechanisms when predicting human readers' affective responses (Reader Prediction) and reporting their own affective states (Self-Report). The authors conduct behavioral, representational, and causal analyses across four model families, including Base and Instruct variants. They find strong behavioral coupling (Pearson correlations of 0.56–0.93), but limited evidence for directly shared representations or cross-task causal transfer. The results further suggest that post-training-associated differences involve representational changes, while affective decodability does not guarantee robust causal control over Self-Report.

**Presentation:** 2: Generally understandable, but requires substantial effort in places.

**Informativeness:** 3: I gained a substantially deeper understanding of the problem or question.

**Soundness:** 3: I have no substantive concerns about the paper’s soundness.

**Critical Strengths:**

1. Interesting research question. The relationship between affect prediction and affective Self-Report is relevant to mechanistic interpretability and LLM safety. The paper investigates whether two behaviorally related tasks use the same internal mechanisms.
2. Comprehensive experimental framework. The study combines behavioral correlation, linear probing, representational similarity analysis, Procrustes alignment, activation patching, and subspace interventions. These analyses examine different levels of mechanistic evidence.
3. Multiple models and controls. The experiments cover four model families with Base and Instruct variants. The authors also consider prompt-format confounding, semantic perturbations, and random intervention controls.
4. Careful treatment of negative results. The paper distinguishes decodability from causal utilization. It also uses held-out evaluation, multiple-testing correction, and discovery/confirmation splits. The authors explicitly acknowledge that the V3 State Induction Gate fails.

**Critical Weaknesses:**

I'm not very sure about W2. Please correct me if I'm wrong. Happy to discuss more.

1. There is not a single figure / diagram in this paper, which makes understanding a bit difficult. I think the submission can hugely benefit from adding informative figures, such as for the 4 stage framework.
2. The output probability estimation procedure raises some concern. The paper calculates the mean token log-likelihood of each candidate and applies a softmax. This is not the model's actual conditional probability distribution over complete JSON responses. In Table 11, many statistically significant affective shifts are only 0.001-0.03 on a nominal 1-9 scale. This raises concerns about whether the measurement captures meaningful behavioral differences. The authors should compare their results against summed sequence log-likelihoods, alternative temperatures, and actual generated responses. This is particularly important because V3 uses fixed thresholds on these derived scores to determine whether causal interventions succeed. But I may be wrong, and please correct me if I'm missing anything here.
3. The behavioral coupling analysis does not adequately isolate affect-specific correspondence. The main behavioral finding is a strong correlation between Reader and Self changes across 192 Clinical-Neutral pairs. However, these pairs are organized into eight emotion categories. Both tasks may produce similar changes simply because they recognize the same emotion categories or stimulus semantics. The matched-pair design does not eliminate this explanation. The authors should report within-emotion correlations and partial correlations controlling for emotion category and domain. This concern is reinforced by the weak human-affect correspondence and largely unsuccessful strict dose-response tests in several models. Strong Reader–Self coupling alone may reflect common stimulus classification rather than a meaningful shared affective computation.
4. The cross-task causal transfer experiment does not adequately account for representational misalignment. V1 reports strongly negative direct cross-decoding performance despite high representational similarity. For example, Qwen Base Valence has Reader-to-Self R^2 of -52.885 but RSA of 0.900. Procrustes alignment substantially improves cross-decoding. These findings suggest that task-dependent offsets or transformations may explain the direct transfer failure. However, E4 directly injects unaligned Reader-derived activation differences into Self representations. This intervention may fail even if both tasks use equivalent affective information in different coordinate systems. The authors should evaluate cross-task activation transfer after learning an alignment on the Discovery split. They should also distinguish task-specific mean offsets from genuine representational transformations.
5. The V3 State Induction Gate may reject valid causal mechanisms because of its intervention design. The gate tests interventions at a fixed relative depth of 0.5. However, subsequent exploratory analyses locate the strongest causal displacement around relative depths 0.74-0.78. The gate and subsequent causal maps also use different procedures for estimating affective directions. RQ1 regresses hidden representations on Reader scores, while RQ2 regresses Reader scores on hidden representations. These procedures do not generally identify identical directions. Consequently, failure of the initial gate does not establish that the representations analyzed later lack robust causal influence. The authors should evaluate a consistent intervention method at independently selected sites before drawing broader conclusions from the gate failure.
6. The V3 causal evidence is incomplete and difficult to verify. "Appendix Q V3 Results" contains no substantive results. The subsequent discussion states that the gate failed but does not provide a complete quantitative table of sufficiency slopes, specificity effects, attenuation ratios, and confidence intervals. This prevents independent assessment of the central negative finding. Furthermore, the generation-stage experiments use a fixed teacher-forced JSON response with Valence and Arousal both set to 5. The observed temporal effects may depend on this artificial response trajectory or the position of the JSON fields. They do not establish that the same causal structure exists during natural generation. The authors should provide the missing quantitative results and evaluate alternative candidate trajectories or free-generation settings.
7. The connection to practical psychological guardrails remains unvalidated. The paper motivates its analysis through selective regulation of self-referential emotional expression. However, Self-Report is measured through numerical ratings rather than natural conversational responses. The authors do not demonstrate an intervention that suppresses self-referential affective expression while preserving Reader Prediction performance. The experiments also use only 1-1.5B parameter models. The findings may not generalize to other scales. These limitations leave a gap between the mechanistic observations and the proposed application to deployed conversational assistants.

**Questions For Authors:**

see weakness

**Flag For Ethics Review:** No

**Rating:** 2: Weak rejection

**Confidence:** 2: I have broad familiarity with this field but little or no direct research experience on this topic.

Add:

#### **Official Review of Submission40848 by Reviewer ncUV**

Official Reviewby Reviewer ncUV21 Oct 2026, 12:52 (modified: 06 Nov 2026, 21:32)EveryoneRevisions

**Paper Summary:**

In this paper, the authors investigate whether LLMs share the same internal representations and causal mechanisms when predicting human emotional responses (Reader Prediction) and describing their own apparent emotional responses (Self-Report). They also examine the behavioral correspondence between these two tasks and test whether their relationship varies between Base and Instruct models to understand post-training-associated differences.

They find that Reader Prediction and Self-Report covary under controlled stimulus manipulations, and affect-relevant information is decodable from both tasks. However, evidence for shared representations and cross-task causal utilization is limited. The Base–Instruct comparisons further reveal differences in representational organization and causal utilization, while the generation-stage analyses suggest that decodability does not necessarily imply robust endogenous causal control.

**Presentation:** 1: Difficult to follow despite careful reading.

**Informativeness:** 2: I learned something interesting or useful.

**Soundness:** 2: I have minor or fixable concerns about the paper’s soundness.

**Critical Strengths:**

1. The experiments are comprehensive in scope. The authors propose a multi-level experimental design and test various matched stimuli and model families.
2. The motivation for this topic is compelling, as it addresses an important underlying question about how LLMs represent and express emotions compared to humans. However, the experiments do not directly provide insights into this broader question.
3. The authors acknowledge inconclusive results and appropriately discuss the limitations of their findings.

**Critical Weaknesses:**

1. The paper has no figures or tables presenting detailed result statistics in the main text. Almost all tables referenced in the Results section are located in the appendix, making the findings difficult to follow and comprehend. Many terms used throughout the paper are also confusing or insufficiently explained. For example, what does "Causally Interchangeable Code" mean? What does the statement “the Base–Instruct difference is more consistent with Information Remains Decodable + Its Organization Differs than with a simple account in which Information Is Erased” mean? Furthermore, shorthand terms such as “Erasure,” “Uniform Relocation,” “Uniform Reader–Self Separation,” and “Single Recoverable Bottleneck” are not clearly introduced in the Methods section. Although some of the terms might be clarified in the appendix, it's still hard to follow given that there are over 100 pages of supplemental materials to navigate.
2. The datasets and task types evaluated in this paper are limited. The limited diversity of datasets and emotional situations in this paper raises concerns about the generalizability of its findings.
3. The authors describe their research questions as “progressively more mechanistic,” but the motivation for the Base vs. Instruct experiment remains unclear to me. Why do the authors introduce the hypotheses of Erasure, Relocation, Reader–Self Separation, and Recoverable Bottleneck? The paper does not sufficiently explain why instruction tuning would be expected to remove affect-relevant information or how ruling out this hypothesis directly advances the central research question concerning shared mechanisms between Reader Prediction and Self-Report. Furthermore, what exactly do the findings reveal about how the two mechanisms differ? The paper does not provide a complete characterization of these differences.

**Questions For Authors:**

1. There has been extensive prior work on affective representations and emotion representations in LLMs. What are the key novel insights provided by this paper, particularly regarding the relationship between Reader Prediction and Self-Report? How is this task different/interesting, and how do these findings advance our understanding beyond existing studies? Connection between those would make the scope and space of the research more clear.
2. The word choice of Self-Report, although I understand it is used as an operational term here, still carries strong anthropomorphism of models in this setting. There might be better word choices to explain the idea without the potential inferring that model subjectively understands emotion. To clarify, if it's just to elicit the model output, how is it different to a baseline prediction? How is it different from ask the model to role-play and then output an prediction? Or, how is "Reader Prediction" potentially role playing?

**Flag For Ethics Review:** No

**Rating:** 1: Clear rejection

**Confidence:** 2: I have broad familiarity with this field but little or no direct research experience on this topic.

Add:

#### **Official Review of Submission40848 by Reviewer Vt8r**

Official Reviewby Reviewer Vt8r19 Oct 2026, 12:12 (modified: 06 Nov 2026, 21:32)EveryoneRevisions

**Paper Summary:**

The paper compares models' predictions of a human reader's affect with their own prompted numerical affective reports. It studies four small model families using probing, representational alignment, and activation interventions. Reader and Self outputs are strongly correlated, and affect-related information is decodable in both tasks. However, the tested interventions do not establish reliable cross-task transfer or robust control of self-report. The state-induction gate fails for both valence and arousal, and the later layer/token-position analyses are presented as exploratory.

**Presentation:** 2: Generally understandable, but requires substantial effort in places.

**Informativeness:** 2: I learned something interesting or useful.

**Soundness:** 2: I have minor or fixable concerns about the paper’s soundness.

**Critical Strengths:**

1. The distinction between output similarity, decodability, and causal use is worth studying. The experiments use matched stimuli with separate prompts, held-out probes, random-donor controls, and discovery/confirmation splits. These controls are useful because a correlation between Reader and Self outputs would otherwise be easy to overinterpret.
2. The authors are open about unsuccessful interventions and variation across models. They report the failed gate, label subsequent analyses as exploratory, and do not equate numerical self-reports with subjective experience. The matched-plain Base/Instruct comparison also addresses an obvious prompt-format confound.

**Critical Weaknesses:**

1. I am concerned that the output scoring could make intervention effects look artificially small. Appendix C.8.1 averages token log-probabilities and then applies softmax over JSON candidates. This is not the usual probability distribution conditioned on that candidate set. With equal candidate length m, it is equivalent to using temperature m on the summed sequence scores, which flattens the distribution. V1 effects are often around 10^-3 on a 1–9 scale (Tables 21–22), while the separate V3 analysis uses fixed .1 and .05 thresholds for sufficiency and specificity. These stages have different candidate spaces, so the numbers should not be directly equated; the concern is that the same scoring transformation is used throughout. Results under alternative scoring and calibration against natural stimulus effects are needed before interpreting failed thresholds as weak causal control.
2. The negative results leave several mechanistic explanations open. Raw cross-task patching can fail because of coordinate differences, task offsets, or off-manifold interventions. Table 19 itself shows very poor direct cross-decoding and improvement after alignment. A failed intervention therefore establishes a limit of that intervention, not necessarily an intermediate mechanism between fully shared and fully independent processing. The discussion sometimes makes this stronger inference despite acknowledging the alternatives elsewhere. The generation-stage result is also measured along a fixed, teacher-forced neutral JSON response. It does not yet establish a mechanism that can support selective control in natural dialogue.

**Questions For Authors:**

1. Do the main behavioral and intervention conclusions persist using summed sequence log-likelihoods, several softmax temperatures, and natural/free-generation readouts? Please report effect sizes relative to the clean Clinical–Neutral shifts as well as absolute thresholds.
2. Can you show calibration with a positive-control intervention that reliably changes the measured affect score, and report all gate estimates and confidence intervals? The present Appendix Q contains no results table, making the gate and replication claims difficult to audit.
3. Does cross-task causal transfer improve after training-only alignment or task-offset correction? Such results would help distinguish a coordinate mismatch from a lack of shared causal information.
4. Please reconcile the direction of the H1 replication criterion: Appendix P.49 prints confidence bounds greater than zero for causal-minus-decoding depth, while the main text describes replication of Qwen's negative depth difference. Which signed statistic was actually tested?

**Flag For Ethics Review:** No

**Rating:** 2: Weak rejection

**Confidence:** 2: I have broad familiarity with this field but little or no direct research experience on this topic.


# Reviewer 56jhへの回答

丁寧な査読と建設的なご指摘に感謝いたします。特に、スコアリングの妥当性、行動結合の解釈、タスク間の因果的転移、State Induction Gateの評価方法に関するご懸念は重要であると考えています。以下、各項目に回答し、追加解析の結果と改訂方針を示します。

### W1. 図の欠落について

ご指摘のとおり、投稿版では結果を理解するための図が不足していました。改訂版では、付録の4段階の実験フレームワーク図を本文に移し、Reader–Selfの変化量の散布図、層別のデコード可能性と因果効果のプロファイル、生成段階と層の関係を示す図を追加します。これにより、行動・表現・因果の各分析がどのようにつながるかを明確にします。

### W2. スコアリングの妥当性について

ご懸念は数学的に正しいものです。全候補のトークン長が各モデル・候補空間内で等しいことを確認しました。したがって、平均対数尤度にsoftmaxを適用する本研究の方法は、系列対数尤度の総和に温度 (T=m) のsoftmaxを適用する方法と厳密に等価です。トークン長 (m) はモデル系列と候補空間によって異なり、実効温度も異なります。Qwen Baseの729候補空間では、平均対数尤度による分布の平均エントロピーは6.590 natであり、一様分布の6.592 natに極めて近い値でした。この平坦化が測定感度に影響することを認めます。この問題を評価するため、事後的な感度分析を実施しました。Qwen BaseのReader–Self変化量相関は、主解析ではValence/Arousalが0.809/0.866、系列対数尤度の総和による採点では0.880/0.911、最頻値による採点では0.441/0.442でした。いずれも正の相関を示し、95%信頼区間は0を含みませんでした。ただし、相関の大きさは採点方式に依存します。また、Writerの変化量を統制すると、相関は大きく低下しました。これは採点方式を変えても共通しており、観察された結合をReader–Self固有の感情処理の共有と解釈することはできません。代替スコアによる行動結合の再解析は、現時点で8モデル中4モデルに実施しています。系列対数尤度の総和による採点でも各モデルのValence/Arousal/Dominanceで正の相関が確認されましたが、Writer統制後の結果にはモデル・軸による差があります。したがって、全モデルでの頑健性が確立したとは主張しません。V3 Gateについても、Qwen2.5-1.5B-Instructで12種類のスコア方式を比較しました。全方式でValence・ArousalともにNO_GOとなり、各判定基準の合否も変わりませんでした。別途実施した96種類の閾値設定でもGOとなる条件はありませんでした。ただし、これらは事後的な分析であり、代替スコアごとの方向ベクトルの再推定や自由生成による評価は実施していません。改訂版では、スコアリングの数学的性質と平坦化を明示し、検証済みの代替スコア結果を追加します。また、絶対尺度上の効果だけでなく、自然なClinical–Neutral変化量に対する相対的な大きさを報告します。主解析の結果は維持しますが、その解釈を測定方式に条件付けます。

### W3. 行動結合と感情カテゴリーの交絡について

ご指摘を受け、感情カテゴリーとドメインを統制した事後的な追加解析を実施しました。8モデルのValence/Arousalについて、感情カテゴリー統制後の偏相関は0.543–0.927、感情カテゴリーとドメインの48セルを統制した場合も0.483–0.940であり、いずれも95%信頼区間の下限は0を超えました。したがって、観察された結合は、これらのカテゴリー変数だけでは説明し切れません。一方、Writerの変化量を統制するとReader–Self偏相関は−0.153〜0.432に低下しました。また、Neutral刺激のみでもReaderとSelfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。語数差を調整した追加解析でも相関の変化は小さく、主な低下はWriterの統制に由来しました。ただし、刺激の長さや意味内容に由来する交絡を完全に排除できたわけではありません。以上より、当初の強いReader–Self結合は、共通刺激に対する課題非特異的な応答成分を大きく含むと解釈します。感情カテゴリーを統制しても相関が残ることは、共有された感情処理の存在を直接支持するものではありません。改訂版では、この結果を記述的な共変動として位置づけ、Writer統制および課題非特異性の分析を加えます。

### W4. 表現の整列とタスク間因果転移について

ご指摘を受け、直接転移の失敗を再検討しました。Qwen BaseのValenceでは、ReaderからSelfへの直接デコードの (R^2) は−52.9でしたが、タスク別の標準化によって約−4.7まで改善しました。さらに、投稿版Table 19では整列改善量に基づいて層を事後選択していたため、Readerのデコード性能に基づく層で再評価したところ、対応する値は−9.6から−2.8となりました。したがって、大きな負の (R^2) には、オフセット・スケールの不一致やprobeの汎化性能の問題が含まれます。一方、E4はClinical–Neutralの差分ベクトルを注入するため、タスク間の平均オフセットは構成上相殺されます。8モデルでReader由来の注入差分とSelf自身の差分のcosine similarityを調べたところ、対応する刺激では0.571–0.957、ランダムな刺激では0.069–0.143でした。しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。したがって、現在の介入位置と測定方法では、タスク間の因果的交換可能性を十分に判定できません。このため、E4の否定的結果を共有メカニズムの不存在の証拠とは扱わず、判定不能な結果として位置づけます。改訂版では、中間的なメカニズムを支持するという強い解釈を撤回します。整列後の絶対状態置換と、その陽性対照による検証は未実施であり、今後の検証課題として明記します。

### W5. Gateの介入位置と方向推定について

ご指摘のとおり、Gateで用いた部位と、その後の探索的分析で強い効果が観察された部位は異なります。Gateの介入部位はL14、相対深さ0.519、prompt_endであり、後続の探索的マップに先立ってコード上の既定値として固定されていました。ただし、外部で事前登録した部位ではありません。また、RQ1はReader評定から隠れ表現を予測するencoding方向、RQ2は隠れ表現からReader評定を予測するdecoding方向を用いており、両者の一致は確認していません。Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endでの最大効果は0.0055でした。なお、同一のコミット、モデルのrevision、乱数シード、入力データでこの解析を再実行する追加検証を、H100系GPUで2回行いました（元の実験の実行GPUは個別には確認できていません）。正式な追加検証として採用したNVIDIA H100 NVLでは、prompt_endでの最大効果は0.0053で、最大を与える層は元の実験と同じ第3層（L3）でした。先行して行ったNVIDIA H100での1回では、最大効果は0.0055、最大を与える層は第6層（L6）でした。いずれも28層の層別の値には差が残り（元の実験との最大絶対差は、H100 NVLで約0.0019、H100で約0.0015）、完全には再現していません。どちらを代表結果とするかは2回の結果を見た後に決めており、事前に定めた基準によるものではありません。差の原因は特定できていません。一方、より大きな効果が観察されたのは、評定トークン直前のpre_V/pre_A、相対深さ約0.74–0.78でした。ただし、後者は探索に使用したデータ上の結果であり、サンプル数15、ランダム対照なしという制約があります。したがって、Gateの失敗から、他の介入位置や方向推定法でも頑健な因果効果が存在しないとは結論できません。改訂版では、Gateの結論を「指定した部位・方向推定法・介入手順において判定基準を満たさなかった」という範囲に限定します。

### W6. Appendix Qの欠落とteacher forcingについて

定量結果の表が欠落していたことをお詫びします。全推定値は保存されており、改訂版のAppendix Qに復元します。Qwen2.5-1.5B-Instruct、L14、prompt_end、テスト刺激58件について、主要な結果は以下のとおりです（Valence / Arousal、括弧内は95%信頼区間）。

- Sufficiency：0.00129 [0.00043, 0.00212] / 0.00017 [−0.00005, 0.00039]
- Specificity：−0.00147 [−0.00248, −0.00044] / −0.00011 [−0.00042, 0.00022]
- Endogenous attenuation ratio：−0.0075 [−0.0366, 0.0216] / 0.0082 [0.0013, 0.0162]
- Topic TVD：0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045]

事前に指定した基準では、両軸ともNO_GOでした。改訂版には各指標の閾値、信頼区間、合否、および関連するattenuationの結果を含めます。Teacher forcingに関するご指摘にも同意します。Valenceの主要評価位置pre_Vまでは全候補で接頭辞が共通ですが、Arousalや後続の生成段階は固定された先行トークンに依存します。また、投稿版で用いた「stage-position invariance」はトークン位置の一致を確認したものであり、生成過程の時間的な頑健性を検証したものではありませんでした。改訂版では、この結果を固定されたJSON回答形式における探索的知見に限定します。自由生成や異なる候補系列での再現性は未検証であることを明記し、誤った表参照も修正します。

### W7. 実用的なガードレールへの応用について

ご指摘に同意します。本研究は、Reader Predictionを保持しながらSelfに関する表現だけを選択的に抑制する介入を実証していません。また、評価は数値評定形式、2つのデータセット、1–1.5Bパラメータのモデルに限定されます。自然対話や大規模モデルへの一般化は検証できていません。改訂版では、選択的な心理的ガードレールの「メカニズム的基盤を提供する」という表現を撤回し、今後の評価を動機づける探索的知見として位置づけます。本研究の主な貢献は、行動上の結合、内部情報のデコード可能性、因果的な利用可能性を区別して評価した点にあります。これらの関係について、得られた証拠を超えた主張を行わないよう、Abstract、Discussion、Conclusionを修正します。

# Reviewer ncUVへの回答

丁寧な査読とご指摘に感謝いたします。特に、論文の構成、Base–Instruct比較の動機、新規性の説明、およびSelf-Reportという用語に関するご懸念は、研究の目的と結果を正確に伝えるうえで重要です。以下、各項目に回答します。

### W1. 図表の不足と用語の不明確さについて

ご指摘のとおり、投稿版では主要な結果が付録に偏り、複数の概念が十分に定義されていませんでした。特に「Single Recoverable Bottleneck」は明確な操作的定義を与えていませんでした。改訂版では、Methodsに主要用語の定義と対応する検証方法を整理します。

- **Causally Interchangeable Code：** あるタスクから得た差分表現を別のタスクに注入し、同一タスク内の注入と同程度の出力変化が生じること。
- **Erasure：** post-training後に感情関連情報のデコード可能性が失われること。
- **Uniform Relocation：** 情報または因果的効果のピークが一様に深い層へ移動すること。
- **Reader–Self Separation：** ReaderとSelfの表現上の共有が減少すること。
- **Recoverable Bottleneck：** Baseモデルの表現を移植することで、変化した評定分布が回復すること。

また、4段階の実験フレームワーク図、主要な散布図、層別プロファイル、および結果の要約表を本文に追加します。仮説ラベルも分析間で区別できるよう整理します。ご指摘の一文については、「Instructモデルでも感情関連情報はデコード可能である一方、その表現構造・課題間の共有・因果的利用にはBaseモデルとの差が見られた」と修正します。ただし、QwenのValenceではデコード可能性の低下が観察されており、すべてのモデルで情報が同程度に保持されているとは主張しません。

### W2. データセットとタスクの限定について

ご指摘に同意します。本研究はEmoBankとAIPsy-Affectの2データセット、数値評定課題、4モデル系列の1–1.5Bパラメータモデルに限定されています。したがって、異なる感情状況、自然対話、他のタスク形式、より大規模なモデルへの一般化は確認できていません。改訂版では、この制約を限界の節で明確にし、未完了のスケール拡張解析を実証的な結果として扱わないようにします。

### W3. Base–Instruct比較の動機と結果について

動機の説明が不足していたことを認めます。出発点となった観察は、一部のInstructモデルでSelf評定が完全な中立値(5,5,5)に集中することでした。EmoBankでは、Qwen Instructで41.4%、OLMo Instructで76.9%でした。一方、Baseモデルでは約0–1.5%であり、Llama InstructとGemma Instructでは0%でした。この現象はInstructモデル全般に共通するものではありません。この出力上の変化だけでは、感情関連情報が失われたのか、情報は残っているものの、その表現・読み出し・利用方法が変わったのかを区別できません。そこで、Erasure、Uniform Relocation、Reader–Self Separation、Recoverable Bottleneckという仮説を設定し、内部表現と因果介入によって検証しました。結果として、単純なErasureは全体として支持されませんでしたが、QwenのValenceではデコード可能性の低下が見られました。一様な深層移動、Reader–Self共有の一様な低下、Base表現の移植による回復も支持されませんでした。一方、Valenceの課題依存成分については、因果プロファイルの変化が観察されました（q=0.044）。したがって、現在の結果は2つのメカニズムの違いを完全に特徴づけるものではありません。むしろ、post-trainingによる変化を単純な情報消失や一様な再配置として説明できないことを示しています。改訂版では、「出発点となった観察 → 競合する説明 → 4つの仮説と判定基準 → Reader–Selfの共有機構という中心課題との関係」の順に動機を再構成します。

### Q1. 本研究の新規性について

本研究の新規性は、同じ刺激に対して、人間読者の感情の予測とモデル自身についての感情評定を、指示の視点だけを変えた独立の課題として引き出し、その関係を行動・内部表現・因果介入の3つのレベルで比較した点にあります。また、BaseとInstructの比較を通じて、post-trainingに伴うこの関係の変化を、プロンプト形式の差を抑えた条件で検討しています。既存研究では、感情関連の内部表現と自己参照的な出力の関係が検討されていますが、本研究は他者の感情予測との対応、およびタスク間の因果的交換可能性を直接の検証対象としています。ただし、追加解析から、主要な肯定的結果である行動結合には課題非特異的な変動が大きく含まれることが分かりました。したがって、本研究の貢献は、両課題が同一の感情メカニズムを共有すると示したことではありません。むしろ、**行動上の共変動、感情情報のデコード可能性、因果的な利用可能性は異なる証拠であり、相互に同一視できないことを統制された比較によって示した点**にあります。改訂版では、関連研究との違いと、この限定された貢献をIntroductionおよびRelated Workで明確にします。

### Q2. Self-Reportという用語とロールプレイとの違いについて

擬人化につながる表現へのご懸念に同意します。本研究のSelf-Reportは主観的経験の存在を意味せず、モデルに対して自己参照的な感情評定を求める操作的な課題を指しています。Reader、Self、Writerの各課題では、同一の刺激と回答形式を使用し、指示文の視点のみを変更しています。Self条件では、ペルソナやロールプレイを明示的には指示せず、モデル自身について直接評定を求めています。しかし、Self条件も指示文によって特定の視点を与えるという意味では条件付けされた予測であり、通常の予測やロールプレイから本質的に区別できるとは主張できません。今回検証したのは、指示された視点の違いによって、出力と内部処理がどこまで共有されるかという問題です。改訂版では「Self-Report」を、必要に応じて「self-referential affect rating（自己参照的感情評定）」という、出力形式を明確に表す用語に置き換えます。また、各実験における指示文の実際の違いを明示します。ロールプレイを指示する独立した対照条件は実施していないため、その違いを実験的に検証したとは主張しません。

# Reviewer Vt8rへの回答

丁寧な査読と重要なご指摘に感謝いたします。特に、スコアリングが介入効果の推定に与える影響、陰性結果の代替説明、陽性対照の欠如、H1の再現判定基準について再検討しました。以下、追加解析と改訂方針を示します。

### W1. スコアリングによる効果の縮小と固定閾値について

ご指摘は数学的に正しいものです。各モデル・候補空間内では全候補のトークン長が等しく、平均対数尤度のsoftmaxは系列対数尤度の総和に温度 (T=m) を適用する操作と等価です。候補長 (m) はモデル系列と候補空間によって10、12、15、17となるため、モデル系列間で実効温度が異なるという問題もあります。Qwen Baseの729候補空間では、平均対数尤度による分布の平均エントロピーは6.590 natであり、一様分布の6.592 natに極めて近い値でした。したがって、元のスコアリングは候補分布を大きく平坦化します。追加の感度分析では、Qwen BaseのReader–Self変化量相関は主解析のValence/Arousal 0.809/0.866から、系列対数尤度の総和による採点で0.880/0.911、最頻値による採点で0.441/0.442となりました。相関の符号と95%信頼区間が0を含まない点は維持されましたが、効果量は採点方式に依存しました。また、Writerの変化量を統制した偏相関は大きく低下し、課題特異的な感情処理の共有を示すことはできません。介入効果についても、絶対値のみで解釈することは適切ではありません。V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.328でした。一方、V3 GateのSufficiencyの点推定は自然変位の1.8%（Valence）と0.2%（Arousal）でした。ただし、V1は729候補空間、V3は81候補空間を用いているため、絶対値を直接比較することはできません。さらに、V3のSufficiency閾値0.1は、対象モデルの自然変位0.072（Valence）、0.085（Arousal）より大きく、適切に較正されていませんでした。この問題を検討するため、元のスコアリングのまま96種類の閾値設定を評価したところ、GOとなる条件はありませんでした。また、Qwen2.5-1.5B-Instructについて12種類の代替スコア方式を用いてGateを再評価しましたが、すべてValence・ArousalともにNO_GOでした。ただし、代替スコア解析では介入方向を元のスコアから推定したものに固定しており、スコアごとに方向を再推定した場合は未検証です。また、いずれも事後的な感度分析であり、主解析の確認的結果を置き換えるものではありません。改訂版では、スコアリングの平坦化、実効温度、自然変位との比較、閾値感度とスコア感度の違いを明確に記載します。GateのNO_GOは指定した測定と介入条件での判定として維持しますが、一般的な因果制御の不可能性を意味するものとは解釈しません。

### W2. 陰性結果の代替説明とteacher forcingについて

ご指摘に同意します。介入の失敗は、まずその介入法と測定系の限界を示すものであり、共有メカニズムの不存在を直接証明するものではありません。E4では、Clinical–Neutral差分を注入するため、タスク間の平均オフセットは構成上相殺されます。Reader由来の注入ベクトルとSelf自身の差分のcosine similarityは、対応刺激では0.571–0.957、ランダム刺激では0.069–0.143でした。一方、分布外介入の可能性は残ります。Mahalanobis距離を用いた簡易診断では、実在するSelf状態の95パーセンタイルを超える割合が、Qwen Baseで34%、Gemma Instructで67%でした。ランダム対照では69–92%とさらに高く、対照条件間で分布外への逸脱の程度が異なるという限界もあります。なお、この診断は共分散の縮小推定に依存します。さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。この結果から、E4の測定系には当該介入位置で因果転移を十分に検出する感度がなかった可能性があります。したがって、「完全共有と完全独立の中間的なメカニズムを支持する」という解釈は撤回します。現時点で示せるのは、試験した介入条件で単純な共有モデルの予測が支持されなかったことまでです。また、V2の整列結果だけから「線形座標の不一致では説明できない」とした記述も撤回します。Teacher forcingについても、本研究の生成段階解析は固定された中立JSON系列上で行われています。Valenceのpre_Vまでは全候補で接頭辞が共通ですが、Arousalと後続の生成段階は先行トークンに依存します。改訂版では、この結果を特定の回答形式と生成位置に条件付けた探索的知見として位置づけ、自然対話での選択的な因果制御を実証したとは主張しません。

### Q1. 代替スコアで主要な結論は維持されるか

現時点で、結論全体がすべてのスコア方式で維持されるとは主張できません。行動結合については、8モデル中4モデルで代替スコアによる再解析を実施しました。系列対数尤度の総和による採点でも、Valence/Arousal/Dominanceの各軸で正のReader–Self変化量相関が確認されました。ただし、Writer統制後の偏相関は0.09–0.47に縮小し、信頼区間が0を含む条件もありました。また、最頻値は離散的で情報量が少なく、一部の条件では相関を算出できませんでした。Qwen Baseでは、元のスコアと最頻値で相関係数の大きさが大きく異なりました。したがって、採点方式に対する効果量の不変性は示されていません。V3 Gateについては、Qwen2.5-1.5B-Instructで評価した12種類の代替スコアすべてでNO_GOでした。ただし、方向ベクトルは元のスコアで推定したものに固定しています。自然な刺激変化に対する相対的な効果については、V1で0.039–0.328、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。これらは元のスコアによる結果であり、代替スコアにおける相対的な介入効果は未検証です。また、自由生成による測定、残り4モデルでの正式なスコア比較、代替スコアに基づく方向ベクトルの再推定も完了していません。改訂版では、検証済みの結果と未検証の範囲を区別し、主解析の絶対閾値による判定を残したうえで、事後的な感度分析を追加します。

### Q2. 陽性対照とGateの推定値・信頼区間について

ご指摘のとおり、投稿版のAppendix Qには必要な定量結果が欠落していました。改訂版では、すべての推定値、95%信頼区間、閾値、判定結果を復元します。Qwen2.5-1.5B-Instruct、L14、prompt_end、テスト刺激58件の結果は以下のとおりです。

| 指標 | Valence（95% CI） | Arousal（95% CI） |
| --- | --- | --- |
| Sufficiency γ | 0.00129 [0.00043, 0.00212] | 0.00017 [−0.00005, 0.00039] |
| Specificity S | −0.00147 [−0.00248, −0.00044] | −0.00011 [−0.00042, 0.00022] |
| Endogenous AR | −0.0075 [−0.0366, 0.0216] | 0.0082 [0.0013, 0.0162] |
| Topic TVD | 0.0036 [0.0031, 0.0043] | 0.0039 [0.0033, 0.0045] |

事前に指定した判定基準は、Sufficiencyの95% CI下限が0.1超、Specificityが0.05超、Endogenous ARが0.05超、Topic TVDの95% CI上限が0.15未満です。この基準では、Valence・ArousalともにNO_GOでした。特にSpecificityの信頼区間下限は両軸とも負であり、閾値を0に下げても判定は変わりません。一方、投稿版には測定感度を確認するための十分な陽性対照が含まれていませんでした。Clinical活性の完全な置換や、より強い介入による較正は未実施です。したがって、現時点のNO_GOは、指定した部位・介入法・採点方法で基準を満たさなかったことを意味します。測定系がすべての有効な因果介入を検出できることを保証するものではありません。改訂版ではAppendix Qを復元するとともに、この制約を明示します。

### Q3. 整列やオフセット補正によって因果転移は改善するか

現時点では、整列やオフセット補正によって因果転移が改善することは実証できていません。E4は差分ベクトルの注入であるため、タスク間の平均オフセットは相殺されます。また、既存の表現から計算したProcrustes整列後のベクトル方向は、整列前と大きく異なるものではありませんでした。ただし、これらは整列後の因果転移そのものを検証した結果ではありません。ご提案のように、Discoveryデータで整列を学習し、オフセット補正を含む絶対状態の置換を行い、同一タスク内の置換を陽性対照として評価する実験は未実施です。そのため、現時点では、座標系の不一致が因果転移の失敗にどの程度寄与したかは結論できません。改訂版では、直接転移の失敗から強い機構的結論を導かないように修正します。

### Q4. H1の再現判定における符号について

重要な不整合をご指摘いただき、ありがとうございます。実際の解析では、因果ピーク深さとデコードピーク深さの差を (\Delta=d_C^*-d_D^*) と定義し、Qwenで観察された方向に合わせた符号 (s) を掛けた (s\Delta) について、95%信頼区間の下限が0を超えることを判定基準としていました。ValenceではpeakとCOMの両方で (s=-1)、Arousalではpeakで (s=-1)、COMで (s=+1) でした。一方、Appendix P.49には、符号を揃える前の判定基準が残っていました。これは記述上の不整合です。さらに重要な点として、符号を揃えた判定基準は、他のモデル系列の再現結果を算出した後に導入したものであり、事前に固定された基準ではありませんでした。実際の結果は以下のとおりです。

- 符号を揃えた基準では、ValenceでLlamaとOLMoが合格し、Gemmaは不合格でした。Arousalでは3系列とも不合格でした。
- Appendix P.49に記載された基準をそのまま適用した場合、3系列とも不合格でした。
- LlamaとOLMoのValenceでの合格は、因果ピークが第0層に位置することによるものであり、Qwenで観察された相対深さ約0.74–0.78のピークとは質的に異なります。

したがって、Qwenで観察された深さの解離が他のモデル系列で再現されたとは主張しません。改訂版では、判定統計量と符号の扱いを実装に合わせて訂正し、両方の基準による結果を報告します。また、基準の導入時期を明記し、再現に関する記述を部分的・探索的な知見へと修正します。

# 整理

添付された3名のReviewer（56jh、ncUV、Vt8r）への回答を整理すると、改訂版で約束している修正は、大きく分けて「主張の弱化」「追加解析の反映」「方法の明確化」「図表の追加」「付録の訂正」の5種類です。

特に重要なのは、単なる説明の追加ではなく、研究の中心的な結論そのものを修正すると約束している点です。

以下では、①論文のどこを修正するか、②何を具体的に書くか、③どの査読者への約束か、④新たな実験が必要か、を整理します。

なお、添付されているのは査読回答であり、論文本文ではありません。そのため、回答で明示された修正箇所と、内容から判断した推奨修正箇所を区別します。

## 1. 論文のどこを修正すると約束しているか

| 論文の部分 | 約束している修正内容 | 対応Reviewer |
| --- | --- | --- |
| Abstract | 共有メカニズムやガードレールへの応用について、強い主張を撤回する | 56jh W7 |
| Introduction | Base–Instruct比較の動機を再構成し、研究の新規性と中心課題を明確化 | ncUV W3, Q1 |
| Related Work | 既存研究との差異と、本研究の限定された新規性を説明 | ncUV Q1 |
| Methods | 主要概念の操作的定義、仮説、判定基準、Self-Reportの意味を明確化 | ncUV W1, Q2 |
| Methods／Scoring | 平均対数尤度softmaxの実効温度、候補長、分布の平坦化を説明 | 56jh W2、Vt8r W1 |
| Results／行動解析 | 代替スコア、感情カテゴリー・ドメイン・Writer統制の結果を追加 | 56jh W2, W3、Vt8r Q1 |
| Results／表現解析 | 直接デコードの標準化・層選択の再評価、整列の限界を追加 | 56jh W4、Vt8r Q3 |
| Results／因果介入 | E4の陰性結果の解釈を変更し、陽性対照と分布外介入の問題を報告 | 56jh W4、Vt8r W2 |
| Results／Gate | 介入位置、方向推定、感度分析、相対効果を明確化 | 56jh W5、Vt8r W1 |
| Discussion | 共有メカニズムに関する結論を弱め、測定上の限界を説明 | 56jh W4, W7 |
| Limitations | データ、モデルサイズ、teacher forcing、自然対話への一般化の限界を追加 | ncUV W2、56jh W6 |
| Conclusion | 実証していないメカニズム的・実用的主張を撤回 | 56jh W7 |
| Appendix Q | 欠落していたGateの推定値、CI、閾値、合否を復元 | 56jh W6、Vt8r Q2 |
| Appendix P.49 | H1の符号付き判定基準、事後的な基準変更、再現判定を訂正 | Vt8r Q4 |
| 図・表全般 | 4段階フレームワーク、散布図、層別プロファイル、結果要約表を本文に追加 | 56jh W1、ncUV W1 |

## 2. 各部分で具体的に何を修正するか

### A. Abstract・Discussion・Conclusion：中心的結論の変更

最重要の修正

現状の査読回答で約束しているのは、次の主張の撤回・弱化です。

| 従来の強い主張 | 改訂後の位置づけ |
| --- | --- |
| ReaderとSelfは共通の感情処理メカニズムを持つ | 行動的な共変動はあるが、課題非特異的成分が大きいため、共有機構は実証できない |
| 因果転移の失敗は共有メカニズムの欠如を示す | 介入・測定系の感度が不十分であり、結論できない |
| 完全共有と完全独立の中間的メカニズムを支持 | この解釈を撤回する |
| 内部表現の不一致は線形座標の不一致では説明できない | この主張を撤回する |
| 選択的な心理的ガードレールのメカニズム的基盤を提供 | 実用的な選択的制御は未実証であり、探索的知見にとどまる |
| Qwenでの因果・デコード深さの解離は他系列で再現 | 再現されたとは主張しない |

新しい中心的貢献は、次のように整理されています。

行動上の共変動、感情情報のデコード可能性、因果的な利用可能性は異なる証拠であり、相互に同一視できないことを示した。

この修正はAbstract、Discussion、Conclusionに明示的に約束されています。また、IntroductionとRelated Workの新規性説明にも反映する必要があります。

貼り付けたテキスト（1）(9).txt

### B. Introduction：研究動機を再構成

ncUV W3への回答では、Introductionの論理構成を変更することを約束しています。

改訂後の説明の流れ

1. 出発点となった観察

Instructモデルの一部でSelf評定が中立値(5,5,5)に集中

2. 競合する説明

感情情報の消失か、表現・読み出し・利用方法の変化か

3. 4つの仮説と判定基準

Erasure / Uniform Relocation / Reader–Self Separation / Recoverable Bottleneck

4. 中心課題との関係

ReaderとSelfの関係を行動・表現・因果の3水準で検証

出発点となる具体的な数値として、EmoBankではQwen Instructが41.4%、OLMo Instructが76.9%で完全中立評定を示した一方、LlamaとGemmaのInstructでは0%であったことを説明します。

また、この観察がInstructモデル全般に共通する現象ではない点も明記します。

### C. Methods：用語・仮説・スコアリングの修正

(1) 主要概念の操作的定義

ncUV W1に対して、以下をMethodsに定義すると約束しています。

| 概念 | 追加する定義 |
| --- | --- |
| Causally Interchangeable Code | タスク間の差分表現の注入が、同一タスク内の注入と同程度の出力変化を生むこと |
| Erasure | post-training後に感情情報のデコード可能性が失われること |
| Uniform Relocation | 情報や因果効果のピークが一様に深層へ移動すること |
| Reader–Self Separation | 両課題の表現上の共有が減少すること |
| Recoverable Bottleneck | Base表現の移植で変化した評定分布を回復できること |

さらに、仮説ラベルが分析間で混同されないよう整理します。

(2) Self-Reportの用語修正

ncUV Q2に対して、以下を約束しています。

- 必要に応じて「Self-Report」を「self-referential affect rating」に置き換える。
- 主観的経験や意識を意味しない操作的課題であることを明記する。
- Reader、Self、Writerの実際の指示文の違いを示す。
- ロールプレイとの本質的差異は実証していないと説明する。

(3) スコアリングの数学的説明

56jh W2、Vt8r W1に対する修正です。

- 全候補のトークン長が候補空間内で等しいことを明記する。
- 平均対数尤度にsoftmaxを適用する方法は、系列対数尤度の総和に温度 \(T=m\) を適用する方法と等価であることを説明する。
- モデル系列・候補空間によって候補長が10、12、15、17と異なることを示す。
- 分布が一様分布に近づき、測定感度に影響することを認める。
- 主解析は維持するが、結論を採点方法に条件付ける。

### D. Results：行動結合（Reader–Self）の修正

ここは56jh W2・W3、Vt8r Q1に対応する重要部分です。

追加する解析・結果

| 解析 | 報告する結果 | 解釈 |
| --- | --- | --- |
| 代替スコア | Qwen Baseの相関は主解析0.809/0.866、総和スコア0.880/0.911、最頻値0.441/0.442 | 相関の大きさは採点方法に依存 |
| 感情カテゴリー統制 | 偏相関0.543–0.927 | カテゴリーだけでは説明できない |
| 感情カテゴリー＋ドメイン統制 | 偏相関0.483–0.940 | 48セルのカテゴリー変数だけでは説明できない |
| Writer統制 | 偏相関−0.153〜0.432 | 課題非特異的な成分が大きい |
| Neutralのみの解析 | ReaderとSelfの評定は高く相関 | Clinical–Neutral変化固有の関係とは限らない |
| ペアのランダム入れ替え | 相関はほとんど変化しない | 刺激対応に特異的な結合とは言いにくい |
| 語数差の調整 | 相関の変化は小さい | Writer統制の影響が主要 |

特に重要なのは、「カテゴリーを統制しても相関が残る」ことと、「共有感情メカニズムを支持する」ことは同じではないと明記する約束です。

また、代替スコア解析は8モデル中4モデルで実施済みであり、全モデルで頑健性が確立したとは記載しません。

### E. Results：表現整列・E4因果転移の修正

56jh W4、Vt8r W2・Q3に対応します。

| 修正対象 | 論文に追加・変更する内容 |
| --- | --- |
| 直接デコード | Qwen Base Valenceの負の \(R^2\) が標準化で−52.9から約−4.7に改善した結果 |
| 層選択 | 事後的な整列改善量ではなく、Readerのデコード性能に基づく層での再評価 |
| 差分表現の類似性 | Reader→Selfの対応刺激でcosine similarity 0.571–0.957、ランダム刺激で0.069–0.143 |
| 分布外介入 | Mahalanobis距離診断とその限界 |
| 陽性対照 | Self→Selfでも効果が \(10^{-3}\) 程度にとどまる |
| E4の結論 | 陰性結果を共有機構の不存在とは解釈せず、因果的交換可能性について判定不能とする |

これに伴い、E4から中間的なメカニズムを積極的に支持する記述を撤回します。

一方、整列後の絶対状態置換や陽性対照による検証は実施していません。これらは改訂版で新たな実験結果として追加する約束ではなく、未検証の課題として明記する約束です。

### F. Results：Gate・介入位置の修正

56jh W5、Vt8r W1に対応します。

- Gateの介入位置がL14、相対深さ0.519、`prompt_end`であったことを明記する。
- この位置はコード上で既定値として固定されていたが、外部で事前登録されてはいなかったと説明する。
- RQ1はencoding方向、RQ2はdecoding方向であり、その一致は確認していないと明記する。
- `prompt_end`での探索的最大効果が0.0055であった（元の実験）ことを報告し、H100系GPUでの追加検証2回（NVIDIA H100 NVLでは0.0053で最大層は同じL3、NVIDIA H100では0.0055で最大層はL6）では、最大効果の規模は近いが最大層と層別の値には差が残ることを併記する（元の実験の実行GPUは個別には確認できていない）。
- `pre_V`、`pre_A`の相対深さ0.74–0.78付近でより大きな効果が見られたことを示す。ただし15サンプル、ランダム対照なしという制約を添える。
- 96種類の閾値設定と12種類の代替スコアでもNO_GOだった結果を追加する。
- 自然なClinical–Neutral変位と比較して介入効果の相対的大きさを報告する。

結論は「指定した部位・方向推定法・介入手順でGate基準を満たさなかった」に限定します。

### G. Appendix Q：欠落した定量結果の復元

56jh W6、Vt8r Q2への明確な約束です。

対象はQwen2.5-1.5B-Instruct、L14、`prompt_end`、テスト刺激58件です。

| 指標 | Valence | Arousal |
| --- | --- | --- |
| Sufficiency γ | 0.00129 [0.00043, 0.00212] | 0.00017 [−0.00005, 0.00039] |
| Specificity S | −0.00147 [−0.00248, −0.00044] | −0.00011 [−0.00042, 0.00022] |
| Endogenous AR | −0.0075 [−0.0366, 0.0216] | 0.0082 [0.0013, 0.0162] |
| Topic TVD | 0.0036 [0.0031, 0.0043] | 0.0039 [0.0033, 0.0045] |

角括弧内は95%信頼区間。

これらに加え、各指標の判定閾値、合否、関連するattenuation結果も含めます。

重要なのは、単に数値を復元するだけでなく、Sufficiencyの閾値0.1が自然変位0.072／0.085よりも大きく、較正が適切でなかったことを説明する点です。

### H. Appendix P.49：H1の再現判定の訂正

Vt8r Q4に対応します。

ここでは、結果の追加だけではなく、判定基準について重要な訂正が必要です。

1. 判定統計量 \(\Delta=d_C^*-d_D^*\) を明記する。
2. 実際の解析では符号 \(s\) を掛けた \(s\Delta\) を用いたと説明する。
3. 符号付き判定基準は結果を見た後に導入されたものであり、事前に固定されていなかったことを明記する。
4. 符号付き基準とAppendix P.49の元の基準の両方で再現結果を報告する。
5. LlamaとOLMoでのValenceの合格は第0層のピークに依存し、Qwenの深層ピークとは質的に異なると説明する。

したがって、Qwenの深さの解離が他の系列に再現されたという主張を撤回します。

### I. Teacher forcing・実用的応用・一般化の限界

主に56jh W6・W7、ncUV W2、Vt8r W2に対応します。

改訂版には以下の制約を明記します。

- Valenceの`pre_V`までは接頭辞が共通だが、Arousal以降は先行トークンの固定に依存する。
- `stage-position invariance`は位置の一致であり、生成過程の時間的な頑健性の実証ではない。
- 自由生成や異なる候補系列での再現性は未検証。
- 評価対象はEmoBank、AIPsy-Affect、数値評定、1–1.5Bパラメータのモデルに限定される。
- 自然対話、大規模モデル、他タスクへの一般化は未検証。
- Reader Predictionを維持しながらSelfのみを選択的に抑制するガードレールは実証していない。

誤った表参照も修正すると約束しています。

## 3. 図表に関して約束している追加

56jh W1とncUV W1に共通する約束です。

| 図表 | 内容 | 配置 |
| --- | --- | --- |
| 4段階実験フレームワーク図 | 実験の流れと行動・表現・因果分析の対応 | 付録から本文に移動 |
| Reader–Self変化量散布図 | 行動結合の可視化 | 本文 |
| 層別デコード可能性プロファイル | 層ごとの情報のデコード可能性 | 本文 |
| 層別因果効果プロファイル | 層ごとの介入効果 | 本文 |
| 生成段階と層の関係図 | `prompt_end`、`pre_V`、`pre_A`などの効果の違い | 本文 |
| 結果の要約表 | 仮説別の支持・不支持、主要結果の整理 | 本文 |
| Gate定量表 | 指標、CI、閾値、合否 | Appendix Q |

図の追加自体は明確な約束ですが、具体的な図番号や節番号は査読回答には指定されていません。

## 4. 新しい実験を実施する約束なのか、既存結果の追記なのか

ここは区別が必要です。回答で「未実施」としている内容を、改訂版で実施すると約束したように扱うと、後で余計な修正義務が生まれます。

| 内容 | 査読回答上の位置づけ |
| --- | --- |
| 感情カテゴリー・ドメイン・Writer統制 | 実施済み、改訂版に追加 |
| Qwen Baseの代替スコア比較 | 実施済み、改訂版に追加 |
| 8モデル中4モデルの代替スコア解析 | 実施済みの範囲で追加 |
| V3 Gateの12スコア・96閾値分析 | 実施済み、改訂版に追加 |
| E4のSelf→Self陽性対照 | 実施済み、改訂版に追加 |
| Appendix Qの全推定値 | 保存済み、復元 |
| H1の2種類の判定基準 | 既存結果を整理・訂正 |
| 残り4モデルの代替スコア正式比較 | 未完了、実施を確約していない |
| 代替スコアでの方向ベクトル再推定 | 未実施と明記 |
| 整列後の絶対状態置換 | 未実施、今後の課題 |
| 自由生成での検証 | 未実施と明記 |
| より大きいモデルでの検証 | 未実施と明記 |
| 完全な状態置換によるGateの較正 | 未実施と明記 |

つまり、改訂版の主要な作業は、すでに得られた追加解析を本文に反映し、結論と記述を訂正することです。新規実験をすべて追加すると約束しているわけではありません。

貼り付けたテキスト（1）(9).txt

## 5. 修正漏れを防ぐためのチェックリスト

以下は査読回答での約束を、実際の論文改訂作業に落としたものです。

改訂作業の進捗

0 / 15 完了

- [ ]  
    
    Abstract・結論
    共有メカニズム、因果転移、ガードレールに関する過大な主張を撤回
    
- [ ]  
    
    Introduction
    中立評定の観察から4仮説に至る研究動機を再構成
    
- [ ]  
    
    Introduction・Related Work
    研究の新規性を3水準の比較という限定的貢献として説明
    
- [ ]  
    
    Methods
    5概念の操作的定義と仮説ラベルを整理
    
- [ ]  
    
    Methods
    Self-Reportの用語とReader／Self／Writerの指示文を修正
    
- [ ]  
    
    Methods
    スコアリングの実効温度・候補長・平坦化を明記
    
- [ ]  
    
    Results（行動）
    代替スコア・カテゴリー・ドメイン・Writer統制結果を追加
    
- [ ]  
    
    Results（表現）
    直接デコード・層選択・整列の再評価を反映
    
- [ ]  
    
    Results（E4）
    差分類似性、分布外診断、陽性対照、判定不能という解釈を追加
    
- [ ]  
    
    Results（Gate）
    介入位置、方向推定、閾値・スコア感度、相対効果を追加
    
- [ ]  
    
    本文図表
    フレームワーク、散布図、層別図、生成段階図、要約表を追加
    
- [ ]  
    
    Appendix Q
    全推定値、95% CI、閾値、合否、attenuation結果を復元
    
- [ ]  
    
    Appendix P.49
    H1の符号、事後的基準変更、2基準の結果を訂正
    
- [ ]  
    
    Discussion・Limitations
    teacher forcing、測定感度、一般化、未実施の実験を明記
    
- [ ]  
    
    文書全体
    誤った表参照と、修正後の結論と矛盾する記述を点検
    

チェックリストをコピー

## 6. 特に修正の整合性を確認すべき点

3名への回答は全体として整合していますが、次の4点は論文の異なる節で矛盾が生じやすい部分です。

1. Reader–Selfの相関：相関の存在を維持する一方、共有感情メカニズムの証拠とは扱わない。ResultsとDiscussionの両方に反映する。
2. E4の陰性結果：共有モデルの予測が支持されなかったことと、共有機構が存在しないことを区別する。Abstractにも古い解釈を残さない。
3. GateのNO_GO：判定そのものは維持するが、閾値の較正不足、陽性対照の不足、介入位置の限定を併記する。
4. H1の再現性：事後的な符号基準で一部合格していても、他モデル系列で再現したという記述に戻さない。

総括すると、修正の中心は「結果を増やすこと」よりも、「結果が何を示し、何を示していないかを論文全体で統一すること」です。

次の実務的なステップは、投稿版の論文本文とこの査読回答を照合し、各修正について「元の文章・修正文案・該当節・対応Reviewer」を対応付けることです。これを行えば、約束した修正の漏れだけでなく、修正後も残る過大な主張を特定できます。

# 論文との照合

論文本体（118ページ）、査読者3名のレビュー、著者回答を照合しました。

以下は、投稿版の元の英文、修正後の英文案、該当ページ・節、対応Reviewerを対応付けた改訂指示です。修正文案は英語で、論文に直接組み込みやすい形にしています。

重要なのは、査読回答で撤回すると約束している主張が、本文だけでなくAppendixのDiscussionにも複数残っていることです。

## 1. 修正箇所の全体像

| 優先度 | 対象 | 論文ページ | 主な修正 |
| --- | --- | --- | --- |
| 最優先 | Abstract | p.1 | ガードレールの機構的基盤という主張を撤回 |
| 最優先 | §4.2 V1 | p.6 | 中間的メカニズムを支持する結論を撤回 |
| 最優先 | §5 Discussion | p.8 | 完全共有・完全独立の中間という説明を修正 |
| 最優先 | §7 Conclusion | p.9 | 中間的メカニズムと実用応用の主張を修正 |
| 最優先 | §4.4 V3 | p.7–8 | H1の再現性、Gateの解釈を訂正 |
| 最優先 | Appendix P.49 | p.109–110 | H1の判定統計量と事後的な符号選択を訂正 |
| 最優先 | Appendix Q | p.113 | 欠落した定量結果を復元 |
| 高 | §3.4 / Appendix C.8 | p.4, 28–29 | スコアリングと測定感度の問題を説明 |
| 高 | §4.1 Behavioral | p.5 | Writer統制などを加え、相関の解釈を変更 |
| 高 | §4.3 V2 | p.6–7 | Base–Instruct差の解釈を精密化 |
| 高 | §1 Introduction | p.1–2 | Base–Instruct比較の動機と新規性を明確化 |
| 高 | §3 Methods | p.3–4 | 仮説・用語の操作的定義を追加 |
| 高 | Appendix S | p.115–118 | 古い強い主張との矛盾を解消 |
| 中 | 図表 | 本文p.3–8 | 付録の図の移動と追加 |
| 中 | §6 Limitations | p.9 | 未検証の範囲を明示 |

## 2. Abstract・Introduction・Methodsの修正

### 修正01：ガードレールの機構的基盤という主張を撤回

最優先 ｜ Abstract p.1, lines 29–31 ｜ 56jh W7

元の文章

> This distinction provides a mechanistic basis for selective interventions that preserve human-affect prediction while regulating self-referential affective expression.
> 

修正文案

> This distinction motivates future investigations of selective interventions that preserve human-affect prediction while regulating self-referential affective expression. The present study does not establish such interventions or their mechanistic basis.
> 

理由： Reviewer 56jhへの回答で「メカニズム的基盤を提供する」という表現の撤回を明言しています。元のAbstract末尾は、この約束と直接矛盾します。

### 修正02：IntroductionにBase–Instruct比較の動機を追加

高 ｜ §1 Introduction p.2, central research questionの前 ｜ ncUV W3

元の文章

> How does this relationship differ between Base and Instruct models?
> 

この研究課題はありますが、なぜBase–Instruct比較を行うのかという直接的な観察結果が本文の導入にありません。

追加英文案

> Our motivation for comparing Base and Instruct models arose from an observation that some Instruct models frequently produced exactly neutral Self-Report ratings. On EmoBank, the proportion of (5, 5, 5) outputs was 41.4% for Qwen Instruct and 76.9% for OLMo Instruct, compared with approximately 0–1.5% for Base models. This phenomenon was not universal across Instruct models. Such behavioral changes could reflect loss of affect-relevant information, changes in representational organization, or changes in how preserved information is read out and utilized. We therefore evaluate these competing explanations through representation-level and causal analyses.
> 

追加位置： 研究課題を列挙する直前が適切です。その後に4仮説と各判定基準を接続します。

### 修正03：研究の新規性を具体化

高 ｜ §1 Introduction p.2, Contributions ／ §2 Related Work p.2–3 ｜ ncUV Q1

元の文章

> We introduce a matched-stimulus framework for distinguishing behavioral correspondence between Reader Prediction and Self-Report from mechanistic sharing.
> 

修正文案

> Our primary contribution is a controlled comparison of two independently elicited affect-rating tasks applied to identical stimuli, differing in the instructed perspective. We evaluate their relationship at three distinct levels: behavioral covariation, affect-relevant representational information, and cross-task causal utilization. This design directly examines whether behavioral correspondence and decodability provide sufficient evidence for a shared affective mechanism, without assuming that they do.
> 

修正のポイント： 「両課題が機構を共有することを発見した」ではなく、「共有していると解釈するために必要な証拠を段階的に区別した」ことを貢献とします。

### 修正04：Self-Reportの用語とロールプレイとの差異

高 ｜ §3.1 p.3 ／ §1 p.2 ／ Appendix C.6 ｜ ncUV Q2

元の文章

> We use Self-Report as an operational label for this elicited output, without assuming subjective emotional experience.
> 

修正文案

> We use the term self-referential affect rating (hereafter, Self) to denote a numerical response elicited by asking the model to rate its own apparent affective response to a text. This is an operationally defined, prompt-conditioned output and does not imply subjective experience or privileged introspective access. Although no explicit role-playing persona is specified, this task is not experimentally established to be fundamentally distinct from other forms of perspective-conditioned prediction.
> 

追加で必要なこと： Reader・Self・Writerのプロンプトを対比し、同じ刺激・回答形式に対し指示文の視点が異なることを明記します。

### 修正05：主要な仮説の操作的定義

高 ｜ §3.5 Four-Stage Experimental Framework p.4 ｜ ncUV W1

元の状態： §4.3とAppendixでは、Erasure、Uniform Relocation、Reader–Self Separation、Single Recoverable Bottleneckなどを使用していますが、本文のMethodsには一括した操作的定義がありません。

追加英文案

> We evaluate four competing explanations for Base–Instruct differences: (1) Erasure, defined as a loss of affect-relevant decodability; (2) Uniform Relocation, defined as a consistent shift of decodability or causal-effect peaks toward deeper layers; (3) Reader–Self Separation, defined as a systematic reduction in representational sharing between tasks; and (4) Recoverable Bottleneck, defined as recovery of Base-like output distributions through transplantation of Base-derived representations. These hypotheses are evaluated separately using the corresponding representational and interventional measurements.
> 

別途、Causally Interchangeable Codeについても「Reader由来の表現をSelfへ注入し、同一タスク内介入と同程度の効果が得られること」と定義します。

### 修正06：スコアリングの数学的性質

高 ｜ §3.4 p.4 ／ Appendix C.8.1 p.28 ｜ 56jh W2、Vt8r W1

元の文章

> Length normalization is enabled in all primary experiments, and the softmax temperature is fixed at T = 1.0.
> 

修正文案

> All candidates within each model-specific candidate space have equal token length. Consequently, applying a unit-temperature softmax to token-mean log-likelihoods is mathematically equivalent to applying a softmax with temperature T = m to summed sequence log-likelihoods, where m denotes candidate token length. Candidate lengths differ across model families and candidate spaces, resulting in different effective temperatures. This transformation can substantially flatten the candidate distribution and reduce measurement sensitivity.
> 

追加位置： Appendix C.8.1に数式と実効温度を記載し、§3.4にも短い説明を置きます。

### 修正07：スコアリングの感度分析を追加

高 ｜ §3.4 ／ §4.1 ／ Appendix E ｜ 56jh W2、Vt8r W1・Q1

元の状態： 元論文では主要解析の期待値と相関を報告していますが、代替スコア方式での変化を示していません。

追加英文案

> In a post hoc sensitivity analysis of Qwen Base, Reader–Self change correlations for Valence and Arousal were 0.809 and 0.866 under the primary scoring method, 0.880 and 0.911 under summed sequence log-likelihood scoring, and 0.441 and 0.442 under modal scoring. Although the correlations remained positive, their magnitudes depended substantially on the scoring method. We therefore condition the interpretation of effect sizes on the measurement procedure rather than claiming scoring-invariant robustness.
> 

続けて、8モデル中4モデルのみ代替スコア解析が完了していることを記載します。

## 3. Behavioral・V1・V2の修正

### 修正08：Reader–Self結合の解釈

最優先 ｜ §4.1 p.5, lines 263–273 ／ Table 2 p.5 ｜ 56jh W3、Vt8r Q1

元の文章

> Thus, Reader–Self behavioral coupling was consistently observed across model families and across Base and Instruct variants.
> 

修正文案

> Positive Reader–Self change correlations were observed across the primary model conditions. However, additional controls substantially qualified their interpretation. Correlations remained positive after controlling for emotion category and domain, but decreased markedly after controlling for Writer changes. High correlations were also observed for Neutral stimuli, and random reassignment of Clinical–Neutral pair correspondence produced little change. These findings indicate that the observed coupling includes a substantial task-nonspecific response component and should be interpreted as descriptive covariation rather than direct evidence of shared affect-specific processing.
> 

報告する追加数値： カテゴリー統制後0.543–0.927、カテゴリー・ドメイン統制後0.483–0.940、Writer統制後−0.153〜0.432。

### 修正09：Table 2の共有メカニズム判定

最優先 ｜ Table 2 p.5 ｜ 56jh W4、Vt8r W2

元の表記

| Question | Finding |
| --- | --- |
| Do Reader and Self rely on the same internal mechanisms? | Partially |

修正案

| Question | Finding |
| --- | --- |
| Is cross-task causal interchangeability established? | Inconclusive |

修正後のKey Evidence案

> Affect-relevant information was decodable from both tasks, but cross-task transfer was not reliably detected. Weak same-task positive-control effects limit mechanistic interpretation.
> 

「Partially」は部分共有の実証と読まれるため、回答での「判定不能」という位置づけに合わせて変更するのが適切です。

### 修正10：直接cross-decodingの失敗

高 ｜ §4.2 p.6 ／ Appendix H, Table 19 p.65 ｜ 56jh W4、Vt8r Q3

元の文章

> Thus, Reader and Self may partially share relational geometry without representing affect-relevant information in directly interchangeable raw coordinate systems.
> 

修正文案

> Direct cross-task decoding showed substantial performance degradation, but additional normalization analyses indicated that part of this degradation was attributable to task-dependent offsets and scales. For Qwen Base Valence, the direct Reader-to-Self R² improved from approximately −52.9 to −4.7 after task-wise standardization. These results caution against interpreting negative direct-transfer performance as evidence of distinct underlying affective mechanisms.
> 

付録で追加する内容： Table 19で使用した層の事後選択と、Readerデコード性能に基づく層での再評価結果を報告します。

### 修正11：E4の因果転移失敗

最優先 ｜ §4.2 p.6, lines 291–303 ／ Table 22 p.66 ｜ 56jh W4、Vt8r W2・Q3

元の文章

> Thus, Shared / Alignable Information does not imply Causally Interchangeable Code.
> 

修正文案

> The tested Reader-to-Self difference-vector interventions did not show robust specificity relative to random-transfer controls. However, the same-task Self-to-Self positive-control interventions also produced effects of approximately 10⁻³, indicating limited sensitivity of the present intervention and measurement procedure. Consequently, these results do not establish whether the affect-relevant representations are causally interchangeable across tasks.
> 

追加内容： Reader由来ベクトルとSelf差分のcosine similarity、off-manifold診断、Self→Self陽性対照を報告します。

### 修正12：中間的メカニズムを支持する結論を撤回

最優先 ｜ §4.2 p.6, lines 299–303 ｜ 56jh W4、Vt8r W2

元の文章

> Instead, V1 supports an intermediate structure in which affect-relevant information and layer-level causal sensitivity are partially shared, while direct causal interchangeability is not established.
> 

修正文案

> V1 establishes affect-relevant decodability and descriptive similarities in representational geometry and layer-wise causal sensitivity. However, because the cross-task interventions lacked a sufficiently strong same-task positive control, the present evidence does not determine whether Reader and Self rely on partially shared, fully shared, or distinct causal implementations.
> 

これは査読回答との整合性を保つうえで、必ず置換すべき文章です。

40848_How_Do_Internal_Affectiv(3).pdf

### 修正13：Base–Instructの情報消失に関する記述

高 ｜ §4.3 p.6, lines 318–320 ｜ ncUV W1・W3

元の文章

> Thus, the Base–Instruct difference is more consistent with Information Remains Decodable + Its Organization Differs than with a simple account in which Information Is Erased.
> 

修正文案

> Affect-relevant information remained decodable in the examined Instruct models, although the degree of decodability varied by model and axis, including a reduction for Qwen Valence. The results therefore do not support a uniform loss of affect-relevant information across model families. However, they do not fully characterize the mechanisms underlying the observed Base–Instruct differences.
> 

理由： 全モデルで情報が同程度に保持されたという印象を避けます。

### 修正14：V2の線形座標不一致についての主張

高 ｜ Appendix N.5 p.90 ／ §4.3 p.6–7 ｜ Vt8r W2・Q3

元の文章

> Procrustes-aligned AUCs were also close to zero across families, indicating that the Base–Instruct discrepancy cannot be reduced to a simple linear coordinate mismatch.
> 

修正文案

> Procrustes-aligned recovery was limited under the tested intervention procedure. However, this result does not establish that coordinate or offset differences are insufficient explanations, because aligned absolute-state replacement with appropriate positive controls was not evaluated.
> 

この修正は査読回答で明確に撤回すると述べている点に対応します。

## 4. V3・H1・Gateの修正

### 修正15：GateのNO_GOを限定する

最優先 ｜ §4.4 p.7, lines 357–362 ／ Appendix P.7–P.10 p.94–95 ｜ 56jh W5、Vt8r W1・Q2

元の文章

> Thus, Decodable does not imply Robustly Steerable, and the Reader-grounded affect directions identified here cannot be regarded as robust and specific causal controllers of Self-Report.
> 

修正文案

> The State Induction Gate yielded NO_GO for both Valence and Arousal under the specified measurement, intervention site, direction-estimation procedure, and decision thresholds. This result does not establish that affect-relevant information is generally incapable of exerting robust causal influence at other sites or under alternative intervention procedures.
> 

追加する方法上の情報： L14、相対深さ0.519、`prompt_end`、RQ1のencoding方向とRQ2のdecoding方向の違い、事前登録されていないことを明記します。

### 修正16：Gateの閾値と代替スコア感度

高 ｜ §4.4 p.7 ／ Appendix P・Q ｜ 56jh W2、Vt8r W1・Q1

元の状態： GateのNO_GOを述べていますが、自然変位に対する効果の相対的大きさと閾値の較正問題が十分に説明されていません。

追加英文案

> The original Sufficiency threshold of 0.1 exceeded the corresponding natural Clinical–Neutral shifts of 0.072 for Valence and 0.085 for Arousal. We therefore regard the original absolute threshold as inadequately calibrated to the measured response scale. In post hoc analyses, none of 96 alternative threshold settings produced a GO decision, and all 12 evaluated alternative scoring schemes yielded NO_GO for both axes. These analyses support the stability of the observed gate decision under the tested alternatives, but do not establish scoring-independent causal conclusions.
> 

### 修正17：H1の再現性を訂正

最優先 ｜ §4.4 p.7, lines 365–368, 374–376 ／ Appendix R p.114–115 ｜ Vt8r Q4

元の文章

> For Valence, Llama 3.2 and OLMo 2 satisfied the frozen directional criterion, whereas the pattern was not consistent for Gemma 3 or for Arousal.
> 

修正文案

> Under a direction-adjusted criterion introduced after the replication outcomes had been computed, Llama and OLMo satisfied the Valence criterion. However, neither model satisfied the originally documented unsigned criterion, and their causal peaks occurred at layer 0 rather than near the Qwen Discovery peak at relative depth 0.74–0.78. Accordingly, we do not regard the Qwen spatial dissociation as replicated across model families. These findings are retained only as exploratory observations.
> 

重要： 本文p.7にはほぼ同じ再現記述が2回あるため、両方の訂正が必要です。

40848_How_Do_Internal_Affectiv(3).pdf

### 修正18：Appendix P.49の判定基準

最優先 ｜ Appendix P.49 p.109–110 ｜ Vt8r Q4

元の文章

> For each of Valence and Arousal, the confirmatory criterion requires both CIlow(Δd*) > 0 and CIlow(Δd̄) > 0.
> 

修正文案

> The implemented directional criterion evaluated the confidence intervals of sign-adjusted depth differences, sΔ, where Δ denotes causal-minus-decoding depth and s was selected to match the direction observed in Qwen Discovery. For Valence, s = −1 for both peak and center-of-mass differences. For Arousal, s = −1 for the peak and s = +1 for the center of mass. Importantly, this sign-adjusted criterion was introduced after the replication outcomes had been computed and was not fixed prospectively. We therefore report results under both the originally documented unsigned criterion and the subsequently introduced directional criterion, treating the latter as exploratory.
> 

Appendix P.49の式だけでなく、Rの結果、V3 Summary、Discussionの再現性記述にも反映が必要です。

### 修正19：Teacher forcingの限界

高 ｜ §4.4 p.8 ／ Appendix P.21–P.23 p.100 ／ §6 p.9 ｜ 56jh W6、Vt8r W2

元の文章

> The generation-stage analysis was conducted along a teacher-forced trajectory defined by a fixed canonical candidate rather than along the model’s free-generation trajectory.
> 

修正文案

> The spatiotemporal analysis was conducted along a fixed teacher-forced neutral JSON trajectory. Although the prefix up to pre_V is common across candidates, representations at pre_A and later stages depend on the fixed preceding response tokens. The stage-position invariance check establishes equality of token positions, not temporal robustness of the underlying causal process. Consequently, the observed stage-dependent sensitivity is specific to the tested response format and trajectory, and its generalization to free generation remains untested.
> 

## 5. Discussion・Conclusionの修正

### 修正20：Discussionの「中間的メカニズム」

最優先 ｜ §5 p.8, lines 413–419 ｜ 56jh W4・W7、Vt8r W2

元の文章

> Taken together, our findings support an intermediate account of the relationship between Reader Prediction and Self-Report: the two tasks partially share affect-relevant information, while the way this information is represented and causally utilized need not be identical.
> 

修正文案

> Taken together, the findings distinguish behavioral covariation, representational decodability, and causal utilization as separate levels of evidence. Although Reader and Self showed correlated outputs and partially aligned representational geometry, the present interventions did not provide a sufficiently sensitive test of cross-task causal interchangeability. We therefore do not conclude that the two tasks implement either a shared, independent, or intermediate causal architecture.
> 

追加注意： 続く「完全共有でも完全独立でもない」という文も削除または置換します。

40848_How_Do_Internal_Affectiv(3).pdf

### 修正21：Psychological Guardrails

高 ｜ §5.1 p.8 ／ Appendix A p.14 ／ Appendix S.5 p.117 ｜ 56jh W7

元の文章

> This leaves open the possibility of more selective interventions that preserve information relevant to predicting human affective responses while regulating how that information is utilized for affective Self-Report.
> 

修正文案

> Selective regulation of self-referential affective expression while preserving human-affect prediction remains an important potential application. However, the present experiments did not demonstrate such selective control. The findings provide an evaluation framework for future work rather than evidence of an implemented or validated psychological guardrail.
> 

追加注意： Appendix A p.14の「mechanistic foundation」を目指す記述と、Appendix S.5の機構的な非同一性の断定も整合させます。

### 修正22：Limitations

高 ｜ §6 p.9, lines 438–453 ｜ ncUV W2、56jh W6・W7、Vt8r W2

元の文章

> Our experiments are also limited to four open-weight model families in the 1–1.5B parameter range, so the findings may not generalize to larger or closed-weight models.
> 

修正文案

> The study is limited to two datasets, numerical affect-rating tasks, and models with 1–1.5B parameters. Generalization to larger models, other affective situations, alternative task formats, and natural dialogue remains untested. In addition, the scoring procedure, limited intervention sensitivity, and reliance on teacher-forced trajectories constrain mechanistic interpretation. In particular, failed interventions cannot be interpreted as evidence for the absence of a shared mechanism.
> 

### 修正23：Conclusionの中間的メカニズム

最優先 ｜ §7 p.9, lines 462–465 ｜ 56jh W4・W7、Vt8r W2

元の文章

> Together, these findings support an intermediate account in which Reader Prediction and Self-Report share some affect-relevant information without necessarily representing or utilizing that information in the same way.
> 

修正文案

> Together, these results show why behavioral correspondence, affect-relevant decodability, and causal utilization should be evaluated separately. The observed correlations and representational similarities do not establish an affect-specific shared mechanism, while the tested interventions were insufficient to determine cross-task causal interchangeability. The study therefore provides a framework for evaluating these distinct forms of evidence, rather than identifying a definitive causal architecture or a validated selective intervention.
> 

対応する元の結論：

40848_How_Do_Internal_Affectiv(3).pdf

## 6. 付録・図表で必要な追加と訂正

ここは文章の置換だけでなく、表・解析結果の挿入が必要です。

| 修正 | 該当箇所 | 元の状態 | 修正内容 | Reviewer |
| --- | --- | --- | --- | --- |
| 24 | Appendix E, Table 14 p.46 | Reader–Selfの単純相関のみ | 感情カテゴリー、ドメイン、Writer統制などの結果を追加 | 56jh W3 |
| 25 | Appendix H, Table 19 p.65 | Direct / Aligned R²を記載 | 標準化結果と層の事後選択・再評価を追記 | 56jh W4 |
| 26 | Appendix I, Table 22 p.66 | Reader→Selfのmatched/random比較 | Self→Self陽性対照、差分類似性、off-manifold診断を追加 | 56jh W4、Vt8r W2 |
| 27 | Appendix Q p.113 | 見出しのみで定量結果なし | Gate全指標・95% CI・閾値・合否を復元 | 56jh W6、Vt8r Q2 |
| 28 | Appendix R p.114–115 | Valenceの一部再現を記載 | H1の事後的判定基準と非再現の解釈を反映 | Vt8r Q4 |
| 29 | Appendix S.1, S.4, S.5, S.7 p.115–118 | 中間的機構、機構的非同一性、ガードレールの基盤を主張 | 本文と同様に撤回・弱化 | 56jh W4・W7、Vt8r W2 |
| 30 | 本文§3–4 | 主要図が付録に集中 | Figure 1（現p.19）を移動し、散布図・層別図・生成段階図を追加 | 56jh W1、ncUV W1 |
| 31 | Appendix R p.114 | `Table ??`という未解決参照 | 改訂後の正しい表番号に修正 | 56jh W6 |

### Appendix Qに復元する定量表

| Measure | Valence (95% CI) | Arousal (95% CI) |
| --- | --- | --- |
| Sufficiency γ | 0.00129 [0.00043, 0.00212] | 0.00017 [−0.00005, 0.00039] |
| Specificity S | −0.00147 [−0.00248, −0.00044] | −0.00011 [−0.00042, 0.00022] |
| Endogenous AR | −0.0075 [−0.0366, 0.0216] | 0.0082 [0.0013, 0.0162] |
| Topic TVD | 0.0036 [0.0031, 0.0043] | 0.0039 [0.0033, 0.0045] |

表の後に追加する英文案

> The State Induction Gate yielded NO_GO for both Valence and Arousal. Topic Control satisfied its criterion, whereas Sufficiency, Specificity, and Endogenous Relevance did not. These results apply to the specified intervention site, estimation procedure, and measurement scale. The absence of a strong positive-control calibration limits conclusions about the general detectability of causal effects.
> 

## 7. 査読回答との整合性で注意が必要な箇所

改訂で特に確認すべき4点

優先対応

1. 中間的メカニズムの主張が複数箇所に残る

§4.2、§5、§7に加え、Appendix S.4–S.7も確認が必要です。本文だけ直して付録に残すのは避けるべきです。

2. H1の再現性に関する表現

§4.4、Appendix P.49、Appendix R、Appendix S.3の4箇所で整合させる必要があります。特に「frozen directional criterion」は、符号基準の導入時期を明示しないまま使うべきではありません。

3. 追加解析を確認的結果として扱わない

代替スコア、Writer統制、閾値感度などは査読対応の事後解析です。「post hoc」「sensitivity analysis」「exploratory」を適切に付けます。

4. 未実施の解析を実施済みとして書かない

自由生成評価、残り4モデルの代替スコア正式比較、整列後の絶対状態置換、方向ベクトルの再推定は未実施です。これらは今後の課題にとどめます。

## 8. 修正を進める順番

- [ ]  
    
    第1段階：論文全体の主張を統一
    修正01、09、11、12、15、17、18、20、21、23、28、29
    
- [ ]  
    
    第2段階：Methodsと追加解析を反映
    修正02–08、10、13、14、16、19、22、24–27
    
- [ ]  
    
    第3段階：図表・付録と参照を整理
    修正30、31、および本文と付録の数値・用語の最終照合
    

### 結論

今回の照合では、31の修正項目を特定しました。これらは査読回答の約束を反映するための修正案であり、まだ論文ファイル自体には適用していません。

最も重要なのは、次の3つの整合性です。

- 行動結合は維持するが、共有感情メカニズムの証拠とはしない。
- 因果転移の陰性結果は維持するが、メカニズムの不存在や中間的構造の実証とはしない。
- GateのNO_GOは維持するが、指定された測定・介入条件に限定する。

次の作業では、まず修正01・12・17・18・20・23・28・29を原稿全体に適用し、その後で追加解析と図表を組み込む順番が合理的です。