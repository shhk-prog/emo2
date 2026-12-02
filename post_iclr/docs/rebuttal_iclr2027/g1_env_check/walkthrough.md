# walkthrough: G1 環境差検証

## 2026-11-13 準備
- 上記の変更と CPU テストは完了（`tests/test_rebuttal_g1.py` 24 件、全体 247 件が通過、ruff check / format は変更ファイルで通過）。
- 固定リストは、選定スクリプトを別の出力先で再実行して完全一致を確認済み。
- GPU 事前確認（ホスト h200-01）: GPU0 は `Unable to determine the device handle`。GPU1（H200 NVL、UUID `GPU-9a0ed78f-eee6-e66b-0335-41f6845b760c`、ドライバ 595.71.05）は `nvidia-smi -q` が `GPU requires reset` を示し、torch は CUDA を初期化できない（`CUDA unknown error`、`Can't initialize NVML`）。スモーク 001/002 の失敗と同種のエラー。
- 判断: リセットや別ノードへのジョブ投入は承認範囲の外と判断し、GPU は使わず中断した。
