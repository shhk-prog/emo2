# G3 Confirmation の実装記録(2026-11-17)

承認(数値規約 `batch_aligned`・`pad_to=320`、生成段階への拡張、`spec.numerics`、恒等性の検査、3 設定は null、G2 `inconclusive` からの探索的な継続)に基づく実装と CPU 検証。**GPU は実行していない。Discovery は再計算・再選択していない。**

## 1. 変更したファイル

| ファイル | 内容 |
|---|---|
| `scripts/rebuttal/u0_model.py` | 整合パス(`_run`、`capture_for_patch`、`capture_in_batch`)を生成段階(pre_V、pre_A)に拡張。生成段階の capture は**中立テンプレート(V=5、A=5。候補 40 番)の行**。`pad_to` 超過は、位置の検査(`validate_numerics`)で課題ごとの候補集合により拒否(切り詰めない)。`pre_A` の行間の差は別に記録 |
| `scripts/rebuttal/g3_independent_gate.py` | `numerics_for_phase`(Discovery は従来の規約で固定、Confirmation だけ `spec.numerics`)。エンジンと規約の不一致を拒否。`pad_to` の事前検査(全テキスト × self・topic)。必要性の置換で `capture_for_patch`。`identity_check`(dry-run は全ペア、production は評価の前に先頭 2 ペア。失敗なら評価に進まず停止)。`numerics.json`、`identity_check.json`、`engine_info.json` を出力。summary に numerics と恒等性の結果 |
| `configs/rebuttal_g3.yaml` | `spec.numerics`、`experiment.identity_check_n_pairs`、`upstream.discovery_run`、`g2_verdict_path`、`g2_additional_approval`(記録) |
| テスト | `test_u0_model.py`(+5)、`test_g3_independent_gate.py`(+8) |

## 2. `spec_ref` のハッシュ(`spec.numerics` の追加前後)

| | SHA-256 |
|---|---|
| 追加前(Discovery `g3_disc_prod_001` が記録した値) | `25b4959e532f5899c7d6d62a87509eabe45e6f171aca3ac1d3fb3a817f259ed7` |
| 追加後(Confirmation) | `3f1773983fdfd7fd9cfa5fd023add14ab650ff1535e91be7f55b3257ad2cceae` |

`numerics` を除いた config の `spec` ハッシュが、Discovery の記録値と一致する(spec の変更は `numerics` の追加だけ)。Confirmation は `numerics.json` に両方のハッシュと、`mixed_numerics: true`(Discovery は `legacy_single`、Confirmation は `batch_aligned`)を記録する。

## 3. `g2_additional_approval`(config に記録)

| 項目 | 値 |
|---|---|
| ref | `g3-confirmation-after-g2-inconclusive-20261117` |
| g3_run_id / source_g2_run_id | `g3_conf_prod_001` / `g2_qwen_prod_001` |
| g2_verdict_sha256 | `d71c99fa7564e50821ba692a7fa4d3d8ccd367fc4a3200150aeedd88876dd53d`(実ファイルから取得。テストで実ファイルと照合) |
| g2_verdict、constraints_acknowledged | `inconclusive`、`true` |
| scope | `exploratory_continuation` |
| 明記した制約 | G2 は `inconclusive`(method_unvalidated)で、G2・G3 の NO_GO を効果不存在の証拠にしない。既存データ(192 ペアは全て過去の分析に使用)の再利用による独立性の限界。pre_V・pre_A・相対深度 0.65 は RQ2 が全ペアで選んだ位置。旧 Gate は記述的で、探索的 p 値は第一種の誤りを制御しない。Discovery(legacy_single)と Confirmation(batch_aligned)の数値規約の相違 |

`check_g3_production`(C7 の検証と照合)が、実ファイルで通ることをテストで確認した。別の run_id に流用すると拒否される。

## 4. CPU 検証の結果

### モック・合成(`pytest`)
- 全体 **689 passed**(1 skipped は JP 側の別作業のテスト)、3 deselected。新規ファイルの ruff は合格。
- 新規テスト 13 件: 整合パスと従来の generation_patch 経路の等価性、生成段階の S2、テンプレート行の capture、`pad_to` 超過の拒否、恒等性の検査(3 位置、legacy は不合格)、dry-run の記録、**恒等性が壊れた production が評価に進まず停止**、エンジンと規約の不一致の拒否(両 phase)、`spec_ref` ハッシュ、`g2_additional_approval` の照合。

### 実モデル(Qwen2.5-1.5B-Instruct、bf16、CPU、3 ペア。`evidence/verify_confirmation_numerics_real_cpu.*`)

