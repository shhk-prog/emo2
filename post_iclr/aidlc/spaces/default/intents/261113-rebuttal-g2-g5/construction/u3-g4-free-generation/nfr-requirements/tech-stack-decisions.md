# Tech Stack Decisions: U3 G4 自由生成

U0 の技術選択（`../../u0-common-foundation/nfr-requirements/tech-stack-decisions.md`）を継承します。**新しい依存は追加しません。** U3 は仕様のみで、実装は後続の個別承認です。

## Sources

- U0 の `tech-stack-decisions.md`、U3 の 3.1（`functional-spec.md`）。

## 決定

| 項目 | 決定 | 根拠 |
|---|---|---|
| 生成 | greedy（`do_sample = False`）、`max_new_tokens` = 50。既存の `evaluate_generative`（未使用）を参考にしうるが、既存コードは変更しない | 3.1 BR2.1 |
| プロンプト | V3 と同じチャット形式（`build_prompt`、`apply_chat_template`） | 3.1 BR2.1 |
| 抽出 | 厳密な規則（strict_v1）。標準ライブラリの JSON 解析で実装しうるが、実装は後続 | 3.1 BR3.1 |
| 固定候補 | 同じ run・同じ環境・同じ入力で再計算（既存の尤度計算を再利用） | 3.1 BR6.1 |

## 検討した代替案

- 固定候補の基準: (a) 同じ run で再計算（採用）、(b) 既存の保存結果を使う（環境差が混ざるため不採用）。

## Assumptions & Open Questions

- 候補の一括計算の可否は 3.5 で確認する。
