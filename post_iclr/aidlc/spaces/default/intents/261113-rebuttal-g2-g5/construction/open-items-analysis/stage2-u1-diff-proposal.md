# 第 2 段階: U1（G2）の Functional Design と NFR の差分案

**これは差分案で、未承認です。U1 の 3.1・3.2 の正本、契約 `contract-summary.md`、U2・U4 の文書は変更していません。** 第 3 段階（U2・U4）には含めません。実装、GPU 実行、Git コミット、サブエージェント、依存の追加、3.5 への移行は行っていません。作業はファイルの読み取りと、この文書の作成のみで、フックの拒否は起きていません。

**原則**: この差分は、確認的判定を復活させません。established と not_established は宣言せず、判定は常に `inconclusive`（理由 `method_unvalidated`）です。U0 の NFR2.3、NFR2.7（第 1 段階で承認・反映済み）に従い、U1 の承認済み BR に残る確認的判定の記述を、正式に整理します。

## 1. 変更対象と規則 ID の一覧

| ファイル（`construction/u1-g2-positive-control/`） | 対象の規則・箇所 | 変更 |
|---|---|---|
| `functional-design/rules.md` | BR2.1、BR2.3、BR3.1、BR3.2、BR3.3、BR3.4、BR4.1、BR5.1、BR5.2 | 書き換え |
| 同 | **BR2.4（新規）**、**BR3.6（新規）** | 追加 |
| 同 | BR1.1〜1.4、BR2.2、BR3.5、BR4.2、BR6.1〜6.3 | **変更なし** |
| `functional-design/functional-spec.md` | §1、§2（θ・複数比較・S1 の行）、§3（S1）、§4、§5 W2・W3、§6、§7、§8、§9、Assumptions | 書き換え |
| `functional-design/entities.md` | `G2Spec`、`AxisStatistics`、`AxisVerdict`、`G2Verdict` | 書き換え |
| `functional-design/holds-and-checks.md` | H1、H2、H4、H5、U1-O1（新規行） | 状態の更新 |
| `functional-design/traceability.json` | FR1.3、FR1.5 の target | BR2.4、BR3.6 を追加 |
| `nfr-requirements/security-requirements.md` | NFR2.11、NFR2.12、NFR4.11、NFR4.12、未決事項、**NFR2.13（新規）**、**NFR3.12（新規）** | 書き換え・追加 |
| `nfr-requirements/tech-stack-decisions.md` | 統計の行 | 追記 |
| `nfr-requirements/traceability.json` | NFR2、NFR3 の target | NFR2.13、NFR3.12 を追加 |
| `inception/contract-design/contract-summary.md`（契約） | C6 の `summary.json`、C7 | **項目の追加と値域の限定（4 節）。契約変更として再承認を要する** |

## 2. 差分: Functional Design

### 2.1 判定の構造（実行・品質ゲート、自然差の評価可能性、統計的成立条件の分離）

| 層 | 内容 | 状態 |
|---|---|---|
| **L1 実行・品質ゲート** | E-1 分割の一致（BR1.2）、E-2 S2 の恒等性が許容誤差 τ 以内（BR4.2、H3。**τ は数値的再現性・恒等置換の検証にのみ使う**）、E-3 U0 の manifest・保護・承認の検証、E-4 必要な条件・軸の結果の欠落がない | 満たさない場合は、理由 `quality_gate_failed:<ID>` を記録（判定は `inconclusive`）。`execution_status` が failed なら `not_applicable` |
| **L2 自然差の評価可能性** | G-N1 n̄(x) の 95% 区間が 0 を含まない、G-N2 分母の安定性（N_eff、最大レバレッジ、ブートストラップの分母比の 2.5% 点を記録し、基準を満たす）、G-N3 期待方向との関係の記録（ゲートにはしない） | G-N2 の基準は**未決（U1-O1）**。基準が決まるまで「未評価」と記録し、満たしたと宣言しない。満たさない場合は理由 `evaluability_gate_failed:<ID>` |
| **L3 統計的成立条件** | **現在、採用されたものはない（空）**（U0 の NFR2.3、NFR2.7。NFR-O1a） | 理由 `method_unvalidated` を常に記録。復活は NFR-O1b の解決と再承認（NFR2.9）のみ |

