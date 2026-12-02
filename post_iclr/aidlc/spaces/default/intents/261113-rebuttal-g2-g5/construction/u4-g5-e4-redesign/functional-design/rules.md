# Rules: U4 G5 E4 再設計

出典は `requirements` の FR4.1〜FR4.3、FR5.6、FR5.8、`functional-design-questions.md`（Q1〜Q8）、既存の E4 のコードと R4/R5 の保存結果です。共通の規則（run_id、manifest、保護、承認の記録）は U0 の `rules.md` に従います。**U4 は仕様のみで、実装と GPU 実行は承認されていません。**

**2026-11-14 の第 3 段階の再承認で更新**: 確認的判定は採用しない（U0 の NFR2.3、NFR2.7、NFR-O1a）。θ を撤廃（U4-O1 は解決済み）。BR3.3、BR3.4、BR6.1〜BR6.5、BR7.1 を書き換えた。他の BR は変更なし（独立性の限界 BR4.2 を含む）。

```yaml
rules:
  - id: BR1.1
    statement: 対象は Qwen2.5-1.5B-Instruct のみ。層は既存 E4 の Primary 層（層 1）、位置は prompt_end に固定し、Discovery での層の再選択は行わない。測定空間は VAD-729（V1）、評価は V1 の既存の Confirmation 96 ペアとする
    category: constraint
    applies_to: G5Spec
    trigger: 実行の設定
    logic: IF 設定が上記以外のモデル・層・位置・空間を含む THEN 拒否（仕様の変更として再承認）
    violation: 拒否
    source: FR4.1
  - id: BR1.2
    statement: 層 1 は既存 E4 で陽性対照の感度不足が疑われた層であるため、結果は層 1 での検証に限定して解釈する。刺激スパン全体の置換は Could として未実施とし、その旨を記録する
    category: policy
    applies_to: G5Result
    trigger: 結果の記録
    logic: interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR4.1
  - id: BR2.1
    statement: 置換は絶対状態の置換とする。donor は同じペアの Reader 課題の Clinical の隠れ状態（h_R,clin）、recipient は Self 課題の Neutral の実行の、層 1・prompt_end の隠れ状態で、置換する（加算ではない）
    category: calculation
    applies_to: ReplacementCondition
    trigger: 置換の評価
    logic: 既存 E4 の差分の注入（α 重みの加算）とは別の操作。既存 E4 との差を結果に明記する
    violation: なし
    source: FR4.1
  - id: BR2.2
    statement: 4 条件を次のとおり定義し、別々に報告する。X_R、X_S を Discovery の Neutral の隠れ状態（行がペア）、μ_R、μ_S をその平均とする。R: h' = h_R,clin。O: h' = h_R,clin − μ_R + μ_S。P: 中心化せず、直交行列 Q とスケール s を、‖s·X_R·Q − X_S‖ を最小にするように学習し、h' = s·h_R,clin·Q。OP: 中心化した X_R − μ_R、X_S − μ_S で Q_c、s_c を学習し、h' = s_c·(h_R,clin − μ_R)·Q_c + μ_S。P と OP の違いは中心化の有無だけで、平均の復元は OP の μ_S のみ。次元削減（PCA）を使う場合は、fit_config の次元 k で学習し、部分空間の外の成分の扱い（保持または破棄）も fit_config に固定する
    category: calculation
    applies_to: Transform
    trigger: 変換の学習と適用
    logic: P と OP で処理が重複しないよう、平均の差し引きと復元を OP だけが行う
    violation: なし
    source: FR4.3
  - id: BR2.3
    statement: 整列・補正の有無を別の条件として区別し、絶対状態の置換の効果と整列処理の効果を混同しない。各条件の効果は、対応する random donor 対照との差で評価し、条件の間の差も記述的に報告する
    category: policy
    applies_to: ConditionStatistics
    trigger: 集計
    logic: 条件の一覧に、補正なし（R）と、補正あり（O、P、OP）を別に持つ
    violation: 検証エラー
    source: FR4.3
  - id: BR2.4
    statement: 変換（μ、Q、s）は Discovery の Neutral 入力（Reader と Self の対応する Neutral）のみから学習し、Clinical 入力と Confirmation のデータは学習・選択・調整に使わない。Confirmation では固定し、再調整しない。学習に使った pair_id の SHA-256 と変換の SHA-256 を記録する
    category: constraint
    applies_to: Transform
    trigger: 学習と評価
    logic: 学習の入力に Clinical または Confirmation の pair_id が含まれる場合は検証エラー。Confirmation の評価は、変換のハッシュを manifest に記録した後に行う
    violation: failed
    source: FR4.2
  - id: BR2.5
    statement: PCA の有無と次元 k、中心化、スケール推定、正則化は、実行前に仕様へ固定する（未決 U4-O3）。Discovery の Neutral は 96 ペア（各タスク 96 点）で、隠れ状態の次元より少ないため、全次元の Procrustes は一意に決まらない。次元削減または正則化を使い、学習データでの残差と有効ランクを fit_diagnostics に記録する
    category: constraint
    applies_to: G5Spec
    trigger: GPU 実行・CPU 学習の承認
    logic: IF fit_config が null THEN 承認しない
    violation: 承認しない
    source: FR5.6
  - id: BR2.6
    statement: Neutral のみで学習しても、タスク差や刺激内容による交絡が完全には除去されない。この限界を記録する
    category: policy
    applies_to: G5Result
    trigger: 結果の記録
    logic: interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR4.2
  - id: BR2.7
    statement: P と OP は、中心化の有無だけでなく、推定される回転行列（Q と Q_c）とスケール（s と s_c）も異なり得る。したがって P と OP の効果の差を「中心化だけの因果効果」と断定しない。Q と Q_c の主角度、s と s_c の値を必ず記録し、両条件の差は「条件の組み合わせ全体の差」として記述的に報告する。中心化だけの寄与を分離するための追加の対照（例: 同じ Q で中心化の有無だけを変える）は、今回の確認的 family に含めず、必要なら別の探索的な感度分析として別承認とする
    category: policy
    applies_to: ConditionStatistics
    trigger: 集計と結果の記録
    logic: fit_diagnostics に Q と Q_c の主角度、s、s_c を持つ。interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR4.3
  - id: BR2.8
    statement: 全次元 Procrustes の非一意性（n < d）に対し、次元削減（PCA の次元 k < n）または正則化を使い、変換の学習の安定性を、Discovery の内側だけで検証する。検証は、Discovery の内部分割（分割数は fit_config で固定）で学習した変換どうしの主角度とスケールのばらつき、および held-out の Discovery Neutral での残差とする。Confirmation は検証に使わない。安定性の基準（数値）を fit_config で事前固定し、満たさない変換は使わず、その条件（P、OP、必要なら O）を exploratory_only とする
    category: constraint
    applies_to: Transform
    trigger: 変換の学習
    logic: IF k ≥ n（有効ランクが不足）または fit_config が null THEN 学習を拒否。基準は結果（置換の効果）を見て変更しない
    violation: 拒否
    source: FR4.2
  - id: BR3.1
    statement: 陽性対照は、同じタスク内の絶対状態置換とする。主たる陽性対照は Self → Self（同じペアの Self の Clinical の隠れ状態で、Self の Neutral を置換）。補助の陽性対照は Reader → Reader（donor 側の測定感度の確認）。軸ごとに評価する
    category: constraint
    applies_to: PositiveControl
    trigger: 陽性対照の評価
    logic: 両方を必須の条件とする
    violation: 拒否
    source: FR4.1
  - id: BR3.2
    statement: sham は、別ペアの donor（random donor。本数・選び方・seed は未決 U4-O5）と、恒等置換（Self の Neutral 自身の活性）を含める
    category: constraint
    applies_to: PositiveControl
    trigger: sham の評価
    logic: IF random_donor_spec が null THEN 承認しない
    violation: 承認しない
    source: FR4.1
  - id: BR3.3
    statement: Self → Self の陽性対照が、ある軸で detected でない場合（not_detected、reverse_direction_observed、not_evaluable。BR3.4）、その軸の Reader → Self の結果（R、O、P、OP）に interpretation_flag を sensitivity_limited として付け、検出感度の不足の可能性を interpretation_constraints に明記する。この場合、Reader → Self の結果を効果不存在の証拠として扱わない（exploratory_only として表示）。Self → Self が detected でないことは、介入感度の不足と効果の不存在を区別できず、逆方向が観測された場合も原因（符号規約、自然差の構造、介入感度）を断定しない。Reader → Reader だけが detected でも、Self の recipient 側の感度が保証されたとは解釈しない
    category: policy
    applies_to: ConditionVerdict
    trigger: 判定
    logic: 陽性対照の状態は記述的な感度診断で、確認的な効果判定ではない。軸ごとに付ける
    violation: なし
    source: FR4.1
  - id: BR3.4
    statement: 陽性対照の成功基準（数値の閾値）は置かない（θ の撤廃。U4-O1 は解決済み）。陽性対照の結果は、条件 × 軸ごとに、Δβ_pc = β(matched) − β(random donor) の点推定と 95% 区間を記述的に報告し、記述的な状態を付ける。detected は、Δβ_pc の区間の下限が 0 を超える（モデル自身の自然な差 n_i の方向に動いた）場合。reverse_direction_observed は、区間の上限が 0 未満（n_i と逆方向に動いたことが観測された）場合で、観測された方向と区間を記録し、not_detected に埋もれさせない。not_detected は、区間が 0 を含む場合。not_evaluable は、自然な差 n_i が評価できない等の場合。符号規約は結果を見る前に固定する（下記）。生の効果量の区間の下限が 0 を超えることを、無条件の成立条件にしない（A 軸などで自然な差が負になりうるため、Δβ_pc は n_i 自身の符号で規格化する）。この状態は記述的な感度診断で、確認的な効果判定ではなく、成功基準でもなく、判定に使わない。数値の成功基準を将来採用する場合は、根拠を示して再承認（U4-O4。NFR-O1b）
    category: constraint
    applies_to: G5Spec
    trigger: 本番の承認
    logic: 符号規約（結果を見る前に固定し、spec_ref に記録、結果を見て変更しない）: (1) 主たる指標は、U1 と同じく n_i 自身の符号を使う β と Δβ_pc（Δβ_pc > 0 は自分の自然な差の方向）、(2) 期待方向（AIPSY_EXPECTED_DIRECTION version 1.0.0、hash af53da940c835a9b）は副次で、期待方向を揃えた効果の区間と、観測された方向が期待方向と一致するか（expected_direction_agreement）を別に記録する、(3) 期待方向の表と符号規約を変更する場合は、別の実験（感度分析）として記録し、主たる状態を置き換えない
    violation: 承認しない
    source: FR5.6
  - id: BR4.1
    statement: 分割は V1 の既存の discovery 96 / confirmation 96 を使い、R4 の保存結果の Confirmation の pair_id 集合との一致を検証する。整列・補正の学習は Discovery のみで行う
    category: validation
    applies_to: G5Spec
    trigger: 実行の開始
    logic: IF 一致しない THEN run を failed にする
    violation: failed
    source: FR4.2
  - id: BR4.2
    statement: 既存 E4 が同じ Confirmation を使用済みで、層 1 を含む層の選択は V1 の discovery（E3、E1）で行われている。したがって新しい独立データによる検証とは主張しない。過去の層選択とデータ使用履歴を結果に記録する
    category: policy
    applies_to: G5Result
    trigger: 結果の記録
    logic: data_usage_record と interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR4.2
  - id: BR5.1
    statement: 測定空間は VAD-729。V3 の VA-81 とは別の空間であり、絶対値や回復率を直接比較しない。G2 の結果は介入感度の解釈の参考とするが、G5 の陽性対照の代替にはしない
    category: policy
    applies_to: G5Result
    trigger: 結果の記録
    logic: interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR4.1
  - id: BR6.1
    statement: β = Σ s_i n_i / Σ n_i²（s_i は条件の期待値 − Neutral の期待値、n_i は Self 自身の Clinical − Neutral の自然な差。軸ごと。n_i 自身の符号を使う）、matched 対 random donor の差 Δβ(c, x) = β_matched(c, x) − β_random(c, x)、陽性対照の結果を、条件 × 軸ごとに、区間つきで記述的に報告する。いずれも成功の基準にしない。β は自然な差の平均だけでも大きな値になる構造的な成分を持つ（U1 の保存結果）ため、random donor との差 Δβ を主たる比較量として併記する。既存 E4 の平均効果 ÷ 平均自然差は、既存 E4 との比較用の記述的副次として併記する
    category: calculation
    applies_to: ConditionStatistics
    trigger: 集計
    logic: U1 と同じ定義。符号はモデル自身の自然な差で決まる。Δβ は感情の内容と話題・文脈の転移を区別できない
    violation: なし
    source: FR5.6
  - id: BR6.2
    statement: 数値の成功閾値 θ は撤廃する（U1 の H1 の解決と同じ理由: β ≥ θ は非特異的な効果でも超えうる。VAD-729 の値としても根拠がない）。U4-O1 は撤廃として解決済み
    category: constraint
    applies_to: G5Spec
    trigger: 本番の承認
    logic: G5Spec に theta を持たない
    violation: 承認しない
    source: FR5.6
  - id: BR6.3
    statement: 8 比較（R、O、P、OP の 4 条件 × V、A の 2 軸）は、結果を整理するための一覧として事前に固定し、陽性対照の結果を見て件数を減らさない。確認的な family ではなく、FWER を主張しない。各条件の主要な比較対象は、対応する random donor 対照。Holm 補正（水準の参考表示: 0.025/8、0.025/7、…、0.025）を表示する場合も、探索的な参考値で、確認的な有意性の証拠とは扱わない（comparison_family: display_only、correction_method: holm_display）。p 値は、ペアごとに matched と K 本の random donor の K + 1 個の結果のラベルを入れ替える並べ替え（M5 型。p_type: exploratory）とし、U0 の NFR2.8 の注記を併記する。並べ替えの設計（B_perm、seed、ラベルの単位）は未決 U4-O2 で、確定するまで計算法を確定済みとして扱わない
    category: policy
    applies_to: ConditionStatistics
    trigger: 集計
    logic: ブートストラップは pair_id 単位、B = 1000、seed 42。補正前の 95% 区間だけでも成立を宣言しない。確認的判定を再開する場合は NFR-O1b の解決と再承認が前提
    violation: なし
    source: FR5.8
  - id: BR6.4
    statement: 確認的な成立判定は行わない（U0 の NFR2.3、NFR2.7、NFR-O1a）。復活は NFR-O1b の解決と再承認のみ。結果は記述的に報告する
    category: policy
    applies_to: ConditionVerdict
    trigger: 判定
    logic: established、not_established を出力しない（予約）
    violation: なし
    source: FR5.8
  - id: BR6.5
    statement: 科学的判定は常に inconclusive とする（理由 verdict_reasons: method_unvalidated（常に）、quality_gate_failed:<ID>）。条件ごとの表示値は inconclusive または exploratory_only（変換の安定性の不合格（BR2.8）、または sensitivity_limited（BR3.3））。established、not_established は予約で使用しない。実行・品質ゲート（L1: split の一致、恒等置換の許容、U0 の検証、変換の安定性、結果の欠落）、診断・記録（L2: 陽性対照の記述的な状態、自然な差の符号と大きさ、有効ランク。基準なし）、統計的成立条件（L3: 現在は空）を別の項目として記録する。L1 の不合格を、科学的な効果不存在と解釈しない。実行の失敗は not_applicable
    category: policy
    applies_to: ConditionVerdict
    trigger: 判定
    logic: Self → Self が detected でない軸の Reader → Self は、効果不存在を主張せず、sensitivity_limited として報告する
    violation: なし
    source: FR4.1
  - id: BR7.1
    statement: 仮説・反証条件・対照群・指標・数値閾値・成功基準・設定値・統計設計は、仕様書で実行前に固定し承認を受ける。固定後の変更は記録と再承認を要する。未決の値（探索的 p 値の並べ替えの設計（U4-O2）、fit_config（U4-O3）、陽性対照の記述的な状態の定義と符号規約の確認（U4-O4）、random donor の仕様（U4-O5））は、実装または GPU 実行の承認の前に、結果を見る前に固定する
    category: policy
    applies_to: G5Spec
    trigger: 実装・GPU 実行の承認
    logic: manifest の spec_ref に仕様書の SHA-256 を記録し、実行時に照合する
    violation: 承認しない
    source: FR5.6
  - id: BR7.2
    statement: U4 は今回、仕様の完成までとする。実装、GPU の dry-run、本番は、G2（U1）・G3（U2）の結果と残り時間を確認してから個別承認する（dry-run と本番は別の run_id）。実行は本人が srun の中で行い、Claude Code は実行コマンドの提示のみ。他モデルへの拡張は別承認
    category: authorization
    applies_to: G5Spec
    trigger: GPU の実行
    logic: U0 の GPU 運用と承認の記録の規則に従う
    violation: 拒否
    source: FR5.6
  - id: BR7.3
    statement: V1 の既存のキャッシュ（v1/results/cache/<モデル>/hidden_states_n192.npz）は読み取り専用とし、変更しない。キャッシュが層 1・prompt_end・必要な課題の隠れ状態を含み、変換の学習に使えるか（CPU で学習可能か）は、3.5 の計画で確認する。使えない場合は、学習用の隠れ状態の取得を別の GPU run として扱い、別承認とする
    category: constraint
    applies_to: FitSet
    trigger: 3.5 の計画
    logic: キャッシュのメタ（dataset_hash、prompt_hash、intervention_position）を検証し、SHA-256 を記録する
    violation: 拒否
    source: FR4.2
```
