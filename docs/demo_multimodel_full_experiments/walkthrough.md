# 修正内容の確認: デモの多モデル化・プロンプト拡充・フル実験の再計算

## 1. 「どの文でも 5,5 になる」の原因

不具合ではなく、論文の測定法の性質でした。

- 81 VA の候補 JSON は、全候補でトークン数が同じです（Qwen / Llama / OLMo は 12、Gemma は 10、729 VAD は 17）。トークン平均の対数尤度は「合計 ÷ 定数」なので、分布は合計尤度を温度 |T| で割ったものと同じになり、ほぼ平らになります。そのため期待値は 5 付近に集まります。
- 論文の Behavioral の生データでも E[V] は 4.8〜5.2 程度です（Qwen Instruct、480 文）。
- 最頻答えはモデルによって大きく違います（GPU で 8 モデルを確認）。
  - Qwen Instruct chat: 合格通知 (9,9)
  - Gemma Instruct: 喜び (9,7)、悲嘆 (4,2)
  - Llama Base: どの文でも (1,1)
- 合計尤度に換算すると、最頻答えは同じまま期待値が大きく動きます（Qwen chat の合格通知 E = (5.35, 5.62) → (7.68, 8.98)）。

## 2. 変更したファイル

| ファイル | 内容 |
|---|---|
| `demo/app/engine.py` | 8 モデル（family × alignment）の遅延ロード。3 系統のプロンプト（Behavioral のプロンプトは論文スクリプトの `construct_prompt` を import）。周辺分布。合計尤度の換算（`sum_view`。デモ専用） |
| `demo/app/protocols.py`（新規） | 論文で評価した (系統, alignment, format) の表 |
| `demo/app/service.py` | family / protocol 引数、ファミリーごとのステアリング、ギャラリー |
| `demo/app/experiments.py`（新規） | 論文スクリプトの隔離実行（出力先の検査）、進捗、結果の整形、論文値との再現チェック |
| `demo/app/server.py` | 新しい API（モデル一覧、ギャラリー、フル実験）、`--enable-experiments` |
| `demo/scripts/run_experiments.py`（新規） | フル実験の事前計算 |
| `demo/scripts/build_steering_cache.py` | `--family` 対応 |
| `demo/scripts/build_examples_cache.py` | 4 ファミリー × 全プロンプト条件。出力を `examples.json` に |
| `demo/configs/demo.yaml` | families、出力パターン、experiments、例文 4 つ追加 |
| `demo/web/*` | 測り方の刷新、①③④のファミリー選択、⑤ フル実験の画面、`barChart` |
| `tests/test_demo_service.py`, `tests/test_demo_experiments.py`（新規） | 新 API・出力隔離・パーサのテスト |
| `demo/README.md`, `CLAUDE.md` | 説明の更新 |

`src/`、各 Stage のスクリプト、`configs/`、`results/`、`*/results/` は変更していません。

## 3. 検証

### 3.1 テスト・lint

- `python -m pytest -q`: 175 passed（デモ関係は 19 件。出力先の隔離、論文条件以外の拒否、パーサ、ギャラリーを含む）
- `ruff check` / `ruff format --check`（demo/ とデモのテスト）: 問題なし
- 作業中に `results/`, `*/results/` 以下へ書き込まれたファイル: 0（`find -newer` で確認）

### 3.2 実モデル（GPU, H200）

- エンジンとライブラリ関数 `evaluate_expected_va_from_prompt` を同じワーカースレッドで比べると、8 モデル × 3 条件 × 2 課題で差は最大 1.8×10⁻¹⁵。別スレッドでは最大 0.02 ずれる（既知の bf16 のスレッド依存）。
- ステアリング方向（テスト文での読み出し相関 r, V / A）: Qwen 0.48 / 0.44（既存）、Llama 0.67 / 0.66、Gemma 0.62 / 0.34、OLMo 0.47 / 0.33。Llama の Reader/Self 方向の cos（0.979 / 0.969）は、論文スクリプトの V3 RQ1 再実行の値と小数第 3 位まで一致。
- 入力例キャッシュ: 21 文 × 8 モデル × 全プロンプト条件 + 介入、2,688 件（13.3 MB）。

### 3.3 フル実験（デモ再計算）と論文値の比較

出力はすべて `demo/cache/experiments/`（計 9 MB）。

