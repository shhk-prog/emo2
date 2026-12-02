# G3 Confirmation: 数値規約と実行計画(2026-11-17)

**提示のみ。コード・config は変更していない。GPU は実行していない。** Confirmation の GPU 実行、追加 run_id、Git コミットは未承認。以下の「承認が必要な項目」を決めていただくまで、実装も始めない。

## 1. なぜ数値規約を決める必要があるか

Confirmation の「必要性」の評価(`evaluate_cell`、`engine.capture` の箇所)は、**Clinical の活性を単独の前向き計算で capture し、その文自身に、部分空間を除去した形で置換する**。G2 の S2 と同じ構造で、bf16 では、置換する活性が(1, T)の前向き計算由来、置換される側が (81, L) のバッチ計算で、丸めの経路が異なる。G2 で実測した大きさ(E[V] で約 0.003〜0.017、最大 0.03)は、減衰の指標が評価される条件(自然差が 0.05 を超える)に対して、無視できない。

| 評価 | 活性の取り方 | 数値規約の影響 |
|---|---|---|
| 十分性(α の掃引) | バッチ内の活性に方向を加算する(in-batch) | capture の不整合は受けない。ただし尤度計算の padding 長で、clean の値がノイズの範囲で動く |
| 特異性(random・直交 対照) | 同上 | 同上 |
| **必要性(部分空間の除去)** | **単独 capture した Clinical の活性を置換** | **S2 と同じ不整合の影響を受ける** |
| 話題統制(topic TVD、prompt_end のみ) | in-batch の注入 | padding 長の影響のみ |

## 2. 提案する数値規約

G2 と同じ `batch_aligned`、`pad_to = 320`。

- **`pad_to = 320` で足りる(読み取りで確認済み)。** G3 で使う全プロンプトの結合列の最大長は、self 311、reader 313、topic 269、pre_V・pre_A の結合列 311。全体の最大 313 < 320。超える入力があれば、実行前に拒否される。
- **適用する箇所:** (a) 置換用の活性の capture(必要性)、(b) すべての尤度計算を `pad_to` に揃える(clean、掃引、対照、topic)。
- **生成段階(pre_V・pre_A)への拡張:** G2 の `batch_aligned` は prompt_end のみを扱った(`generation_patch` は対象外)。Confirmation の 4 セルのうち 2 セル(pre_V×V、pre_A×A)は生成段階なので、`u0_model.py` の整合パスを、生成段階の位置(`prep.pos` の絶対トークン位置、`validate_stage_index_invariance` で全候補に共通)に拡張する。フックの位置・対象は、従来の `generation_patch` と同じ。
- **Discovery との関係(混在の記録):** Discovery の方向・対照・`mu_neu` は、従来の規約(単独 capture の隠れ状態)から推定した。Confirmation は `batch_aligned`。**この混在は、manifest と報告に明記する。** 方向は 96 ペアの平均から推定した量で、ペア単位のノイズ(約 0.01 相当)は平均で薄まる。Discovery を `batch_aligned` でやり直す案は、結果を見た後の再実行になり、選択の分岐になるため、推奨しない。
- **旧 Gate の比較(記述的)との関係:** 旧 Gate の閾値(傾き 0.1 など)は従来の規約で作られた。新旧の絶対値は、ノイズの範囲で直接比較できない。旧 Gate の判定は、記述的な参考として併記するのみ(確認的判定は行わない)。
- **`spec_ref` のハッシュ:** `spec.numerics` の追加で変わる。Confirmation は Discovery の `spec_ref` の一致ではなく、`selected_config.json` と `selected_arrays.npz` のハッシュと split の一致を検証する(`load_discovery`)ので、連携は壊れない。

## 3. 実装の範囲(承認後)

| ファイル | 変更 |
|---|---|
| `scripts/rebuttal/u0_model.py` | 整合パス(`_run`、`capture_for_patch`、`capture_in_batch`)を生成段階の位置に拡張。既存の挙動(`legacy_single`、prompt_end)は変更しない |
| `scripts/rebuttal/g3_independent_gate.py` | `build_engine` に `Numerics.from_spec` を渡す。エンジンと `spec.numerics` の不一致を拒否。`pad_to` の事前検査(全テキスト × 全タスク)。必要性の置換で `capture_for_patch` を使う。`numerics.json`、`engine_info.json` を記録。dry-run に、**恒等性の検査**(自分の活性での置換 = clean、4 ペア × 3 位置)を追加 |
| `configs/rebuttal_g3.yaml` | `spec.numerics: {capture_mode: batch_aligned, pad_to: 320}` |
| テスト | 下記 |

