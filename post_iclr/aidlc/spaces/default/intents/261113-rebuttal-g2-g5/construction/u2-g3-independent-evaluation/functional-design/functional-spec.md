# Functional Spec: U2 G3 独立評価（u2-g3-independent-evaluation）

**この文書は仕様書で、コードは含みません。** 実装は 3.5 の計画の承認の後、GPU の実行は `run_id` ごとの個別承認の後です。共通の部品（run_id、manifest、保護、承認の記録、分割の共通処理）は U0 の仕様に従います。上流: `requirements`（FR2.1〜FR2.6、FR5.4、FR5.6、FR5.8、NFR2）、`contract-summary`（C2、C6、C7）。ワークフローと判定は、この文書が正本です（Q1〜Q7 の要約確認済み）。

**2026-11-14 の第 3 段階の再承認で更新**: 確認的判定は採用しない（U0 の NFR2.3、NFR2.7、NFR-O1a）。科学的判定は常に `inconclusive`。既存 Gate は「記述的な旧 Gate 判定」として維持する。

## 1. 目的

V3 の Gate の失敗が、部位・手法の選び方に依存するかを、Discovery と Confirmation を分けて再評価します（FR2）。**G2 の結果確認と、G2 が `inconclusive` であることを踏まえた本人の個別の追加承認（run_id ごと）が、G3 本番の条件です**（FR2.6、BR7.2）。**G3 は確認的判定を行わず、結果は記述的に報告します。G3 の結果は、効果の存在・不存在の一般的な結論ではなく、「この選択手続き・この部位・この方法」の結果**です。

## 2. データの独立性の事実（FR2.4。読み取り調査の結果）

- 192 ペアのすべてが、過去のどれかの分析に使われています。RQ1（train 134 / test 58）、RQ3（Discovery 96 / Confirmation 96）、V1（96 / 96）の 3 つの分割は互いに重なります（RQ3 Discovery ⊂ RQ1 train、RQ1 test ⊂ RQ3 Confirmation、V1 discovery ∩ RQ3 Discovery = 52）。新しい seed でも、「過去に一度も見られていないデータ」は作れません。
- RQ2 の時空間マップ（`pre_V`、`pre_A`、相対深度 0.65 の選択）は全 192 ペアを使っています（因果評価は層化 15 件）。RQ3 の媒介層は RQ3 Discovery、V1 の E1/E4 の層は V1 discovery を使っています。
- したがって、独立性は**「新しい部位選択の手続き」に限り**、「データが新しい」とは主張しません（BR4.2）。`pre_V`、`pre_A` の結果は、確認的な独立証拠とは主張しません。

## 3. 固定した設定（実行前の固定。FR5.6）

| 項目 | 値 | 根拠 |
|---|---|---|
| モデル、課題 | Qwen2.5-1.5B-Instruct、Self | 縮小版（Must）。拡張は個別承認（BR8.1） |
| 分割 | 新 seed、emotion 層化、pair_id 単位、50% / 50% | Q6。seed は**未決 O1**（dry-run の前に固定） |
| 位置 | `prompt_end`（主・記述的）、`pre_V`、`pre_A`（追加・探索） | Q2 |
| 部位選択 | Discovery の Reader 予測への ridge の交差検証 R² が最大の層。位置 × 軸ごと | Q1。交差検証の分割数・ridge の候補・同点規則・前処理は**未決 O3** |
| 方向 | Reader 予測を目標にした ridge、Discovery のみ、部位ごと | FR2.3 |
| 対照 | random 5 本、直交 5 本（同ノルム）。seed は**未決 O3** | Q3 |
| α の格子 | ±1、±0.5 | 既存の Gate（`configs/v3_experiments.yaml`） |
| 旧 Gate の閾値（記述的・過去との比較用） | 傾き 0.1、特異性 0.05、必要性 0.05、話題 TVD 0.15 | 既存の `gate_criteria`（Q4）。確認的な基準ではない（BR6.1） |
| 副次（記述のみ） | G1-b の recalibration と同じ規則の判定。ゼロ閾値の特異性対比（探索的。BR6.5） | Q4 |
| 信頼区間 | pair_id 単位のブートストラップ、B = 1000、seed 42、95% | 主解析と同じ |
| 複数比較 | 確認的 family なし。Holm は表示用（prompt_end × {V, A} の 2 件、pre_V × V と pre_A × A の 2 件を別々に）。探索的な並べ替え p 値は**設計が未決 U2-O4** | BR6.2、BR6.5 |

## 4. ワークフロー

### W1: Discovery 処理（GPU: 隠れ状態の取得、CPU: 選択と推定）