| 実験 | 結果 |
|---|---|
| ② V1 Phase A（8 モデル、各約 70 分） | 層別 R² の論文との差は最大 2.6〜5.2×10⁻⁷（7 モデル）。Llama 3.2 Instruct のみ 0.029 |
| ① Behavioral（8 モデル、各約 60 分・2 並列） | rΔ は論文とほぼ同じ（例: Qwen Instruct V 0.888 / 論文 0.892）。期待値の差は Llama Base・Gemma Base/Instruct で 0.0000、Qwen・OLMo で最大 0.014、Llama Instruct で 0.096（最頻答え一致率 64.7%） |
| ④ V3 RQ1（Instruct 4 ファミリー、各 15〜20 分） | 4 ファミリーとも NO GO。Qwen は論文と同じ判定で、各値は近いが同一ではない（十分性の CI 下限 0.00027 / 論文 0.00043） |

**Llama 3.2 Instruct だけずれる理由**: chat テンプレートが実行日を `Today Date: 12 Oct 2026` としてシステム部分に入れるため、論文の実行日とプロンプトが異なる。再現性に関わる事実なので、論文側での扱い（実行日の記録、固定日付の指定など）は別途検討が必要（本作業では論文の設定・コードは変更していない）。

### 3.4 画面

ヘッドレスブラウザ（Chromium）で 11 画面 × ライト / ダークを開き、JavaScript のエラーなし。測り方（ギャラリー、合計尤度、729 VAD、話題統制）、④ のファミリー切り替え、⑤ の 3 実験 × モデル切り替えを操作して確認した。

## 4. 運用で気づいたこと

- Behavioral は GPU 律速（729 候補 × 語彙全体の logits）。6 並列にしても全体は速くならず、GPU メモリが 142 GB に達したので 2 並列に戻した。V1 は CPU 律速なので、Behavioral と同時に走らせると全体が短くなる。
- 実験の管理プロセスが落ちると、`demo_run.json` が running のまま残る。管理プロセスの PID を記録し、生きていなければ「中断」と表示するようにした。
- 試行錯誤の途中で作った少量実行・中断した実行のディレクトリ（本作業で作ったもののみ）は削除した。現在残っているのは完了した 20 件だけ。

## 5. 論文の結果とデモの結果が混ざっていないことの確認（2026-10-12）

| 確認 | 方法 | 結果 |
|---|---|---|
| 論文の結果ファイルが変わっていない | デモが読む論文ファイル 35 件の SHA-256 を、作業前（2026-10-11 15:53 UTC）に `replay.json` に記録した値と照合 | 35 件すべて一致 |
| 論文側のコード・設定・結果に変更がない | `git status` / `git diff`（`results`, `behavioral`, `v1`〜`v3`, `iclr2027`, `src`, `configs`, `scripts`） | 変更なし |
| デモが論文の結果ディレクトリに書いていない | 作業開始以降に更新されたファイルをリポジトリ全体で列挙 | `demo/` 以外は `docs/demo_*`、`tests/test_demo_*`、`CLAUDE.md` のみ。`results/`（logs・archive を含む）、`*/results/`、`iclr2027/` への書き込みは 0 |
| デモの書き込み先 | デモのコード中のすべての書き込み箇所と、設定の `outputs` / `experiments.root` | すべて `demo/` 配下。読み取り元（`sources`）に `demo/` 配下はない |
| 論文スクリプトの再実行の出力先 | 20 件の実行コマンドの `--out-dir` と、V3 用設定の `output` | すべて `demo/cache/experiments/<実験>/<モデル>/<run_id>/out/` |
| 論文の集計が将来デモの結果を拾わない | 論文の集計・Stage コードの再帰的な走査と `demo/` への言及を検索 | 走査は各 Stage の `results/` か `data/raw/` に限られ、`demo/` への言及はない。提出用パッケージ（`scripts/package_submission_code.py`）の対象にも `demo/` は含まれない |
| 画面で混ざらない | 再計算データ（`/api/experiments`）を読む箇所 | 画面 ⑤ の関数だけ。論文の図は `replay.json`（論文ファイルのみから生成）だけを使う。画面 ⑤ では再計算（点線・「デモ再計算」）と論文値（灰色・「論文（参照）」）を別の図に分ける |

注意点: 提出用パッケージは `tests/` を丸ごと含むため、`tests/test_demo_*.py` も同梱される。これらは `demo/` を import するので、パッケージ内では収集エラーになる（論文の結果には影響しない）。
