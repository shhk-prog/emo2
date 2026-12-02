# 第 3 段階: U2（G3）・U4（G5）の Functional Design と NFR の差分案、U1 BR3.5 の最小修正案、契約の影響

**これは差分案で、未承認です。** U1〜U4 の 3.1・3.2 の正本、契約 `contract-summary.md`、エンジンの状態ファイルは変更していません。実装、GPU 実行、Git コミット、サブエージェント、依存の追加、3.5 への移行、`aidlc engine orchestrate next` は行っていません。作業は読み取りと、この文書の作成のみです。

**原則**（第 1・2 段階の承認と同じ）:
- 確認的判定（established、not_established、確認的 GO / NO_GO）は行わない（U0 の NFR2.3、NFR2.7、NFR-O1a。復活は NFR-O1b の解決と再承認、U0 の NFR2.9）。
- 判定は常に `inconclusive`（理由に `method_unvalidated`）。実行の失敗（`not_applicable`）と科学的な判定不能を混同しない。
- 数値の閾値は、根拠のあるものだけを使う。**この文書で新しい閾値は導入しない**（既存 Gate の閾値は過去との比較用に変更しない）。

## 0. 契約 C2 の確認結果（Read による。契約の 100〜140、172〜210 行）

| 確認した点 | 結果 |
|---|---|
| G2 が `inconclusive` のときの追加承認を記録する manifest の項目 | **定義されていない。** C2 の `approval` は C4 の項目（kind、ref、approved_at、recorded_at、run_id、conditions）で、**その run 自身の GPU 実行の承認**の記録。`upstream_runs`（relation の例: `g2_verdict_source`）と `g2_verdict_sha256` は G2 の出力の参照で、追加承認の記録ではない |
| C7 の `progression_rule` | 「追加の承認の参照」を得るとあるが、**参照の置き場所（項目名）は C2・C7 のどこにも定義がない** |
| C4 の注記 | `ref` の文字列があることは、実際の承認を保証しない（機械的に検証できない） |

**結論**: 既存契約にあるとは推測せず、**追加項目の提案**として 6.1 に記録する（C2 の任意項目 `g2_additional_approval`）。

## 1. 変更対象の一覧

| ファイル | 対象 | 変更 |
|---|---|---|
| U2 FD `rules.md` | BR5.1、BR6.1、BR6.2、BR6.3、BR6.4、BR7.1、BR7.2 | 書き換え |
| 同 | **BR6.5（新規）**、**BR6.6（新規）** | 追加 |
| 同 | BR1.1〜1.3、BR2.1〜2.3、BR3.1、3.2、BR4.1〜4.3、BR8.1〜8.3、BR9.1 | **変更なし**（独立性の限界 BR4.1〜4.3 を維持） |
| U2 FD `functional-spec.md` | §1、§3 の表、§4 W3・W4、§5、§7、§8、§9、§10 | 書き換え |
| U2 FD `entities.md` | `G3Spec`、`GateCellResult`、`G3Result` | 書き換え |
| U2 FD `holds-and-checks.md` | C2 の状態、U2-O4（新規） | 状態の更新・追加 |
| U2 FD / NFR `traceability.json` | FR5.8 の target、NFR2・NFR3 の target | 追加 |
| U2 NFR `security-requirements.md` | NFR2.23、NFR4.21、NFR4.22、**NFR2.24（新規）**、**NFR3.21（新規）** | 書き換え・追加 |
| U2 NFR `tech-stack-decisions.md` | 既存 Gate、統計の行 | 追記 |
| U4 FD `rules.md` | BR3.3、BR3.4、BR6.1、BR6.2、BR6.3、BR6.4、BR6.5、BR7.1 | 書き換え |
| 同 | BR1.1〜1.2、BR2.1〜2.8、BR3.1、3.2、BR4.1、4.2、BR5.1、BR7.2、7.3 | **変更なし** |
| U4 FD `functional-spec.md` | 冒頭、§2、§4 W3、§5、§6、§8、§9、§10、§11 | 書き換え |
| U4 FD `entities.md` | `G5Spec`、`PositiveControl`、`ConditionStatistics`、`ConditionVerdict`、`G5Result` | 書き換え |
| U4 FD / NFR `traceability.json` | FR5.8、NFR2、NFR3 の target | 追加 |
| U4 NFR `security-requirements.md` | NFR2.43、NFR4.41、**NFR2.44（新規）**、**NFR3.42（新規）** | 書き換え・追加 |
| U1 FD `rules.md` | BR3.5 のみ（5 節。**今回は変更しない**） | 最小修正案を提示 |
| `contract-summary.md` | C2、C6、C7、C9 | **項目の追加と値域の限定（6 節。契約変更として再承認を要する）** |

## 2. U2（G3）の Functional Design の差分

### 2.1 判定の構造

| 層 | 内容 | 状態 |
|---|---|---|
| **L1 実行・品質ゲート** | E-1 分割が互いに素（BR1.2）、E-2 選択済み設定のハッシュ検証（BR1.3）、E-3 U0 の manifest・保護・承認と C7 の検証、G2 が `inconclusive` の追加承認の記録（BR7.2）、E-4 必要な「部位 × 軸」の結果の欠落がない | 不合格 → 理由 `quality_gate_failed:<ID>`。`execution_status` が failed なら `not_applicable` |
| **L2 評価の記録（ゲートにしない）** | 各セルの傾き、特異性、必要性、話題 TVD の点推定と区間、自然な差の符号と大きさの記録 | **基準なし。記録のみ。** 将来ゲートにする場合は結果を見る前に固定して再承認（U2-O4） |
| **L3 統計的成立条件** | 採用なし（空） | 理由 `method_unvalidated` を常に記録 |

科学的判定は常に `inconclusive`。**既存 Gate 方式の判定（旧 Gate）は L1〜L3 のどれでもなく、別の項目「記述的な旧 Gate」として記録する**（BR6.1、BR6.6）。

