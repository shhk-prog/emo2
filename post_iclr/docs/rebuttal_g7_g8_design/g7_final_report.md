# G7 最終報告(必要性の再設計: 行ごとの射影除去。探索的解析)

作成: 2026-11-19。対象 run: `g7_qwen_prod_001`(`results/rebuttal/g7_necessity/g7_qwen_prod_001/`)。承認: メッセージ 757466d6(結果の保存と報告書の作成)。
事前登録: `g7_spec.md`。G6 の判定(`sensitivity_not_established`)は変更しない。G7 は探索的な別実験で、`replaces_primary_analysis: false`。

## 1. 結論
- 技術検証: 合格。
- 科学的判定: `inconclusive`。4 構成すべてが `necessity_not_evaluable`(V・A の両軸が `not_evaluable`)。
- これは、必要性が存在しないことを示した結果ではない。事前登録した前提(N-0a: 自然な差が事前固定の期待方向に整列していること)が、eval 側で成立しなかったことの記録である。
- 次段階は G8(独立データでの測定法の検証)。G7 の再実行、Confirmation、G8 の GPU 実行、Git コミットは未承認。

## 2. 実行と技術検証
| 項目 | 結果 |
|---|---|
| 実行状態 | `completed`、error=None |
| 実行時間 | 2026-11-19 05:06:30Z〜05:17:23Z(約 11 分) |
| spec SHA-256 | `2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d`(承認値と完全一致) |
| データ分割 | fit 51 / eval 45(分割ハッシュ `a828ec11…`)。Discovery 96 ペアのみ。Confirmation との重なり 0 |
| λ=0 の恒等性 | 180 チェック(45 ペア × 4 構成)、全 81 候補と ev・ea で最大差 0.0 |
| 部分空間 | L18〜L22 のすべてで階数 2。方向間 cosine は L18 0.919、L19 0.934、L20 0.877、L21 0.893、L22 0.893(fit 51 ペア) |
| 数値規約 | `batch_aligned`、pad_to=320(最大長 307) |

実行環境と承認の記録は `manifest.json` を参照。SLURM 側の実行主体・割当履歴の独立確認は、G6 と同様に本記録では行っていない。

## 3. 科学的判定(Qwen2.5-1.5B-Instruct、Self 課題、eval 45 ペア)
N-0a(自然な差 mean(σ·n))は構成によらず同じ値(同じ eval ペアの clean の差)。

| 軸 | 推定値 | 95% 区間 | N-0a | N-0b 恒等性 | N-0c 非退化 | 軸の判定 |
|---|---|---|---|---|---|---|
| V | +0.0187 | [−0.0055, +0.0454] | 不合格(区間が 0 をまたぐ) | 合格 | 合格 | not_evaluable |
| A | −0.0665 | [−0.0899, −0.0428] | 不合格(事前固定の期待方向と逆) | 合格 | 合格 | not_evaluable |

- N-0a が不成立のため、全構成・両軸で `not_evaluable`。N-1・N-3 は、判定に使わない(`passed=false` は「評価しなかった」ことを意味し、「必要性がない」ことを意味しない)。
- 符号表は事前固定のまま(G6 と同じ)。A 軸が逆向きだったことを理由に、符号は変更していない。
- 参考(解釈は保留): A 軸の自然な差 −0.0665 は、G6 の Discovery 96 での −0.0669 とほぼ同じ。V 軸は、G6(96 ペア)では区間の下限が正だったが、eval 45 ペアでは区間が 0 をまたぐ。標本が約半分になったことの影響は、この実験では分離できない。

## 4. 解釈の制約
- G7 は探索的解析。4 構成の同時評価で、多重性の補正はしない。
- 必要性の estimand を、固定活性の置換から行ごとの射影除去に変更した。従来(RQ2・G3)の値と直接プールしない。
- 既存 192 ペアの内側の分割で、独立な再現ではない。独立な確認は G8。
- `necessity_not_evaluable` は、必要性・情動表現の不存在を意味しない。
- G6 の感度が確立していないため、G7 の結果を「測定法が成立した上での必要性」とは解釈しない。

## 5. 入力の参照範囲の確認(監査事項)
- `numerics.n_checked = 192` は、**192 個のテキスト**の数。Discovery 96 ペア × 2 本(Neutral と Clinical)の長さの検査である。ペア数ではない。
- 検査の対象となったペアは、`split.json` の fit 51 + eval 45 = 96 ペアで、すべて Discovery。Confirmation との重なりは 0(CPU で照合)。`confirmation_used: false` と矛盾しない。
- 入力長の確認(`pad_to=320` の余裕)は、検査結果に応じて基準を変えていない。効果の計算、部分空間の推定、構成の選択には、Discovery の fit・eval だけを使った。
- Confirmation の入力には、アクセスしていない。

## 6. 保存物
`results/rebuttal/g7_necessity/g7_qwen_prod_001/`: `manifest.json`、`run.log`、`summary.json`、`results_table.csv`、`split.json`、`subspace_diagnostics.json`、`identity_check.json`、`numerics.json`、`engine_info.json`。いずれも変更していない。

## 7. 未承認の作業
G7 の再実行、Confirmation、G8 の GPU 実行(G8 のデータ作成・評価を含む)、Git コミット。
