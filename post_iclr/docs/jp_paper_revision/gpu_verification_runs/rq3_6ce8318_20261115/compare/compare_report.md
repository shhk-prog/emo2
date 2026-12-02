# V3 RQ3 再実行と既存結果の比較（読み取りのみ）

- 再実行: `/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115/raw`／既存: `/mnt/nas/home/hiromi/src/emo2/v3/results/raw`
- **暫定基準は差異の検出・調査用。基準内でも『再現成功』とは判定しない。**

## A. 実験条件の一致

| 項目 | 既存 | 再実行 | 一致 |
|---|---|---|---|
| git_commit | 6ce8318 | 6ce8318 | ○ |
| model_name | Qwen/Qwen2.5-1.5B-Instruct | Qwen/Qwen2.5-1.5B-Instruct | ○ |
| model_revision | 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 | 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 | ○ |
| tokenizer_revision | main | main | ○ |
| dataset_hash | 192b57bbb0dc27e5 | 192b57bbb0dc27e5 | ○ |
| config_hash | 34eeb626ffb7bd12 | 34eeb626ffb7bd12 | ○ |
| seed | 42 | 42 | ○ |
| candidate_space | VA_81 | VA_81 | ○ |
| measurement_space | VA_81 | VA_81 | ○ |
| actual_dtype | bfloat16 | bfloat16 | ○ |
| template_mode | system_user | system_user | ○ |
| prompt_version | 1.0.0 | 1.0.0 | ○ |
| code_version | 2.3.0 | 2.3.0 | ○ |
| sequence_likelihood_normalization | token_mean | token_mean | ○ |
| temperature | 1.0 | 1.0 | ○ |
| intervention_version | none | none | ○ |

注: 再実行の `git_commit` は、使用コードの commit（6ce8318）を表示する shim による記録（実コードは 6ce8318 ＋ログ 1 行。`config/code_diff_vs_6ce8318.diff` を参照）。`run_id`・`timestamp` は一致しない（正常）。
`config_hash` は設定の内容（データのパス・seed など）から計算され、出力先を含まないので、一致するはず。

### A2. 実行環境の差異（記録。数値差の原因の候補として扱う）

| 項目 | 元の実行（2026-09-21） | 今回 |
|---|---|---|
| GPU | **不明**（manifest・ログに記録なし） | NVIDIA H100（compute capability 9.0、UUID GPU-91d12958-6d46-ba66-1e90-89df74b92159） |
| ホスト・パーティション | **不明** | iag-02／125543（run_meta を参照） |
| dtype | bfloat16 | bfloat16 |
| torch / CUDA / transformers / numpy / pandas | uv.lock（6ce8318）: torch 2.14.0 / transformers 5.17.0 / numpy 2.5.3 / pandas 3.0.6（実際の版は不明） | 2.14.0+cu130 / 13.0 / 5.17.0 / 2.5.3 / 3.0.5 |

GPU の世代・ドライバ・CUDA ライブラリ・ノードが違うと、bf16 の数値は変わり得る。今回は **H100（元の GPU は不明）** のため、数値差が出ても、環境差・乱数・コードの差を分けて評価する（区分 C・E）。

## B. 入力・分割・刺激 ID

**区分 1: 導出（CPU・コード 6ce8318 から計算）**

- 導出した 16 件: `['B-rage-d3-v4', 'B-terror-d1-v3', 'B-terror-d2-v2', 'B-admiration-d1-v4', 'B-vigilance-d3-v4', 'B-rage-d5-v2', 'B-grief-d4-v2', 'B-terror-d6-v1', 'B-ecstasy-d5-v1', 'B-ecstasy-d5-v2', 'B-ecstasy-d6-v3', 'B-loathing-d4-v2', 'B-amazement-d5-v3', 'B-admiration-d4-v3', 'B-vigilance-d4-v4', 'B-vigilance-d5-v1']`（`/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/rq3_id_derivation/derived_rq3_ids_6ce8318.json`）
- 導出の分割: Discovery 96 / Confirmation 96、ペアは分離: True、16 件が Discovery の内側: True

