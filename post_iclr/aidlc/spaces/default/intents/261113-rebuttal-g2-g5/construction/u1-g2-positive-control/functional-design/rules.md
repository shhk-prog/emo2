# Rules: U1 G2 陽性対照

出典は `requirements` の FR1.1〜FR1.5、FR5.4、FR5.6、FR5.8、`functional-design-questions.md`（Q1〜Q6 と追加の修正）、既存の RQ1 のコードと保存結果です。共通の規則（run_id、manifest、保護、承認の記録）は U0 の `rules.md` に従います。

**2026-11-14 の第 2 段階の再承認で更新**: 確認的判定は採用しない（U0 の NFR2.3、NFR2.7、NFR-O1a）。BR2.1、BR2.3、BR3.1〜BR3.4、BR4.1、BR5.1、BR5.2 を書き換え、BR2.4、BR3.6 を追加した。BR1.1〜1.4、BR2.2、BR3.5、BR4.2、BR6.1〜6.3 は変更なし。

```yaml
rules:
  - id: BR1.1
    statement: 介入の部位は 14 層、prompt_end、POST_MLP_RESID に固定し、モデルは Qwen2.5-1.5B-Instruct、課題は Self とする。ほかの層・位置の探索は行わない
    category: constraint
    applies_to: G2Spec
    trigger: 実行の設定
    logic: IF 設定が層 14、prompt_end 以外を含む THEN 拒否
    violation: 拒否
    source: FR1.1
  - id: BR1.2
    statement: 評価は RQ1 の test 58 ペアで行う。分割は RQ1 と同じ方法（pair_id 単位、train 比 0.7、seed 42）で作り、G1-b の records.csv の test の pair_id 集合と一致することを検証する
    category: validation
    applies_to: G2Spec
    trigger: 実行の開始
    logic: IF 作った test の pair_id 集合が、G1-b の保存結果と一致しない THEN run を failed にする
    violation: failed
    source: FR1.1
  - id: BR1.3
    statement: P1（一次の陽性対照）は、Neutral の入力の実行で、14 層・prompt_end の活性を、同じペアの Clinical の入力の同じ位置の活性で置換する。α を持たない
    category: calculation
    applies_to: ConditionResult
    trigger: P1 の評価
    logic: Clinical の入力の活性を介入なしの実行で捕捉し、Neutral の実行の同じ位置を置換して、81 VA の期待値を計算する
    violation: なし
    source: FR1.2
  - id: BR1.4
    statement: P2（補助の陽性対照）は、d_V、d_A の注入を、α ∈ ±{2, 4, 8, 16} で行う。値は事前固定の探索的な格子で、結果を見て最良の α を選ばず、全 α の結果を保存・報告する。|α| > 2 は既存の結果で妥当性が確認された値ではないことを仕様と結果に明記する。d_V、d_A は RQ1 と同じく train 134 ペアの Reader 予測から推定する
    category: constraint
    applies_to: G2Spec
    trigger: P2 の設定
    logic: IF α の格子を実行の後で変更する THEN 仕様の変更として、記録と再承認を要する
    violation: 拒否
    source: FR1.2
  - id: BR2.1
    statement: 主要な効果量は Δβ(x) = β(P1; x) − β(S1; x) = Σ_i (s_i^P1 − s̄_i^S1) n_i / Σ_i n_i² （軸ごと。s_i^P1 = E[P1_i] − E[Neutral_i]、s̄_i^S1 は、ペア i の S1 の K = 5 本の donor について、ペア内で先に平均した値、n_i = E[Clinical_i] − E[Neutral_i]。いずれも同じ run の値）とする。副次の記述的指標として、β(P1)、β(S1)、中心化した β（ペア特異的な成分）、平均の回復率 s̄/n̄（n̄ が評価可能なとき）、従来の平均効果比（期待方向を揃えたもの。R4 の E4 との比較用）、期待方向を揃えた効果と自然な差を、区間つきで併記する。これらはいずれも成功の基準にしない
    category: calculation
    applies_to: AxisStatistics
    trigger: 集計
    logic: β = Σ s_i n_i / Σ n_i² は n_i 自身の符号を使い、期待の符号は使わない。期待の符号は AIPSY_EXPECTED_DIRECTION（version 1.0.0）で、test の結果を見て選ばない。β は自然な差の平均だけでも大きな値になる構造的な成分を持つ（G1-b の保存結果）ため、成功の基準にしない
    violation: なし
    source: FR1.3
  - id: BR2.2
    statement: 信頼区間は、pair_id 単位のパーセンタイル ブートストラップ（B = 1000、seed 42）で計算する。1 回の再標本でペアの添字を全条件・全軸で共有し、ペアの対応を保つ
    category: calculation
    applies_to: AxisStatistics
    trigger: 集計
    logic: 主解析と同じ流儀（configs/v3_experiments.yaml）
    violation: なし
    source: FR1.3
  - id: BR2.3
    statement: 確認的な family と確認的な p 値は置かない（U0 の NFR2.3、NFR2.7）。p 値を報告する場合は、Δβ のラベル並べ替え（BR2.4）などの探索的な参考値として p_type: exploratory を付け、U0 の NFR2.8 の注記（第一種の誤りの制御を主張しない、交換可能性の仮定の限界、反復回数の増加は妥当性を保証しない）を併記する。Holm 補正（V、A の 2 件。P2 は α × 軸の 16 件）を表示する場合も、確認的な有意性の証拠とは扱わない。補正前の 95% 区間だけでも、成立を宣言しない
    category: policy
    applies_to: AxisStatistics
    trigger: 集計
    logic: Holm は表示用（comparison_family = display_only、correction_method = holm_display）。確認的判定を再開する場合は NFR-O1b の解決と再承認が前提で、H5 の方式はそのとき再検討する
    violation: なし
    source: FR5.8
  - id: BR2.4
    statement: 探索的な p 値は、Δβ について、ペアごとに own donor（P1 の donor）と K = 5 本の random donor（S1）の K + 1 個の結果のラベルを入れ替える並べ替え（B_perm ≥ 10^5、seed を固定して記録）で、片側 p = (b + 1)/(B_perm + 1) とする。帰無仮説は、donor がペア自身のものであるかが結果の分布に影響しないこと
    category: calculation
    applies_to: AxisStatistics
    trigger: 集計
    logic: この p 値が検定するのは「ペアに特異的な転移」で、感情の内容と話題・文脈を分離しない。交換可能性（own と他 donor の結果の分布が帰無のもとで同じであること）はデータから確認できず、診断も妥当性を与えない。B_perm の増加は計算精度の設定で妥当性を保証しない。p_type: exploratory と NFR2.8 の注記を併記する
    violation: 注記の欠落は検証エラー
    source: FR5.8
  - id: BR3.1
    statement: 軸の判定 established は宣言しない（予約）。確認的な成立条件（統計的成立条件）は採用されておらず、復活は NFR-O1b の解決と再承認（U0 の NFR2.9）のみ。回復量の閾値 θ（0.10）は撤廃する。R4 の 12.6% は β と比較不能で（Base、差分の注入、VAD-729 の平均の比）、β ≥ 0.10 は非特異的な効果でも超えるため
    category: policy
    applies_to: AxisVerdict
    trigger: 判定
    logic: 軸の verdict の許容値は inconclusive（established は予約）
    violation: established を出力した場合は検証エラー
    source: FR1.3
  - id: BR3.2
    statement: 軸の判定 not_established は使用しない（予約）。科学的に根拠のある同等性の余白が決まるまで、有意差がない・検出できないことを効果不存在と解釈しない。τ（S2 の数値再現性の許容誤差）を同等性の余白に流用しない
    category: policy
    applies_to: AxisVerdict
    trigger: 判定
    logic: not_established を出力しない
    violation: not_established を出力した場合は検証エラー
    source: FR1.3
  - id: BR3.3
    statement: 軸の判定は inconclusive とし、理由（verdict_reasons）に、method_unvalidated（常に含める）、quality_gate_failed:<ID>（L1 の E-1〜E-4）、evaluability_gate_failed:<ID>（L2 の G-N1、G-N2）のうち該当するものをすべて記録する。実行の失敗（execution_status が failed）と科学的な判定不能を区別する
    category: policy
    applies_to: AxisVerdict
    trigger: 判定
    logic: 理由は列挙で、該当するものすべてを記録する
    violation: method_unvalidated の欠落は検証エラー
    source: FR1.3
  - id: BR3.4
    statement: 全体の判定も inconclusive（理由に method_unvalidated）とし、軸別の判定、L1・L2 の状態、記述的指標を必ず記録する。P2 の結果で判定を変えない。execution_status が failed の run は、g2_verdict.json を作らず、科学的判定を not_applicable とする
    category: policy
    applies_to: G2Verdict
    trigger: 判定
    logic: 軸別の判定から導く（常に inconclusive）
    violation: なし
    source: FR1.3
  - id: BR3.5
    statement: G2 の判定（常に inconclusive）は、既存の V3 Gate の GO / NO_GO とは別の項目として記録する。Δβ や β が小さい、または区間が 0 を含む場合も、測定系全体が無効とは断定せず、効果不存在とも解釈しない。実行の失敗（not_applicable）と科学的な判定不能（inconclusive）を区別して保存する（否定的結果の宣言 not_established は予約で使用しない）
    category: policy
    applies_to: G2Verdict
    trigger: 記録
    logic: gate_decision と scientific_verdict は別のフィールド
    violation: 検証エラー
    source: FR1.5
  - id: BR3.6
    statement: 実行・品質ゲート（L1）、自然差の評価可能性（L2）、統計的成立条件（L3。現在は空）を別の項目として実装・記録する。L1 は E-1 分割の一致（BR1.2）、E-2 S2 の恒等性が τ 以内（BR4.2。τ は数値的再現性・恒等置換の検証にのみ使う）、E-3 U0 の manifest・保護・承認の検証、E-4 必要な条件・軸の結果の欠落がないこと。L2 は G-N1 n̄(x) の 95% 区間が 0 を含まない、G-N2 分母の安定性（N_eff、最大レバレッジ、ブートストラップの分母比の 2.5% 点を記録し、基準を満たす）、G-N3 期待方向との関係の記録（ゲートにはしない）
    category: policy
    applies_to: G2Verdict
    trigger: 判定の記録
    logic: G-N2 の基準は未決（U1-O1）で、基準が決まるまで「未評価」と記録し、満たしたと宣言しない。N_eff、自然差の符号、分母の安定性は記録のみとし、基準を結果に合わせて選ばない
    violation: 層を混ぜた記録は検証エラー
    source: FR1.3
  - id: BR4.1
    statement: sham 対照は、S1（ペア i ごとに、i 以外の 5 ペア（K = 5）を、seed 42 で、実行前に結果を見ずに非復元抽出して donor の集合 D_i として固定し、pair_id の一覧を manifest に保存する。recipient を Neutral i の実行とし、donor の Clinical の活性（同じ層・位置）で置換する。全 58 ペアで評価）、S2（同じペアの Neutral 自身の活性での恒等置換）、S3（P2 と同じノルムのランダム方向の注入。方向は各軸 5 本）を実装する
    category: constraint
    applies_to: ConditionResult
    trigger: sham の評価
    logic: S1 はペア内で donor を先に平均し、β(S1) は各 donor の β の平均と同じ。donor の抽出の乱数性は推定の不確実性に含めない（条件付きの推論）。S3 は P2 の各 α と軸に対して評価し、補助的な対照として扱う
    violation: 拒否
    source: FR1.4
  - id: BR4.2
    statement: S2 の許容誤差は、GPU の dry-run（別の run_id、事前承認）で S2 を実測してから、本番の前に仕様へ固定する。固定されるまで G2 の本番を承認しない
    category: constraint
    applies_to: G2Spec
    trigger: 本番の承認
    logic: IF s2_tolerance が null THEN 本番を承認しない
    violation: 承認しない
    source: FR1.4
  - id: BR5.1
    statement: g2_verdict.json には、全体の判定（inconclusive）、軸別の判定、verdict_reasons、層別のゲートの状態（L1、L2。L3 は not_adopted）、根拠（Δβ と区間を basis.detection に、β(P1) と区間を basis.recovery に criterion_pass: null で、S2 の恒等性を basis.sham に）、記述的な副次指標、探索的な p 値（p_type: exploratory、注記つき）、補助の P2 の結果、解釈上の制約、参照元の run_id と manifest のハッシュを記録する
    category: validation
    applies_to: G2Verdict
    trigger: 判定の記録
    logic: 契約 C7 の既存の項目をすべて持ち、追加の項目（verdict_reasons、gates、p_exploratory）は契約変更の承認（2026-11-14）に従う。p_exploratory は確認的な有意性を表さない
    violation: 検証エラー
    source: FR1.5
  - id: BR5.2
    statement: 解釈上の制約として、次を必ず記録する。(1) 介入は 14 層・prompt_end の 1 つの活性の置換で、ほかの層・位置・方法の結論は含まない、(2) 自然な差の符号が期待方向と一致するかを軸ごとに記録する。G1-b の保存結果では、A 軸で期待方向と n の符号が一致するペアは 29%（期待方向を揃えた平均 −0.050）、V 軸は 59%（+0.025）で、自然差の大半は感情によらず Clinical で下がる一方向のシフトであり、β は n 自身の符号を使うため「期待どおりの感情方向の変化」の再現とは別、(3) 回復量の数値基準（θ）は置かない。有意差がない、または検出できないことを、効果不存在と解釈しない、(4) |α| > 2 の値は探索的、(5) Δβ > 0 は、このペアの donor が別ペアの donor より、このペアの自然差の方向に大きく動かすことを意味し、臨床状態（感情の内容）の転移量が実質的に大きいことは保証せず、感情の内容と話題・文脈の転移を区別できない、(6) 確認的検定を採用していない（U0 の NFR2.3、NFR2.7）。探索的 p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない、(7) Δβ の完全転移での値（合成検証での参考値 0.4〜0.5）は合成条件の下での参考値で、一般的な理論上限として扱わない、(8) G2 は常に inconclusive のため、G3 の NO_GO を効果不存在の証拠にしない
    category: policy
    applies_to: G2Verdict
    trigger: 判定の記録
    logic: 制約の項目が欠ければ検証エラー
    violation: 検証エラー
    source: FR1.5
  - id: BR6.1
    statement: 仮説・反証条件・対照群・指標・数値閾値・成功基準・設定値・統計設計は、この仕様書で実行前に固定し、承認を受ける。固定後の変更は、記録と再承認を要する
    category: policy
    applies_to: G2Spec
    trigger: GPU 実行の承認
    logic: manifest の spec_ref に仕様書の SHA-256 を記録し、実行時に照合する
    violation: 承認しない
    source: FR5.6
  - id: BR6.2
    statement: GPU の実行は、dry-run と本番を別々の run_id で、個別に承認する。実行は本人が srun の中で行い、Claude Code は実行コマンドを提示するのみ
    category: authorization
    applies_to: G2Spec
    trigger: GPU の実行
    logic: U0 の GPU 運用と承認の記録の規則（U0 の rules.md の第 4 群）に従う
    violation: 拒否
    source: FR5.4
  - id: BR6.3
    statement: 実行時間とメモリは暫定の見積りとして扱い、GPU での検証の前に確定値としない。総計算回数は、P2 と S3 を含めて再算出する
    category: policy
    applies_to: G2Spec
    trigger: 承認の提示
    logic: 見積りは functional-spec.md §5。dry-run の実測で更新して再提示
    violation: なし
    source: FR5.4
```
