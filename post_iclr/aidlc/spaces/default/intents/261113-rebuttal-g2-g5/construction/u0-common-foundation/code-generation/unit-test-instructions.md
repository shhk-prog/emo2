# Unit Test Instructions: U0 共通基盤（u0-common-foundation）

**計画段階の文書です。テストはまだ存在せず、実行していません。** Plan Approval の後、実装の各層（Step 3〜Step 11）の直後に、この文書のコマンドで実行します。GPU、モデル、ネットワークは使いません（すべて CPU とモック）。

## Sources

- `code-generation-plan.md`（Testing Contract: test-after、Standard 戦略、feature の 80% 行カバレッジの床）、U0 の `functional-spec.md` §5、`rules.md`、`security-requirements.md`（NFR2.4、NFR4.1〜4.6）。

## テストフレームワークと設定

- フレームワーク: pytest（既存。`pyproject.toml`: `addopts = "-m 'not slow'"`、`testpaths = ["tests"]`、`pythonpath = ["src", "."]`）。**設定ファイルは変更しない。**
- 新規テストの import: 既存の流儀（`tests/test_rebuttal_g1.py`）と同じく、テストの先頭で `sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))` を行い、`u0_*` を import する。
- 依存: 追加しない（`pytest-cov` は 2026-11-14 の承認で導入済み。numpy、PyYAML、pytest のみ。`statsmodels` は、`.venv` で import できる場合だけ参照に使う。できなければテスト内の独立の参照実装を使い、その差を `code-summary.md` に記録する）。

## このユニットのテストの実行コマンド（unit-scoped）

Plan Approval の前に、このコマンドが実行できることを Step 2 で確認する（テストファイルが存在するまでは、ファイルがない旨のエラーになる）。

```bash
.venv/bin/python -m pytest tests/test_u0_records.py tests/test_u0_runs.py tests/test_u0_protection.py tests/test_u0_split.py tests/test_u0_gates.py tests/test_u0_stats.py -q
```

層ごとの実行（各層の実装の直後）:

```bash
.venv/bin/python -m pytest tests/test_u0_records.py -q
.venv/bin/python -m pytest tests/test_u0_runs.py tests/test_u0_protection.py -q
.venv/bin/python -m pytest tests/test_u0_split.py tests/test_u0_gates.py -q
.venv/bin/python -m pytest tests/test_u0_stats.py -q
```

## 回帰確認のコマンド（既存のテストは変更しない）

`raw_recorder=None` で既存の挙動が変わらないこと（BR5.4、FR5.3）:

```bash
.venv/bin/python -m pytest tests/test_rebuttal_g1.py tests/test_rebuttal_g1b_prep.py tests/test_likelihood.py -q
```