**区分 2: 既存の実行ログの記述（2026-09-21 の本番実行）**

- 既存ログの分割: `Group split on pair_id: 96 pairs Discovery (96 samples), 96 pairs Confirmation (96 samples)`（※ログには 16 件の ID は出ない）
- 導出の分割とログの分割: 一致

**区分 3: 再実行のログ（今回の実測）**

- 再実行ログの 16 件: `['B-rage-d3-v4', 'B-terror-d1-v3', 'B-terror-d2-v2', 'B-admiration-d1-v4', 'B-vigilance-d3-v4', 'B-rage-d5-v2', 'B-grief-d4-v2', 'B-terror-d6-v1', 'B-ecstasy-d5-v1', 'B-ecstasy-d5-v2', 'B-ecstasy-d6-v3', 'B-loathing-d4-v2', 'B-amazement-d5-v3', 'B-admiration-d4-v3', 'B-vigilance-d4-v4', 'B-vigilance-d5-v1']`
- **導出と再実行ログの ID**: 完全一致
- 再実行ログの分割: `Group split on pair_id: 96 pairs Discovery (96 samples), 96 pairs Confirmation (96 samples)`

## C. 数値差（Discovery の主要出力）

- `c_joint_profile`（28 層）: 最大絶対差 1.513e-03（層 19、既存 0.00377799、再実行 0.00226541）、最大値に対する相対 27.538%
- `d_stim_v_profile`（28 層）: 最大絶対差 1.862e-02（層 17、既存 0.17438、再実行 0.155763）、最大値に対する相対 3.452%
- `d_stim_a_profile`（28 層）: 最大絶対差 1.258e-02（層 17、既存 0.221947、再実行 0.209363）、最大値に対する相対 2.504%
- `d_stim_joint_profile`（28 層）: 最大絶対差 1.560e-02（層 17、既存 0.198163、再実行 0.182563）、最大値に対する相対 3.081%
- `stimulus_peak_layer`: 既存 24 / 再実行 24 → 一致
- `mediator_layer`: 既存 3 / 再実行 6 → **不一致**

暫定基準（検出用）: 離散値（層）は完全一致。`c_joint_profile` は最大値の ±10%、プロファイル全体は最大値に対する相対差 5% を『要調査の目安』とする。

## D. 集計方法（0.0055 の定義）

- 集計 = `max |c_joint_profile|`（16 件・α=1.0・prompt_end・全層の (C_V+C_A)/2 の最大）。既存ファイルからこの集計を今回再計算: 0.005492694（層 3）。論文・回答の『0.0055』= 0.0055（小数 4 桁）
- 再実行: 0.005518698（層 6）。小数 4 桁で 0.0055 → 0.0055 と 一致／ピーク層 **不一致**
- 集計方法の差（平均か最大か、絶対値の扱い、丸め）は、数値差の原因として切り分ける。上の値は同一の集計を新旧両方に適用した結果。

## E. 乱数・実行ごとの変動

（**2 回目の再実行は許可されていないため、評価しない**。実行間変動の大きさは不明のまま。区分 C の数値差は、乱数・環境差・コード差を分離できないものとして扱う。）

## 総括（A〜E を分けて示す。判定は人が行う）

| 区分 | 結果 |
|---|---|
| A 実験条件 | 一致 |
| A2 実行環境 | GPU=NVIDIA H100（元は不明） |
| B 分割・ID | 導出と再実行ログが一致 |
| C 数値差 | 目安を超過: c_joint_profile／離散値の不一致: mediator_layer |
| D 集計方法 | 同一集計で 既存 0.00549（層3）/ 再実行 0.00552（層6） |
| E 実行間変動 | 評価しない（2 回目は未許可。変動の大きさは不明） |