### 2.2 `rules.md`

**BR5.1（位置の扱い）**
- 変更前: 「prompt_end は事前指定の位置で、主たる確認的評価に使う。pre_V、pre_A は追加の位置依存性の検証とする。…位置ごとの効果量、信頼区間、Gate 判定をすべて報告する」
- 変更後: 「prompt_end は事前指定の位置で、**主たる評価（記述的。確認的判定は行わない）**に使う。pre_V、pre_A は追加の位置依存性の探索とする。各位置の層選択は Discovery のみで行い、位置ごとの効果量、信頼区間、**旧 Gate の記述的結果**をすべて報告する」

**BR6.1（旧 Gate の位置づけ）**
- 変更前: 「主判定は既存の Gate の絶対閾値（傾き 0.1、特異性 0.05、必要性 0.05、話題 TVD 0.15。…）で行う。G1-b の recalibration と同じ規則の判定は、記述的な副次として併記し、主判定を置き換えない」
- 変更後: 「**既存の Gate の閾値（傾き 0.1、特異性 0.05、必要性 0.05、話題 TVD 0.15。`configs/v3_experiments.yaml` の `gate_criteria`）と判定方式（補正なしの 95% 区間、軸ごとに 4 基準の積集合、2 値）は、過去の結果との比較用の記述的な結果（旧 Gate）として維持する。確認的な判定の基準ではない。** 閾値と方式は、比較可能性のために変更しない（結果を見て変更しない。変更は仕様の変更として再承認）。G1-b の recalibration と同じ規則の判定も、記述的な副次として併記する」

**BR6.2（複数比較）**
- 変更前: 「判定の単位は『部位 × 軸』。4 つの基準をすべて満たす場合のみ GO とする。確認的 family は prompt_end × {V, A} の 2 件、追加の family は pre_V × V と pre_A × A の 2 件（別 family）。それぞれに Holm 補正を適用する。補正前の 95% 区間だけで確認的 GO を宣言しない」
- 変更後: 「記録の単位は『部位 × 軸』。**確認的な family と確認的な p 値は置かない**（U0 の NFR2.3、NFR2.7）。Holm 補正を表示する場合（prompt_end × {V, A} の 2 件、pre_V × V と pre_A × A の 2 件を別々に）も、**表示用**（`comparison_family: display_only`、`correction_method: holm_display`）で、確認的な有意性の証拠とは扱わない。補正前の 95% 区間だけでも、成立を宣言しない。旧 Gate は補正なし（`none`）で、その旨を表示する」

**BR6.3（旧 Gate の形式の検証）**
- 変更前: 「各基準の合否の形式（点推定と閾値の比較か、区間か）は、既存の v3_gate_decision の実装を 3.5 の計画で確認して、確認的な判定の形式と整合させる。整合できない場合は、差を仕様に記録して再承認を受ける」
- 変更後: 「**旧 Gate の判定は、既存の `evaluate_go_no_go_gate` と同じ入力で同じ結果になることを、3.5 の計画で検証する**（既存関数は変更しない。形式は 3.1 の確認 1: 傾き・特異性・必要性は 95% 区間の下限 > 閾値、話題 TVD は上限 < 0.15）。一致しない場合は、差を仕様に記録して再承認を受ける」

**BR6.4（判定）**
- 変更前: 「判定は GO / NO_GO / inconclusive の 3 値。…G2 が not_established または inconclusive のとき、NO_GO を効果不存在の根拠にしない旨を interpretation_constraints に必ず含める」
- 変更後: 「**科学的判定は常に `inconclusive`**（理由 `verdict_reasons`: `method_unvalidated`（常に）、`quality_gate_failed:<ID>`（L1））。実行の失敗は `not_applicable`。**旧 Gate の GO / NO_GO は、科学的判定とは別の項目（`legacy_gate`、種別 `descriptive_legacy`）で、科学的判定の値として使わない。** 旧 Gate が NO_GO のとき、またはどの基準も閾値を満たさないとき、効果の不存在の根拠にしない旨を `interpretation_constraints` に必ず含める。G2 は常に `inconclusive` のため、この制約は常に適用する」

**BR6.5（新規）: ゼロ閾値の特異性対比（探索的）**
- 「各『部位 × 軸』について、matched 方向の傾きと、K = 5 の random 方向（および直交方向）の傾きの平均との差（特異性の対比）を、ゼロを基準にした探索的解析として報告する。区間は pair_id 単位のブートストラップ（BR2.2 と同じ流儀）。p 値を報告する場合は、ペアごとに matched と K 本の対照の K + 1 個の結果のラベルを入れ替える並べ替え（B_perm ≥ 10⁵、seed を固定して記録、片側 p = (b + 1)/(B_perm + 1)）で、`p_type: exploratory` と U0 の NFR2.8 の注記（交換可能性は検証不能、第一種の誤りの制御を主張しない）を併記する。**この解析は探索的で、判定、旧 Gate、成功基準に使わない。** 特異性の旧 Gate の閾値（0.05）はこの解析とは無関係」

**BR6.6（新規）: 旧 Gate と確認的判定の区別**
- 「旧 Gate の結果を、科学的判定と誤認されない形で記録・表示する。(1) `summary.json` の `legacy_gate` に `kind: descriptive_legacy`、既存関数の出力の文字列（`GO`、`GO (Valence-only)`、`NO_GO` など）、セルごとの基準の値と区間、`correction: none` を記録する。(2) `results_table.csv` の旧 Gate の行は `criterion_pass` を `null` にする（閾値の比較の真偽は `legacy_gate` にだけ置く）。(3) 人が読む表と文書では、旧 Gate の結果に『旧 Gate・記述的』と付け、『確認的』『成立』『合格』の語を使わない。(4) `rebuttal_draft.md` などで引用するときは、既存 Gate 方式の記述的な結果と明記する」

