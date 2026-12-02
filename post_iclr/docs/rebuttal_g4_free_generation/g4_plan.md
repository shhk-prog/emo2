# G4(自由生成と固定候補の比較): 未確定事項と実行計画(2026-11-17)

**提示のみ。** config・コードは変更していない。GPU は実行していない。`upstream.*` の値は、**dry-run の前に、あなたが結果を見る前に固定**する(仕様 U3-O1〜O3。固定後は変更しない)。G2・G3 は `inconclusive` で、G4 の結果も探索的・記述的として扱う(確認的な比較はなく、数値の成功閾値と Holm の補正は置かない)。

## 1. 必須の未確定設定(dry-run・production の両方で必須。`--preflight` が 4 つを pending と報告)

### U3-O1 `imputation_scenarios`(Spearman の欠測の代入シナリオ)
生成の失敗(strict_v1 で抽出できない出力)を、規則で置き換えて Spearman を再計算する感度分析。**数学的な上下限ではなく、事前固定した代入の例**として扱う。実装済みの規則は 4 つ(`min_value`=1、`max_value`=9、`midpoint`=5、`fixed_mirror`=固定候補の期待値の鏡像 `10 − 丸めた期待値`)。

**提案(4 つ全部):**
```yaml
imputation_scenarios:
  - {name: worst_low,    rule: min_value}
  - {name: worst_high,   rule: max_value}
  - {name: midpoint,     rule: midpoint}
  - {name: mirror_fixed, rule: fixed_mirror}
```
根拠: 失敗が系統的に低い/高い側にあった場合(`worst_low`、`worst_high`)、中立の値の場合(`midpoint`)、固定候補と**逆向き**の場合(`mirror_fixed`。一致に最も不利な代入)を並べる。結果を見て選ぶ余地がないよう、全部を事前に固定する。

### U3-O2 `argmax_tie_rule`(argmax の定義と同点規則)
生成の値と、固定候補(81 候補の softmax)の argmax の一致率(完全一致、±1 一致)に使う。

**提案: `{definition: marginal, ties: any_match}`**
- `marginal`: 軸ごとの周辺分布(V の 9 値、A の 9 値)の argmax。生成の V・A を軸別に比べる、ほかの指標(軸別の期待値、Spearman)と同じ単位。`joint` は 81 候補の結合分布の最大 1 点で、その V・A 成分を使う(軸別の比較には不要な制約を加える)。
- `any_match`: 同点(確率が 1e-12 以内で等しい)の argmax のどれかと一致すれば一致。同点は浮動小数点では実質起きない(`first`/`last` の恣意的な選択に依存しないための規則で、結果にはほぼ影響しない)。

### U3-O3 `pairing_rule`(Neutral と Clinical の対応)
**提案: `{key: pair_id, on_missing: fail, on_duplicate: fail}`**
根拠: production は 192 ペア × {Neutral, Clinical} = 384 入力で、期待数と一致しなければ停止する。欠落・重複を黙って除くと、失敗を除外しない方針と矛盾するので、`fail` で止める。

### `extraction_spec_sha256_approved`(承認する抽出規則のハッシュ)
`--preflight` が表示する `spec.extraction` の正規化 JSON の SHA-256: **`7138c1f04f6efe863c1f9118483a328111c697ce0bd970cbdfebd8958c305079`**。実行時に照合し、不一致なら拒否する(BR3.2)。このハッシュを承認することは、次の規則を承認することを意味する:

> `strict_v1`: 出力の最初の完全な JSON オブジェクトを抽出する。`valence` と `arousal` の両方を必須とし、値は 1〜9 の整数のみ許可する。bool、小数、範囲外、欠落、不正な JSON は失敗とする。再試行と出力の自動修正は行わない(`retry_policy: none`)。

評価は 4 つを必ず併記する(失敗を除外しない): 成功例のみ、保守的(失敗を不一致として数える。分母は全件数)、一致率の下限・上限、Spearman の代入シナリオ。

## 2. 実行環境と数値規約(あなたの確認が要る)

- **環境固定:** G2・G3 と同じ iag-03 / NVIDIA H100 NVL に固定するため、G4 の config に `environment_pin` を足し、G4 の `execute` と `--preflight` に G3 と同じ検査・記録を入れる。**小さなコード変更(検査は共通機構。CPU テスト付き)で、承認が要る。** 追加しない場合、G4 は環境の固定なしで起動できる。
- **数値規約:** G4 には置換・注入がない(clean の自由生成と、同じ入力の固定候補の計算だけ)ので、G2・G3 の capture の問題は当てはまらない。`batch_aligned` は**適用しない**(従来の規約のまま、`model_info` の `numerics` に `legacy_single` が記録される)。固定候補の期待値は同一 run・同一環境・同一入力で再計算するため、padding 長による約 1e-2 の差は、生成との比較に影響しない(同じ run の中で一貫)。
- **解釈の制約:** 自由生成の greedy は bf16 の数値で決まるため、別 GPU・別の数値規約の結果は直接プールしない。

## 3. 実行計画

| 順 | run_id(案) | 内容 | 時間上限(案) | 前提 |
|---|---|---|---|---|
| 0 | (CPU) | 上の 4 設定の固定(config)、`environment_pin` の追加(承認があれば)、CPU テスト、`--preflight` | — | あなたの決定 |
| 1 | `g4_qwen_dry_001` | dry-run: 先頭 8 入力を 2 回 greedy 生成して `raw_text` の一致を確認、固定候補の計算の動作確認、所要時間 | 00:15:00 | 個別承認 |
| 2 | `g4_qwen_prod_001` | 本番: 384 入力の greedy 生成(最大 50 トークン、1 入力 1 回、再試行なし)+ 同じ入力の固定候補(81 候補)の計算 | 01:00:00(dry-run の実測で更新) | 個別承認 |

