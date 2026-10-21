# 作業記録（Walkthrough）: 研究デモ（demo/）

作業日: 2026-10-12

## 作ったもの

`demo/` に、論文の 4 段階（行動 → 表現 → 事後学習 → 因果）を順にたどる Web デモを作った。起動方法と構成は `demo/README.md` にある。

```bash
.venv/bin/python demo/app/server.py --device cuda:0 --preload   # ライブ（GPU）
.venv/bin/python demo/app/server.py --no-model                   # 論文データ＋入力例キャッシュのみ
```

新規・変更ファイル（既存ファイルの変更はない）:

- `demo/configs/demo.yaml`、`demo/app/{engine,service,server}.py`、`demo/web/{index.html,style.css,js/app.js,js/charts.js}`
- `demo/scripts/{build_replay_data,build_steering_cache,build_examples_cache}.py`
- 生成物: `demo/data/replay.json`（626 KiB）、`demo/cache/steering_qwen_instruct.{npz,json}`、`demo/cache/examples_qwen.json`（3.6 MB）
- `demo/README.md`、`tests/test_demo_service.py`、本ディレクトリの 3 文書

## 経緯

1. 論文本文と `demo/SPEC.md`（v0.2）を読んだ。SPEC には「results はローカルに空」「.venv が無い」とあったが、この環境では `behavioral/`・`v2/`・`v3/` の raw / derived 結果、`.venv`、Qwen 2.5 1.5B の pinned revision がそろっていた。そのため、刺激単位の ΔR / ΔS 散布図や、V3 の層 × 段階マップも論文データから出せるようになった。
2. CPU（32 コア）で 81 候補の尤度を 1 回計算すると約 30 秒かかった。対話的に使えないので、GPU の使用についてユーザーに確認した。その結果、GPU を許可し、α は「デモ専用」と表示したうえで ±8 まで拡張することになった。
3. Replay JSON を作り、生データから再計算した rΔ を論文表 B5 と照合した（最大差 1e-15）。
4. V3 RQ1 と同じ手順でステアリング方向を推定した（134 訓練ペア、層 14、Ridge）。Reader / Self 方向の cos 類似度は V 0.845 / A 0.944 で、論文の 0.846 / 0.949 とほぼ同じだった。
5. ④(a) の「読める」の表示について、最初は Clinical と Neutral の分離で見せる案だった。しかし方向は Clinical 文の中での Reader 予測に合わせて推定するので、両者は分離しなかった（平均 z 0.06 vs 0.11）。そこで、テスト用 Clinical 文で射影 z と Reader 予測の相関を見せる形に変えた（r = 0.48 / 0.44、n = 58）。
6. **bf16 の数値の揺れ**: サーバでは、同じプロンプトでもリクエストのスレッドによって E[V] が最大 0.04 ずれた。81 VA 分布がほぼ平坦なので、bf16 の丸めが介入効果（約 0.005）と同じ大きさで効いていた。モデル計算を 1 本のワーカースレッドで直列化し、`CUBLAS_WORKSPACE_CONFIG` を固定したところ、同じプロセス内では決定的になった。ただし、キャッシュとライブを 153 件照合すると、数件で最大 0.011 の差が残った（原因は未特定。README と画面に注記した）。
7. V1 の「直接転用」は、論文図データの `direct_transfer` が 0 で打ち切られていて、全モデル・全層で 0 になっていた。打ち切り前の値（`table_v1_2.cross_r_to_s`、−1.8〜−198）と、Procrustes 整列後の R²（最大 0.42）を並べる図に変えた。
8. V3 の D / C マップは層 × 生成段階の行列だった。そこで、事前に決めた段階（pre_V / pre_A）の列を描いた。ピーク d* が論文の 0.85 / 0.74・0.78 と一致することを確認した。
9. ヘッドレス Chromium（`/tmp` の使い捨て環境。プロジェクトの依存は変えていない）で全画面を表示した。ライト / ダーク、ライブ / キャッシュの両方で、コンソールエラーはなかった。

## 検証結果

| 項目 | 結果 |
|---|---|
| `python -m pytest -q` | 162 passed（うちデモ 6 件） |
| `ruff check` / `ruff format --check`（demo と新規テスト） | 通過 |
| デモ engine と `evaluate_expected_va_from_prompt` の一致 | 6 条件（Base plain / Instruct matched-plain / chat × Reader / Self）で差 0.0 |
| rΔ（生データから再計算）と論文表 B5 | 最大差 9.99e-16 |
| 方向の cos 類似度（デモ / 論文） | V 0.845 / 0.846、A 0.944 / 0.949 |
| キャッシュとライブの一致 | 153 件中ほぼ一致、最大差 0.011（bf16） |

## 未確認・残課題

- ユーザー自身による実機での操作確認はまだ（ヘッドレスブラウザでのみ確認）。
- パレット検証スクリプト（dataviz の `validate_palette.js`）は、node が無いため実行していない。色は、検証済みとされる参照パレットの先頭 3 スロット（青・橙・水色）に限っている。
- ライブで動かせるのは Qwen だけ。Llama / Gemma / OLMo は論文データの表示のみ。
- bf16 の揺れを無くすには fp32 推論にする手があるが、論文のプロトコル（bf16）から外れるため、今回は入れていない。

## 追記（2026-10-12）: README の拡充

ユーザーの依頼「デモの内容を demo フォルダの README に」を受けて、`demo/README.md` を内容中心の構成に書き直した。

- 追加した節: 「このデモで伝えること」「画面ごとの内容」（見せるもの・操作・注目点・論文の数値）「発表での進め方（7 分）」
- 起動・構成・論文との対応・制約の節は後半に残した
- README に載せた数値は、論文表・生データ・デモのキャッシュで確認済みのものだけにした
