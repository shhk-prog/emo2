# G3 Discovery production の記録: `g3_disc_prod_001`(2026-11-17 確認)

読み取りだけで確認した。GPU は私は実行していない(あなたが iag-03 で手動実行)。これが G3 Discovery の正式な実験記録。

## 1. 実行の事実

| 項目 | 値 |
|---|---|
| run_id / run_kind / phase | `g3_disc_prod_001` / production / discovery |
| 承認参照 | `g3-discovery-g3_disc_prod_001-20261117` |
| 開始・終了(UTC) | 2026-11-16 20:37:04 〜 20:38:50 |
| **実測所要時間** | **約 1 分 46 秒**(隠れ状態の取得 74 秒、検査・層選択・書き出し 32 秒)。上限 30 分に対して十分短い |
| 環境 | iag-03、NVIDIA H100 NVL(UUID `5a40f41e…`)、ドライバ 580.159.04、torch 2.14.0+cu130。SLURM ジョブ 126170 |
| environment_pin | 固定(iag-03 / NVIDIA H100 NVL)と観測値が一致 |
| seed | split 20261117、control 1117、bootstrap 42 |
| selection_protocol | 8-fold(leave-one-emotion-out)、standardize、alphas [1, 10, 100, 1000, 10000]、lowest_layer(config の固定値のまま) |
| コード | git `bb1560c`。`likelihood.py` `0103909c…`、`u0_model.py` `8e9fac18…`(G2 と同じ)、`g3_independent_gate.py` `523d28f7…`(実行時のファイルと一致) |
| 警告・異常 | `run.log` に例外・警告の記録なし(`finish status=completed error=None`)。端末の標準出力の警告は、保存物からは確認できない |

## 2. 完了状態と整合性

| 確認 | 結果 |
|---|---|
| manifest | `completed` / `success`、`negative_result_saved: true`、スキーマ検証 OK |
| 保護(既存結果・キャッシュ) | 変化なし(メタデータのみの変化 0、内容不一致 0、未検証 0) |
| 保存物のハッシュ | `outputs_sha256`(8 ファイル)と `manifest.start.json` が実ファイルと一致 |
| 科学的判定 | `inconclusive`(Discovery は選択のみ。評価は Confirmation) |
| 分割 | **`_001` の `split.json` と全項目が一致**。Discovery 96、Confirmation 96、交差 0(各感情 12 ペア)。`prior_usage.json` も `_001` と一致 |
| 隠れ状態の入力 | `discovery_hidden.npz` の pair_ids 96 件は、Discovery の 96 ペアと完全に一致(ソート済み)。**Confirmation の pair は 1 件も含まれない** |
| 有限性 | `hidden_finite_check.json`: ok、検査値 24,772,800 個、NaN 0、inf 0(Reader 予測 V・A の 96 個ずつも有限)。`discovery_hidden.npz` の全浮動小数配列を再検査して、全て有限 |
| 形状 | 3 位置 × {aff, neu} がそれぞれ (96, 28, 1536)(float32)、`y_v`・`y_a` が (96,) |

## 3. 6 セルの選択結果(記述的)

pooled out-of-fold R²(全 fold の予測を集めた R²。8 分割 = 1 感情ずつ除く)。**選択に使った記述的な指標で、独立した汎化性能の証拠ではない**(alpha と層を同じ out-of-fold R² の最大で選ぶため、選択に対して楽観的)。

| セル | 選択層 | 相対深度 | alpha | pooled OOF R² | 次点の層(R²) | 最大 − 次点 | R²>0 の層数 |
|---|---|---|---|---|---|---|---|
| prompt_end : V | 20 | 0.741 | 10 | 0.5742 | 21(0.4915) | 0.0826 | 25 / 28 |
| prompt_end : A | 20 | 0.741 | 100 | 0.4405 | 24(0.4323) | 0.0082 | 28 / 28 |
| pre_V : V | 21 | 0.778 | 1000 | 0.7551 | 24(0.7527) | 0.0024 | 20 / 28 |
| pre_V : A * | 20 | 0.741 | 100 | 0.8025 | 21(0.7885) | 0.0139 | 28 / 28 |
| pre_A : V * | 26 | 0.963 | 10 | 0.5869 | 25(0.5677) | 0.0192 | 24 / 28 |
| pre_A : A | 26 | 0.963 | 1000 | 0.9364 | 25(0.9361) | 0.0003 | 28 / 28 |

`*` は仕様上の評価対象外のセル(Confirmation で評価するのは prompt_end×{V, A}、pre_V×V、pre_A×A の 4 セル)。選択は 6 セルすべてで行われ、記録されている。

読み方の注意:
- **次点との差が小さい**セルがある(pre_A:A は 0.0003、pre_V:V は 0.0024、prompt_end:A は 0.0082)。選択層は、R² の山が平らなところの 1 点で、鋭く決まった層ではない。選択は固定済みで、見直さない。
- alpha はどのセルも格子の端(1、10000)ではない。
- 目的変数(Reader 予測)の分散が小さい(V: 5.089〜5.307、SD 0.052、A: 4.983〜5.395、SD 0.076)。R² は、この小さな範囲の変動の説明率。
- 後ろの位置(pre_A、相対深度 0.963)の R² が高い。位置 pre_A は生成段階で、出力に近い層の表現を使っている可能性がある。デコード性能が高いことは、因果的に有効であることを意味しない。

## 4. 成果物の整合

| 確認 | 結果 |
|---|---|
| `discovery_table.csv` | 168 行(6 セル × 28 層)。各セルの層と R² が `selected_config.json` と一致(最大差 0)。`selected` は各セルで 1 行 |
| 選択層 | 各セルで R² の最大の層(同点規則 `lowest_layer` と整合) |
| **R² の独立再計算** | 保存された隠れ状態と y から、168 セル全部の pooled OOF R² を再計算 → 保存値との最大差 **2.7e-15**。選択層・alpha の不一致 **なし** |
| `selected_arrays.npz` | ハッシュが `selected_config.json` と manifest の記録に一致。全配列が有限。方向 d のノルム 1、対照(random・直交 各 5 本)のノルム 1、直交対照は d と直交(1e-14 台)。`mu_neu` は、選択層の neu の平均と一致 |
| `selected_config.json` | split のハッシュ(Discovery・Confirmation)、selection_protocol、seed、`interpretation_constraints` を記録 |

## 5. 解釈の制限(記録に残す)

- 192 ペアのすべてが、再構成した過去の分割(RQ1・RQ3)のどれかに使われている。独立性は「新しい部位選択の手続き」に限り、「データが新しい」とは主張しない。
- `pre_V`・`pre_A`・相対深度 0.65 は RQ2 が全ペアで選んだ位置で、確認的な独立証拠ではない。
- 方向・`mu_neu` は、従来の数値規約(単独 capture)の隠れ状態から推定した(G2 の `batch_aligned` は適用していない。Confirmation での扱いは `confirmation_plan.md`)。
- Discovery の結果は、Confirmation の設計・基準を変える根拠に使わない。
