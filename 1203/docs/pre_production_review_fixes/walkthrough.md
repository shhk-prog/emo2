# 修正内容の確認 (Walkthrough)：GPU 本番前・事前登録前レビュー指摘 5 件の修正

作成日：2026-12-04（JST）

## 1. 変更ファイルと対応内容

| # | 修正項目 | 変更ファイル | 内容 |
| :-: | :--- | :--- | :--- |
| 1 | 範囲外フックの既定エラー化 | [hooks.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/hooks.py), [freegen.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/freegen.py) | `FollowupHookContext(..., allow_out_of_range=False)` を導入し、範囲外位置を `IndexError` で停止。`sample_ratings` の KV キャッシュ生成時のみ `allow_out_of_range=True` を明示指定。 |
| 2 | B3 の 81 候補トークン単位対数尤度分解 | [run_b3_backward_pathway.py](file:///mnt/nas/home/hiromi/src/emo2/1203/b_measurement/scripts/run_b3_backward_pathway.py) | `decompose_joint81_v_shift` および `_score_per_token_ll_joint81` を実装。81 候補の平均対数尤度を `S_pre + S_V + S_post` に分解し、`total_joint81`・`v_token_only_forward`・`post_v_tokens_only_backward` の 3 成分と `backward_pathway_share`・`max_abs_v_token_ll_diff` を算出・図 3 出力。 |
| 3 | JSON 書式統一・A 側位置検証有効化 | [readout.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/readout.py) | `build_va_prefix` を空白なし `{"valence":` / `{"valence":{v},"arousal":` に統一。`digit_distribution`・`arousal_after_generated_v` でテンプレート結合列の境界一致＋`verify_pre_axis_position` を既定有効化。 |
| 4 | 論文 A 判定規則・A1・課題非特異の厳密化 | [stats.py](file:///mnt/nas/home/hiromi/src/emo2/1203/src/followup_core/stats.py), [run_transfer.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/run_transfer.py), [a_prereg_template.yaml](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/prereg/a_prereg_template.yaml) | `inconclusive_wide_ci`・`undecided_boundary`・`self_subspace_insufficient` を明示分離。A1 に `β_Self / β_Full` CI 下限 `>= 0.5` を追加。`ratio_diff_ci` による `ρ_Reader − ρ_Writer` 95% CI 判定を実装。 |
| 5 | DAS 残余層文脈通過ラッパ | [fit_subspace.py](file:///mnt/nas/home/hiromi/src/emo2/1203/a_shared_subspace/scripts/fit_subspace.py) | `make_contextual_residual_logits_fn` を実装（他位置の実文脈固定＋残余層・`lm_head` 実通過＋サブバッチ添字対応）。`fit_das_subspace` から近道 logit lens を禁止する仕様を明記。 |

## 2. 検証結果（`.venv/bin/python`）

- `pytest -v 1203/tests/test_followup_core.py`：**`9 passed in 9.13s`**
  - 範囲外位置 `IndexError` 停止＋明示許可時のスキップ
  - B3 の 81 候補トークン単位対数尤度分解（後方経路 100% 帰属・前方 0.0）
  - 主モデル 6 種のローカルキャッシュ済みトークナイザすべてで V 側・A 側（`generated_v ∈ {1, 5, 9}`）の空白なし書式と数字位置検証を通過
  - `[-0.1, 0.9]`→`inconclusive_wide_ci`、`[-0.05, 0.15]`→`H-distinct`、`[0.6, 1.0]`→`undecided_boundary`、`[1.3, 1.6]`→`self_subspace_insufficient`、`β_Self=0.05`→A1 不成立、`ρ_Reader − ρ_Writer` CI による課題非特異判定
  - 3 層モデルでの `make_contextual_residual_logits_fn` 経由 DAS 学習（勾配逆伝播・本体重み不変）
- `ruff check 1203/`：**`All checks passed!`**
- `ruff format --check 1203/`：**All files formatted**
