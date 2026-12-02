# Response to Reviewer 56jh

We thank the reviewer for the careful review and constructive comments. We consider the concerns regarding the validity of the scoring procedure, the interpretation of behavioral coupling, cross-task causal transfer, and the evaluation design of the State Induction Gate to be important. Below, we respond to each point and describe the additional analyses and planned revisions.

---

## W1. Lack of figures

As the reviewer points out, the submitted version lacked figures to support understanding of the results.

In the revised version, we will move the four-stage experimental framework figure from the appendix into the main text, and add a scatter plot of Reader–Self changes, layer-wise decodability and causal-effect profiles, and a figure showing the relationship between generation stage and layer. These additions will clarify how the behavioral, representational, and causal analyses relate to one another.

---

## W2. Validity of the scoring procedure

The reviewer's concern is mathematically correct. We verified that all candidates have equal token length within each model and candidate space. Therefore, our procedure of applying a softmax to mean token log-likelihoods is exactly equivalent to applying a softmax with temperature $T = m$ to summed sequence log-likelihoods.

The token length $m$ differs across model families and candidate spaces, and so does the effective temperature. For Qwen Base with the 729-candidate space, the mean entropy of the distribution obtained from mean log-likelihoods was 6.590 nats, very close to the 6.592 nats of the uniform distribution. We acknowledge that this flattening affects measurement sensitivity.

To assess this issue, we conducted post-hoc sensitivity analyses. For Qwen Base, the Reader–Self change correlations for Valence/Arousal were 0.809/0.866 in the main analysis, 0.880/0.911 under summed sequence log-likelihood scoring, and 0.441/0.442 under mode-based scoring. All correlations were positive, and none of the 95% confidence intervals included zero. However, the magnitude of the correlation depends on the scoring method.

In addition, controlling for Writer changes substantially reduced the correlations. This pattern was consistent across scoring methods, and the observed coupling therefore cannot be interpreted as sharing of Reader–Self-specific affective processing.

At present, we have re-analyzed behavioral coupling under alternative scoring for 4 of the 8 models. Under summed sequence log-likelihood scoring, positive correlations were observed for Valence/Arousal/Dominance in each model, but results after controlling for Writer vary across models and axes. We therefore do not claim that robustness has been established across all models.

For the V3 Gate, we also compared 12 scoring methods on Qwen2.5-1.5B-Instruct. Under every method, both Valence and Arousal were NO_GO, and the pass/fail outcome of each criterion did not change. In a separate analysis of 96 threshold settings, no setting yielded GO. However, these analyses are post hoc, and we have not re-estimated direction vectors for each alternative score or evaluated free generation.

In the revised version, we will explicitly describe the mathematical properties of the scoring procedure and the resulting flattening, and add the verified alternative-scoring results. We will also report effect sizes not only on the absolute scale but also relative to the natural Clinical–Neutral changes. We retain the main-analysis results, but make their interpretation conditional on the measurement procedure.

---

## W3. Confounding of behavioral coupling with emotion category

Following the reviewer's comment, we conducted post-hoc analyses controlling for emotion category and domain.

Across Valence/Arousal for all 8 models, partial correlations controlling for emotion category ranged from 0.543 to 0.927, and partial correlations controlling for the 48 emotion-category × domain cells ranged from 0.483 to 0.940; in all cases, the lower bound of the 95% confidence interval exceeded zero. Thus, the observed coupling cannot be fully explained by these categorical variables alone.

On the other hand, controlling for Writer changes reduced the Reader–Self partial correlations to −0.153 to 0.432. Moreover, Reader and Self ratings were highly correlated even on Neutral stimuli alone, and randomly re-pairing Clinical and Neutral stimuli barely changed the correlation.

Additional analyses adjusting for word-count differences produced only small changes in the correlations; the main reduction came from controlling for Writer. However, we cannot fully rule out confounds arising from stimulus length or semantic content.

Taken together, we interpret the originally strong Reader–Self coupling as containing a large task-nonspecific response component to the common stimuli. That the correlation persists after controlling for emotion category does not directly support the existence of shared affective processing.

In the revised version, we will position this result as descriptive covariation and add the Writer-controlled and task-nonspecificity analyses.

---

## W4. Representational alignment and cross-task causal transfer

Following the reviewer's comment, we re-examined the failure of direct transfer.

