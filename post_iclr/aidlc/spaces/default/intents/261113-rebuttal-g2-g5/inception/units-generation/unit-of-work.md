# Unit of Work

上流の成果物: `requirements`（`../requirements-analysis/requirements.md`。FR 30 件、NFR 6 件）。Domain Design は省略したため、構成要素の一覧（`components`）はなく、要件を直接 Unit に割り当てています。分割の方針は `units-generation-questions.md` の Q1〜Q4 と、分割計画の承認（条件つき）によります。

## Unit の一覧

| Unit ID | Directory | 内容 | 種類（kind） | 規模 | Construction の範囲 |
|---|---|---|---|---|---|
| U0 | `u0-common-foundation` | 共通基盤 | library | M | 仕様、実装、CPU の検証 |
| U1 | `u1-g2-positive-control` | G2: V3 の陽性対照 | library | M | 仕様、実装、CPU の検証 |
| U2 | `u2-g3-independent-evaluation` | G3: 独立データでの Gate の再評価 | library | L | 仕様、実装、CPU の検証 |
| U3 | `u3-g4-free-generation` | G4: 自由生成との比較 | spec | S | 仕様のみ（実装は後続の個別承認） |
| U4 | `u4-g5-e4-redesign` | G5: E4 の再設計 | spec | M | 仕様のみ（実装は後続の個別承認） |

GPU の実行は、どの Unit でも、Construction の承認とは分離し、`run_id` ごとの個別承認とする。GPU の実行は本人がターミナルで行い、Claude Code は実行コマンドの提示のみを行う（`requirements` の FR5.4）。

## U0: 共通基盤（`u0-common-foundation`）

- 責務（所有するもの）:
  - `run_id` と manifest の管理（`requirements` の FR5.1、FR5.2）。
  - Git コミット ID と未コミット差分のハッシュの記録、実験設定と環境情報の記録（FR5.2、NFR1）。
  - Discovery/Confirmation の分割の共通処理（FR2.1）。
  - 既存結果の上書き防止、既存資産の保護の確認（FR5.1、NFR3）。
  - `raw_recorder=None` で既存の挙動が変わらないことの回帰テスト（FR5.3）。
  - GPU 運用の手順（コマンド提示、`run_id` ごとの承認、dry-run を含む）（FR5.4、NFR5）。
  - 仕様変更・実験判断・否定的結果の記録の手順（FR5.5）。
  - 結果の解釈と `rebuttal_draft.md` への反映の承認手順（FR5.7）。
  - **仕様の事前固定（FR5.6）と複数比較の補正（FR5.8）の共通管理**: 仕様に必ず含める項目の共通の一覧と、複数比較の補正に関する共通の方針を管理する。各実験の仕様固定と統計設計は、U1〜U4 が責任を持つ。
  - CPU による共通機能の検証（NFR4）。
- 境界: 既存実装を優先して再利用し、過剰な共通化や主解析コードの変更は行わない。既存コードと未コミット差分を保護する（NFR3）。
- 配置: 新しいコードは原則 `scripts/rebuttal/` に置く（`constraint-register` の T2）。
- 実装メモ: 既存の `src/affective_empathy_eval/reanalysis.py`（run 管理）、`io.py` の関数を、再利用の候補として調べる。再利用できない部分は、理由と差分を示して承認を求める。

## U1: G2 陽性対照（`u1-g2-positive-control`）

- 責務: `requirements` の FR1（FR1.1〜FR1.5）。Clinical の活性を中立文へ丸ごと patch し、大きい α を用いて、測定系が変化を検出できるかを較正する。14 層、`prompt_end` に固定し、sham 対照を付ける。判定は、期待方向の信頼区間の下限が 0 を超えることと、自然な Clinical–Neutral 差に対する回復率が事前定義の基準を満たすことの両方で行う。
- **各実験の仕様固定と統計設計**: 大きい α の値と範囲、回復率の数値閾値、複数比較の family と補正を、3.1 で事前に固定する（FR5.6、FR5.8）。
- 境界: 既存の V3 の主解析のコードは変更しない。成立の判定と V3 Gate の GO 判定は区別する（FR1.5）。
- 含むもの: 実験スクリプト、設定、CPU のテスト。

