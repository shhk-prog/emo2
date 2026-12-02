# Code Generation Plan: U0 共通基盤（u0-common-foundation）

## Summary

- Builds: G2〜G5 が共通で使う run 管理・manifest・保護・分割・GPU 承認ゲートと、確認的な値を出さない統計の共通モジュール（新規コードのみ）
- Touches: `scripts/rebuttal/u0_*.py`（6 モジュール）、`configs/rebuttal_u0.yaml`、`tests/test_u0_*.py`（6 ファイル）。既存コード・結果・未コミット変更は変更しない
- Tests: CPU・モックのみ。6 ファイルで約 45 件（モジュールごとに 5〜8 件）と既存テストの回帰確認。行カバレッジ 80% 以上は `pytest-cov` の別承認まで未測定（合格としない）

**これは計画書で、実装は含みません。Plan Approval（本人の承認）の前にコードは書きません。** GPU 実行、Git コミット、サブエージェント、依存の追加は含みません。

## Sources

- 3.1: U0 の `functional-spec.md`、`rules.md`（BR1.1〜BR6.5）、`entities.md`、`traceability.json`。
- 3.2: U0 の `security-requirements.md`（NFR1〜NFR6。2026-11-14 の再承認後）、`tech-stack-decisions.md`。
- 契約: `contract-summary.md`（C1〜C5。C2 の `g2_additional_approval`、`manifest.start.json`、C6・C7 の値域の限定を含む）。
- `unit-of-work.md`（U0 の責務と境界）、`requirements.md`、Construction Verification Command（`aidlc-state.md`）。
- 既存コードの読み取り: `scripts/rebuttal/g1_common.py`（`collect_code_hashes`、`git_path_states`、`collect_g1b_environment` の仕様）、`src/affective_empathy_eval/likelihood.py`（`raw_recorder`）、`pyproject.toml`（pytest 設定）、`tests/test_rebuttal_g1.py`、`tests/test_rebuttal_g1b_prep.py`。
- 統計の定義: U1 の `rules.md`（BR2.1 の Δβ、BR2.4 の探索的 p 値）、`open-items-analysis/v1-v9-results-and-reapproval.md`、`stage3-u2-u4-diff-proposal.md`。

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "feature",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra`, `classic` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Meet an 80% line-coverage floor.",
      "Run the selected tests in CI before merge."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:5abe4623326503897de1f88a07216f4db4a4dcda4a57598cf3b9cf656620a191",
  "contract_sha256": "sha256:f3feae0909914fc677bbf78f7e29176db155e1dba2bfbdb4f60e387397b4f620"
}
```

方法論は test-after（各層を実装してから、その層のテストを書いて実行する）。API / endpoint と Frontend は U0 に該当しない（下記 Step 9、11）。

## 1. 実装の対象と範囲

U0 は**ライブラリ**で、実験の実行エントリは持ちません（U1・U2 が使う）。GPU もモデルも読みません。すべて新規ファイルで、**既存のファイルは 1 つも変更しません**。

