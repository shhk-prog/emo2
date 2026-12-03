# タスクリスト (Task List)：自由生成の介入有効化・フック作用回数検査・B3 窓重複切り出し・DAS 堅牢化

作成日：2026-12-04（JST）

- [x] `FollowupHookContext` にフック作用回数カウンタ（`applied_counts` / `modified_counts`）と作用回数 0 時の `RuntimeError` 停止（既定 `require_applied=True`）を追加
- [x] `sample_ratings`（`freegen.py`）の prefill 入力を `prompt + '{"valence":'` に固定し、`pre_V` をプロンプト側へ含めて数字から先をサンプリング・JSON 再構成・毎サンプル作用回数検証を実装
- [x] B3（`run_b3_backward_pathway.py`）に `inspect_pre_a_window`（`window_includes_pre_v` / `window_includes_v_value` 記録）と補助条件 `post_v_only_window`（V 数字より厳密に後の位置のみ）を追加し、図 3 を 2 パネル比較へ拡張
- [x] 実キャッシュ済み 3 モデル（`qwen1.5b`, `qwen7b`, `llama8b`）のトークナイザで G8 `span_len=8` 窓の `pre_V` 重複を事前実測
- [x] DAS（`fit_subspace.py`）にモデル自動凍結（`freeze_model=True`）、右詰めパディング強制検証、および 8B 向けミニバッチ勾配累積（`batch_size`）を追加
- [x] テスト拡張（[test_followup_core.py](file:///mnt/nas/home/hiromi/src/emo2/1203/tests/test_followup_core.py)）および `pytest`・`ruff check`・`ruff format --check` の全通過確認
- [x] 実行ホスト確認（現在ホスト `h200-01`・`iag-03` への無認証 SSH 不可）と `iag-03` GPU 0 用コマンドの整理