L1、L2、L3 は、結果の記録（`g2_verdict.json`、`summary.json`）で**別の項目**として保存し、互いに混ぜない。判定の導出: 実行が失敗なら `not_applicable`（`g2_verdict.json` を作らない）、それ以外は `inconclusive`（理由に `method_unvalidated` を常に含み、L1・L2 の不合格があれば併記）。

### 2.2 `rules.md`（BR 単位）

**BR2.1（主たる比較の変更）**

- 変更前: 「回復率は射影係数 β = Σ s_i n_i / Σ n_i² （軸ごと、ペア i について s_i = 条件の期待値 − Neutral の期待値、n_i = Clinical の期待値 − Neutral の期待値）とする。期待方向を揃えた効果と、期待方向を揃えた自然な差は、副次として必ず併記する」
- 変更後: 「**主要な効果量は Δβ(x) = β(P1; x) − β(S1; x) = Σ_i (s_i^P1 − s̄_i^S1) n_i / Σ_i n_i²**（軸ごと。s_i^P1 = E[P1_i] − E[Neutral_i]、s̄_i^S1 は、ペア i の S1 の K = 5 本の donor について、ペア内で先に平均した値、n_i = E[Clinical_i] − E[Neutral_i]。いずれも同じ run の値）。**副次の記述的指標**として、β(P1)、β(S1)、中心化した β（ペア特異的な成分）、平均の回復率 s̄/n̄（n̄ が評価可能なとき）、従来の平均効果比（期待方向を揃えたもの。R4 の E4 との比較用）、期待方向を揃えた効果と自然な差を、区間つきで併記する。**これらはいずれも成功の基準にしない。** β は n_i 自身の符号を使い、期待の符号 σ は使わない（AIPSY_EXPECTED_DIRECTION、version 1.0.0）」

**BR2.3（複数比較）**

- 変更前: 「確認的な比較は P1 × {V, A} の 2 件を 1 つの family とし、Holm 補正（片側の水準 0.0125、次に 0.025。…）を適用する。補助的な比較（P2 の α × 軸の 16 件）は別の family で、同じく Holm。補正前の 95% 区間だけで、確認的な成立を宣言しない」
- 変更後: 「**確認的な family と確認的な p 値は置かない**（U0 の NFR2.3、NFR2.7）。p 値を報告する場合は、Δβ のラベル並べ替え（M5）などの**探索的な参考値**として `p_type: exploratory` を付け、U0 の NFR2.8 の注記（第一種の誤りの制御を主張しない、交換可能性の仮定の限界、反復回数の増加は妥当性を保証しない）を併記する。Holm 補正（V、A の 2 件。P2 は 16 件）を表示する場合も、確認的な有意性の証拠とは扱わない。補正前の 95% 区間だけでも、成立を宣言しない」

**BR2.4（新規）: 探索的な p 値の算出**

- 「探索的な p 値は、Δβ について、ペアごとに own donor（P1 の donor）と K = 5 本の random donor（S1）の K + 1 個の結果のラベルを入れ替える並べ替え（B_perm ≥ 10⁵、seed を固定して記録）で、片側 p = (b + 1)/(B_perm + 1) とする。H0: donor がペア自身のものであるかが結果の分布に影響しない。この p 値の帰無仮説は『ペアに特異的な転移（感情の内容と話題・文脈を分離しない）』であり、交換可能性（own と他 donor の結果の分布が帰無のもとで同じであること）はデータから確認できない」

**BR3.1〜BR3.4（判定規則の全面書き換え）**

