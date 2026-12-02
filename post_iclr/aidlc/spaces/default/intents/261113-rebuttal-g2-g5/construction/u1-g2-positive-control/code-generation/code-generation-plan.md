# Code Generation Plan: U1 G2 陽性対照（u1-g2-positive-control）

## Summary

- Builds: G2（V3 陽性対照）の実験スクリプトと config。P1 / S1 / S2 / P2 / S3 の各条件、Δβ とペア単位 bootstrap、dry-run（S2 と clean の再計算で τ を測る）、production（`g2_verdict.json` を出力）。科学的判定は常に `inconclusive`
- Touches: `scripts/rebuttal/g2_positive_control.py`、`configs/rebuttal_g2.yaml`、`tests/test_g2_positive_control.py`（すべて新規）。U0 の共通モジュールを呼ぶだけで、既存コード・結果・未コミット変更は変更しない
- Tests: CPU・合成エンジンのみ（19 件）。GPU は使わない

**この計画は、実装を後追いで記録するものです。** 2026-11-16 の一括実装（承認済みの統合計画 `docs/rebuttal_g2_g5_implementation/implementation_plan.md`）で、U1 のコードは U0 の run の中で先に書かれました。U1 の Unit ごとの記録を整えるため、ここで書かれた内容と検証を計画として示し、Plan Approval を求めます。GPU 実行、Git コミット、依存の追加は含みません。

## Sources

- 3.1: U1 の `functional-spec.md`、`rules.md`（BR1.1〜BR6.3）、`entities.md`、`holds-and-checks.md`。
- 3.2: U1 の `security-requirements.md`、`tech-stack-decisions.md`。
- 契約: `contract-summary.md`（C6、C7 の値域の限定。`sensitivity_limited` の追加は 2026-11-16 に承認）。
- 統合計画: `docs/rebuttal_g2_g5_implementation/implementation_plan.md`（NFR4.12 の改訂: H2、H3、U1-O1 は config の pending で管理し、dry-run と本番の起動を拒否）。
- 既存コードの読み取り: `src/affective_empathy_eval/likelihood.py`（`raw_recorder`）、`hooks.py`、`interventions.py`、`scripts/rebuttal/u0_*.py`。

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

方法論は test-after（各層を実装してから、その層のテストを書いて実行する）。Frontend は U1 に該当しない。

## 1. 実装の対象と範囲

| ファイル | 役割 |
|---|---|
| `configs/rebuttal_g2.yaml` | spec（固定の科学的仕様。ハッシュを `spec_ref` に記録）、experiment、upstream（τ と G-N2 の基準は `null`）、runtime、`required`（dry_run は τ を要求しない。production は要求する） |
| `scripts/rebuttal/g2_positive_control.py` | 条件 P1 / S1 / S2 / P2 / S3、Δβ とペア単位 bootstrap、探索的 p（設計を与えたときのみ）、dry-run（S2 と clean の再計算）、production（`g2_verdict.json`）、`--preflight`、cpu_test（合成エンジン） |
| `tests/test_g2_positive_control.py` | CPU・合成エンジンのテスト 19 件 |

**境界**: 科学的判定は `inconclusive`（理由 `method_unvalidated`）のみ。established、not_established、GO、NO_GO は出さない。τ と G-N2 の基準は config の `null` のまま（τ は dry-run の実測後に固定）。

## 2. 既存コード・未コミット変更との衝突回避

- すべて新規ファイル。既存ファイル、既存結果、未コミットの変更（`likelihood.py` の `raw_recorder` を含む）は変更しない。
- 既存コードは読み取り・呼び出しのみ。`likelihood.py` の `raw_recorder` と `generation_patch` への依存は、manifest の `runtime_capabilities` と `uncommitted_code_dependencies` に記録し、機能がなければ起動前に拒否する。
- 出力は新しい `run_id` のみ（追記専用）。cpu_test の出力は `scratch/rebuttal_cpu_test/`。

## 3. 未決事項の区分

- 計画作成の阻害要因: なし。
- GPU dry-run の前: `runtime.device`（`--device` で与える）、個別の GPU 承認（`--approval-ref`）、srun。τ は不要。
- GPU production の前: `upstream.s2_tolerance`（dry-run の実測後）、`upstream.gn2_criteria`（結果を見る前に根拠つきで固定）、個別の GPU 承認。

## 4. 実装ステップ（test-after）

- [ ] **Step 1: 構成と設定の骨組み**（`configs/rebuttal_g2.yaml`。BR1.x、BR6.2）
- [ ] **Step 2: テストランナーの確認と単一 Unit のコマンドの記録**（`python -m pytest -q tests/test_g2_positive_control.py`）
- [ ] **Step 3: データモデルの実装**（行・条件・結果表の構造。C6 の列、`pass_flag` は null）
- [ ] **Step 4: データモデルのテスト**（結果表が C6 に従い、確認的な値を含まない）
- [ ] **Step 5: 保存・データアクセスの実装**（分割、reference_records との一致検証、donor 割り当て、raw と records の書き出し）
- [ ] **Step 6: 保存・データアクセスのテスト**（RQ1 test 58 ペアの再現、donor の seed 固定）
- [ ] **Step 7: ビジネスロジックの実装**（P1 / S1 / S2 / P2 / S3、Δβ、bootstrap、dry-run、gates 評価、`g2_verdict.json`）
- [ ] **Step 8: ビジネスロジックのテスト**（S2 は clean と一致、P1 のシフトの符号、dry-run は clean と S2 のみ、verdict は inconclusive）
- [ ] **Step 9: API / endpoint の層**（該当なし。実行の入口は CLI の `main()`。CLI の引数・拒否の挙動をテストする）
- [ ] **Step 10: Frontend の層**（該当なし）
- [ ] **Step 11: 環境・ビルドの設定**（`--preflight`、承認参照と srun の事前検査、cpu_test の CLI の通し実行）
- [ ] **Step 12: 回帰確認**（全体の `pytest -q`、`ruff check`、`ruff format --check`）
- [ ] **Step 13: 文書とトレーサビリティ**（`code-summary.md`、`source-manifest.json`、`traceability.json`）

## 5. 検証

U1 の単体: `python -m pytest -q tests/test_g2_positive_control.py`（19 件）。全体の `pytest -q`（628 件）に回帰がない。ruff は新規ファイルで合格。行カバレッジは `g2_positive_control.py` が 90%。
