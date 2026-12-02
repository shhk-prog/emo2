# G5 dry-run `g5_qwen_dry_001` の記録(2026-11-17。読み取りのみで検証。GPU は再実行していない)

## 実行の事実
- manifest: `completed`、`run_kind: dry_run`、`scientific_verdict: null`。承認参照 `g5-e4-redesign-g5_qwen_dry_001-20261117`。
- 環境: iag-03、NVIDIA H100 NVL(UUID `5a40f41e…`)、driver 580.159.04、torch 2.14.0+cu130。environment_pin 一致。SLURM Job **126648**(partition h100)。
- 保存物 SHA-256: `outputs_sha256` の 6 ファイルすべてが実ファイルと一致。保護検査: 記録あり(before/after)。
- 総時間: 08:00:42〜08:02:48 UTC = **2 分 6 秒**(上限 30 分)。run.log にエラー・警告なし。

## 恒等性(要求値 0.0)
`identity_check.json`: 4 ペア × {self, reader} = 8 検査、E[V]・E[A]・log-lik とも最大差 **0.0**(self 0.0、reader 0.0)。`dry_run_check.json`: `production_blocked_by_identity_check: false`。

## 数値規約
`numerics.json`: `batch_aligned`、`pad_to=320`、最大結合長 257(self 255、reader 257)、`mixed_numerics: true`(学習データは V1 キャッシュ=legacy_single、sha `28d1b07e…`)。`max_capture_row_spread: 0.0`。

## 安定性(基準は事前固定。変更しない)
| 変換 | 最大回転角(≤30°) | スケール範囲(≤0.2) | 最大 held-out 残差(≤0.5) | 判定 |
|---|---|---|---|---|
| P | **180.0°** | 0.00176 | 0.00195 | **不合格 → exploratory_only** |
| OP | **180.0°** | 0.0142 | 0.0629 | **不合格 → exploratory_only** |

独立再計算(CPU): 20 分割の回転角は 46〜75°(14 分割)と 180°(6 分割)で、全分割が 30° を超える。原因: Reader と Self の層 1 prompt_end 表現がほぼ同一で、Procrustes の特異値比が約 5e-6 と悪条件(分割ごとに信号のない方向の回転が不定)。残差・スケールは小さい。Q_full 自体は直交(det=1)で、実装の不具合ではない。P/OP は「回転が一意に学習されていない」変換として扱い、検証済みとしない。
