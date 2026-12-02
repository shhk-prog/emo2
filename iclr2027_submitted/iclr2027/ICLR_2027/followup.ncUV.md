# Follow-up Response to Reviewer ncUV

Dear Reviewer ncUV,

We would like to thank you again for your careful review and for your important comments on the organization, exposition, and positioning of the paper.

In our response of November 14, we committed to revisions regarding the definitions of key terms, the addition of figures and tables, the motivation for the Base–Instruct comparison, the explanation of novelty, and the term "Self-Report." We have since incorporated these into the revised manuscript. Below, we report how each point has been addressed.

---

## W1. Figures/tables and clarification of key terms

We added to the main text a table summarizing the main results, a scatter plot of Reader–Self changes, and a figure showing layer-wise decodability and causal intervention-effect profiles.

We also added explicit operational definitions of the following key concepts to the Methods section:

- **Causally Interchangeable Code:** Injecting a difference representation obtained from one task into the other produces an output change comparable to that produced by within-task injection.
- **Erasure:** Decodability of affect-relevant information is lost after post-training.
- **Uniform Relocation:** The peak of information or causal effects shifts uniformly toward deeper layers.
- **Reader–Self Separation:** Representational sharing between the two tasks decreases.
- **Recoverable Bottleneck:** Transplanting Base-derived representations restores the altered rating distribution.

The operational definitions can now be found in the main text, and the detailed evaluation procedure for each hypothesis is described in the appendix.

For the four-stage experimental framework, the main text now explains the purpose of each stage and how the stages relate to one another. However, deviating from the figure placement planned in our November 14 response, we placed the overview figure and additional detailed results in the appendix to meet the page limit for the main text. The main text includes explicit references to the corresponding sections.

For the V2 results, we state explicitly that affect-relevant information can remain decodable in Instruct models, but that the degree to which it does so varies across models and affective axes. In particular, decodability decreased for Qwen Valence, and we do not claim that the information is retained to the same degree in all models.

---

## W2. Limitations of datasets, task format, and model scale

This study covers two datasets (EmoBank and AIPsy-Affect), a numerical affective rating task, and 1–1.5B-scale models from four model families.

We state these constraints in the Limitations section, noting that generalization to natural dialogue, different affective situations, other task formats, and larger models has not been established.

We have not conducted full scale-extension experiments, and we do not treat incomplete auxiliary analyses as empirical results.

---

## W3. Motivation and results of the Base–Instruct comparison

We added to the Introduction the observation that served as the starting point for the comparison.

On EmoBank, the proportion of Self ratings concentrated on the fully neutral value (5, 5, 5) was 41.4% for Qwen Instruct and 76.9% for OLMo Instruct, compared with approximately 0–1.5% for the Base models and 0% for Llama and Gemma Instruct.

This phenomenon is therefore not common to all Instruct models.

This output-level change alone cannot distinguish whether affect-relevant information itself was lost, or whether its representation, readout, or utilization changed. We therefore formulated the competing hypotheses of Erasure, Uniform Relocation, Reader–Self Separation, and Recoverable Bottleneck, and examined them through analyses of internal representations and causal interventions.

The results did not support simple explanations such as uniform information loss or uniform deeper relocation. However, we have not fully characterized the mechanisms that give rise to Base–Instruct differences, nor have we independently identified the causal effect of post-training itself.

These qualifications are reflected in the Results and Discussion sections.

---

## Q1. Novelty of this study and differences from prior work

The distinguishing feature of this study is that, for the same stimuli, we independently elicit Reader Prediction and Self-Report by changing only the perspective of the instruction, and compare their relationship at three levels: behavior, internal representation, and causal intervention.

Whereas prior work has examined the decoding of affect-relevant representations and self-referential outputs, this study directly examines the correspondence between predicting others' affect and self-referential rating, as well as cross-task causal interchangeability.

However, our additional control analyses revealed that the strong Reader–Self correlation contains a large task-nonspecific component.

Accordingly, we do not present the contribution of this study as "proof of a shared affective mechanism." Rather, we position it as showing that behavioral covariation, decodability of affect-relevant information, and causal utilization cannot be equated with one another and must each be evaluated independently.

We have stated this scope of novelty and the relationship to prior work in the Introduction and in the Related Work section of the appendix.

---

## Q2. The term "Self-Report" and its difference from role-play

As you point out, the term "Self-Report" may give the misleading impression that the model has subjective affective experience.

In the revised manuscript, we explicitly define Self-Report as **"self-referential affect rating,"** an operational name for the output format produced in response to an instruction requesting a self-referential affective rating.

This does not imply that the model has subjective emotions, consciousness, or privileged introspective access.

The Reader, Self, and Writer tasks use the same stimuli and response format, and only the instructed perspective is changed. The Self condition does not explicitly assign any particular persona.

However, the Self condition is also a conditioned prediction in which a particular perspective is assigned through the instruction. Because we did not run an independent role-play control, we do not claim to have demonstrated that it is fundamentally different from ordinary prediction or role-play.

This point is also stated in the Methods section.

---

As described above, we have incorporated the explanatory and organizational revisions promised in our November 14 response. At the same time, the limited experimental scope and the insufficiency of mechanistic evidence remain, and we do not consider improvements to the writing to have strengthened the scientific support for our claims.

We are grateful once again for your important comments, which helped us present the research question and the scope of our contribution more accurately.
