# Contract Design 質問

承認時の指示で、定義する契約の内容（U0 の共通インターフェース、G2・G3 の結果、承認ゲート、U3・U4 の入出力、再現性と保護）は決まっています。ここでは、契約を設計する上で**選択が必要な点だけ**を確認します。2.8 では契約の設計と文書化のみを行い、実験コードの実装は開始しません。

## 読み取り調査で確認した事実（回答の前提）

- 既存の実行記録は `src/affective_empathy_eval/reanalysis.py` の `ReanalysisRun` が担っています（**このファイルは Git に未追跡**です）。出力先がすでに存在すると `FileExistsError` で上書きせず、出力は `<analysis>/<run_id>/` 配下にだけ書き、入力ファイルへの書き込みを禁止し、例外で終わった run も `status=failed` の `manifest.json` を残します。
- 既存の `manifest.json`（例: `results/rebuttal/g1_scoring/g1b_qwen_001/manifest.json`）には、`run_id`、`status`、`command`、`git_sha`（HEAD の完全な ID）、`git_dirty_paths`（`git status --porcelain` の行）、`config_sha256`、`python`、`platform`、`host`、`inputs_sha256`、`outputs_sha256` があります。**未コミット差分の内容のハッシュ**と、**GPU・ドライバ・torch/CUDA の環境情報**は含まれていません（後者は G1 環境差検証の `g1_common.collect_runtime_environment` にあります）。
- `run_id` は、自動生成（`<UTC 日時>_<短いコミット>_<設定ハッシュ 8 桁>_<乱数 8 桁>`）と、`--run-id` で人が付ける名前（例: `g1b_qwen_001`）の両方が使われてきました。
- 既存の結果の形は、CSV の表（例: `variant_effects.csv`、`gate_decisions.csv`）、`summary.json`、`manifest.json` です。

## Q1. [契約の設計] manifest の拡張の仕方

「未コミット差分のハッシュ」「環境情報」「分割情報」などを記録するため、`manifest.json` を拡張します。

- A. 既存の `manifest.json` に項目を追加する（既存の項目の意味は変えず、`manifest_schema_version` を加える）。既存の run の manifest は変更しない
- B. 既存とは別の新しいファイル（`run_manifest.json`）を作り、既存の `manifest.json` はそのまま残す
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
既存のmanifest.jsonを拡張する。
既存フィールドの意味を変更しない。
manifest_schema_versionを追加する。
未コミット差分の内容のSHA-256ハッシュを記録する。
Git未追跡ファイルについても、実験で使用したものは内容ハッシュを記録する。
GPU、ドライバ、torch、CUDA、Pythonなどの実行環境を記録する。
Discovery/Confirmationの分割seed、pair_id一覧またはそのハッシュを記録する。
既存runのmanifestは変更しない。
既存のReanalysisRunは可能な範囲で再利用する。ただし、未追跡のreanalysis.pyを無条件に再現性の基準とはせず、内容ハッシュと依存関係を記録する。

## Q2. [契約の設計] `run_id` の付け方

`run_id` の生成と重複防止の契約を決めます。

- A. 人が付ける読みやすい名前（例: `g2_qwen_001`）を必須とし、同じ名前の出力先がすでにあれば拒否する（上書きしない）
- B. 自動生成の ID（日時、コミット、設定ハッシュ、乱数）を既定とし、人が付ける名前は使わない
- C. 自動生成の ID を既定としつつ、`--run-id` で読みやすい名前も指定でき、どちらも重複は拒否する
- D. Not yet defined
- X. Other (please specify)

[Answer]:C
自動生成run_idを既定とし、--run-idによる手動指定も許可する。
自動生成IDには日時、Gitコミット、設定ハッシュ、乱数を含める。
手動指定ではg2_qwen_001などの識別しやすい名前を許可する。
どちらも出力先が存在する場合は実行を拒否する。
既存のrun_id、結果、manifestを上書きしない。
同時実行による競合も防ぐため、出力ディレクトリは原子的に確保する。

## Q3. [契約の設計] G2・G3 の結果ファイルの形式

結果ファイルのスキーマの形式を決めます。

- A. 既存の流儀に合わせる: CSV の表（効果量、信頼区間、対照群、判定）、`summary.json`（判定結果と集計）、`manifest.json`。否定的結果と判定不能も同じ形式で保存する
- B. すべてを 1 つの JSON ファイルにまとめる
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
既存のCSV、summary.json、manifest.json形式を採用する。
CSVには以下を含める。
実験ID、run_id、モデル、条件、対照群
効果量、95%信頼区間
サンプル数、統計的評価結果
事前固定した成功基準に対する判定
summary.jsonには集計結果、成立・不成立・判定不能の区別、解釈上の制約を記録する。
否定的結果や実験失敗も保存する。ただし、実験の実行状態と科学的な判定結果は別フィールドとして扱う。


## Q4. [契約の設計] G2 の結果の G3 への受け渡し

G3 の本番承認には G2 の結果確認が必須です。この受け渡しを、ファイルの契約でどこまで強制しますか。GPU の実行は本人がターミナルで行います。

- A. G2 の実行が、判定の記録ファイル（`g2_verdict.json`。判定は `established` / `not_established` / `inconclusive`、根拠となる効果量・信頼区間・回復率、`run_id`、元の結果のハッシュ）を出力する。G3 の本番の実行コマンドは、そのファイルのパスを必須の引数として受け取り、存在と形式を検証して、ファイルのハッシュを G3 の manifest に記録する。人の承認の代わりにはならない（承認は別に記録）
- B. ファイルの契約は設けず、G2 の結果の確認は、人の承認の記録だけで行う
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
G2の結果をg2_verdict.jsonとして記録し、G3本番実行時の必須入力とする。
判定値は以下の3種類とする。
established
not_established
inconclusive
判定の根拠、効果量、信頼区間、回復率、run_id、参照結果のハッシュを含める。
G3本番ではg2_verdict.jsonの存在、形式、参照結果との整合性を検証し、そのハッシュをG3のmanifestに記録する。
ただし、このファイルはG3実行を自動承認するものではない。
G2がnot_establishedまたはinconclusiveの場合、G3本番は原則停止し、解釈上の制約を明記したうえで本人の追加承認を必須とする。
G3の実装とCPU検証には、このG2結果ファイルを要求しない。

## Q5. [契約の設計] 承認の記録の残し方

GPU の実行は、本人がターミナルで行います。実行の承認が manifest に残るようにするか、決めます。

- A. 実行コマンドに `--approval-ref <文字列>`（承認の参照。例: 承認を記録した文書の場所や日付）を必須とし、manifest に `approval` の項目（種別: dry-run / production、参照、記録時刻）として残す。承認が本当に得られたかを機械的には検証できないため、記録の目的に限る
- B. manifest には承認を記録せず、承認は作業の記録文書（`docs/<topic>/`）にだけ残す
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
GPU実行コマンドには--approval-refを必須とする。
manifestのapproval項目には以下を記録する。
実行種別（dry-run / production）
承認記録への参照
承認日時（確認できる場合）
実行記録日時
対象run_id
承認された実行条件との対応
承認の参照文字列が存在することは、実際の承認を保証しない。
そのため、本人が承認内容と実行コマンドの一致を確認する運用を必須とする。
追加条件：
既存のrun、manifest、入力データは変更しない。
契約のスキーマと検証規則を文書化する。
U3・U4は仕様上の入出力契約のみ定義する。
2.8ではコード実装を開始しない。
GPU実行は本人がターミナルで行う。
Gitコミット、サブエージェント、GPU実行は禁止を継続する。
契約の成果物を提示したら停止し、承認を求める。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
