# Component Inventory

各見出しは、`reverse-engineering-timestamp.md` の Scope of Analysis で使う構成要素名と一致させている。「解析範囲」は、この走査での深さを示す（深い＝内容を読んで確認、浅い＝名前と関数一覧のみ、未読＝ファイル名のみ）。

## 構成要素一覧

### 統合CLI
- **責務**: Stage の子プロセス起動、`--model-set` と family の解決、V3 の gate 判定、本番データの件数ログ。
- **主なファイル**: `src/affective_empathy_eval/run.py`（411 行）
- **依存**: モデル登録、保存と完了判定（子プロセス経由）
- **解析範囲**: 深い（ヘッダ、引数定義、実行順と件数の定数、関数一覧）

### 尤度計算
- **責務**: 候補 JSON の条件付き対数尤度、Softmax 期待値 E[V]、E[A]、分布間距離（EMD、W1、JSD）、プロトコル検証。
- **主なファイル**: `src/affective_empathy_eval/likelihood.py`（710 行）
- **依存**: PyTorch、transformers（間接）、scipy、POT（間接）
- **解析範囲**: 一部深い（ヘッダ、候補生成関数、公開関数一覧。本体の尤度計算は未読）

### 活性化フックと介入
- **責務**: 隠れ状態の取得、加算注入、部分空間除去、因果的影響の推定。
- **主なファイル**: `src/affective_empathy_eval/models/hooks.py`（379 行）、`models/adapters.py`（259 行）、`interventions.py`（225 行）、`intervention.py`（159 行）、`probing.py`（197 行）、`extraction.py`（374 行）
- **依存**: モデル登録
- **解析範囲**: 浅い（関数・クラス一覧のみ）

### モデル登録
- **責務**: `configs/models.yaml` の読込、family と model set の解決、pinned revision の提供、層数と隠れ次元の静的表。
- **主なファイル**: `src/affective_empathy_eval/models/registry.py`（497 行）、`models/__init__.py`
- **依存**: 設定ファイル
- **解析範囲**: 浅い（関数一覧と、モデル ID 対応表の grep のみ）

### 保存と完了判定
- **責務**: 結果の封筒を書く、完了判定、既存ファイルのアーカイブ、出力先とログ先の解決、manifest。
- **主なファイル**: `src/affective_empathy_eval/io.py`（226 行）、`manifests.py`（366 行）、`schemas.py`
- **依存**: なし（共有ライブラリ内で使われる）
- **解析範囲**: 浅い（関数一覧のみ）

### 再解析基盤
- **責務**: rebuttal の再解析（R1–R7）の実行記録（git SHA、SHA-256、manifest）と統計関数、採点バリアントの確率計算。
- **主なファイル**: `src/affective_empathy_eval/reanalysis.py`（411 行）、`scoring_variants.py`（147 行）
- **依存**: 尤度計算（間接）、統計
- **解析範囲**: 深い（docstring、関数一覧）。`scoring_variants.py` は浅い

### U0共通基盤
- **責務**: GPU 実行の事前検査（承認の記録、SLURM ジョブ ID）、G2 から G3 への受け渡し検証、保護（protection）、記録、分割、統計。
- **主なファイル**: `scripts/rebuttal/u0_config.py`、`u0_gates.py`、`u0_model.py`、`u0_protection.py`、`u0_records.py`、`u0_runs.py`、`u0_split.py`、`u0_stats.py`、`u0_synthetic.py`
- **依存**: 再解析基盤、モデル登録
- **解析範囲**: 深い（`u0_gates.py` の docstring と例外クラス）。他 8 件は一覧のみ

### 論文集計
- **責務**: 各 Stage の derived を読み、19 列へ揃え、論文用 CSV と LaTeX を作る。
- **主なファイル**: `src/affective_empathy_eval/paper_summary/`（`schema.py` 215 行、`common.py` 172 行）、`scripts/build_all_paper_summaries.py`（370 行）、`scripts/generate_paper_results_tables.py`（97 行）、`scripts/summarize_*.py`（5 件）、各 Stage の `build_paper_summary.py`
- **依存**: 各 Stage の derived
- **解析範囲**: 浅い（ヘッダと出力先の grep のみ）

### Behavioral段
- **責務**: EmoBank と AIPsy での Base–Instruct の出力変位と Reader–Self 連動の測定。
- **主なファイル**: `behavioral/primary/run_behavioral_emobank.py`（666 行）、`run_behavioral_aipsy.py`（574 行）、`behavioral/analysis/`（3 件）
- **依存**: 尤度計算、モデル登録、保存と完了判定
- **解析範囲**: 浅い（一覧と行数のみ）