**BR7.1（探索と確認の分離）**
- 変更前: 「結果は、探索の結果（Discovery: …）と、確認の結果（Confirmation の Gate 判定）を別の表にして報告する。Discovery の結果を確認の判定に混ぜない」
- 変更後: 「結果は、探索の結果（Discovery: 層ごとの R²、選択された層）と、Confirmation の評価結果（記述的）を別の表にして報告する。Discovery の結果を Confirmation の評価に混ぜない。**Discovery / Confirmation の分割は、選択の漏れを防ぐ設計上の分離で、確認的検定の採用を意味しない**」

**BR7.2（G3 本番の承認）**
- 変更前: 「G3 の production は、G2 の結果確認の後に、個別承認を受ける。契約 C7 の検証…を実行時に行い、g2_verdict.json の SHA-256 を manifest に記録する。G2 が established でない場合は、原則停止し、解釈上の制約を明記した本人の追加承認を要する」
- 変更後: 「G3 の production は、G2 の結果確認の後に、**run_id ごとの個別承認**を受ける。契約 C7 の検証（g2_verdict.json の存在、形式、参照先のハッシュ、G2 の manifest が success かつ production）を実行時に行い、g2_verdict.json の SHA-256 を manifest に記録する。**G2 は常に `inconclusive`（U1 の BR3.4）のため、G3 の production は常に、解釈上の制約を明記した本人の追加承認を要する。追加承認があれば、G2 が `inconclusive` でも G3 の production を実施できる。自動承認はしない**。追加承認の参照と、承認された解釈上の制約を、manifest の `g2_additional_approval`（6.1 の提案）に記録する。追加承認の参照の文字列は、実際の承認を保証しない（C4 の注記）」

### 2.3 `functional-spec.md`

| 節 | 変更前 | 変更後 |
|---|---|---|
| §1 | 「G2（陽性対照）の結果確認が、G3 本番の承認条件です」 | 「**G2 の結果確認と、G2 が `inconclusive` であることを踏まえた本人の個別の追加承認が、G3 本番の条件です**。…**G3 は確認的判定を行わず、結果は記述的に報告します**」 |
| §3 表「主判定の閾値」 | 傾き ≥ 0.1 … 既存の `gate_criteria`（Q4） | 「**旧 Gate の閾値（記述的・過去との比較用）**: 傾き 0.1、特異性 0.05、必要性 0.05、話題 TVD 0.15。既存の `gate_criteria`（Q4）。確認的な基準ではない」 |
| §3 表「副次（記述のみ）」 | G1-b の recalibration と同じ規則の判定 | 同左に、「ゼロ閾値の特異性対比（探索的。BR6.5）」を追加 |
| §3 表「複数比較」 | 確認的 family と追加 family、それぞれ Holm | 「確認的 family なし。Holm は表示用（BR6.2）。探索的 p 値は BR6.5」 |
| §4 W3 | 部位 × 軸の p_cell を Holm で判定し GO / NO_GO / inconclusive | 「部位 × 軸ごとに、4 指標と区間、旧 Gate の記述的結果、特異性の対比（探索的）、層別のゲートの状態を記録し、科学的判定は常に `inconclusive`（理由を列挙）。旧 Gate の GO / NO_GO は科学的判定ではない」 |
| §4 W4 の 6 | G2 の結果確認（C7）の後、Confirmation 評価の本番 | 「G2 の結果確認（C7）と、**G2 が `inconclusive` の場合の追加承認**（run_id ごと）の後、Confirmation 評価の本番」 |
| §5 の 3、4 | 「…閾値を満たさないことは、効果の不存在の証拠ではない」「G2 が established でない場合、…NO_GO を…」 | 3: 「旧 Gate の閾値は、この測定系の自然な差（約 0.02〜0.07）に比べて大きい（G1-b の確認）。**閾値を満たさないことは、効果の不存在の証拠ではない**」。4: 「**G2 は常に `inconclusive` のため、旧 Gate の NO_GO を効果不存在の根拠にしない**」。**追加**: 「7. 確認的検定を採用していない。探索的 p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない。8. 過去の 192 ペアの使用による独立性の限界は変わらない（BR4.2）」 |
| §7 | 「G2 が established でない → 原則停止。本人の追加承認」 | 「G2 は常に `inconclusive` → **常に、本人の追加承認（解釈上の制約つき、run_id ごと）を要する。なければ停止**」。「G2 の追加承認の参照が manifest にない → 拒否（提案の項目 `g2_additional_approval`）」を追加 |
| §8 CPU テスト | (5) Holm、(6) 三値の判定 | (5) Holm は表示用、(6) **科学的判定が常に `inconclusive` で、旧 Gate の値と混ざらない**。追加: (12) 旧 Gate が既存 `evaluate_go_no_go_gate` と同じ入力で一致、(13) ゼロ閾値の特異性対比と探索的 p 値の注記、(14) 旧 Gate の表示ラベルと `criterion_pass: null` |
| §9 | O1〜O3、C1〜C3 | **U2-O4（新規）**: 探索的 p 値の並べ替えの設計（対照の K + 1 個のラベル、直交方向の扱い）の確定。実装の承認の前 |
| §10 | FR5.8 は BR6.2 | FR5.8 は BR6.2、BR6.5。FR2.6 は BR6.4、BR6.6、BR7.1、BR7.2 |

### 2.4 `entities.md`

