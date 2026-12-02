# G2 dry-run の再現性検証(`_004`、`_006`、`_007`)

2026-11-17。すべて iag-03(NVIDIA H100 NVL)、`spec.numerics = batch_aligned`、`pad_to = 320`、読み取りだけの比較(`compare_dry_runs.py`)。GPU は私は実行していない(あなたが手動で実行)。

## 実施した run

| run_id | 承認参照 | SLURM ジョブ | environment_pin の記録 | S2−clean(V/A) | clean 再計算(V/A) |
|---|---|---|---|---|---|
| `g2_qwen_dry_004` | g2-batch-aligned-g2_qwen_dry_004-20261117 | 125991 | なし(実装前の run) | 0.0 / 0.0 | 0.0 / 0.0 |
| `g2_qwen_dry_006` | g2-batch-aligned-g2_qwen_dry_006-20261117 | 125991 | あり(一致) | 0.0 / 0.0 | 0.0 / 0.0 |
| `g2_qwen_dry_007` | g2-batch-aligned-g2_qwen_dry_007-20261117 | **125992** | あり(一致) | 0.0 / 0.0 | 0.0 / 0.0 |

注意:
- `_004` と `_006` は、**同じ SLURM ジョブ(125991)の別プロセス**。`_007` だけが別ジョブ(125992)。独立ジョブ間の比較は `_006`(または `_004`)と `_007`。
- `_007` は、承認(`_006`)とは別の run_id で実行された。`_006` も存在し(同じ割り当てで実行)、どちらも同じ結果。

## `_006` vs `_007`(独立ジョブ間。両方に environment_pin あり)

```
[PASS] 基準: 実行状態 (g2_qwen_dry_006, dry_run)
[PASS] 基準: 科学的判定なし 
[PASS] 基準: environment_pin の観測値が固定と一致 {'host': 'iag-03', 'gpu_name': 'NVIDIA H100 NVL'}
[PASS] 基準: 保護対象の変化なし 
[PASS] 基準: S2−clean と clean 再計算が 0 
[PASS] 基準: records.csv でも S2 == clean(ビット一致) 
[PASS] 比較: 実行状態 (g2_qwen_dry_007, dry_run)
[PASS] 比較: 科学的判定なし 
[PASS] 比較: environment_pin の観測値が固定と一致 {'host': 'iag-03', 'gpu_name': 'NVIDIA H100 NVL'}
[PASS] 比較: 保護対象の変化なし 
[PASS] 比較: S2−clean と clean 再計算が 0 
[PASS] 比較: records.csv でも S2 == clean(ビット一致) 
[PASS] 数値の計算に関わるコードの SHA-256 が基準と同一 
[PASS] spec_ref が基準と同一 
[PASS] モデル・numerics が基準と同一 
[PASS] GPU・ドライバ・torch が基準と同一 
[PASS] 別のジョブである(SLURM のジョブ ID が異なる) (125991 vs 125992)
[PASS] ジョブ間: 全 record の E[V], E[A] がビット一致 (最大差 V=0.000e+00, A=0.000e+00)
[PASS] ジョブ間: raw の mean log-likelihood がビット一致 (最大差 0.000e+00)

総合: PASS
```

## `_004` vs `_007`(参考。`_004` には environment_pin の記録がないため、その 1 項目のみ FAIL)

```
[PASS] 基準: 実行状態 (g2_qwen_dry_004, dry_run)
[PASS] 基準: 科学的判定なし 
[FAIL] 基準: environment_pin の観測値が固定と一致 None
[PASS] 基準: 保護対象の変化なし 
[PASS] 基準: S2−clean と clean 再計算が 0 
[PASS] 基準: records.csv でも S2 == clean(ビット一致) 
[PASS] 比較: 実行状態 (g2_qwen_dry_007, dry_run)
[PASS] 比較: 科学的判定なし 
[PASS] 比較: environment_pin の観測値が固定と一致 {'host': 'iag-03', 'gpu_name': 'NVIDIA H100 NVL'}
[PASS] 比較: 保護対象の変化なし 
[PASS] 比較: S2−clean と clean 再計算が 0 
[PASS] 比較: records.csv でも S2 == clean(ビット一致) 
[PASS] 数値の計算に関わるコードの SHA-256 が基準と同一 
  (参考: 基準の run 以降に変更されたファイル = ['configs/rebuttal_g2.yaml', 'scripts/rebuttal/g2_positive_control.py', 'scripts/rebuttal/u0_gates.py'])
[PASS] spec_ref が基準と同一 
[PASS] モデル・numerics が基準と同一 
[PASS] GPU・ドライバ・torch が基準と同一 
[PASS] 別のジョブである(SLURM のジョブ ID が異なる) (125991 vs 125992)
[PASS] ジョブ間: 全 record の E[V], E[A] がビット一致 (最大差 V=0.000e+00, A=0.000e+00)
[PASS] ジョブ間: raw の mean log-likelihood がビット一致 (最大差 0.000e+00)

総合: FAIL
```

## 結論

- 別の SLURM ジョブ(125991 と 125992)で、全 record の E[V]、E[A] と raw の mean log-likelihood が**ビット一致**した(最大差 0)。
- 同一実行内で S2−clean と clean 再計算が 0(records でもビット一致)。
- 数値の計算に関わるコード、モデル、numerics、GPU、ドライバ、torch は同一。保護対象に変化なし。environment_pin は一致。
- これに基づき、`upstream.s2_tolerance = 0.0` を固定した(S2 恒等性の数値検証基準。効果量の同等性判定には使わない)。
- **限界:** 検証は iag-03 の H100 NVL、同一ドライバ・torch に限る。別の GPU・ドライバ・torch での再現性は主張しない(実行環境を固定しているため)。