Discovery の動作・出力、既存の `_001`・`g3_disc_prod_001` は変更しない。

## 4. 検証計画

CPU(GPU の前に実施):
1. 回帰: `legacy_single` が従来と同一(既存テストが変更なしで合格)。
2. 合成エンジン: 経路依存のノイズがある偽エンジンで、`legacy_single` は必要性の置換が clean と食い違い、`batch_aligned` では一致する。
3. 拡張の等価性: 生成段階で、新しい整合パス(`pad_to=None`)が、従来の `generation_patch` の経路と(置換・注入の両方で)厳密に一致する。
4. 実モデル(CPU・bf16・Qwen2.5-1.5B-Instruct)で、3 位置 × 数ペア: 自分の活性による置換 = clean(厳密に 0)、従来の単独 capture では非ゼロ。row spread 0。
5. 事前検査: `pad_to` 超過の拒否、エンジンと spec の不一致の拒否。

GPU(個別承認):
- `g3_conf_dry_001`: 4 ペア。4 セルの評価の動作確認と、**恒等性の検査(3 位置)**、所要時間。結果は解釈しない。
- 恒等性が 0 でなければ、production に進まない。

## 5. 実行計画

| 順 | run_id(案) | 内容 | 時間上限(案) | 前提 |
|---|---|---|---|---|
| 0 | (CPU) | 上記の実装・CPU 検証 | — | 本計画の承認 |
| 1 | `g3_conf_dry_001` | Confirmation の dry-run(4 ペア × 4 セル、約 750 回の尤度計算、恒等性の検査) | 00:30:00 | `discovery_run` の設定、個別承認 |
| 2 | `g3_conf_prod_001` | Confirmation の本番(96 ペア × 4 セル、約 18,000 回の尤度計算 + 約 400 回の capture) | 03:00:00(実測 0.35 秒/回で約 1.8 時間の見込み) | 下記の前提すべて、個別承認 |

承認参照の形式は `g3-confirmation-<run_id>-20261117`。環境は iag-03 / NVIDIA H100 NVL(固定済み)。

## 6. production の前提(config に書く値)

| 設定 | 値 | 状態 |
|---|---|---|
| `upstream.discovery_run` | `results/rebuttal/g3_independent_gate/g3_disc_prod_001` | 確定済み(検証済み)。dry-run から必須 |
| `upstream.g2_verdict_path` | `results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json` | 確定済み(C7 の検証済み) |
| `upstream.g2_additional_approval` | 下記の雛形 | **あなたの記録が要る**(G2 が `inconclusive` のため必須) |
| `upstream.p_exploratory_design` | null | null のままなら、探索的 p 値は出さず、区間のみ。**今回は null を推奨**(結果を見る前に設計を固定する必要があるが、確認的でない探索的 p 値は必須でない) |
| `upstream.rq2_causal_pair_ids_file` | null | null のとき、RQ2 の 15 件の感度分析は未実施と記録 |
| `upstream.recalibration_reference_natural_shift` | null | null のとき、recalibration の副次判定は「未評価」 |

### `g2_additional_approval` の雛形(あなたが確認・記入)

```yaml
g2_additional_approval:
  ref: <あなたの承認の参照。メッセージ ID など>
  g3_run_id: g3_conf_prod_001
  source_g2_run_id: g2_qwen_prod_001
  g2_verdict_sha256: d71c99fa7564e50821ba692a7fa4d3d8ccd367fc4a3200150aeedd88876dd53d
  g2_verdict: inconclusive
  constraints_acknowledged: true   # G2 の interpretation_constraints を読んだ上で、あなたが true にする
  recorded_at: <記録の日時(UTC)>
```

`g2_verdict_sha256` は、`g2_verdict.json` の SHA-256(上の値。読み取りで計算済み)。照合できなければ、出力先を作る前に拒否される。**G2 が `inconclusive` のため、G3 の NO_GO を効果不存在の証拠にしない。**

## 7. 承認が必要な項目

1. 本計画(数値規約 `batch_aligned`・`pad_to=320`、生成段階への拡張、Discovery との混在の扱い)。
2. `spec.numerics` を G3 の config に追加すること(`spec_ref` のハッシュが変わる)。
3. dry-run に恒等性の検査を追加すること。
4. `p_exploratory_design`、RQ2 の 15 件、recalibration の基準を、今回は null のままにすること(結果を見る前の固定なので、変えるなら今)。
5. `g2_additional_approval` の記入(あなた)。

承認後に、コード変更 → CPU 検証 → 結果の報告 → `g3_conf_dry_001` の個別承認の情報、の順で進める。
