# Reverse Engineering Timestamp

## Run Record

- Date: 2026-11-17
- Commit: bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4

注: 作業ツリーは HEAD と一致しない（変更済み 11 件、未追跡の論文・再解析コード）。このスキャンは作業ツリーの内容に基づく。種別は Minimal。幅はリポジトリ全体（ファイル一覧）、深さは限定的であるため、`kind: partial` とした。`./` は `analyzed.paths` に入れていない。

## Scope of Analysis

```yaml
scope_version: 1
kind: partial
intent: jp-paper-review
fingerprint: d869af83dca82c8ec4e427d72a8f2027ea4322b2
analyzed:
  paths:
    - src/affective_empathy_eval/run.py
    - src/affective_empathy_eval/likelihood.py
    - src/affective_empathy_eval/reanalysis.py
    - demo/app/server.py
    - scripts/rebuttal/u0_gates.py
    - configs/models.yaml
    - pyproject.toml
    - requirements.txt
    - .gitignore
    - README.md
    - AGENTS.md
  components:
    - 統合CLI
    - 尤度計算
    - 再解析基盤
    - U0共通基盤
    - デモサーバ
    - 設定ファイル
    - ビルドと依存関係
shallow:
  paths:
    - src/affective_empathy_eval/
    - scripts/
    - behavioral/
    - v1/
    - v2/
    - v3/
    - tests/
    - v1/tests/
    - v3/tests/
    - demo/
    - iclr2027/
    - results/
    - docs/
    - configs/
    - tools/reporting/
    - archive/
    - scratch/
```