| 新規ファイル | 役割 | 主な BR・NFR |
|---|---|---|
| `configs/rebuttal_u0.yaml` | run_id パターン、保護対象の範囲、小ファイルの拡張子、ブートストラップ（B、seed、水準）、B_perm の下限（10⁵）、許可する scientific_verdict の値、再現性に関する記録の項目。コードにハードコードしない | BR1.3、BR5.1、NFR2.2、NFR2.7 |
| `scripts/rebuttal/u0_records.py` | データモデル: StartRecord、Manifest v2（v1 の読み込み互換）、CodeState、CodeFile、Environment、ApprovalRecord、SplitRecord、ProtectionDigest / ProtectionCheck の構造と検証。`status` と `execution_status` の対応、`scientific_verdict` の許容値、C2 の `g2_additional_approval` の構造 | BR2.1〜2.6、BR6.5、NFR1.1 |
| `scripts/rebuttal/u0_runs.py` | run_id の検証、出力先の原子的な確保、一時ファイル → 原子的 rename の書き込み（上書きしない）、出力先の外・入力ファイルへの書き込みの拒否、`manifest.start.json` と `manifest.json` の作成、run の状態の判定（拒否・開始済み・完了・失敗・未完了）、`run.log`。**既存の `ReanalysisRun` は呼ばず、独立クラスで実装** | BR1.1〜1.5、BR2.1〜2.6、NFR5.1、5.4、5.5 |
| `scripts/rebuttal/u0_protection.py` | 保護の 2 段階ダイジェスト（一覧と内容ハッシュ）、実行前後の比較（メタデータのみの変化と内容の不一致を区別）、シンボリックリンクの方針、`sha256_file` | BR5.1〜5.3、NFR3.1〜3.5 |
| `scripts/rebuttal/u0_split.py` | `pair_id` 単位の Discovery / Confirmation 分割（seed、比率）、互いに素・和集合の検証、`split.json`、Confirmation を選択・推定・調整・学習に使う入力の拒否関数 | BR3.1〜3.3 |
| `scripts/rebuttal/u0_gates.py` | GPU 実行の事前検査（`--approval-ref`、SLURM、`run_kind`）、承認の記録の構造、dry-run と本番の環境一致の検査（NFR1.5）、`g2_additional_approval` の照合（G3 の run_id、参照元 G2 の run、`g2_verdict_sha256`、`g2_verdict`）、`g2_verdict.json` の検証（C7）、否定的結果の保存の記録、`not_applicable` の規則 | BR4.1〜4.4、BR6.4、BR6.5、NFR1.5、NFR5.2、5.3 |
| `scripts/rebuttal/u0_stats.py` | 統計の共通モジュール: β、Δβ、中心化 β、平均の回復率 s̄/n̄、ペア単位ブートストラップ区間（添字を共有）、探索的な参考 p 値（ラベル並べ替えの基本関数）、Holm の表示、確認的な値を出力しない検証 | NFR2.1〜2.9、BR6.3 |
| `tests/test_u0_{records,runs,protection,split,gates,stats}.py` | CPU・モックのテスト（`unit-test-instructions.md`） | NFR4.4 |

**境界**: 探索的 p 値は「基本関数」までを U0 が提供します。**並べ替えの具体的な設計（ラベルの単位、直交方向の扱い、B_perm、seed）は U2-O4・U4-O2 が未決のため、U0 では確定しません**（U1 の BR2.4 の定義の範囲だけを実装し、U2・U4 向けは引数として設計を受け取る汎用の形にする）。U0 は実験の判定、閾値、GO / NO_GO、established を持ちません。

## 2. 既存コード・未コミット変更との衝突回避

- **変更しない既存ファイル**: `src/affective_empathy_eval/likelihood.py`（`raw_recorder` を含む未コミットの変更）、`reanalysis.py`、`scoring_variants.py`、`scripts/rebuttal/g1_common.py` ほか既存のスクリプト、`v3/primary/run_rq1_state_induction.py`、`behavioral/primary/run_behavioral_aipsy.py`、`docs/decision_log.md`（未コミットの変更あり）、`configs/` の既存ファイル。いずれも読み取りのみ。
- **再利用（呼び出すだけ）**: `g1_common` の `collect_code_hashes`、`code_bundle_sha256`、`git_path_states`、`collect_g1b_environment`。未追跡のファイルのため、使ったファイルのハッシュを manifest に記録する（BR2.3）。**`g1_common` が将来変更されても U0 のテストが壊れないよう、呼び出しはモジュール内の薄いラッパーに閉じる。**
- **名前の衝突**: 新規ファイル名は `u0_` で始め、既存に同名がないことを Step 1 で確認する。`tests/` も `test_u0_` で始める。
- **作業ツリー**: Git の `stash`、`reset`、`checkout`、`clean`、コミットを行わない（BR5.3）。新規ファイル以外の差分が生じないことを、実装前後の `git status --short`（読み取り）で確認し、`code-summary.md` に記録する。
- **`docs/decision_log.md`**: 未コミットの変更があるため、**この計画では編集しない**。BR6.1 に関わる記録は、記録する文面の案を `code-summary.md` に置き、反映は別途承認を求める。
- **pyc・キャッシュ**: `__pycache__` は既存のものを触らない。新規ファイルの pyc は生成されうる（既存と同じ扱い）。
- **import**: 新規モジュールは `sys.path` に `scripts/rebuttal` を入れる既存の流儀（`tests/test_rebuttal_g1.py` と同じ）に合わせる。`scripts/` にパッケージ初期化ファイルは作らない。