| エンティティ | 変更前 | 変更後 |
|---|---|---|
| `G3Spec` | `gate_thresholds`（主判定）、`family_confirmatory`、`family_additional` | `gate_thresholds` を `legacy_gate_thresholds`（記述的。値は同じ）に改名。`family_confirmatory`、`family_additional` を `holm_display_families`（表示用）に統合。追加: `p_exploratory`（{method: M5 型, B_perm ≥ 10⁵, seed}、設計は U2-O4） |
| `GateCellResult` | `p_cell`、`decision` ∈ {GO, NO_GO, inconclusive}、`intervals` に Holm 調整済み | `p_cell` を削除。`decision` を `legacy_gate_decision`（既存関数の出力の文字列。記述的）に置換。追加: `specificity_contrast`（{estimate, ci}、探索的）、`p_exploratory`。`intervals` は 95% と Holm 表示用 |
| `G3Result` | `interpretation_constraints` ほか | 追加: `scientific_verdict`（`inconclusive` または `not_applicable`）、`verdict_reasons`、`gates`（L1、L2、`statistical_criteria: not_adopted`）、`legacy_gate`（種別 `descriptive_legacy`）、`g2_additional_approval`（production のとき必須） |

### 2.5 `holds-and-checks.md`

| 項目 | 変更前の状態 | 変更後の状態 |
|---|---|---|
| C2（Gate の判定方式、Holm の水準） | 条件つき承認（7 条件） | 条件 (1) 積集合の検定、(2) 補正前の区間だけで GO を宣言しない、(3) p 値の計算方法の固定、(6) 実装できない場合の再承認、(7) U1 との整合は**確認的判定を行わないため適用しない（表示用）**。(4) 既存 Gate の保存は**主たる記述的結果として維持**、(5) `pre_V`/`pre_A` は探索的で独立した確認的証拠と主張しない、は**維持** |
| U2-O4（新規） | — | 探索的 p 値の並べ替えの設計。実装の承認の前に固定 |
| O1〜O3、C1、C3 | — | 変更なし |

## 3. U2 の NFR の差分

| ID | 変更前（要旨） | 変更後 |
|---|---|---|
| NFR2.23 | 確認的判定は、確認的 family と追加 family を別に Holm（片側 FWER 0.025）で行う。p 値の方法は NFR2.3（未決）に従い、確定するまで確認的 GO を宣言しない | 「**確認的判定は行わない**（U0 の NFR2.3、NFR2.7。NFR-O1a 決定済み、将来の検討は NFR-O1b）。Holm は表示用、探索的 p 値は `p_type: exploratory`（U0 の NFR2.8 の注記）。旧 Gate は補正なしの記述的結果として維持し、科学的判定と分けて記録する」 |
| NFR2.24（新規） | — | 「**出力契約の整合と旧 Gate の区別**: C6・C7 の既存の項目を削除・改名せず、`scientific_verdict` を `inconclusive` または `not_applicable`、`criterion_pass` を `null` に限る。旧 Gate は `legacy_gate`（`descriptive_legacy`）に記録し、BR6.6 の表示規則に従う。追加の項目は契約変更の承認に従う」。検証: 出力の項目の検証テスト（既存の項目の欠落なし、確認的な値なし、旧 Gate の種別とラベル） |
| NFR3.21（新規） | （NFR3 は継承のみ） | 「**互換性**: 新しい run の出力にのみ適用する。既存の V3 Gate の出力（`v3_gate_decision.json`）、G1・G1-b・RQ1・RQ2・RQ3 の保存結果、旧 manifest は変更しない。G3 の run はまだ存在しない」。検証: 既存の結果・manifest のダイジェストの不変 |
| NFR4.21 | 11 群に (12) 4 基準の AND 判定と積集合の検定の整合、(13) 既存関数との副次判定の一致、を加えた 13 群 | 「3.1 の §8 の群（改訂後）に、(12) 旧 Gate と既存関数の一致、(13) 特異性の対比と探索的 p 値の注記、(14) 旧 Gate の表示ラベルと `criterion_pass: null` を加える。新規コードの行カバレッジ 80% 以上」 |
| NFR4.22 | O1、O2、O3、C2 の条件が解決するまで実装と GPU 実行を承認しない | 「O1、O2、O3、**U2-O4**、C2 の維持する条件（旧 Gate の保存）が解決するまで…」 |
| NFR1.21、NFR2.21、NFR2.22、NFR5.21 | — | **変更なし**（独立性の限界 NFR2.22 を維持） |
| `tech-stack-decisions.md` | 既存 Gate、統計 | 「旧 Gate（記述的）」「U0 の共通モジュール（区間、探索的 p 値、Holm の表示）」に追記 |
| `traceability.json`（NFR） | NFR2 → 2.21〜2.23、NFR3 は N/A | NFR2 → 2.21〜2.24、NFR3 → 3.21 |
| `traceability.json`（FD） | FR5.8 → BR6.2、FR2.6 → BR6.4、6.1…7.2 | FR5.8 → BR6.2、BR6.5。FR2.6 → BR6.4、BR6.6、BR7.1、BR7.2 |

## 4. U4（G5）の Functional Design と NFR の差分

### 4.1 判定の構造

| 層 | 内容 | 状態 |
|---|---|---|
| **L1 実行・品質ゲート** | E-1 split の一致（BR4.1）、E-2 恒等置換が許容誤差以内、E-3 U0 の manifest・保護・承認、**E-4 変換の学習の安定性（BR2.8）**、E-5 結果の欠落がない | 不合格 → `quality_gate_failed:<ID>`。E-4 の不合格は、その条件（P、OP、必要なら O）を `exploratory_only` と表示 |
| **L2 評価の記録** | 陽性対照（Self → Self、Reader → Reader）の記述的な状態、自然な差 n_i の符号と大きさ、有効ランク | 下記 BR3.4 の記述的な状態。基準なし |
| **L3 統計的成立条件** | 採用なし（空） | `method_unvalidated` を常に記録 |

科学的判定は常に `inconclusive`。条件ごとの表示値は `inconclusive` または `exploratory_only`（`established`、`not_established` は予約）。

### 4.2 `rules.md`

