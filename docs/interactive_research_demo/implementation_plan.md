# 実装計画: 研究デモ（demo/）

作成日: 2026-10-12

## 目的

ICLR 2027 投稿稿（`ICLR_2027.pdf`）と既存コードから、研究室外の聴衆にも結論がわかる「動く」デモを `demo/` に作る。
結論は「行動の一致 ≠ 表現の共有 ≠ 因果的利用」。既存の設計ドラフト `demo/SPEC.md`（v0.2）に沿い、未決事項はユーザーに確認して決めた。

## 決定事項（2026-10-12 ユーザー確認）

| 項目 | 決定 |
|---|---|
| GPU | デモ推論とキャッシュ生成に cuda:0（H200）を使ってよい。CPU では 1 回約 30 秒かかるため |
| α の範囲 | 標準は論文の事前登録範囲 |α| ≤ 1。「デモ専用・主解析外」と表示したうえで ±8 まで拡張する。結果は保存しない |
| その他（SPEC の推奨案を採用） | Live モデルは Qwen 2.5 1.5B（Base / Instruct）のみ。サーバは標準ライブラリ（依存追加なし）。言語は日本語 |

## 方針

1. **新しい測定ロジックを書かない**（AGENTS.md 1.6）。尤度・プロンプト・フック・方向推定は `src/affective_empathy_eval` の関数を呼ぶだけにする。
2. **論文の数値は再計算せず読むだけ**にする。`results/derived/paper_summary` と保存済みの生データ（behavioral raw、v3 raw）から JSON を作り、入力の SHA-256 を記録する。
3. **測定プロトコルは固定**する（81 VA、token mean、T = 1.0、層 d = 0.5 → 14、seed 42、train 0.7）。設定は `configs/v3_experiments.yaml` と `configs/models.yaml` から読む。
4. **論文の値とライブの値を画面上で区別**する。否定的な結果（V1 の特異性なし、V2 Recovery のファミリー差、V3 NO GO）も隠さない。
5. **モデルが無くても動く**ようにする（論文データ ＋ 入力例のキャッシュ）。

## 構成

- `demo/app/engine.py`: 推論層（モデルの遅延ロード、81 VA 分布、隠れ状態の取得、方向注入）
- `demo/app/service.py`: API の中身（入力検証、メモリ内キャッシュ、キャッシュモード）
- `demo/app/server.py`: `http.server` による JSON API と静的配信
- `demo/web/`: 7 画面（はじめに、測り方、① 行動、② 表現、③ Base と Instruct、④ 因果、まとめ）
- `demo/scripts/`: Replay JSON、ステアリング方向、入力例キャッシュの生成
- `tests/test_demo_service.py`: API 層と Replay JSON のテスト（モデル不要）

## 検証計画

- Replay: 生データから再計算した rΔ が論文表 B5 と一致すること
- Live: デモの出力が `evaluate_expected_va_from_prompt` と一致すること（6 条件）
- 方向推定: Reader / Self 方向の cos 類似度が論文の RQ1 の値に近いこと
- 画面: ヘッドレスブラウザで全段階を表示し、コンソールエラーがないこと
- `pytest`、`ruff check`、`ruff format --check`
