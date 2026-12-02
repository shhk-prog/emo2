# G3 Confirmation dry-run の記録: `g3_conf_dry_001`(2026-11-17 確認)

読み取りだけで確認した。GPU は私は実行していない(あなたが iag-03 で手動実行)。**dry-run の結果は、効果の証拠として解釈しない**(先頭 4 ペア。感情は同一)。

## 1. 実行の事実と整合性

| 項目 | 結果 |
|---|---|
| manifest | `completed` / `success`、`run_kind: dry_run`、`phase: confirmation`、`scientific_verdict: null`、スキーマ検証 OK |
| 承認参照 | `g3-confirmation-g3_conf_dry_001-20261117` |
| 環境 | iag-03、NVIDIA H100 NVL(UUID `5a40f41e…`)、ドライバ 580.159.04、torch 2.14.0+cu130。environment_pin 一致 |
| **SLURM ジョブ** | **126170。Discovery production(`g3_disc_prod_001`)と同一ジョブ、同一 GPU(UUID 一致)** |
| 保護 | 変化なし(メタデータのみの変化 0、内容不一致 0、未検証 0) |
| 保存物のハッシュ | `outputs_sha256`(5 ファイル)と `manifest.start.json` が実ファイルと一致 |
| コード | `likelihood.py` `0103909c…`(不変)、`g3_independent_gate.py` `3ec86538…`、`u0_model.py` `6b838862…`(整合パスの拡張を反映) |
| spec_ref | `3f177398…`(`numerics` 追加後) |
| **実測所要時間** | 全体 5 分 26 秒(22:08:05〜22:13:31)。恒等性の検査 27 秒、評価 748 回の尤度計算で 4 分 30 秒(約 0.36 秒/回) |
| Discovery の不変 | `g3_disc_prod_001` の保存物のハッシュが、manifest の記録と全て一致(変更なし) |
| 軽微な記録の欠け | dry-run の manifest の `upstream_runs` が空。Discovery への参照は production の経路でだけ記録される(dry-run では `numerics.json` に run_id と `spec_ref` のハッシュのみ) |

## 2. 数値規約(`numerics.json`)

- Confirmation: `batch_aligned`、`pad_to=320`。4 ペアの全テキストの最大結合長は 295(self)・221(topic)。
- Discovery: `legacy_single`(混在 `mixed_numerics: true`)。
- `spec_ref`: Discovery `25b4959e…` → Confirmation `3f177398…`(`changed_by_spec_numerics: true`)。
- capture: バッチ内 40 回(恒等性の検査 24 + 必要性 16)。行間の差は `max_capture_row_spread: 0.0`(prompt_end・pre_V)、`pre_A_row_spread: 9.0`(設計の性質)。

## 3. 恒等性の検査(`identity_check.json`。4 ペア、24 件)

| 位置 | 判定の範囲 | 判定対象の最大差 | **全候補での恒等性** |
|---|---|---|---|
| prompt_end | 全候補 | **0.0** | **PASS**(全候補で 0) |
| pre_V | 全候補 | **0.0** | **PASS**(全候補で 0) |
| pre_A | **テンプレート行のみ** | **0.0** | **FAIL**(全候補の最大差 E[V]/E[A] で 0.0817) |

**pre_A のテンプレート行での合格(`template_row_only`)を、全候補での恒等性の合格と解釈しない。** pre_A の全候補での差は、設計による構造的な差(下記)で、数値誤差ではない。恒等性の判定(`passed`)は、定義どおり判定対象(prompt_end・pre_V は全候補、pre_A はテンプレート行)で合格したので、production はブロックされていない(`production_blocked_by_identity_check: false`)。

## 4. pre_A の構造的差と自己活性置換の対照(`pre_A_self_patch_control`。pre_A × A、4 ペア)

除去なしの自己活性置換(`patch = h_aff` そのもの)と、clean(aff)の全候補での差。**記述のみ。減衰量から差し引かない。**

| 指標 | 値 |
|---|---|
| E[V] の差(符号つき平均 = 絶対値の平均) | **+0.0511**(最大 0.0817)。4 ペアすべて同じ向き |
| E[A] の差(符号つき平均) | **−0.0186**(絶対値の平均 0.0186、最大 0.0374) |
| log-lik の全候補の最大差 | 0.443 |
| テンプレート行の log-lik 差 | **0.0**(一致) |
| 全候補での恒等性 | **不成立**(`all_candidates_identity_passed: false`) |
| 自然差に対する比 |E[A] の差| / |自然差| | 平均 0.44、中央値 0.19、最大 1.36 |
| 除去後の差 |abl − clean_aff|(E[A]) | 平均 0.079、最大 0.116 |

