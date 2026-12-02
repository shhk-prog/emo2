# Code Summary: U3 G4 自由生成

承認済みの一括実装計画（`docs/rebuttal_g2_g5_implementation/implementation_plan.md`）に従い、2026-11-16 に U0 の run の中で実装した。この Unit のコード計画は、実装後に後追いで記録し、同日に本人が承認した（事前承認があったとは記録しない。過去の承認履歴は変更していない）。承認時に、テスト手順の末尾にあった G3 の `--phase` の記述を、本人の依頼で削除した（承認の記録はその修正後の内容に対するもの）。GPU は実行していない。

## 作成したファイル

- `configs/rebuttal_g4.yaml`: spec / experiment / upstream / runtime / required。
- `scripts/rebuttal/g4_free_generation.py`: greedy 自由生成、strict_v1 抽出、384 入力、失敗を除外しない 4 つの報告（失敗率、成功例、感度分析、保守的評価）、補完規則、argmax の定義、ペアの規則、`--preflight`、cpu_test。
- `tests/test_g4_free_generation.py`: 41 件。

## 科学的制約

- strict_v1 の抽出規則を維持し、承認済みの抽出規則ハッシュ（`upstream.extraction_spec_sha256_approved`）と一致しなければ拒否する。
- 数値の成功閾値と Holm は置かない。確認的な科学的判定は出さない。

## 科学的判断の確認待ち（この計画承認では確定しない）

次は config の `null`（pending）、または実装時に決めた暫定の選択であり、**あなたの科学的判断の確認が済むまで確定しない**。`pending_and_approvals.md` の 3 に維持する。
- argmax の定義（marginal | joint）と同点規則（first | last | any_match）。
- Δ 相関で Pearson と Spearman の両方を併記すること。
- 欠損値の補完規則（min_value / max_value / midpoint / fixed_mirror）と補完シナリオ。
- ペアの規則。

## 検証

単体 41 件合格、全体 628 件合格（3 件は除外）。新規ファイルの ruff は合格。行カバレッジ 95%。cpu_test の CLI が通る。実機のモデルは未実行。

## 変更していないもの

既存のコード、結果、未コミットの変更。`raw_recorder` への依存は manifest に記録する。
