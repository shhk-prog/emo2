# G2 production の記録: `g2_qwen_prod_001`(2026-11-17 確認)

読み取りだけで確認した。GPU は私は実行していない(あなたが iag-03 で手動実行)。これが G2 の正式な実験記録。

## 1. 実行の事実

| 項目 | 値 |
|---|---|
| run_id / run_kind | `g2_qwen_prod_001` / production |
| 承認参照 | `g2-batch-aligned-g2_qwen_prod_001-20261117` |
| 開始・終了(UTC) | 2026-11-16 18:01:18 〜 18:38:43(約 37 分。見込み約 40 分) |
| 環境 | iag-03、NVIDIA H100 NVL(UUID `5a40f41e…`)、ドライバ 580.159.04、torch 2.14.0+cu130。SLURM ジョブ 125992(h100) |
| environment_pin | 固定(iag-03 / NVIDIA H100 NVL)と観測値が一致 |
| モデル | Qwen/Qwen2.5-1.5B-Instruct、revision `989aa798…`、bf16、sdpa |
| 数値規約 | `batch_aligned`、`pad_to=320`(全 518 テキストの最大長 311)。capture の行間の差 0.0(250 回) |
| spec_ref | `bb80daeb…`(`_004`、`_006`、`_007` と同一) |
| コード | git `bb1560c`。`likelihood.py` `0103909c…`、`u0_model.py` `8e9fac18…`(dry-run と同一)。`runtime_capabilities` OK |
| seed | 分割 42、bootstrap 42、permutation 42、S1 donor 42、対照方向 42 |

## 2. 完了状態と整合性(読み取りで確認)

| 確認 | 結果 |
|---|---|
| manifest | `status: completed`、`execution_status: success`、`run_kind: production`、`negative_result_saved: true`、スキーマ検証 OK |
| 保護(既存結果・キャッシュ) | `unchanged: true`、メタデータのみの変化 0、内容不一致 0、未検証の変化 0 |
| 保存物のハッシュ | manifest の `outputs_sha256`(8 ファイル)すべて実ファイルと一致。`manifest.start.json` のハッシュも一致 |
| `g2_verdict.json` | C7 の検証 OK(spec_ref 一致)。`source_manifest_sha256` と `source_results`(results_table、summary)のハッシュが実ファイルと一致 |
| records | 6,358 件(= train 268 + 58 ペア × 105)。連番、条件別の件数も期待どおり。raw (6358, 81)。NaN/inf なし |
| 科学的判定 | `inconclusive`(理由 `method_unvalidated`) |

## 3. ゲート

| ゲート | 結果 |
|---|---|
| E-1 分割が G1-b と一致 | PASS |
| E-2 S2 恒等性(τ=0) | PASS。最大誤差 V=0.0、A=0.0 |
| E-3 manifest・保護・承認 | PASS |
| E-4 結果の欠落なし | PASS |
| G-N1(n̄ の 95% 区間が 0 を含まない) | V PASS [−0.0784, −0.0488]、A PASS [−0.0936, −0.0581] |
| G-N2(固定基準 12 / 0.20 / 0.50) | V PASS(n_eff 19.2、max_leverage 0.133、q025 0.663)、A PASS(n_eff 23.9、max_leverage 0.074、q025 0.727) |
| G-N3(記録のみ) | 符号の一致率 V 0.603、A **0.293** |

G-N2 の基準は結果を見る前に固定したもの(候補 A)で、事後に変更していない。

## 4. 主な結果(記述的。確認的な判定ではない)

| 軸 | Δβ = β(P1) − β(S1) | 95% CI(pair 単位 bootstrap、B=1000) | 探索的 p |
|---|---|---|---|
| V | **−0.00590688** | [−0.03168, 0.02587] | 0.663 |
| A | **0.00054127** | [−0.00714, 0.00716] | 0.442 |

- **両軸とも 95% CI がゼロを含む。**
- 参考(記述的): β(P1) V=0.0119 [−0.0139, 0.0404]、β(S1) V=0.0178 [−0.0088, 0.0399]。回復率 V 0.0119、A 0.0065(回復量の数値基準 θ は置かない)。
- 探索的 p 値は、ラベル並べ替え(B_perm=100,000、seed 42)による参考値。**確認的な証拠として扱わない**(第一種の誤りの制御を主張しない)。

## 5. 解釈の制限(記録に残す)

- 科学的判定は `inconclusive`。「効果なし」とも「効果あり」とも結論しない。有意差がない・検出できないことを、効果不存在と解釈しない。
- 介入は 14 層・prompt_end の 1 つの活性の置換であり、他の層・位置・方法への結論を含まない。
- G-N3 の A の符号一致率が 0.293 で、自然差(Neutral→Clinical)の大半が期待方向と逆。自然差の n̄ は V・A とも負(上の G-N1)。自然差が感情によらない一方向のシフトを多く含む場合、β は n 自身の符号を使うため、期待どおりの感情方向の変化の再現とは別になる(要約の interpretation_constraints のとおり)。
- 感情の内容と、話題・文脈の転移は、この設計では区別できない。
- `results_table.csv` には、`p1:V:centered_beta`(0.0413、CI [0.0055, 0.0842])など、区間が 0 を含まない記述的な指標もある。これらは探索的・記述的な指標で、判定に使わず、主たる指標(Δβ)の結論を変えない。
- G2 は常に `inconclusive` のため、**G3 の NO_GO を効果不存在の証拠にしない**。

## 6. プールの禁止

- 旧実装(`legacy_single`、`g2_qwen_dry_001`、`_002`)、別 GPU(iag-02 の H100 など)、別の `pad_to` の結果を、この run の結果に直接プールしない(clean の E[V] が、同じ GPU でも最大 0.031 ずれる)。
- この結果は、iag-03 の NVIDIA H100 NVL、`batch_aligned`、`pad_to=320` の条件に限る。

## 7. 再現性の補足(dry-run との関係)

dry-run `_004`、`_006`(ジョブ 125991、GPU UUID `810d2872…`)と、`_007`・本番(ジョブ 125992、UUID `5a40f41e…`)は、**同じ H100 NVL の別の物理カード**で実行されている。`_006` と `_007` の全 record がビット一致したことは、同型番の別カード・別ジョブ間の再現性を示す(`evidence/reproducibility_006_007.md`)。ただし、別型番の GPU への再現性は主張しない。
