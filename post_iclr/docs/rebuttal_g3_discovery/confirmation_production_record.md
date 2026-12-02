# G3 Confirmation production の記録: `g3_conf_prod_001`(2026-11-17 確認)

読み取りだけで確認した。GPU は私は実行していない(あなたが iag-03 で手動実行)。これが G3 の正式な実験記録(Discovery は `discovery_production_record.md`)。**すべて探索的・記述的な結果で、科学的判定は `inconclusive`。**

## 1. 実行の事実と整合性

| 項目 | 結果 |
|---|---|
| manifest | `completed` / `success`、`run_kind: production`、`phase: confirmation`、`scientific_verdict: inconclusive`、`negative_result_saved: true`、スキーマ検証 OK |
| 承認参照 | `g3-confirmation-g3_conf_prod_001-20261117` |
| 環境 | iag-03、NVIDIA H100 NVL(UUID `5a40f41e…`)、ドライバ 580.159.04、torch 2.14.0+cu130。environment_pin 一致 |
| **SLURM ジョブ** | **126170。Discovery production(`g3_disc_prod_001`)、`g3_conf_dry_001` と同一ジョブ・同一 GPU(UUID 一致)** |
| 保護 | 変化なし(メタデータのみの変化 0、内容不一致 0、未検証 0) |
| 保存物のハッシュ | `outputs_sha256`(6 ファイル)と `manifest.start.json` が実ファイルと一致 |
| `upstream_runs` | `g3_disc_prod_001`(`discovery_run`、manifest `a35f00cb…`)、`g2_qwen_prod_001`(`g2_verdict_source`、manifest `71798bf3…`)。どちらも現在のファイルのハッシュと一致 |
| `g2_additional_approval` | manifest に記録。ref `g3-confirmation-after-g2-inconclusive-20261117`、`g3_run_id` = `g3_conf_prod_001`、`g2_verdict` = `inconclusive`、`constraints_acknowledged: true`、scope `exploratory_continuation`。`g2_verdict_sha256` `d71c99fa…` は実ファイルと一致 |
| コード | `likelihood.py` `0103909c…`(不変)、`g3_independent_gate.py` `3ec86538…`、`u0_model.py` `6b838862…`(`g3_conf_dry_001` と同一)。`g2_positive_control.py` は G2 production 実行時と同一(`4d3deb02…`) |
| seed・spec_ref | split 20261117、control 1117、bootstrap 42。`spec_ref` `3f177398…` |
| **実測所要時間** | 全体 1 時間 48 分(22:22:34〜00:10:49 UTC)。評価 17,952 回の尤度計算で 1 時間 47 分(約 0.36 秒/回)。上限 3 時間に対して余裕あり |
| 警告・異常 | `run.log` に例外・警告なし(`finish status=completed error=None`) |

## 2. データの完全性

| 確認 | 結果 |
|---|---|
| Confirmation の pair | 96 ペアで、`split.json` の Confirmation と**完全に一致**。Discovery との**交差 0**。感情別 12 ペア × 8 感情 |
| records | 17,952 件(= 96 × 187)。全ペアで 187 件、NaN・inf なし、層の欠損なし |
| 条件別 | inject_random 7,680 / inject_orthogonal 7,680 / inject_affect 1,536 / ablate_subspace 384 / clean_neu 288 / clean_aff 288 / **self_patch_control 96**(pre_A × A のみ) |
| 実行品質ゲート | E-1(分割が交差なし)、E-2(選択済み設定のハッシュ)、E-3(manifest・保護・承認・G2 の検査)、E-4(結果の欠落なし): すべて PASS |

## 3. 数値規約と恒等性

- `numerics.json`: Confirmation は `batch_aligned`、`pad_to=320`(96 ペア × {self, topic} の最大結合長 311。足りた)。Discovery は `legacy_single`(`mixed_numerics: true`)。`spec_ref` は Discovery `25b4959e…` → Confirmation `3f177398…`(`changed_by_spec_numerics: true`)。
- capture: バッチ内 396 回。行間の差は `max_capture_row_spread: 0.0`(prompt_end・pre_V)、`pre_A_row_spread: 11.0`(設計の性質。別に記録)。
- 恒等性の検査(`identity_check.json`。評価の前に先頭 2 ペア、12 件):

| 位置 | 判定の範囲 | 判定対象の差 | **全候補での恒等性** |
|---|---|---|---|
| prompt_end | 全候補 | 0.0 | **PASS** |
| pre_V | 全候補 | 0.0 | **PASS** |
| pre_A | **テンプレート行のみ** | 0.0 | **FAIL**(全候補の最大差 0.0817。設計による構造的な差) |

**pre_A のテンプレート行での合格を、全候補での恒等性の合格と解釈しない。**

## 4. 4 セルの結果(旧 Gate の記述的な指標。n = 96 ペアの Confirmation)

旧 Gate の基準(傾き 0.1、特異性 0.05、必要性 0.05)は記述的な比較のためで、**判定には使わない**。区間は pair 単位のブートストラップ(B=1000、seed 42、補正なし)。

