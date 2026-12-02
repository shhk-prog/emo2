# Contract Summary

この文書は、Unit 間の契約の**設計と文書化**です。実験コードの実装はしていません。実装は後続の Construction（3.5）で、承認を受けてから行います。

上流の成果物: `unit-of-work`（`../units-generation/unit-of-work.md`）、`unit-of-work-dependency`（`../units-generation/unit-of-work-dependency.md`）、`requirements`（`../requirements-analysis/requirements.md`）。Domain Design は省略したため、構成要素の一覧（`components`）はありません。回答は `contract-design-questions.md` の Q1〜Q5 と、承認時の追加の明確化（7 項目）によります。

契約の項目名は、3.1 Functional Design と実装の段階で、衝突や不足が見つかった場合に調整します（変更は記録して再承認を受ける）。**数値の閾値は、ここでは定めません**（3.1 で決める）。

## 依存関係の修正の反映（2026-11-14）

Units Generation で、U1・U2 → U0 の DAG の辺を外した（仕様設計を U0 の実装に依存させないため）。この文書の契約の提供・利用の関係（Provider Unit、Consumer）は、DAG の辺ではなく、実装・実行時の利用関係を表す。U0 を先に実装する順序は、Bolt 計画（Bolt 2 → 3 → 4）で守る。契約の内容は変わらない。

## 契約の一覧

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C1 | U0 | U1、U2（U3、U4 は仕様のみ） | `run_id` の生成と出力先の確保（ライブラリの関数と CLI の引数、ファイルシステムの配置） | U0 |
| C2 | U0 | U1、U2、後続の集計・解析 | `manifest.json` の共有スキーマ（`manifest_schema_version` = 2） | U0 |
| C3 | U0 | U2（U4 は仕様で参照） | Discovery/Confirmation の分割情報（`split.json` と manifest の項目） | U0 |
| C4 | U0 | U1、U2 | 承認の記録（`--approval-ref` と manifest の `approval`）、GPU の実行条件の検査 | U0 |
| C5 | U0 | U1、U2 | 既存資産の保護の確認（実行の前後） | U0 |
| C6 | U1、U2 | 後続の集計・解析、本人の確認 | G2・G3 の結果ファイル（CSV、`summary.json`） | U1（G2）、U2（G3） |
| C7 | U1 | U2 | `g2_verdict.json`（G2 の結果の G3 への受け渡し） | U1 |
| C8 | U3（仕様） | 後続の実装 | G4 の入出力の契約（仕様のみ） | U3 |
| C9 | U4（仕様） | 後続の実装 | G5 の入出力の契約（仕様のみ） | U4 |

## 共通の取り決め

- **後方互換性（承認時の明確化 1）**: `manifest_schema_version` を導入する。既存の `manifest.json`（この項目がないもの）は、バージョン 1 とみなす。バージョン 2 は、バージョン 1 の既存項目の**意味を変えず、項目を加えるだけ**とする。既存の run の manifest は書き換えない。読む側は、未知の項目を無視し、`manifest_schema_version` がなければ 1 として扱う。
- **バージョンの上げ方**: 項目の追加は、同じバージョンの範囲で行ってよい。既存項目の意味の変更や削除は、バージョンを上げ、変更を `docs/decision_log.md` に記録し、再承認を受ける。
- **実行状態と科学的判定の分離（承認時の明確化 4）**: 実行状態（`execution_status`: `success` / `failed`）は manifest の項目、科学的判定（`scientific_verdict`: `established` / `not_established` / `inconclusive`）は `summary.json` の項目として、別のフィールドにする。実行が失敗した run には、科学的判定を付けない（`not_applicable`）。否定的結果（`not_established`）と判定不能（`inconclusive`）も、成功した run として保存する。
- **既存の `status` との対応（Contract Design の承認の条件 2）**: 既存の manifest の `status` は `completed` / `failed` のまま維持する（後方互換性）。バージョン 2 では `execution_status` を加え、`status=completed` ⇔ `execution_status=success`、`status=failed` ⇔ `execution_status=failed` とする。両者が食い違う manifest は、検証で拒否する（不整合が発生しない検証規則）。実行の途中や異常終了時の記録の方法は、3.1 で明確化する。科学的判定 `scientific_verdict` は、実行状態とは独立の項目である。
- **ファイル形式**: CSV は UTF-8、1 行目がヘッダー。JSON は UTF-8、`allow_nan=False`（NaN と無限大を書かない。欠測は `null`）。数値の精度は、効果量・信頼区間を倍精度で保存する。
- **所有**: 各契約の仕様は、表の Owner の Unit が持つ。破壊的な変更は、Owner が提案し、本人が承認する。

## C1: `run_id` と出力先

