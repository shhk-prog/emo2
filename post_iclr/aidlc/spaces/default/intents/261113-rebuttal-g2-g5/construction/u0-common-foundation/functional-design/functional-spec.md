# Functional Spec: U0 共通基盤（u0-common-foundation）

**この文書は仕様書で、コードは含みません。** U0 の実装は、3.5 の計画の承認の後です。上流の成果物: `requirements`（FR2.1、FR5.1〜FR5.8、NFR1、NFR3〜NFR5）、`unit-of-work`、`contract-summary`（C1〜C5）。ワークフローと状態遷移は、この文書が正本です。データの形は `entities.md`、判断の規則は `rules.md` にあります。

## 1. 目的と範囲

G2〜G5 の実験が共通して使う「実行の記録、承認の記録、保護の確認、分割」の仕組みを定めます。既存実装を優先して再利用し、主解析のコードと既存の `ReanalysisRun` は変更しません（BR1.5）。数値閾値は U0 にはありません。

### 再利用する既存の部品（読み取り調査）と、再利用の方法

| 既存の部品 | 場所（Git の状態） | U0 での扱い |
|---|---|---|
| `collect_code_hashes`、`code_bundle_sha256` | `scripts/rebuttal/g1_common.py`（未追跡） | 呼び出して再利用する。ファイル自体は変更しない |
| `git_path_states` | 同上 | 同上 |
| `collect_runtime_environment`、`collect_g1b_environment` | 同上 | 同上。GPU の情報、SLURM の割り当て、torch を取得 |
| `ReanalysisRun` の書き込み規則 | `src/affective_empathy_eval/reanalysis.py`（未追跡） | **規則だけ参考にし、呼び出さない**（出力先の確保が原子的でないため）。新しい独立クラスで実装する |
| `sha256_file` | 同上 | 小さい関数のため、U0 でも同等の関数を持つ（既存への依存を避ける） |

未追跡のファイルを再現性の基準とはせず、使ったもののハッシュを記録します（BR2.3）。

## 2. ワークフロー

### W1: run の開始

1. 引数を検証する（実験 ID、run の種類、`--run-id` のパターン。BR1.3）。
2. GPU を使う場合（dry-run を含む）: `--approval-ref` の有無（BR4.1）、srun の中か（BR4.2）を検査する。どちらかが満たされなければ、出力先を作らず、モデルを読まずに拒否する。
3. 出力先を原子的に確保する（BR1.1、BR1.2）。すでに存在すれば拒否する。
4. 入力ファイルを宣言する。出力先の中にある入力は拒否する（BR1.4）。
5. 保護対象の実行前ダイジェストを取る（W4）。
6. コードの状態、環境、承認の記録、仕様の参照（`spec_ref`）を集める（BR2.3、BR6.2）。分割を使う実験は、分割の記録を作るか読み込む（W3）。
7. `manifest.start.json` を、一時ファイルに書いて検証し、原子的な rename で置く（BR2.1、BR2.2）。必須項目が欠ければ開始を拒否する。

### W2: run の終了

1. 出力を、この run の出力先の中にだけ書く（BR1.4）。
2. 保護対象の実行後ダイジェストを取り、実行前と比較する（W4）。
3. 出力のハッシュを集める。
4. 状態を決める。保護対象の変更が見つかった場合は `failed`（error は `protected_path_modified`、BR5.1）。分割が不正なら `failed`（`split_not_disjoint`、BR3.1）。捕捉できる例外でも `failed`。それ以外は `completed`（`execution_status: success`）。
5. `manifest.json` を、一時ファイル→検証→原子的な rename で一度だけ置く（BR2.1）。`status` と `execution_status` の対応を検証してから置く（BR2.5）。
6. 実行が失敗した run の科学的判定は `not_applicable`（BR6.5）。否定的結果（成功した run の不成立の判定）は、そのまま保存し、`negative_result_saved` を記録する（BR6.4）。

### W3: Discovery/Confirmation の分割

1. 新しい seed と比率（原則 0.5/0.5）で、`pair_id` を並べ替えて分ける（既存の RQ3 と同じ流儀の `pair_id` 単位。ただし新しい seed）。
2. 共通部分が空で、和集合が全体と一致することを検証する（BR3.1）。
3. `split.json`（seed、比率、各一覧とそのハッシュ、元データのパスとハッシュ、過去の利用履歴の確認への参照）を書き、manifest に要約を載せる（BR3.2）。
4. 利用する処理が渡す入力の `pair_id` を、共通の検査関数で確認する。選択・推定・調整・学習に Confirmation の `pair_id` が含まれたら拒否する（BR3.3）。

### W4: 保護の確認（2 段階）

