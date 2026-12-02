# G8 の新規データ(独立検証用 192 ペア)

- `authoring_sheet.csv`: 作成者(人間の担当者)が本文を書く設計表(192 行。感情 8 × ドメイン 6 × 4 ペア。ドメイン定義は既存を維持)。`text_aff`(Clinical)・`text_neu`(Neutral)・`creator` を埋める。**LLM による草案作成は使わない**(`llm_*` 列は空のまま。記録があれば固定しない)。`creator` に作成者の氏名を記録する。**既存の 192 ペアの本文を見ながら書き写さない。**
- `review_sheet.csv`: 作成者以外の研究者 1 名(独立評価者)が記入する。`reviewer`(**氏名。担当者が決まった時点で記録**)、`clinical_reads_as_intended`(感情ラベルの妥当性)、`neutral_not_emotional`、既存データとの実質的な重複の確認。意味類似度が閾値(0.7705。既存の独立シナリオの最近傍の 99 パーセンタイル)以上の候補は自動除外せず、評価者が出来事・登場人物・因果関係を比較して `similarity_decision`(`distinct` か `duplicate`)と比較の記録 `similarity_notes` を書く。`duplicate` は、本文を修正してから再検査する。
- 検査: `python scripts/rebuttal/g8_data_tools.py check --pairs g8/data/authoring_sheet.csv`(品質確認と類似度。固定しない)。
- 固定: `python scripts/rebuttal/g8_data_tools.py freeze --pairs … --reviews …`(すべての検査が通ったときだけ、`g8_pairs.csv`・`g8_split.json`・`g8_quality_report.json`・`g8_manifest.json` を追記専用で書く。既存のファイルは上書きしない)。
- 設定: `configs/rebuttal_g8_data.yaml`。仕様: `docs/rebuttal_g7_g8_design/g8_spec.md`。
- 本ディレクトリのデータは、モデルの評価の前に固定する。モデルの出力を見て、本文・分割・閾値を変更しない。