承認済みの検証コマンド（Construction Verification Command。全テストの基線 341 passed、3 deselected を下回らないこと）:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check scripts/rebuttal src/affective_empathy_eval/reanalysis.py src/affective_empathy_eval/scoring_variants.py tests/test_reanalysis.py tests/test_rebuttal_*.py tests/test_u0_*.py
.venv/bin/python -m ruff format --check scripts/rebuttal src/affective_empathy_eval/reanalysis.py src/affective_empathy_eval/scoring_variants.py tests/test_reanalysis.py tests/test_rebuttal_*.py tests/test_u0_*.py
```

（新規テストの対象を `tests/test_u0_*.py` として、承認済みの対象に追加して実行する。承認済みのコマンドの閾値・対象は緩めない。）

## 期待するテスト数（Standard: モジュールごとに 5〜8 件、重要な境界は統合的なテスト）

| ファイル | 主な内容（Q6 の番号） | 件数の目安 |
|---|---|---|
| `test_u0_records.py` | v2 の必須項目と v1 の読み込み（T2）、`status` と `execution_status` の不一致の拒否（T3）、`not_applicable` の規則、予約語（established、not_established、GO、NO_GO）の拒否、untracked の sha256 必須、未知の項目の無視、`g2_additional_approval` の構造 | 7〜8 |
| `test_u0_runs.py` | 重複 run_id の拒否、複数プロセスの同時確保で 1 つだけ成功（T1）、パターン違反（T1b）、開始記録のみ = 未完了（T3b）、部分 JSON が残らない（T3c）、出力先の外・入力への書き込みの拒否、`run.log` | 7〜8 |
| `test_u0_protection.py` | 保護対象の変更の検出（メタデータのみと内容の不一致の区別。T5）、実行後に差分がないとき `unchanged=true`、リンクの方針（保護内に解決される場合のみ許可、外・dangling・循環の拒否）、除外（出力先と作業文書） | 6〜7 |
| `test_u0_split.py` | 互いに素・和集合の一致（T4）、共通部分で failed（`split_not_disjoint`）、Confirmation を選択に使う入力の拒否（T4b）、`split.json` の項目、seed の再現性、`pair_id` 単位 | 5〜6 |
| `test_u0_gates.py` | `--approval-ref` なし・srun の外の拒否（出力先が作られない。T6）、`cpu_test` の承認不要、環境不一致の拒否（NFR1.5）、`g2_additional_approval` の照合（一致、run_id 不一致、ハッシュ不一致、ref 空、記録が読めない）、`g2_verdict.json` の欠落・改ざん・判定別の検証（T7）、否定的結果の保存（T9）、外部 API を呼ばない | 8（+ 統合的なテスト 1〜2） |
| `test_u0_stats.py` | β・Δβ・中心化 β の既知の入力、donor の先の平均、並べ替え p の小規模な全列挙との一致、seed の再現性、ラベル選択の一様性、Holm の検証、添字の共有、`p_type` と注記の必須、B_perm の下限、予約語の拒否（確認的な値が出ない） | 8（+ 統合的なテスト 1〜2） |

合計は約 45 件の見積りで、確定値ではない。実装の結果に応じて増減する（件数を理由に境界のテストを省かない）。

## 期待するカバレッジ

- **目標**: 新規コード（`scripts/rebuttal/u0_*.py`）の行カバレッジ **80% 以上**（Testing Contract の feature の床、NFR4.2）。
- **全体の床の判定**: プロジェクト全体の床は、Build and Test が**全テストスイート**で測る。このユニットの単独の実行では判定しない（単独の実行で、他のユニットが覆うコードの不足により閾値が落ちることがあるため）。閾値を下げて通すことはしない。
- **測定の状態（2026-11-16 に更新）**: `pytest-cov` は 2026-11-14 に承認され、導入済み。新規コード（`scripts/rebuttal/u0_*.py` と `g[2-5]_*.py`）の行カバレッジは **93%**（各モジュール 82% 以上）。測定できない状態を合格としない規則は維持する。
- **承認後の測定コマンド案**（実行は承認後。閾値の失敗は、このコマンドだけの別のコマンドにして、後続のステップを止めない）:

```bash
.venv/bin/python -m pytest tests/test_u0_records.py tests/test_u0_runs.py tests/test_u0_protection.py tests/test_u0_split.py tests/test_u0_gates.py tests/test_u0_stats.py -q --cov=scripts/rebuttal --cov-report=term-missing
```

（`--cov` の対象は `u0_*` に絞る設定を、承認時に確認する。閾値の引数 `--cov-fail-under` はこのユニットの単独の実行には付けない。）

## モックとスタブの指針

- **SLURM**: 環境変数（`SLURM_JOB_ID` など）を `monkeypatch.setenv` で設定・削除して模擬する。これは `run_kind: cpu_test` のテストで、**実際の GPU 実行の許可とは区別する**（BR4.4）。
- **GPU・モデル**: 読み込まない。`torch` の有無・CUDA は、環境の記録の辞書を差し替えて模擬する（`collect_g1b_environment` は薄いラッパー経由で差し替え可能にする）。ネットワーク・外部 API は呼ばない。
- **Git**: `git_path_states`、`git diff` のハッシュ取得は、一時ディレクトリの小さなリポジトリまたは差し替えで模擬する。**テストが実際の作業ツリーを変更しない**（stash、reset、checkout、commit をしない）。
- **ファイルシステム**: すべて `tmp_path` の中で行う。保護対象の範囲は、設定を差し替えて一時ディレクトリを指す。`results/`、`configs/`、`v1/` などの実ファイルは読み書きしない（保護の検査の「実物」のテストは、読み取りのみで、更新時刻を変えない）。
- **複数プロセス**: `multiprocessing` で同じ run_id の確保を同時に試す。タイムアウトを設ける。
- **乱数**: すべて seed を明示し、再現性をテストする。

## テストデータの管理

- テストデータは、テスト内で生成する小さな合成データ（`pair_id` の一覧、s と n のベクトル、K 個の donor）に限る。リポジトリにデータファイルを追加しない。
- 並べ替え p の全列挙との一致は、小さな N と K（全列挙が可能な大きさ）で行う。大きな B_perm（10⁵ 以上）を要するテストは、時間を理由に `slow` マーカーを付ける案を、実装時に提示する（`slow` は既定で除外されるため、除外されたテストを合格として扱わず、実行のコマンドを別に記録する）。
- 既存の結果ファイル、モデルの重み、`results/rebuttal` の既存の run は、テストデータとして使わない。

## テスト結果の記録

- 実行したコマンド、合格・不合格の件数、除外（deselected）の件数、実行時間を、`code-summary.md` に記録する。
- 実行しなかったテスト（`slow`、カバレッジなど）は、理由とともに記録する。実行していないものを、実行したと書かない。

## Assumptions & Open Questions

- `statsmodels` の import 可否は Step 2 で確認する。
- カバレッジの測定コマンド（既存コードと区別して、新規のモジュールだけを数える）:
  `mkdir -p scratch/g2g5_cov && COVERAGE_FILE=scratch/g2g5_cov/.coverage .venv/bin/python -m pytest tests/test_u0_*.py tests/test_g2_positive_control.py tests/test_g3_independent_gate.py tests/test_g4_free_generation.py tests/test_g5_e4_redesign.py -q --cov=scripts/rebuttal --cov-report=` の後、
  `COVERAGE_FILE=scratch/g2g5_cov/.coverage .venv/bin/python -m coverage report --include='scripts/rebuttal/u0_*,scripts/rebuttal/g[2-5]_*' -m`。
- 件数の目安は見積りで、確定値ではない。
