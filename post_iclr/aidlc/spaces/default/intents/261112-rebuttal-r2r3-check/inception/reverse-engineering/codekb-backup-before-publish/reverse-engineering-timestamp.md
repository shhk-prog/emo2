# Reverse Engineering Timestamp

## Run Record

- Date: 2026-11-12
- Commit: bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4
- スキャン種別: 初回フルスキャン（既存ストアなし）、深さ Standard
- 実施者: aidlc-developer-agent（単独でスキャンと 9 成果物の統合を実施）
- 検証の実行: `.venv/bin/python -m pytest -q -p no:cacheprovider`（175 passed, 2 deselected, 5 warnings, 43.78s）、`pytest v1/tests`（15 passed）、`v3/tests`（収集エラー 1）、`ruff check .`（4,967 件）、`ruff format --check .`（要整形 222 / 整形済み 786）。カバレッジは計測不可（pytest-cov 未導入）
- 変更: プロジェクトのファイルは変更していない。GPU を使うスクリプトは実行していない

### 範囲についての注記

依頼はリポジトリ全体のフルスキャンだったが、深く読んだのは README.md・pyproject.toml・requirements.txt・src/・tests/・configs/・docs/decision_log.md・scripts/run_scale_validation.py に限られる。Stage ディレクトリ（behavioral/, v1/, v2/, v3/）、scripts/ の残り、demo/、docs/ の作業記録本文は構成と要所の確認に留めたため、下のブロックは `kind: partial` とし、それらを `shallow.paths` に記録した。

## Scope of Analysis

```yaml
scope_version: 1
kind: partial
intent: codebase-analysis
fingerprint: 5ea33d39adb8a3e08065e3030905dd0bde990c68
analyzed:
  paths:
    - README.md
    - pyproject.toml
    - requirements.txt
    - src/
    - tests/
    - configs/
    - docs/decision_log.md
    - scripts/run_scale_validation.py
  components:
    - affective_empathy_eval.run
    - affective_empathy_eval.likelihood
    - affective_empathy_eval.models.registry
    - affective_empathy_eval.models.adapters
    - affective_empathy_eval.models.hooks
    - affective_empathy_eval.io
    - affective_empathy_eval.manifests
    - affective_empathy_eval.prompts
    - affective_empathy_eval.data
    - affective_empathy_eval.interventions
    - affective_empathy_eval.intervention
    - affective_empathy_eval.geometry
    - affective_empathy_eval.statistics
    - affective_empathy_eval.affect_directions
    - affective_empathy_eval.paper_summary
    - affective_empathy_eval.optimal_transport
    - affective_empathy_eval.probing
    - affective_empathy_eval.metrics
    - affective_empathy_eval.splits
    - affective_empathy_eval.extraction
    - affective_empathy_eval.evaluation
    - affective_empathy_eval.diagnostics
    - affective_empathy_eval.controls
    - affective_empathy_eval.schemas
    - configs
    - tests
shallow:
  paths:
    - docs/
    - behavioral/
    - v1/
    - v2/
    - v3/
    - scripts/
    - demo/
    - tools/
    - iclr2027/
    - results/
    - AGENTS.md
    - CLAUDE.md
    - .agents/rules/implementation_guidelines.md
    - uv.lock
    - scratch/
    - archive/
```