1. U0 の W1（出力先、承認の記録、保護の実行前ダイジェスト、`manifest.start.json`）。
2. 新 seed で分割を作り、互いに素であること、過去の 3 分割との重なりの件数を検証・記録（BR1.2、BR4.1）。
3. Discovery の入力について、全層・3 位置の隠れ状態を 1 回の前向き計算で取得（約 200 回の前向き計算。暫定）。
4. CPU で、層ごとの交差検証 R² を計算し、位置 × 軸ごとに層を選び、方向と対照の方向を推定する。全層の R² と選択の結果、選択済み設定のハッシュを保存する（BR2.1、BR3.1、BR3.2）。
5. U0 の W2（保護の実行後ダイジェスト、`manifest.json`）。

### W2: Confirmation の Gate 評価（GPU）

1. 選択済み設定のハッシュを検証した後、Confirmation の pair_id だけで、選んだ「部位 × 軸」の指標（傾き、特異性、必要性、話題 TVD）を評価する。`pre_V`、`pre_A` の位置での評価は、新しいコードを要する（3.5 の計画で扱う。確認事項 C3）。
2. 各尤度計算の記録（候補ごとの summed LL とトークン数）を保存する（G1 と同じ形式）。

### W3: CPU での集計と記録（BR6.1〜BR6.6）

1. 部位 × 軸の 4 指標と区間、旧 Gate の記述的な結果、特異性の対比（探索的。区間のみ。p 値は U2-O4 の確定後）を計算する。結果は探索の表と Confirmation の表を分けて `results_table.csv`、`summary.json`（契約 C6）に書く（BR7.1）。
2. 層の分離（下記）の状態を記録し、**科学的判定は常に `inconclusive`**（理由に `method_unvalidated`、L1 の不合格があれば `quality_gate_failed:<ID>` を併記）とする。旧 Gate の GO / NO_GO は科学的判定ではなく、`legacy_gate`（種別 `descriptive_legacy`）に「記述的な旧 Gate 判定」として記録する。
3. 副次（recalibration の判定）と、15 ペア除外の感度分析（O2 が解決した場合）を併記（BR4.3、BR6.1）。

```
L1 実行・品質ゲート        : E-1 分割が互いに素（BR1.2）、E-2 選択済み設定のハッシュ検証（BR1.3）、
                             E-3 U0 の manifest・保護・承認と C7 の検証、G2 が inconclusive の追加承認の照合（BR7.2）、
                             E-4 必要な「部位 × 軸」の結果の欠落がない
                             不合格 → quality_gate_failed:<ID>。科学的な効果不存在とは解釈しない
L2 診断・記録（ゲートにしない）: 各セルの傾き・特異性・必要性・話題 TVD の点推定と区間、自然な差の符号と大きさ、測定感度の記録。基準なし
L3 統計的成立条件          : 採用なし（空。gates.statistical_criteria = not_adopted）
科学的判定                  : execution_status が failed → not_applicable、それ以外 → 常に inconclusive
```

### W4: 承認の流れ

| 順 | 内容 | 承認 |
|---|---|---|
| 1 | この仕様書（3.1）の承認 | 本人 |
| 2 | 3.5 の実装計画、3.6 の CPU 検証の承認 | 本人 |
| 3 | 未決の値（O1、O3、U2-O4）の固定と再承認 | 本人 |
| 4 | Discovery 処理の dry-run（別の run_id、事前承認） | 本人 |
| 5 | Discovery 処理の本番（別の run_id、事前承認） | 本人 |
| 6 | G2 の結果確認（C7）と、**G2 が `inconclusive` の場合の追加承認**（run_id ごと。参照を G3 の run_id、参照元 G2 の run、`g2_verdict_sha256` と照合）の後、Confirmation 評価の本番（別の run_id、事前承認） | 本人 |
| 7 | 結果の確認 | 本人 |
| 8 | 4 family への拡張（Should） | 本人（個別承認） |

## 5. 根拠の限界と解釈上の制約（必ず記録。BR2.3、BR4.2、BR6.4）

1. 部位選択はデコード性能に基づく。デコード性能が高い部位が因果的に有効とは限らない。
2. 192 ペアはすべて過去に使われている。独立性は選択の手続きに限る。`pre_V`、`pre_A`、相対深度 0.65 は RQ2 が全ペアで選んだ位置で、確認的な独立証拠ではない。
3. 旧 Gate の絶対閾値は、この測定系の自然な差（約 0.02〜0.07）に比べて大きい（G1-b の確認）。**閾値を満たさないことは、効果の不存在の証拠ではない。**
4. **G2 は常に `inconclusive` のため、旧 Gate の NO_GO を効果不存在の根拠にしない。** L1 の不合格も、科学的な効果不存在と解釈しない。
5. 縮小版は Qwen2.5-1.5B-Instruct 1 モデルの結果で、ほかの family に一般化しない。
6. 感度分析（15 ペア除外）は、サンプルが小さい場合、記述のみ。
7. 確認的検定を採用していない。探索的な並べ替え p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない。並べ替えの設計は U2-O4 が未決のため、確定済みの方法として扱わない。
8. 旧 Gate の GO / NO_GO は「記述的な旧 Gate 判定」で、G3 の科学的結論にも、実行許可にも使わない。