**BR3.3（陽性対照が検出されない場合）**
- 変更前: 「Self → Self の陽性対照が、ある軸で成立しない場合、その軸の Reader → Self の結果（R、O、P、OP）を効果不存在の証拠として扱わない（判定不能または探索的）。Reader → Reader だけが成立しても、Self の recipient 側の感度が保証されたとは解釈しない」
- 変更後: 「Self → Self の陽性対照が、ある軸で**検出されない（BR3.4 の `not_detected`）、または評価できない（`not_evaluable`）場合、その軸の Reader → Self の結果（R、O、P、OP）に `interpretation_flag: sensitivity_limited` を付け、検出感度の不足の可能性を interpretation_constraints に明記する。この場合、Reader → Self の結果を効果不存在の証拠として扱わない**（`exploratory_only` として表示）。Self → Self が検出されないことは、介入感度の不足と効果の不存在を区別できない。Reader → Reader だけが検出されても、Self の recipient 側の感度が保証されたとは解釈しない」

**BR3.4（陽性対照の記述的な状態）**
- 変更前: 「陽性対照の成立基準（統計量と数値の閾値）は、U1 の H1 の解決後に、根拠のある値で固定する（未決 U4-O4）。固定されるまで、数値の成功基準は置かず、陽性対照の結果は記述的に報告する」
- 変更後: 「**陽性対照の成功基準（数値の閾値）は置かない**（θ の撤廃。U4-O1）。陽性対照の結果は、条件 × 軸ごとに、Δβ_pc = β(matched) − β(random donor) の点推定と 95% 区間を記述的に報告し、**記述的な状態**を付ける: `detected`（区間の下限が 0 を超える）、`not_detected`（区間が 0 を含む、または下限が 0 以下）、`not_evaluable`（自然な差 n_i が評価できない等）。**この状態は成功基準ではなく、ゼロを基準にした記述的な目印**で、判定に使わない。数値の成功基準を将来採用する場合は、根拠を示して再承認（U4-O4。NFR-O1b）」

**BR6.1（主指標）**
- 変更前: 「主指標は射影係数 β = Σ s_i n_i / Σ n_i²（…）。既存 E4 の平均効果 ÷ 平均自然差は、既存 E4 との比較用の記述的副次として併記する」
- 変更後: 「**β = Σ s_i n_i / Σ n_i²（n_i 自身の符号を使う）、matched 対 random donor の差 Δβ(c, x) = β_matched(c, x) − β_random(c, x)、陽性対照の結果を、条件 × 軸ごとに、区間つきで記述的に報告する。いずれも成功の基準にしない。** β は自然な差の平均だけでも大きな値になる構造的な成分を持つ（U1 の保存結果）ため、random donor との差 Δβ を主たる比較量として併記する。既存 E4 の平均効果 ÷ 平均自然差は、既存 E4 との比較用の記述的副次として併記する」

**BR6.2（θ の撤廃）**
- 変更前: 「数値の成功閾値 θ は、U1 の H1 が解決するまで未決とする。…（未決 U4-O1）」
- 変更後: 「**数値の成功閾値 θ は撤廃する**（U1 の H1 の解決と同じ理由: β ≥ θ は非特異的な効果でも超えうる。VAD-729 の値としても根拠がない）。U4-O1 は撤廃として閉じる」

**BR6.3（8 比較）**
- 変更前: 「確認的 family は、R、O、P、OP の 4 条件 × V、A の 2 軸、計 8 比較として事前に固定する。片側 FWER = 0.025、Holm 補正…。補正前の 95% 区間だけで確認的な成立を宣言しない」
- 変更後: 「**8 比較（R、O、P、OP × V、A）は、結果を整理するための一覧として事前に固定し、陽性対照の結果を見て件数を減らさない**。**確認的な family ではなく、FWER を主張しない。** Holm 補正（水準の参考表示: 0.025/8、0.025/7、…、0.025）を表示する場合も、**探索的な参考値**で、確認的な有意性の証拠とは扱わない（`comparison_family: display_only`、`correction_method: holm_display`）。p 値は、ペアごとに matched と K 本の random donor の K + 1 個の結果のラベルを入れ替える並べ替え（B_perm ≥ 10⁵、seed を固定して記録、片側 p = (b + 1)/(B_perm + 1)）の `p_type: exploratory` とし、U0 の NFR2.8 の注記を併記する。ブートストラップは pair_id 単位、B = 1000、seed 42」

**BR6.4（確認的判定を行わない）**
- 変更前: 「閾値や検定方法の根拠が確定しない場合は、確認的な成立判定を行わず、記述的な報告に限定する。…theta、test_statistic、positive_control_criterion のいずれかが null の間は、verdict を exploratory_only とする」
- 変更後: 「**確認的な成立判定は行わない**（U0 の NFR2.3、NFR2.7、NFR-O1a）。復活は NFR-O1b の解決と再承認のみ。結果は記述的に報告する」

**BR6.5（判定の値とゲート）**
- 変更前: 「判定の値は established、not_established、inconclusive、exploratory_only。…not_established…は、陽性対照が成立した軸にのみ許す」
- 変更後: 「**科学的判定は常に `inconclusive`**（理由: `method_unvalidated`（常に）、`quality_gate_failed:<ID>`）。条件ごとの表示値は `inconclusive` または `exploratory_only`（変換の安定性の不合格（BR2.8）、または `sensitivity_limited`（BR3.3））。`established`、`not_established` は予約で使用しない。実行・品質ゲート（L1）、評価の記録（L2）、統計的成立条件（L3。空）を別の項目として記録する。実行の失敗は `not_applicable`」

**BR7.1（事前固定の対象）**
- 変更前: 「…未決の値（θ、検定統計量と帰無仮説、fit_config、陽性対照の基準、random donor の仕様）は、…」
- 変更後: 「…未決の値（探索的 p 値の並べ替えの設計（U4-O2）、fit_config（U4-O3）、陽性対照の記述的な状態の定義（U4-O4）、random donor の仕様（U4-O5））は、実装または GPU 実行の承認の前に固定する」

