# G5 production `g5_qwen_prod_001` の記録(2026-11-17。読み取りのみで検証。GPU は再実行していない)

**すべて探索的・記述的。科学的判定は `inconclusive`(`method_unvalidated`、`quality_gate_failed:E-4`)。確認的判定・θ・p 値・Holm の主張はない。**

## 1. 実行の事実と整合性
| 項目 | 結果 |
|---|---|
| manifest | `completed` / `success`、`run_kind: production`、`scientific_verdict: inconclusive`、`negative_result_saved: true` |
| 承認参照 | `g5-e4-redesign-g5_qwen_prod_001-20261117` |
| 環境 | iag-03、NVIDIA H100 NVL(UUID `810d2872…`)、torch 2.14.0+cu130。environment_pin 一致 |
| SLURM | **Job 126650**(新しい割当。126170・126172・126648 ではない) |
| 保護 | 変化なし(メタデータのみ 0、内容不一致 0、未検証 0) |
| ハッシュ | `outputs_sha256` の 8 ファイルと `manifest.start.json` が実ファイルと一致。上流 4 件(AIPsy CSV、V1 E3 pair-level、V1 cache npz、cache meta)のハッシュを記録。V1 cache npz は preflight と同一(`28d1b07e…`) |
| 変換 | `transform_sha256 adbb6d18…` は dry-run と同一(同じ学習結果) |
| 実測時間 | 08:09:40〜11:42:47 UTC = **3 時間 33 分**(上限 6 時間)。内訳: 数値検証 約 3 分、恒等性事前検査 約 40 秒、評価 約 3.5 時間。警告・異常の記録なし |

## 2. 検証
- **恒等性**: 事前検査(2 ペア × self・reader)の差は 0.0。全 96 ペアの `identity_self`・`identity_reader` と clean の差も、行データから再計算して **0.0**(E-2 pass)。
- **数値規約**: `batch_aligned`、`pad_to=320`、最大結合長 318(self 316、reader 318、384 件検査)、`mixed_numerics: true`(学習=V1 cache の legacy_single、評価=batch_aligned)。キャッシュと取り直した donor 状態の差 `cache_vs_fresh_donor_state_max_abs_diff = 0.5`(記録のみ。基準なし。差があること自体を制約として報告する)。
- **完全性**: records.csv 4,032 行 = 96 ペア × 42 回。重複 0、欠落 0。ev・ea は全件有限。空欄は matched 行の `donor`/`control_k` のみ(設計どおり)。全 12 条件が 96 ペアを持つ。
- **独立再計算**: 行データから R・O・P・OP・Self→Self・Reader→Reader の V・A の Δβ(β_matched − β_random の平均)を再計算し、results_table.csv と **12 件すべて一致**(差 1e-9 未満)。

## 3. 結果(Δβ = matched − random donor。95% 区間は pair 単位のブートストラップ。補正なし)
| 条件 | V Δβ [95%CI] | A Δβ [95%CI] | 表示 |
|---|---|---|---|
| R(中心化なし・変換なし) | 0.0032 [−0.0228, 0.0263] | 0.0078 [−0.0019, 0.0184] | exploratory_only(sensitivity_limited) |
| O(中心化のみ) | −0.0021 [−0.0234, 0.0207] | 0.0099 [−0.0026, 0.0236] | exploratory_only(sensitivity_limited) |
| **P**(Procrustes。**安定性不合格**) | −0.0152 [−0.0373, 0.0076] | −0.0055 [−0.0153, 0.0054] | exploratory_only(transform_unstable) |
| **OP**(**安定性不合格**) | −0.0128 [−0.0372, 0.0140] | 0.0067 [−0.0045, 0.0181] | exploratory_only(transform_unstable) |
| Self→Self(陽性対照・主) | −0.0049 [−0.0300, 0.0172] | 0.0051 [−0.0061, 0.0173] | not_detected |
| Reader→Reader(陽性対照・補助) | 0.0054 [−0.0130, 0.0223] | 0.0028 [−0.0080, 0.0153] | not_detected |
| sham(恒等 self・reader) | clean との差 0.0 | 同左 | E-2 pass |

- すべての区間が 0 を含む。陽性対照(Self→Self)が **検出されなかった**ので、測定の感度が足りない可能性があり、Reader→Self の結果は効果の不存在の証拠にならない(`sensitivity_limited`)。
- 自然な差の大きさ(aligned_natural)は V で約 0.011と小さい。
- **P・OP**: 20 分割の最大回転角が 180°(基準 30°)で不合格。回転が一意に学習されておらず(Reader と Self の層 1 表現がほぼ同一で Procrustes が悪条件)、**検証済みの変換・安定な回転・因果機構の証拠として扱わない**。R・O は学習がなく安定性検査の対象外だが、陽性対照が検出されないため、いずれも探索的な記述にとどまる。P と OP の差を、中心化だけの因果効果とは断定しない。

## 4. 制約(要約)
層 1・prompt_end・Qwen2.5-1.5B-Instruct・VAD-729 のみ。V1 の Confirmation 96 ペアは既存 E4 で使用済み(新しい独立データではない)。変換は Neutral のみで学習。VAD-729 と VA-81(G2・G3)の絶対値は直接比較しない。数値規約の混在あり。確認的検定なし。