| 規則 | 変更前（要旨） | 変更後 |
|---|---|---|
| BR3.1 | 軸の判定 established: (a) β > 0、(b) Δβ > 0、(c) β ≥ θ、(d) mean\|n\| の区間、(e) S2、(f) 検証 をすべて Holm の水準で満たす | **「軸の判定 established は宣言しない（予約）。** 確認的な成立条件（統計的成立条件）は採用されておらず（L3 は空）、復活は NFR-O1b の解決と再承認（U0 の NFR2.9）のみ。θ は撤廃する（R4 の 12.6% は β と比較不能で、β ≥ 0.10 は非特異的な効果でも超えるため）」 |
| BR3.2 | 軸の判定 not_established: (d)(e)(f) を満たし、β の上限 < θ | **「not_established は使用しない（予約）。** 科学的に根拠のある同等性の余白が決まるまで、有意差がない・検出できないことを効果不存在と解釈しない。τ（数値の再現性の許容誤差）を同等性の余白に流用しない」 |
| BR3.3 | inconclusive: established にも not_established にも当たらない場合 | **「軸の判定は `inconclusive` とする。理由（`verdict_reasons`）は、`method_unvalidated`（常に含める）、`quality_gate_failed:<ID>`（L1 の E-1〜E-4）、`evaluability_gate_failed:<ID>`（L2 の G-N1、G-N2）を、該当するものすべて」** |
| BR3.4 | 全体: 両軸 established → established、両軸 not_established → not_established、それ以外 → inconclusive | **「全体の判定も `inconclusive`（理由に `method_unvalidated`）。軸別の判定、L1・L2 の状態、記述的指標を必ず記録する。P2 の結果で判定を変えない。`execution_status` が failed の run は `not_applicable`」** |

**BR3.6（新規）: 層の分離**

- 「実行・品質ゲート（L1）、自然差の評価可能性（L2）、統計的成立条件（L3）を別の項目として実装・記録する。τ は L1 の E-2 にのみ使う。L2 の G-N2 の基準は U1-O1 として未決で、**N_eff、自然差の符号、分母の安定性は記録のみとし、基準を結果に合わせて選ばない**」

**BR4.1（S1 の donor の定義）**

- 変更前: 「S1（別のペアの Clinical を donor にした置換。5 通りの donor 対応を seed 42 で固定し、全 58 ペアで評価）…S1 は donor が自分自身のペアにならないように選ぶ」
- 変更後: 「S1: ペア i ごとに、**i 以外の 5 ペア（K = 5）を、seed 42 で、実行前に（結果を見ずに）非復元抽出して donor の集合 D_i として固定し、`pair_id` の一覧を manifest に保存する**。S1 は、recipient を Neutral i の実行とし、donor の Clinical の活性（同じ層・位置）で置換する。ペア内で donor を先に平均し、β(S1) は各 donor の β の平均と同じ。donor の抽出の乱数性は推定の不確実性に含めない（条件付きの推論）。S2、S3 は変更なし」

**BR5.1（`g2_verdict.json` の記録）**

- 変更前: 「g2_verdict.json には、全体の判定、軸別の判定、根拠（β、信頼区間、sham との差、回復率）、補助の P2 の結果、解釈上の制約、参照元の run_id と manifest のハッシュを記録する」
- 変更後: 「…全体の判定（`inconclusive`）、軸別の判定、**`verdict_reasons`、層別のゲートの状態（L1、L2。L3 は `not_adopted`）、根拠（Δβ と区間を `basis.detection` に、β(P1) と区間を `basis.recovery` に（`criterion_pass: null`）、S2 の恒等性を `basis.sham` に）、記述的な副次指標、探索的な p 値（`p_type: exploratory`、注記つき）**、補助の P2 の結果、解釈上の制約、参照元の run_id と manifest のハッシュを記録する」

**BR5.2（解釈上の制約）**