```yaml shared-schema
contract: C1_run_id_and_output_dir
provider: U0
consumers: [U1, U2]
output_root: results/rebuttal            # 既存の結果とは別の場所（FR5.1）
layout: "<output_root>/<analysis>/<run_id>/"
run_id:
  auto:                                   # 既定
    format: "<UTC日時 YYYYMMDDTHHMMSSZ>_<短い Git コミット>_<設定ハッシュ 8 桁>_<乱数 8 桁>"
  manual:                                 # --run-id で指定（任意）
    pattern: "^[a-z0-9][a-z0-9_-]{2,63}$"   # 例: g2_qwen_001
    note: 識別しやすい名前。重複は拒否
  uniqueness: 自動・手動のどちらも、出力先がすでに存在すれば実行を拒否する
allocation:
  method: atomic_mkdir                    # 承認時の明確化 3
  rule: >
    <analysis> までの親ディレクトリは作成してよいが、<run_id> のディレクトリは
    「すでに存在すれば失敗する」作成（exist_ok を使わない mkdir）で確保する。
    「存在を調べてから作る」方法は使わない（同時実行で競合するため）。
  on_conflict: FileExistsError で停止し、既存の run_id・結果・manifest を一切変更しない
write_rules:
  - 出力は <run_id> ディレクトリの中にだけ書く
  - 既存のファイルへの上書きを拒否する
  - 入力ファイルへの書き込みを拒否する
  - 例外で終わった run も、execution_status=failed の manifest を残す
```

- 既存の `ReanalysisRun` は、書き込みの規則（出力先の外への書き込み禁止、上書き禁止、入力の書き込み禁止、失敗時の manifest）が一致するため、規則と実装を参考にする。ただし、既存の実装は「存在を調べてから作る」形（`out_dir.exists()` の後に `mkdir`）であり、承認時の明確化 3 の原子的な確保を満たさない。**方針（Contract Design の承認の条件 1）**: 既存の `ReanalysisRun` は原則として変更しない。U0 に新しいラッパーまたは独立のクラスを設け、原子的なディレクトリの確保を実現する。既存コードの変更が不可避な場合は、理由、変更箇所、影響範囲を示して、事前承認を求める。
- `ReanalysisRun` を含む `src/affective_empathy_eval/reanalysis.py` は、Git に**未追跡**である。再現性の基準とは無条件にはせず、内容のハッシュと依存関係を C2 の `code_files` に記録する（Q1 の回答）。

## C2: `manifest.json`（`manifest_schema_version` = 2）

```yaml shared-schema
contract: C2_manifest_v2
provider: U0
consumers: [U1, U2, analysis]
file: manifest.json
compat:
  v1_fields_unchanged:               # 既存の項目。意味を変えない
    - analysis
    - run_id
    - status                          # completed | failed
    - error
    - role
    - replaces_primary_analysis       # false
    - started_at
    - finished_at
    - command
    - git_sha
    - git_dirty_paths
    - config_path
    - config_sha256
    - python
    - platform
    - host
    - inputs_sha256
    - outputs_sha256
    - notes
  absent_version_means: 1
added_in_v2:
  manifest_schema_version: 2
  execution_status: success | failed   # status と対応（completed=success）。食い違いは拒否
  experiment_id: g2 | g3 | g4 | g5 | u0_check
  run_kind: dry_run | production | cpu_test
  code_state:
    git_sha: <HEAD の完全な ID>
    git_diff_sha256: <git diff HEAD --binary の出力の SHA-256>     # 承認時の明確化 2
    git_dirty_paths: [<git status --porcelain の行>]
    code_files:                       # 実験で実際に使ったコード・設定ファイル（明示的に登録）
      - path: <プロジェクト相対のパス>
        sha256: <内容の SHA-256>
        git_status: tracked_clean | tracked_modified | untracked
    # git diff HEAD には未追跡ファイルが含まれないため、使った未追跡ファイルは
    # code_files に内容ハッシュを必ず記録する（承認時の明確化 2）
  environment:
    python: <バージョン>
    platform: <OS>
    host: <ホスト名>
    torch: <バージョン または null>
    cuda_runtime: <バージョン または null>
    cudnn: <バージョン または null>
    driver: <GPU ドライバのバージョン または null>
    gpus: [{name: <名前>, uuid: <UUID>, memory_gb: <数値>}]   # CPU の run は空
    attn_implementation: <値 または null>
    dtype: <値 または null>
    slurm: {job_id: <文字列 または null>, partition: <文字列 または null>, node: <文字列 または null>}
  seeds: {global: <整数>, split: <整数 または null>}
  split: <C3 の split の項目 または null>
  approval: <C4 の approval の項目 または null>
  protection: <C5 の protection の項目>
  spec_ref: {path: <承認済みの仕様書のパス>, sha256: <内容の SHA-256>}   # FR5.6
  upstream_runs:                       # 入力にした他の run（例: g2_verdict を出した G2 の run）
    - {run_id: <ID>, manifest_sha256: <SHA-256>, relation: <例: g2_verdict_source>}
  g2_verdict_sha256: <SHA-256 または null>   # G3 の production のとき必須（C7）
  g2_additional_approval:              # 追加（2026-11-14、第 3 段階）。任意項目。G3 の production で g2_verdict が established 以外のとき必須。それ以外は null
    ref: <追加承認の記録への参照の文字列>
    g3_run_id: <この G3 の run_id>        # この run の run_id と一致すること
    source_g2_run_id: <参照元の G2 の run_id>   # upstream_runs の g2_verdict_source と一致すること
    g2_verdict_sha256: <SHA-256>         # 上の g2_verdict_sha256 と一致すること
    g2_verdict: <inconclusive など>      # g2_verdict.json の verdict と一致すること
    constraints_acknowledged: [<承認された解釈上の制約>]
    recorded_at: <日時>
  negative_result_saved: true | false  # 否定的結果も保存したことの記録
validation:
  - manifest_schema_version が 2 のとき、added_in_v2 の必須の項目がすべてある
  - execution_status と status が対応している
  - outputs_sha256 の各ファイルの現在のハッシュが記録と一致する
  - run_kind が production または dry_run で GPU を使うとき、approval と slurm.job_id がある
  - G3 の production で g2_verdict が established 以外のとき、g2_additional_approval がある。g3_run_id、source_g2_run_id、g2_verdict_sha256、g2_verdict が、この run の run_id、upstream_runs、g2_verdict_sha256、g2_verdict.json の値と照合できる。ref が空、または照合できない、承認の記録が読めない場合は、GPU の実行を拒否する（モデルを読む前に停止する）
```

