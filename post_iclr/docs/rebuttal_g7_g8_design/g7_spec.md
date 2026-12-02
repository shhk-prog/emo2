# G7 仕様・事前登録(必要性の再設計: 行ごとの射影除去。案 A)

承認: メッセージ 0c7af2c6(案 A の採用、5 項目の決定、G7 の仕様確定・実装・CPU 検証まで)。
実装: `scripts/rebuttal/g7_necessity.py`、`configs/rebuttal_g7.yaml`、`tests/test_g7_necessity.py`。
**この文書と config の spec の値は、結果を見て変更しない。** G7 は探索的解析で、G6 の判定(`sensitivity_not_established`)を置き換えない別実験(別 run_id、`replaces_primary_analysis: false`)。

## 1. 問い
pre_A の位置で、Clinical の出力に対する情動部分空間(d_V、d_A)の必要性を、構造的交絡なしに測れるか。従来(RQ2・G3)は、固定の活性を全候補に置換していたため、除去なしの自己活性置換でも全候補で clean と一致せず、必要性の指標に構造的な差が混ざっていた(`open_methodological_issues.md` の M1)。

## 2. 介入(案 A)
各候補(行)が自分の活性から計算する射影除去 `h' = h − λ·QQᵀ(h − μ_neu)` を、構成の層・トークンに適用する(フック内で float32 計算し、元の dtype に戻す)。
- λ=0 は全 81 候補で厳密な恒等(ビット一致)。**除去率 0 で恒等であることを、実行前の停止条件にする(N-0b)。**
- 主解析は λ=1。λ の掃引(用量反応)は行わない。
- 対象: pre_A の 4 構成(層条件 {単一 L20、窓 L18〜L22} × スパン条件 {単一トークン、終点整列窓 8 トークン})。層・スパンは G6 と同じ。prompt_end・pre_V は主対象外(全行が同じ活性なので、数学的には従来と同じ)。
- **estimand の変更**: pre_A の必要性の定義が変わる。従来の値と直接プールしない。

## 3. 推定データと評価データの分離(情報漏洩の禁止)
- 使うデータは Discovery 96 ペアだけ。**Confirmation 96 ペアは使わない**(実装でも、含まれれば停止する)。
- 分割は決定的: 感情ごとに pair_id を辞書順に並べ、交互に fit・eval に割り当てる(fit から)。結果は fit 51 / eval 45(訂正。当初は 48 / 48 と記載。§9 の訂正履歴を参照)。分割のハッシュを `split.json` に保存する。
- 部分空間 Q(d_V、d_A の ridge 方向の直交基底、階数 2)と μ_neu は **fit 側だけ**で推定する。ラベルは各テキストの clean の期待値 E[V]、E[A](pre_A、Self 課題)。ridge の alpha は 1.0 に固定(選択しない)。層ごとに 1 つ(終点トークンのテンプレート行の状態から)。窓の全トークンに同じ Q・μ を適用する。
- 評価(除去・ランダム対照・統計)は **eval 側だけ**。fit と eval のペアが重なれば停止する。

## 4. 判定基準(必要性専用。軸ごと、構成ごと。ペア単位のブートストラップ、n_boot=1000、seed=42、95% 区間)
記号: σ_i は事前固定の符号表(G6 と同じ `AIPSY_EXPECTED_DIRECTION` v1.0.0。**G6 で A 軸の自然な差が期待方向と逆だったことを理由に変更しない。ペアごとの観測された符号での反転も禁止**)。
- 自然な差 n_i = E[clean Clinical] − E[clean Neutral]。
- 除去による変位 r_i = E[clean Clinical] − E[除去後 Clinical]。
- **介入量(中立側への移動)ν_i = σ_i · r_i**。正なら、除去が出力を期待された情動方向と逆(中立側)へ動かした。
- ランダム対照: 同次元(階数 2)のランダム部分空間、同じ μ、k=5(seed 42+k+1000×層)。ν_rand,i は k 本の平均。Δν_i = ν_i − ν_rand,i。

| 基準 | 内容 | 合格 |
|---|---|---|
| N-0a 自然な差 | aligned_natural = mean(σ·n) | 95% 区間の下限 > 0 |
| N-0b 恒等性 | λ=0 の全 81 候補・ev・ea の差(eval 全ペア) | 厳密に 0.0(緩めない) |
| N-0c 非退化 | Σ r_i² | > 0 |
| N-1 必要性 | mean(ν) | 95% 区間の下限 > 0 |
| N-3 特異性 | mean(Δν) | 95% 区間の下限 > 0 |

- 軸の判定: N-0a か N-0c が不成立なら `not_evaluable`(効果の不存在とは解釈しない)。成立したうえで、N-0b・N-1・N-3 がすべて合格なら `success`、それ以外は `not_success`。
- 構成の判定: V・A の両軸が `success` なら `necessity_supported_exploratory`。両軸 `not_evaluable` なら `necessity_not_evaluable`。それ以外は `necessity_not_established`。軸限定の成功は `axis_limited_success` に記録する。
- 構成の選択・Confirmation は行わない。多重性の補正はしない(4 構成の同時評価。p 値・Holm は使わない)。
- 記述のみ(判定に使わない): 減衰率 mean(ν)/mean(σ·n)、ランダム対照の平均、部分空間の階数と cos(d_V, d_A)。

## 5. 予想される制約(結果を見る前の記録)
- G6 では、Discovery 96 ペアで A 軸の自然な差が事前固定の符号と逆だった。G7 の eval 側(同じ Discovery の半分)でも、A 軸は N-0a が成立せず `not_evaluable` になる可能性が高い。これは符号表を変える理由にならない。
- 必要性の主張は、探索的な所見にとどまる。独立な確認は G8 に委ねる。G6 の感度が確立していないため、G7 の結果を「測定法が成立した上での必要性」とは解釈しない。

