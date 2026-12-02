# G6 事前登録の改訂履歴(黙って変更しない。変更は必ずここに記録する)

| 版 | 日付 | 内容 | 状態 |
|---|---|---|---|
| v1 | 2026-11-17 | `implementation_plan.md`(計画案) | 置き換え済み(v2) |
| v2 | 2026-11-18 | `implementation_plan_v2.md`。5 項目の決定、4 点の修正、2 点の承認条件(P-0a の符号規則、全層置換は参考値)を反映。**config 転記・コード・CPU 検証・preflight は承認、GPU は dry-run 1 回のみ条件付き承認** | **有効(承認済み)** |
| v2 実装メモ | 2026-11-18 | dry-run の donor pool: random donor k=5(自分以外)を取るため、recipient 4 ペアに加え、**Discovery の先頭 8 ペアの Clinical の活性**を donor として捕捉する(`experiment.dry_run_donor_pool: 8`、Discovery のみ。Confirmation は使わない)。`spec` は変更なし。dry-run は評価と同じ計算を実行して**所要時間・GPU メモリだけ**を記録(効果は保存せず、統計・選択に使わない) | 実装済み(experiment 設定の追加。spec のハッシュは不変) |
| dry-run 001 | 2026-11-18 | `g6_qwen_dry_001`(Job 126800、iag-03 / H100 NVL)。v2 の spec(ハッシュ `5676f744…`)で実行。技術検証として成功。pre_A の全候補の恒等性は 4 構成とも不成立(テンプレート行のみ 0.0)。構成別の時間 約 0.33〜0.37 秒/回、最大 GPU メモリ 23.85 GB | 完了(**技術検証の履歴として保持。効果量には使わない**) |
| **v2.1** | 2026-11-18 | **案 A(pre_A の row-wise 置換)を承認**(`pre_a_gate_proposal.md`)。`spec.sites.pre_A_state: row_wise` を追加し、`criteria.P0b_identity.pre_A_basis` を `template_row` → `all_candidates` に変更。**新しい spec ハッシュ `5ef95958c0e24c640c4c9b4e0ae9a80ea342dddb24402d1eda7094eaeb2c01b2`**(旧 `5676f744b963c9131df2b8cadfe3302b81abde70f116b545d8962b37f91d1d4d`)。構成の登録(12 個、順序、ハッシュ `196a36a0…`)、層・スパン・優先順位・P-0a/P-1/P-3・統計・符号表は**変更なし** | **実装・CPU 検証まで承認。GPU の dry-run 002 は未承認** |

## v2.1 に関する追記(2026-11-18、ユーザー承認済み: メッセージ 30214974)

v2.1 の実モデル CPU 検証において、pre_A の単一トークン条件で一部の変位を観察した。この観察は構成選択や効果量評価には使用していない。v2.1 の改訂理由は、旧実装で全候補の恒等性が成立しないという構造的問題の解消であり、観察した変位の方向や大きさに基づくものではない。

既存の記録、spec、判定基準は変更していない。

## dry-run 002 の記録と訂正記録(2026-11-18、承認メッセージ c44d24c7)

- `g6_qwen_dry_002`(Job 126854、iag-03)は `completed`(error=None)。spec SHA-256 は v2.1 の承認値 `5ef95958…2c01b2` と一致。48 チェックの恒等差は全て 0.0、pre_A の 4 構成とも全 81 候補で成立(各チェックの `basis` は `all_candidates`)。技術検証としては合格。測定感度の確立や仮説の検証成功を意味しない。
- **訂正記録**: `results/rebuttal/g6_sensitivity/g6_qwen_dry_002/identity_check.json` 末尾の `note` は「pre_A はテンプレート候補の行で判定する」という v2 の旧仕様の説明のままである。実際の判定は v2.1 の `pre_A_basis: all_candidates` で行われており、`basis` 欄と `all_candidates_identity_passed` が正である。保存済みファイルは追記専用のため書き換えない。この `note` は v2.1 の判定を説明するものではない。
- **来歴**: Job 126854 は `sacct` の接続失敗により、実行主体と割当条件を SLURM 側で独立に確認できていない。保存された `run.log` と `manifest.json` は正常終了を示す。

