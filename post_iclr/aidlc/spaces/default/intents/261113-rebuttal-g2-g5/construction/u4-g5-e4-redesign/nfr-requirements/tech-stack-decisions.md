# Tech Stack Decisions: U4 G5 E4 再設計

U0 の技術選択（`../../u0-common-foundation/nfr-requirements/tech-stack-decisions.md`）を継承します。**新しい依存は追加しません。** U4 は仕様のみで、実装は後続の個別承認です。

## Sources

- U0 の `tech-stack-decisions.md`、U4 の 3.1（`functional-spec.md`）、契約 C9。

## 決定

| 項目 | 決定 | 根拠 |
|---|---|---|
| 変換の学習 | numpy、scipy（既存の依存）による PCA、Procrustes（直交行列とスケール）。次元 k、推定方法、正則化は事前固定（U4-O3） | 3.1 BR2.2、BR2.5、BR2.8 |
| 既存キャッシュ | 読み取り専用で開く。書き換えを実装に持たない | NFR3.41 |
| 実装の場所 | `scripts/rebuttal/` の新規ファイル。V1 の既存コードは変更しない | NFR3 |
| 統計 | U0 の共通モジュール（β、Δβ、区間、探索的 p 値、Holm の表示）。探索的 p 値の設計は U4-O2 | NFR2.1、NFR2.43 |

## 検討した代替案

- 学習データ: (a) Discovery の Neutral のみ（採用）、(b) Neutral と Clinical（感情の内容が整列に入り、循環のおそれがあるため不採用）。
- Procrustes の次元: (a) 全次元（n < d で一意でないため不採用）、(b) PCA による次元削減または正則化（採用。具体値は未決）。

## Assumptions & Open Questions

- k、正則化、安定性の基準は U4-O3。