## U2: G3 独立評価（`u2-g3-independent-evaluation`）

- 責務: `requirements` の FR2（FR2.2〜FR2.6。FR2.1 は U0 が提供し、U2 が使用する）。新しい seed の Discovery/Confirmation の分割のもとで、部位選択、方向推定（Reader Prediction）、閾値調整を Discovery のみで行い、Confirmation で評価する。random 対照と `pre_V` / `pre_A` の位置を含める。まず Qwen2.5-1.5B-Instruct の縮小版（Must）を作り、4 family への拡張（Should）は個別承認とする。
- **各実験の仕様固定と統計設計**: 部位・方向・閾値・指標の事前固定の方法、探索結果と独立評価の区別、複数比較の family と補正を、3.1 で固定する（FR5.6、FR5.8）。
- 境界: G3 の本番実行は、G2 の結果確認（成立・不成立の判定、G3 の評価条件と解釈への影響の確認）と、本人の個別承認が必須（承認の依存。`unit-of-work-dependency.md` を参照）。G2 が不成立のとき、G3 の NO_GO を効果不存在の証拠として扱わない。G2 の結果で仕様を変える場合は、記録して再承認を受ける。
- 含むもの: 実験スクリプト、設定、CPU のテスト。実装と CPU の検証は、G2 の結果を待たずに進めてよい。

## U3: G4 自由生成（`u3-g4-free-generation`）

- 責務: `requirements` の FR3（FR3.1〜FR3.3）。greedy の自由生成の JSON をパースし、固定候補・teacher forcing の条件と比較する実験の仕様。パース失敗を除外せず、全生成件数を分母に失敗率を報告する。抽出規則、再試行の有無、評価方法は生成の前に固定する。まず Qwen Instruct。
- **各実験の仕様固定と統計設計**: 3.1 で、規則と評価方法、統計設計を固定する（FR5.6、FR5.8）。
- 境界: 実行可能なコードは作らない。実装と GPU の実行は、後続の個別承認。この Unit の仕様の作成は、U0 の実装の完了に依存しない。

## U4: G5 E4 再設計（`u4-g5-e4-redesign`）

- 責務: `requirements` の FR4（FR4.1〜FR4.3）。絶対状態の置換（raw、オフセット補正、Procrustes）と、陽性対照（`h_S,clin` への置換）による E4 の再設計の仕様。変換は Discovery で学習し、Confirmation で評価する。整列・補正の有無を対照条件として区別する。まず Qwen Instruct。
- **各実験の仕様固定と統計設計**: 3.1 で、donor/recipient の整列条件、陽性対照、統計設計を固定する（FR5.6、FR5.8）。
- 境界: 実行可能なコードは作らない。実装と GPU の実行は、後続の個別承認。この Unit の仕様の作成は、U0 の実装の完了に依存しない。

## 非機能要件の割り当て

| NFR | 担当 Unit |
|---|---|
| NFR1（再現性） | U0 |
| NFR2（統計の妥当性） | U1、U2（U3、U4 は仕様） |
| NFR3（既存資産の保護） | U0 |
| NFR4（受け入れ） | U0、U1、U2 |
| NFR5（GPU 運用の安全） | U0（U1、U2 も従う） |
| NFR6（期限） | 全 Unit に共通の計画上の制約 |

## 依存関係の扱い（2026-11-14 の修正）

U1・U2 が U0 の成果を使う関係は、`unit-of-work-dependency.md` の DAG の辺にはしない（Unit を組分けする仕組みが U1・U2 の仕様を U0 の実装の後にしてしまうため）。実装の順序（U0 を先に）は、Bolt 計画（Bolt 2 → 3 → 4）と契約（C1〜C5）で守る。

## Assumptions & Open Questions

- U0 の再利用候補（`reanalysis.py` など）が、記載の用途に使えるかは、3.1 で調べて確認する。
- U3、U4 の実装を後続に行う場合、U0 の成果を使う想定だが、それは後続の判断である。
