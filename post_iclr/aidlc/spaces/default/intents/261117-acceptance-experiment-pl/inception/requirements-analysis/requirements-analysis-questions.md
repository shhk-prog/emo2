# Requirements Analysis Questions

## Sources

- [desc] Initial description: "採録に向けた新実験の計画（陽性対照の再設計と Gate 閾値の較正、状態数を絞った感度分析、3B/7B のスケール検証）。GPU は承認制、results は追記専用、提出は 11/18。"
- [scope] Workflow-selected scope: `poc`.
- 意図の記録: `ideation/intent-capture/intent-statement.md`（E1 → E2 → E3 の優先順位、GPU 実行・論文修正・既存 results の上書きは対象外）
- 既存の計画: `docs/future_experiment_plan/implementation_plan.md`（旧計画では E2 が 3B/7B のスケール。本 intent では E2 が状態数の感度分析、E3 がスケール。本 intent の番号に従う）
- コードの現状: `codekb/emo2/business-overview.md`（G2 `inconclusive`、G1 で 729 候補がほぼ一様、R1 で閾値 0.10 が自然変位より大きい）

答えは、このファイルの `[Answer]:` に文字（A〜D または X）と、必要なら補足を書いてください。

## Q1. E1: Gate 閾値の決め方（事前固定する規則）

閾値は評価データを見る前に規則として固定します。どの規則にしますか。

A. 較正用データの「現実的な対照」（L14・`prompt_end` での Self→Self 置換）の効果量の 95% 信頼区間の下限
B. 現実的な対照の効果量の中央値に対する固定の割合（例: 50%）
C. 自然な Self 変位（Clinical–Neutral）に対する固定の割合（R1 の 96 設定の延長）
D. 規則は複数を並べて事前登録し、どれを主にするかも事前に決める
X. Other (please specify)

[Answer]:D
主解析は B（現実的な陽性対照の効果量中央値の50%）とする。A・Cは感度分析として事前登録する。較正用データと評価用データは分離し、評価結果を見て閾値を変更しない。

## Q2. E1: 検出力の目標と対象モデル

現実的な対照を検出できる確率の目標と、対象のモデルはどれにしますか。

A. 検出力 80%、Qwen（Base と Instruct）のみ。足りなければ刺激を増やす
B. 検出力 80%、primary_small の 8 モデルすべて。足りなければ刺激を増やす
C. 検出力 90%、Qwen のみ
D. 検出力の目標は計画では決めず、較正用データの分散を見てから著者が決める
X. Other (please specify)

[Answer]:A
検出力80%、Qwen Base/Instructを優先する。独立した刺激を単位として必要サンプル数を見積もり、不足する場合は刺激数を増やす。

## Q3. E2: 状態数をどう絞るか

729 状態（VAD の 9³）の分布がほぼ一様な問題に対し、感度分析で何を比べますか。

A. VA の 81 状態（9²）と VAD の 729 状態の比較（V2/V3 が使う空間に揃える）
B. 目盛りの刻みを粗くする（例: 5 段階の 125 状態、3 段階の 27 状態）
C. A と B の両方
D. 候補の数ではなく、候補の絞り込み（例: 事前確率が高い上位 k 個だけを使う）
X. Other (please specify)

[Answer]:C
VA 81状態とVAD 729状態の比較を優先し、VAD 125状態・27状態を追加する。次元削減と離散化の影響を区別して分析する。

## Q4. E2: 「測定は妥当」とみなす基準

状態数を絞った結果が何を示せば、729 状態の結果に対する疑義が解消されたと扱いますか。

A. 状態数を変えても、主解析の相関の符号と大きさ（信頼区間）が変わらない
B. A に加えて、候補分布の正規化エントロピーが一様（1.0）から事前に決めた幅だけ離れる
C. 判定の語は置かず、状態数ごとの結果を並べて記述する（GO / NO_GO は使わない）
D. Not yet defined
X. Other (please specify)

[Answer]:B
主解析の相関の符号・効果量・信頼区間の頑健性と、候補分布の識別性を検証する。正規化エントロピーの許容幅は独立した較正データで事前固定する。基準未達は測定妥当性の未確認として扱う。

## Q5. E3: スケール検証の範囲（優先度が低いため最小限にする前提）