## 6. 検証と実行の手順
1. CPU 検証(合成エンジン、小さな torch モデル、実モデル CPU): 承認済み。
2. dry-run(GPU): 未承認。コマンドは著者が手動で実行する(承認範囲は run_id・spec ハッシュ・時間上限・回数で別途判断)。
3. 本番(GPU): 未承認。


## Spec SHA-256（記録の補完）

`2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d`

CPU検証記録・テスト固定値と一致。実験仕様・判定基準は変更しない。

## 9. 訂正履歴(事前登録の記述の訂正。実験仕様は変更していない)

### 2026-11-19(承認メッセージ 3b91dbb9): 分割の件数の記述の訂正
- **訂正した記述**: 本書 §3 の「結果は fit 48 / eval 48」、`configs/rebuttal_g7.yaml` のコメント「dry-run は先頭 12 ペア(fit 6 / eval 6)」。
- **訂正後**: Discovery 96 ペアは fit 51 / eval 45、dry-run の先頭 12 ペアは fit 7 / eval 5。
- **原因**: 分割規則(感情ごとに pair_id を辞書順に並べ、交互に fit・eval に割り当てる。fit から)は変更していない。Discovery の感情別の件数が均等でなく、奇数のカテゴリでは fit が 1 件多くなる。件数(Discovery): admiration 12、amazement 11、ecstasy 9、grief 7、loathing 15、rage 14、terror 13、vigilance 15。奇数のカテゴリは amazement・ecstasy・grief・loathing・terror・vigilance の 6 つで、各カテゴリで fit が eval より 1 件多い。したがって fit − eval = 6 となり、fit = 48 + 3 = 51、eval = 48 − 3 = 45 になる。
- **確認(CPU のみ。2026-11-19)**: 実装 `split_fit_eval` で 96 ペア全体を分割し、規則を独立に書き直した実装と一致することを確認した。fit 51 / eval 45、重複 0、全ペアを被覆、Confirmation との重なり 0。感情別の (件数, fit, eval): admiration (12, 6, 6)、amazement (11, 6, 5)、ecstasy (9, 5, 4)、grief (7, 4, 3)、loathing (15, 8, 7)、rage (14, 7, 7)、terror (13, 7, 6)、vigilance (15, 8, 7)。
- **変更していないもの**: 分割アルゴリズム、データ、spec の値(spec SHA-256 は `2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d` のまま)、判定基準、符号表。データの再配分は行わない(48/48 に合わせるためだけの変更はしない)。
- **config ファイルのバイト列のハッシュ**: コメントの訂正により、config ファイル自体の SHA-256 が `5793ad3b…436476a`(dry-run `g7_qwen_dry_001` の manifest の記録)から変わった。spec の正規化ハッシュは不変。
- **関連する記述(この訂正では未変更)**: `scripts/rebuttal/g7_necessity.py` の `INTERPRETATION_CONSTRAINTS` の文言に「48/48」が残っている(production の `summary.json` に出力される)。dry-run の `timing_check.json` の項目名 `production_48_eval_pairs_4_configs` と本番時間の見積り(約 8 分 20 秒)は、eval 48 ペアの仮定による外挿で、実際は eval 45 ペア。いずれも、コードの修正の承認が出るまで変更しない。

### 2026-11-19(承認メッセージ d74a0179): `INTERPRETATION_CONSTRAINTS` の文言の訂正と、spec ハッシュの表記の訂正
- **文言の訂正**: `scripts/rebuttal/g7_necessity.py` の `INTERPRETATION_CONSTRAINTS` の 3 つ目の文言から「Discovery 96 を 48/48 に分割」を削除し、次の文言にした。「Discovery 96ペアを、事前固定した感情カテゴリ別・pair_id順の交互割当規則により、fit 51ペア / eval 45ペアに分割した。Confirmation は使用していない。」(残りの文言は不変。)
- **コードの diff**: 上記の文字列のみ(計算処理・分割規則・判定基準・spec の値は不変)。変更前のスクリプトの SHA-256 は `2b2c2af85a24fa30e7e2545b5ac018a149e03bd573df9ab40910eee8f48f8979`、変更後は `19f610b8e6bffa4845b15f7c04e6b2d347ab391450fee12b2a2a728de76f06a2`。config ファイル(コメント訂正後)の SHA-256 は `84190149b1c193f7ba3fcbe509203b935d87aa6d1a4158eae7500f7bc70d407f`。
- **検証**: `tests/test_g7_necessity.py` と `tests/test_future_e1.py` を含む 44 件が合格、`ruff check`・`ruff format --check` が合格。E1・E2 が固定している共有ファイルの SHA-256 は不変。
- **spec ハッシュの表記の訂正(完全な 64 文字で照合)**: 正しい spec SHA-256 は `2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d`。本書 §9・`docs/decision_log.md`・`walkthrough.md` に、省略形として `2216143c…fd972d` と誤記していた(末尾が `fd972d` ではなく `fd961d`)。完全なハッシュに置き換えた。spec の値は変更しておらず、`manifest` の `spec_ref`、config の正規化ハッシュ、tests の固定値のいずれも `…fd961d` で一致する。
- **所要時間の補足(既存の推定値は変更しない)**: dry-run `timing_check.json` の本番見込み 500.14 秒(約 8 分 20 秒)は eval 48 ペアの仮定による外挿で、項目名は `production_48_eval_pairs_4_configs`。eval 45 ペアに換算すると 500.14 × 45 / 48 ≈ 468.9 秒(約 7 分 49 秒)。実測ではなく外挿である。保存済みの `timing_check.json` は変更していない。
