# task: G1 環境差検証（Qwen Base、固定 40 刺激）

## 依頼
- G1 本番と主解析の不一致が、実行環境（GPU・ホスト・カーネル）に依存するかを、別の物理 GPU で 40 刺激を 1 回だけ再採点して検証する。
- 制約: 新しい run-id、既存結果は上書きしない、GPU 処理は 40 刺激の 1 回のみ、他モデル・他実験への展開なし。

## 進捗
- [x] `--stimulus-ids` / `--stimulus-ids-file` の追加（採点処理は不変）
- [x] CPU テスト（ID 選択・重複・欠損・出力隔離・採点不変・固定リストの凍結）
- [x] 固定 40 刺激の選定（`configs/rebuttal_g1_env_check_ids.txt`）
- [x] 3 者比較スクリプト（`scripts/rebuttal/g1_env_compare.py`）と判定基準の事前記録（`docs/decision_log.md`）
- [x] GPU 事前確認 → **この環境（h200-01）に CUDA が使える GPU が無く、中断**
- [ ] 正常な GPU での 1 回の実行（実行先の承認待ち）
- [ ] 3 者比較の実行と結果の記録
