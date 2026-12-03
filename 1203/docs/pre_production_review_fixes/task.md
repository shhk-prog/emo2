# タスクリスト：GPU 本番前・事前登録前レビュー指摘 5 件の修正

- [x] 1. `FollowupHookContext` の範囲外位置チェック厳格化（既定 `allow_out_of_range=False` で `IndexError` 停止、`freegen.py` の KV キャッシュ生成時のみ `allow_out_of_range=True` を明示）
- [x] 2. B3（`run_b3_backward_pathway.py`）の再設計：81 候補同時尤度のトークン単位対数尤度を「V 数字トークン項（前方）」と「V より後のトークン項（後方）」へ厳密分解（`decompose_joint81_v_shift`）
- [x] 3. `build_va_prefix` の JSON 書式を既存候補 `{"valence":5,"arousal":5}`（空白なし）へ統一し、`digit_distribution`・`arousal_after_generated_v` で V/A 両側の数字位置検証を有効化（主モデル 6 種すべてで検証）
- [x] 4. 論文 A 判定規則の厳密化：`classify_transfer_hypothesis`（`inconclusive_wide_ci` / `undecided_boundary` / `self_subspace_insufficient` 追加）、A1 の全状態置換比下限（`a1_min_ratio_to_full=0.5`）、`ratio_diff_ci`（`ρ_Reader − ρ_Writer` の 95% CI）による課題非特異判定、`a_prereg_template.yaml` 更新
- [x] 5. DAS 学習用の残余層文脈通過ラッパ `make_contextual_residual_logits_fn` 実装（logit lens 禁止・他位置の文脈固定で残余層を実通過）
- [x] 6. CPU テスト拡張（9 tests 全合格）・`ruff check` / `ruff format --check` 確認