## 説明文の修正(2026-11-18、承認メッセージ db56eb48)

- 対象: `scripts/rebuttal/g6_sensitivity.py` の `identity_gate_one` の docstring と、`identity_precheck` が出力する `note` の文言のみ。
- 修正後の `note` は、pre_A が row-wise 置換を使うこと、恒等性を全 81 候補で検証すること、許容誤差が厳密に 0.0 であることを明示する。旧仕様 `template_row` は row-wise でない入力のための互換経路で、v2.1 では使わないと注記した。
- 計算処理・spec・config・判定基準は変更していない。spec SHA-256 は `5ef95958…2c01b2` のまま(確認済み)。`configs/rebuttal_g6.yaml` も不変。
- dry-run 002 の既存保存物は変更していない。GPU dry-run の再実行は行わない(不要)。
- 検証: `tests/test_g6_sensitivity.py` 36 件合格、`ruff check` / `ruff format --check` 合格。
- 区別して記録する: (a) 保存物の正常終了(`run.log`・`manifest.json`)は確認済み。(b) Job 126854 の SLURM 側の実行主体・割当履歴の独立確認は未完了のまま。

## Discovery の結果と採用(2026-11-18、承認メッセージ 30f88fa7)

**実行記録**
- `g6_qwen_disc_001`: 中断。job 127004(作業フォルダ `scratch/g6_disc_001/job_127004`)。stdout は空で、`results/` の出力先は作られなかった。科学的判定なし。
- `g6_qwen_disc_002`: 正常終了(`completed`、error=None)。Job 127009、iag-03 / H100 NVL × 1、2026-11-18 10:29:15Z〜11:26:38Z(約 57 分)。**Discovery の正式な実行記録として採用する。**
- run_id の経緯: 当初の承認は `disc_001` の 1 回だった。`disc_002`(run_id `g6_qwen_disc_002`)は、`disc_001` の中断後に著者本人が承認した代替実行である。著者の申告(承認原文):「著者本人が承認」。この承認は無承認実行ではない。承認メッセージの正確な ID は確認できないため、ID は付与しない(推測で付与しない)。なお、この承認を著者が申告し結果を採用した発言の記録 ID は 30f88fa7 と 6e446c4e である。承認履歴と中断の経緯は、ともに保存する。
  - 承認の区別(メッセージ d65f7eee): (a) 著者の申告「著者本人が承認」と、(b) 著者が参照する別の会話で、レビュー側の AI が `g6_qwen_disc_002` の GPU 実行 1 回を明示的に条件付きで承認したとされる記録は、別の事項として区別する。(b) の原文は、本記録の作成者(この会話の AI)は確認していない。この会話の AI は、`disc_002` を承認していない。
- spec SHA-256 `5ef95958…2c01b2`、登録ハッシュ `196a36a0…` は一致。恒等差は 24 チェックで最大 0.0。

**結果(Qwen2.5-1.5B-Instruct、Self 課題、Discovery 96 ペア。詳細は `g6_final_report.md`)**
- V 軸: 6 / 12 構成で探索的成功(pre_V の 4 構成と、pre_A の層窓 2 構成 `single-window-pre_A`・`window-window-pre_A`)。
- A 軸: 12 / 12 構成で P-0a 不成立(自然な差 −0.067、95% CI [−0.084, −0.048]。事前に固定した期待方向と逆)。
- 両軸成功 0 / 12。`selected: null`(P-5)。Confirmation・G7・G8 には進まない。
- 判定: 感度校正の判定は `sensitivity_not_established`。これは事前登録の規則(両軸を満たす構成がなく P-5 が適用された)から導かれる判定で、`summary.json` に独立した判定フィールドがあるわけではない。`summary.json` の `scientific_verdict` は `inconclusive`(較正実験は仮説の判定ではないため)。`negative_result: true` は事前登録上のゲート不通過を示すもので、効果や情動表現の不存在、または帰無仮説の支持とは解釈しない。
- 訂正: 結果の初回報告で、V 軸の成功を「pre_V の 4 構成」とだけ書き、pre_A の層窓 2 構成を明示していなかった。本記録で訂正する。