- **g2_additional_approval の限界（2026-11-14）**: `ref` の存在だけで承認済みと判断しない。機械的に検証できるのは、承認の記録の存在・読み取り可否と、G3 の run_id、参照元 G2 の run、`g2_verdict_sha256`、`g2_verdict` の照合までである。本人の個別承認が実際に得られたかは機械的には保証できない（C4 の注記と同じ限界）。個別承認の有効性を検証できない場合（記録がない、照合できない、読めない）は GPU の実行を拒否し、承認した内容と実際の実行コマンドの一致を本人が確認する運用（C4 の operating_rule）は維持する。追加承認の自動承認は行わない。この項目の追加は任意項目の追加のみで、過去の run と旧 manifest の意味は変更しない（G3 の run はまだ存在しない）。

- 実験で使った未追跡ファイル（例: `reanalysis.py`、`scripts/rebuttal/` の新しいスクリプト）は、`code_files` に `git_status: untracked` と内容ハッシュを記録する。`code_files` に何を載せるかは、実験の実装が使う読み込みの関数の一覧から決める（U0 が登録の関数を提供し、各 Unit が使ったファイルを登録する）。
- 環境情報の収集は、G1 環境差検証の `scripts/rebuttal/g1_common.py` の `collect_runtime_environment` を再利用の候補とする（使えるかは 3.1 で確認）。

## C3: Discovery/Confirmation の分割

```yaml shared-schema
contract: C3_split
provider: U0
consumers: [U2, U4_spec]
file: split.json                        # 分割の記録（run の出力先に保存）
fields:
  split_schema_version: 1
  unit_of_split: pair_id
  seed: <整数>                           # 新しい seed（FR2.1）
  ratio: {discovery: <割合>, confirmation: <割合>}   # 原則 0.5 / 0.5
  discovery_pair_ids: [<pair_id>, ...]
  confirmation_pair_ids: [<pair_id>, ...]
  discovery_pair_ids_sha256: <SHA-256>   # ソートした一覧の SHA-256
  confirmation_pair_ids_sha256: <SHA-256>
  n_discovery: <整数>
  n_confirmation: <整数>
  disjoint_verified: true                # 共通部分が空であることを検証済み
  source_dataset: {path: <パス>, sha256: <SHA-256>}
  prior_usage_review: <文書への参照>      # FR2.4: 既存の RQ1/RQ3/G1 での利用履歴の確認と、独立性の限界
manifest_link:
  - manifest.split に seed、ratio、n、pair_ids の SHA-256、split.json の SHA-256 を記録する
rules:
  - 同一の pair_id が両方に含まれてはならない（含まれる場合は run を failed にする）
  - 部位選択・方向推定・閾値調整・変換の学習は discovery_pair_ids のみを入力にする
  - confirmation_pair_ids は、設定を固定した後の評価専用にする
```

## C4: 承認の記録と GPU の実行条件

```yaml shared-schema
contract: C4_approval_record
provider: U0
consumers: [U1, U2]
cli:
  --approval-ref: >
    GPU を使う実行（device が cuda、dry-run を含む）では必須。承認の記録への参照
    （例: 承認を記録した文書の場所と日付）の文字列。未指定ならモデルを読む前に拒否する
  --run-kind: dry_run | production
manifest.approval:
  kind: dry_run | production           # 承認された実行の種別
  ref: <--approval-ref の文字列>
  approved_at: <日時 または null>        # 確認できる場合のみ
  recorded_at: <実行を記録した日時>
  run_id: <この run の run_id>
  conditions:                           # 実際の実行条件。承認時に提示された条件との照合に使う
    command: [<実際のコマンド>]
    device: <値>
    gpus: [<名前と VRAM>]
    slurm_job_id: <値>
  note: >
    ref の文字列があることは、実際の承認を保証しない。承認が本当に得られたかは機械的には
    検証できない。
gpu_run_preconditions:
  - SLURM の srun の中で実行されている（slurm.job_id がある）。ない場合は拒否する
  - --approval-ref がある
  - 同じ出力先がまだ存在しない（C1）
operating_rule:
  - 本人が、承認した内容（コマンド、GPU 種別、VRAM、想定時間、dry-run の結果）と、
    実際の実行コマンドの一致を確認してから実行する（必須の運用）
  - --approval-ref は承認の「記録用」で、それだけで実行が許可されたとはみなさない（承認時の明確化 6）
  - GPU の実行は本人がターミナルで行い、Claude Code は実行コマンドの提示のみを行う
```

