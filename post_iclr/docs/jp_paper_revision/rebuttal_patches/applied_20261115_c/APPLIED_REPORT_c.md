# `rebuttal_draft.md` 324 行後半の訂正の適用記録（2026-11-15、Intent 261114-jp-paper-revision）

承認（人の指示 d3ee4328）に基づき、`docs/rebuttal_iclr2027/rebuttal_draft.md` の **324 行の最後の 1 文だけ**を置き換えた。925 行は保留のため変更していない。`review.md`・英語版・他 Intent は変更していない。

- **G2 側の競合確認（適用直前）**: G2 担当（emo2-21）が、前回の確認後も 2 ファイルを編集しておらず、今も触れておらず、数分以内の予定もなく、置き換えは問題ない、と回答。SHA-256 は直前の記録値（`51f11908…`）と一致。
- **修正前**: 『他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度。』
- **修正後**: 『他の 3 family（Llama 3.2・Gemma 3・OLMo 2 の Instruct）の H2（decoding 方向、prompt_end、各 25 件）の Sufficiency の傾き（用量 α に対するシフトの OLS 傾き）は、6 条件（3 family×Valence・Arousal）で絶対値が 4.3×10⁻⁵〜3.2×10⁻³（中央値は約 1.0×10⁻³）。95% CI が 0 を含まないのは Llama の 2 条件（Valence 0.0032、Arousal 0.0018）だけで、残り 4 条件は 0 を含む。傾きは用量あたりの値で、Qwen の 0.0055（α=1.0 の全層の最大シフト）とは量が異なるため、直接は比較しない。』
- **根拠**: `v3/results/raw/v3_confirmatory_replication_{llama,gemma,olmo}.json` の `results.h2_sufficiency`（各 25 件）。6 条件の値・CI は `rebuttal_324_925_review.md` の表。
- **保存物**（`rebuttal_patches/applied_20261115_c/`）: `rebuttal_draft.md.before_c`（適用前の原本）、`rebuttal_draft.md.diff_c`（差分: 1 行の置換）、`sha256_after_c.txt`（`7bf59fe5…`）。行数 1,421 のまま。
- **925 行**: 変更していない（『about 1e-3』のまま。保留）。324 行の前半（96 ペアで方向推定、16 件に注入、in-sample の明記）は前回適用済み。
- **残る不整合**: 925 行の『about 1e-3』、および 40・234・391 行の同種の記述。
