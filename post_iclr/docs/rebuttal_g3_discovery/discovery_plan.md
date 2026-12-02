# G3 Discovery: 未確定設定と実行計画(2026-11-17)

**提示のみ。** config の値は変更していない。GPU は実行していない。`upstream.*` の値は、**Discovery の隠れ状態を取る最初の GPU run の前に、あなたが結果を見る前に固定**する(仕様 `holds-and-checks.md` 確認 4。固定後の変更は禁止)。

## 1. 必須の未確定設定(Discovery の dry-run と production の両方で必須)

`--preflight` が、次の 3 つを pending と報告する(`runtime.device` は `--device` で与える)。

| 設定 | 意味 | 提案 | 根拠・注意 |
|---|---|---|---|
| `upstream.split_seed` | Discovery / Confirmation の新しい分割の seed(O1) | **20261117** | 過去の分割(RQ1、RQ3)の seed 42 と異なる、データと無関係な値(日付)。感情層化(24 ペア/感情 → Discovery・Confirmation とも 12 ペア/感情)であることを CPU で確認済み(別の seed でも同じ)。過去の分割との重なりは `prior_usage.json` に記録される |
| `upstream.control_seed` | 対照方向の seed(O3)。RQ1 の規約で、V は seed+10+k、A は seed+100+k | **1117** | 42 と異なる。使う seed は V が 1127〜1131、A が 1217〜1221(k_random = k_orthogonal = 5) |
| `upstream.selection_protocol` | 部位選択の手続き(O3): `cv_folds`、`ridge_alphas`、`preprocessing`、`tie_break` | 下の 2 節 | **科学的な判断を含む。あなたの決定が要る** |

## 2. `selection_protocol` の判断が要る点

### 2.1 交差検証の fold が「感情のブロック」になる(実装の事実)

層選択の R² は、`KFold(shuffle=False)` を **pair_id のソート順**に適用する(`cv_r2_by_layer`)。pair_id は `P_<感情>-d<n>-v<n>` で、ソートすると**感情ごとに連続**する。Discovery は 8 感情 × 12 ペアなので、fold は次のようになる(CPU で確認。seed によらず同じ)。

| cv_folds | 各 fold の大きさ | 各 fold が含む感情の数 | 性格 |
|---|---|---|---|
| 3 | 32 | 3〜4 | 感情のブロックを丸ごと除く |
| 4 | 24 | 2 | 2 感情ずつ除く |
| 5 | 19〜20 | 2〜3 | 感情をまたぐ中途半端なブロック |
| **8** | **12** | **1** | **ちょうど「1 感情を除く」交差検証(leave-one-emotion-out)** |

つまり、現在の実装では、R² は「**見ていない感情への汎化**」で層を選ぶことになり、感情内の補間では選ばない。これは意図した設計として説明できる(感情によらない、軸の表現を持つ層を選ぶ)が、**結果の読み方が変わる科学的な選択**なので、固定前に確認したい。

- **推奨: `cv_folds: 8`**(= leave-one-emotion-out。fold の意味が明確で、5 のような中途半端なブロックを避けられる)。
- 代替: 感情内の補間で層を選びたい場合は、fold をシャッフル・層化する**コード変更**(別承認)が要る。今回の計画の範囲外。

### 2.2 その他

| 項目 | 提案 | 根拠 |
|---|---|---|
| `preprocessing` | `standardize`(fold の訓練側で特徴ごとに z 化) | 隠れ状態の尺度は層で大きく異なる(特定の次元が突出する層がある)。尺度が違うと、層間で同じ ridge の alpha が同じ強さにならない |
| `ridge_alphas` | `[1.0, 10.0, 100.0, 1000.0, 10000.0]` | 標準化後の特徴(次元 1536、n=84〜96)での、対数目盛の広い格子。層ごとに最良を選ぶので、格子は広めにする |
| `tie_break` | `lowest_layer` | R² の完全一致は稀。同点なら浅い層(より少ない仮定)を選ぶ |

これは**提案**で、決定はあなたが行う。値を決める根拠に、Discovery の結果は使っていない。

## 3. 任意・後続の未確定設定(Discovery の起動には不要)

