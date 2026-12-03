# 修正内容の確認 (Walkthrough)：自由生成の介入有効化・フック作用回数検査・B3 窓重複切り出し・DAS 堅牢化

作成日：2026-12-04（JST）

## 1. 変更ファイルと修正内容

| 項目 | 変更ファイル | 内容 |
| :--- | :--- | :--- |
| フック作用回数検査（全経路） | [hooks.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/hooks.py) | `FollowupHookContext` に `applied_counts` / `modified_counts`・`require_applied=True` を追加。`allow_out_of_range=True` 下でも作用回数 0 で終了したフックがあれば `RuntimeError` で停止。 |
| 自由生成 `pre_V` 介入の有効化 | [freegen.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/freegen.py) | `sample_ratings` で入力を `prompt + '{"valence":'` に固定（`force_json_prefix=True`）、位置検証を有効化し、prefill での `pre_V` 介入作用回数を毎サンプル検証・記録。 |
| B3 `pre_V` 重複検査＋純粋後方窓 | [run_b3_backward_pathway.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b3_backward_pathway.py) | `inspect_pre_a_window` と補助条件 `post_v_only_window`（`p > V_value`）を実装。`pre_A_window_g8` と並べて CSV・JSON・図 3（2 パネル）へ出力。 |
| DAS 凍結・右詰め強制・ミニバッチ | [fit_subspace.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/fit_subspace.py) | `make_contextual_residual_logits_fn` にモデル凍結・右詰めパディング検証・フック作用確認を追加。`fit_das_subspace` に `batch_size` 勾配累積・分割検証を実装。 |
| CPU テスト拡張 | [test_followup_core.py](file:///mnt/nas/home/hiromi/src/emo2/1203/tests/test_followup_core.py) | prefill + KV キャッシュ 1 トークンデコード模擬での自由生成介入変化・0 回停止、B3 窓重複検査、DAS 左詰め拒否・凍結・ミニバッチ同値性を検証。 |

## 2. 実トークナイザでの B3 窓重複の事前確認（CPU のみ）

対象 3 モデル（`qwen1.5b`, `qwen7b`, `llama8b`）すべてで `{"valence":5,"arousal":5}` のトークン列・位置関係が完全に一致することを確認した：

- 候補トークン列（12 トークン）：`[(0,'{"'), (1,'val'), (2,'ence'), (3,'":'), (4,'5'), (5,',"'), (6,'ar'), (7,'ous'), (8,'al'), (9,'":'), (10,'5'), (11,'}')]`
- オフセット：`pre_V = 3`, `V_value = 4`, `pre_A = 9`, `A_value = 10`
- **G8 窓（`span_len = 8`, `pre_A_window_g8`）**：候補相対位置 `[2, 3, 4, 5, 6, 7, 8, 9]` → **`includes_pre_V = True`、`includes_V_value = True`**（実際に `pre_V` を含んでいた）
- **補助窓（`post_v_only_window`）**：候補相対位置 `[5, 6, 7, 8, 9]`（長さ 5）→ **`includes_pre_V = False`、`includes_V_value = False`**（純粋な後方経路のみを分離可能）

## 3. 検証結果（`.venv/bin/python`）

- `ruff check 1203/`：**`All checks passed!`**
- `ruff format --check 1203/`：**All files formatted**
- `pytest -v 1203/tests/test_followup_core.py`：**`9 passed in 7.98s`**
- `python 1203/b_measurement/scripts/run_b3_backward_pathway.py --help`：正常終了

## 4. GPU 実行環境の確認結果

- 本セッションのターミナル実行ホストは **`h200-01`**（`GPU 0` は `Unknown Error`、`GPU 1` のみ正常認識）。
- `iag-03` への非対話 SSH は `Permission denied (publickey,password)` のため、本セッションからは直接 `iag-03` GPU 0 を叩けない状態。
- 許可対象外の `h200-01` GPU 1 は使用せず、`iag-03` GPU 0 での直接実行コマンドをユーザーへ提示する。
