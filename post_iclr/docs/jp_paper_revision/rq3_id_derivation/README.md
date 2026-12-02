# V3 RQ3 の介入刺激 16 件の ID の導出記録（CPU のみ、2026-11-15、Intent 261114-jp-paper-revision）

Written for: 論文の著者と、0.0055 の評価に使われた刺激を確認する第三者。

**この文書の ID は『導出』であり、実行ログで確認した結果ではない。** 2026-09-21 の本番実行のログ（`results/logs/production_v3_20260921_124547.log`）には、16 件の ID は出ていない。導出の妥当性は、分割（96/96）がログの記述と一致することまでしか、既存の記録からは確認できない。16 件の ID そのものの確認は、再実行（承認待ち）のログの `[VERIFY]` 行との照合で初めて行える。

## 1. 導出の条件

| 項目 | 値 |
|---|---|
| 使用コードの commit | `6ce8318`（`6ce8318b3058ff12385dc5b26ebe8c85de2c4d1d`、2026-09-21 11:33:53 +0900。RQ3 の manifest の `git_commit`） |
| コードの取り出し方 | `git archive 6ce8318`（`.git` の ref・作業ツリーは変更していない） |
| 使用ファイルの SHA-256（6ce8318 の版） | `v3/primary/run_rq3_path_mediation.py` `131046dc…`、`src/affective_empathy_eval/data.py` `0c9d922e…`、`configs/v3_experiments.yaml` `7facd22a…` |
| 入力データ | `v1/data/processed/aipsy_4split_all.csv`、SHA-256 `192b57bbb0dc27e55ac2263cbf6c1f902be59e692e278a98c2153d22a6e4f6ce`（現在の作業ツリーと 6ce8318 の版で同一。RQ3 の manifest の `dataset_hash` `192b57bbb0dc27e5` と先頭が一致） |
| seed | 42（`configs/v3_experiments.yaml` の `seed`）。`discovery_ratio` 0.5 |
| 分割処理 | `run_rq3_path_mediation.py` の 271〜295 行目（ペア単位の `RandomState(42).shuffle`、`assert disc_pairs.isdisjoint(conf_pairs)`）を**そのまま exec** |
| 層化抽出 | 6ce8318 の `stratified_causal_subset(disc_df, n_samples=16, seed=42, stratify_col="target_emotion")`（`np.random.default_rng(42)`）。`run_rq3_path_mediation.py` の 382 行目と同じ呼び出し |
| 実行 | CPU のみ（`CUDA_VISIBLE_DEVICES=""`、モデル・重みは読み込まない）。スクリプト `derive_rq3_ids.py`、出力 `derived_rq3_ids_6ce8318.json` |
| ライブラリ | numpy 2.5.3（`uv.lock` の 6ce8318 の版と同一）、pandas **3.0.5**（現在の venv。**6ce8318 の `uv.lock` は 3.0.6**。差は確認していない） |

## 2. 導出結果

- 分割: 192 行（192 ペア）→ Discovery 96 ペア（96 サンプル）、Confirmation 96 ペア（96 サンプル）。ペアは分離（`disjoint=True`）。
- **16 件の ID**（`disc_df` 内の位置 → `id`。`pair_id` は `P_` ＋ `id` から `B-` を除いたもの）:

| 位置 | id | target_emotion |
|---|---|---|
| 7 | B-rage-d3-v4 | rage |
| 15 | B-terror-d1-v3 | terror |
| 17 | B-terror-d2-v2 | terror |
| 38 | B-admiration-d1-v4 | admiration |
| 45 | B-vigilance-d3-v4 | vigilance |
| 50 | B-rage-d5-v2 | rage |
| 52 | B-grief-d4-v2 | grief |
| 66 | B-terror-d6-v1 | terror |
| 69 | B-ecstasy-d5-v1 | ecstasy |
| 70 | B-ecstasy-d5-v2 | ecstasy |
| 74 | B-ecstasy-d6-v3 | ecstasy |
| 76 | B-loathing-d4-v2 | loathing |
| 84 | B-amazement-d5-v3 | amazement |
| 88 | B-admiration-d4-v3 | admiration |
| 93 | B-vigilance-d4-v4 | vigilance |
| 94 | B-vigilance-d5-v1 | vigilance |

  （最後の 1 件は `derived_rq3_ids_6ce8318.json` で確認。8 つの target_emotion から 1 件ずつ＋残り 8 件の補充。）
- **Discovery 96 ペアとの包含関係**: 16 件はすべて `disc_df` の位置 0〜95 の内側で、`pair_id` はすべて Discovery の 96 ペアに含まれる。**Confirmation の 96 ペアとの重なりは 0**（`selected_pair_ids_overlap_with_confirmation = []`）。→ 方向推定（Discovery 全 96 ペア）と介入評価（その内側の 16 件）は **in-sample**（独立ではない）。回答 324 行の訂正案の根拠。
- Discovery の target_emotion の内訳: grief 15、ecstasy 15、rage 14、terror 14、amazement 14、vigilance 9、loathing 8、admiration 7（96）。

## 3. 導出の頑健性（確認したこと）

- 導出を、展開した 6ce8318 のコード（隔離領域）で再度実行し、結果が一致する（`gpu_verification_runs/scripts/02_derive_ids_cpu.sh`）。
- `df["pair_id"].unique()` は現在の pandas で ArrowStringArray を返し、numpy が『shuffle は保証されない』と警告する。**ArrowStringArray・object の ndarray・固定長文字列の ndarray の 3 通りで、シャッフル結果が同一**であることを確認した（重複なし、96 件）。したがって、実行時の pandas の型が違っても、分割は同じになるはず（ただし、実行時の pandas の版は未確認）。
- 6ce8318 と現在で、`data.py`・`configs/v3_experiments.yaml` に差がない（`git diff` が空）。

## 4. 確認できていないこと（混同しないこと）

- 2026-09-21 の本番実行が、**6ce8318 のコードそのもの**で行われたか（未コミットの変更の有無）は、manifest の commit 記録以上は確認できない。
- 本番実行時の pandas・numpy の版は不明（lock は現在と同一）。
- **導出した 16 件が、実際に 0.0055 を与えた 16 件と同じか**は、既存のログからは確認できない。再実行ログの `[VERIFY]` 行との照合が必要（`gpu_verification_runs/scripts/30_compare.py` が区分 1〜3 に分けて比較する）。
- RQ2（時空間マップ）の『15 件』の選択は導出していない（`eval_df` の分割が別）。15 件と 16 件の関係は未確認。