## 3. 未決事項の区分

「根拠のない数値は確定しない」。いずれも、この計画で数値を決めていない。

### 3.1 計画作成の阻害要因

**なし**（この計画は書ける）。ただし、次の 2 点は**この計画の中で提案し、Plan Approval で本人の確認を受ける**（3.1 が「3.5 の計画の承認の前に確定」とした未決のため）。

| # | 内容 | この計画での提案 |
|---|---|---|
| P-1 | シンボリックリンクの「安全に検証できる」条件（BR5.2。U0 の spec の Assumptions） | リンクは**追跡しない**。リンクの存在とリンク文字列（`readlink`）を一覧のダイジェストに含める。リンク先が**同じ保護対象のルートの内側に解決される場合だけ許す**。ルートの外、存在しない（dangling）、循環、解決できない場合は**実行を拒否**する |
| P-2 | NFR-O6（決定性設定の適用可否の具体。NFR1.2） | U0 は設定を**変更せず記録だけ**を行う。記録する項目: `torch.are_deterministic_algorithms_enabled()`、`torch.backends.cudnn.deterministic`、`torch.backends.cudnn.benchmark`、`CUBLAS_WORKSPACE_CONFIG`、`PYTHONHASHSEED`。適用しない項目には理由（「U0 は計算を行わない。適用の可否は U1・U2 の dry-run で実測する」）を記録する。torch がない環境では、その旨と理由を記録する |

### 3.2 実装承認前の阻害要因（Plan Approval の後、コードを書く前に必要）

| ID | 内容 | 扱い |
|---|---|---|
| NFR-O3 | `pytest-cov` の導入（NFR4.2。行カバレッジ 80% 以上の測定） | **別承認**。未承認の間は依存を追加しない。カバレッジが測定できない状態を**合格としない**。`.venv` にカバレッジ測定のパッケージがないことを確認済み。承認の選択肢: (a) `pytest-cov` を dev 依存に追加、(b) 標準ライブラリで測る方法の検討（方法と精度の承認が要る）。それまで「未測定（未達として承認を求める）」と記録する |
| 参照実装 | NFR2.4 の「Holm と statsmodels の一致」の検証に `statsmodels` が `.venv` で import できるか | Step 2 で確認する（読み取り）。**import できない場合、依存は追加せず**、テスト内に独立した参照実装（Holm の step-down の定義）を置いて検証し、NFR2.4 の文言との差を `code-summary.md` で報告する。`importorskip` による skip を合格とは扱わない |

### 3.3 GPU dry-run・本番承認前の阻害要因（U0 の実装・CPU 検証には無関係）

| ID | 内容 | 解決の時期 |
|---|---|---|
| NFR-O2 | 再計算の許容誤差の実測値（NFR1.3） | GPU dry-run の後、本番の前（U1 の H3、U1 の S2 の許容誤差と連動） |
| NFR-O4 | モデルとデータのライセンス確認 | 本番の承認の前 |
| NFR-O5 | 期限（2026-11-18）の正式な時刻とタイムゾーン | 未確認。計画・順序には影響するが、承認ゲートの省略の理由にしない |
| U1 | H2（最終確認）、H3（S2 の許容誤差）、U1-O1（G-N2 の基準） | U1 の計画の前（H2、U1-O1）、GPU dry-run の前後（H3） |
| U2 | O1（分割 seed）、O2（RQ2 の 15 件）、O3（選択手続き、対照 seed）、U2-O4（並べ替え p 値の設計） | U2 の計画・dry-run の前（O1、O3 は結果を見る前） |
| NFR-O1b | 将来の確認的検定の開発・検証 | 別承認。**確認的な判定は復活させない** |

