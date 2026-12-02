# Rules: U2 G3 独立評価

出典は `requirements` の FR2.1〜FR2.6、FR5.4、FR5.6、FR5.8、`functional-design-questions.md`（Q1〜Q7、要約確認済み）、既存の RQ1/RQ2/RQ3 のコードと保存結果です。共通の規則（run_id、manifest、保護、承認の記録、分割の共通処理）は U0 の `rules.md` に従います。

**2026-11-14 の第 3 段階の再承認で更新**: 確認的判定は採用しない（U0 の NFR2.3、NFR2.7、NFR-O1a）。BR5.1、BR6.1〜BR6.4、BR7.1、BR7.2 を書き換え、BR6.5、BR6.6 を追加した。BR1.1〜1.3、BR2.1〜2.3、BR3.1、3.2、BR4.1〜4.3（独立性の限界）、BR8.1〜8.3、BR9.1 は変更なし。

```yaml
rules:
  - id: BR1.1
    statement: 新しい seed で、emotion 層化の 50% / 50% の pair_id 単位の分割（Discovery、Confirmation）を作る。seed は仕様で実行前に固定し、結果を見て変更しない
    category: constraint
    applies_to: PairSplit
    trigger: 実行の開始
    logic: IF split_seed が null THEN 実行を拒否。分割の共通処理は U0
    violation: 拒否
    source: FR2.1
  - id: BR1.2
    statement: Discovery と Confirmation の pair_id 集合は互いに素で、重複を禁止する。seed と pair_id の一覧を manifest に保存する
    category: validation
    applies_to: PairSplit
    trigger: 分割の作成
    logic: IF 積集合が空でない THEN run を failed にする
    violation: failed
    source: FR2.1
  - id: BR1.3
    statement: Confirmation のデータは、部位選択、方向推定、正則化パラメータの選択、閾値の調整のどれにも使わない。Confirmation の結果を見て層や設定を選び直さない
    category: constraint
    applies_to: SiteSelection
    trigger: Discovery 処理と Confirmation 評価
    logic: Discovery 処理の入力に Confirmation の pair_id が含まれる場合は検証エラー。Confirmation の評価は、Discovery 処理の出力（選択済み設定）のハッシュを manifest に記録した後に行う
    violation: failed
    source: FR2.2
  - id: BR2.1
    statement: 部位選択は、Discovery の隠れ状態（全層）から、Reader 予測の V、A を ridge で予測したときの交差検証 R² が最大の層を、位置 × 軸ごとに選ぶ。因果介入による探索は行わない
    category: calculation
    applies_to: SiteSelection
    trigger: Discovery 処理
    logic: 位置は prompt_end、pre_V、pre_A。全層の R² を保存する
    violation: なし
    source: FR2.2
  - id: BR2.2
    statement: 交差検証の分割数、ridge の正則化の候補、前処理、同点時の選択規則は、実行前に仕様へ固定する（具体値は未決 O3）。層選択と正則化の選択はともに Discovery の内側で完結させる
    category: constraint
    applies_to: G3Spec
    trigger: dry-run の承認
    logic: IF selection_protocol が null THEN dry-run を承認しない
    violation: 承認しない
    source: FR5.6
  - id: BR2.3
    statement: デコード性能が高い部位が因果的に有効とは限らない。この旨を仕様と結果の解釈上の制約に必ず記録する
    category: policy
    applies_to: G3Result
    trigger: 結果の記録
    logic: 制約の項目が欠ければ検証エラー
    violation: 検証エラー
    source: FR2.2
  - id: BR3.1
    statement: 方向 d_V、d_A は Reader 予測を目標にした ridge で、Discovery の隠れ状態だけから、部位ごとに推定し直す。Self 方向との比較は必須としない
    category: calculation
    applies_to: DirectionSet
    trigger: Discovery 処理
    logic: 入力の pair_id が Discovery のみであることを検証する
    violation: 検証エラー
    source: FR2.3
  - id: BR3.2
    statement: random 方向と直交方向の対照は、それぞれ K = 5（RQ1 と同じ）。d_V、d_A と同じノルムにする。seed、方向生成の方法、正規化は事前に固定する（seed の値は未決 O3）
    category: constraint
    applies_to: DirectionSet
    trigger: 対照の生成
    logic: 既存の特異性の評価（generate_control_directions の規約）と整合させる
    violation: なし
    source: FR2.3
  - id: BR4.1
    statement: 過去の分析（RQ1: train 134 / test 58、RQ3: Discovery 96 / Confirmation 96、V1: discovery 96 / confirmation 96）の pair_id 集合と、新しい Confirmation の重なりの件数を記録する。192 ペアのすべてが過去のどれかの分析に使われている事実と、過去の部位選択がどのデータを使ったかを、結果の記録に含める
    category: validation
    applies_to: DataUsageRecord
    trigger: 実行の開始と結果の記録
    logic: 過去の分割は保存結果から再構成し、一致を検証する
    violation: 検証エラー
    source: FR2.4
  - id: BR4.2
    statement: pre_V、pre_A、および相対深度 0.65 は、RQ2 が全 192 ペアで選択・検討した位置であり、新しい Confirmation への選択の漏れを含む。これらの位置の結果は、独立した確認的証拠とは主張しない。独立性は「新しい部位選択の手続き」に限り、「データが新しい」とは主張しない
    category: policy
    applies_to: G3Result
    trigger: 結果の記録
    logic: interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR2.4
  - id: BR4.3
    statement: 感度分析として、RQ2 の因果評価に使われた 15 ペアを Confirmation から除いた結果を併記する。除外後のサンプル数と区間を報告する。15 件の pair_id を保存結果から特定できない場合は、感度分析を実施せず、その旨を記録する（未決 O2）
    category: constraint
    applies_to: GateCellResult
    trigger: 集計
    logic: 感度分析は主判定を置き換えない。サンプルが小さく区間が広い場合は記述のみ
    violation: なし
    source: FR2.4
  - id: BR5.1
    statement: 位置の扱いを区別する。prompt_end は事前指定の位置で、主たる評価（記述的。確認的判定は行わない）に使う。pre_V、pre_A は追加の位置依存性の探索とする。各位置の層選択は Discovery のみで行い、位置ごとの効果量、信頼区間、旧 Gate の記述的結果をすべて報告する
    category: policy
    applies_to: G3Spec
    trigger: 評価の設計
    logic: pre_V は V 軸、pre_A は A 軸の組だけを評価する（交差の組は評価しない。確認事項 C1）
    violation: なし
    source: FR2.2
  - id: BR6.1
    statement: 既存の Gate の閾値（傾き 0.1、特異性 0.05、必要性 0.05、話題 TVD 0.15。configs/v3_experiments.yaml の gate_criteria）と判定方式（補正なしの 95% 区間、軸ごとに 4 基準の積集合、2 値）は、過去の結果との比較用の記述的な結果（旧 Gate）として維持する。確認的な判定の基準ではなく、G3 の科学的結論にも、G3 などの実行許可にも使わない。閾値と方式は、比較可能性のために、結果を見て変更しない（変更は仕様の変更として、記録と再承認を要する）。G1-b の recalibration と同じ規則の判定も、記述的な副次として併記する
    category: policy
    applies_to: GateCellResult
    trigger: 判定
    logic: 旧 Gate の GO / NO_GO は、必ず「記述的な旧 Gate 判定」と表示する
    violation: 拒否
    source: FR5.6
  - id: BR6.2
    statement: 記録の単位は「部位 × 軸」。確認的な family と確認的な p 値は置かない（U0 の NFR2.3、NFR2.7）。Holm 補正を表示する場合（prompt_end × {V, A} の 2 件、pre_V × V と pre_A × A の 2 件を別々に）も、表示用（comparison_family: display_only、correction_method: holm_display）で、確認的な有意性の証拠とは扱わない。補正前の 95% 区間だけでも、成立を宣言しない。旧 Gate は補正なし（none）で、その旨を表示する
    category: policy
    applies_to: GateCellResult
    trigger: 集計
    logic: 確認的判定を再開する場合は NFR-O1b の解決と再承認が前提
    violation: なし
    source: FR5.8
  - id: BR6.3
    statement: 旧 Gate の判定は、既存の evaluate_go_no_go_gate と同じ入力で同じ結果になることを、3.5 の計画で検証する（既存関数は変更しない。形式は 3.1 の確認 1: 傾き・特異性・必要性は 95% 区間の下限 > 閾値、話題 TVD は上限 < 0.15）。一致しない場合は、差を仕様に記録して再承認を受ける
    category: constraint
    applies_to: GateCellResult
    trigger: 3.5 の計画
    logic: 未確認の形式を推測で固定しない（確認事項 C2）
    violation: 承認しない
    source: FR5.6
  - id: BR6.4
    statement: 科学的判定は常に inconclusive とする。理由（verdict_reasons）は、method_unvalidated（常に）、quality_gate_failed:<ID>（L1）。実行の失敗は not_applicable。L1 の不合格を、科学的な効果不存在と解釈しない。旧 Gate の GO / NO_GO は、科学的判定とは別の項目（legacy_gate、種別 descriptive_legacy）で、科学的判定の値として使わない。旧 Gate が NO_GO のとき、またはどの基準も閾値を満たさないとき、効果の不存在の根拠にしない旨を interpretation_constraints に必ず含める。G2 は常に inconclusive のため、この制約は常に適用する
    category: policy
    applies_to: GateCellResult
    trigger: 判定
    logic: 判定は L1（実行・品質ゲート）、L2（自然差や測定感度などの診断・記録。基準なし）、L3（統計的成立条件。現在は空）を別の項目として記録する
    violation: 検証エラー
    source: FR2.6
  - id: BR6.5
    statement: 各「部位 × 軸」について、matched 方向の傾きと、K = 5 の random 方向（および直交方向）の傾きの平均との差（特異性の対比）を、ゼロを基準にした探索的解析として報告する。区間は pair_id 単位のブートストラップ（BR2.2 と同じ流儀）。p 値を報告する場合は、探索的な並べ替え p 値（p_type: exploratory）とし、U0 の NFR2.8 の注記（交換可能性は検証不能、第一種の誤りの制御を主張しない）を併記する。並べ替えの設計（ラベルの単位、直交方向の扱い、B_perm、seed）は未決 U2-O4 で、確定するまで計算法を確定済みとして扱わない。この解析は探索的で、判定、旧 Gate、成功基準、実行許可に使わない
    category: calculation
    applies_to: GateCellResult
    trigger: 集計
    logic: 特異性の旧 Gate の閾値（0.05）はこの解析とは無関係。U2-O4 が解決するまで、p 値の値を結果として出力しない（区間のみ）
    violation: 注記の欠落は検証エラー
    source: FR5.8
  - id: BR6.6
    statement: 旧 Gate の結果を、科学的判定と誤認されない形で記録・表示する。(1) summary.json の legacy_gate に kind: descriptive_legacy、既存関数の出力の文字列（GO、GO (Valence-only)、NO_GO など）、セルごとの基準の値と区間、correction: none を記録する。(2) results_table.csv の旧 Gate の行は criterion_pass を null にする（閾値の比較の真偽は legacy_gate にだけ置く）。(3) 人が読む表と文書では、旧 Gate の結果を「記述的な旧 Gate 判定」と表示し、「確認的」「成立」「合格」の語を使わない。(4) rebuttal_draft.md などで引用するときは、既存 Gate 方式の記述的な結果と明記する
    category: policy
    applies_to: G3Result
    trigger: 結果の記録と表示
    logic: scientific_verdict の値域に GO / NO_GO を含めない
    violation: 検証エラー
    source: FR2.6
  - id: BR7.1
    statement: 結果は、探索の結果（Discovery: 層ごとの R²、選択された層）と、Confirmation の評価結果（記述的）を別の表にして報告する。Discovery の結果を Confirmation の評価に混ぜない。Discovery / Confirmation の分割は、選択の漏れを防ぐ設計上の分離で、確認的検定の採用を意味しない
    category: validation
    applies_to: G3Result
    trigger: 結果の記録
    logic: results の表に split 列（discovery、confirmation）を持つ。Confirmation の表には Discovery 由来の値を使わない
    violation: 検証エラー
    source: FR2.6
  - id: BR7.2
    statement: G3 の production は、G2 の結果確認の後に、run_id ごとの個別承認を受ける。契約 C7 の検証（g2_verdict.json の存在、形式、参照先のハッシュ、G2 の manifest が success かつ production）を実行時に行い、g2_verdict.json の SHA-256 を manifest に記録する。G2 は常に inconclusive（U1 の全体判定の規則）のため、G3 の production は常に、解釈上の制約を明記した本人の追加承認を要する。追加承認があれば、G2 が inconclusive でも G3 の production を実施できる。自動承認はしない。追加承認の参照と、承認された解釈上の制約を、manifest の g2_additional_approval（契約 C2。G3 の run_id、参照元 G2 の run、g2_verdict_sha256 を含む）に記録し、実行時に照合する。参照の存在だけで承認済みとは判断せず、照合できない、または個別承認の有効性を検証できない場合は、GPU 実行を拒否する
    category: authorization
    applies_to: G3Spec
    trigger: production の承認
    logic: C7 の g3_production_validation と progression_rule、C2 の g2_additional_approval に従う
    violation: 拒否
    source: FR2.6
  - id: BR8.1
    statement: 実施は、まず Qwen2.5-1.5B-Instruct の縮小版（Must）。4 family の Instruct への拡張（Should）は、同じ規則・同じ手続きを各 family の Discovery だけに適用し、Qwen の結果を見て規則を変えない。拡張は個別承認を要する
    category: constraint
    applies_to: G3Spec
    trigger: 実行の設定
    logic: IF 規則（閾値、family、選択の手続き）が Qwen と異なる THEN 仕様の変更として再承認
    violation: 拒否
    source: FR2.5
  - id: BR8.2
    statement: GPU の処理は、(i) Discovery の隠れ状態の取得、(ii) Confirmation の Gate 評価の 2 段階に分ける。dry-run と本番は別の run_id とし、各 run_id を個別に承認する。実行は本人が srun の中で行い、Claude Code は実行コマンドを提示するのみ
    category: authorization
    applies_to: G3Spec
    trigger: GPU の実行
    logic: U0 の GPU 運用と承認の記録の規則に従う
    violation: 拒否
    source: FR5.4
  - id: BR8.3
    statement: 実行時間とメモリは暫定の見積りとして扱い、GPU での検証の前に確定値としない。総計算回数は位置（3）、軸、K = 5 の対照を含めて再算出する
    category: policy
    applies_to: G3Spec
    trigger: 承認の提示
    logic: 見積りは functional-spec.md §6
    violation: なし
    source: FR5.4
  - id: BR9.1
    statement: 仮説・反証条件・対照群・指標・数値閾値・成功基準・設定値・統計設計は、この仕様書で実行前に固定し承認を受ける。固定後の変更は、記録と再承認を要する。未決の値（split_seed、control_seed、selection_protocol）は、dry-run の承認の前に固定する
    category: policy
    applies_to: G3Spec
    trigger: GPU 実行の承認
    logic: manifest の spec_ref に仕様書の SHA-256 を記録し、実行時に照合する
    violation: 承認しない
    source: FR5.6
```