- 変更前: (1) 1 つの活性の置換、(2) 自然な差の符号が期待方向と一致するか、(3) θ = 0.10 は較正基準、(4) |α| > 2 は探索的、(5) G2 が not_established または inconclusive のとき G3 の NO_GO を効果不存在の証拠にしない
- 変更後:
  1. 介入は 14 層・`prompt_end` の 1 つの活性の置換で、ほかの層・位置・方法の結論は含まない（変更なし）。
  2. **自然な差の符号が期待方向と一致するかを軸ごとに記録する。G1-b の保存結果では、A 軸で期待方向と n の符号が一致するペアは 29%（期待方向を揃えた平均 −0.050）、V 軸は 59%（+0.025）で、自然差の大半は感情によらず Clinical で下がる一方向のシフト。β は n 自身の符号を使い、「期待どおりの感情方向の変化」の再現とは別。**
  3. **回復量の数値基準（θ）は置かない。有意差がない、または検出できないことを、効果不存在と解釈しない。**
  4. |α| > 2 は探索的（変更なし）。
  5. **Δβ > 0 は、このペアの donor が別ペアの donor より、このペアの自然差の方向に大きく動かすことを意味し、臨床状態（感情の内容）の転移量が実質的に大きいことは保証せず、感情の内容と話題・文脈の転移を区別できない。**
  6. **確認的検定を採用していない（U0 の NFR2.3、NFR2.7）。探索的 p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない。**
  7. **Δβ の完全転移での値（合成検証での参考値 0.4〜0.5）は、合成条件の下での参考値であり、一般的な理論上限として扱わない。**
  8. G2 が `inconclusive` のとき、G3 の NO_GO を効果不存在の証拠にしない（変更なし。判定は常に `inconclusive` のため、常に適用）。

### 2.3 `functional-spec.md`（セクション単位）

| 節 | 変更前 | 変更後 |
|---|---|---|
| §1 目的 | 「…ただし成立の判定と、既存の V3 Gate の GO 判定は別です（BR3.5）」 | 「…**判定は、確認的検定を採用していないため常に `inconclusive`（理由 `method_unvalidated`）で、Δβ と記述的指標を報告します。** G2 の記録と、既存の V3 Gate の GO 判定は別です（BR3.5）」 |
| §2 表「回復率の閾値 θ」行 | θ = 0.10（R4 の 12.6% を参考） | **行を削除**（§6 に撤廃の理由） |
| §2 表「複数比較」行 | Holm（確認的 2 件、補助 16 件を別 family） | 「確認的 family なし。Holm は表示用（V・A の 2 件、P2 の 16 件）。探索的な p 値は M5（B_perm ≥ 10⁵）」 |
| §2 表「S1 の donor」行 | 各ペアに別ペアの Clinical を 5 通り、seed 42 で固定 | 「各ペア i に、i 以外の 5 ペアを seed 42 で実行前に非復元抽出（`pair_id` の一覧を manifest に保存）」 |
| §2 表（追加行） | — | 「主要な効果量 Δβ = β(P1) − β(S1)」「自然差のゲート G-N1〜G-N3、基準 U1-O1 は未決」 |
| §3 S1 | 「P1 と同じ置換を、別のペアの Clinical の活性で行う（5 通りの donor の平均を 1 ペアの値とする）」 | BR4.1 の定義（D_i、ペア内で先に平均） |
| §4 統計の定義 | 回復率 β(c) が主、期待方向を揃えた効果が副次、自然な差の信号は mean\|n_i\| の区間、sham との差は β(P1) − β(S1) | **主: Δβ。副次（記述）: β(P1)、β(S1)、中心化 β、s̄/n̄、従来の平均効果比、期待方向を揃えた効果と自然な差。自然差の評価可能性: n̄ の区間、N_eff、最大レバレッジ、分母比（記録）。mean\|n_i\| の区間は、検出感度の証拠として使わない** |
| §5 W2（CPU の集計と判定） | 「軸ごとに判定（W3）し、`g2_verdict.json` を作る」 | 「記述的指標と探索的 p 値を計算し、層別のゲートの状態を記録して、`g2_verdict.json`（常に `inconclusive`）を作る」 |
| §5 W3（軸の判定） | established / not_established / inconclusive の規則と、Holm の p_axis | 「§2.1 の層（L1、L2、L3 空）と、判定の導出（常に `inconclusive`、理由の列挙）。established と not_established は予約」 |
| §5 W4 | 6. G3 本番の承認（C7 の検証と、G2 の判定に応じた追加承認） | 「**G2 は常に `inconclusive` のため、G3 本番は常に、解釈上の制約を明記した追加承認を要する**」 |
| §6 θ の段落 | 「θ = 0.10: 根拠は…較正基準」 | 「**θ は撤廃**: R4 の 12.6% は β と比較不能（Base、差分の注入、VAD-729 の平均の比）。β は自然差の平均だけで 0.5〜0.6 になる（G1-b の保存結果から）ため、β ≥ 0.10 は非特異的な効果でも超える」 |
| §6 自然な差の符号 | A 軸は期待と逆方向 | BR5.2 の 2（29%、59%、一方向のシフト）に更新 |
| §7 異常系 | 「S2 が許容誤差を超える → 軸の判定は inconclusive」「自然な差の信号がない → inconclusive」 | 「S2 が許容誤差を超える → L1 の不合格（`quality_gate_failed:E-2`）」「G-N1・G-N2 を満たさない → `evaluability_gate_failed:<ID>`」。いずれも判定は `inconclusive` |
| §8 CPU テスト | 9 群 | 9 群のうち (1) β の計算を維持（副次）、(2) 三分類を「判定が常に `inconclusive`、established・not_established を出力しない」に、(3) 全体の判定を同様に、(4) Holm を「表示用」に。**追加 (10) Δβ の定義（ペア内 donor の先の平均、K = 5、`pair_id` 対応）、(11) 層 L1・L2・L3 の分離（τ は L1 のみ）、(12) M5 の探索的 p 値の注記（NFR2.8）** |
| §9 要件の対応 | FR1.3 は BR2.1〜BR2.3、BR3.1〜BR3.4 | FR1.3 は BR2.1〜BR2.4、BR3.1〜BR3.4、BR3.6 |
| Assumptions | θ と α の格子の限界は §6 | θ は撤廃（理由は §6）。U1-O1（G-N2 の基準）は未決 |