## 4. 実装ステップ（test-after。各層を実装してから、その層のテストを書いて実行する）

各ステップの先頭の `[ ]` は、実装中に完了したら `[x]` にする。コードは Plan Approval の後に書く。

- [x] **Step 1: 構成と設定の骨組み**（BR1.3、BR5.1、NFR2.2、NFR2.7）
  - 新規ファイル名の衝突確認（`scripts/rebuttal/u0_*`、`tests/test_u0_*`、`configs/rebuttal_u0.yaml` が存在しないこと）。
  - `configs/rebuttal_u0.yaml` を作る: run_id パターン `^[a-z0-9][a-z0-9_-]{2,63}$`、保護対象と除外の一覧（3.1 の Q1）、小ファイルの拡張子（json、csv、yaml、yml、md、txt）、ブートストラップ（unit: pair_id、B: 1000、seed: 42、level: 0.95）、B_perm の下限 100000、許可する `scientific_verdict`（inconclusive、not_applicable）と予約語（established、not_established、GO、NO_GO）、決定性の記録項目。**根拠のない閾値は書かない。**
  - 6 つのモジュールの空の骨組み（モジュール docstring と公開関数の一覧）。
- [x] **Step 2: テストランナーの確認と、単一ユニットのコマンドの記録**（Testing Contract の runner_step）
  - 既存の pytest 設定（`pyproject.toml`: `addopts = "-m 'not slow'"`、`pythonpath = ["src", "."]`、`testpaths = ["tests"]`）で、`tests/test_u0_*.py` を指定して実行できることを確認し、コマンドを `unit-test-instructions.md` と一致させる。
  - 既存テストの基線（341 passed、3 deselected）を、実装前に 1 回実行して記録する（回帰比較の基準）。`statsmodels` の import 可否を確認する（3.2 の参照実装）。`pytest-cov` を追加しない。
- [x] **Step 3: データモデルの実装**（`u0_records.py`。BR2.1〜2.6、BR3.2、BR6.5、NFR1.1、NFR2.7）
  - 各レコードの必須項目の検証。`manifest_schema_version` がないものは 1 とみなす。未知の項目を無視する読み手。`status` と `execution_status` の対応（completed ↔ success、failed ↔ failed。`status` の値は拡張しない）。`execution_status=failed` なら `scientific_verdict=not_applicable`。`scientific_verdict` は inconclusive または not_applicable のみ許し、予約語を拒否する。`g2_additional_approval` の構造（ref、g3_run_id、source_g2_run_id、g2_verdict_sha256、g2_verdict、constraints_acknowledged、recorded_at）。`git_status` が untracked のファイルは `sha256` が必須。
- [x] **Step 4: データモデルのテストを書いて実行**（`tests/test_u0_records.py`。T2、T3）
  - v2 の必須項目の欠落、v1 の読み込み、未知の項目の無視、`status` と `execution_status` の不一致の拒否、`not_applicable` の規則、予約語の拒否、untracked の sha256 必須、`g2_additional_approval` の構造。
