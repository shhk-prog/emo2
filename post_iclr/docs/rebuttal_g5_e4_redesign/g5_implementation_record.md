# G5 実装・設定の記録(2026-11-17。承認に基づく。CPU 検証まで。GPU は未実行)

## 固定した設定(`configs/rebuttal_g5.yaml`)
| 項目 | 値 |
|---|---|
| 数値規約 | `batch_aligned`、`pad_to=320`(最大結合長 vad729: self 316、reader 318。超過なら実行前に停止、切り詰めなし) |
| `identity_tolerance` | 0.0(ビット一致。恒等性の数値検証にだけ使う) |
| `fit_config` | PCA k=32、`basis_from: both`、`outside_subspace: keep`、安定性 20 分割(seed 20261117+j)・30°・0.2・残差 0.5 |
| `random_donor_spec` | `{k: 5, seed: 42}` |
| `p_exploratory_design` | null(探索的 p 値は出さない) |
| `environment_pin` | iag-03 / NVIDIA H100 NVL |
| 安定性指標の厳密な定義 | `stability_definition.md`(CPU テストで、独立な参照実装・ゴールデン値・分割 seed を固定) |

## 数値規約の混在(明記)
変換の学習は V1 キャッシュ(従来の単独 capture、別の日・別環境)、評価の donor 状態・恒等置換は本 run の `batch_aligned`。`numerics.json` に `mixed_numerics: true`、summary に `cache_vs_fresh_donor_state_max_abs_diff` を記録する。

## CPU 検証
- 全体 pytest: 729 passed、1 skipped(JP 側)、3 deselected。ruff check / format 合格(新規ファイル)。
- `--preflight`(dry-run・production、`--device cuda:0 --approval-ref …`): ログインノードで `slurm_job_missing` のみ、`pending: []`。
- 実モデル CPU 検証(`evidence/verify_g5_numerics_real_cpu.py`、bf16、先頭ペア `P_rage-d1-v2`):
  - (A) pad_to=320 は self・reader の vad729 に足りる(このペアの最大 245)。
  - (B) 整合パス(pad_to=None)は従来経路と log-lik が置換なし・置換ありとも**ビット一致(最大差 0)**。
  - (C) `batch_aligned` の恒等置換と clean の最大差は **0(self 0、reader 0)**。許容 0.0 を満たす。
