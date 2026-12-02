# Follow-up Response to Reviewer 56jh

Dear Reviewer 56jh,

We would like to thank you again for your careful review and constructive comments.

In our response of November 14, we described the results of additional analyses and our plans for revising the manuscript. We have since incorporated these into the revised manuscript and checked the consistency of the numbers, figures/tables, and conclusions. Below, we report how each of your comments has been addressed.

---

## W1. Addition and placement of figures

We added to the main text a scatter plot comparing Reader–Self changes and a figure showing layer-wise decodability and causal intervention-effect profiles. We also added a table summarizing the main results of the four experimental stages.

We have also prepared the four-stage experimental framework figure and the V3 causal displacement map across layers and generation stages. However, deviating partly from the placement planned in our November 14 response, we placed these detailed figures in the appendix in order to stay within the 10-page limit for the main text. The main text explains the relationships among the experimental stages and includes explicit references to the corresponding figures.

---

## W2. Estimation of output probabilities and validity of the scoring procedure

As you point out, the values obtained by applying a softmax to the mean token log-likelihoods of the candidates are not the model's conditional probability distribution over naturally generated JSON responses.

In the revised manuscript, we explicitly refer to this as a "scoring-based candidate distribution." We also explain that, when candidates have equal token length, a unit-temperature softmax over mean log-likelihoods is equivalent to applying a temperature equal to the candidate length to summed sequence log-likelihoods. We also note the limitations of our verification of candidate lengths.

We also quantified the flattening caused by this scoring procedure. For Qwen Base with the 729-state space, the mean entropy of the candidate distribution was 6.590 nats, very close to the 6.592 nats of the uniform distribution.

For Qwen Base, the Reader–Self change correlations (Valence/Arousal) were 0.809/0.866 in the main analysis, 0.880/0.911 under summed sequence log-likelihood scoring, and 0.441/0.442 under mode-based scoring. The sign was preserved, but the magnitude of the correlation depends on the scoring method.

In the revised manuscript, we report the formally adopted alternative-scoring analyses only for 4 of the 8 models, and we do not claim robustness across all models or all scoring methods.

For the V3 Gate, we report that all 96 decisions, obtained by evaluating 24 threshold settings over 2 runs and 2 axes, were NO_GO, and that both axes were also NO_GO under 12 alternative scoring methods. However, these are post-hoc sensitivity analyses, and the intervention direction was not re-estimated for each alternative score.

Furthermore, as promised in our November 14 response, we report not only the absolute intervention effects but also their ratios relative to the natural Clinical–Neutral displacement. For V1, the median relative ratio was 0.039–0.328; for the V3 Gate Sufficiency point estimate, it was 1.8% (Valence) and 0.2% (Arousal) of the natural displacement. Because V1 and V3 use different candidate spaces, we do not directly compare their absolute effect sizes.

While these analyses have clarified the measurement constraints, we do not consider the issues of scoring-induced flattening and threshold calibration to have been resolved.

---

## W3. Behavioral coupling and confounding by emotion category and other factors

We incorporated into the main text and appendix additional analyses that account for emotion category, domain, Writer changes, and the pairing of stimuli.

Partial correlations controlling for emotion category were 0.543–0.927, and those controlling for emotion category × domain were 0.483–0.940. On the other hand, controlling for Writer changes reduced the Reader–Self partial correlations to −0.153–0.432, and in 2 of 16 conditions the 95% confidence interval included zero.

In addition, in the Clinical–Neutral pair-shuffling control, we could not confirm that the correlation under the original pairing was consistently higher.

Accordingly, we do not interpret the strong Reader–Self correlation as evidence of shared affect-specific processing, and have repositioned it as "descriptive behavioral covariation" that includes a task-nonspecific response component to the common stimuli.

---

## W4. Representational misalignment and cross-task causal transfer

For Qwen Base Valence, the direct Reader-to-Self cross-decoding $R^2$ was approximately −52.9, which improved to approximately −4.7 after task-specific standardization. The large negative $R^2$ values may be affected by offsets and scale differences between tasks.

We also state explicitly that, while mean offsets cancel in the Clinical–Neutral difference vectors used in E4, the effects of coordinate-system misalignment and off-manifold interventions cannot be ruled out.

Most importantly, even the within-task Self→Self positive control produced small effects: the median effect size was $5.4 \times 10^{-4}$, with a range of $6 \times 10^{-5}$ to $2.7 \times 10^{-3}$.

Therefore, the current procedure cannot be said to have determined cross-task causal interchangeability with sufficient sensitivity. We have withdrawn the strong interpretations that the V1 results support the absence of a shared mechanism or the existence of an intermediate mechanism, and have instead characterized them as "inconclusive."

Causal transfer after learning an alignment on the Discovery split, and absolute-state replacement with offset correction, have not been performed and are described as future work.

---

## W5. Intervention site and direction estimation for the State Induction Gate

We state explicitly that the Gate intervention site was L14 (relative depth 0.519) at prompt_end. This site was the code default prior to the exploratory layer-wise analyses, but it was not externally pre-registered.

We also note that the RQ1 encoding direction and the RQ2 decoding direction are estimated by different methods, and that we have not verified that they coincide.

In the exploratory analyses, relatively large effects were observed at the later generation positions pre_V/pre_A, around relative depths of 0.74–0.78. However, because the number of samples is small and no random control was included, we do not treat these as confirmatory results.

Therefore, the Gate's NO_GO means that the criteria were not met under the specified intervention site, direction-estimation method, intervention procedure, and decision criteria. We do not conclude that causal control is impossible at other sites or with other methods.

---

## W6. Quantitative results in Appendix Q and teacher forcing

We restored the missing quantitative Gate results in Appendix Q, reporting point estimates, 95% confidence intervals, decision thresholds, and pass/fail outcomes for Sufficiency, Specificity, Endogenous Attenuation Ratio, and Topic TVD.

We also disclosed in the appendix the results of previously saved additional evaluations: G2 (positive control), G3 (Gate re-evaluation with a new site-selection procedure), and G4 (free-generation evaluation).

None of these additional evaluations is conclusive. In particular, in G2 the confidence intervals included zero on both axes, and we were unable to establish a positive control with sufficient detection sensitivity.

We also state explicitly that the generation-stage analyses depend on the teacher-forced trajectory of a fixed neutral JSON response. The observed position-dependent effects do not demonstrate the same causal structure under free generation or in natural dialogue.

---

## W7. Application to psychological guardrails

We have withdrawn the claim that this study "provides a mechanistic basis" for selective psychological guardrails.

The present experiments are limited to a numerical rating task, two datasets, and models at the 1–1.5B scale. We have not demonstrated an intervention that selectively suppresses self-referential affective expression while preserving Reader Prediction performance.

In the revised manuscript, we have limited the contribution of this study to evaluating behavioral covariation, decodability from internal representations, and causal utilization as separate levels of evidence.

---

With these changes, we have incorporated the revision plan described on November 14 into the manuscript and distinguished the evidence obtained from the remaining open issues. The detection power of the positive control, causal transfer after alignment, and generalization to free generation remain open problems.

We are grateful once again for the opportunity to clarify these important issues.