- [x] **Step 5: 保存・データアクセスの実装**（`u0_runs.py`、`u0_protection.py`。BR1.1〜1.5、BR2.1、2.2、2.6、BR5.1〜5.3、NFR3.1〜3.5、NFR5.1、5.4、5.5）
  - `u0_runs.py`: run_id のパターン検証、`os.mkdir` による原子的な確保（すでに存在すれば拒否し、既存を変更しない）、一時ファイル → 検証 → 原子的な rename（既存のファイルは上書きしない。部分的な JSON を残さない）、出力先の外・既存ファイル・宣言した入力への書き込みの拒否、`manifest.start.json`（必須項目が欠けたら開始を拒否）と `manifest.json` の一度きりの作成、run の状態判定（`manifest.json` がなければ未完了。結果として使わない）、`run.log`（開始、段階、例外、終了）。**`ReanalysisRun` は呼ばない。**
  - `u0_protection.py`: 一覧（相対パス、サイズ、mtime_ns）のダイジェスト、小ファイルと宣言した入力の内容 SHA-256、実行前後の比較（`metadata_only_changes` と `content_mismatches` を別に記録）、この run の出力先と現在の Intent の作業文書の除外、**P-1 のシンボリックリンクの方針**、`sha256_file`。
- [x] **Step 6: 保存・データアクセスのテストを書いて実行**（`tests/test_u0_runs.py`、`tests/test_u0_protection.py`。T1、T1b、T3b、T3c、T5）
  - 重複 run_id の拒否、複数プロセス（`multiprocessing`）の同時確保で 1 つだけ成功、パターン違反の拒否、開始記録のみの run が未完了、部分 JSON が残らない（rename の失敗の模擬）、出力先の外・入力への書き込みの拒否、保護対象の変更の検出（一時ディレクトリで模擬。メタデータのみと内容の不一致の区別）、リンクの方針（保護内に解決される場合のみ許可、外・dangling・循環の拒否）、実行後の差分がないとき `unchanged=true`。
- [x] **Step 7: ビジネスロジックの実装 A**（`u0_split.py`、`u0_gates.py`。BR3.1〜3.3、BR4.1〜4.4、BR6.4、BR6.5、NFR1.5、NFR5.2、NFR5.3）
  - `u0_split.py`: `pair_id` を seed で並べ替えて分割、互いに素と和集合の一致の検証（`split_not_disjoint`）、`split.json`（seed、比率、各一覧のハッシュ、元データのハッシュ、過去の利用履歴の確認への参照）、Confirmation の `pair_id` を選択・推定・調整・学習に渡す入力の拒否関数。emotion 層化は U2 の仕様（BR1.1）で、U0 は層化のキーを引数で受け取る汎用の形にする。
  - `u0_gates.py`: GPU を使う実行（dry-run を含む）の事前検査（`--approval-ref` なし、SLURM のジョブ ID なしは、出力先を作る前・モデルを読む前に拒否）、`cpu_test` は承認の記録を要求しない、承認の記録の構造（ref は記録であり承認そのものではない）、dry-run と本番の重要条件（torch、transformers、CUDA、GPU の型番）の不一致の検出（NFR1.5）、`g2_additional_approval` の照合（G3 の run_id、参照元 G2 の run、`g2_verdict_sha256`、`g2_verdict` が、この run の `upstream_runs` と `g2_verdict.json` と一致。ref が空、承認の記録が読めない・照合できない場合は GPU 実行を拒否）、`g2_verdict.json` の検証（C7: 存在、形式、参照先のハッシュ、G2 の manifest が success かつ production。`inconclusive` は有効）、否定的結果の保存の記録、決定性設定の記録（P-2）。
- [x] **Step 8: ビジネスロジック A のテストを書いて実行**（`tests/test_u0_split.py`、`tests/test_u0_gates.py`。T4、T4b、T6、T7、T9）
  - 共通部分の検出と failed、Confirmation を選択に使う入力の拒否、`--approval-ref` なし・srun の外の拒否（環境変数で模擬。出力先が作られないこと）、`cpu_test` の承認不要、環境不一致の拒否、`g2_additional_approval` の照合（一致、run_id 不一致、ハッシュ不一致、ref 空、記録が読めない）、`g2_verdict.json` の欠落・改ざん・判定別の検証、否定的結果の保存。
