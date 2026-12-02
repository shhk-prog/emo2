# 採録に向けた新実験（E1・E2・E3）の実装計画（intent 261117-acceptance-experiment-pl）

正本は AI-DLC の記録: `aidlc/spaces/default/intents/261117-acceptance-experiment-pl/construction/code-generation/code-generation-plan.md`（著者が承認済み。2026-11-18）。ここには要点だけを置く。

## 範囲

- 作る: 設定、CPU の解析ライブラリ、実行スクリプト、SLURM ジョブ定義案、検証テスト、コマンド案。
- **作らない・しない**: GPU 推論、SLURM 投入、既存 `results/` の変更、論文本文の修正。G6 が並行作業中のファイル（`scripts/rebuttal/u0_*`、`g6_sensitivity.py`、`configs/rebuttal_g6.yaml` ほか）は変更しない。
- 優先順位は E1 → E2 → E3。第二者レビューは未実施（Requirements Analysis・Code Generation とも）。

## 実験

| 実験 | 内容 | 位置づけ |
|---|---|---|
| E1 | `min_sufficiency_slope` の探索的な較正（Gate と同じ傾き、自然差の向き u_i、閾値は較正のブートストラップ中央値の 50%） | 探索的。得られた閾値を既存 Gate へ直接適用せず、Gate の較正完了・Gate 全体の GO とは主張しない |
| E2 | 状態数の感度分析（va81・vad729・vad125_restricted・vad27_restricted） | 判定は「基準の範囲で矛盾なし」「未確認」の 2 つ。妥当性の証明とは書かない |
| E3 | 3B/7B のスケール検証（Qwen・Llama、Behavioral・V1） | 優先度低。7B は 3 条件（3B の完了・著者承認・GPU 管理者承認）がそろうまでコマンドを出さない |

## ファイル

`configs/future_e{1,2,3}_*.yaml`、`configs/future_resources.yaml`、`src/affective_empathy_eval/{future_prereg,future_runs,state_space}.py`、`scripts/future/`（スクリプト・`slurm/`・`README.md`）、`tests/test_future_{prereg,e1,e2,e3}.py`、`configs/models.yaml`（scale_3b・scale_7b の qwen・llama に revision を追加）、`docs/decision_log.md`（末尾に 1 行追記）。
