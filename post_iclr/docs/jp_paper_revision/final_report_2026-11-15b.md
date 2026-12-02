# 数値・修正履歴・査読回答の最終整合確認の報告（2026-11-15、Intent 261114-jp-paper-revision）

**論文の状態: 暫定改訂版完成・最終検証未了**（一次データの検証と、必要な著者判断が終わるまで維持）。

Written for: 論文の著者と、修正の経緯・数値の根拠を確認する第三者。

前の報告 `final_report_2026-11-15.md` の続き。英語版、`review.md`・`rebuttal_draft.md`、他 Intent は変更していない。GPU の再実行はしていない。

## 1. 検証済みの数値（水準別。詳細は `numeric_verification/numeric_verification_table.md`）

- **A（生出力 CSV から独立再計算）**: Reader–Self 相関（図 2）、偏相関（感情・48 セル・Writer）、入れ替え対照（0.60–0.94、差 −0.17〜+0.03、4/16）、(5,5,5) の集中率（EmoBank: Qwen Instruct 41.4%、OLMo Instruct 76.9%。AIPsy: OLMo Instruct の Writer 26.9%・Reader 42.1%・Self 30.2%）、補足 Table 15。偏相関の CI は近似再計算（16 条件すべてで下限 > 0）。
- **B（ペア単位の派生データ・保存配列から再計算）**: E3・E4、Self→Self（中央値 5.37×10⁻⁴、範囲 6.0×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下）、V1 の相対効果（0.03948〜0.32822 → 四捨五入で 0.039–0.328）、V3 マップのピーク、Gate の γ の点推定、0.0055。
- **C**: E1・E2 の R²、Gate の CI・S・AR・TVD、H1〜H4、代替スコアの値、語数差調整、補足 Table 25。**E（一次は未検証）**: E1・E2 の隠れ状態、V3 の標本ごとの値。

## 2. 実行時コードとの差異（詳細は `scoring_definition_verification.md`）

- 実行時の commit を特定した（manifest 99 件）: Behavioral `8326758`、V1 `cc8e76b`/`36521b3`/`6ce8318`/`8326758`、V2 `8326758` ほか、**V3 `6ce8318`**。全件の `sequence_likelihood_normalization` は `token_mean`。
- 採点関数は `8326758`・`cc8e76b`・`36521b3`・`9b9ec2b`・`f9b5139`・HEAD で**完全に同一**。V3 の `6ce8318` との差は、プロンプト末尾の空白を候補側へ移す正規化（`canonicalize_prompt_candidate_boundary`）だけで、V3 の chat プロンプトは末尾が改行（空白数 0。4 モデルのトークナイザで確認）のため**恒等**。
- 作業ツリー（未コミット +30 行）は、戻り値を変えない `raw_recorder`（G1 の再採点用）。
- `run_rq3_path_mediation.py` の実行時の版との差は、H1 の再現方向を固定するコードの追加のみ（Discovery の選択・方向推定・介入は同一）。
- 実行ログ `results/logs/production_v3_20260921_124547.log` を確認: RQ3 は 15:21〜15:29 に実行され、Discovery 96／Confirmation 96 に分割（ログに明記）。マップの 15 件もログにある。0.0055 の介入刺激 16 件はコード上の固定値で、ログには出ない。`n_intervention_samples: 192` は、データ全体の件数。

## 3. 修正が必要な採点定義（**未適用**。著者確認後）

- 実装: 候補トークンの対数確率の**合計を候補トークン数で割る（token-mean）**、温度 1.0 の softmax、EOS なし、`add_special_tokens=False`、パディング位置は集計しない（`likelihood.py` L584–606）。付録 C.8 の数式・査読回答と一致。
- **食い違い**: 本文 209 行『各候補の条件付き系列対数尤度（conditional sequence log-likelihood）』は長さ正規化に触れず、合計と読める。付録 2185・2182 行も同様。付録 2216 行の『長い候補が不利になるのを軽減する』は、全候補の長さが等しい（2226 行）ことと矛盾する説明。
- 修正案 S1〜S6（`scoring_definition_verification.md` §5）。数値・結論は変わらない。

## 4. 査読回答に適用すべき差分

- `rebuttal_correction_proposals.md`（査読者・指摘番号・ファイル・行・現在文・訂正文・数値根拠・影響範囲）と、適用できる差分 `rebuttal_patches/review.md.patch`（6 行）・`rebuttal_draft.md.patch`（21 行）。**コピー上で適用して確認済み。`review.md`・`rebuttal_draft.md` は未変更**（SHA-256 は作業の前後で同一。適用前に G2 側の確認が必要）。
- 56jh: W5（96 ペアと 16 件）、W2（0.329）、W3（入れ替え対照）、W4（Self→Self）。Vt8r: W1・Q1（0.329）、W2（Self→Self）、Q3（Self→Self の英文）。
- **ncUV への回答には、4 つの誤りのいずれも無い**（再確認: `review.md` 回答部と `rebuttal_draft.md` の ncUV の 4 つの節で、語句の検索と数値の照合を実施。草案の AIPsy の 26.9・30.2・42.1% は生出力から再現）。

## 5. 確認できない数値と追加実験計画（**未実行。計画の提示と承認が必要**）

`final_report_2026-11-15.md` §4.2 の 7 項目（E1・E2 の隠れ状態の保存、Gate の標本ごとの shift、H1〜H4 のプロファイル、0.0055 の介入刺激 ID、代替スコアの標本ごとの値、候補分布、実行時の版での再計算）。追加の確認事項: 0.329 の出どころ、15 件（マップ）と 16 件（0.0055）の選択の関係（コード上は別）、『全候補の長さが等しい』を全 192 刺激で確認すること。

## 6. 未承認の科学的修正候補（`manuscript_wording_candidates.md`）

- 本文・付録 S の候補 47 件（要修正 8）と、付録の方法・結果（1100〜9915 行）の通読による 31 件。**すべて未適用**。
- 科学的意味に影響し得るもの: **S06・S07**（付録 V3 の『cross-fitted』は RQ2 に限られ、RQ3 の 16 件は in-sample。H3 の再現は部分空間の推定（Ridge α=10・decoding）が Qwen RQ3（OLS）と異なる）、S08（H2 と Gate の区別）。
- 構造: **V2 の H3・H4・Family-level の小節が同一内容で 2 回出現**（初稿にも存在）。

## 7. 今回の原稿の変更（すべて承認済み、または依頼された範囲）

- 付録 Q の新設小節の見出しと、新規補足表 2 本（キャプションと本体）を赤字化（見出しは `\subsection[題]{\textcolor{red}{題}}`。しおり 286 件・hyperref の警告 16 件は変化なし）。数値・文言・配置は不変。
- 赤字 93 件のうち、Reviewer ID・指摘番号の記載が無かった 64 件のコメントを整理: **48 件は一意に対応づけ、16 件は『要確認』（候補を併記、確定しない）**。コメントのみ。

## 8. PDF 表示と静的検証の最終結果

エラー 0、Overfull 0、未定義参照 0、重複ラベル 0、`??` 0、122 ページ、参考文献 49 件、全ページで余白超過なし。静的検証 T1〜T10 合格（赤字ブロック 93 件）。PDF の変化は 50・70・115 ページのみ。保存先は `pdf_check/after_fix5/`。SHA-256: 変更は原稿・補足表 2 本・`r8_appendix_supplement_tables.py` と JP 側記録のみ。他は不変、`git status` 同一。