### 4.3 `functional-spec.md`、`entities.md`、NFR

| 対象 | 変更前 | 変更後 |
|---|---|---|
| spec 冒頭 | 「G5 の統計的判定は、U1 の H1 の解決後に再確認します」 | 「**G5 は確認的判定を行わず、記述的に報告します**（U1 の H1 は θ の撤廃で解決）」 |
| spec §2 表 | 主指標 β、確認的 family 8 比較（FWER 0.025、Holm）、閾値 θ 未決 | 主指標を「β、Δβ（matched − random）、陽性対照を記述的に」、「**結果整理用の 8 比較。Holm は表示用、探索的 p 値は M5 型**」、**θ の行を削除（撤廃）** |
| spec §4 W3 | ブートストラップの Holm、ゲート条件と統計的成立条件の区別、θ などが未決の間は `exploratory_only` | 「記述的指標と探索的 p 値を計算し、層別のゲートの状態と陽性対照の記述的な状態を記録、科学的判定は常に `inconclusive`」 |
| spec §5 | 検定統計量と帰無仮説の提案（H0: Δ ≤ 0）、θ を含む成立条件、ゲート条件（Self → Self の成立ほか） | 「Δβ と陽性対照の記述的な状態（BR3.4）、探索的 p 値の設計（U4-O2）。ゲート条件は L1（E-1〜E-5）。自然な差 n_i の評価可能性は記録のみ（mean\|n_i\| の区間は検出感度の証拠にしない）」 |
| spec §6 | 制約 1〜9 | 制約 2 を「Self → Self が検出されない（`not_detected`、`not_evaluable`）場合、**検出感度不足の可能性**。Reader → Self の結果は `sensitivity_limited` で、効果不存在の証拠にしない」に変更。**追加**: 「10. 確認的検定を採用していない。探索的 p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない」「11. β は自然な差の平均だけでも大きな値になりうる。Δβ は感情の内容と話題・文脈の転移を区別できない」。制約 3（独立性の限界）、8（P と OP）は**維持** |
| spec §8 | θ、検定統計量、陽性対照の基準が null → `exploratory_only` | 「確認的な判定を出力しない。fit_config、random_donor_spec が null → 承認しない」 |
| spec §9 テスト | (5) Holm、(8) 陽性対照が不成立のとき…、(9) 閾値が null のとき確認的な判定をしない | (5) Holm は表示用、(8) **陽性対照が `not_detected` のとき `sensitivity_limited` と制約の記録**、(9) **θ が存在せず、確認的な値（established、not_established）が出力されない**。追加: (12) 探索的 p 値の注記（NFR2.8）、(13) 陽性対照の記述的な状態（`detected`、`not_detected`、`not_evaluable`）の導出 |
| spec §10 | U4-O1〜O7 | **U4-O1: 撤廃（閉）**。**U4-O2**: 「探索的 p 値の並べ替えの設計」に変更。**U4-O4**: 「陽性対照の記述的な状態の定義の確認（数値基準は置かない。将来の採用は NFR-O1b）」に変更。O3、O5、O7 は変更なし。O6 は解決済み |
| spec §11 | FR5.8 → BR6.3、BR6.4 | FR5.8 → BR6.3、BR6.4（変更なし）。FR5.6 に BR6.2（撤廃）を維持 |
| entities `G5Spec` | `test_statistic`、`theta`、`positive_control_criterion`、`family_confirmatory`、`fwer` | `theta` を**削除**。`test_statistic` を `p_exploratory`（設計は U4-O2）、`positive_control_criterion` を `positive_control_definition`（記述的。ゼロを基準）、`family_confirmatory` を `comparison_set_8`（結果整理用）、`fwer` を `holm_display` に置換 |
| entities `PositiveControl` | `established` ∈ {boolean, null}（基準は U4-O4） | `signal_status` ∈ {detected, not_detected, not_evaluable}（記述的。成功基準ではない） |
| entities `ConditionStatistics` | `beta`、`beta_minus_random`、`e4_ratio`、`p_value` | `beta_minus_random` を主たる比較量（`delta_beta`）として維持。`p_value` を `p_exploratory`（`p_type: exploratory`）に置換 |
| entities `ConditionVerdict` | `verdict` ∈ {established, not_established, inconclusive, exploratory_only}、`gate_conditions`、`reasons` | `verdict` の許容値を {inconclusive, exploratory_only}（established、not_established は予約）。`gates`（L1 別）、`verdict_reasons`、`interpretation_flag`（`sensitivity_limited`）に置換 |
| entities `G5Result` | `statistics`、`verdicts`、… | 追加: `scientific_verdict`（`inconclusive` または `not_applicable`）、`verdict_reasons`、`gates`、`positive_control_status` |
| NFR2.43 | 確認的 family は 8 比較（片側 FWER 0.025、Holm）。p 値の方法は NFR2.3（未決）、確定まで `exploratory_only`。θ は U1 の H1 の解決後 | 「**確認的判定は行わない**（U0 の NFR2.3、NFR2.7、NFR-O1a。将来は NFR-O1b）。8 比較は結果整理用で件数を固定。Holm は表示用、p 値は探索的（NFR2.8 の注記）。θ は撤廃」。検証: 比較件数が 8 で固定、確認的な値が出力されないテスト |
| NFR2.44（新規） | — | 「**出力契約の整合**: C9・C6 の既存の項目を削除・改名せず、`scientific_verdict` を `inconclusive` または `not_applicable`、`criterion_pass` を `null` に限る。追加の項目は契約変更の承認に従う。`positive_control_status` は記述的で成功基準ではないと明記」 |
| NFR3.42（新規） | — | 「**互換性**: 新しい run の出力にのみ適用する。既存 E4、R4、R5 の保存結果、V1 のキャッシュ、旧 manifest は変更しない。G5 の run はまだ存在しない」 |
| NFR4.41 | 受け入れ条件 (1)〜(4)、11 群 + 学習の安定性 1 群 | CPU テストの群を spec §9 の改訂後に合わせる（確認的判定が出力されないこと、`sensitivity_limited` を含む）。U4-O1 は撤廃として管理表から閉じ、**U4-O2〜O5、O7 を継続** |
| NFR2.41、NFR2.42、NFR3.41、NFR5.41 | — | **変更なし** |
| `traceability.json`（NFR） | NFR2 → 2.41〜2.43、NFR3 → 3.41 | NFR2 → 2.41〜2.44、NFR3 → 3.41、3.42 |

