# Tech Stack Decisions: U2 G3 独立評価

U0 の技術選択（`../../u0-common-foundation/nfr-requirements/tech-stack-decisions.md`）を継承します。**新しい依存は追加しません。**

## Sources

- U0 の `tech-stack-decisions.md`、U2 の 3.1（`functional-spec.md`）。

## 決定

| 項目 | 決定 | 根拠 |
|---|---|---|
| 実装の場所 | `scripts/rebuttal/` の新規ファイル。`pre_V`、`pre_A` の Gate の評価の新規実装は U2 に限定し、既存 RQ1 のコードは変更しない（C3） | NFR3、C3 |
| 部位選択 | Discovery の隠れ状態に対する ridge の交差検証（scikit-learn、既存の依存）。交差検証の分割数、正則化の候補、前処理、同点規則は仕様で事前固定（O3） | 3.1 BR2.1、BR2.2 |
| 旧 Gate（記述的） | `evaluate_go_no_go_gate` は変更せず、同じ入力での記述的な旧 Gate 判定の一致を検証する。科学的判定・実行許可には使わない | C2 の条件、BR6.6 |
| 統計 | U0 の共通モジュール（区間、探索的 p 値、Holm の表示）。探索的 p 値の設計は U2-O4 | NFR2.1、NFR2.23 |

## 検討した代替案

- 層選択の指標: (a) デコードの交差検証 R²（採用。3.1 の Q1）、(b) 因果介入の掃引（計算量が大きい。不採用）。

## Assumptions & Open Questions

- ridge の候補、交差検証の分割数は O3 として未決。