### 2.4 `entities.md`

| エンティティ | 変更前 | 変更後 |
|---|---|---|
| `G2Spec` | `theta`（既定 0.10）、`holm_family_confirmatory`（[P1×V, P1×A]） | `theta` を**削除**。`holm_family_confirmatory` を `holm_display_families`（表示用）に改名。追加: `s1_donor_k`（5）、`s1_donor_set`（`pair_id` ごとの donor の一覧）、`evaluability_criteria`（null。U1-O1）、`p_exploratory`（{method: M5, B_perm ≥ 10⁵, seed}） |
| `AxisStatistics` | `beta`、`beta_ci`、`beta_minus_sham_ci`、`natural_abs_mean_ci` ほか | **追加**: `delta_beta`（主）、`delta_beta_ci`。`beta`、`beta_ci` は記述的。`beta_minus_sham_ci` は `delta_beta_ci` に置換。`natural_abs_mean_ci` を削除し、`natural_mean_ci`、`n_eff`、`max_leverage`、`denominator_ratio_q025` を追加 |
| `AxisVerdict` | `verdict` ∈ {established, not_established, inconclusive}、`criteria` | `verdict` の許容値を **{inconclusive}**（established、not_established は予約。コメントに記載）。`criteria` を `gates`（L1、L2 別）と `verdict_reasons` に置換 |
| `G2Verdict` | `verdict` ∈ {established, not_established, inconclusive}、`basis` | `verdict` の許容値を **{inconclusive}**。追加: `verdict_reasons`、`gates`（`execution_quality`、`evaluability`、`statistical_criteria: not_adopted`）、`p_exploratory`。制約の「規則 BR3.4 で導く」を維持（常に `inconclusive`） |

