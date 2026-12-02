# G6 実験計画書 v2.1(pre_A の row-wise 置換。2026-11-18 の改訂。v2 は置き換えず、差分を記録する)

**状態: 実装・CPU 検証まで承認。GPU の dry-run 002、Discovery、Confirmation、Git コミットは未承認。** G6 の効果量を見ずに改訂した(dry-run 001 は効果を保存していない)。

## 変更点(これだけ。他は v2 のまま)
| 項目 | v2 | v2.1 |
|---|---|---|
| pre_A の置換の状態 | テンプレート候補(V=5)の状態を、81 行すべてに複製して置換(`template_row`) | **候補ごとの状態**: 候補 r の行に、同じ候補 r の Clinical の状態を置換(`row_wise`) |
| pre_A の P-0b(恒等性)の判定 | テンプレート行だけ(全候補では不成立) | **全 81 候補**で clean と厳密に 0.0 |
| prompt_end・pre_V | 同一 | **同一**(行間で状態が同じなので、row-wise もテンプレート行の置換と一致する。テストで固定) |
| 参考値の全層置換(pre_A) | テンプレート行を複製 | row-wise(同じ理由) |
| spec のハッシュ | `5676f744b963c9131df2b8cadfe3302b81abde70f116b545d8962b37f91d1d4d`(dry-run 001) | `5ef95958c0e24c640c4c9b4e0ae9a80ea342dddb24402d1eda7094eaeb2c01b2` |

## 推定対象(estimand)の違い(解釈上の制約)
- prompt_end・pre_V: 「Neutral の位置・層の状態を、Clinical の同じ位置・層の状態に置換する」(全候補で同じ状態)。
- **pre_A(v2.1)**: 「Neutral の各候補の継続(V の値を含む)が、同じ候補の継続での Clinical の状態を受け取る」。候補ごとに別の状態を使うので、prompt_end・pre_V と推定対象の意味が同じではない。位置・スパンの比較(辞書式の優先順位での選択)は、この違いを含めて解釈する。
- row-wise 置換でも、位置固有の情動因果表現が証明されるわけではない(G6 は感度の較正)。

## 検証(CPU)
- 合成 LM: 全 12 構成で恒等差 0.0(pre_A は全候補)。旧仕様(`template_row`)との同値性: prompt_end・pre_V の 8 構成の結果は、旧仕様と完全に同一。pre_A の 4 構成だけが変わる。
- 小さな実 torch モデル: pre_A の row-wise の自己置換が全 81 候補でビット一致。prompt_end・pre_V は row-wise = テンプレート行の置換(ビット一致)。
- 実モデル CPU(bf16、Qwen2.5-1.5B-Instruct): `evidence/verify_g6_row_wise_real_cpu_output.txt`。

## 計算量・メモリ(row-wise の追加分)
pre_A の donor 状態: 81 行 × 構成の層 5 × 8 トークン × 1,536 × 4 B ≈ 20 MB/ペア(Clinical と Neutral)。参考値の全層置換(最後のトークン)は約 14 MB/ペア。96 ペアで合計 約 5 GB の CPU メモリ(GPU には載せない)。

## 実モデル CPU の結果(bf16、先頭 Discovery の 2 ペア。2026-11-18)
- pre_A の 4 構成の自己置換: 全 81 候補で恒等差 **0.0**(basis: all_candidates)。
- prompt_end・pre_V(単一トークン、窓×スパン): row-wise の置換は、テンプレート行の置換と log-lik が**ビット一致**(差 0.0)。
- pre_A: row-wise は旧方式(テンプレート複製)と log-lik が最大 0.34 異なる(推定対象が違う)。この 1 ペアの変位は検証用の出力で、効果量の評価・構成の選択には使わない。
