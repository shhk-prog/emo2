# Walkthrough: G2 案 C(バッチ整合 capture)の実装と CPU 検証(2026-11-17)

GPU 実行、τ の固定、G2 production、Git コミットは行っていない。既存の `likelihood.py`、結果、未コミットの変更は変更していない。G3・G5 は変更していない。

## 変更したファイル

| ファイル | 内容 |
|---|---|
| `scripts/rebuttal/u0_model.py` | `Numerics`(`legacy_single` / `batch_aligned`、`pad_to`)、`build_joint_batch`、`score_candidates_padded`(固定長の尤度計算。`pad_to=None` で `likelihood.py` と一致)、`HFEngine.capture_in_batch` / `capture_for_patch` / `validate_numerics` / `_run_aligned`、`model_info` に numerics と attn 実装 |
| `scripts/rebuttal/u0_synthetic.py` | `single_capture_noise`(経路依存の擾乱)、`capture_for_patch`、`validate_numerics` |
| `scripts/rebuttal/g2_positive_control.py` | 置換用の capture を `capture_for_patch` に切り替え。エンジンと `spec.numerics` の一致を強制(不一致は拒否)。`pad_to` の事前検査。`numerics.json`、`engine_info.json` を出力。`s2_check.json` に numerics を記録 |
| `configs/rebuttal_g2.yaml` | `spec.numerics: {capture_mode: batch_aligned, pad_to: 320}`(`spec_ref` のハッシュが変わる) |
| `tests/test_u0_model.py`、`tests/test_g2_positive_control.py` | 新規 18 件(U0 モデル 8、G2 5 など) |

`pad_to = 320`: 全 192 ペアの結合列(self と reader、Clinical と Neutral)の最大長 313 を、32 の倍数に切り上げた値。トークン長のみから決め、効果量は見ていない。

## パディング長の診断(承認項目 3)

CPU・Qwen2.5-1.5B-Instruct、1 ペア(81 候補のバッチ)。`evidence/pad_diag.*`。

| 確認 | 結果 |
|---|---|
| attention 実装 | sdpa |
| 候補の開始位置 | 全 81 候補で同一(206)。`prep.pos` = 205 は、その 1 つ前 |
| padding の token ID を変える(同じ形状) | logits の差 **0**(padding の内容は実位置に影響しない) |
| position_ids を明示(arange) | 差 **0**(既定も arange 相当) |
| attention_mask なし | 差 **0**(右詰めなので、因果的な実位置には無関係) |
| 同じ入力・同じ形状の 2 回目 | 差 **0**(決定的) |
| 長さを変える(218 → 258) | fp32: logits 差 7e-5(第 1 層から 1e-6)。**bf16: 0.75**(第 1 層で 4.7e-2、層を重ねて拡大) |

結論: 原因は、**前向き計算の長さ(形状)で選ばれる演算経路による丸めの違い**。実位置への情報の漏れ、位置のずれ、mask の不備ではない。bf16 では第 1 層から差が出て、層を重ねて増幅する。fp32 では 1e-6 に消える。

## 検証結果

### CPU テスト(モック)
- 全体 `pytest -q`: **642 passed、3 deselected**(開始時 629 + 13)。
- 新規 27 ファイルの `ruff check` / `ruff format --check`: 合格。
- カバレッジ(新規コード): u0_model 90%、g2 90%、u0_synthetic 96%。他は変更なし(82% 以上を維持)。

### 実モデル CPU(bf16、4 ペア、`evidence/verify_aligned_real_cpu.*`)
| 確認 | 結果 |
|---|---|
| (1) `pad_to=None` の新しい尤度計算 vs `likelihood.py` | log-lik の最大差 **0.0**(置換あり・なし) |
| (2) S2 − clean | **batch_aligned: 厳密に 0**(E[V]、E[A]、log-lik すべて)。**legacy_single: E[V] で 3.0e-3〜1.0e-2**(GPU の観測と同じ規模) |
| (3) capture の行間の差(81 行) | **0.0**(8 回の capture すべて) |
| (4) P1 シフト(P1 − clean)の新旧差 | E[V] で 1e-3〜2.8e-2(4 ペア)。P1 のシフト自体(0.003〜0.025)と同程度 |
| (5) clean の新旧差 | E[V] で 5e-3〜2.1e-2。**直接プールしない**根拠 |

(4) の解釈: この 4 ペアでは、P1 のシフトの大きさが bf16 の形状依存ノイズ(0.01〜0.02)と同程度。dry-run や 4 ペアでは estimand の有意性は判断できない。58 ペアの集計(Δβ とその区間)で評価する。

## estimand が変わらないことの確認
- 置換の定義(どの活性を、どこへ)は変更なし。層 14、`prompt_end`、POST_MLP_RESID、1 token。コードの diff で `prep.pos`、`hook_point`、`layer` の扱いは従来と同一。
- 数学的には同じ量(右詰めのパディングは、因果的な実位置に影響しない。padding の内容を変えても差 0)。変わるのは丸めの経路だけ。
- 数値は旧実装と一致しない(上の (4)(5))ので、新旧は直接プールしない。

## 残る項目(あなたの判断・承認が要る)
- 再 dry-run(GPU): 3 環境(H100 = iag-02、H100 NVL = iag-03、H200)で、run_id ごとに個別承認。
- P1 の GPU 結果の確認は、G-N2 の基準を事前に固定した後。
- τ は未固定。再 dry-run の後に、(a) 同一環境内の S2 の誤差(期待は 0)、(b) 環境間の clean の差を別々に示して、方針を提案する。
