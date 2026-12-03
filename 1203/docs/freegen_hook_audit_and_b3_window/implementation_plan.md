# 実装計画 (Implementation Plan)：自由生成の介入有効化・フック作用回数検査・B3 窓重複切り出し・DAS 堅牢化

作成日：2026-12-04（JST）

## 1. 課題と設計方針

1. **フック作用回数 0 でのサイレント記録防止（全経路共通）**
   - [hooks.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/hooks.py) の `FollowupHookContext` で各登録フックごとに `applied_counts`（有効位置に作用した回数）および `modified_counts`（値が変化した回数）を計測する。
   - 正常終了時（`__exit__`）に `require_applied=True`（既定）であれば、1 つでも `applied_counts[i] == 0` のフックがあれば `RuntimeError` を送出し、空振りした結果を clean として誤記録することを構造的に防ぐ。

2. **自由生成（`sample_ratings`）で `pre_V` への介入を確実に効かせる**
   - [freegen.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/freegen.py) で既定 `force_json_prefix=True` とし、入力を `prompt + '{"valence":'` に固定する（`pre_V = len(enc_ids) - 1` が prefill に含まれる）。
   - `verify_prefix_pos=True` で接頭辞境界のトークン非結合と `verify_pre_axis_position` を検証する。
   - 生成後は `prefix + continuation` を復元して `parse_va_json_response` に渡し、`json_prefix_fixed`・`pre_v_position`・`hook_applied_counts` を結果へ記録する。

3. **B3 除去窓の `pre_V` 重複記録と純粋後方窓（`post_v_only_window`）の追加**
   - [run_b3_backward_pathway.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b3_backward_pathway.py) に `inspect_pre_a_window` を追加し、`pre_A_window_g8`（`span_len=8`）が `pre_V`・`V_value` を含むか否かを CSV・JSON・図 3 タイトルに明示記録する。
   - 補助条件 `post_v_only_window`（`p > V_value` かつ `p <= pre_A` の位置のみ）を同一 Fit/Eval 分割で実行し、前方成分ゼロ・純粋後方経路の大きさを独立に定量化する。

4. **DAS（A0 実装前の先行堅牢化）**
   - [fit_subspace.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/fit_subspace.py) の `make_contextual_residual_logits_fn` で `freeze_model=True` による自動凍結、左詰め `attention_mask` 拒否（右詰め固定）、フック作用回数検証を追加する。
   - `fit_das_subspace` に `batch_size` 引数を追加し、8B モデル向けに全件一括と数理的に同値なミニバッチ勾配累積および分割検証を実装する。