- [x] **Step 9: API / endpoint の層**（該当なし）
  - U0 は CLI や API を持たない（ライブラリ）。実行のエントリは U1・U2 が `u0_*` を import して作る。該当しないことを `code-summary.md` に記録する。
- [x] **Step 10: ビジネスロジックの実装 B**（`u0_stats.py`。NFR2.1〜2.9、NFR4.4）
  - β（n_i 自身の符号を使う）、Δβ = Σ(s_i^P1 − s̄_i^S1) n_i / Σ n_i²（donor をペア内で先に平均）、中心化 β = β(s − mean(s), n − mean(n))、平均の回復率 s̄/n̄（n̄ が評価可能なとき）。ペア単位のパーセンタイル ブートストラップ（B、seed は config。1 回の再標本で添字を全条件・全軸で共有）。探索的な参考 p 値: ペアごとに own と K 個の他 donor の K + 1 個のラベルを入れ替える並べ替え（片側 p = (b + 1)/(B_perm + 1)。`p_type: exploratory` と NFR2.8 の 3 つの注記を必ず付ける。B_perm が config の下限未満の報告は拒否。**U2-O4・U4-O2 の設計は受け取る引数として一般化し、確定しない**）。Holm の表示（補正済み p と段階の水準。`holm_display`）。**確認的な成立を表す値（established、not_established、GO、NO_GO）を出力する機能を持たない**。出力の走査関数で予約語を検出して拒否する。既存の統計関数（`compute_bootstrap_ci` など）は呼ばず、変更しない。
- [x] **Step 11: ビジネスロジック B のテストを書いて実行**（`tests/test_u0_stats.py`。NFR2.4）
  - β・Δβ・中心化 β の既知の入力（完全な再現で β = 1、無相関で 0 付近、定数のシフトで中心化 β = 0）、donor の先の平均、小規模な全列挙との一致（並べ替え p）、同じ seed の再現性、ラベル選択の一様性、Holm の検証（statsmodels または独立の参照実装）、添字の共有、`p_type` と注記の必須、B_perm の下限、予約語の拒否。
- [x] **Step 12: Frontend の層**（該当なし）
  - U0 に UI はない。`data-testid` は不要。`code-summary.md` に記録する。
- [x] **Step 13: 回帰確認と環境・ビルドの設定**（BR5.4、FR5.3、NFR4.1、NFR4.2）
  - 既存の `raw_recorder` 回帰（T8）: `tests/test_rebuttal_g1.py`、`tests/test_rebuttal_g1b_prep.py`、`tests/test_likelihood.py` を**変更せずに**実行し、`raw_recorder=None` で既存の挙動が変わらないことを確認する。失敗した場合は実装を停止して報告する（BR5.4）。
  - 承認済みの検証コマンド（`pytest -q`、対象を絞った `ruff check`、`ruff format --check`）で、基線（341 passed、3 deselected）に回帰がないこと、新規ファイルに ruff のエラーがないことを確認する。
  - カバレッジ: `pytest-cov` を追加しない。NFR-O3 が未承認の間は**「未測定」**と記録し、80% 以上を満たしたとは書かない。承認後の測定コマンド案を `unit-test-instructions.md` に置く（実行は承認後）。
- [x] **Step 14: 文書とトレーサビリティ**（NFR4.4、NFR4.5）
  - `code-summary.md`、`source-manifest.json`（作成・変更したパスの一覧）を書く。`aidlc engine sensor-traceability --stage code-generation --output-path <path> --write-upstream` で `traceability.json` を作り、各 BR・NFR の対応先（実装または test ファイル）を埋める。
  - `docs/decision_log.md` は編集しない（2 節）。反映の文面案を `code-summary.md` に置く。作業記録の `docs/<topic>/`（`task.md`、`implementation_plan.md`、`walkthrough.md`）の作成は、AGENTS.md の規約に従うが、置く場所（`docs/rebuttal_u0_common_foundation/` の案）を Plan Approval で確認する。

