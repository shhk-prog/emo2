# Team Allocation

この文書は、Bolt（作業の一部分を作って検証できる状態まで持っていく 1 回の作業のまとまり）を、誰が担当するかを定めます。**mob** は、複数の担当者が 1 つの作業に一緒に取り組む編成を指しますが、今回は単独の研究作業のため、mob は編成しません（Team Formation は省略した）。

上流の成果物: `unit-of-work`（`../units-generation/unit-of-work.md`）、`bolt-plan`（同じフォルダの `bolt-plan.md`）。

## 役割

| 役割 | 担当 | 内容 |
|---|---|---|
| 設計・実装・CPU の検証 | Claude Code（開発者の役割） | 仕様と実装の起草、CPU の検証、コマンドの提示。サブエージェントは使わない |
| 承認、判断 | ご本人 | 仕様、実装計画、CPU の検証、GPU の実行、結果の解釈、`rebuttal_draft.md` への反映の承認。最終判断者 |
| GPU の実行 | ご本人 | ターミナルで SLURM の srun の中で実行する。Claude Code は実行コマンドの提示のみ |

## Bolt ごとの担当

| Bolt | 起草と実装 | 承認 | GPU の実行 |
|---|---|---|---|
| Bolt 1（全 Unit の仕様と非機能要件） | Claude Code | 本人（Unit ごと） | なし |
| Bolt 2（U0 の実装と CPU の検証） | Claude Code | 本人（3.5 の計画、3.6 の検証） | なし（CPU のみ） |
| Bolt 3（U1: G2 の実装と CPU の検証） | Claude Code | 同上 | なし（GPU は Bolt の外） |
| Bolt 4（U2: G3 の実装と CPU の検証） | Claude Code | 同上 | なし（GPU は Bolt の外） |
| GPU の dry-run と本番（Bolt の外） | コマンドの提示: Claude Code | `run_id` ごとに本人 | 本人 |

## 運用の規則

- Claude Code は、実験コードの実装、GPU の実行、Git コミット、サブエージェントの使用を、明示の承認があるまで行わない。
- 本人は、承認した内容（コマンド、GPU の種類と VRAM、想定時間、dry-run の結果）と、実際の実行コマンドの一致を確認してから実行する（C4）。
- 担当が 1 人と 1 つの AI のため、担当の調整（Program Board）は設けない。

## Assumptions & Open Questions

None.