## 5. U1 BR3.5 の最小修正案（今回は U1 の正本を変更しない）

- **対象**: U1 `functional-design/rules.md` の BR3.5 の `statement` のみ。`category`、`applies_to`、`trigger`、`logic`、`violation`、`source` は変更なし。
- **変更前**: 「G2 の判定は、既存の V3 Gate の GO / NO_GO とは別の項目として記録する。P1 が not_established でも、測定系全体が無効とは断定しない。否定的結果（not_established）と判定不能（inconclusive）を区別して保存する」
- **変更後**: 「G2 の判定（常に inconclusive）は、既存の V3 Gate の GO / NO_GO とは別の項目として記録する。Δβ や β が小さい、または区間が 0 を含む場合も、測定系全体が無効とは断定せず、効果不存在とも解釈しない。実行の失敗（not_applicable）と科学的な判定不能（inconclusive）を区別して保存する（否定的結果の宣言 not_established は予約で使用しない）」
- **理由**: 「P1 が not_established でも」は、BR3.2 で `not_established` が予約になったため、到達しない前提を含む。意味の変更はなく、現在の運用（BR3.1〜3.4）への整合のみ。
- **影響**: BR の ID と `traceability.json`（FR1.5 → BR3.5）は不変。契約への影響なし（C6 の `negative_result: false` と整合）。再承認: **U1 の正本の修正に当たるため、承認を求める**。

## 6. 契約の影響（C2、C6、C7、C9）と、旧 Gate の区別

### 6.1 C2（manifest）: 追加項目の提案（**再承認を要する**）

| | 内容 |
|---|---|
| **変更前** | 追加承認を記録する項目はない（0 節）。`g2_verdict_sha256`、`upstream_runs`、`approval`（その run 自身の承認）のみ |
| **変更後（案）** | 任意項目 `g2_additional_approval: {ref: <追加承認の記録への参照の文字列>, g2_verdict: <inconclusive など>, constraints_acknowledged: [<承認された解釈上の制約>], recorded_at: <日時>}`（G3 の production のとき、G2 の `verdict` が `established` 以外なら必須。それ以外は null） |
| **検証** | production の G3 で、`g2_verdict` が `established` 以外のとき `ref` が空なら実行を拒否（C7 の失敗時の振る舞いの行「G2 が not_established または inconclusive、追加承認なし → 停止」を実装する項目）。**`ref` の存在は実際の承認を保証しない（C4 の注記と同じ限界）** |
| **互換** | 項目の追加のみ。`manifest_schema_version` は 2 のまま。既存の読み手は無視する。G3 の run はまだ存在しない。C2 の所有者は U0 のため、**U0 の契約として再承認** |

### 6.2 C6（結果）: 追加と値域の限定（**再承認を要する**）

| 項目 | 変更前 | 変更後（案） |
|---|---|---|
| 値域の限定 | 2026-11-14 に U1（G2）に限定（`inconclusive` / `not_applicable`、`negative_result: false`、`pass: null`） | **U2（G3）と U4（G5）にも同じ限定を適用**（契約本体の enum は変更しない。established、not_established は予約） |
| `gate_decision`（G3 のみ） | 既存の V3 Gate の判定の文字列または null。成立の判定とは別 | **意味は維持**。追加: `gate_decision_kind: descriptive_legacy`（G3 で `gate_decision` を書くときは必須）。`gate_decision` は旧 Gate の記述的な結果で、科学的判定ではない |
| `legacy_gate`（G3 のみ、新規・任意） | — | `{kind: descriptive_legacy, decision: <既存関数の出力の文字列>, cells: [{position, axis, criteria: {slope, specificity, necessity, topic_tvd: {value, ci_lower, ci_upper, threshold}}, decision}], correction: none, note: <旧 Gate の方式と閾値は過去との比較用>}` |
| `results_table.csv`（G3） | `criterion_pass` は「事前固定した成功基準」の真偽 | **旧 Gate の行は `criterion_pass` を `null`**（閾値の比較の真偽は `summary.json` の `legacy_gate` にだけ置く）。`comparison_family: display_only`、`correction_method: none`（旧 Gate）または `holm_display` |
| `positive_control_status`（G5 のみ、新規・任意） | — | `{self_to_self: {V: <detected\|not_detected\|not_evaluable>, A: ...}, reader_to_reader: {...}, note: <記述的。成功基準ではない>}` |
| `specificity_contrast`（G3 のみ、新規・任意） | — | 探索的解析の結果の置き場（`p_type: exploratory`、注記つき）。または `results_table.csv` の `condition` で表す（3.5 の計画で決める） |

旧 Gate が新しい確認的 GO / NO_GO と誤認されないための区別（BR6.6、NFR2.24 の根拠）:
1. **値の分離**: 科学的判定（`scientific_verdict`）の値域に GO / NO_GO はない。旧 Gate の値は別の項目（`legacy_gate`、`gate_decision`）にのみある。
2. **種別の明示**: `gate_decision_kind` と `legacy_gate.kind` を `descriptive_legacy` に固定。
3. **真偽の分離**: 結果表の `criterion_pass` は `null`。
4. **表示の規則**: 『旧 Gate・記述的』のラベル。『確認的』『成立』『合格』の語を使わない。
5. **引用の規則**: `rebuttal_draft.md` などで引用するときは、既存 Gate 方式の記述的な結果と明記する。
6. **既存関数の出力の文字列は変えない**（`GO`、`GO (Valence-only)`、`NO_GO`）。比較可能性のため。

