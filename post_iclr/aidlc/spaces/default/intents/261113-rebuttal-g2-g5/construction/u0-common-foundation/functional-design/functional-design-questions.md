# Functional Design 質問: U0 共通基盤（u0-common-foundation）

Bolt 1 の 3.1 の最初の Unit です。ここでは、Inception で未決だった次の 4 項目を、**既存コードと保存結果の読み取り調査**に基づいて決めます（保護対象の範囲、ダイジェストの方法、`code_files` の範囲、異常終了時の manifest）。契約の検証テストの設計は、仕様書（functional-spec.md）に書き、3.5 の計画の承認の前に確認します。数値の閾値は U0 にはありません（U1〜U4 で決めます）。

## 読み取り調査で確認した事実（回答の前提）

- **保護したい既存資産のサイズ**（ファイル数）: `v1/results` 391 MB（512）、`v2/results` 798 MB（161）、`v3/results` 0.3 MB（29）、`behavioral/results` 14 MB（122）、`results/rebuttal` 103 MB（356）、`results/derived` 0.7 MB、`results/ablation` 2 MB、`demo/cache` 20 MB、`v1/data/processed` 1.6 MB、`configs` 45 KB。合計約 1.3 GB で、うち大きいのは `v2/results` と `v1/results` です（`v1/results/cache` の npz など）。
- **コードの記録に使える既存の関数**（`scripts/rebuttal/g1_common.py`。Git に未追跡）: `collect_code_hashes`（実行時に読み込まれたプロジェクト内の Python ファイルを `sys.modules` から集めて SHA-256 を記録）、`git_path_states`（各ファイルが clean / modified / untracked かを記録）、`collect_runtime_environment`、`collect_g1b_environment`（OS・カーネル・SLURM の割り当てと torch の情報）、`code_bundle_sha256`。G1 の本番（`g1b_qwen_001`）で実際に使われています。
- **既存の `manifest.json`**: `git_dirty_paths` は `git status --porcelain` の行で、差分の内容のハッシュ、`code_files`、`environment`、`approval` を持ちません。異常終了時は、`ReanalysisRun.__exit__` が `status=failed` の manifest を残します（強制終了や SLURM の時間切れでは `__exit__` が呼ばれず、manifest が残らない可能性があります）。
- 既存の `ReanalysisRun`（`reanalysis.py`、Git に未追跡）は、出力先の確保が「存在確認のあとに mkdir」で、原子的ではありません。承認の方針どおり、変更せず、U0 に新しいラッパーまたは独立のクラスを置きます。
- 作業ツリーには、実験の再現に関わる未コミットの変更が 5 ファイルあります（`likelihood.py`、`run_behavioral_aipsy.py`、`run_rq1_state_induction.py`、`.gitignore`、`docs/decision_log.md`）。差分の内容は G1 用の `raw_recorder`（既定 `None`）の追加が中心です。

## Q1. [契約・保護] 保護対象ファイルの範囲

実行の前後で、変更されていないことを確認する範囲です（契約 C5）。この run が新しく作る出力先は、対象から除きます。

- A. 読み取り専用で守りたい既存の結果とデータ全体: `v1/results`、`v2/results`、`v3/results`、`behavioral/results`、`results/derived`、`results/ablation`、`results/rebuttal` の既存の run、`demo/cache`、`v1/data/processed`、`configs`。ほかの Intent の記録（`aidlc/spaces/default/intents/261112-*`）も含める
- B. A から `v2/results`（0.8 GB、今回の実験が使わない）を除く
- C. A から、その run が入力として読む範囲だけに絞る（run ごとに入力の一覧を宣言し、その範囲と、結果の置き場（`results/rebuttal` の既存の run）を守る）
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
既存の結果、データ、設定、過去のIntentをすべて保護対象とする。
v1/v2/v3/results
behavioral/results
results/derived、results/ablation
results/rebuttalの既存run
demo/cache
v1/data/processed
configs
過去のAI-DLC Intent（261112-*）
今回のrunが新規作成する出力先と、現在のIntentの作業文書は保護対象から除外する。
保護対象の変更を検出した場合は、結果を成功として確定せず、差分を記録して報告する。