**Confirmation の入力の参照(分割検証上の制約として開示)**
- `numerics.n_checked=192` は、数値規約(`pad_to` など)の検査に Confirmation の 96 ペアの入力も含まれたことを示す。
- 評価・統計・構成選択・閾値の変更には、Confirmation の出力や効果量を使っていない(`summary.json` の `data_usage_record` と記録に反する事実はない)。`pad_to=320` も検査結果に応じて変更していない。
- 数値検査への使用と評価への使用を区別し、判定は無効としない。ただし、分割検証上の制約として本記録に残す。

**その他**
- 既存の保存物・spec・判定基準は変更していない。
- Job 126854(dry-run 002)と同様に、SLURM 側の実行主体・割当履歴の独立確認は、Job 127009 についても本記録の時点では行っていない。

## G6 のクローズと G7・G8 への着手指示(2026-11-18、メッセージ d65f7eee)

- G6 は記録上クローズ(`inconclusive` / `sensitivity_not_established`)。科学的結論は変更しない。V 軸の探索的所見と A 軸の P-0a 不成立は、測定法の再設計に向けた知見として残す。
- 事前登録(`implementation_plan_v2.md` §5 P-5)は「G7・G8 へは進まない(G7 の前提が成立しないため)」と定めていた。著者が G7・G8 と追加の GPU 実行に進むよう指示した。これは P-5 の事前登録からの逸脱として記録する。G7・G8 は **G6 の判定を置き換えない別実験**として扱い、G6 の `sensitivity_not_established` を `sensitivity_calibrated` に読み替えない。G7 の結果は、G6 の感度が確立した前提では解釈しない。
- 着手の順序は `docs/rebuttal_g7_g8_design/implementation_plan.md` に記す。仕様(G7 の estimand、G8 のデータ・モデル)は、承認前は未確定で、GPU 実行コマンドは仕様の承認と CPU 検証・dry-run の後に提示する。

## 訂正記録: Confirmation の入力の参照の開示について(2026-11-19、AI の誤認の訂正。G7 本番の監査事項への対応で発見)

- **訂正する記述**: 本書(および `g6_final_report.md` §5)にある「`numerics.n_checked=192` は、数値規約の検査に Confirmation の 96 ペアの入力も含まれたことを示す」。
- **正しい事実**: `n_checked=192` は、**テキストの数**である。`g6_qwen_disc_002` の評価対象は Discovery 96 ペアだけで、1 ペアにつき Neutral と Clinical の 2 本、計 96 × 2 = 192 本を検査した(コード: `g6_sensitivity.py` の `items` は `rows`(Discovery)の 2 本ずつ)。dry-run `g6_qwen_dry_001` の `n_checked=16` も、Discovery の先頭 8 ペア × 2 本に一致する。**Confirmation の入力は、数値検査にも使われていない。**
- **経緯**: 上記の「Confirmation の入力を参照した」という開示は、AI が `n_checked=192` を「ペア数」と取り違えた誤認で、事実ではなかった。G7 の本番(`g7_qwen_prod_001`)で同じ値 192 が出たため、`split.json`(fit 51 + eval 45 = 96 ペア、すべて Discovery、Confirmation との重なり 0)と照合して発見した。
- **影響**: G6 の判定(`sensitivity_not_established`)、分割検証上の制約としての「Confirmation の入力の参照」の記載は、事実に基づかないため取り消す。G6 の Confirmation は、数値検査を含め、使われていない。G6 の保存物・spec・判定基準は変更していない。上の過去の記述は、記録として残す(書き換えない)。
