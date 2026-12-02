# StageC2_dirs_primary_small_qwen (`stageC2_qwen15b_v1`)

- **モデル**: `Qwen/Qwen2.5-1.5B-Instruct` (`primary_small`, `qwen`)
- **実行ホスト・GPU**: `iag-03`（NVIDIA H100 NVL, `CUDA_VISIBLE_DEVICES=2`, Slurm 不使用・ユーザー承認済み）
- **実行時ベース git commit hash**: `5a33fd31df3e9b4969f9630c02c8aca11bf743f1`（`tokkyo/` 配下に未コミット修正あり）
- **成果物**:
  - `derived/subspaces_eval.npz`, `derived/subspaces_belief.npz`
  - `derived/eval_diagnostics.json`, `derived/belief_diagnostics.json`
  - `derived/cross_domain_angles.json`
  - `raw/eval_ratings.csv`, `raw/belief_ratings.csv`

## 途中エラーおよび再計算の記録（手順是正）

1. GPU での方向抽出・置換検定（200 回）・分割半分安定性（100 回）および `subspaces_eval.npz`, `subspaces_belief.npz`, `eval_diagnostics.json`, `belief_diagnostics.json`, `raw/*_ratings.csv` の保存まで正常完了した直後、3 状態主角度計算時の `--emo-subspaces` パス指定誤り（`20261202_140221_stepB_primary_small_qwen/derived/subspaces.npz` はステップB で既存 E1 を再利用したため存在せず、正本は `20261202_213715_e1_directions/derived/subspaces.npz`）により `FileNotFoundError` で停止した。
2. **再計算した段階**: GPU 出力物（`subspaces_eval.npz`, `subspaces_belief.npz`, 診断 JSON, 生評定 CSV）は一切変更せず、正本 `20261202_213715_e1_directions/derived/subspaces.npz` を参照して **`derived/cross_domain_angles.json` のみを CPU で算出・保存**した。