## 5. 要件・規則と実装・テストの対応

| BR・NFR | 実装 | テスト |
|---|---|---|
| BR1.1〜1.5 | `u0_runs.py` | `test_u0_runs.py`（T1、T1b、書き込みの拒否） |
| BR2.1〜2.6、BR6.5 | `u0_records.py`、`u0_runs.py` | `test_u0_records.py`（T2、T3）、`test_u0_runs.py`（T3b、T3c） |
| BR3.1〜3.3 | `u0_split.py` | `test_u0_split.py`（T4、T4b） |
| BR4.1〜4.4 | `u0_gates.py` | `test_u0_gates.py`（T6） |
| BR5.1〜5.3 | `u0_protection.py` | `test_u0_protection.py`（T5） |
| BR5.4 | 既存コードの変更なし | 既存テストの回帰（T8、Step 13） |
| BR6.1、BR6.4 | `u0_gates.py`（記録）。`decision_log.md` は編集しない | `test_u0_gates.py`（T9） |
| BR6.2、BR6.3 | `u0_gates.py`、`u0_stats.py`（共通方針の枠。U1〜U4 が固定） | `test_u0_gates.py`、`test_u0_stats.py` |
| NFR1.1〜1.6 | `u0_records.py`、`u0_runs.py`、`u0_gates.py` | 同上 |
| NFR2.1〜2.9 | `u0_stats.py`、`u0_records.py` | `test_u0_stats.py`、`test_u0_records.py` |
| NFR3.1〜3.5 | `u0_protection.py`、`u0_runs.py` | `test_u0_protection.py`、`test_u0_runs.py` |
| NFR4.1〜4.6 | テスト全体、`unit-test-instructions.md` | Step 13 |
| NFR5.1〜5.5 | `u0_runs.py`、`u0_gates.py` | `test_u0_runs.py`、`test_u0_gates.py` |
| NFR6.1、6.2 | 外部 API を呼ばない（コードの import の確認） | `test_u0_gates.py`（ネットワークを使わないことの確認）、ライセンスは本番の承認の項目 |

## 6. 受け入れ基準

1. 新規テスト（`tests/test_u0_*.py`）がすべて合格。モジュールごとに 5〜8 件以上、主要な境界（原子的な確保、保護、承認ゲート、確認的な値の不出力）の統合的なテストを含む。
2. 既存テストの基線（341 passed、3 deselected）から回帰がない。`raw_recorder=None` の回帰が合格。
3. 新規ファイルに `ruff check` と `ruff format --check` のエラーがない（対象を絞った承認済みのコマンド）。
4. 既存のファイル、結果、未コミットの変更に、差分が生じていない（新規ファイルのみ）。
5. 共通の統計モジュールが、確認的な成立を表す値を出力せず、探索的な p 値に `p_type: exploratory` と注記を必ず付け、B_perm の下限を強制する。
6. G3 の production の事前検査が、`g2_additional_approval` が照合できない・有効性を検証できないとき、GPU 実行を拒否する（ref の存在だけで承認済みとしない）。
7. 行カバレッジ 80% 以上: `pytest-cov` の承認後に測定して満たすこと。**測定できない間は未達として扱い、合格としない。**
8. 数値の閾値、GO / NO_GO、established をコードに持たない。根拠のない数値を置かない。

## 7. U1・U2 への依存関係と実装の順序

