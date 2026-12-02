# 保留の数値（FR4.5、保留の置き場所はこの 1 か所）

研究上の状態: **暫定改訂版完成・最終検証未了**（維持）
区分: 「新規」はこの作業で本文に入れた数値、「既存・確認済み」は記録の場所を確かめて照合できたもの、「既存・未特定」は本文にあるが記録の場所を特定できていないもの、「保留」は本文に入れず、対応表から参照するもの。G2–G5 の値は含めない（`parallel_author_work.md`）。

## 1. この作業で本文に入れた新しい数値（新規）

| 数値 | 本文の位置（現行） | 記録の場所（results/） | 照合 | 状態 |
|---|---|---|---|---|
| 閾値の組を変えた判定 96 件（2 回の実行 × 2 軸 × 24 行）がすべて NO_GO | §4.4 V3（Gate の事後の感度分析の段落、赤字） | `results/rebuttal/r1_v3_gate/20261112T082041Z_bb1560c_b9bc01dc_6004e733/threshold_sensitivity.csv`（96 行を数え、`decision` の値が全件 NO_GO） | 集計ファイルの行を数えて確認（一次データの再計算ではない） | 集計値との照合のみ（この記録の時点で行の集計を確認） |
| 採点方式 12 通り（主解析 mean_softmax を含む）の Gate 判定がすべて NO_GO | 同上 | `results/rebuttal/g1_scoring/g1b_post_qwen_001/gate_decisions.csv`（12 行、`decision_valence`・`decision_arousal`・`decision` の全件が NO_GO） | 同上 | 集計値との照合のみ |
| 自然な Clinical--Neutral 変位 0.072（Valence）、0.085（Arousal） | 同上 | `threshold_sensitivity.csv` の `natural_shift`（0.07218、0.08510） | 同上 | 集計値との照合のみ |

## 2. 本文にあるが、記録の場所を特定できていない数値（既存・未特定）

| 数値 | 本文の位置（現行） | 状況 | 次の作業 |
|---|---|---|---|
| 直接交差デコードの R²「約 −52.9 → 約 −4.7」（Qwen Base、Valence） | §4.2 V1（赤字段落） | `results/` の全体を `52.9` で検索したが該当なし（`r5_v1_alignment/table19_reproduction_check.csv` は未照合）。根拠の特定は未了（`verification_status.md` の U-2） | 著者または Step 13 で、一次データの再計算、または記録の場所の特定。特定できなければ「未検証」と本文に明記（現行の数値は本文に残し、状態を記録） |
| Table 19 の再評価値「−9.6 → −2.8」 | 本文には書いていない（付録の候補。`review.md` の回答にのみある） | 未照合 | 本文に入れない。付録に入れる場合は、`r5_v1_alignment/table19_reproduction_check.csv` で確認してから |
| Reader–Self の変化量の相関（0.809/0.866、系列対数尤度の総和 0.880/0.911、最頻値 0.441/0.442） | §4.1 Behavioral（赤字の感度分析） | 候補: `results/rebuttal/r2_behavioral_coupling/`、`g1_scoring/`。照合は未了 | Step 13 で照合し、状態を確定 |
| 偏相関 0.543–0.927、0.483–0.940、Writer 統制後 −0.153〜0.432、入れ替え後の差 −0.169〜+0.028 | §4.1 Behavioral | `r2_behavioral_coupling/r2_long.csv` に対応する列がある（`matched_minus_shuffle_null_mean` の記述） | Step 13 で照合（本作業では未照合） |
| 41.4%、76.9%（(5,5,5) の出力割合） | §1 はじめに、本文の出発点の段落 | 候補: `results/rebuttal/r5_v1_alignment/` の CSV に 41.4 が現れるが、出力割合の集計ファイルとしては未確認 | Step 13 で照合 |
| 6.590 nat と 6.592 nat（平均エントロピーと一様分布） | §2.3 出力測定（赤字段落） | 特定済み: `results/rebuttal/g1_scoring/g1_post_qwen_base_003/variant_summary.csv` の `entropy_mean`（mean_softmax、writer・reader・self の 3 行。6.5903、6.5902、6.5903）と `entropy_max_possible`（6.5917） | 集計値との照合のみ（一次データの候補分布からは未再計算） | 集計値との照合のみ |
| トークン長の同一性（106,560 プロンプト） | §2.3 出力測定（赤字段落） | 集計の記録は無い（トークナイザによる確認の記録のみ） | 未検証として記録（本文は「報告する」と書いた） |
| 陽性対照の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³ | §3 V1 の赤字段落、§6 限界 | 特定済み: `results/rebuttal/r6_corrections/20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0/table22_e4_primary.csv`（`self_to_self`、16 条件） | 集計値との照合のみ（16 条件の値の中央値を未再計算） |
| Gate 付録 Q の推定値（0.00129 [0.00043, 0.00212] など） | 付録 Q | 特定済み: `results/rebuttal/r1_v3_gate/20261112T082041Z_bb1560c_b9bc01dc_6004e733/gate_table_appendix_q.tex` | 集計値との照合のみ（表と記録の照合は Step 13） |
| Gate の自然変位に対する直接 V1 の比（0.039–0.328）と Gate の 1.8%、0.2% | 付録（Q の周辺） | 候補: `r4_v1_natural_shift/` | Step 13 で照合 |
| 陽性対照の Cosine（対応 0.571–0.957、ランダム 0.069–0.143）と Mahalanobis 診断（34%、67%、69–92%） | 付録（E4 の補足） | 候補: `r5_v1_alignment/e4_injection_mahalanobis.csv`、`e4_decomposition.csv` | Step 13 で照合（本作業では未照合） |
| V3 RQ3 の A・B・C（0.0055、0.0055、0.0053） | §4.4 V3 と §5 限界（赤字） | 記録の場所が `results/` の外（`docs/jp_paper_revision/gpu_verification_runs/`）。`rerun_judgement.md` を参照 | 著者が判定（`rerun_judgement.md`） |

## 3. 保留（本文に入れず、対応表から参照する）

| 項目 | 理由 | 対応表での扱い |
|---|---|---|
| 8 モデル全体の代替スコア再解析（Vt8r-Q1） | 残り 4 モデルの正式な比較は未実施（新しい計算が必要） | `review_correspondence.md` で「保留」。本文は「4 モデルのみ」と明記 |
| 陽性対照の効果量の再推定、閾値の再設定（Vt8r-C1） | 新しい解析と実験が必要（GPU 実行は作業の範囲外） | 「保留」。本文の限界に未解決として明記 |
| 方向ベクトルの再推定（採点方式ごと）、自由生成の評価、整列後の絶対状態置換 | 未実施 | 本文の限界・Gate の段落で「未実施」と明記 |
| G2–G5 の値（G2 の `effect_size` V −0.0059、A 0.0005 など） | 著者が採用を確認していない | 含めない（`parallel_author_work.md`） |
