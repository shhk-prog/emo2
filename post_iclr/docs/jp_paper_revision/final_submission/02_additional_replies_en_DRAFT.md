# 追加返信の英文案（最終案。未投稿。著者が確認して投稿する）

Written for: OpenReview に追加返信を投稿する著者。原稿の翻訳ではない。日本語案は `01_reviewer_response_status.md` §2・§3。原文（`iclr2027/ICLR_2027/review2.md`）と照合済み。Claude Code は投稿しない。
投稿先: Vt8r＝11-15 07:58 のコメントへの返信。56jh＝自分たちの回答（W2〜W5 のスレッド）への返信。ncUV＝追加返信なし。
文字数制限は未確認（公式は語数の制限ありとのみ記載）。各 約 1,600〜1,900 字。長ければ Part で分割。新しい実験を実施した表現なし。元の実験の GPU の型番は書いていない。

---

## Vt8r への追加返信

Thank you for the careful follow-up. We agree that our additional analyses mostly confirm the limits of the measurement rather than resolve them. This reply contains no new experiments; it uses only stored results, and it also corrects two statements in our earlier reply.

**Scoring and gate.** We agree that the near-uniform entropy (6.590 vs. 6.592 nats) and the sufficiency threshold of 0.1, which exceeded the natural displacement (0.072/0.085), indicate that the threshold was poorly calibrated relative to the observed natural displacement; this contributes to how the NO_GO should be interpreted. We also agree that the alternative-scoring checks leave the directions un-re-estimated and cover only 4 of 8 models for behavioral coupling; the revision will separate verified from unverified scope.

**Self→Self positive control (with a numerical correction).** We wrote that within-task effects were "on the order of 10^-3". More precisely, the median absolute effect over 16 conditions (8 models × Valence/Arousal, at the primary layer of Table 22) is 5.4e-4, with a range of 6e-5 to 2.7e-3 (at most 1e-4 for Qwen Base). We agree that this does not show that our setup can detect cross-task transfer at this site, so the cross-task negatives are indeterminate: we treat them as evidence neither for nor against a shared causal mechanism.

**Writer control and claims.** We agree that the Writer-controlled partial correlations (0.09–0.47, some CIs including zero) weaken the behavioral result; the revision will present it as descriptive covariation with a large task-non-specific component. The depth dissociation will be reported as a Qwen-only finding, since the sign-adjusted H1 criterion was introduced after seeing the other families' results and was not met under the criterion printed in Appendix P.49.

**What is missing.** A working positive control, causal transfer after alignment, and re-estimated directions have not been done, and we do not present new results for them here. The revision will list them as limitations and narrow the claims to what the current measurements support: behavioral covariation, decodability, and a gate that was not met under the specified site, method and scoring.

**Corrections to our earlier reply.** (i) "All candidates have equal token length" was verified with the tokenizer only for the Behavioral, V2 and V3 prompts and candidates (8 models, 106,560 prompts), not for the V1 scripts. (ii) The V1 relative effect range is 0.039–0.328, not 0.329.

---

## 56jh への訂正返信

We correct the following points in our earlier replies. They are corrections based on stored results, not new experiments (the re-runs mentioned for W5 repeat the same analysis).

**W2 (candidate length).** We wrote that we verified equal candidate token length within each model and candidate space. This was verified with the tokenizer only for the Behavioral, V2 and V3 prompts and candidates (8 models, 106,560 prompts); it has not been verified for the V1 scripts, where we do not assert it.

**W4 (Self→Self).** The within-task Self→Self effect is not "on the order of 10^-3": the median absolute effect over 16 conditions (8 models × Valence/Arousal) is 5.4e-4, with a range of 6e-5 to 2.7e-3 (at most 1e-4 for Qwen Base). Causal transfer after alignment remains untested; we claim neither improvement nor failure.

**W5 (gate-site analysis).** "A subset of the independent Discovery data" was inaccurate. The decoding direction was estimated on the 96 Discovery pairs (disjoint from the Confirmation pairs), and the 16 stimuli into which it was injected were selected from the same 96 pairs, so the evaluation is not independent of the direction estimate; the 15 stimuli of the RQ2 maps are a different selection. The maximum effect of 0.0055 at prompt_end (layer 3) is from the original run. Re-running the same analysis (same commit, model revision, seed and data) gave 0.0053 (layer 3) in one run and 0.0055 (layer 6) in an earlier run; the 28-layer profiles differ from the original (maximum absolute difference about 0.0019 and 0.0015). We treat the 0.0053 run as the additional check, a choice made after seeing both results; the cause of the differences is not identified, and we have not individually confirmed which GPU the original run used.

**W3 (shuffle control).** "Barely changed the correlation" was inaccurate: after re-pairing, the correlation was 0.60–0.94 and lower than the matched correlation in 4 of 16 conditions (difference −0.17 to +0.03).