### V1段
- **責務**: decodability、幾何、意味統制感度（Phase B）、因果マップと交換可能性（Phase C）、課題特異化（E6）。
- **主なファイル**: `v1/primary/run_phase_a.py`（1339 行）、`run_phase_b.py`（778 行）、`run_phase_c.py`（1837 行）、`phase_c/`、`prepare_v1_phase_b_controls.py`
- **依存**: 尤度計算、活性化フックと介入、保存と完了判定
- **解析範囲**: 浅い（一覧と行数のみ）

### V2段
- **責務**: Base と Instruct の幾何再編、ピーク解離、2D OT 分布回復（RQ1–RQ4）と confirmatory LMM。
- **主なファイル**: `v2/primary/run_rq1_rq2_cross_decoding.py`（783 行）、`run_rq3_causal_map.py`（1222 行）、`run_rq4_recovery_patching.py`（1019 行）、`run_confirmatory_analysis.py`（823 行）
- **依存**: 尤度計算、活性化フックと介入、保存と完了判定
- **解析範囲**: 浅い（一覧と行数のみ）

### V3段
- **責務**: 状態誘導ゲート（RQ1、GO/NO-GO）、時空間 4-Map（RQ2）、mediated attenuation（RQ3）、確証的再現。
- **主なファイル**: `v3/primary/run_rq1_state_induction.py`（1157 行）、`run_rq2_spatiotemporal_maps.py`（822 行）、`run_rq3_path_mediation.py`（1033 行）、`run_confirmatory_replication.py`（1587 行）
- **依存**: 尤度計算、活性化フックと介入、保存と完了判定、統合CLI（gate 判定）
- **解析範囲**: 浅い（一覧と行数のみ）

### 論文原稿
- **責務**: ICLR 2027 投稿論文（英語版、日本語版、旧稿）と、表・図の入力。
- **主なファイル**: `iclr2027/ICLR_2027/`（`iclr2027_conference_JP.tex`、`iclr2027_conference.tex`、`iclr2027_conference_JP_moto.tex`、`iclr2027_conference_JP copy.tex`、`figures/`、`tables/`、`review.md`、`review2.md`）、`iclr2027/tables/`（追跡）、`iclr2027/ICLR 2027_JP/`
- **依存**: 論文集計の表、rebuttal の表（r8）
- **解析範囲**: 浅い（`\input`、`\includegraphics`、赤字行数の grep のみ）

### デモサーバ
- **責務**: 論文の数値の表示、8 モデルの計測とステアリング、フル実験の起動（任意）。
- **主なファイル**: `demo/app/server.py`（295 行）、`service.py`（286 行）、`engine.py`（391 行）、`experiments.py`（681 行）、`protocols.py`（40 行）、`demo/scripts/`（4 件）
- **依存**: 尤度計算、モデル登録、論文の事前計算データ
- **解析範囲**: 深い（docstring、HTTP ルート一覧）。その他は浅い

### デモ画面
- **責務**: ブラウザの画面（stdlib サーバに載る vanilla JS）。
- **主なファイル**: `demo/web/index.html`、`demo/web/style.css`、`demo/web/js/`
- **依存**: デモサーバ
- **解析範囲**: 未読（ファイル名のみ）

### テスト
- **責務**: 測定プロトコル、保存、モデル登録、統計、rebuttal の各ゲート、デモの単体試験。
- **主なファイル**: `tests/`（46 モジュール、`conftest.py` と fixtures を含む）、`v1/tests/`（5 件）、`v3/tests/`（1 件）
- **依存**: 共有ライブラリ、stage スクリプト
- **解析範囲**: 浅い（モジュール数と関数数の grep のみ）

### 設定ファイル
- **責務**: モデル定義、各 Stage の実験パラメータ、rebuttal の設定、デモ設定。
- **主なファイル**: `configs/models.yaml`（131 行）、`configs/v1_experiments.yaml`、`configs/v2_experiments.yaml`、`configs/v3_experiments.yaml`、`configs/scale_validation.yaml`、`configs/rebuttal_*.yaml`、`demo/configs/demo.yaml`
- **依存**: なし
- **解析範囲**: 深い（`models.yaml` の先頭 50 行。他は未読）

### ビルドと依存関係
- **責務**: パッケージ定義、依存の固定、lint と pytest の設定、Python 版の固定。
- **主なファイル**: `pyproject.toml`、`uv.lock`、`requirements.txt`、`setup_env.sh`、`.python-version`、`.gitignore`
- **依存**: なし
- **解析範囲**: 深い（全文と主要ライブラリの版）

### 補助ツール
- **責務**: 報告用の小さな集計（統計、Markdown 表、arousal 統計）。
- **主なファイル**: `tools/reporting/get_stats.py`、`get_md_tables.py`、`get_arousal_stats.py`
- **依存**: なし
- **解析範囲**: 未読（ファイル名のみ）
