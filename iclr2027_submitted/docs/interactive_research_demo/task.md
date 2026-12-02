# タスクリスト: 研究デモ（demo/）

- [x] 論文本文（§1–§7）と既存の `demo/SPEC.md`（v0.2）を読み、デモの構成を決める
- [x] 計算資源を確認する（H200 が空き、Qwen 2.5 1.5B Base / Instruct は HF キャッシュに pinned revision あり）
- [x] CPU での所要時間を実測する（81 候補で 1 回約 30 秒）
- [x] GPU の使用と α の拡張範囲についてユーザーに確認する
- [x] `demo/configs/demo.yaml` を作る
- [x] Replay JSON の生成（`build_replay_data.py`）。rΔ が論文表 B5 と一致することを確認
- [x] 推論層 `engine.py`（既存ライブラリの呼び出しのみ）
- [x] ステアリング方向キャッシュ（`build_steering_cache.py`、V3 RQ1 の手順）。cos 類似度を論文値と照合
- [x] API 層 `service.py` とサーバ `server.py`
- [x] フロント（`web/`、7 画面、ライト / ダーク対応）
- [x] bf16 の数値の揺れへの対処（ワーカースレッド 1 本、`CUBLAS_WORKSPACE_CONFIG` を固定）
- [x] 入力例キャッシュ（`build_examples_cache.py`）
- [x] テスト `tests/test_demo_service.py`、ruff、pytest 全体
- [x] ライブラリ関数との一致を確認（6 条件で差 0）
- [x] ヘッドレスブラウザで全画面を確認
- [x] `demo/README.md`、本ディレクトリの文書
- [ ] （未実施）ユーザーによる実機での操作確認
- [ ] （任意）Llama / Gemma / OLMo のライブ対応、層 × 生成段階マップのライブ化