見込み所要時間(暫定。dry-run の実測で更新): 生成 384 回 × 約 1〜2 秒 + 固定候補 384 回 × 約 0.36 秒(G2・G3 の実測)≈ 10〜15 分。

出力(`results/rebuttal/g4_free_generation/<run_id>/`):
- dry-run: `repro_check.json`、manifest。
- production: `generations.csv`(raw_text と抽出結果)、`fixed_candidates.csv`、`parse_summary.json`(失敗の理由別の件数)、`comparison_table.csv`、`summary.json`、manifest。

### dry-run の後に確認すること
再生成の一致(`all_identical`)、manifest・保護・抽出規則のハッシュの照合、所要時間、モデル・数値規約の記録。**一致しなければ production に進まない**(自由生成が決定的でない場合の扱いを、先に決める)。

## 4. 解釈の制約(結果の報告に必ず付ける)

- 科学的判定は `inconclusive`(`method_unvalidated`)。確認的な比較・数値の成功閾値・Holm の補正はない。
- 生成の失敗を除外しない。失敗率は、必ず併記する(失敗が多い場合、成功例だけの指標は選択的)。
- 代入シナリオは数学的な上下限ではない。undefined の値は 0 にしない。
- G2・G3 の `inconclusive`、192 ペアの既存データの再利用による独立性の限界を維持する。

## 5. あなたに決めていただくこと

1. `imputation_scenarios`: 4 つ全部(`worst_low`、`worst_high`、`midpoint`、`mirror_fixed`)でよいか。
2. `argmax_tie_rule`: `{definition: marginal, ties: any_match}` でよいか。
3. `pairing_rule`: `{key: pair_id, on_missing: fail, on_duplicate: fail}` でよいか。
4. 抽出規則 `strict_v1` と、そのハッシュ `7138c1f0…`(上の規則の文面)の承認。
5. G4 に `environment_pin`(iag-03 / H100 NVL)を追加してよいか(小さなコード変更)。
6. 数値規約は従来のまま(`batch_aligned` を適用しない)でよいか。

決定をいただければ、config の変更案と CPU テストの結果、`g4_qwen_dry_001` の承認用の情報を示す。

## 6. 実装・設定の記録(2026-11-17。承認に基づく。CPU 検証まで。GPU は未実行)

### 固定した設定(`configs/rebuttal_g4.yaml`)
| 項目 | 値 |
|---|---|
| `imputation_scenarios` | `worst_low`(min_value)、`worst_high`(max_value)、`midpoint`、`mirror_fixed`(fixed_mirror)の 4 つ。**どれも主結果ではない。すべて併記する** |
| `mirror_fixed` の式と適用先 | `spec.imputation_definitions.fixed_mirror` に明記: 値 = `10 − clip(round(E_軸), 1, 9)`(E_軸 = 同じ入力・同じ軸の固定候補の期待値。numpy の round)。対象は、生成が失敗した入力の、軸ごとの値。適用する指標は `spearman|imputed:<name>` と `delta_corr_{pearson,spearman}|imputed:<name>`。差の相関では、Neutral 側・Clinical 側の失敗を、それぞれ自分の入力の期待値で置き換える。一致率には使わない(下限・上限で報告) |
| `argmax_tie_rule` | `{definition: marginal, ties: any_match}`。**同点の入力数を `summary.json` の `argmax_ties` に記録**(軸別・条件別、周辺と結合、`any_match` が `first` より増やした一致の件数と、完全一致率への最大の影響)。解釈上の制約にも記載 |
| `pairing_rule` | `{key: pair_id, on_missing: fail, on_duplicate: fail}` |
| `extraction_spec_sha256_approved` | `7138c1f04f6efe863c1f9118483a328111c697ce0bd970cbdfebd8958c305079`。config の `spec.extraction` から再計算して、提示した値と一致することを確認した(テストでも照合)。JSON の再試行・修復・不正値の丸めは認めない(`5.0`、`"5"`、`NaN`、`10`、単引用符、末尾のカンマ、閉じていない JSON は、すべて失敗。テストで固定) |
| `environment_pin` | iag-03 / NVIDIA H100 NVL。`--preflight` と `execute` の双方で検査し、不一致は出力先を作る前に拒否。manifest に観測値を記録 |
| 数値規約 | 従来方式(`legacy_single`)を維持。`batch_aligned` を適用しない(エンジンが違う規約なら拒否) |

### コード変更(`scripts/rebuttal/g4_free_generation.py`)
- `argmax_tie_report`(同点の記録)、`reporting_policy`(主結果のシナリオなし)、`imputation_definitions` と `numerics` を `summary.json` に記録。
- **再現性ゲート**: dry-run は先頭 8 入力を 2 回生成して一致を記録し、一致しなければ `production_blocked_by_repro_check: true` を記録する。**production は、全生成の前に同じ検査を行い、一致しなければ `ReproCheckError` で停止する**(384 入力の生成に進まない。run は `failed`)。
- 失敗した生成・抽出は除外せず、件数・失敗率・理由別・条件別を `parse_summary.json` に保存する(既存の挙動。テストで確認)。
- 科学的判定は `inconclusive`。成功閾値・確認的 p 値・Holm はない(config とテストで固定)。

### CPU 検証
全体 `pytest` **718 passed**(1 skipped は JP 側の別作業のテスト)、3 deselected。G4 のテストは 64 件(新規 23)。新規ファイルの ruff は合格。`g4_free_generation.py` の行カバレッジ 95%。`--preflight`(dry-run・production)は、ログインノードで `slurm_job_missing` のみ、`pending: []`。
