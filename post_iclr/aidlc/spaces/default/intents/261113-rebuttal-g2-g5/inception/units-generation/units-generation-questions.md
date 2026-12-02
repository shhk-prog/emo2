# Units Generation 質問

承認時の条件で決まっていること（聞き直しません）: G2〜G5 は独立した Unit として定義する。G2 の結果確認が G3 本番承認の条件になる依存関係を明示する。G4・G5 は仕様設計を対象とし、実行は後続の個別承認とする。数値閾値は 3.1 で決める。GPU の実行は本人がターミナルで行い、私はコマンドの提示のみ。Domain Design は省略したため、構成要素の一覧（`components.md`）はありません。要件（`requirements.md` の FR1〜FR5、NFR1〜NFR6）を直接、Unit に割り当てます。

ここでは、Unit の分け方の細部だけを確認します。

## Q1. [Unit の境界] 共通の部品の置き場所

G2〜G5 は、実行の記録（manifest、`run_id`、コミット ID と差分のハッシュの記録）、Discovery/Confirmation の分割、既存結果の保護の確認といった共通の部品を使います（要件 FR5.1〜FR5.3、FR2.1、NFR1、NFR3）。これをどう置きますか。

- A. G2〜G5 の 4 Unit のみとし、共通の部品は最初に必要になる Unit（G2）で作り、ほかの Unit はそれを使う
- B. 共通の部品だけを別の Unit（`u0-common-foundation`）として切り出し、G2〜G5 の 4 Unit がそれに依存する（合計 5 Unit）
- C. Not yet defined
- X. Other (please specify)

[Answer]: B
共通基盤を u0-common-foundation として独立させ、合計5 Unitとする。
U0には以下を含める。
run_idとmanifestの管理
GitコミットID、未コミット差分のハッシュ記録
Discovery/Confirmation分割の共通処理
既存結果の上書き防止
実験設定と環境情報の記録
CPUによる共通機能の検証
G2〜G5はU0に依存する。
ただし、既存実装を優先して再利用し、過剰な共通化や主解析コードの変更は行わない。

## Q2. [粒度] 各 Unit が含む範囲

Unit ごとに、どこまでを Construction の対象にしますか。

- A. G2・G3 は、仕様（3.1）、実装（3.5）、CPU の検証（3.6）まで。G4・G5 は仕様（3.1）まで。実装と GPU の実行は、後続の個別承認とする
- B. 4 つとも、仕様（3.1）、実装（3.5）、CPU の検証（3.6）まで行う。GPU の実行は、どの Unit も、後続の個別承認とする
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
U0：共通基盤の仕様、実装、CPU検証
G2：仕様、実装、CPU検証
G3：仕様、実装、CPU検証
G4：仕様のみ
G5：仕様のみ
G4・G5の実装は今回のConstruction対象外とし、後続の個別承認が必要。
GPU実行は全UnitのConstruction承認とは分離する。

## Q3. [依存の順序] G3 の実装と G2 の結果の関係

G3 の本番実行は、G2 の結果確認が必須の承認条件です。では、G3 の実装と CPU の検証は、G2 の結果を待ちますか。期限（2026-11-18）に影響します。

- A. G3 の実装・CPU の検証は、G2 の結果を待たずに進めてよい。G2 の結果確認に依存するのは、G3 の GPU 本番の承認だけ
- B. G3 の実装の開始も、G2 の結果確認の後にする
- C. Not yet defined
- X. Other (please specify)

[Answer]: A
G3の実装とCPU検証は、G2の結果を待たずに進めてよい。
ただし、G3のGPU本番実行には以下を必須とする。
G2の実行結果を確認する。
G2陽性対照の成立・不成立を判定する。
G3の評価条件と解釈への影響を確認する。
G3のrun_id、コマンド、GPU資源、時間見積りを提示する。
本人から個別承認を得る。
G2不成立の場合、G3のNO_GOを効果不存在の証拠として扱わない。
G2の結果を受けてG3仕様を変更する必要がある場合は、変更内容を記録して再承認を受ける。



## Q4. [Unit の種類] 各 Unit の種類（kind）

Unit の種類は、Construction で必要な設計の成果物を決めます（`service` は実行形態を持つ、`spec` は仕様の取り決め、`library` は再利用できるコード、など）。実験のスクリプトと仕様に、どの種類を当てますか。

- A. G2・G3 は `library`（`scripts/rebuttal/` のスクリプトと、そのテスト）。G4・G5 は `spec`（仕様のみ）
- B. 4 つとも `library`
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
Unitのkindは次のように設定する。
U0：library
G2：library
G3：library
G4：spec
G5：spec
G2・G3のlibraryには、実験スクリプト、設定、CPUテストを含める。
G4・G5は実行可能コードを作成せず、3.1 Functional Designで検証可能な実験仕様を完成させる。
追加条件：
Unit定義と依存関係DAGを提示する。
FR1〜FR5、NFR1〜NFR6を各Unitに対応づける。
U0の共通基盤は既存コードと未コミット差分を保護する。
GPU実行は本人がターミナルで行い、Claude Codeはコマンド提示のみとする。
Gitコミット、サブエージェント、GPU実行は禁止を継続する。
2.7完了後は成果物を提示して承認待ちで停止する。

## Follow-up: 依存関係の辺（2026-11-14、Functional Design の準備で判明）

U1・U2 → U0 の辺を外し、U0 の利用は Bolt 計画（Bolt 2 → 3 → 4）と契約で守る（「A. U1・U2 → U0 の辺を外す」を選択）。Q3 の回答の「U1〜U4 の実装上の依存先は U0」は、この変更で、「実装・実行時の利用関係（辺ではない）」に読み替える。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
