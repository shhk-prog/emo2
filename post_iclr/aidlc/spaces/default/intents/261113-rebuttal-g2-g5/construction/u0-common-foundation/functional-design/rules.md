# Rules: U0 共通基盤

出典は `requirements` の FR2.1、FR5.1〜FR5.8、NFR1、NFR3〜NFR5、`contract-summary` の C1〜C5、`functional-design-questions.md` の Q1〜Q6 です。U0 には数値閾値はありません。

```yaml
rules:
  - id: BR1.1
    statement: run_id の出力先は、すでに存在すれば拒否する（自動生成でも手動指定でも）
    category: constraint
    applies_to: Run
    trigger: run の開始
    logic: IF 出力先ディレクトリが存在する THEN 実行を拒否し、既存のものを一切変更しない
    violation: 実行を停止し、標準エラーに理由を出す（出力先には何も書かない）
    source: FR5.1
  - id: BR1.2
    statement: 出力先ディレクトリは、原子的な作成で確保する
    category: constraint
    applies_to: Run
    trigger: run の開始
    logic: IF 作成が「すでに存在すれば失敗する」操作でなければ THEN 設計違反。同時に複数のプロセスが同じ run_id を確保しようとしたとき、成功するのは 1 つだけ
    violation: 失敗したプロセスは何も書かずに停止する
    source: FR5.1
  - id: BR1.3
    statement: 手動の run_id は定められたパターンに一致しなければならない
    category: validation
    applies_to: Run
    trigger: --run-id の指定
    logic: IF run_id がパターン ^[a-z0-9][a-z0-9_-]{2,63}$ に一致しない THEN 拒否
    violation: 拒否
    source: FR5.1
  - id: BR1.4
    statement: 出力は、その run の出力先の中にだけ書き、既存のファイルへの上書きと、入力ファイルへの書き込みを拒否する
    category: constraint
    applies_to: Run
    trigger: 出力の書き込み
    logic: IF 書き込み先が出力先の外、既存のファイル、または宣言した入力ファイルである THEN 拒否
    violation: 書き込みを拒否し、run を failed にする
    source: FR5.1
  - id: BR1.5
    statement: 既存の ReanalysisRun は変更せず、U0 は独立のクラスまたはラッパーとして設計する
    category: policy
    applies_to: Run
    trigger: 実装の設計
    logic: IF 既存コードの変更が不可避 THEN 理由、変更箇所、影響範囲を示して事前承認を求める
    violation: 承認なしの変更は禁止
    source: FR5.1
  - id: BR2.1
    statement: 開始時に manifest.start.json を作り、終了時に manifest.json を作る。どちらも同じ run の中で一度だけ作成する
    category: constraint
    applies_to: [StartRecord, Manifest]
    trigger: run の開始、終了
    logic: IF 一時ファイルに書いて検証し、原子的な rename で置く。部分的な JSON を残さない。既存のファイルは上書きしない
    violation: 作成の失敗は run を failed にする（Manifest が作れる場合）
    source: FR5.2
  - id: BR2.2
    statement: manifest.start.json には、run_id、コード、環境、承認の参照、入力のハッシュ、保護の実行前ダイジェスト、仕様の参照を含める
    category: validation
    applies_to: StartRecord
    trigger: run の開始
    logic: IF 必須項目が 1 つでも欠ける THEN 開始を拒否する（出力先を確保した後なら、failed の記録を残す）
    violation: 拒否
    source: FR5.2
  - id: BR2.3
    statement: コードの記録は、実行エントリーポイント、読み込まれたプロジェクト内の Python ファイル、設定、仕様書、分割ファイルを含め、各ファイルの Git での状態と SHA-256、束のハッシュ、git diff HEAD --binary のハッシュ、ライブラリのバージョンを記録する
    category: validation
    applies_to: CodeState
    trigger: run の開始
    logic: IF git_status が untracked のファイルが sha256 を持たない THEN 拒否
    violation: 拒否
    source: FR5.2
  - id: BR2.4
    statement: manifest v2 は v1 の項目の意味を変えず、項目を加えるだけ。manifest_schema_version がないものは 1 とみなす
    category: constraint
    applies_to: Manifest
    trigger: manifest の読み込み、作成
    logic: IF v2 が v1 の項目を削除または意味変更 THEN バージョンを上げ、decision_log に記録し、再承認を受ける。読み手は未知の項目を無視する
    violation: 検証エラー
    source: FR5.2
  - id: BR2.5
    statement: status と execution_status は対応しなければならない
    category: validation
    applies_to: Manifest
    trigger: manifest の検証
    logic: IF status=completed なら execution_status=success、status=failed なら execution_status=failed。不一致は検証エラー。status の値は拡張しない
    violation: 検証エラー（その run を結果として使わない）
    source: FR5.2
  - id: BR2.6
    statement: manifest.start.json だけがあり manifest.json がない run は「未完了」とし、成功結果として使わない。科学的な否定的結果とは区別する
    category: policy
    applies_to: Run
    trigger: 結果の読み込み
    logic: IF manifest.json が存在しない THEN 未完了。再実行は新しい run_id
    violation: 未完了の run の結果を使うことは禁止
    source: FR5.2
  - id: BR3.1
    statement: Discovery と Confirmation は pair_id 単位で分け、共通部分は空でなければならない
    category: constraint
    applies_to: SplitRecord
    trigger: 分割の作成、読み込み
    logic: IF 2 つの pair_id 集合が互いに素でない、または和集合がデータ全体と一致しない THEN run を failed にする
    violation: failed、error に split_not_disjoint
    source: FR2.1
  - id: BR3.2
    statement: 分割の seed、比率、pair_id 一覧（またはそのハッシュ）、元のデータのハッシュ、過去の利用履歴の確認への参照を split.json と manifest に記録する
    category: validation
    applies_to: SplitRecord
    trigger: 分割の作成
    logic: IF 項目が欠ける THEN 分割を拒否
    violation: 拒否
    source: FR2.1
  - id: BR3.3
    statement: 部位選択、方向推定、閾値調整、変換の学習は Discovery だけを入力にする。Confirmation は設定を固定した後の評価専用
    category: constraint
    applies_to: SplitRecord
    trigger: 分割を使う処理
    logic: IF 分割を使う処理が Confirmation の pair_id を、選択・推定・調整・学習の入力に渡す THEN 拒否する（U0 は、入力の pair_id を検査する共通の関数を提供する）
    violation: 拒否、failed
    source: FR2.1
  - id: BR4.1
    statement: GPU を使う実行（dry-run を含む）には --approval-ref が必須で、ない場合はモデルを読む前に拒否する
    category: authorization
    applies_to: [Run, ApprovalRecord]
    trigger: GPU を使う run の開始
    logic: IF device が GPU で、--approval-ref がない THEN 拒否
    violation: 拒否（出力先を作らない）
    source: FR5.4
  - id: BR4.2
    statement: GPU を使う実行は、SLURM の srun の中でなければならない。SLURM の割り当ての環境変数（ジョブ ID）がなければ拒否する
    category: authorization
    applies_to: Run
    trigger: GPU を使う run の開始
    logic: IF slurm.job_id がない THEN 拒否
    violation: 拒否（出力先を作らない）
    source: FR5.4
  - id: BR4.3
    statement: --approval-ref は承認の記録であり、承認そのものではない。承認が本当に得られたかは機械的には検証できないため、本人が承認内容と実行コマンドの一致を確認する運用を必須とする。GPU の dry-run と本番は run_id ごとに別々に承認する
    category: policy
    applies_to: ApprovalRecord
    trigger: GPU を使う run の実行
    logic: IF 運用の確認が行われていない THEN その実行を承認されたものとみなさない。GPU の実行は本人がターミナルで行い、Claude Code は実行コマンドの提示のみ
    violation: 運用違反。記録に残す
    source: FR5.4
  - id: BR4.4
    statement: 環境変数による SLURM の検証は CPU のモックでのテストで行い、実際の GPU 実行の許可とは区別する
    category: policy
    applies_to: Run
    trigger: テスト
    logic: IF テストが環境変数で SLURM を模擬する THEN run_kind は cpu_test で、承認の記録は不要
    violation: なし
    source: FR5.4
  - id: BR5.1
    statement: 保護対象（既存の結果、データ、設定、過去の Intent）は、実行の前後で変わってはならない。この run の出力先と、現在の Intent の作業文書は対象外
    category: constraint
    applies_to: ProtectionCheck
    trigger: run の終了
    logic: IF before と after の一覧のダイジェスト、または宣言した入力と重要ファイルの内容ハッシュが異なる THEN unchanged=false
    violation: 成功として確定せず、差分を記録して報告する。execution_status は failed、error は protected_path_modified
    source: FR5.1
  - id: BR5.2
    statement: 保護の確認は 2 段階（一覧のダイジェストと、重要な小ファイル・宣言した入力の内容ハッシュ）で行い、メタデータだけの変化と内容ハッシュの不一致を区別して記録する。シンボリックリンクと対象外への参照で確認を回避できないようにする
    category: constraint
    applies_to: ProtectionDigest
    trigger: 保護の確認
    logic: IF 保護対象の中に、対象外を指すシンボリックリンクがあり、リンク先を安全に検証できない THEN 実行を拒否する（承認時の条件 3）。具体的な実装方式は 3.5 の計画の承認の前に確定する
    violation: 実行を拒否
    source: FR5.1
  - id: BR5.3
    statement: 未コミットの差分、作業ツリー、既存の run は、この run が変更しない（stash、reset、checkout、上書き、コミットをしない）
    category: constraint
    applies_to: Run
    trigger: すべての実行
    logic: IF 作業が未コミットの変更を変える THEN 拒否
    violation: 拒否
    source: FR5.1
  - id: BR5.4
    statement: raw_recorder が既定の None のとき、既存の関数の戻り値と測定プロトコルは変わらない。予期しない影響が見つかった場合は、実装の前に停止して報告する
    category: constraint
    applies_to: CodeState
    trigger: 実装の検証
    logic: IF 回帰テストが失敗する THEN 実装を停止して報告する
    violation: 停止
    source: FR5.3
  - id: BR6.1
    statement: 仕様の変更、実験の判断、否定的結果は docs/decision_log.md に記録する
    category: policy
    applies_to: Run
    trigger: run の完了、仕様の変更
    logic: IF 記録がない THEN その run の結果を報告に使わない
    violation: 運用違反
    source: FR5.5
  - id: BR6.2
    statement: 仕様に必ず含める項目の共通の一覧（仮説、反証条件、対照群、評価指標、数値閾値、成功基準、設定値、統計設計）と、複数比較の補正の共通の方針を管理する。各実験の仕様の固定は U1〜U4 が行い、承認を受けるまで GPU 実行の承認に進めない。根拠のない値を仮置きして確定しない
    category: policy
    applies_to: Run
    trigger: 仕様の作成
    logic: IF 仕様に必須項目が欠ける、または数値に根拠がない THEN 承認に進めない。manifest の spec_ref に仕様書のパスと SHA-256 を記録する
    violation: 承認に進めない
    source: FR5.6
  - id: BR6.3
    statement: 複数の比較には、事前指定した補正を適用する。比較の family と補正の方法は、各 Unit の仕様で固定し、U0 は共通の方針の枠だけ提供する
    category: policy
    applies_to: Run
    trigger: 仕様の作成
    logic: IF family と補正が仕様にない THEN 承認に進めない
    violation: 承認に進めない
    source: FR5.8
  - id: BR6.4
    statement: 結果の解釈と rebuttal_draft.md への反映は、結果の確認と承認の後に行う。否定的結果も保存し、保存した事実を manifest の negative_result_saved に記録する
    category: policy
    applies_to: Manifest
    trigger: 結果の解釈、反映
    logic: IF 承認なしに rebuttal_draft.md が変更された THEN 運用違反
    violation: 運用違反
    source: FR5.7
  - id: BR6.5
    statement: 実験の実行状態（execution_status）と科学的判定は別の項目。実行が失敗した run には科学的判定を付けない（not_applicable）
    category: policy
    applies_to: Manifest
    trigger: 結果の記録
    logic: IF execution_status=failed THEN scientific_verdict=not_applicable
    violation: 検証エラー
    source: FR5.5
```

## 規則の概要

規則は 27 件（BR1.1〜BR6.5）で、U0 の FR 9 件すべてに対応します（`traceability.json`）。

| 群 | 内容 | 規則 |
|---|---|---|
| BR1 | run_id と出力先 | BR1.1〜BR1.5 |
| BR2 | manifest | BR2.1〜BR2.6 |
| BR3 | 分割 | BR3.1〜BR3.3 |
| BR4 | GPU 運用と承認の記録 | BR4.1〜BR4.4 |
| BR5 | 既存資産の保護 | BR5.1〜BR5.4 |
| BR6 | 記録、仕様の固定、結果の扱い | BR6.1〜BR6.5 |
