# Unit of Work Story Map

ユーザーストーリー（`stories.md`）は作成していない（User Stories は省略）ため、要件（`requirements`）の FR のサブ要件 `FR{n}.{m}` を単位に、実装する Unit を対応づけています。FR のうち、サブ要件を持つものは、そのサブ要件の行で追跡します。

上流の成果物: `requirements`（`../requirements-analysis/requirements.md`）。

## 要件と Unit の対応

| ID | Unit ID | Directory | 備考 |
|---|---|---|---|
| FR1.1 | U1 | u1-g2-positive-control | 部位の固定 |
| FR1.2 | U1 | u1-g2-positive-control | 大きい α の仕様 |
| FR1.3 | U1 | u1-g2-positive-control | 成立の判定 |
| FR1.4 | U1 | u1-g2-positive-control | sham 対照 |
| FR1.5 | U1 | u1-g2-positive-control | 成立と Gate の GO の区別 |
| FR2.1 | U0;U2 | u0-common-foundation;u2-g3-independent-evaluation | 分割の共通処理（U0）と、その使用（U2） |
| FR2.2 | U2 | u2-g3-independent-evaluation | Discovery のみでの選択・推定・調整 |
| FR2.3 | U2 | u2-g3-independent-evaluation | Reader Prediction の方向 |
| FR2.4 | U2 | u2-g3-independent-evaluation | データ利用履歴の確認 |
| FR2.5 | U2 | u2-g3-independent-evaluation | 縮小版と拡張の区別 |
| FR2.6 | U2 | u2-g3-independent-evaluation | 探索と独立評価の区別、G2 結果確認の条件 |
| FR3.1 | U3 | u3-g4-free-generation | 失敗率の報告（仕様） |
| FR3.2 | U3 | u3-g4-free-generation | 4 つの報告項目（仕様） |
| FR3.3 | U3 | u3-g4-free-generation | 規則の事前固定（仕様） |
| FR4.1 | U4 | u4-g5-e4-redesign | 絶対状態の置換と陽性対照（仕様） |
| FR4.2 | U4 | u4-g5-e4-redesign | 変換の学習と評価のデータ（仕様） |
| FR4.3 | U4 | u4-g5-e4-redesign | 整列有無の対照条件（仕様） |
| FR5.1 | U0 | u0-common-foundation | 新規 run_id、既存結果の保護 |
| FR5.2 | U0 | u0-common-foundation | manifest の記録項目 |
| FR5.3 | U0 | u0-common-foundation | raw_recorder の回帰テスト |
| FR5.4 | U0;U1;U2 | u0-common-foundation;u1-g2-positive-control;u2-g3-independent-evaluation | GPU 運用の手順（U0）に U1・U2 が従う |
| FR5.5 | U0 | u0-common-foundation | 決定の記録の手順 |
| FR5.6 | U0;U1;U2;U3;U4 | u0-common-foundation;u1-g2-positive-control;u2-g3-independent-evaluation;u3-g4-free-generation;u4-g5-e4-redesign | 共通管理は U0、各実験の仕様固定は U1〜U4 |
| FR5.7 | U0 | u0-common-foundation | 結果の解釈・反映の承認手順 |
| FR5.8 | U0;U1;U2;U3;U4 | u0-common-foundation;u1-g2-positive-control;u2-g3-independent-evaluation;u3-g4-free-generation;u4-g5-e4-redesign | 共通の方針は U0、各実験の family と補正の設計は U1〜U4 |

## 複数の Unit にまたがる項目（横断）

- FR2.1: 共通処理は U0、使用は U2。
- FR5.4: GPU 運用の手順は U0、従うのは U1、U2。U3、U4 は実行がないが、仕様に実行条件を含める。
- FR5.6、FR5.8: U0 が共通管理、U1〜U4 が各実験の仕様固定と統計設計に責任を持つ。

## Unit 内の実装の順序

- U0: 仕様 → 実装 → CPU の検証。
- U1、U2: 仕様 → 実装 → CPU の検証（GPU の実行は別の承認）。
- U3、U4: 仕様のみ。

## 網羅の確認

- 要件の FR のサブ要件 25 件（FR1.1〜FR1.5、FR2.1〜FR2.6、FR3.1〜FR3.3、FR4.1〜FR4.3、FR5.1〜FR5.8）の全てが、1 つ以上の Unit に割り当てられている。
- すべての Unit（U0〜U4）に、1 行以上の要件が割り当てられている。

## Assumptions & Open Questions

None.