- **順序**: U0 → U1 → U2（3.5 の対象。U3・U4 は仕様のみで、コードを書かない）。各 Unit で、コード計画の提示と Plan Approval を別に行う。
- **U1 が U0 から使うもの**: run の管理と manifest（C1、C2）、保護（C5）、GPU の事前検査（C4）、統計（Δβ、区間、探索的 p 値、Holm の表示）、`g2_verdict.json` の書き込み側の項目（C7。検証は U0）。
- **U2 が U0 から使うもの**: 分割（C3）、Confirmation の入力の拒否、`g2_additional_approval` の照合と C7 の検証（G3 の production の前）、統計の共通モジュール、保護、承認の記録。
- **依存の方向**: U1・U2 の仕様の DAG は U0 に依存しない（2026-11-14 の修正）。実装は U0 の成果を使うので、U0 の公開関数の名前と引数は、U0 の Step 10 までに確定し、`code-summary.md` に一覧を置く。**U1・U2 が U0 の関数の変更を要求する場合は、変更箇所と影響を示して再承認を求める。**
- **U0 が U1・U2 の未決事項に依存するか**: 依存しない（U1-O1、H2、H3、U2-O1〜O4 は U0 の実装に必要ない）。ただし、探索的 p 値の並べ替えの設計（U2-O4、U4-O2）は、U0 が確定せず、引数として受け取る。

## 8. 禁止と承認の維持

- Plan Approval は `on`。この計画は未承認で、エンジンが本人に承認を求める。承認までコード、テスト、設定、依存を作らない。
- 実装中も、GPU 実行、Git コミット、サブエージェントの起動（ただし 3.5 の Step 4 でエンジンが指示する developer の dispatch は Plan Approval の後に別途承認を確認する）、依存の追加を行わない。
- 確認的な判定（established、not_established、GO、NO_GO）を復活させる変更を含まない（NFR2.7）。

## 9. 計画変更の記録（承認後。2026-11-14、本人の指示 6b34e52e による）

承認済みの計画に、次の変更を追加する。既存のステップ、受け入れ基準、Testing Contract は変更しない。

| 項目 | 内容 |
|---|---|
| 追加の変更対象 | `pyproject.toml`（`[project.optional-dependencies].dev` に `pytest-cov>=5.0.0` を 1 行追加）、`uv.lock`（`uv lock` による更新） |
| 理由 | NFR-O3 の承認（`pytest-cov` の dev 依存追加）。行カバレッジ 80% 以上を測定するため（NFR4.2、受け入れ基準 7） |
| 実施の結果（Step 2 の前に実施済み） | lock に追加されたのは `coverage 7.17.3` と `pytest-cov 7.1.0` のみ。既存パッケージの削除・バージョン変更はなし（113 → 115 件）。`uv.lock` の差分が大きいのは、uv 0.13.0 がロック形式を更新したため（revision 3 → 5、requires-python を pyproject の `<3.13` に合わせて `==3.12.*` に、不要な 3.13/3.14 の分岐を整理）。`.venv` には lock と同じ版の 2 パッケージのみを入れた |
| 上の本文との関係 | Step 2、Step 13、受け入れ基準 7、2 節・3.2 節の「`pytest-cov` を追加しない」「未測定」は、この変更で**測定できる状態**になった。**未測定を合格としない規則は維持する**。カバレッジは、新規 U0 コード（`scripts/rebuttal/u0_*.py`）だけを `--cov` の対象にして、既存コードと区別して測る |
| statsmodels | `.venv` で利用可能（0.15.0。runtime 依存）。NFR2.4 の Holm の検証は statsmodels の `multipletests` と比較する。独立参照実装への変更は不要 |
| 基線 | 実装前の全テスト: 341 passed、3 deselected（86.65 秒） |

## Assumptions & Open Questions

- P-1（シンボリックリンクの条件）と P-2（決定性設定の記録）は、この計画での提案で、Plan Approval で確認を受ける。
- `statsmodels` の import 可否は Step 2 で確認する。import できなければ、独立の参照実装でテストし、差を報告する（依存は追加しない）。
- NFR-O3（`pytest-cov`）は別承認。承認まで、行カバレッジ 80% は未測定で、合格としない。
- 作業記録の `docs/<topic>/` の場所は、Plan Approval で確認する。`docs/decision_log.md` の編集は別承認。
- 「約 45 件」は、Standard 戦略（モジュールごとに 5〜8 件）からの見積りで、確定値ではない。