### 2.5 `holds-and-checks.md` と `traceability.json`

| 項目 | 変更前の状態 | 変更後の状態 |
|---|---|---|
| H1（β と θ の整合） | 再承認が必要 | **解決（θ を撤廃。Δβ を主要な効果量。根拠: R4 の 12.6% は β と比較不能、β ≥ 0.10 は非特異的な効果でも超える）** |
| H2（A 軸の期待方向と数式） | 承認待ち | β の数式は記述的指標として維持。**A 軸で 71% のペアが期待と逆（BR5.2 の 2）を追記**。期待方向の変更禁止は維持 |
| H3（S2 の許容誤差） | 未決（GPU dry-run の後） | **変更なし**。τ は L1 の E-2（数値的再現性・恒等置換）にのみ使う（同等性の余白に流用しない） |
| H4（Holm と区間の整合） | 確認済み（反映待ち） | **「確認的判定を行わないため、表示用。NFR-O1a/O1b に参照を更新」として終了** |
| H5（Holm 統一方式、承認済み） | 承認済み | 確認的判定を行わない間は**適用しない（表示用）**。確認的判定を再開する場合に再検討（NFR-O1b） |
| U1-O1（新規行） | — | **G-N2（分母の安定性）の基準値。未決。結果に合わせて基準を選ばない。N_eff、自然差の符号、分母の安定性は記録のみ** |
| `traceability.json` | FR1.3 → BR2.1、BR2.2、BR2.3、BR3.1〜BR3.4 | FR1.3 → BR2.1〜BR2.4、BR3.1〜BR3.4、BR3.6。FR1.5 → BR3.5、BR5.1、BR5.2（変更なし） |

## 3. 差分: NFR（`nfr-requirements/security-requirements.md` ほか）

| ID | 変更前（要旨） | 変更後 |
|---|---|---|
| NFR2.11 | 補正後の判定と信頼区間の整合を既知の入力で検証。p 値の方法は NFR2.3（U0、未決 NFR-O1）に従い、確定前は確認的な established を宣言しない | 「**Δβ の定義（ペア内 donor の先の平均、K = 5、`pair_id` 対応）と、区間・探索的 p 値を、既知の入力で検証する。確認的な成立は宣言しない（U0 の NFR2.3、NFR2.7。NFR-O1a 決定済み、将来の検討は NFR-O1b）。区間と p 値の数値の完全一致は要求せず、方法の限界を明記する**」 |
| NFR2.12 | ゲート条件と統計的成立条件（β の (a)〜(c)）を区別。H5 の統一方式は全体の積集合判定のみより保守的 | 「**実行・品質ゲート（L1）、自然差の評価可能性（L2）、統計的成立条件（L3。現在は空）を別の項目として実装・記録する。τ は L1 の E-2 にのみ使う。G-N2 の基準（U1-O1）は未決で、N_eff、自然差の符号、分母の安定性は記録のみ。H5 の Holm の方式は、確認的判定を行わない間は表示用で、確認的判定を再開する場合に再検討する**」 |
| NFR2.13（新規） | — | 「**出力契約の整合**: U1 の出力（`g2_verdict.json`、`summary.json`、`results_table.csv`）は、C6・C7 の既存の項目を削除せず、値を `inconclusive`、`null`、記述的な報告に限る。追加の項目（`verdict_reasons`、`gates`、`p_exploratory`）は、契約の変更の承認の後に使う」。検証: 「出力の項目の検証テスト（既存の項目の欠落なし、確認的な成立を表す値なし）」 |
| NFR3.12（新規） | — | 「**互換性**: 本変更は新しい run の出力にのみ適用する。既存の run の結果と旧 manifest の意味は変更しない。G2 の run と `g2_verdict.json` は、まだ存在しない」。検証: 「既存の結果・manifest のダイジェストの不変（NFR3.1）」 |
| NFR4.11 | §8 の 9 群に (10) Holm・積集合の検定・成立判定・区間の整合、(11) ゲート条件と統計的成立条件の分離、を加えた 11 群 | 「3.1 の §8 の群（改訂後: (1) β、(2) 判定が常に `inconclusive`、(3) 全体の判定、(4) Holm の表示、(5) `g2_verdict.json` の項目、(6) ペアの添字の共有、(7) S1 の donor、(8) G2 の判定と V3 Gate の判定の分離、(9) 否定的結果の保存）に、(10) Δβ の定義、(11) 層 L1・L2・L3 の分離、(12) M5 の探索的 p 値の注記、を加える。新規コードの行カバレッジ 80% 以上。測定できない状態は合格としない」 |
| NFR4.12 | H1、H2、H4、H3 が解決するまで実装の承認の対象外 | 「**H1 は解決（θ 撤廃）、H4 は終了。H2（数式と A 軸の記述の反映）、H3（S2 の許容誤差。GPU dry-run の後）、U1-O1（G-N2 の基準）が解決するまで、実装（3.5）の計画承認の対象外**。仕様の実質的な変更が必要になれば、変更箇所と影響を提示して再承認を求める」 |
| 未決事項の欄 | 「H1〜H4（3.1）、NFR-O1〜O6（U0）」 | 「H2、H3（3.1）、U1-O1、NFR-O1b、NFR-O2〜O6（U0）。NFR-O1a は決定済み」 |
| NFR1.11、NFR3.11、NFR5.11 | — | **変更なし** |
| `tech-stack-decisions.md` の統計の行 | U0 の共通モジュール（β、積集合の検定、Holm） | 「U0 の共通モジュール（Δβ、区間、探索的 p 値、Holm の表示）」 |
| `traceability.json`（NFR） | NFR2 → NFR2.11、NFR2.12。NFR3 → NFR3.11 | NFR2 → NFR2.11〜NFR2.13。NFR3 → NFR3.11、NFR3.12 |

