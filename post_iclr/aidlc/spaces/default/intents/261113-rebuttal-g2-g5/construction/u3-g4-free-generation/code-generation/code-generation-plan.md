# Code Generation Plan: U3 G4 自由生成（u3-g4-free-generation）

## Summary

- Builds: G4（自由生成と固定候補の比較）の実験スクリプトと config。greedy 自由生成、strict_v1 抽出、384 入力、失敗を除外しない 4 つの報告（失敗率、成功例、感度分析、保守的評価）、補完規則（min_value / max_value / midpoint / fixed_mirror）、argmax の定義(marginal | joint、同点規則)、ペアの規則。数値の成功閾値と Holm は置かない
- Touches: `scripts/rebuttal/g4_free_generation.py`、`configs/rebuttal_g4.yaml`、`tests/test_g4_free_generation.py`（すべて新規）。U0 の共通モジュールを呼ぶだけで、既存コード・結果・未コミット変更は変更しない
- Tests: CPU・合成エンジンのみ（41 件）。GPU は使わない

**この計画は、実装を後追いで記録するものです。** 2026-11-16 の一括実装（承認済みの統合計画 `docs/rebuttal_g2_g5_implementation/implementation_plan.md`）で、この Unit のコードは U0 の run の中で先に書かれました。Unit ごとの記録を整えるため、書かれた内容と検証を計画として示し、Plan Approval を求めます。事前承認があったとは記録しません。GPU 実行、Git コミット、依存の追加は含みません。

## Sources

- この Unit の `functional-spec.md`、`rules.md`、`entities.md`、`security-requirements.md`、`tech-stack-decisions.md`。
- 契約: `contract-summary.md`（C6、C7。`sensitivity_limited` の追加は 2026-11-16 に承認）。
- 統合計画: `docs/rebuttal_g2_g5_implementation/implementation_plan.md`（NFR4.12 の改訂: 未解決の値は config の pending で管理し、dry-run と本番の起動を拒否）。実装上の選択は `pending_and_approvals.md` の 3。
- 既存コードの読み取り: `src/affective_empathy_eval/` の `likelihood.py`、`hooks.py`、`interventions.py`、`scripts/rebuttal/u0_*.py`。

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

方法論は test-after（各層を実装してから、その層のテストを書いて実行する）。Frontend は該当しない。

## 1. 実装の対象と範囲

| ファイル | 役割 |
|---|---|
| `configs/rebuttal_g4.yaml` | spec（固定。ハッシュを `spec_ref` に記録）、experiment、upstream（未確定は `null`）、runtime、`required` |
| `scripts/rebuttal/g4_free_generation.py` | 実験本体、`--preflight`、cpu_test（合成エンジン） |
| `tests/test_g4_free_generation.py` | CPU・合成エンジンのテスト 41 件 |

**境界**: 抽出規則のハッシュが承認済みの値と一致しなければ拒否する。補完シナリオ、argmax の同点規則、ペアの規則、承認済みハッシュは config の `null`(pending)。科学的判定は `inconclusive` / `not_applicable` のみ。established、not_established、GO、NO_GO を科学的判定として出さない。

## 2. 既存コード・未コミット変更との衝突回避

- すべて新規ファイル。既存ファイル、既存結果、未コミットの変更（`likelihood.py` の `raw_recorder` を含む）は変更しない。
- 既存コードは読み取り・呼び出しのみ。`raw_recorder` と `generation_patch` への依存は manifest の `runtime_capabilities`、`uncommitted_code_dependencies` に記録し、機能がなければ起動前に拒否する。
- 出力は新しい `run_id` のみ（追記専用）。cpu_test の出力は `scratch/rebuttal_cpu_test/`。

## 3. 未決事項の区分

- 計画作成の阻害要因: なし。
- GPU dry-run の前: `runtime.device`、`upstream.imputation_scenarios`、`upstream.argmax_tie_rule`、`upstream.pairing_rule`、`upstream.extraction_spec_sha256_approved`。個別の GPU 承認（`--approval-ref`）と srun。
- GPU production の前: dry-run と同じ。個別の GPU 承認。

## 4. 実装ステップ（test-after）

- [ ] **Step 1: 構成と設定の骨組み**（`configs/rebuttal_g4.yaml`）
- [ ] **Step 2: テストランナーの確認と単一 Unit のコマンドの記録**
- [ ] **Step 3: データモデルの実装**（行・結果表の構造。C6 の列、`pass_flag` は null）
- [ ] **Step 4: データモデルのテスト**
- [ ] **Step 5: 保存・データアクセスの実装**（分割、入力の読み込み、書き出し）
- [ ] **Step 6: 保存・データアクセスのテスト**
- [ ] **Step 7: ビジネスロジックの実装**（実験本体、統計、verdict の制約）
- [ ] **Step 8: ビジネスロジックのテスト**
- [ ] **Step 9: API / endpoint の層**（該当なし。入口は CLI の `main()`。引数と拒否の挙動をテストする）
- [ ] **Step 10: Frontend の層**（該当なし）
- [ ] **Step 11: 環境・ビルドの設定**（`--preflight`、承認参照と srun の事前検査、cpu_test の CLI の通し実行）
- [ ] **Step 12: 回帰確認**（全体の `pytest -q`、`ruff check`、`ruff format --check`）
- [ ] **Step 13: 文書とトレーサビリティ**

## 5. 検証

単体: `python -m pytest -q tests/test_g4_free_generation.py`（41 件）。全体の `pytest -q`（628 件）に回帰なし。ruff は新規ファイルで合格。行カバレッジは `g4_free_generation.py` が 95%。