## 6. 実行時間の見積り（暫定。GPU での検証の前に確定値としない）

- Discovery の隠れ状態: 約 200 回の前向き計算（小さい）。
- Confirmation の Gate 評価: 1 つの「部位 × 軸」あたり、G1-b の実績（約 0.25 秒 / 尤度計算）で、96 ペアなら約 15〜16 分（暫定）。`prompt_end` × 2 軸に加え、`pre_V`、`pre_A` の評価を含めると合計は増える。K = 5 の対照を含めて、3.5 の計画で総計算回数を再算出する（BR8.3）。

## 7. 異常系

| 状況 | 振る舞い |
|---|---|
| 分割が互いに素でない | run を failed |
| Discovery 処理の入力に Confirmation の pair_id | 検証エラー、failed |
| 選択済み設定のハッシュが一致しない | Confirmation の評価を拒否 |
| split_seed、control_seed、selection_protocol が null | dry-run を承認しない |
| C7 の検証に失敗 | G3 の production を拒否 |
| G2 は常に `inconclusive` | **常に、本人の追加承認（解釈上の制約つき、run_id ごと）を要する。なければ停止** |
| `g2_additional_approval` が manifest にない、または G3 の run_id・参照元 G2 の run・`g2_verdict_sha256` と照合できない、有効性を検証できない | G3 の production（GPU 実行）を拒否 |
| 15 件の pair_id が特定できない | 感度分析を実施せず、その旨を記録 |
| execution_status が failed | 科学的判定は not_applicable |

## 8. 契約と CPU テスト

U0 の契約（C1〜C5）と、C6（結果）、C7（G2 から受け取る `g2_verdict.json`）、C2 の `g2_additional_approval` に従います。U2 で追加する CPU テスト（モックのモデル、GPU なし）: (1) 分割が互いに素・emotion 層化、(2) Discovery 処理に Confirmation のデータが入らない検証、(3) 層選択（交差検証 R² の最大、同点規則）、(4) 方向と対照の生成（ノルム、K = 5、seed の再現性）、(5) Holm は表示用、(6) 科学的判定が常に `inconclusive` で、旧 Gate の値と混ざらない、(7) 探索の表と Confirmation の表の分離、(8) C7 の検証と `g2_additional_approval` の照合、(9) 必須の解釈上の制約の欠落の検出、(10) 15 ペア除外の感度分析、(11) 過去の分割との重なりの件数、(12) 旧 Gate が既存 `evaluate_go_no_go_gate` と同じ入力で一致（既存関数は変更しない）、(13) ゼロ閾値の特異性対比と探索的 p 値の注記（U2-O4 の確定前は p 値を出力しない）、(14) 旧 Gate の表示ラベルと `criterion_pass: null`。

## 9. 未決事項と確認事項

| ID | 内容 | 解決の時期 |
|---|---|---|
| O1 | 新 split_seed の値 | dry-run の承認の前（結果を見る前に本人が固定） |
| O2 | RQ2 の因果評価 15 件の pair_id を、保存結果から特定できるか | 3.5 の計画（CPU の読み取りで確認） |
| O3 | 交差検証の分割数、ridge の候補、前処理、同点規則、control_seed | dry-run の承認の前 |
| U2-O4 | 探索的な並べ替え p 値の設計（ラベルの単位、直交方向の扱い、B_perm、seed）。**確定するまで計算法は確定済みとして扱わない** | 実装の承認の前（結果を見る前に固定） |
| C1 | `pre_V` × A、`pre_A` × V の交差の組を評価しない（今回は軸が一致する組のみ） | 本承認で確認 |
| C2 | 旧 Gate の判定方式の確認（BR6.3）。条件の状態は `holds-and-checks.md` | 3.5 の計画 |
| C3 | `pre_V`、`pre_A` での Gate の評価の実装方式（新しいコード。RQ1 のコードは変更しない） | 3.5 の計画 |

## 10. 要件の対応

FR2.1 は BR1.1、BR1.2。FR2.2 は BR1.3、BR2.1〜BR2.3、BR5.1。FR2.3 は BR3.1、BR3.2。FR2.4 は BR4.1〜BR4.3。FR2.5 は BR8.1。FR2.6 は BR6.4、BR6.6、BR7.1、BR7.2。FR5.4 は BR8.2、BR8.3。FR5.6 は BR2.2、BR6.1、BR6.3、BR9.1。FR5.8 は BR6.2、BR6.5。

## Assumptions & Open Questions

- O1〜O3、U2-O4、C1〜C3 は §9。
- 旧 Gate の閾値は、U1 および既存の設定に整合させた記述的な比較用で、確認的な基準ではない。