- CPU のみの検証（静的検証、モックのモデルを使うテスト）は、`--approval-ref` を要求しない（`run_kind: cpu_test`）。
- 承認の種類は 3 つに分かれる。(1) 設計の承認（3.1）、(2) 実装の承認（3.5 の計画の承認）、(3) GPU の実行の承認（`run_id` ごと、dry-run と production を別々に）。さらに (4) 結果の解釈と `rebuttal_draft.md` への反映の承認がある。(1)〜(3) は互いの代わりにならず、(4) は結果の確認後に行う。

## C5: 既存資産の保護

```yaml shared-schema
contract: C5_protection_check
provider: U0
consumers: [U1, U2]
manifest.protection:
  method: <ハッシュの方法。例: 一覧（パス、サイズ、更新時刻）のダイジェスト、小さいファイルは内容の SHA-256>
  protected_roots:                      # 3.1 で一覧を固定する
    - <例: */results/raw、*/results/derived、demo/cache、results/rebuttal の既存の run>
  before_digest: <実行前のダイジェスト>
  after_digest: <実行後のダイジェスト（この run が作る出力先を除く）>
  unchanged: true | false
rules:
  - unchanged が false なら、execution_status を failed にし、error に protected_path_modified を記録する。科学的判定は付けない
  - この run が新しく作る出力先は、保護の対象から除く
  - 未コミットの差分と作業ツリーは、この run が変更しない（stash、reset、checkout、上書きをしない）
```

## C6: G2・G3 の結果ファイル