ペア別(E[A]。記述のみ。先頭 4 ペアは同じ感情 admiration):

| pair | 自然差 | 除去後の差(abl − clean_aff) | 対照の差(ctrl − clean_aff) | 減衰量 |
|---|---|---|---|---|
| admiration-d1-v3 | 0.058 | −0.116 | −0.005 | −0.004 |
| admiration-d2-v3 | 0.128 | +0.092 | −0.037 | 0.720 |
| admiration-d2-v4 | 0.141 | +0.054 | −0.003 | 0.383 |
| admiration-d3-v1 | 0.021 | −0.055 | −0.029 | (自然差が 0.05 未満で評価せず) |

`necessity_scientific_status["pre_A:A"] = unverified_structural_confound`(`dry_run_check.json`)を確認した。

## 5. pre_A × A の必要性指標の技術的評価

**現在の estimand のままでは、維持できない(構造的交絡が除けない)。**

- 構造的差は、系統的(E[V] は 4 ペアとも同じ向き、E[A] も負の向きが多い)で、ランダムなノイズではない。
- 大きさが、除去の効果と同程度(E[A] の対照の差 0.003〜0.037、除去後の差 0.054〜0.116)。自然差に対する比は最大 1.36。減衰量は「除去の効果」と「置換の設計による差」を区別できない。
- 数値規約(`batch_aligned`)では除けない(構造的な差であり、aligned と legacy で同じ大きさ)。
- 影響範囲は、**必要性の評価だけ**。十分性(α の掃引)・特異性(random・直交)は、各候補の自分の活性に方向を加算する(in-batch の加算)ので、この交絡を受けない。
- 同じ置換の機構(`generation_patch` の replace)を使う過去の必要性の評価にも、同じ構造が当てはまる可能性がある(未確認)。

### 選択肢

| | 内容 | 評価 |
|---|---|---|
| **B(現行・変更なし)** | pre_A × A の必要性は、`unverified_structural_confound` のまま記録のみ。十分性・特異性・topic は通常どおり評価 | 追加の実装・承認が不要。estimand を変えない。**production をすぐ実行できる** |
| A(再設計) | 必要性を「各候補の自分の活性から、その場で部分空間を除去するフック」(行ごとの射影)にする。ゼロ除去が全候補で厳密な恒等になり、構造的交絡が解消する。capture も不要になる | 科学的には最も整合的。ただし **estimand の変更**(仕様の変更)で、実装・CPU 検証・dry-run のやり直し・承認が要る |
| C | pre_A の必要性をテンプレートの候補の行だけで評価 | 候補 1 つの log-lik になり、Gate の定義(81 候補の期待値)と異なる。推奨しない |
| D | 対照を差し引いて補正 | **採用しない**(承認済みの方針。対照と除去の効果は、非線形に相互作用するため、単純な差し引きは妥当でない) |

## 6. 次の手順(あなたの判断)
1. pre_A × A の必要性を、B(未検証のまま production)にするか、A(再設計)にするか。
2. production(`g3_conf_prod_001`)の承認条件の提示(未承認)。見込み: 96 ペアで約 17,900 回の尤度計算 + 約 400 回の capture、約 0.36 秒/回で約 1.8 時間。

## 7. 方針の決定(2026-11-17。あなたの決定)

**選択肢 B を採用する。**

1. pre_A × A の必要性は `unverified_structural_confound` のまま。減衰量は記述値としてのみ保存する。
2. テンプレート行の恒等性の合格を、全候補の恒等性の合格と扱わない。
3. 必要性が未検証のセルについて、Gate の成立・因果的必要性を主張しない。未検証を、合格や効果不存在の判定に変換しない。
4. 十分性・特異性は現行仕様で評価する。結果は探索的で、G2 の `inconclusive` と既存データ再利用の制約を維持する。
5. estimand、選択層、alpha、seed、数値規約、判定基準は変更しない。
6. dry-run の `upstream_runs` が空であることは、既知の記録上の欠落として残す(production では Discovery と G2 の参照・ハッシュが記録される。事前検査で確認済み。`confirmation_production_review.md`)。
7. 再設計案 A は、今後の独立した方法論的課題として記録する(`open_methodological_issues.md`)。今回の実験には混ぜない。