| 設定 | 必要になる時期 | 現状 |
|---|---|---|
| `p_exploratory_design`(U2-O4) | 探索的 p 値を出すとき(null の間は区間のみ) | null のままでよい |
| `rq2_causal_pair_ids_file`(O2) | RQ2 の因果評価 15 件の感度分析 | 特定できなければ感度分析は未実施と記録。再構成は CPU の読み取りで可能(ご指示があれば実施) |
| `recalibration_reference_natural_shift` | Confirmation の副次判定 | null のとき「未評価」 |
| `discovery_run`、`g2_verdict_path`、`g2_additional_approval` | **Confirmation だけ**(Discovery の後) | 後述 |

## 4. 実行環境と数値規約

- **実行環境の固定:** G3 の config には `environment_pin` がない。G2 と同じ iag-03(NVIDIA H100 NVL)に固定する場合は、config に同じ 2 行を足すだけでよい(検査は共通機構で、コード変更は不要)。**ご承認があれば追加する。**
- **数値規約:** G3 は今回の `batch_aligned` の対象外(G3・G5 は変更しないという前回の決定)。
  - **Discovery:** 隠れ状態の取得(`capture_all_layers`)と、Reader の予測(置換なしの尤度)だけ。置換を行わないので、capture の形状依存の誤差が S2 のように現れる箇所がない。**従来の数値規約のままで実行できる。**
  - **Confirmation(後続):** 「必要性」の評価が、Clinical の活性を単独 capture して**自分自身の文に置換**する(部分空間を除去した形)。G2 の S2 と同じ構造で、約 0.01 の形状依存ノイズが、減衰の指標(自然差が 0.05 を超える場合だけ評価)に混ざりうる。**Confirmation の前に、`batch_aligned` を G3 に適用するかを決める必要がある**(コード変更と承認)。

## 5. 実行計画

| 順 | run_id(案) | 内容 | 時間上限(案) | 前提 |
|---|---|---|---|---|
| 0 | (CPU) | `--preflight`、必要なら O2 の再構成(読み取り) | — | 1 節の 3 設定の固定 |
| 1 | `g3_disc_dry_001` | Discovery の dry-run(4 ペアの隠れ状態と分割だけ。所要時間・環境の確認。結果は解釈しない) | 00:20:00 | 個別承認、iag-03 |
| 2 | `g3_disc_prod_001` | Discovery の本番(Discovery 96 ペア。隠れ状態 576 回、Reader 予測 96 回、層選択、方向・対照・中立平均、`selected_config.json`) | 00:30:00(dry-run の実測で更新) | 個別承認 |
| 3 | `g3_conf_dry_001` | Confirmation の dry-run(4 ペア) | 00:30:00 | `discovery_run` を固定 |
| 4 | `g3_conf_prod_001` | Confirmation の本番(約 18,000 回の尤度計算) | 03:00:00 | G2 の `g2_verdict.json`、`g2_additional_approval`、数値規約の決定、個別承認 |

承認参照の形式は G2 と同じ(例: `g3-<RUN_ID>-<日付>`)。コマンド形は `gpu_run_commands.md` の G3 の節。

### Discovery の dry-run で確認すること
- `--preflight` が ready。分割(各 96、感情別 12)、`prior_usage.json`(RQ1・RQ3 との重なり)、`split.json` の seed。
- manifest、保護の前後比較、environment_pin(追加した場合)、`likelihood.py` のハッシュ。
- 所要時間(production の上限の更新に使う)。

### Confirmation への引き継ぎ(G2 の結果)
- `upstream.g2_verdict_path`: `results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json`(検証済み)。
- G2 の判定は `inconclusive`(established ではない)ため、`g2_additional_approval`(`ref`、`g3_run_id`、`source_g2_run_id`、`g2_verdict_sha256`、`g2_verdict`、`constraints_acknowledged: true`、`recorded_at`)が必須。`g2_verdict_sha256` は `sha256sum` で求める。**G2 が inconclusive であるため、G3 の NO_GO を効果不存在の証拠にしない**(G2 の解釈の制限)。

## 6. あなたに決めていただくこと

1. `split_seed` = 20261117 ?
2. `control_seed` = 1117 ?
3. `selection_protocol`: `cv_folds` を 8(推奨)にするか、別の値・別方式か。`preprocessing`、`ridge_alphas`、`tie_break`(提案どおりでよいか)。
4. G3 の config に `environment_pin`(iag-03 / NVIDIA H100 NVL)を追加してよいか。
5. Confirmation に `batch_aligned` を適用するか(Confirmation の前でよい。今は決めなくてよい)。

決定をいただければ、config の変更案(`null` を値に置き換える差分)と CPU テストの結果を示し、そのうえで dry-run の run_id・承認参照・コマンドを提示する。