```yaml shared-schema
contract: C6_results
providers: [U1, U2]
files:
  - results_table.csv          # 条件ごとの結果（1 行 = 1 条件 × 1 評価）
  - summary.json
  - manifest.json              # C2
results_table.csv:
  columns:
    - experiment_id            # g2 | g3
    - run_id
    - model                    # models.yaml の識別名
    - condition                # 例: patch_clinical_to_neutral、sham、random、pre_V、pre_A
    - control_group            # 対照群の名前。対照そのものの行は true を示す列 is_control も使う
    - is_control               # true | false
    - data_split               # discovery | confirmation | not_applicable（G2 は not_applicable）
    - effect_size              # 効果量（定義は spec_ref の仕様書）
    - effect_unit              # 効果量の単位
    - ci_lower                 # 95% 信頼区間の下限
    - ci_upper
    - ci_level                 # 0.95
    - n                        # サンプル数（pair の数）
    - comparison_family        # 複数比較の family の名前（FR5.8）
    - correction_method        # 補正の方法の名前
    - criterion_id             # 事前固定した成功基準の ID
    - criterion_threshold      # 基準の値（仕様の数値）
    - criterion_pass           # true | false | null（評価不能）
  rules:
    - 欠測は空欄にし、NaN と無限大を書かない
    - 否定的結果の行（criterion_pass が false）を削除しない
    - G3 の探索結果（data_split=discovery）と独立評価（data_split=confirmation）を同じ表の別の行として区別する（NFR2）
summary.json:
  fields:
    - summary_schema_version: 1
    - experiment_id
    - run_id
    - scientific_verdict: established | not_established | inconclusive | not_applicable   # 承認時の明確化 4
    - verdict_basis: [{criterion_id: <ID>, pass: <true|false|null>, detail: <文字列>}]
    - negative_result: true | false
    - interpretation_constraints: [<文字列>]    # 解釈上の制約（例: G2 が不成立のとき G3 の NO_GO を効果不存在の証拠にしない）
    - gate_decision: <既存の V3 Gate の判定の文字列 または null>   # G3 のみ。成立の判定とは別。G3 で書くときは gate_decision_kind: descriptive_legacy を必須とし、「記述的な旧 Gate 判定」として扱う（2026-11-14）
    - gate_decision_kind: descriptive_legacy   # 追加（2026-11-14）。gate_decision を書くときのみ。scientific_verdict の値として使わない
    - legacy_gate: {kind: descriptive_legacy, decision: <既存関数の出力の文字列>, cells: [{position, axis, criteria: {slope, specificity, necessity, topic_tvd: {value, ci_lower, ci_upper, threshold}}, decision}], correction: none, note: <文字列>}   # 追加（2026-11-14）。G3 のみ。任意。旧 Gate の方式と閾値は過去との比較用。科学的結論にも実行許可にも使わない
    - positive_control_status: {self_to_self: {V: <detected|reverse_direction_observed|not_detected|not_evaluable>, A: <同>}, reader_to_reader: {V: <同>, A: <同>}, observed_direction: <文字列>, sign_convention: <文字列>, note: <文字列>}   # 追加（2026-11-14）。G5 のみ。任意。記述的な感度診断で、成功基準・確認的な効果判定ではない
    - specificity_contrast: {estimate: <数値>, ci_lower: <数値>, ci_upper: <数値>, p_exploratory: <p_exploratory または null>}   # 追加（2026-11-14）。G3 のみ。任意。探索的。置き場所は 3.5 の計画で確定してよい（results_table.csv の行でも可）
    - recovery_rate: {estimate: <数値>, ci_lower: <数値>, ci_upper: <数値>}   # G2 のみ
    - sham_check: {passed: <true|false|null>, detail: <文字列>}              # G2 のみ
    - spec_ref: {path: <パス>, sha256: <SHA-256>}
    - exploratory_vs_independent: {exploratory_n: <整数>, independent_n: <整数>}   # G3 のみ
    - verdict_reasons: [<文字列>]    # 追加（2026-11-14、U1）。method_unvalidated、quality_gate_failed:<ID>、evaluability_gate_failed:<ID>。任意（未知の項目を読み手は無視する）
    - gates: {execution_quality: <map>, evaluability: <map>, statistical_criteria: <文字列>}   # 追加（2026-11-14、U1）。層別のゲートの状態。statistical_criteria は not_adopted
    - p_exploratory: {p_type: exploratory, method: <文字列>, value: <数値>, B_perm: <整数>, seed: <整数>, notes: <文字列>}   # 追加（2026-11-14、U1）。確認的な有意性を表さない
  rules:
    - scientific_verdict は execution_status（manifest）とは別の項目。execution_status が failed の run は not_applicable
    - U1（G2）の出力では、scientific_verdict を inconclusive（または not_applicable）に限り、negative_result は false、verdict_basis[].pass は null とする（値域の限定は U1 の仕様側。上の enum は変更せず、established、not_established は予約。2026-11-14）
    - p_exploratory は探索的な参考値で、確認的な有意性、第一種の誤りの制御、仮定の成立を表さない（U0 の NFR2.8）
    - U2（G3）と U4（G5）の出力にも、U1 と同じ値域の限定を適用する（2026-11-14、第 3 段階）: scientific_verdict は inconclusive（または not_applicable）、negative_result は false、verdict_basis[].pass は null。契約本体の enum は変更しない（established、not_established は予約）
    - scientific_verdict の値として GO / NO_GO を格納しない。旧 Gate の GO / NO_GO は legacy_gate と gate_decision（gate_decision_kind: descriptive_legacy）にのみ置く。results_table.csv の旧 Gate の行は criterion_pass を null にし、閾値の比較の真偽は legacy_gate にだけ置く。comparison_family は display_only、correction_method は none（旧 Gate）または holm_display
    - schema version: 追加の項目はすべて任意で、summary_schema_version は 1 のまま（項目の追加のみ。既存項目の削除・改名・意味の変更なし。読み手は未知の項目を無視する。G2・G3・G5 の run と、これらの項目を読む既存の実装はまだ存在しない）
    - G2 の成立の判定と、既存の V3 Gate の GO 判定は、別の項目として記録する（FR1.5）
```

## C7: `g2_verdict.json`（G2 から G3 への受け渡し）

