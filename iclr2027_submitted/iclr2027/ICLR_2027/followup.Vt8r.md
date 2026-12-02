# Follow-up Response to Reviewer Vt8r

Dear Reviewer Vt8r,

Thank you for your additional comments of November 15.

We take seriously your assessment that the additional analyses have confirmed the importance of the original concerns rather than resolved them.

We do not consider the central technical issues, namely the detection power of the positive control, calibration of the Gate thresholds, causal transfer after alignment, and estimation of intervention directions that does not depend on the scoring procedure, to have been resolved by this revision.

At the same time, we have incorporated into the manuscript the verification results described in our previous responses, and clarified what was observed and what has not been established. Below, we focus on our responses to your additional comments.

---

## 1. Scoring-induced flattening and calibration of the Gate thresholds

As you point out, the softmax over mean token log-likelihoods substantially flattens the candidate distribution.

For Qwen Base with the 729-state space, the mean entropy was 6.590 nats, very close to the 6.592 nats of the uniform distribution. The revised manuscript states this property explicitly and treats the resulting values as a scoring-based candidate distribution rather than the model's natural generation distribution.

We also acknowledge that the V3 Gate Sufficiency threshold of 0.1 exceeded the target model's natural Clinical–Neutral displacement of 0.072 (Valence) and 0.085 (Arousal), and was therefore not properly calibrated to the measurement scale.

In the post-hoc threshold sensitivity analysis, all 96 decisions (24 settings × 2 runs × 2 axes) were NO_GO. Both axes were also NO_GO under 12 alternative scoring methods.

However, in these alternative-scoring analyses, the intervention direction was fixed to the direction estimated in the main analysis. We have neither re-estimated the direction for each scoring method nor calibrated the thresholds using an independent positive control.

Accordingly, we do not claim that these sensitivity analyses resolve the Gate calibration problem.

---

## 2. Detection power of the Self→Self positive control

We agree that this point is particularly important.

The effect size of within-task Self→Self interventions had a median of $5.4 \times 10^{-4}$ and a range of $6 \times 10^{-5}$ to $2.7 \times 10^{-3}$.

This result alone cannot show that the current intervention procedure and measurement method have sufficient sensitivity to detect cross-task causal transfer.

We have also disclosed in the appendix the previously saved additional evaluation G2, but $\Delta\beta$ was −0.0059 [95% CI: −0.0317, 0.0259] for Valence and 0.0005 [−0.0071, 0.0072] for Arousal, with the confidence intervals including zero on both axes.

G2 also did not establish a valid positive control.

Therefore, we do not interpret the failure of E4 as evidence for the absence of a shared mechanism, and we have also withdrawn our previous claim that the results "support an intermediate mechanism between shared and independent mechanisms."

At present, our conclusion is limited to the statement that cross-task causal interchangeability could not be determined under the specified intervention site and measurement procedure.

---

## 3. Behavioral coupling after controlling for Writer

Your observation that the Reader–Self correlation drops substantially when controlling for Writer bears directly on the interpretation of what was originally our main positive result.

In the main analysis, the partial correlations after controlling for Writer were −0.153 to 0.432, and in 2 of 16 conditions the 95% confidence interval included zero.

In addition, the control analysis with shuffled Clinical–Neutral pairs did not sufficiently demonstrate an advantage specific to the original stimulus pairing.

Therefore, the revised manuscript does not treat the Reader–Self relationship as evidence of shared affect-specific computation. Instead, we position it as descriptive behavioral covariation that contains a large task-nonspecific response component to the common stimuli.

---

## 4. Alternative scoring and free generation

We report alternative-scoring results only for the formally adopted analyses of 4 of the 8 models.

Under summed sequence log-likelihood scoring, the Reader–Self change correlations are positive, whereas under mode-based scoring the correlations drop substantially and are undefined in some conditions.

We therefore do not claim that "the conclusions are robust regardless of the scoring method."

We also examined correspondence with free generation in the additional evaluation G4, but the results are not conclusive.

We currently cannot show that the layer- and generation-position-dependent effects observed on the fixed teacher-forced JSON response also hold under free generation or in natural dialogue.

---

## 5. Causal transfer after alignment and coordinate misalignment

It remains possible that coordinate misalignment between tasks, offsets, and off-manifold interventions contributed to the failure of causal transfer.

The existing standardization and Procrustes alignment analyses can explain part of the extremely low $R^2$ of direct cross-decoding.

However, these analyses did not apply an independently learned alignment to actual causal interventions and test its effect.

We have not conducted experiments combining causal transfer after learning an alignment on the Discovery split, absolute-state replacement with offset correction, and a positive control with sufficient sensitivity.

Accordingly, we have also withdrawn the strong claim that coordinate misalignment is not the cause.

---

## 6. H1 replication criterion and layer localization

We state explicitly that the signed H1 criterion was introduced post hoc, after the results for the other families had been examined.

Under the original unsigned criterion, none of the other three families passed.

Under the post-hoc signed criterion, Llama and OLMo passed for Valence, but the causal peaks of both models are located at layer 0, which is qualitatively different from the peak around relative depths of 0.74–0.78 observed in Qwen.

In addition, a re-run of Qwen yielded a similar maximum effect size, but the layer of the maximum did not match.

Therefore, we do not claim that the depth-wise dissociation observed in Qwen was replicated in the other families. At present, we treat it as an exploratory observation in Qwen.

---

## 7. Revised conclusions and open issues

In light of the above, we revised the Abstract, the main results table, the Discussion, the Limitations, and the Conclusion.

The revised conclusion is that behavioral covariation was observed between Reader Prediction and Self-Report, and affect-relevant information could be decoded from both tasks, but a common causal mechanism cannot be established from these facts alone.

We also have not demonstrated cross-task causal interchangeability, robust causal control over Self-Report, or practical application to psychological guardrails.

The following issues you raised remain unresolved:

- Establishing a positive control with sufficient detection power
- Calibrating the Gate thresholds on independent data
- Verifying cross-task causal transfer after alignment
- Re-estimating intervention directions for each alternative scoring method
- Generalization to free generation and to larger models

What this revision has improved is mainly the verifiability of the results, the disclosure of measurement limitations, and the scope of our scientific claims.

We have not resolved the original concerns with new positive causal evidence.

On that basis, we have limited the contribution of this study to evaluating the distinct levels of evidence of behavioral covariation, decodability from representations, and causal utilization separately.

Your additional comments of November 15 were important in clarifying which conclusions can and cannot be drawn from the current evidence. We are grateful once again for your candid and specific feedback.
