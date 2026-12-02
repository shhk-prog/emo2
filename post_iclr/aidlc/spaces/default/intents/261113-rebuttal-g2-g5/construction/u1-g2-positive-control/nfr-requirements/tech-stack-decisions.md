# Tech Stack Decisions: U1 G2 陽性対照

U0 の技術選択（`../../u0-common-foundation/nfr-requirements/tech-stack-decisions.md`）を継承します。**新しい依存は追加しません。**

## Sources

- U0 の `tech-stack-decisions.md`、U1 の 3.1（`functional-spec.md`）。

## 決定

| 項目 | 決定 | 根拠 |
|---|---|---|
| 実装の場所 | `scripts/rebuttal/` の新規ファイル（G2 の実行と集計）。RQ1 の既存コードは変更せず、方向 d_V、d_A の推定を再利用するか独立に実装するかは 3.5 の計画で決める | NFR3、3.1 §9 |
| 既存フック | `models/hooks.py` の `register_patch_hook`、`register_direction_intervention_hook`（`replace`、`inject`）を使う。変更しない | 既存資産の保護 |
| 統計 | U0 の共通モジュール（Δβ、区間、探索的 p 値、Holm の表示） | NFR2.1 |
| 出力 | 新規 `results/rebuttal/<run_id>/`（`results_table.csv`、`summary.json`、`g2_verdict.json`、manifest） | C6、C7 |

## 検討した代替案

- 方向の推定: (a) RQ1 のコードを再利用、(b) 独立に実装。3.5 の計画で決める（既存コードの変更が必要なら再承認）。

## Assumptions & Open Questions

- 方向推定の再利用の可否は 3.5 の計画。