```yaml shared-schema
contract: C7_g2_verdict
provider: U1
consumer: U2
file: g2_verdict.json                 # G2 の run の出力先に保存
fields:
  verdict_schema_version: 1
  experiment_id: g2
  verdict: established | not_established | inconclusive     # 承認時の明確化 5
  basis:                              # 根拠
    detection: {effect_size: <数値>, ci_lower: <数値>, ci_upper: <数値>, expected_direction_ok: <true|false>}
    recovery: {recovery_rate: <数値>, ci_lower: <数値>, ci_upper: <数値>, criterion_pass: <true|false|null>}
    sham: {passed: <true|false|null>}
  source_run_id: <G2 の run_id>
  source_manifest_sha256: <SHA-256>
  source_results: {results_table.csv: <SHA-256>, summary.json: <SHA-256>}
  spec_ref: {path: <パス>, sha256: <SHA-256>}
  interpretation_constraints: [<文字列>]
  created_at: <日時>
  verdict_reasons: [<文字列>]           # 追加（2026-11-14）。method_unvalidated（常に）、quality_gate_failed:<ID>、evaluability_gate_failed:<ID>。任意
  gates: {execution_quality: <map>, evaluability: <map>, statistical_criteria: <文字列>}   # 追加（2026-11-14）。statistical_criteria は not_adopted。任意
  p_exploratory: {p_type: exploratory, method: <文字列>, value: <数値>, B_perm: <整数>, seed: <整数>, notes: <文字列>}   # 追加（2026-11-14）。確認的な有意性を表さない。任意
u1_value_restriction: >                 # 2026-11-14。U1 の仕様側の制限。上の enum は変更しない
  U1 が書く g2_verdict.json は verdict を inconclusive に限る（established、not_established は予約）。
  basis.detection.effect_size は Δβ = β(P1) − β(S1)、basis.recovery.recovery_rate は β(P1) で criterion_pass は null、
  basis.sham.passed は S2 の恒等性。execution_status が failed の run は g2_verdict.json を作らない
g3_production_validation:               # G3 の production の実行が検証すること
  - g2_verdict.json が存在し、形式が正しい（verdict_schema_version、verdict の値）
  - source_run_id の出力先が存在し、source_manifest_sha256 と source_results のハッシュが現在のファイルと一致する
  - 参照先の G2 の manifest が execution_status=success で、run_kind=production である
  - spec_ref の sha256 が、G3 の仕様が参照する G2 の仕様と整合している
  - g2_verdict.json の SHA-256 を、G3 の manifest の g2_verdict_sha256 と upstream_runs に記録する
progression_rule:                       # 承認時の明確化 5
  established: >
    検証が通れば、G3 の production の実行に進める。ただしこのファイルは G3 の実行を自動承認するものではなく、
    run_id ごとの本人の承認（C4）が別に必要
  not_established_or_inconclusive: >
    G3 の production は原則として停止する。解釈上の制約を明記した上で、本人の追加承認
    （追加の承認の参照）を得なければ進めない。追加承認なしには進めない
  additional_approval_reference: >      # 2026-11-14（第 3 段階）。意味の変更ではなく、置き場所の明記
    「追加の承認の参照」は、G3 の manifest の g2_additional_approval（C2）に記録する。参照を G3 の run_id、
    参照元 G2 の run、g2_verdict_sha256 と照合し、照合できない、または個別承認の有効性を検証できない場合は
    GPU の実行を拒否する。参照の存在だけで承認済みとはみなさない。追加承認は run_id ごとの個別承認で、自動承認はしない
  u1_consequence: >                     # 2026-11-14
    U1 の G2 は常に inconclusive のため、G3 の production は常に、解釈上の制約を明記した本人の追加承認を要する。
    矛盾ではなく、この規則の帰結。inconclusive は g3_production_validation の有効な値で、検証に通る
  cpu_work: G3 の実装と CPU の検証は、このファイルを要求しない
```

## C8: G4（自由生成）の入出力の契約（仕様のみ）

実装は行いません（実装と GPU の実行は後続の個別承認）。U0 の実装の完了を、仕様設計の前提としません。

```yaml shared-schema
contract: C8_g4_io_spec
provider: U3 (spec)
status: specification_only
inputs:
  - stimulus_table: {pair_id, text, task}              # 既存の刺激 CSV と同じ列
  - model: {id_from_models_yaml, revision}
  - generation_config: {decoding: greedy, max_new_tokens: <値>, prompt_template_id: <ID>}   # 値は 3.1 で固定
  - extraction_spec: {rule_id, retry_policy, evaluation_method}   # 生成の前に固定し、SHA-256 を記録（FR3.3）
  - reference_scores: {run_id, results_ref}                       # 固定候補・teacher forcing の比較対象
outputs:
  - generations.csv: {pair_id, task, raw_text, parse_status, parsed_V, parsed_A, failure_reason}
  - parse_summary.json: {n_total, n_parsed, failure_rate, evaluated_on_parsed, sensitivity_exclude, sensitivity_worst_case}   # FR3.1、FR3.2
  - comparison_table.csv: C6 と同じ列の形式（条件: free_generation と fixed_candidate）
  - manifest.json: C2（extraction_spec_sha256 を追加の項目として記録）
rules:
  - 全生成件数を分母にし、パース失敗を除外しない
  - 抽出規則と評価方法は生成の前に固定し、結果を見てから変更しない
```

## C9: G5（E4 の再設計）の入出力の契約（仕様のみ）

実装は行いません。U0 の実装の完了を、仕様設計の前提としません。

```yaml shared-schema
contract: C9_g5_io_spec
provider: U4 (spec)
status: specification_only
inputs:
  - split: V1 の既存の discovery 96 / confirmation 96 の pair_id 集合と SHA-256（変換の学習は discovery、評価は confirmation。2026-11-14 の変更。C3 の新規 split.json ではない）
  - hidden_state_cache: {path: v1/results/cache/<model>/..., sha256}   # 既存のキャッシュ。読むだけ
  - site: {layer: 1, position: prompt_end}                           # U4 の 3.1 で固定（既存 E4 の Primary 層）
  - conditions: [R_raw, O_offset, P_procrustes, OP_offset_procrustes]   # 整列・補正の有無を区別（FR4.3）。2026-11-14 の変更で 4 条件を明示
  - positive_controls: [self_to_self_primary, reader_to_reader_auxiliary]   # 同じタスク内の絶対状態置換
  - shams: [random_donor, identity]
outputs:
  - transforms.json: {condition, fit_data: discovery_neutral_only, fit_pair_ids_sha256, transform_sha256, fit_diagnostics}   # Confirmation で再推定しないことの記録（FR4.2）。fit_diagnostics に Q と Q_c の主角度、s、s_c、安定性検証の結果
  - results_table.csv: C6 と同じ列の形式
  - summary.json: C6 と同じ形式（scientific_verdict を含む）。G5 の scientific_verdict は inconclusive または not_applicable に限る（2026-11-14、第 3 段階）。positive_control_status（記述的な感度診断。detected、reverse_direction_observed、not_detected、not_evaluable）と、sensitivity_limited の記録を含む（C6）。確認的な値（established、not_established）は出力しない
  - manifest.json: C2
rules:
  - 絶対状態の置換と陽性対照を必須の条件にする
  - 整列・補正の有無を別の条件として区別する
  - 既存のキャッシュは読み取り専用
```