| 確認 | 結果 |
|---|---|
| (A) `pad_to=320` | Confirmation 96 ペア × {self, topic}: 最大 311。全 192 ペア × {self, reader, topic}: 最大 313。足りる |
| (B) 整合パス(`pad_to=None`)と従来の generation_patch の経路(pre_V、pre_A × 置換なし・置換・注入) | log-lik の最大差 **0.0**(ビット一致) |
| (C) prompt_end の自己活性置換 = clean | **aligned: 0(全候補、6 件)**。legacy: log-lik で最大 0.029、E[V] で最大 0.0055 |
| (C) pre_V | aligned: 0。legacy も 0(この CPU・3 ペアでは。GPU の挙動は dry-run で確認する) |
| (C) pre_A(テンプレートの行) | aligned: **0**。legacy も 0 |
| (D) capture の行間の差 | prompt_end・pre_V: **0.0**(19 回)。pre_A: 9.0(設計の性質。別に記録) |
| (E) pre_A の置換用活性(バッチ内 vs 従来のテンプレート単独 capture) | 最大差 1.0(活性のスケール 160。bf16 の最小単位の差) |

## 5. 設計上の重要な発見(pre_A)

**pre_A の位置は V の値の後ろなので、81 候補で活性が異なる**(因果的な言語モデルの性質)。Confirmation の必要性の評価(RQ2・RQ1 以来の設計)は、中立テンプレートの 1 つの活性を、全候補に置換する。

- 結果として、**自己活性の置換(除去なし)でも、テンプレート以外の候補は clean と一致しない。** 実モデルで、E[V] が最大 0.082、E[A] が最大 0.033、log-lik が最大 0.60 動いた。**aligned と legacy で同じ大きさ**(数値誤差ではなく、設計による構造的な差)。
- 恒等性の検査は、pre_A ではテンプレートの行で行う(そこでは厳密に一致する)。全候補の差は記録のみで、合否には使わない。
- **影響:** `pre_A × A` セルの必要性(減衰)の指標は、自然差が 0.05 を超える場合に評価されるが、この構造的な差(E[A] で 0.003〜0.033)が混ざる。除去の効果と、置換の設計による差を、現在の出力では区別できない。
- 提案(未実装): pre_A の各セルに、**除去なしの自己活性置換(恒等置換)の E[V]・E[A] を、記述的な対照として記録**する(1 ペア・1 セルあたり 1 回の尤度計算を追加)。新しい基準・判定は作らず、事後の変更もしない。実装には承認が要る。

## 6. 次の手順
1. 上の提案(pre_A の恒等置換の対照)の可否を決める。
2. `g3_conf_dry_001` の個別承認(下記)。
3. dry-run の結果(恒等性、所要時間、manifest、pre_A の全候補の差)を確認する。恒等性が 0 でなければ production に進まない。

## 7. pre_A の記述的な対照の実装(2026-11-17 承認)

承認に従い、pre_A × A について、**除去なしの自己活性置換**(`patch = h_aff` そのもの)の E[V]・E[A] を記録する対照を追加した。

| 項目 | 内容 |
|---|---|
| 計算 | `evaluate_cell_on_pair` で、必要性の評価(`ablate_subspace`)の後に、pre_A のセルだけ 1 回(1 ペア・1 セルあたり尤度計算が 1 回増える)。条件名は `self_patch_control` |
| 記録 | ペアごと: clean(aff)との E[V]・E[A] の差、全候補の log-lik の最大差、差のある候補数、テンプレート行の差、自然差、除去後の差。集計(`summarize_self_patch_control`): 絶対差の平均・中央値・最大、全候補・テンプレート行の恒等性の合否(別々に)、自然差に対する比。`summary.json` と `dry_run_check.json` に出力 |
| **減衰量への影響** | **なし。** 減衰量は対照を見る前に決まり、対照の値で差し引かない。新しい閾値・判定・合格フラグを作らない(テストで確認) |
| 必要性の科学的な扱い | `necessity_scientific_status["pre_A:A"] = unverified_structural_confound`(構造的交絡が解消するまで科学的には未検証)。`summary.json`、`dry_run_check.json`、解釈上の制約に記載 |
| 恒等性の表現 | `identity_check` に `passed_scope`(prompt_end・pre_V は `all_candidates`、pre_A は `template_row_only`)と `all_candidates_identity_passed`(位置別)を追加。**テンプレート行での合格を、全候補での恒等性の合格と表現しない**(出力の note と解釈上の制約に明記) |
| Discovery | 選択結果・分割・seed・層・alpha は変更しない(Confirmation 後も Discovery のファイルのハッシュが不変であることをテストで確認) |

CPU テスト(新規 7 件): 対照の計算経路(pre_A のみ、除去なしの活性、減衰量の計算の後)、減衰量・自然差の式が対照に依存しないこと、構造的な差の集計(閾値・合否フラグなし)、恒等性の範囲の表記、`unverified` の表示、Discovery の不変。全体 **695 passed**(1 skipped は JP 側の別作業)、ruff 合格。
