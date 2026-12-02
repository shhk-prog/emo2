# Intent Capture Questions

## Sources

- [desc] Initial description: "採録に向けた新実験の計画（陽性対照の再設計と Gate 閾値の較正、状態数を絞った感度分析、3B/7B のスケール検証）。GPU は承認制、results は追記専用、提出は 11/18。"
- [scope] Workflow-selected scope: `poc`.

## Q1. 解こうとしている問題

この作業が解く中心の問題はどれですか。

A. V3 の Gate が NO_GO だったことの解釈（効果がないのか、手続きでは検出できないのか）を分けられないこと
B. 729 状態の候補空間で分布が一様分布に近く、測定の妥当性に疑義が残ること
C. 1〜1.5B のモデルだけで、規模を上げても同じ結果になるか分からないこと
D. 上の複数（A〜C のうち該当するものすべて）
X. Other (please specify)

[Answer]:D
ただしCは時間的な制約により優先度が低い

## Q2. 想定する読み手（顧客）と困りごと

この計画書は誰が何のために使いますか。

A. 著者本人が、提出後に実験を実施するかどうかを判断するための資料
B. 共著者が、実験の中身と GPU 資源の必要量を確認するための資料
C. 査読者への追加回答や次の投稿で、新実験の根拠として引用するための資料
D. Not yet defined
X. Other (please specify)

[Answer]:B
将来的にはCにも利用

## Q3. 成功の姿と指標

この作業の完了とみなす条件はどれですか。

A. E1・E2・E3 それぞれの目的、設計、判定の語（GO / NO_GO / 判定不能）、出力先が文書で確定し、著者が承認する
B. A に加えて、設定ファイル案が `--dry-run` と pytest・ruff を通る
C. B に加えて、GPU 実行のコマンド案と必要な計算資源の見積もりが揃う
D. Not yet defined
X. Other (please specify)

[Answer]:C
設計・設定検証・実行コマンド・GPU資源見積もりまで準備

## Q4. きっかけ（なぜ今か）

この作業を今始める理由はどれですか。

A. 採録に向けて、査読で最も突かれる点（NO_GO の解釈、閾値の未較正）に備えるため
B. 提出（11/18）の後に実験を始められるよう、事前に設計を固めるため
C. A と B の両方
D. Not yet defined
X. Other (please specify)

[Answer]:C
査読上の弱点への対応と、11/18提出後の実験準備を両立

## Q5. 関係者と、それぞれの関心

次のうち、この作業の関係者として扱うのはどれですか（複数ある場合は X に書いてください）。

A. 著者本人のみ
B. 著者と共著者（Hiroki Kinoshita、Akira Morikawa）
C. 著者、共著者、GPU 資源を割り当てる管理者
D. Not identified
X. Other (please specify)

[Answer]:C
著者、共著者2名、GPU資源管理者

## Q6. 範囲や優先順位を決める人

実験の範囲と優先順位を決めるのは誰ですか。

A. 著者が決める。他の人は意見を述べる
B. 著者と共著者の合意で決める
C. GPU 資源の割当に応じて、管理者の都合も条件になる
D. Not yet defined
X. Other (please specify)

[Answer]:C
実験の優先順位は研究側で決め、GPU割当を実行条件とする

## Q7. 連絡の要件と報告の頻度

進み具合の報告や承認の取り方はどれですか。

A. 各段階の承認の場だけで報告する（追加の報告はなし）
B. 各段階の承認に加えて、GPU を使う実行の前にコマンドを示して承認を取る
C. B に加えて、実験の結果が出るたびに `docs/` に記録として残す
D. None
X. Other (please specify)

[Answer]:C
段階承認、GPU実行前承認、結果の記録を実施

## Q8. この最初の版が扱わないこと

この最初の版（計画づくり）で、やらないことはどれですか。進め方の範囲ではなく、成果物としてやらないことを選んでください。

A. 実験の実行（GPU、SLURM のジョブ投入）
B. 論文の本文の修正
C. 既存の `results/` の上書き、主解析の置き換え
D. 上の 3 つすべて
X. Other (please specify)

[Answer]:D
GPU実行、論文修正、既存resultsの上書きは対象外

実験の優先順位
1. E1：陽性対照の再設計と Gate 閾値の較正。NO_GO の解釈可能性を改善。
2. E2：状態数を絞った感度分析。729状態での測定妥当性を検証。
3. E3：3B/7B のスケール検証。モデル規模に対する結果の頑健性を確認。
完了条件： E1〜E3 の設計・判定基準・出力先を確定し、dry-run・pytest・ruff の検証、GPU資源見積もりを済ませ、著者承認を得る。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct