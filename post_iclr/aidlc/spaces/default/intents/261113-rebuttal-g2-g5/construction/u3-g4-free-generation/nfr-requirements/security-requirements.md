# NFR Requirements: U3 G4 自由生成（u3-g4-free-generation）

U0 の NFR（`../../u0-common-foundation/nfr-requirements/security-requirements.md`）を**継承**し、仕様段階の NFR と、将来の実装の前提となる性能・再現性の制約だけを定義します（コードは含みません）。U3 は仕様のみの Unit で、3.2 は NFR 文書の作成のみです。実装、GPU 実行、Git コミット、サブエージェントは承認されていません。U3-O1〜O3 は、解決するまで実装・GPU 実行の承認の対象外です。

## Sources

- `requirements`（NFR1〜NFR6）、U3 の 3.1（`functional-spec.md`、`rules.md`）、U0 の NFR 文書、`nfr-requirements-questions.md`（Q1〜Q3、要約確認済み）。

## U0 から継承する要件

NFR1.1〜NFR1.6、NFR2.1〜NFR2.6（U3 は確認的判定を持たないため、記述的報告に限る）、NFR3.1〜NFR3.5、NFR4.1〜NFR4.6、NFR5.1〜NFR5.5、NFR6.1〜NFR6.2。

## U3 固有の要件

| ID | 要件 | 検証の方法 |
|---|---|---|
| NFR1.31 | greedy 生成の設定、モデル、revision、チャットテンプレートのハッシュを記録する。同じ入力の `raw_text` を dry-run で再生成して一致を確認する。不一致があれば記録し、恣意的な再試行や結果の選択はしない。本番の前に、再現性の問題として再評価する | 設定の記録の検証テスト。dry-run の再生成の一致の記録 |
| NFR1.32 | 抽出規則（strict_v1）の SHA-256 を manifest（`extraction_spec_sha256`）に記録し、実行時に仕様と照合する。生成後の変更を禁止する。Spearman の欠測の代入シナリオ（U3-O1）、argmax の同点規則（U3-O2）、Neutral/Clinical の対応規則（U3-O3）は、生成の前に固定する | 照合の拒否のテスト。未固定（null）の間、GPU 実行を承認しない |
| NFR5.31 | 固定候補の再計算（384 入力 × 81 候補）について、現時点で**数値の性能目標は設けない**。3.5 の計画で、既存の尤度計算が候補をまとめて処理できるかを確認し、まとめて処理する場合は、逐次計算との数値の一致を dry-run で実測する。見積り（約 2.5 時間）は暫定で、dry-run で更新して再提示する | 3.5 の計画に確認の記録。dry-run の実測 |
| NFR4.31 | 仕様段階の受け入れ条件は、(1) 仕様書の規則（BR）と要件（FR3.1〜FR3.3、FR5.6、FR5.8）の対応（traceability の通過）、(2) 未決事項（U3-O1〜O3）の管理表、(3) 仕様の SHA-256 の記録の手順、(4) 実装の承認後の CPU テスト（3.1 の §7 の 10 群。新規コードの行カバレッジ 80% 以上）の計画。U3-O1〜O3 の解決は、後続の実装・GPU 実行の承認の前提として維持する | traceability の通過、管理表 |
| NFR3.31 | 生成された文字列（`raw_text`）は修正せずそのまま保存する。既存の結果・ログには書かない | 保存の検証テスト |

## 未決事項（継続管理）

U3-O1〜O3（3.1）、NFR-O1〜O6（U0）。

## Assumptions & Open Questions

- 実行時間の見積りは暫定。一括計算の可否は 3.5 で確認する。