3B/7B の検証はどこまで計画に入れますか。

A. 3B のみ、Qwen と Llama の 2 family、Behavioral と V1 まで
B. 3B のみ、4 family すべて、Behavioral と V1 まで
C. 3B と 7B、Qwen と Llama の 2 family、Behavioral と V1 まで
D. 計画（設計・コマンド・資源見積もり）だけ作り、範囲の確定は提出後に著者が決める
X. Other (please specify)

[Answer]:C
3B/7B、Qwen/Llamaの2 family、BehavioralとV1に限定する。3Bを先行し、7BはGPU資源の承認後に実施する。

## Q6. GPU 資源の見積もりの粒度と実行環境

資源の見積もりと実行環境の前提はどれにしますか。

A. 実測のある値（Behavioral は 1B で 1 モデル約 36 分、G2 は H100 NVL で約 37 分）から、実験ごとの GPU 時間と必要メモリを概算する
B. A に加えて、SLURM のジョブ定義の案（リソース指定の数値まで）を書く
C. A に加えて、G2 と同じ iag-03（H100 NVL）に固定する前提を E1 に引き継ぐ
D. B と C の両方
X. Other (please specify)

[Answer]:B
既存の実測値を基準としてGPU時間・VRAMを概算し、SLURMジョブ定義案も作成する。H100 NVLを見積もり基準とするが、実行ノードは固定しない。

## Q7. 事前登録の置き場所

閾値の規則と判定の語は、どこに事前登録しますか。

A. リポジトリ内の記録（`docs/decision_log.md`、設定ファイル、コミットのハッシュと日時）にとどめる
B. A に加えて、外部（OSF など）にも置く
C. Not yet defined
X. Other (please specify)

[Answer]:A
docs/decision_log.md、設定ファイル、Gitコミットハッシュと日時で事前登録する。評価データの確認前に固定し、変更履歴を残す。

## Q8. 検証の合格基準（設定ファイル案）

「設定ファイル案が通っている」とは、どこまでを指しますか。

A. 実験ごとの設定ファイルで `--dry-run` が終わり、既存の pytest（`-m 'not slow'`）と `ruff check`・`ruff format --check` が通る
B. A に加えて、新しい設定の検証用テスト（例: 較正用と評価用の pair_id が重ならないこと、予約語が出力に出ないこと）を足す
C. Not yet defined
X. Other (please specify)

[Answer]:B
全設定のdry-run、pytest（not slow）、ruff check、ruff format --checkに加え、較正・評価データの分離、pair_idの重複防止、予約語の出力混入防止をテストする。

## Consolidated Summary Confirmation

- E1 の閾値: 主解析は現実的な陽性対照の効果量中央値の 50%（規則 B）。95% 信頼区間の下限（A）と自然な Self 変位に対する割合（C）は感度分析として事前登録する。較正用と評価用のデータは分け、評価結果を見て閾値を変えない。
- E1 の検出力: 80%、対象は Qwen の Base と Instruct。独立した刺激を単位に必要数を見積もり、足りなければ刺激を増やす。
- E2 の状態数: VA 81 状態と VAD 729 状態の比較を優先し、VAD 125 状態と 27 状態を追加する。次元削減と離散化の影響を区別して分析する。
- E2 の妥当性基準: 主解析の相関の符号・効果量・信頼区間の頑健性と、候補分布の識別性（正規化エントロピー）を検証する。許容幅は独立した較正データで事前固定し、未達は「測定妥当性は未確認」とする。
- E3 の範囲: 3B と 7B、Qwen と Llama、Behavioral と V1 まで。3B を先行し、7B は GPU 資源の承認後に実施する。
- GPU 資源: 既存の実測値から GPU 時間と VRAM を概算し、SLURM ジョブ定義案も作る。H100 NVL を見積もりの基準とするが、実行ノードは固定しない。
- 事前登録: `docs/decision_log.md`、設定ファイル、Git のコミットハッシュと日時（リポジトリ内）。評価データの確認前に固定する。
- 検証: 全設定の `--dry-run`、pytest（not slow）、`ruff check`、`ruff format --check` に加え、較正・評価データの分離、pair_id の重複防止、予約語の出力混入防止のテストを足す。

Does this all look correct before I generate the requirements artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
