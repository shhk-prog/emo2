# Business Overview: emo2

## 目的と研究課題

本リポジトリは、LLM の情動関連内部表現と、VA（Valence–Arousal）の自己報告との関係を測る実験基盤である。人間が評定済みの感情刺激（EmoBank VAD、AIPsy 4-split）に対し、モデルの操作的な認識出力と操作的な自己報告出力を測り、内部表現と因果的な利用を一続きの証拠階層として検証する。

中心 RQ（`README.md` §1）: LLM の情動関連内部表現は自己報告とどのように結びついており、その関係はタスク、事後学習、計算過程を通じてどう変わるか。

中心的主張は、自己報告は表現と系統的に結びつくが、その対応は部分的でタスク依存であること、Base–Instruct 間で再編が見られること、因果的な影響は特定の層と計算段階に集中すること、の 3 点である。

## 測定の境界

- 測るのは、標準化プロンプトへのモデル出力と、その隠れ状態・介入応答である。モデルが主観的な感情を経験するかどうかは仮説にしない（AGENTS.md §2.1）。
- 認識（テキストから人間の感情を推定する課題）と反応（刺激提示後の自己報告の変位）は独立したセッションで測り、混同しない（AGENTS.md §2.2、§2.3）。
- 主測定は自由生成ではなく、候補 JSON の条件付き対数尤度から求める Softmax 期待値 E[V]、E[A] である。Behavioral と V1 は 9³ = 729 の VAD、V2 と V3 は 9² = 81 の VA を用いる。両空間の絶対値は直接比較しない。

## 証拠階層（4 Stage）

| Stage | 役割 | 問い |
|---|---|---|
| Behavioral | 共変動（導入現象） | 制御された情動変化に対し、Reader と Self は出力レベルで連動するか |
| V1 | 表現と因果的重複 | 同一モデル内で、因果に関わる表現と介入感受性サイトはどれほど重なるか |
| V2 | 事後学習に伴う再編 | Base と Instruct の間で、幾何・共有性・分布回復はどう変わるか |
| V3 | 因果的利用可能性 | Instruct 側の層と生成段階のどこで、情動情報が自己報告に測定可能な影響を与えるか |

## 対象モデル

- `primary_small`（主解析）: Qwen 2.5 1.5B、Llama 3.2 1B、Gemma 3 1B、OLMo 2 1B の Base–Instruct 対。固定 revision（コミット SHA）は `configs/models.yaml` に記録されている。
- `scale_validation`（補助）: Mistral 7B の Base–Instruct 対。Primary の主表には混ぜない。
- `scale_3b`、`scale_7b`（ablation）: 成果物は `results/ablation/{model_set}/` に物理分離する。

## データ

| データ | 用途 |
|---|---|
| EmoBank 3-way（`v1/data/processed/stimuli_vad_3way.csv`） | Behavioral の本番刺激。V1 Phase A と V2 では test1k 版 |
| AIPsy 4-split（`v1/data/processed/aipsy_4split_all.csv`） | Behavioral、V1、V3 の刺激。V3 は臨床・中立の 192 対だけを使う |
| V1 Phase B 統制（`v1/data/processed/v1_e5_semantic_controls.csv`） | V1 Phase B の意味統制 |

原データは読み取り専用とし、加工結果は `data/processed/` に新規出力する（AGENTS.md §1.2）。

## 成果物の利用者

- 研究者（再現と追加実験）: 統合 CLI と本番ラッパで Stage を実行し、結果は `results/` に追記専用で残す。
- 論文読者: ICLR 2027 投稿論文（英語版 `iclr2027/ICLR_2027/iclr2027_conference.tex`、日本語版 `iclr2027_conference_JP.tex`）。論文の表は `results/derived/` の集計から生成する。
- デモの閲覧者: ブラウザデモ（`demo/`）。論文の数値を表示し、必要に応じて 8 モデルの計測・ステアリングを行う。デモ専用の計算結果は主解析の外として保存しない。

## 進行中の作業（intent `261116-jp-paper-review`）

日本語版論文 `iclr2027_conference_JP.tex` の精査と修正。主な内容は次のとおり。

- Overleaf でのコンパイルエラーの修正
- 本文を 10 ページ以内に収める
- 査読指摘（56jh、ncUV、Vt8r）への対応
- ICLR 2027 の採録水準への精査

修正は日本語版だけに行い、修正箇所は赤字と LaTeX コメント（修正日時、対応する指摘、修正前の文）で残す。

並行して、rebuttal の再解析（R1–R7、G1–G5、U0 の基盤）が `scripts/rebuttal/` と `configs/rebuttal_*.yaml` で進んでいる。これらは主解析を置き換えず、感度分析・追加解析として別 run に保存する。

## 運用上の制約（業務ルール）

- 再現性と原データの完全性を、実装の速さより優先する（AGENTS.md §0）。
- `results/raw/`、`**/results/derived/` は追記専用。再実行は別 `run_id` で行う。
- GPU を使う実行は、事前に承認を得る（AGENTS.md §1.7）。本スキャンでは実行していない。
- モデル ID、revision、dtype は `configs/models.yaml` を唯一の正本とし、コードに直書きしない（一部に例外があり、`developer-scan.md` の Technical Debt Signals を参照）。
- 実験仕様（刺激、モデル、プロンプト、推論パラメータ、指標、統計モデル）の変更は `docs/decision_log.md` に記録する。