## 4. 契約 C6・C7 の整合確認と契約変更の要否

### 4.1 確認の結果

| 契約の項目 | 現行 | U1 の新しい値 | 衝突 |
|---|---|---|---|
| C6 `summary.json` の `scientific_verdict` | established / not_established / inconclusive / not_applicable | `inconclusive` または `not_applicable` | なし（値域の部分集合） |
| C6 `negative_result` | true / false | `false`（否定的結果を宣言しない） | なし |
| C6 `verdict_basis[].pass` | true / false / null | `null`（採用された基準がない） | なし |
| C6 `recovery_rate`（G2 のみ） | {estimate, ci_lower, ci_upper} | β(P1) の記述的な値 | なし。意味（回復率）は同じ名前のまま。**β(P1) であり、成功の基準ではない旨を `interpretation_constraints` に記録** |
| C6 `sham_check`（G2 のみ） | {passed, detail} | S2 の恒等性（L1 の E-2） | なし |
| C6 `results_table.csv` の `criterion_id`、`criterion_threshold`、`criterion_pass` | 事前固定した成功基準 | 基準なし（空欄、`criterion_pass` は `null`） | なし（欠測は空欄の規則）。`effect_size` に Δβ、`comparison_family` に `display_only`、`correction_method` に `holm_display` |
| C7 `verdict` | established / not_established / inconclusive | `inconclusive` | なし |
| C7 `basis.detection` | {effect_size, ci, expected_direction_ok} | effect_size = Δβ、`expected_direction_ok` は G-N3（A 軸は false になりうる） | なし |
| C7 `basis.recovery` | {recovery_rate, ci, criterion_pass} | recovery_rate = β(P1)、`criterion_pass: null` | なし |
| C7 `basis.sham` | {passed} | S2 の恒等性 | なし |
| C7 `g3_production_validation` | `g2_verdict.json` の存在、形式、`verdict` の値、参照先のハッシュ | `inconclusive` は有効な値。検証に通る | なし |
| C7 `progression_rule` | established なら G3 の本番へ。not_established または inconclusive は原則停止し、追加承認を要する | 常に `inconclusive` → **G3 本番は常に追加承認を要する** | 矛盾はない。ワークフロー上の帰結として明記 |

