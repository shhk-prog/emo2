# task: Rebuttal 追加作業 A（R2c）と B（G1-b CPU 後処理）

## 依頼（承認済み。CPU のみ）
- A. 本文から再計算した語数による語数交絡の追加感度分析（R2b の保存結果は変えず、新規スクリプト・新規 run_id）。
- B. G1-b（V3 RQ1 Gate の代替スコア再採点）の CPU 後処理 `scripts/rebuttal/g1_postprocess_v3_gate.py` を実装・検証する。

## 制約
- GPU 実行禁止、モデル重み読み込み禁止
- 主解析コード・既存結果の変更禁止、既存 run_id の上書き禁止
- サブエージェント・Git コミット禁止
- AI-DLC の状態を進めない
- 新規 GPU 実験は別途承認（G1-b の GPU 本番は実行せず停止）

## 進捗
- [x] A: 解析仕様を `docs/decision_log.md` に実行前に記録
- [x] A: `scripts/rebuttal/r2c_wordcount_recomputed.py`、`tests/test_rebuttal_r2c.py`（8 件）
- [x] A: 実行 `r2c_wordcount_001`（838 検証すべて合格）、結果を decision_log に記録
- [x] B: `scripts/rebuttal/g1_postprocess_v3_gate.py`、`tests/test_rebuttal_g1b_postprocess.py`（15 件）
- [x] B: 仕様・検証条件・停止条件を decision_log に記録
- [x] 既存の rebuttal 系テスト 89 件が合格、新規ファイルの `ruff check` / `ruff format --check` が合格
- [x] GPU 本番前の最終準備（CPU のみ）: 実行環境・コード SHA-256 の記録、構造チェック、検証不合格・非再現の扱い、テスト（`tests/test_rebuttal_g1b_prep.py` など）
- [ ] B: GPU 本番（`g1_rescore_v3_gate.py`）— **別途承認待ち。未実行**
- [ ] B: 本番 run の `rq1_results.json` との再構成一致の確認（本番 run が無いと検証できない）
