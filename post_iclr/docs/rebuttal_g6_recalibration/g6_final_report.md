# G6 最終報告(Discovery 完了・P-5 により停止)

作成: 2026-11-18。対象 run: `g6_qwen_disc_002`(Job 127009)。保存先: `results/rebuttal/g6_sensitivity/g6_qwen_disc_002/`。
承認: メッセージ 30f88fa7(結果の採用と本報告書の作成)。

## 1. 結論
- 技術検証: 合格(dry-run 002、Discovery とも)。
- 感度校正の判定: `sensitivity_not_established`(事前登録の規則から導かれる判定。`summary.json` に独立した判定フィールドはない。`scientific_verdict` は `inconclusive`)。両軸を満たす構成は 0 / 12、`selected: null`(P-5)。
- Confirmation、G7、G8 は現行計画では実行しない。閾値・符号表・構成選択は変更しない。
- 技術検証の成功は、測定感度の確立や科学的仮説の検証成功を意味しない。

## 2. 実行の記録
| run | 状態 | 備考 |
|---|---|---|
| `g6_qwen_dry_001` | 完了(履歴) | v2 の spec。pre_A の全候補恒等性が不成立。効果量には使わない |
| `g6_qwen_dry_002` | 完了・合格 | Job 126854。v2.1 の spec。48 チェックの恒等差 0.0 |
| `g6_qwen_disc_001` | 中断 | job 127004。出力先なし。科学的判定なし |
| `g6_qwen_disc_002` | 完了(採用) | Job 127009。約 57 分。承認済みの代替実行(著者本人が承認。原文は下記) |

- `disc_002` の承認: 著者の申告(原文)「著者本人が承認」。run_id は `g6_qwen_disc_002`。承認メッセージの正確な ID は確認できないため付与しない。無承認実行ではない。(別の会話でレビュー側の AI が条件付き承認したとされる記録は、著者の申告とは別の事項として区別する。その原文は未確認。この会話の AI は承認していない。)
- spec SHA-256: `5ef95958c0e24c640c4c9b4e0ae9a80ea342dddb24402d1eda7094eaeb2c01b2`(承認値と一致)。登録ハッシュ `196a36a0…`(12 構成)。
- 恒等性: 24 チェック、最大差 0.0、12 構成すべてで全候補の恒等性が成立。数値規約は `batch_aligned`、`pad_to=320`(最大長 307)。
- SLURM 側の実行主体・割当履歴の独立確認(`sacct`)は未完了。保存物の正常終了と実行来歴の完全な検証は区別する。

## 3. Discovery の軸別結果(Qwen2.5-1.5B-Instruct、Self 課題、96 ペア)
V 軸: P-0a(自然な差)は全構成で成立(+0.020、95% CI 下限 > 0)。

| 構成 | V の P-1 β | V の P-3 Δβ | V 軸 |
|---|---|---|---|
| single-token-prompt_end | +0.001 | +0.003 | 不成功 |
| single-token-pre_V | +1.084 | +0.273 | **成功** |
| single-token-pre_A | −0.200 | −0.058 | 不成功 |
| single-window-prompt_end | +0.005 | +0.002 | 不成功 |
| single-window-pre_V | +1.112 | +0.294 | **成功** |
| single-window-pre_A | +0.977 | +0.257 | **成功** |
| window-token-prompt_end | +0.031 | +0.013 | 不成功 |
| window-token-pre_V | +1.104 | +0.288 | **成功** |
| window-token-pre_A | −0.212 | −0.061 | 不成功 |
| window-window-prompt_end | +0.024 | +0.007 | 不成功 |
| window-window-pre_V | +1.096 | +0.290 | **成功** |
| window-window-pre_A | +0.998 | +0.256 | **成功** |

(95% CI は `summary.json` を参照。成功は P-1・P-3 とも CI 下限 > 0。)

A 軸: 12 / 12 構成で `not_evaluable`。P-0a の自然な差が −0.067(95% CI [−0.084, −0.048])で、事前に固定した期待方向と逆だった。P-0a は前提条件なので、同じ構成の P-1・P-3 の値は判定に使わない。これは効果の不存在を示すものではなく、前提が成立しなかったという記録である。

## 4. 解釈の制約
- V 軸の成功(pre_V の 4 構成と pre_A の層窓 2 構成)は、Discovery のスクリーニングで、補正なし、確認的な証拠ではない。G3 の探索的所見と整合的であるにとどまる。
- `negative_result: true` は事前登録上のゲート不通過で、帰無仮説の支持ではない。`summary.json` の `scientific_verdict` は `inconclusive`。
- 既存 192 ペア内の分割(V1 の discovery 96 / confirmation 96)での較正で、独立な再現ではない。独立な再現は G8 に委ねるが、現行計画では進めない。
- 測定空間は VA-81。G5(VAD-729)・G2・G3 の値と絶対値を直接比較しない。1 モデル・1 課題のみ。

## 5. Confirmation の入力の参照(開示)
数値規約の検査(`numerics.n_checked=192`)に、Confirmation の 96 ペアの入力が含まれた。評価・統計・構成選択・閾値の変更には使っていない。検査結果に応じた基準の変更もない。分割検証上の制約として記録する。判定は無効としない。

## 6. 保存物の整合性
- `identity_check.json` の `note` は、dry-run 002 の時点では v2 の旧文言だった。コードの説明文を修正済み(本実行の `note` は v2.1 の記述)。dry-run 002 の保存物は変更していない。
- 既存の保存物、spec、判定基準は変更していない。

## 7. 未承認の作業
Confirmation、G7、G8、追加の GPU 実行、再実行、Git コミット。

## 訂正記録: Confirmation の入力の参照の開示について(2026-11-19、AI の誤認の訂正。G7 本番の監査事項への対応で発見)

- **訂正する記述**: 本書(および `g6_final_report.md` §5)にある「`numerics.n_checked=192` は、数値規約の検査に Confirmation の 96 ペアの入力も含まれたことを示す」。
- **正しい事実**: `n_checked=192` は、**テキストの数**である。`g6_qwen_disc_002` の評価対象は Discovery 96 ペアだけで、1 ペアにつき Neutral と Clinical の 2 本、計 96 × 2 = 192 本を検査した(コード: `g6_sensitivity.py` の `items` は `rows`(Discovery)の 2 本ずつ)。dry-run `g6_qwen_dry_001` の `n_checked=16` も、Discovery の先頭 8 ペア × 2 本に一致する。**Confirmation の入力は、数値検査にも使われていない。**
- **経緯**: 上記の「Confirmation の入力を参照した」という開示は、AI が `n_checked=192` を「ペア数」と取り違えた誤認で、事実ではなかった。G7 の本番(`g7_qwen_prod_001`)で同じ値 192 が出たため、`split.json`(fit 51 + eval 45 = 96 ペア、すべて Discovery、Confirmation との重なり 0)と照合して発見した。
- **影響**: G6 の判定(`sensitivity_not_established`)、分割検証上の制約としての「Confirmation の入力の参照」の記載は、事実に基づかないため取り消す。G6 の Confirmation は、数値検査を含め、使われていない。G6 の保存物・spec・判定基準は変更していない。上の過去の記述は、記録として残す(書き換えない)。