### 4.2 契約変更の要否: **要（再承認）**

- **理由**: 判定の理由と層別のゲートの状態、探索的な p 値を記録するために、C6 `summary.json` と C7 に**項目を追加**する必要がある。既存の項目の意味と削除はない（契約の規則では、項目の追加は同じ `manifest_schema_version` の範囲で行える）。
- **追加する項目（案）**: `verdict_reasons: [<文字列>]`（`method_unvalidated`、`quality_gate_failed:<ID>`、`evaluability_gate_failed:<ID>`）、`gates: {execution_quality: {...}, evaluability: {...}, statistical_criteria: "not_adopted"}`、`p_exploratory: {p_type: "exploratory", method, value, B_perm, seed, notes}`。
- **値域の限定**: U1 の出力で、`scientific_verdict` と `verdict` を `inconclusive`（または `not_applicable`）に限る。契約本体の enum は変更せず（established、not_established は予約）、U1 の仕様側で制限する。
- 承認後に、`contract-summary.md` の「契約の変更の記録」に、日付、契約（C6、C7）、変更（上記）、理由（U0 の NFR2.3、NFR2.7）、互換性（項目の追加のみ、既存項目の意味は不変、既存の run なし）を追記する。

## 5. 既存 run の結果と意味の互換性

- G2 の run と `g2_verdict.json` は、**まだ存在しない**。G1-b の保存結果、R4、R5、既存の V3 の結果、旧 R2/R3/G1 の Intent、旧 manifest の意味は変更しない（NFR3.12、U0 の NFR2.7）。
- 契約の項目の追加は、既存の読み手が未知の項目を無視するため、既存の run の manifest に影響しない。
- U1 の仕様書の SHA-256（`spec_ref`）は変わるが、依存する過去の run はない。

## 6. 継続する未決事項

- **U1**: H2（数式と A 軸の記述の反映）、H3（S2 の許容誤差。GPU dry-run の後）、**U1-O1（G-N2 の基準。結果に合わせて選ばない）**。
- **U0 の NFR**: NFR-O1b（将来の妥当な確認的検定）、NFR-O2〜O6（O3 `pytest-cov` は別承認）。
- U2: O1〜O3。U3: U3-O1〜O3。U4: O2〜O5、O7。**第 3 段階（U2・U4）は別途指示まで着手しない。**
- 第 3 段階で、U2 の BR7.2 などの G2 の established を前提とする記述の整理（G3 の本番は常に追加承認）を行う。

## 7. 再承認をお願いする内容

1. 2 節（Functional Design の差分: BR の書き換え、BR2.4・BR3.6 の追加、functional-spec、entities、holds、traceability）。
2. 3 節（NFR の差分: NFR2.11〜2.13、NFR3.12、NFR4.11・4.12、未決事項）。
3. 4 節（契約 C6・C7 の項目の追加と、U1 の値域の限定。契約変更の再承認）。
4. 2.1 節の層の分離（L1、L2、L3 空）と、判定が常に `inconclusive`（`method_unvalidated`）であること。

承認を受けるまで、U1 の 3.1・3.2 の正本と `contract-summary.md` は書き換えません。確認的判定（established、not_established、GO、NO_GO）を復活させる変更は含みません。

## Assumptions & Open Questions

- 「変更前」の文言は、2026-11-14 時点の U1 の `rules.md`、`functional-spec.md`、`entities.md`、`holds-and-checks.md`、`security-requirements.md` の記載。BR・NFR の長い文言は要旨で示し、承認後の更新で全文を置換する。
- G-N2 の基準は未決で、N_eff などの値（V で 19.2、A で 24.6、最大レバレッジ 0.118、0.071。G1-b の保存結果）は参考で、基準にしない。