1. 保護対象の範囲（下の「保護対象」）について、（相対パス、サイズ、更新時刻 ns）の一覧のダイジェストを取る。
2. 重要な小ファイル（JSON、CSV、YAML、Markdown、TXT）と、run の入力に宣言した全ファイルについて、内容の SHA-256 を取る。大きい npz は、入力に宣言した場合だけ内容ハッシュを取る。
3. この run の出力先と、現在の Intent の作業文書は、対象から除く。
4. 実行後に同じ手順で取り直し、比較する。メタデータだけの変化（`metadata_only_changes`）と、内容ハッシュの不一致（`content_mismatches`）を別に記録する。
5. シンボリックリンクは追跡しない。保護対象の中に対象外を指すリンクがあり、リンク先を安全に検証できない場合は、実行を拒否する（BR5.2。承認時の条件 3）。具体的な実装方式は 3.5 の計画の承認の前に確定する。
6. 変更が見つかったら、成功として確定せず、差分を記録して報告する（BR5.1）。

**保護対象（Q1）**: `v1/results`、`v2/results`、`v3/results`、`behavioral/results`、`results/derived`、`results/ablation`、`results/rebuttal` の既存の run、`demo/cache`、`v1/data/processed`、`configs`、過去の AI-DLC Intent（`aidlc/spaces/default/intents/261112-*`）。除外: この run の出力先、現在の Intent（`261113-rebuttal-g2-g5`）の作業文書。

### W5: GPU の実行と承認の記録（運用）

1. 本人が、`run_id` ごとに、dry-run と本番を別々に承認する（承認の内容: 実行コマンド、GPU の種類と VRAM、想定時間、メモリの見積り、dry-run の結果）。
2. 本人が、承認した内容と実際の実行コマンドの一致を確認してから、ターミナルで srun の中で実行する。Claude Code は実行コマンドの提示のみを行う（BR4.3）。
3. 実行は W1〜W2 に従う。`--approval-ref` は、`manifest.approval` に、種別、参照、承認日時（確認できる場合）、記録日時、`run_id`、実際の実行条件として残る。承認そのものではない。
4. 環境変数で SLURM を模擬するテストは `cpu_test` で、承認の記録は不要（BR4.4）。

## 3. 状態遷移（run の状態）

```mermaid
stateDiagram-v2
    [*] --> 拒否: 事前検査の失敗（BR1.1, BR4.1, BR4.2）
    [*] --> 開始済み: 出力先の確保と manifest.start.json（BR2.1）
    開始済み --> 完了: manifest.json (completed / success)
    開始済み --> 失敗: manifest.json (failed / failed)
    開始済み --> 未完了: manifest.json が作られない（強制終了、時間切れ）
    完了 --> [*]
    失敗 --> [*]
    未完了 --> [*]
```

| 状態 | 判定の条件 | 結果の使い方 |
|---|---|---|
| 拒否 | 出力先が作られていない | 記録なし。標準エラーに理由 |
| 開始済み | `manifest.start.json` のみがあり実行中 | まだ使わない |
| 完了 | `manifest.json` が `status=completed` かつ `execution_status=success` | 結果として使える（科学的判定は別） |
| 失敗 | `manifest.json` が `status=failed` かつ `execution_status=failed` | 結果として使わない。原因を記録 |
| 未完了 | `manifest.start.json` のみで、`manifest.json` がない | 結果として使わない。科学的な否定的結果とは区別。再実行は新しい `run_id` |

`status` と `execution_status` の不一致は、どの状態にも当てはまらない検証エラーです（BR2.5）。

## 4. 導出図（正本は `entities.md`）

```mermaid
erDiagram
    Run ||--|| StartRecord : has
    Run |o--o| Manifest : has
    Run ||--|| ProtectionCheck : has
    Run |o--o| ApprovalRecord : has
    Run |o--o| SplitRecord : uses
    StartRecord ||--|| CodeState : contains
    StartRecord ||--|| Environment : contains
    CodeState ||--|{ CodeFile : lists
    Environment ||--|| SlurmAllocation : has
    ProtectionCheck ||--|{ ProtectionDigest : compares
```

## 5. 契約（C1〜C5）と規則、テストの対応

テストは、すべて CPU とモックのモデルで行い、GPU は使いません（3.5 で実装し、3.6 で実行）。C6、C7 の検証は U1 の仕様でも定めます。

