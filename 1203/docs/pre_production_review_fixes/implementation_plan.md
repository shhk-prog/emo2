# 実装計画 (Implementation Plan)：GPU 本番前・事前登録前レビュー指摘 5 件の修正

## 1. 修正対象と方針

1. **範囲外フックのサイレント無効化禁止（`hooks.py`, `freegen.py`）**：
   - `FollowupHookContext` の既定を `allow_out_of_range=False` とし、系列長外の位置指定は即座に `IndexError` で停止する。KV キャッシュ生成（`sample_ratings`）のみ明示的に `allow_out_of_range=True` を渡す。
2. **B3 後方経路の厳密分解（`run_b3_backward_pathway.py`）**：
   - 81 候補の各トークン対数尤度 `(81, m)` を `S_pre`・`S_V`（V 数字 1 トークン）・`S_post`（V より後）へ厳密分解し、`pre_A` 除去が `S_V` ではなく `S_post` を通じて `E[V]` を動かしていることを同一 81 候補 softmax で実測する。
3. **JSON 書式統一と A 側位置検証（`readout.py`）**：
   - `build_va_prefix` を ICLR/post_iclr 候補書式 `{"valence":5,"arousal":5}`（空白なし）へ統一し、プレフィックス経路でもテンプレート結合列の境界一致および `verify_pre_axis_position` を既定有効とする。
4. **論文 A 判定規則の厳密化（`stats.py`, `run_transfer.py`, `a_prereg_template.yaml`）**：
   - `H-distinct` に CI 上限 `distinct_upper_bound=0.2` を導入し、幅広 CI（例 `[-0.1, 0.9]`）を `inconclusive_wide_ci`、境界跨ぎ（例 `[0.6, 1.0]`）を `undecided_boundary`、上限超過（例 `[1.3, 1.6]`）を `self_subspace_insufficient` に分離。
   - A1 に `β_Self / β_Full` の 95% CI 下限 `>= 0.5` を追加し、課題非特異は `ρ_Reader − ρ_Writer` のペア単位 bootstrap 95% CI（`ratio_diff_ci`）で判定する。
5. **DAS 残余層文脈通過ラッパ（`fit_subspace.py`）**：
   - 近道の logit lens を使わず、他位置の実文脈を固定したまま対象層・位置のみ微分可能に差し替えて残余層・`lm_head` を通す `make_contextual_residual_logits_fn` を実装する。