### 6.3 C7（g2_verdict.json）: 変更なし（確認のみ）

- C7 の `verdict` の enum に `inconclusive` があり、G3 の検証（`g3_production_validation`）を通る。`progression_rule` の `u1_consequence`（2026-11-14 追記）が、G2 は常に `inconclusive`、G3 の production は常に追加承認を要する旨を持つ。
- **追加承認の参照の置き場所**は、6.1 の `g2_additional_approval`（C2）。C7 に項目の追加は不要だが、`progression_rule` の「追加の承認の参照」が 6.1 の項目を指す旨の一文を、C7 の `progression_rule` に追記する（意味は変更しない）。**C7 の再承認は、この一文の確認のみ。**

### 6.4 C9（G5 の入出力）: 注記の追加（**再承認を要する。軽微**）

- 変更前: `summary.json: C6 と同じ形式（scientific_verdict を含む）`。
- 変更後: 同左に「**G5 の `scientific_verdict` は `inconclusive` または `not_applicable` に限る。`positive_control_status` と `sensitivity_limited` の記録を含む（6.2）**」を追記。`inputs`、`outputs` の他の項目、`transforms.json`、`rules` は変更しない。
- 互換: C9 は仕様のみで、実装・既存の run はない。

## 7. 既存 run の結果と意味の互換性

- G3、G5 の run と、それぞれの結果ファイルは**まだ存在しない**。
- 既存の V3 Gate（`v3_gate_decision.json`、`run.py` の GO でなければ後続を止める制御）、G1・G1-b・RQ1・RQ2・RQ3 の保存結果、R4・R5、V1 のキャッシュ、旧 manifest の意味は**変更しない**。旧 Gate の閾値と方式を維持するのは、既存の結果と同じ方式での比較を可能にするため。
- 契約への項目の追加は任意項目で、既存の読み手は未知の項目を無視する。U2・U4 の仕様書の SHA-256（`spec_ref`）は変わるが、依存する過去の run はない。
- 既存の独立性の限界（U2 の BR4.1〜4.3、NFR2.22、U4 の BR4.2）は**維持**する。

## 8. 残る未決事項

- **U1**: H2 の最終確認、H3（S2 の許容誤差。GPU dry-run の後）、U1-O1（G-N2 の基準）、BR3.5 の修正（本書 5 節の承認待ち）。
- **U2**: O1（分割 seed）、O2（RQ2 の 15 件の特定）、O3（交差検証、ridge、前処理、同点規則、対照 seed）、**U2-O4（新規: 探索的 p 値の並べ替えの設計）**、C2 の維持する条件。
- **U3**: U3-O1〜O3（今回は変更なし）。
- **U4**: **U4-O1 は撤廃として閉じる**、O2（探索的 p 値の設計に変更）、O3（fit_config）、O4（陽性対照の記述的な状態の定義の確認に変更）、O5（random donor の仕様）、O7（V1 キャッシュ）。
- **U0**: NFR-O1b（将来の確認的検定。復活の唯一の道）、NFR-O2〜O6（O3 の `pytest-cov` は別承認）。
- 契約: C2 の `g2_additional_approval` の項目名・必須条件、C6 の `specificity_contrast` の置き場所（3.5 の計画で確定）。

## 9. 再承認をお願いする内容

1. **U2 の FD の差分**（2 節）: BR5.1、BR6.1〜6.4、BR7.1、BR7.2 の書き換え、BR6.5（ゼロ閾値の特異性対比は探索的）、BR6.6（旧 Gate の区別）の追加、spec・entities・holds・traceability。
2. **U2 の NFR の差分**（3 節）: NFR2.23、NFR4.21、NFR4.22 の書き換え、NFR2.24、NFR3.21 の追加。
3. **U4 の FD・NFR の差分**（4 節）: θ の撤廃（U4-O1 を閉じる）、BR3.3、BR3.4（陽性対照の記述的な状態と検出感度不足の制約）、BR6.1〜6.5、BR7.1、NFR2.43、NFR2.44、NFR3.42、NFR4.41。
4. **U1 BR3.5 の最小修正**（5 節）。承認後に、U1 の正本を変更する。
5. **契約の変更**（6 節）: C2 の `g2_additional_approval`（U0 の契約）、C6 の値域の限定の U2・U4 への拡張と `gate_decision_kind`・`legacy_gate`・`positive_control_status`・`specificity_contrast`、C7 の `progression_rule` への一文、C9 の注記。**契約変更の再承認が必要。**
6. 2.1・4.1 の判定の構造（L1、L2 は記録のみ、L3 は空。科学的判定は常に `inconclusive`）、G2 が `inconclusive` でも個別の追加承認があれば G3 の production を実施できること（自動承認はしない）。

承認を受けるまで、U1〜U4 の正本と `contract-summary.md` は書き換えません。確認的判定を復活させる変更は含みません。

## Assumptions & Open Questions

- 「変更前」の文言は、2026-11-14 時点の U2・U4 の `rules.md`、`functional-spec.md`、`entities.md`、`security-requirements.md` の記載。長い文言は要旨で示し、承認後の更新で全文を置換する。
- 陽性対照の記述的な状態（`detected` など）は、ゼロを基準にした区間の目印で、新しい数値の閾値ではない。数値基準の採用は NFR-O1b の解決後に、根拠を示して再承認する。
- U2 の L2 を将来ゲートにするかは U2-O4 ではなく別の検討事項で、今回は記録のみとした。基準は結果を見る前に固定する。
