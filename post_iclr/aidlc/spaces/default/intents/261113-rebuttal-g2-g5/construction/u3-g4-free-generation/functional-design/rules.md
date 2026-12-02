# Rules: U3 G4 自由生成

出典は `requirements` の FR3.1〜FR3.3、FR5.6、FR5.8、`functional-design-questions.md`（Q1〜Q8）、既存のコード（`evaluation.py`、`prompts.py`）です。共通の規則（run_id、manifest、保護、承認の記録）は U0 の `rules.md` に従います。**U3 は仕様のみで、実装と GPU 実行は承認されていません。**

```yaml
rules:
  - id: BR1.1
    statement: 対象は Qwen2.5-1.5B-Instruct の Self 課題、192 ペアの Neutral と Clinical の 384 入力、介入なし（clean）の条件のみ。Reader 課題と介入条件は含めず、追加は別承認とする
    category: constraint
    applies_to: G4Spec
    trigger: 実行の設定
    logic: IF 設定が上記以外の課題・条件・モデルを含む THEN 拒否（仕様の変更として再承認）
    violation: 拒否
    source: FR3.3
  - id: BR1.2
    statement: 介入効果の自由生成への一般化は、この設計では検証できないため主張しない
    category: policy
    applies_to: G4Result
    trigger: 結果の記録
    logic: interpretation_constraints に必ず含める
    violation: 検証エラー
    source: FR3.3
  - id: BR2.1
    statement: 生成は、V3 の測定と同じチャット形式のプロンプト（build_prompt、apply_chat_template）を使い、greedy（do_sample = False）、max_new_tokens = 50、1 入力ずつ、1 入力につき 1 回とする。追加の生成プロンプトと再試行は行わない
    category: constraint
    applies_to: G4Spec
    trigger: 生成
    logic: 生成の設定は manifest に記録し、設定が仕様と異なる場合は run を failed にする
    violation: failed
    source: FR3.3
  - id: BR2.2
    statement: 実行環境、モデル（ID とリビジョン）、tokenizer、チャットテンプレートを manifest に記録する。生成された文字列は raw_text としてそのまま保存し、修正しない
    category: validation
    applies_to: Generation
    trigger: 実行の記録
    logic: U0 の manifest の項目に、tokenizer とチャットテンプレートの識別（ハッシュ）を追加
    violation: 検証エラー
    source: FR5.6
  - id: BR3.1
    statement: JSON の抽出は厳密な規則（strict_v1）を主解析とする。出力の最初の完全な JSON オブジェクトを抽出し、valence と arousal の両方を必須とし、値は 1〜9 の整数のみ許可する。bool、小数、範囲外、欠落、不正な JSON は失敗とする。再試行と出力の自動修正は行わない
    category: calculation
    applies_to: Generation
    trigger: 抽出
    logic: 失敗の理由を failure_reason に分類して記録する
    violation: なし
    source: FR3.3
  - id: BR3.2
    statement: 抽出規則（識別子、規則の文面、再試行なし、評価方法）は、生成の前に固定し、その SHA-256 を manifest（extraction_spec_sha256）に記録する。生成結果を見て変更しない。変更は仕様の変更として記録と再承認を要する
    category: policy
    applies_to: G4Spec
    trigger: 生成の承認と実行
    logic: manifest の extraction_spec_sha256 と、仕様書の規則の SHA-256 を実行時に照合する
    violation: 拒否
    source: FR3.3
  - id: BR4.1
    statement: パース失敗を除外せず、全生成件数（384）を分母として失敗率を報告する。失敗の理由別、条件別（Neutral、Clinical）の件数も記録する
    category: validation
    applies_to: ParseSummary
    trigger: 集計
    logic: n_total が全生成件数と一致しない場合は検証エラー
    violation: 検証エラー
    source: FR3.1
  - id: BR4.2
    statement: 次の 4 つを必ず報告する。(1) 全件数を分母としたパース失敗率、(2) パース成功例での評価、(3) 欠測への感度分析、(4) パース失敗を不一致として数える保守的な評価
    category: validation
    applies_to: G4Result
    trigger: 結果の記録
    logic: 4 つのどれかが欠ければ検証エラー
    violation: 検証エラー
    source: FR3.2
  - id: BR4.3
    statement: 完全一致率と ±1 一致率の欠測の感度分析は、失敗例をすべて不一致とした下限と、すべて一致とした上限を計算する（分母は全件数）
    category: calculation
    applies_to: AgreementMetric
    trigger: 集計
    logic: 比率の指標に限り、数学的な下限・上限として扱う
    violation: なし
    source: FR3.2
  - id: BR4.4
    statement: Spearman 順位相関の欠測の感度分析は、事前固定した代入シナリオによる感度分析として報告し、「数学的に厳密な上下限」とは呼ばない。シナリオの具体的な定義は、生成の前に固定する（未決 U3-O1）
    category: constraint
    applies_to: AgreementMetric
    trigger: 集計
    logic: IF imputation_scenarios が null THEN GPU 実行を承認しない
    violation: 承認しない
    source: FR3.2
  - id: BR4.5
    statement: Clinical − Neutral の差の比較では、Neutral と Clinical のどちらか片側でもパースに失敗したペアは、成功例での評価では差を計算できないものとして除き、そのペア数を記録する。保守的な評価では、符号の一致を不一致として数える
    category: calculation
    applies_to: AgreementMetric
    trigger: 集計
    logic: n_pairs_with_failure を ParseSummary に記録
    violation: なし
    source: FR3.2
  - id: BR5.1
    statement: 比較の指標は、V と A を別々に、(1) 自由生成のパース値と固定候補の期待値の Spearman 順位相関、(2) 固定候補の argmax と自由生成の値の完全一致率と ±1 一致率、(3) Clinical − Neutral の差の符号の一致率と、差どうしの相関、とする。区間は pair_id 単位のパーセンタイル ブートストラップ（B = 1000、seed 42、95%）
    category: calculation
    applies_to: AgreementMetric
    trigger: 集計
    logic: 1 回の再標本で pair_id の添字を全指標・全軸で共有する
    violation: なし
    source: FR5.6
  - id: BR5.2
    statement: 生成値が一定（分散 0）などで相関が定義できない場合は、相関を 0 とせず undefined として記録し、理由を記録する。ブートストラップの再標本で定義できない回数も記録する
    category: calculation
    applies_to: AgreementMetric
    trigger: 集計
    logic: undefined を 0 に置換する処理を持たない
    violation: 検証エラー
    source: FR3.2
  - id: BR5.3
    statement: argmax の同点規則と、argmax が複数ある場合の一致の定義は、生成の前に固定する（未決 U3-O2）
    category: constraint
    applies_to: G4Spec
    trigger: GPU 実行の承認
    logic: IF argmax_tie_rule が null THEN GPU 実行を承認しない
    violation: 承認しない
    source: FR5.6
  - id: BR5.4
    statement: Neutral と Clinical の pair_id の対応規則（同じ pair_id の 2 条件をどう結びつけるか、欠落や重複の扱い）は、生成の前に固定する（未決 U3-O3）
    category: constraint
    applies_to: G4Spec
    trigger: GPU 実行の承認
    logic: IF pairing_rule が null THEN GPU 実行を承認しない
    violation: 承認しない
    source: FR5.6
  - id: BR6.1
    statement: 固定候補の期待値と argmax は、自由生成と同一の run、同一のモデル、同一の環境、同一の入力で取得する。既存の保存結果は参考値としてのみ併記し、比較には使わない
    category: constraint
    applies_to: FixedCandidateScore
    trigger: 計算
    logic: 固定候補の計算は、V3 の測定（81 候補、平均対数尤度の softmax、T = 1）と同じプロトコル
    violation: 拒否
    source: FR3.3
  - id: BR7.1
    statement: 数値による一致・不一致の成功閾値は設定しない。効果量、相関、一致率、95% 信頼区間を記述的に報告する。確認的な統計判定は行わず、探索的結果から一般化の成立を断定しない。確認的な比較がないため、複数比較の補正（Holm）は適用しない
    category: policy
    applies_to: G4Result
    trigger: 判定・記録
    logic: 結果に GO / NO_GO や「一致した」の宣言を持たない。success_threshold は null
    violation: 検証エラー
    source: FR5.8
  - id: BR7.2
    statement: 解釈上の制約を必ず記録する。(1) Qwen2.5-1.5B-Instruct、Self 課題、clean 条件のみ、(2) 固定候補の期待値はほぼ平坦で差が小さく、自由生成は整数であり、粒度が異なる、(3) 探索的で、確認的な判定ではない、(4) 失敗を除外せず、4 つの報告を併記、(5) 介入効果の自由生成への一般化は検証していない
    category: policy
    applies_to: G4Result
    trigger: 結果の記録
    logic: 項目が欠ければ検証エラー
    violation: 検証エラー
    source: FR3.2
  - id: BR8.1
    statement: 仕様書は実行前に承認を受け、固定後の変更は記録と再承認を要する。仕様書の SHA-256 を manifest の spec_ref に記録し、実行時に照合する
    category: policy
    applies_to: G4Spec
    trigger: GPU 実行の承認
    logic: U0 の仕様固定の規則に従う
    violation: 承認しない
    source: FR5.6
  - id: BR8.2
    statement: U3 は今回、仕様の完成までとする。実装、GPU の dry-run、本番は、G2・G3 の結果と残り時間を確認してから個別承認（dry-run と本番は別の run_id）。実行は本人が srun の中で行い、Claude Code は実行コマンドの提示のみ。他モデルへの拡張は、Qwen の結果を見てから別承認とし、同じ規則を適用して規則を変えない
    category: authorization
    applies_to: G4Spec
    trigger: GPU の実行
    logic: U0 の GPU 運用と承認の記録の規則に従う
    violation: 拒否
    source: FR5.6
```