## 失敗時の振る舞い

| 状況 | 振る舞い | 記録 |
|---|---|---|
| 出力先がすでに存在する（`run_id` の重複、同時実行） | 実行を拒否し、既存のものを変更しない | なし（既存の出力先に書かない）。標準エラーに理由 |
| GPU を使う実行で `--approval-ref` がない | モデルを読む前に拒否する | なし |
| GPU の処理が srun の外で実行されている | 拒否する | なし |
| 入力ファイルが見つからない、`split.json` が不正（共通部分がある） | run を失敗にする | `execution_status: failed`、error に理由 |
| 保護された範囲に変更が見つかる | run を失敗にする | `error: protected_path_modified` |
| `g2_verdict.json` が検証に通らない | G3 の production を停止する | なし（G3 の出力先を作る前に停止） |
| G2 が `not_established` または `inconclusive`、追加承認なし | G3 の production を停止する | なし |
| 実行中の例外 | run を失敗にする | `execution_status: failed`、error に例外 |

## 契約の所有と変更の規則

- C1〜C5 は U0 が所有する。C6 の G2 の部分と C7 は U1、G3 の部分は U2。C8 は U3、C9 は U4。
- 項目の追加は、同じ `manifest_schema_version` の範囲で行える。既存項目の意味の変更や削除は、バージョンを上げ、`docs/decision_log.md` に記録し、再承認を受ける。
- 追加の項目を足しても、読む側は未知の項目を無視するため、既存の run の manifest には影響しない。
- 要件との対応: FR1.5、FR2.1、FR2.6、FR3.1〜FR3.3、FR4.2、FR4.3、FR5.1〜FR5.5、FR5.7、NFR1〜NFR5（`requirements`）。

## 3.1 または 3.5 の前に解決すべき事項（Contract Design の承認の条件 4）

次の 6 項目は、3.1 または 3.5 の前に解決する。**未決事項が残ったまま、GPU の実行を承認しない。** 解決の期限と責任範囲は、2.9 Delivery Planning の計画に記録する。

1. 保護対象ファイルの範囲（C5）。
2. ダイジェストの算出方法（C5）。
3. `code_files` に含める依存コードの範囲（C2）。
4. G2〜G5 の成功基準と数値閾値（C6、C7）。
5. 異常終了時の manifest の記録（C2。実行の途中と異常終了の記録の方法）。
6. 契約の検証テスト（C1〜C7 の検証規則を確認する CPU のテスト）。

承認の条件 3: `--approval-ref` は承認の記録であり、承認そのものではない。GPU の実行時は、srun の中であることを検証し、条件を満たさない場合は実行を拒否する設計とする。GPU の dry-run と本番の承認は、`run_id` ごとに分離する（C4）。

## 契約の変更の記録

