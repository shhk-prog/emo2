# implementation_plan: R2c と G1-b 後処理

## A. R2c（`scripts/rebuttal/r2c_wordcount_recomputed.py`）
- R2b の `analyze_model`・`assign_fdr`・`wide_table` を呼ぶだけで、解析式は複製しない。`word_count` 列を指標で差し替えた表を渡す。
- 指標: `words`（本文の空白区切り、主）、`chars`・`sentences`（補助）、`stored_word_count`（R2b 再現確認用）。
- bootstrap の添字は R2b と同じ（同じ seed・同じ乱数列）。したがって R2b との差は語数の定義の差だけである。
- 検証: `stored_word_count` は R2b の保存済み `r2b_long.csv` と全分析で 1e-9 以内、C0 は全指標で 1e-12 以内、本文は 8 モデルで同一。
- 出力: `results/rebuttal/r2c_wordcount_recomputed/<run_id>/`（新規のみ）。

## B. G1-b 後処理（`scripts/rebuttal/g1_postprocess_v3_gate.py`）
- 入力は G1-b 本番 run の `records.csv`・`raw_va.npz`・`raw_topic.npz`・`model_info.json`・`rq1_results.json`。
- Gate 指標は `run_real_state_induction` の定義に従い保存値から組み直す。CI は `compute_bootstrap_ci`、判定は `evaluate_go_no_go_gate` をそのまま呼ぶ。
- スコア変換は `scoring_variants` と G1 設定を再利用し、`mode_mean` と `sum_softmax_T<m>` を追加する。
- VA 空間と Topic 空間は別々の `n_candidate_tokens` で変換する。Topic 候補は 6〜7 トークンで長さが違う。
- 絶対閾値を維持した判定と、閾値の再較正（記述的）は別ファイルにして混同しない。
- 方向 d_V・d_A は主解析の mean-softmax で推定済みのものに固定し、この制約を出力に記録する。

## 変更しないもの
主解析コード、既存の results（R2b、G1 本番を含む）、`g1_rescore_v3_gate.py`、設定ファイル。

## C. GPU 本番前の最終準備（CPU のみ）
- `g1_rescore_v3_gate.py`: 実行環境（`collect_runtime_environment` を再利用）、実際の dtype・attention 実装（`from_pretrained` を素通しで包んで観測）、実行に使った Python ファイルの SHA-256 を `model_info.json` と manifest に保存。本番は GPU 前確認（失敗なら run を作らず終了コード 3）、`--run-id` 必須、構造チェック（VA 2182・Topic 174）。
- `g1_postprocess_v3_gate.py`: 構造チェック・Gate 閾値の同一性・環境/dtype/コード記録を hard check に追加。検証不合格は manifest status=`verification_failed`、非再現は終了コード 2 で明示。
- `configs/rebuttal_g1_scoring.yaml`: `v3_gate.expected_records` を追加（値は実データの分割と式で検算）。
- 変更しないもの: スコア計算・介入・Gate 閾値、`likelihood.py` / `run_rq1_state_induction.py` / `run_behavioral_aipsy.py`（未コミットの raw_recorder 追加は、それを除くと HEAD と AST が同一であることをテストで確認）。
