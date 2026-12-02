# Unit of Work Dependency

このファイルは、依存の**構造**だけを述べます。実行の順序や、全体を通る経路の推奨は、2.9 Delivery Planning が決めます。

上流の成果物: `requirements`（`../requirements-analysis/requirements.md`）。

## コード・実装上の依存（DAG）

```yaml
units:
  - name: u0-common-foundation
    kind: library
    depends_on: []
  - name: u1-g2-positive-control
    kind: library
    depends_on: []
  - name: u2-g3-independent-evaluation
    kind: library
    depends_on: []
  - name: u3-g4-free-generation
    kind: spec
    depends_on: []
  - name: u4-g5-e4-redesign
    kind: spec
    depends_on: []
```

**変更の記録（2026-11-14、承認時の選択）**: 当初は U1・U2 が U0 に依存する辺を持っていたが、進行を管理する仕組みが辺の順に Unit を組分けし、U1・U2 の仕様（3.1、3.2）が U0 の実装の後になってしまうため、辺を外した。仕様設計が U0 の実装に依存しないことは承認済みの方針（`delivery-planning-questions.md` Q2、`bolt-plan.md`）で、辺を外しても矛盾しない。**U1・U2 の実装と実行が U0 の成果を使う関係は、辺ではなく、Bolt 計画（Bolt 2 → 3 → 4 の順）と、U1・U2 の仕様の前提（U0 の契約 C1〜C5）で守る。** 直列の実行（Construction Execution: serial）のため、U1・U2 の実装は U0 の実装の後に行う。

```mermaid
flowchart TD
    U0[U0 共通基盤]
    U1[U1 G2]
    U2[U2 G3]
    U3[U3 G4 仕様]
    U4[U4 G5 仕様]
    U0 -.実装・実行時の利用（辺ではない）.-> U1
    U0 -.実装・実行時の利用（辺ではない）.-> U2
```

- U1、U2 は、実装と実行の時に U0 の成果（`run_id`、manifest、分割の共通処理）を使う。この利用関係は、実装の順序（Bolt 2 → 3 → 4）と契約で守り、DAG の辺にはしない（上の変更の記録）。
- U3、U4 は仕様だけの Unit で、実行可能なコードを作らないため、U0 の実装の完了に依存しない。後続で U3、U4 を実装する場合は、U0 の成果を使う想定だが、それは後続の判断で、この DAG の辺にはしない。
- U1、U2 の間、および U1〜U4 の間に、直接のコード依存はない。G3 の実装と CPU の検証は、G2 の結果を待たずに進めてよい。
- 辺は循環していない。

## 並行して進められる範囲

- 各 Unit の仕様設計（3.1）は、U0 の実装の完了を待たずに、並行して進められる。
- U1 と U2 は、どちらも U0 にのみ依存するため、U0 の完了後に並行して実装できる。
- U3 と U4 は、依存がないため、ほかの Unit と並行して仕様を作れる。

## Unit 間の統合点

| 統合点 | 提供する Unit | 使う Unit | 内容 |
|---|---|---|---|
| 実行の記録 | U0 | U1、U2 | `run_id`、manifest（コミット ID、差分のハッシュ、設定、環境情報、seed） |
| Discovery/Confirmation の分割 | U0 | U2（U4 の仕様でも参照） | 新しい seed による `pair_id` 単位の分割の共通処理、一覧の保存 |
| 既存結果の保護の確認 | U0 | U1、U2 | 実行の前後で既存結果のハッシュが変わらないことの確認 |
| 仕様の固定と補正の方針 | U0 | U1〜U4 | 仕様に必ず含める項目の共通の一覧、複数比較の補正の共通の方針 |

統合点の形式（出力の項目、受け渡しの形）は、2.8 Contract Design で定める。

## 承認の依存（コードの依存ではない）

次の依存は、GPU の実行の承認に関するもので、上の DAG の辺ではありません。

| 先に必要なこと | その後に判断すること | 備考 |
|---|---|---|
| G2（U1）の GPU 実行の結果の確認、成立・不成立の判定 | G3（U2）の GPU 本番の判断 | 確認する内容は、G2 の成立・不成立の判定、G3 の評価条件と解釈への影響。`run_id`、コマンド、GPU 資源、時間見積りの提示と、本人の個別承認が必須。G2 が不成立なら、G3 の NO_GO を効果不存在の証拠として扱わない |
| G2、G3 の結果の確認 | G4（U3）、G5（U4）の実行の可否 | 実装も GPU の実行も、後続の個別承認 |
| G2 の結果を受けた G3 の仕様変更の記録 | 変更後の G3 の再承認 | 仕様を変える必要がある場合 |
| 各 `run_id` の事前承認（dry-run を含む） | その `run_id` の GPU 実行 | GPU の実行は本人がターミナルで行い、Claude Code はコマンドの提示のみ |

## Assumptions & Open Questions

- U0 の統合点の具体的な形式は 2.8 で定める。
- U3、U4 の後続の実装が U0 に依存するかは、後続の判断。