For Qwen Base Valence, the direct Reader-to-Self decoding $R^2$ was −52.9, which improved to approximately −4.7 after task-specific standardization. Furthermore, Table 19 in the submitted version selected layers post hoc based on the alignment improvement; when we re-evaluated at layers selected based on Reader decoding performance, the corresponding value changed from −9.6 to −2.8. Thus, the large negative $R^2$ values reflect offset/scale mismatches and limited generalization of the probes.

On the other hand, because E4 injects Clinical–Neutral difference vectors, mean offsets between tasks cancel by construction. Across the 8 models, the cosine similarity between the injected Reader-derived difference and Self's own difference was 0.571–0.957 for matched stimuli and 0.069–0.143 for random stimuli.

However, a more important limitation is that even the within-task positive control, Self→Self injection, produced effects only on the order of $10^{-3}$. Therefore, the current intervention sites and measurement procedure are insufficient to determine cross-task causal interchangeability.

Accordingly, we do not treat the negative result of E4 as evidence for the absence of a shared mechanism, but position it as an inconclusive result. In the revised version, we will withdraw the strong interpretation that the results support an intermediate mechanism. Aligned absolute-state replacement and its validation with a positive control have not been performed, and we will state them explicitly as future work.

---

## W5. Intervention site and direction estimation for the Gate

As the reviewer points out, the site used for the Gate differs from the sites where stronger effects were observed in subsequent exploratory analyses.

The Gate intervention site was L14 (relative depth 0.519) at prompt_end, which was fixed as the code default prior to the subsequent exploratory maps. However, it was not an externally pre-registered site.

In addition, RQ1 uses an encoding direction (predicting hidden representations from Reader ratings), whereas RQ2 uses a decoding direction (predicting Reader ratings from hidden representations), and we have not verified that the two coincide.

In all-layer interventions using a subset of the independent Discovery data, the maximum effect at prompt_end was 0.0055. Larger effects were instead observed at pre_V/pre_A, immediately before the rating tokens, at relative depths of approximately 0.74–0.78. However, the latter results were obtained on the data used for exploration and are subject to limitations: a sample size of 15 and no random control.

Therefore, the failure of the Gate does not allow us to conclude that no robust causal effect exists at other intervention sites or under other direction-estimation methods.

In the revised version, we will restrict the conclusion of the Gate to the statement that "the criteria were not met for the specified site, direction-estimation method, and intervention procedure."

---

## W6. Missing Appendix Q and teacher forcing

We apologize for the missing quantitative results table. All estimates have been preserved, and we will restore them in Appendix Q of the revised version.

For Qwen2.5-1.5B-Instruct, L14, prompt_end, and 58 test stimuli, the main results are as follows (Valence / Arousal; 95% confidence intervals in brackets):

- **Sufficiency:** 0.00129 [0.00043, 0.00212] / 0.00017 [−0.00005, 0.00039]
- **Specificity:** −0.00147 [−0.00248, −0.00044] / −0.00011 [−0.00042, 0.00022]
- **Endogenous attenuation ratio:** −0.0075 [−0.0366, 0.0216] / 0.0082 [0.0013, 0.0162]
- **Topic TVD:** 0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045]

Under the prespecified criteria, both axes were NO_GO. The revised version will include the threshold, confidence interval, and pass/fail outcome for each metric, as well as the related attenuation results.

We also agree with the comment on teacher forcing. Up to pre_V, the primary evaluation position for Valence, the prefix is shared across all candidates, but Arousal and later generation stages depend on fixed preceding tokens.

In addition, the "stage-position invariance" used in the submitted version verified the consistency of token positions, not the temporal robustness of the generation process.

In the revised version, we will restrict these results to exploratory findings under a fixed JSON response format. We will explicitly state that reproducibility under free generation or different candidate sequences has not been verified, and we will also correct the erroneous table references.

---

## W7. Application to practical guardrails

We agree with the reviewer. This study does not demonstrate an intervention that selectively suppresses self-referential expression while preserving Reader Prediction.

Moreover, the evaluation is limited to a numerical rating format, two datasets, and models with 1–1.5B parameters. Generalization to natural dialogue and larger models has not been verified.

In the revised version, we will withdraw the claim that the study "provides a mechanistic basis" for selective psychological guardrails, and instead position our results as exploratory findings that motivate future evaluation.

---

The main contribution of this study is that it separately evaluates behavioral coupling, decodability of internal information, and causal utilization. We will revise the Abstract, Discussion, and Conclusion so as not to make claims about these relationships that go beyond the evidence obtained.