| 契約 | 規則 | CPU テスト（Q6 の番号） |
|---|---|---|
| C1 run_id と出力先 | BR1.1〜BR1.5 | T1: 重複する `run_id` の拒否、複数プロセスの同時確保で 1 つだけ成功（(1)）。T1b: 手動の `run_id` のパターン |
| C2 manifest v2 | BR2.1〜BR2.6、BR6.5 | T2: v2 の必須項目と v1 の読み込み（(2)）。T3: `status` と `execution_status` の不一致の拒否（(3)）。T3b: 開始記録のみが残る異常終了（未完了）の判定。T3c: 部分的な JSON が残らない（一時ファイルと rename） |
| C3 分割 | BR3.1〜BR3.3 | T4: 共通部分の検出と、共通部分があるときの失敗（(4)）。T4b: Confirmation を選択に使う入力の拒否 |
| C4 承認の記録 | BR4.1〜BR4.4 | T6: `--approval-ref` がない GPU 実行と、srun の外の実行の拒否（環境変数で模擬。(6)） |
| C5 保護 | BR5.1〜BR5.4 | T5: 保護対象の変更の検出（一時ディレクトリで模擬。メタデータのみと内容の不一致を区別。シンボリックリンクの回避の検出。(5)）。T8: `raw_recorder=None` で既存の挙動が変わらない（既存の `tests/test_likelihood.py` などの回帰。(8)） |
| C6 結果（U1・U2 が提供） | BR6.4、BR6.5 | T9: 否定的結果の保存（(9)）。G2 固有の判定のテストは U1 |
| C7 `g2_verdict.json`（U1 が提供） | （U1 の仕様） | T7: 欠落・改ざん・判定別の検証（(7)）。U1 の仕様でも追加テスト |

CPU テストの追加によって、ベースライン（`pytest` 341 件合格・3 件除外）を下回らないこと、新規・変更ファイルに `ruff` のエラーを残さないことが、3.6 の合格条件です。

## 6. 異常系

| 状況 | 振る舞い | 記録 |
|---|---|---|
| 出力先がすでに存在 | 拒否 | なし |
| GPU 実行で `--approval-ref` がない、または srun の外 | モデルを読む前に拒否 | なし |
| `manifest.start.json` の必須項目が欠ける | 開始を拒否 | なし（出力先確保後なら failed の記録） |
| 分割に共通部分 | run を failed | `split_not_disjoint` |
| 保護対象の変更を検出 | 成功として確定しない | `protected_path_modified`、差分を記録 |
| 例外 | run を failed | `execution_status: failed`、error |
| 強制終了、時間切れ | `manifest.start.json` のみが残る | 未完了として扱う |
| `raw_recorder=None` の回帰テストの失敗 | 実装を停止して報告 | — |

## 7. 3.1 または 3.5 の前に解決する事項（U0 の範囲）

| # | 事項 | 状態 | 解決の内容 |
|---|---|---|---|
| 1 | 保護対象ファイルの範囲 | **解決** | Q1。上の「保護対象」 |
| 2 | ダイジェストの算出方法 | **解決** | Q2。W4 の 2 段階 |
| 3 | `code_files` に含める依存コードの範囲 | **解決** | Q3。`entities.md` の CodeState、BR2.3 |
| 4 | G2〜G5 の成功基準と数値閾値 | U1〜U4 の 3.1 で解決 | U0 には数値閾値がない |
| 5 | 異常終了時の manifest の記録 | **解決** | Q4、Q5。W1、W2、状態遷移 |
| 6 | 契約の検証テスト | **解決（U0 の範囲）** | Q6。第 5 節の表。G2 固有は U1 |

## 8. 要件の対応

依存関係の修正（2026-11-14）: Units Generation で、U1・U2 → U0 の DAG の辺を外した。U1・U2 が U0 の成果（C1〜C5）を使う関係は、実装の順序（Bolt 2 → 3 → 4）と契約で守る。この仕様書の内容は変わらない。

承認時の条件（2026-11-14）: 既存の `ReanalysisRun` は変更せず独立クラスで実装する（BR1.5）。`manifest.start.json` のみの run は未完了で、科学的な否定的結果と区別する（BR2.6）。保護対象の変更を検出したら正常完了として扱わない（BR5.1）。FR 9 件と規則 27 件の追跡可能性を維持する。

FR2.1（分割の共通処理）は W3、BR3.1〜BR3.3。FR5.1〜FR5.3 は W1、W2、W4、BR1、BR2、BR5。FR5.4 は W5、BR4。FR5.5 は BR6.1、BR6.5。FR5.6、FR5.8 は BR6.2、BR6.3（共通管理。各実験の仕様固定は U1〜U4）。FR5.7 は BR6.4。詳細な対応は `traceability.json` にあります。

## Assumptions & Open Questions

- 契約 C2 に、`manifest.start.json`（開始記録）を追加する。項目の追加であり、v1 の項目の意味は変えない（`manifest_schema_version` は 2 のまま）。
- シンボリックリンク: 安全に検証できない場合は拒否する（承認済み）。「安全に検証できる」の具体的な条件（例: リンク先が保護対象の内側に解決される場合のみ許す）は、3.5 の計画の承認の前に確定する（未決）。
- 承認時の条件 5: `manifest.start.json` の追加は C2 の契約変更として `contract-summary.md` に記録した（項目の追加。v1 の意味は変えない）。実装とテスト（T2、T3b、T3c）がこれに整合する。
- 小ファイルの定義（重要ファイルとして内容ハッシュを取る拡張子）は、Q2 のとおり JSON、CSV、YAML、Markdown、TXT。追加の拡張子が必要になれば、項目の追加として扱う。
