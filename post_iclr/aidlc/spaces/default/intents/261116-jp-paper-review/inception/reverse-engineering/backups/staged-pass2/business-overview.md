# Business Overview: emo2

## 目的と研究課題

本リポジトリは、LLM の情動関連内部表現と、VA（Valence–Arousal）の自己報告との関係を測る実験基盤である。人間が評定済みの感情刺激（EmoBank VAD、AIPsy 4-split）に対し、モデルの操作的な認識出力と操作的な自己報告出力を測り、内部表現と因果的な利用を一続きの証拠階層として検証する。

中心 RQ（`README.md` §1）: LLM の情動関連内部表現は自己報告とどのように結びついており、その関係はタスク、事後学習、計算過程を通じてどう変わるか。

中心的主張は、自己報告は表現と系統的に結びつくが、その対応は部分的でタスク依存であること、Base–Instruct 間で再編が見られること、因果的な影響は特定の層と計算段階に集中すること、の 3 点である（論文の主張。本走査は論文本文を読んでいない。previous scan, not re-verified）。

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
| AIPsy 4-split（`v1/data/processed/aipsy_4split_all.csv`） | Behavioral、V1、V3、rebuttal の刺激。V3 は臨床・中立の 192 対だけを使う |
| V1 Phase B 統制（`v1/data/processed/v1_e5_semantic_controls.csv`） | V1 Phase B の意味統制 |

原データは読み取り専用とし、加工結果は新しい出力先に作る（AGENTS.md §1.2）。

## 成果物の利用者

- 研究者（再現と追加実験）: 統合 CLI と本番ラッパで Stage を実行し、結果は `results/` に追記専用で残す。
- 論文読者: ICLR 2027 投稿論文。英語版 `iclr2027/ICLR_2027/iclr2027_conference.tex`（日本語の行を含まない）、日本語版 `iclr2027/ICLR_2027/iclr2027_conference_JP.tex`（凍結原稿。本 intent では編集しない）。論文の表は `iclr2027/ICLR_2027/tables/` を読む（詳細は `architecture.md`）。
- デモの閲覧者: ブラウザデモ（`demo/`）。論文の数値を表示し、必要に応じて 8 モデルの計測・ステアリングを行う。デモ専用の計算結果は主解析の外として保存しない。

## 進行中の作業（intent `261116-jp-paper-review`、slug `jp-paper-review`）

日本語版論文 `iclr2027_conference_JP.tex` の精査と修正。主な内容は次のとおり。

- Overleaf でのコンパイルエラーの修正
- 本文を 10 ページ以内に収める（ページ数は OpenReview の PDF で数え、付録と参考文献を含めない。`project.md` の Corrections）
- 査読指摘（56jh、ncUV、Vt8r）への対応
- ICLR 2027 の採録水準への精査

修正は日本語版だけに行い、修正箇所は赤字と LaTeX コメント（修正日時、対応する指摘、修正前の文）で残す（`project.md` の Corrections）。赤字の数え方は `developer-scan.md` の Technical Debt Signals を参照（`{\color{red}` 94 件、`\textcolor{red}` 16 件、合計 110 件）。

## rebuttal の現状（走査時点、結果ディレクトリと作業記録から確認）

rebuttal は主解析を置き換えず、感度分析・追加解析として別 run に保存する。以下は manifest と `summary.json` の読み取り結果（2026-11-17 JST 時点）。