| 日付 | 契約 | 変更 | 理由 | 互換性 |
|---|---|---|---|---|
| 2026-11-14 | C2 | `manifest.start.json`（開始記録）を追加。開始時に 1 度だけ作り、終了時の `manifest.json` とは別のファイルにする。`manifest.start.json` のみがある run は「未完了」で、成功結果として使わない | 強制終了や SLURM の時間切れでは `failed` の manifest が残らないため（U0 の Q4、Q5。承認時の条件 5） | 項目の追加のみ。v1 の項目の意味と `status` の値は変えない。`manifest_schema_version` は 2 のまま。C2 の本文中の「開始時の manifest」の記述は、この変更が優先する |
| 2026-11-14 | C9 | 入力の split を「C3 の新規 split.json」から「V1 の既存の discovery 96 / confirmation 96（pair_id 集合と SHA-256 を記録）」に変更。条件を R、O、P、OP の 4 つに明示し、陽性対照（Self → Self、Reader → Reader）と sham（random donor、恒等置換）を入力に追加。site を層 1・prompt_end に固定。`transforms.json` に `fit_diagnostics`（Q と Q_c の主角度、s、s_c、安定性検証）を追加し、学習データを Discovery の Neutral のみと明記 | 既存 E4 との比較可能性（同じ Confirmation 96 ペア）を優先する決定（U4 の Q4）、整列の学習に Clinical を使わない決定（Q6）、P と OP の違いを中心化だけに帰さない注意（承認時の条件） | C9 は仕様のみで、実装・既存の run はない。旧契約と既存の run、保存結果は変更しない。C1〜C8 には影響しない。U4 の仕様書（`functional-spec.md` §9）と整合を確認済み |
| 2026-11-14 | C6、C7 | C6 の `summary.json` と C7 に、任意の項目 `verdict_reasons`、`gates`、`p_exploratory` を追加。U1（G2）の出力の値域を、仕様側で `scientific_verdict`・`verdict` = `inconclusive`（または `not_applicable`）、`negative_result` = false、`criterion_pass` = null に限定（契約本体の enum は変更しない。established、not_established は予約）。`effect_size` に Δβ、`comparison_family` に display_only、`correction_method` に holm_display。G3 の production は G2 が常に inconclusive のため、常に追加承認を要する旨を `progression_rule` に明記 | 確認的判定を採用しない決定（U0 の NFR2.3、NFR2.7、NFR-O1a。V1〜V9 の検証）と、第 2 段階の再承認（U1 の `rules.md` BR2.1〜BR2.4、BR3.1〜BR3.4、BR3.6、BR5.1） | 項目の追加のみ（任意項目で、読み手は未知の項目を無視する）。既存項目の削除・改名・意味の変更なし。`summary_schema_version`、`verdict_schema_version` は 1 のまま。`criterion_pass` の null は既存の C6・C7 で許容済み。G2 の run と `g2_verdict.json` はまだ存在せず、既存の run と旧 manifest に影響しない。C1〜C5、C8、C9 に影響しない |
| 2026-11-14（第 3 段階） | C2、C6、C7、C9 | **C2**: 任意項目 `g2_additional_approval`（ref、g3_run_id、source_g2_run_id、g2_verdict_sha256、g2_verdict、constraints_acknowledged、recorded_at）を追加。G3 の production で G2 が established 以外のとき必須。run_id・参照元 G2 の run・ハッシュと照合できない、または個別承認の有効性を検証できない場合は GPU の実行を拒否（ref の存在だけで承認済みとしない）。**C6**: U1 に適用済みの値域の限定を U2（G3）・U4（G5）に拡張。任意項目 `gate_decision_kind`、`legacy_gate`（G3）、`positive_control_status`（G5）、`specificity_contrast`（G3）を追加。旧 Gate の GO / NO_GO を `scientific_verdict` の値として格納しない。旧 Gate の行の `criterion_pass` は null。**C7**: `progression_rule` に、追加承認の参照の置き場所（C2）の一文を追記（意味は変更しない）。**C9**: G5 の `scientific_verdict` の限定と `positive_control_status` の注記を追記 | 確認的判定を採用しない決定（U0 の NFR2.3、NFR2.7、NFR-O1a）、G2 が常に inconclusive のため G3 の production に個別の追加承認が常に要ること（U2 の BR7.2）、旧 Gate を記述的な比較用として維持し科学的判定と区別すること（U2 の BR6.1、BR6.6）、陽性対照を記述的な感度診断とすること（U4 の BR3.4）。第 3 段階の再承認（U2・U4 の `rules.md`） | 項目の追加と値域の限定のみ（すべて任意項目。既存項目の削除・改名・意味の変更なし）。`manifest_schema_version` は 2、`summary_schema_version` と `verdict_schema_version` は 1 のまま。`criterion_pass` の null は既存の C6・C7 で許容済み。G3・G5 の run と、これらの項目を読む既存の実装はまだ存在せず、既存の run と旧 manifest に影響しない。C2 は U0 の契約 |

## 未決事項

| Contract | Question | Blocks |
|---|---|---|
| C2 | `code_files` に登録するファイルの範囲（実験が使うモジュールの一覧）をどう決めるか | U0 の実装（3.1 で決める） |
| C5 | 保護する範囲の一覧と、ダイジェストの方法（`v1/results/cache` は大きく、内容ハッシュは重い可能性） | U0 の実装（3.1 で決める） |
| C2 | 既存の `status`（completed/failed）と新しい `execution_status`（success/failed）の二重の記録を、今後も維持するか | U0 の実装 |
| C6 | 効果量と信頼区間の定義、複数比較の family と補正の方法、成功基準の数値。**2026-11-14: U1・U2・U4 は確認的 family と成功基準の数値を置かない（Holm は表示用）。探索的 p 値の設計は U2-O4、U4-O2** | U1、U2 の 3.1 |
| C7 | G2 の `inconclusive` の具体的な条件（信頼区間が広い場合など）。**2026-11-14: U1 は常に inconclusive（理由 method_unvalidated）。L1・L2 の不合格の理由は verdict_reasons に記録。G-N2 の基準は U1-O1（未決）** | U1 の 3.5 の前 |
| C1 | 既存の `ReanalysisRun` の原子的な確保への変更を、既存コードの変更として承認を求める必要があるか（新しいクラスを作る場合は不要） | U0 の実装 |
| C8、C9 | 仕様の詳細（値、規則、評価方法） | U3、U4 の 3.1 |