## Q2. [契約・保護] ダイジェストの方法

保護対象の「実行前後で同じ」を確かめる方法です。約 1.3 GB の全ファイルの内容ハッシュを毎回取ると時間がかかります。

- A. 2 段階にする: (1) 毎回: 全ファイルの（相対パス、サイズ、更新時刻 ns）の一覧のダイジェスト。(2) 重要な小さいファイル（`*.json`、`*.csv`、`*.yaml`、`*.md`、`*.txt`。合計は数十 MB 程度）と、この run が入力に宣言した全ファイルは、内容の SHA-256 を取る。大きい npz は、一覧のダイジェストと、入力に宣言した場合だけ内容ハッシュ
- B. すべてのファイルの内容の SHA-256 を毎回取る（約 1.3 GB。実行前後で 2 回）
- C. 一覧のダイジェスト（パス、サイズ、更新時刻）のみ
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
2段階のダイジェスト方式を採用する。
保護対象全体について、相対パス、サイズ、更新時刻nsの一覧を比較する。
JSON、CSV、YAML、Markdown、TXTなどの重要ファイルと、runの入力に宣言した全ファイルについて、内容のSHA-256を計算する。
大きなnpzなどは、入力に使用する場合に内容ハッシュを必須とする。
メタデータのみの変化と内容ハッシュの不一致は区別して記録する。
シンボリックリンクや保護対象外への参照によって、保護確認を回避できないようにする。

## Q3. [契約・再現性] `code_files` に含める依存コードの範囲

manifest に記録する、実験で使ったコードの範囲です（契約 C2）。

- A. 既存の `collect_code_hashes` の方式を採用する: 実行で実際に読み込まれたプロジェクト内の Python ファイル（`sys.modules` から収集、`.venv` を除く）に、設定ファイル（YAML）、仕様書、入力の分割ファイルを必ず加え、各ファイルの Git での状態（clean / modified / untracked）と内容ハッシュ、全体の束のハッシュを記録する。`git diff HEAD --binary` の全体のハッシュも、別に記録する
- B. A に加えて、プロジェクト外の主要ライブラリ（torch、transformers、numpy、scipy、pandas）のバージョンも記録する
- C. Not yet defined
- X. Other (please specify)

[Answer]:B

既存のcollect_code_hashesを再利用し、実験で実際に使用したコードと設定のハッシュを記録する。
必須項目：
実行エントリーポイント
読み込まれたプロジェクト内のPythonファイル
使用した設定ファイル
仕様書と分割ファイル
Git上の状態（clean / modified / untracked）
ファイルごとのSHA-256
code_bundle_sha256
git diff HEAD --binaryのハッシュ
torch、transformers、numpy、scipy、pandasなどのライブラリバージョン
Python、CUDA、GPU、ドライバ、SLURM環境情報
未追跡ファイルはgit diffに含まれないため、個別の内容ハッシュを必須とする。

## Q4. [契約・異常終了] 異常終了時の manifest の記録

強制終了や SLURM の時間切れでは、Python の例外処理が走らず、`failed` の manifest が残りません。

- A. 開始時に、出力先を確保した直後に、`execution_status: running` の manifest を書く（コードの状態、環境、承認の記録、入力のハッシュを含む）。正常終了または例外では、同じ項目を `success` か `failed` に更新して、最終の項目（終了時刻、出力のハッシュ）を加える。`running` のまま残った run は、「異常終了（結果なし）」として扱い、検証で拒否し、再実行は新しい `run_id`。**ただし、既存の run が「書き込み禁止」の原則（上書きしない）に対して、この更新は例外になる**ため、manifest だけを更新を許す
- B. 開始時の記録は別ファイル（`manifest.start.json`）に書き、`manifest.json` は終了時に 1 回だけ書く。`manifest.start.json` があって `manifest.json` がなければ、異常終了として扱う（どのファイルも上書きしない）
- C. Not yet defined
- X. Other (please specify)

