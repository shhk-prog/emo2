# Response to Reviewer ncUV

We thank the reviewer for the careful review and comments. The concerns regarding the organization of the paper, the motivation for the Base–Instruct comparison, the explanation of novelty, and the term "Self-Report" are important for accurately conveying the aims and results of this study. We respond to each point below.

---

## W1. Lack of figures/tables and unclear terminology

As the reviewer points out, in the submitted version the main results were concentrated in the appendix, and several concepts were not sufficiently defined. In particular, "Single Recoverable Bottleneck" was not given a clear operational definition.

In the revised version, we will organize the definitions of the key terms and the corresponding tests in the Methods section:

- **Causally Interchangeable Code:** Injecting a difference representation obtained from one task into another task produces an output change comparable to that produced by within-task injection.
- **Erasure:** Decodability of affect-relevant information is lost after post-training.
- **Uniform Relocation:** The peak of information or causal effects shifts uniformly toward deeper layers.
- **Reader–Self Separation:** Representational sharing between Reader and Self decreases.
- **Recoverable Bottleneck:** Transplanting Base model representations restores the altered rating distribution.

We will also add to the main text the four-stage experimental framework figure, the main scatter plots, layer-wise profiles, and a summary table of results. We will also reorganize the hypothesis labels so that they can be distinguished across analyses.

The sentence the reviewer quoted will be revised to: "Affect-relevant information remains decodable in Instruct models, whereas differences from Base models were observed in its representational structure, cross-task sharing, and causal utilization." However, a decrease in decodability was observed for Qwen Valence, and we do not claim that the information is retained to the same degree in all models.

---

## W2. Limited datasets and tasks

We agree with the reviewer. This study is limited to two datasets (EmoBank and AIPsy-Affect), a numerical rating task, and 1–1.5B-parameter models from four model families.

Therefore, generalization to different affective situations, natural dialogue, other task formats, and larger models has not been established.

In the revised version, we will state these constraints clearly in the Limitations section and will not treat incomplete scale-extension analyses as empirical results.

---

## W3. Motivation and results of the Base–Instruct comparison

We acknowledge that the motivation was insufficiently explained.

The starting observation was that, in some Instruct models, Self ratings concentrated on the fully neutral value (5, 5, 5). On EmoBank, this occurred for 41.4% of stimuli in Qwen Instruct and 76.9% in OLMo Instruct, compared with approximately 0–1.5% in the Base models and 0% in Llama Instruct and Gemma Instruct. This phenomenon is thus not common to all Instruct models.

This output-level change alone cannot distinguish whether affect-relevant information was lost, or whether the information remains but its representation, readout, or utilization has changed.

We therefore formulated the hypotheses of Erasure, Uniform Relocation, Reader–Self Separation, and Recoverable Bottleneck, and tested them using internal representations and causal interventions.

As a result, simple Erasure was not supported overall, although a decrease in decodability was observed for Qwen Valence. Uniform deeper relocation, a uniform decrease in Reader–Self sharing, and recovery through transplanting Base representations were also not supported. On the other hand, a change in the causal profile was observed for the task-dependent component of Valence ($q = 0.044$).

Therefore, the current results do not fully characterize the differences between the two mechanisms. Rather, they show that post-training-associated changes cannot be explained as simple information loss or uniform relocation.

In the revised version, we will restructure the motivation in the following order: the starting observation → competing explanations → the four hypotheses and their decision criteria → their relation to the central question of shared Reader–Self mechanisms.

---

## Q1. Novelty of this study

The novelty of this study lies in eliciting, for the same stimuli, the prediction of a human reader's affect and the model's affective rating about itself as independent tasks that differ only in the perspective of the instruction, and comparing their relationship at three levels: behavior, internal representation, and causal intervention.

In addition, through the Base–Instruct comparison, we examine post-training-associated changes in this relationship under conditions that minimize differences in prompt format.

Prior work has examined the relationship between affect-relevant internal representations and self-referential outputs, whereas this study directly targets the correspondence with predicting others' affect and the cross-task causal interchangeability.

However, our additional analyses revealed that the behavioral coupling, our main positive result, contains a large task-nonspecific component. Therefore, the contribution of this study is not to show that the two tasks share the same affective mechanism.

Rather, the contribution lies in showing, through controlled comparisons, that behavioral covariation, decodability of affective information, and causal utilization are distinct forms of evidence that cannot be equated with one another.

In the revised version, we will clarify the differences from related work and this more limited contribution in the Introduction and Related Work.

---

## Q2. The term "Self-Report" and its difference from role-play

We agree with the concern about anthropomorphizing language. In this study, Self-Report does not imply the existence of subjective experience; it refers to an operational task that asks the model for a self-referential affective rating.

The Reader, Self, and Writer tasks use the same stimuli and response format, and only the perspective of the instruction is changed. The Self condition does not explicitly instruct a persona or role-play; it directly asks the model to rate itself.

However, in the sense that the Self condition also assigns a particular perspective through the instruction, it is a conditioned prediction, and we cannot claim that it is fundamentally distinguishable from ordinary prediction or role-play. What we examined is the extent to which outputs and internal processing are shared across differences in the instructed perspective.

In the revised version, we will replace "Self-Report" where appropriate with "self-referential affect rating," a term that more clearly describes the output format. We will also make explicit the actual differences between the instructions in each experiment.

Because we did not run a separate control condition that instructs role-play, we do not claim to have experimentally tested this difference.