| セル | 指標 | 点推定 | 95% 区間 | n | 旧基準(記述) |
|---|---|---|---|---|---|
| prompt_end : V | 十分性の傾き | 0.00067 | [0.00027, 0.00107] | 96 | 未達 |
| | 特異性(matched − 対照の最大) | −0.00062 | [−0.00111, −0.00013] | 96 | 未達 |
| | 必要性(減衰) | −0.0050 | [−0.0218, 0.0113] | 54 | 未達 |
| | topic TVD | 0.0028 | [0.0023, 0.0033] | 96 | 達成(≤ 0.15) |
| prompt_end : A | 十分性の傾き | −0.00003 | [−0.00015, 0.00008] | 96 | 未達 |
| | 特異性 | −0.00023 | [−0.00037, −0.00008] | 96 | 未達 |
| | 必要性 | −0.0013 | [−0.0043, 0.0019] | 57 | 未達 |
| | topic TVD | 0.0029 | [0.0024, 0.0035] | 96 | 達成 |
| pre_V : V | 十分性の傾き | 0.0625 | [0.0617, 0.0633] | 96 | 未達 |
| | 特異性 | 0.0532 | [0.0522, 0.0542] | 96 | 達成 |
| | 必要性 | 0.592 | [0.516, 0.671] | 54 | 達成 |
| pre_A : A | 十分性の傾き | 0.0824 | [0.0815, 0.0833] | 96 | 未達 |
| | 特異性 | 0.0758 | [0.0749, 0.0766] | 96 | 達成 |
| | 必要性 | 0.526 | [0.437, 0.603] | 57 | (**未検証**。下記) |

- **旧 Gate の記述的な判定**: prompt_end は NO_GO、pre_V・pre_A は `not_evaluable`(topic TVD は prompt_end だけで定義される)。全体の `gate_decision` は NO_GO(**記述的な旧 Gate 判定。確認的結論にも、効果不存在の証拠にも、実行許可にも使わない**)。
- **特異性の対照との差**(matched − random / matched − 直交。区間のみ): prompt_end×V 0.00072 [0.00027, 0.00115] / 0.00051 [0.00008, 0.00094]、prompt_end×A 0.00002 [−0.00011, 0.00013] / 0.00003 [−0.00009, 0.00015]、pre_V×V 0.0576 [0.0568, 0.0584] / 0.0607 [0.0598, 0.0615]、pre_A×A 0.0795 [0.0786, 0.0803] / 0.0838 [0.0828, 0.0848]。探索的 p 値は設計未決のため出力せず、Holm の表示も空(区間のみ)。
- 読み方(記述):
  - **prompt_end**: 注入の効果が極めて小さい(傾き 1e-3 以下)。matched と対照の差も同程度で、旧基準の差を大きく下回る。
  - **pre_V・pre_A**: 効果は桁違いに大きい(傾き 0.06〜0.08、特異性の対照との差 0.05〜0.08)。pair 単位の区間が非常に狭いのは、ペアごとの効果がほぼ一定であることを反映する。**効果の広がり・一般性の証拠ではない。**
  - 自然差(Neutral→Clinical)は V・A とも負で、平均の絶対値は V 0.073、A 0.087(記録のみ)。
- `pre_V`・`pre_A` は、RQ2 が全ペアで選んだ位置で、確認的な独立証拠ではない。

## 5. pre_A × A の必要性(`unverified_structural_confound`)

`necessity_scientific_status["pre_A:A"]` は、`summary.json` に `unverified_structural_confound`。**必要性の減衰量 0.526(n=57)は記述値としてのみ保存する。Gate の成立・因果的必要性を主張しない。未検証を合格や効果不存在に変換しない。**

自己活性置換の対照(`pre_A_self_patch_control`。除去なしの置換と clean の、全候補での差。**減衰量から差し引かない。閾値・判定に使わない**):

| 指標 | 値(96 ペア) |
|---|---|
| E[V] の差 | 符号つき平均 +0.030、絶対値の平均 0.032(最大 0.084) |
| E[A] の差 | 符号つき平均 −0.0139、絶対値の平均 0.0170(中央値 0.0151、最大 0.041)。負が 86% |
| log-lik の全候補の最大差 | 0.557 |
| テンプレート行の log-lik 差 | **0.0**(一致) |
| 全候補での恒等性 | **不成立**(`all_candidates_identity_passed: false`) |
| 必要性が評価されたペア(57 件)での |E[A] の差| / 自然差 | 中央値 0.154、平均 0.180 |

構造的差は系統的で(符号が揃う)、必要性の評価に混ざる(減衰量 0.526 に対し、自然差に対する比が 0.15〜0.18)。pre_V の必要性(0.592)は、pre_V の位置が全候補で同じ活性を持ち、全候補での恒等性が成立している(上の 3 節)ので、この交絡は受けない。ただし探索的な結果である。

## 6. 未評価・未実施(事後に基準を追加しない)

- 探索的 p 値: `p_exploratory_design` が null のため出力なし(Holm の表示は空)。
- RQ2 の 15 件の感度分析: 未実施(null)。
- recalibration の副次判定: `not_evaluated`(基準が null)。

## 7. 解釈の制約(結果の報告に必ず付ける)

- 科学的判定は `inconclusive`(`method_unvalidated`)。G2 も `inconclusive`。G2 と G3 の NO_GO を、効果不存在の証拠にしない。旧 Gate の GO / NO_GO は記述的。
- 結果は探索的。192 ペアは全て過去の分析に使用済みで、独立性は「新しい部位選択の手続き」に限る。pre_V・pre_A は RQ2 が全ペアで選んだ位置。
- pre_A × A の必要性は未検証。テンプレート行の恒等性の合格は、全候補の恒等性ではない。
- Discovery(legacy_single)と Confirmation(batch_aligned)の数値規約は異なる。旧実装・別 GPU・別の `pad_to` の結果は、直接プールしない。
- 再設計案 A は `open_methodological_issues.md` に記録(今回の実験には混ぜない)。