| 項目 | 状態 | 主な根拠 | 注意 |
|---|---|---|---|
| R1 V3 State Induction Gate の表と閾値感度 | 完了。Valence、Arousal、overall とも NO_GO（target layer 14）。保存値と一致 | `results/rebuttal/r1_v3_gate/20261112T082041Z_*/summary.json` | `replicate_1` の `completed_at` が 2026-09-21 と記録される（実行日より前。日付の誤記か未確認） |
| R2 行動的 Reader–Self 結合の再解析 | 完了。保存値の再現が一致（最大差 1.3e-15） | `r2_behavioral_coupling/20261112T083127Z_*/summary.json` | 8 モデルで、Δ 結合の中央値は A 0.824、D 0.912、V 0.782 |
| R2b 語数交絡の感度分析（CPU） | 完了（`r2b_wordcount_001`） | `r2b_wordcount_control/r2b_wordcount_001/summary.json` | 「正の相関が残る」は語数交絡の排除を意味しない（記録の文言） |
| R2c 本文から再計算した語数（CPU） | 完了（`r2c_wordcount_001`） | `r2c_wordcount_recomputed/r2c_wordcount_001/summary.json` | R2b の保存結果を置き換えない |
| R3 最頻値による再解析と平坦化の診断 | 完了 | `r3_mode_flatness/20261112T083337Z_*` | 数値は今回読んでいない（キーの確認のみ） |
| R4 V1 介入効果の自然差に対する相対値 | 完了 | `r4_v1_natural_shift/20261112T083211Z_*` | 再現の入力は `iclr2027/ICLR 2027_JP/tables/` の表（読み取り） |
| R5 V1 E2 の分解と E4 注入の診断 | 完了 | `r5_v1_alignment/20261112T083215Z_*` | 同上 |
| R6 Table 22（E4）の Primary 行と H1 の 2 基準 | 完了。Table 22 の 8 モデル全部で Primary 行の q 値は最小 0.353（有意な行なし）。H1 は literal（P.49 の字句）0/6、符号整列の事後基準 2/6 | `r6_corrections/20261112T081900Z_*/summary.json` | manifest に `status` キーがない。符号整列の基準は 2026-09-25 に導入され、事前指定ではないと記録される（`reanalysis.py` の `h1_criteria` の docstring） |
| R7 本文用の図（GPU 不要） | 完了（2 回の run） | `r7_figures/20261112T082450Z_*`、`20261112T082528Z_*` | 図の PDF、PNG は中身を開いていない |
| R8 付録の補足表（論文が読む表） | 生成先は `iclr2027/ICLR_2027/tables/` | `scripts/rebuttal/r8_appendix_supplement_tables.py` | `--out-dir` 必須 |
| G1-a 行動の再採点（8 モデル）と CPU 後処理 | 再採点は 8 モデル分（Qwen Base は `g1_beh_qwen_base_001`、他は `g1a_*_001`）。Qwen Base の正式な後処理は `g1_post_qwen_base_002` と `_004`（`_001` は変換名が二重で無効、`_003` は環境記録の検証で不合格のまま保存） | `g1_scoring/`、`docs/decision_log.md` | 他モデルの後処理は一部のみ（`decision_log.md` の 2026-11-13、11-14 の行） |
| G1 環境差検証（Qwen Base、40 刺激、別 GPU） | 完了。判定は O2a（判定基準は実行前に固定） | `g1_env_comparison/g1_env_check/g1_env_compare_001/summary.json` | 期待値差は最大 0.0102。`iag-02` の失敗 run（CUDA OOM）は残る |
| G1-b V3 Gate の再採点（GPU）と CPU 後処理 | 完了。`g1b_qwen_001`、後処理 `g1b_post_qwen_001`（58 テスト行、全検査合格） | `g1_scoring/g1b_*` | `docs/rebuttal_r2c_g1b_postprocess/task.md` は「GPU 本番は未実行」と書く（古い記録） |
| G2 V3 陽性対照 | 本番は未実行。dry-run の測定は 5 件（`g2_qwen_dry_001`、`002`、`004`、`006`、`007`）。τ は 0.0166、0.0138（旧方式）、0.0、0.0、0.0（batch_aligned） | `g2_positive_control/*/s2_check.json` | `configs/rebuttal_g2.yaml` は `s2_tolerance: 0.0` と `gn2_criteria` を持つ。`pending_and_approvals.md`（2026-11-16）は null と書く（古い記録） |
| G3 独立データでの Gate 再評価 | 実装と config 完了。結果なし。`upstream` の値は全部 null（split_seed、selection_protocol、control_seed など） | `configs/rebuttal_g3.yaml`、`docs/rebuttal_g2_g5_implementation/` | 本番前に、未確定値の固定と個別承認が必要 |
| G4 自由生成と固定候補の比較 | 実装と config 完了。結果なし。`upstream` は null | `configs/rebuttal_g4.yaml` | 同上 |
| G5 E4 の再設計（絶対状態の置換と陽性対照） | 実装と config 完了。結果なし。`upstream` は null | `configs/rebuttal_g5.yaml` | 同上 |
| U0 共通基盤（GPU 前の検査、承認記録、run 記録、保護） | 実装完了（記録上の CPU テスト数 284）。実機のモデル経路は未実行 | `scripts/rebuttal/u0_*.py`、`configs/rebuttal_u0.yaml` | テストの合格は記録の引用（今回は未実行） |

## 前回の走査からの変更点

- rebuttal の結果ディレクトリは、ファイル数 162（前回）から 392、サイズ 47 MB から 105 MB になった（G1-a の全 8 モデル、G1-b、G2 の dry-run、R2c、R7 の追加による）。
- G1-a は Qwen Base だけだったが、今は 8 モデルの再採点がある（後処理は一部のモデル）。
- G1-b（V3 Gate の代替採点）は、前回の「未実施」から完了に変わった。
- G2 は設定と dry-run の測定があり、G3–G5 は実装と config まで（run なし）。

## 運用上の制約（業務ルール）

- 再現性と原データの完全性を、実装の速さより優先する（AGENTS.md §0）。
- `results/raw/`、`**/results/derived/` は追記専用。再実行は別 `run_id` で行う。rebuttal の `results/rebuttal/` も追記専用として扱う（U0 の保護設定の `roots` に含まれる）。
- GPU を使う実行は、事前に承認を得る（AGENTS.md §1.7）。承認は run_id ごとに個別に行う（`docs/rebuttal_g2_g5_implementation/pending_and_approvals.md`）。
- モデル ID、revision、dtype は `configs/models.yaml` を唯一の正本とし、コードに直書きしない（例外は `developer-scan.md` の Technical Debt Signals を参照）。
- 実験仕様（刺激、モデル、プロンプト、推論パラメータ、指標、統計モデル）の変更は `docs/decision_log.md` に記録する。