[Answer]:B
開始記録と終了時のmanifestを分離する。
開始時：manifest.start.jsonを新規作成する。
正常終了時：manifest.jsonを新規作成する。
捕捉できる例外終了時：status=failedのmanifest.jsonを作成する。
強制終了・SLURM時間切れなど：manifest.start.jsonのみが残る可能性を許容する。
manifest.start.jsonのみが存在するrunは未完了として扱い、成功結果として利用しない。
開始記録には、run_id、コード、環境、承認参照、入力ハッシュなどを含める。
ファイルは同一run内でも原則として一度だけ作成する。必要に応じて一時ファイルと原子的なrenameを使い、部分的なJSONが残ることを防ぐ。
既存runの再利用や上書きは行わない。
再実行時には新しいrun_idを使用する。

## Q5. [契約] 既存の `status` と `execution_status` の二重管理の扱い

承認の方針で、`status=completed ⇔ execution_status=success`、`status=failed ⇔ execution_status=failed` と決まっています。Q4 の `running`（または開始のみの状態）の扱いを決めます。

- A. `status` は `completed` / `failed` のまま、`running` の間は `status` を書かない（欠ける）か `running` と書く。検証では、`status` が欠ける、または `running` で、manifest が確定していないものを「未完了」として拒否する
- B. `status` に `running` を加える（既存の値の集合を拡張する）。後方互換の読み手は、未知の値を未完了とみなす
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
Q4=Bを採用するため、実行開始時点ではmanifest.jsonを作成しない。
manifest.start.jsonのみ：未完了
manifest.jsonのstatus=completed、execution_status=success：正常終了
manifest.jsonのstatus=failed、execution_status=failed：失敗終了
statusとexecution_statusが不一致の場合は検証エラーとする。
既存のstatusの値は拡張せず、後方互換性を維持する。
未完了runは独立した状態として判定し、科学的な否定的結果と混同しない。

## Q6. [検証] 契約の検証テストの設計

契約（C1〜C7）の検証規則を確かめる CPU のテストの範囲です（モックのモデルのみ、GPU なし）。

- A. 次をすべて含める: (1) 重複する `run_id`（同時作成の競合を含む。複数プロセスで同時に確保しても 1 つだけ成功する）の拒否、(2) manifest v2 の必須項目と、v1 の manifest の読み込み（後方互換）、(3) `status` と `execution_status` の不一致の拒否、(4) 分割の共通部分がないことの検証と、共通部分があるときの失敗、(5) 保護対象の変更の検出（一時ディレクトリで模擬）、(6) `--approval-ref` がない GPU の実行と、srun の外での実行の拒否（環境変数で模擬）、(7) `g2_verdict.json` の検証（成立、不成立、判定不能、改ざん、欠落の各場合）、(8) `raw_recorder=None` で既存の挙動が変わらないこと（既存の `tests/test_likelihood.py` などの回帰）、(9) 否定的結果の保存
- B. A のうち (1)〜(6) と (8) のみ。(7) と (9) は U1 の 3.1 で決める
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
提示された(1)〜(9)のCPUテストをすべて採用する。
特に以下を必須とする。
run_idの同時確保競合テスト
manifest v1/v2の互換性テスト
開始記録のみが残る異常終了のテスト
statusとexecution_statusの整合性テスト
Discovery/Confirmationの重複検出
保護対象の変更検出
approval-ref欠落とsrun外実行の拒否
g2_verdict.jsonの欠落・改ざん・判定別テスト
raw_recorder=Noneの回帰テスト
否定的結果の保存テスト
G2固有の判定ロジックについてはU1でも追加テストする。
環境変数によるSLURM検証はCPUモックテストとし、実際のGPU実行許可とは区別する。
追加条件：
U0は既存ReanalysisRunを変更せず、独立クラスまたはラッパーとして設計する。
C1〜C7の契約とテストの対応関係を明記する。
3.1では仕様書のみ作成し、コードは実装しない。
Gitコミット、サブエージェント、GPU実行は禁止を継続する。
U0のfunctional-spec.mdを提示したら停止し、承認を求める。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
