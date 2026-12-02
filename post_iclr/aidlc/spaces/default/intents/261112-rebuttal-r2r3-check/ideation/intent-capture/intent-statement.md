# Intent Statement

## Problem Statement

- ICLR 2027 の Rebuttal 再解析について、R2・R3 の保存結果と manifest を確認し、G1 の準備ファイルの有無を確認する必要がある。 [desc]
- 確認の結果として、完了・未完了・次の作業を報告する必要がある。 [desc]

## Target Customer

- この確認結果を使って Rebuttal 再解析を進める研究担当者。 [desc]

## Success Metrics

- 保存結果ファイルが存在し、manifest の記録と整合しているかを判定する。 [Q1]
- 判定にあたり、`docs/decision_log.md` と `docs/rebuttal_iclr2027/` の記録とも突き合わせる。 [Q1]
- G1 については、準備ファイルの存在に加え、内容が実行可能な状態かを読むだけで確認する。 [Q2]
- 報告は、完了・未完了・次の作業の 3 点を含む。 [desc]

## Initiative Trigger

- ICLR 2027 の Rebuttal 対応としての再解析である。 [desc]

## Initial Scope Signal

- Workflow scope: `poc` (workflow-selected). [scope]
- 今回の版は確認のみで、コード変更・GPU 実行・サブエージェントは使わない。 [desc]
- 次の作業は、承認用の GPU 実行コマンド案まで提示し、実行はしない。 [Q3]

## Assumptions & Open Questions

None.
