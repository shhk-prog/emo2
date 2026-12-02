# Component Inventory

各見出しは、`reverse-engineering-timestamp.md` の Scope of Analysis で使う構成要素名と一致させている（比較は文字列の完全一致）。「解析範囲」は、この走査での深さを示す。

- 深い: 内容を読んで確認した（前回走査の読了分は「pass 1 の読了の引き継ぎ」と明記する）。
- 浅い: 名前、docstring、定義の一覧、grep の範囲だけを確認した。
- 未読: ファイル名だけを確認した。

## 構成要素一覧

### 統合CLI
- **責務**: Stage の子プロセス起動、`--model-set` と family の解決、V3 の gate 判定、本番データの件数ログ。
- **主なファイル**: `src/affective_empathy_eval/run.py`（411 行）
- **依存**: モデル登録、保存と完了判定（子プロセス経由）
- **解析範囲**: 深い（pass 1 の読了の引き継ぎ: ヘッダ、引数定義、実行順と件数の定数、関数一覧。今回は再読していない）

### 尤度計算
- **責務**: 候補 JSON の条件付き対数尤度、Softmax 期待値 E[V]、E[A]、分布間距離（EMD、W1、JSD）、プロトコル検証。
- **主なファイル**: `src/affective_empathy_eval/likelihood.py`（710 行。作業ツリーで変更あり: G1 用の `raw_recorder` 引数の追加、既定は None）
- **依存**: PyTorch、transformers（間接）、scipy、POT（間接）
- **解析範囲**: 一部深い（pass 1 の読了の引き継ぎ: ヘッダ、候補生成関数、公開関数一覧。本体の尤度計算は未読）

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
- **責務**: rebuttal の再解析の実行記録（run_id、Git SHA と未コミット変更、設定ハッシュ、入力と出力の SHA-256、manifest）と、統計関数（相関、偏相関、ペア単位ブートストラップ、群内並べ替え、H1 の 2 基準）。
- **主なファイル**: `src/affective_empathy_eval/reanalysis.py`（411 行、今回全文を読了）
- **依存**: 統計（numpy、pandas、yaml）。`scoring_variants.py` と併用
- **解析範囲**: 深い（全文。主な確認点は `ReanalysisRun.start` が既存の出力先を拒否すること、`_target` が既存ファイルと入力ファイルへの書き込みを拒否すること、`finish` が `role`、`replaces_primary_analysis: false`、`git_dirty_paths` を書くこと、`h1_criteria` が 2 つの基準を分けて返すこと）

### 採点バリアント
- **責務**: 候補ごとの summed log-likelihood とトークン数から、代替スコア（mean、sum、mode、温度スイープ）の候補確率と期待値、平坦さの診断を求める純関数。
- **主なファイル**: `src/affective_empathy_eval/scoring_variants.py`（147 行、今回全文を読了）
- **依存**: numpy。G1 の後処理（`g1_postprocess_*.py`）が使う
- **解析範囲**: 深い（全文。`ScoreVariant` の検証、`variants_from_config` の名前の重複検査、`base_scores` の `m_c = 0` の扱い、`mode_onehot_last_axis` の同点規則（先頭）を確認）

### U0共通基盤
- **責務**: GPU 実行の事前検査（承認の記録、SLURM ジョブ ID、環境の固定）、G2 から G3 への受け渡し検証、保護（実行前後のダイジェスト比較）、manifest と run_id の記録、分割（pair_id 単位）、統計、batch_aligned の捕捉。
- **主なファイル**: `scripts/rebuttal/u0_config.py`（152）、`u0_gates.py`（351）、`u0_model.py`（734）、`u0_protection.py`（225）、`u0_records.py`（325）、`u0_runs.py`（573）、`u0_split.py`（148）、`u0_stats.py`（271）、`u0_synthetic.py`（196）。設定 `configs/rebuttal_u0.yaml`
- **依存**: 再解析基盤、モデル登録（`u0_model.py` は固定 revision の読込）。`u0_*` は兄弟モジュールを `sys.path` 経由で import する
- **解析範囲**: 深い（設定 `configs/rebuttal_u0.yaml` は全文。`u0_gates.py` は pass 1 の docstring と例外クラスを引き継ぎ。他 8 モジュールは docstring と定義の一覧のみ）

### Rebuttal Results Store
- **責務**: rebuttal の実行結果（manifest、要約 `summary.json`、CSV、NPZ、図）の保存。run ごとの新しいディレクトリ。
- **主なファイル**: `results/rebuttal/`（12 解析ディレクトリ、392 ファイル、105 MB、未追跡。`.gitignore` の `results/raw` 等には一致しない）
- **依存**: 再解析基盤、U0 共通基盤、rebuttal の設定（`configs/rebuttal_*.yaml`）、入力の結果（`behavioral/`、`v1/`、`v3/` の `results/`）
- **解析範囲**: 深い（manifest 50 件を全件読了。`summary.json` 28 件のうち主要な判定キーを読了。CSV、NPZ、PNG、PDF は開いていない）

#### 解析ディレクトリと run の区分（今回確認）

| 解析ディレクトリ | run | 区分 | 状態（manifest） | 備考 |
|---|---|---|---|---|
| `r1_v3_gate/` | `20261112T082041Z_bb1560c_b9bc01dc_6004e733` | 完了 | completed | NO_GO（valence、arousal、overall）、保存値と一致 |
| `r2_behavioral_coupling/` | `20261112T083127Z_bb1560c_b9bc01dc_96110ab5` | 完了 | completed | 保存値の再現が一致 |
| `r2b_wordcount_control/` | `r2b_wordcount_001` | 完了（CPU の感度分析） | completed | 仕様は実行前に `decision_log.md` へ |
| `r2c_wordcount_recomputed/` | `r2c_wordcount_001` | 完了（CPU の感度分析） | completed | 仕様は実行前に `decision_log.md` へ |
| `r3_mode_flatness/` | `20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f` | 完了 | completed | 数値は未読（キーの確認のみ） |
| `r4_v1_natural_shift/` | `20261112T083211Z_bb1560c_b9bc01dc_7a570953` | 完了 | completed | 再現の入力は `iclr2027/ICLR 2027_JP/tables/` の表 |
| `r5_v1_alignment/` | `20261112T083215Z_bb1560c_b9bc01dc_ebf71a3f` | 完了 | completed | 同上。`summary.json` が大きい（75 KB） |
| `r6_corrections/` | `20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0` | 完了 | status なし | Table 22 の Primary 行、H1 の 2 基準。manifest に `status` と `error` がない |
| `r7_figures/` | `20261112T082450Z_bb1560c_b9bc01dc_56f848fb`、`20261112T082528Z_bb1560c_b9bc01dc_7db77b3b` | 完了（2 回） | completed | GPU 不要。図の出力 |
| `g1_scoring/` | `g1_beh_qwen_base_001`（Qwen Base の再採点） | 本番（GPU） | completed | 他 7 モデルの再採点は `g1a_*_001` |
| `g1_scoring/` | `g1a_{gemma,llama,olmo}_{base,instruct}_001`、`g1a_qwen_instruct_001` | 本番（GPU） | completed | 8 モデル中、Qwen Base を除く 7 モデル |
| `g1_scoring/` | `g1a_post_*`（後処理、CPU） | 後処理 | 一部 completed | 下表の「G1 後処理の正式性」 |
| `g1_scoring/` | `g1b_qwen_001`（V3 Gate の再採点、GPU）、`g1b_post_qwen_001`（CPU 後処理） | 本番と後処理 | completed | 後処理の検査は全合格（58 テスト行） |
| `g1_scoring/` | `g1_env_qwen_base_iag03_002` | 環境差の本番（`iag-03`） | completed | 環境差の判定（`g1_env_compare_001`）の入力 |
| `g1_scoring/` | `g1_env_qwen_base_iag03_001` | 失敗 | failed（CUDA OOM、`iag-02`） | 残す（追記専用） |
| `g1_scoring/` | `g1_smoke_001`、`g1_smoke_002` | 失敗（smoke） | failed（CUDA unknown error） | 残す |
| `g1_scoring/` | `g1_smoke_003`、`g1_smoke_004` | smoke（完了） | completed | 目的は名前から推定（未確認） |
| `g1_scoring/` | `20261112T131503Z_bb1560c_f2f58f2c_ee98bbf5`（行動）、`20261112T131538Z_bb1560c_f2f58f2c_838eba5a`（V3 gate） | 合成の dry-run（解釈しない） | completed（`dry_run` 扱い） | 名前は本番に見えるが `--dry-run`。モデル重みは読まない。`run_info.json` と各 `model_info.json` が `dry_run: true` |
| `g1_env_comparison/g1_env_check/` | `g1_env_compare_001` | 完了（CPU の比較） | completed | 判定 O2a（基準は実行前に固定） |
| `g2_positive_control/` | `g2_qwen_dry_001`（`iag-02`）、`_002`（`iag-03`、旧方式） | GPU の dry-run（τ の測定） | completed | `numerics` キーなし（旧方式、`legacy_single`）。τ = 0.0166、0.0138 |
| `g2_positive_control/` | `g2_qwen_dry_004`、`_006`、`_007`（`iag-03`、batch_aligned） | GPU の dry-run（τ の測定） | completed | τ = 0.0（3 件とも）。`_003` と `_005` は存在しない |

- **G1 後処理の正式性**（`docs/decision_log.md` の記録を確認）:
  - Qwen Base: `g1_post_qwen_base_002` と `_004` が正式（`_004` は `--allow-missing-environment` で実行。Qwen Base の G1 run に環境記録がないため）。`_001` は温度スイープを二重に作って変換名が重複したため無効（残す）。`_003` は環境記録の検証だけ不合格（残す）。
  - Qwen Instruct: `g1a_post_qwen_instruct_002` が正式。`_001` は不合格のまま残す。`_003` も存在する。
  - Gemma Base（`_001`、`_002`）、Gemma Instruct（`_001`）、Llama Base（`_001`）、Llama Instruct（`_001`、`_002`）、OLMo Base（`_001`）、OLMo Instruct（`_001`、`_002`）。正式性の判断は、各 `decision_log.md` の行を参照（今回は未確認）。
- **dry-run と失敗の扱い**: 合成の dry-run（`20261112T…`）と失敗の run は、解釈の対象にしない。残す理由は追記専用の方針による。

### Rebuttal Configs
- **責務**: rebuttal の実験仕様と実行条件を、コードに直書きせず YAML に置く。承認済みの仕様（`spec`）、実験ごとの設定（`experiment`）、未確定の値（`upstream`、null で置く）、実行時の値（`runtime`）を分ける（G2–G5）。
- **主なファイル**: `configs/rebuttal_reanalysis.yaml`（R1–R7）、`configs/rebuttal_u0.yaml`（U0）、`configs/rebuttal_g1_scoring.yaml`（G1）、`configs/rebuttal_g2.yaml`、`configs/rebuttal_g3.yaml`、`configs/rebuttal_g4.yaml`、`configs/rebuttal_g5.yaml`、`configs/rebuttal_g1_env_check_ids.txt`
- **依存**: `configs/models.yaml`（モデル ID と revision の正本）、`configs/v3_experiments.yaml`（G1-b と G3 の閾値）、各入力 `results/` の glob
- **解析範囲**: 深い（全 8 ファイルを読了。内容の要点は `architecture.md` と `api-documentation.md` を参照）

#### 設定ファイルの要点（今回読了）

| ファイル | 目的 | 主な値 | 未確定（null）の項目 |
|---|---|---|---|
| `rebuttal_reanalysis.yaml` | R1–R7 の感度分析と追加解析 | seed 42、bootstrap 1000、`output_root: results/rebuttal`、8 モデル | なし（すべて確定） |
| `rebuttal_u0.yaml` | U0 共通基盤（run_id の形式、manifest v2、保護範囲、統計、verdict の許容値） | `run_id.pattern: ^[a-z0-9][a-z0-9_-]{2,63}$`、`run_kinds: [dry_run, production, cpu_test]`、保護 roots に `results/rebuttal`、`excluded` に `261113-rebuttal-g2-g5` | なし |
| `rebuttal_g1_scoring.yaml` | G1-a（行動の再採点、8 モデル、batch 81、summed LL は float32）と G1-b（V3 Gate、family qwen、relative depth 0.5、期待レコード数 VA_81 2182、TOPIC 174、train 134、test 58）と後処理（mean、sum、mode、温度スイープ） | `attenuation_min_natural_shift: 0.05` | なし |
| `rebuttal_g2.yaml` | G2（V3 陽性対照）。モデル qwen instruct、self 課題、layer 14、`prompt_end`、`POST_MLP_RESID`、batch_aligned（`pad_to: 320`） | `environment_pin`（`iag-03`、NVIDIA H100 NVL）、`s2_tolerance: 0.0`、`gn2_criteria`（`min_n_eff` 12、`max_leverage` 0.20、`min_denominator_ratio_q025` 0.50） | `runtime.device`、`runtime.run_id`、`runtime.approval_ref`（実行時に与える） |
| `rebuttal_g3.yaml` | G3（独立データでの Gate 再評価、discovery と confirmation の 2 段階）。部位は `prompt_end`、`pre_V`、`pre_A` | 分割は 0.5 と 0.5、層化は `target_emotion`、過去分割の再構成（RQ1 は 0.7 seed 42、RQ3 は discovery 0.5 seed 42） | `upstream.split_seed`、`selection_protocol`、`control_seed`、`p_exploratory_design`、`rq2_causal_pair_ids_file`、`recalibration_reference_natural_shift`、`discovery_run`、`g2_verdict_path`、`g2_additional_approval` |
| `rebuttal_g4.yaml` | G4（自由生成と固定候補の比較）。greedy、`max_new_tokens: 50`、抽出規則 `strict_v1`、再試行なし | 成功閾値は置かない（`success_threshold: null` で明記） | `imputation_scenarios`、`argmax_tie_rule`、`pairing_rule`、`extraction_spec_sha256_approved` |
| `rebuttal_g5.yaml` | G5（E4 の再設計）。層は既存 E4 の Primary の層 1（再選択しない）、空間 vad729、条件 R、O、P、OP、陽性対照と sham | `sign_convention.primary: own_natural_difference_sign` | `fit_config`、`random_donor_spec`、`p_exploratory_design`、`identity_tolerance` |
| `rebuttal_g1_env_check_ids.txt` | G1 環境差検証の 40 刺激（事後的・探索的な選定。規則はスクリプト冒頭） | 群の内訳: A_mode_flip 22、B_large_dE 6、C_stable_ctrl 6、D_unstable_len_ctrl 6（計 40）。候補数 C=31、D=50 | なし（ファイル） |

### Rebuttal Work Records
- **責務**: rebuttal の計画、実装の状況、承認の記録、結果の解釈の記録。結果そのものではない（結果は `Rebuttal Results Store`）。
- **主なファイル**:
  - `docs/rebuttal_iclr2027/`（`implementation_plan.md`、`task.md`、`walkthrough.md`、`rebuttal_draft.md` の 4 件。2026-11-12 から 11-16 にかけての作業）
  - `docs/rebuttal_g2_batch_aligned_capture/`（`task.md`、`implementation_plan.md`、`walkthrough.md`、`gn2_criteria_candidates.md`、`evidence/`）
  - `docs/rebuttal_g2_g5_implementation/`（`task.md`、`implementation_plan.md`、`pending_and_approvals.md`、`gpu_run_commands.md`、`approval_evidence.md`、`execution_readiness.md`、`walkthrough.md`、`uncommitted_dependency_snapshot/`）
  - `docs/rebuttal_r2c_g1b_postprocess/`（`task.md`、`implementation_plan.md`、`walkthrough.md`）
  - `docs/translate_iclr2027_paper_jp/`（翻訳の作業記録 3 件）
  - `docs/decision_log.md`（rebuttal の行は 2026-11-12 から 11-14 に約 25 行。仕様変更と結果の記録。今回は rebuttal の行だけ読了）
  - `docs/jp_paper_revision/`（論文の修正の作業記録。rebuttal とは別 intent。今回は一覧のみ）
- **依存**: `Rebuttal Results Store`、`Rebuttal Configs`、論文原稿
- **解析範囲**: 深い（`docs/rebuttal_iclr2027/` の `implementation_plan.md`、`task.md`、`walkthrough.md` の全文、`rebuttal_draft.md` の見出し、`docs/rebuttal_g2_g5_implementation/task.md` と `pending_and_approvals.md` の全文、`docs/rebuttal_g2_batch_aligned_capture/task.md`、`docs/rebuttal_r2c_g1b_postprocess/task.md` の全文、`decision_log.md` の rebuttal 行）

#### 作業記録の主な内容と、結果との食い違い（今回確認）

- `docs/rebuttal_iclr2027/walkthrough.md`（2026-11-12）: 主な発見は次のとおり。
  - スコアリング: 全候補が同じ長さなので、mean→softmax は summed に温度 m の softmax と厳密に等価（m は family で異なる）。草稿の根拠説明（C.8.1）は誤りと記録。
  - 行動結合: カテゴリーを統制しても残るが、Writer、Neutral のみ、ペア入替の null でも同程度に出る。課題に依らない共通変動が有力な説明と記録。
  - E4: 同タスクの陽性対照も感度がない（10⁻³）。Table 22 は Primary 層の行ではない。
  - V3 Gate: 全数値は保存済みで、Appendix Q から欠落していただけ。閾値 0 でも NO_GO。閾値 0.1 は自然変化量より大きい。
  - H1: P.49 の式と実装が不一致。方向基準は replication の後に導入され、`decision_log` に記録がなかった（2026-11-12 の行で事後記録）。
  - スケール検証は dry-run のみ。
  - NFS サーバの時刻がホストより約 18 分遅れている（mtime を使う時系列の判断に注意）。
  - `v3/results/raw/v3_confirmatory_*.json` が 09-25 の再集計で上書きされた可能性（append-only 規約との関係は未確認）。
- `docs/rebuttal_iclr2027/task.md`: 「G1–G9 の承認と実施」は未チェックのまま（古い記録。結果は G1 系、R 系、G2 の dry-run がある）。
- `docs/rebuttal_iclr2027/implementation_plan.md`: 「R1–R7（CPU）を正式な解析として実施するか」「G1–G3 を実施するか」は未決のまま（古い記録。R1–R7 は実施済み）。
- `docs/rebuttal_iclr2027/rebuttal_draft.md`（1421 行）: §0 から §5 は日本語の回答草案（査読者ごとに 56jh、ncUV、Vt8r）、§6（2026-11-13、G1 結果に基づく英文案と対応表、未回答事項）、§7（2026-11-14、OpenReview 投稿用の英文、指摘 18 件の対応表）、「最終回答」（末尾、査読者ごとの本文）。今回は見出しと §6 の見出しのみ。
  - §6.3 は依然として未回答・未検証の指摘を並べる（本文は未読）。
- `docs/rebuttal_g2_batch_aligned_capture/task.md`: 原因の切り分け、batch_aligned の実装、iag-03 での再 dry-run（`g2_qwen_dry_004` 成功、τ 実測 0.0）を記録する。未チェックの `g2_qwen_dry_006` の承認と実行は、結果ディレクトリに存在する（古い記録）。
- `docs/rebuttal_g2_g5_implementation/task.md`: 一括実装（U0 から G5）、CPU の新規テスト 284 件（U0 142、G2 19、G3 39、G4 41、G5 43）、全体 623 passed（記録の引用。今回は未実行）、E501 13 件（`r8_appendix_supplement_tables.py`、未解決）、実機のモデルでの検証は未実行。
- `docs/rebuttal_g2_g5_implementation/pending_and_approvals.md`（2026-11-16）: 未確定値の一覧と、run ごとの GPU 承認の要点。`s2_tolerance` と `gn2_criteria` を未確定と書くが、`rebuttal_g2.yaml`（2026-11-17 01:36 更新）は値を持つ（古い記録）。
- `docs/rebuttal_r2c_g1b_postprocess/task.md`: R2c の完了、G1-b の CPU 後処理の実装。「G1-b の GPU 本番は未実行」と書くが、`g1b_qwen_001` が存在し `decision_log.md` は結果を記録する（古い記録）。

### 論文集計
- **責務**: 各 Stage の derived を読み、19 列へ揃え、論文用 CSV と LaTeX を作る。
- **主なファイル**: `src/affective_empathy_eval/paper_summary/`（`schema.py` 215 行、`common.py` 172 行）、`scripts/build_all_paper_summaries.py`（370 行。既定 `--out-dir` は `results/derived/paper_summary`）、`scripts/generate_paper_results_tables.py`（97 行。既定 `--out-dir` は `iclr2027/tables`）、`scripts/summarize_*.py`（5 件。既定 `iclr2027/tables`）、各 Stage の `build_paper_summary.py`
- **依存**: 各 Stage の derived
- **解析範囲**: 浅い（ヘッダと出力先の grep のみ）

### 論文原稿
- **責務**: ICLR 2027 投稿論文（英語版、日本語版、凍結原稿）と、表・図の入力。
- **主なファイル**:
  - `iclr2027/ICLR_2027/`（未追跡）: `iclr2027_conference_JP.tex`（凍結、sha256 `1664d882…`）、`iclr2027_conference_JP_moto.tex`（凍結、sha256 `6985c466…`）、`iclr2027_conference.tex`（英語版、日本語の行を含まない）、`iclr2027_conference_JP copy.tex`（編集対象と同一の基準コピー、pass 1 の確認を引き継ぎ）、`review.md`、`review2.md`、`figures/`（PDF 4 点）、`tables/`（45 ファイル。`._*` を除く）
  - `iclr2027/tables/`（git 追跡、43 ファイル。既定の出力先）
  - `iclr2027/ICLR 2027_JP/`（未追跡。`iclr2027_conference.tex` は日本語の行を 1980 行含む。`tables/` に約 40 ファイル。R4、R5 の既定の入力）
- **依存**: 論文集計の表、rebuttal の表（R8）、R4、R5 の再現入力
- **解析範囲**: 浅い（`\input`、`\includegraphics` の grep、赤字の数え方、3 系統の表の比較（同名 43 件の `cmp` と一覧））

#### 表の所在（この走査で確認した 3 系統）

| 系統 | 件数（`._*` を除く） | 書くスクリプト | 読むもの | 論文との関係 |
|---|---|---|---|---|
| `iclr2027/tables/` | 43（追跡） | `summarize_behavioral_aipsy.py`、`summarize_behavioral_emobank.py`、`summarize_v1_internal_sharing.py`、`summarize_v2_reorganization.py`、`summarize_v3_causal_utilization.py`、`generate_paper_results_tables.py`（既定） | — | 論文の tex からは読まれない（JP tex の `\input` は `ICLR_2027/tables/` を指す） |
| `iclr2027/ICLR_2027/tables/` | 45（未追跡） | `scripts/rebuttal/r8_appendix_supplement_tables.py`（`--out-dir` 必須）。`behavioral_aipsy_coupling_controls.tex` と `v1_e2_standardized_supplement.tex` は r8 の書き出し名に含まれることを確認 | `iclr2027_conference_JP.tex` の `\input`（3717、3718、3725、5639、5646、7520、9972、10016 行） | 論文が読む表 |
| `iclr2027/ICLR 2027_JP/tables/` | 約 40（未追跡） | 書くスクリプトは見つからなかった | `ICLR 2027_JP/iclr2027_conference.tex` の `\input` 5 件。R4、R5 の `--paper-table-tex` 既定（読み取り専用） | 日本語版の作業ツリーの表。R4、R5 の再現の基準 |

- 同名 43 件のうち、33 件は `iclr2027/tables/` と `ICLR_2027/tables/` で内容が異なり、10 件は同一（`cmp`）。同一の 10 件は `behavioral_aipsy_summary.md`、`behavioral_emobank_summary.md`、`v1_internal_sharing_summary.md`、`v2_confirmatory_summary.tex`、`v2_distribution_recovery.tex`、`v2_h1_h2_reorganization.tex`、`v2_h3_causal_lmm.tex`、`v3_confirmatory_matrix.tex`、`v3_mediated_attenuation.tex`、`v3_spatiotemporal_dynamics.tex`。
- **結論**: 集計スクリプトを再実行しても、論文が読む表（`ICLR_2027/tables/`）は更新されない。どちらを正とするかは未決で、今回は決めていない。

#### 赤字マークの数え方（論文本文の確認、読み取りのみ）

| 単位 | 定義（測定方法） | `iclr2027_conference_JP.tex` | `iclr2027_conference_JP_moto.tex` |
|---|---|---|---|
| 行 | `\color{red}` を含む行の数（`grep -c`） | 94 | 0 |
| 出現（`{\color{red}`） | 開始点 `{\color{red}` の出現数（`grep -o`） | 94 | 0 |
| ブロック | 上の開始点から、ブレースの対応で閉じ括弧までを数えた数（`\` の次の 1 文字は読み飛ばす） | 94（未閉鎖 0） | 0 |
| `\textcolor{red}` | 出現数（`grep -o`） | 16 | 0 |
| 赤字の部分一致（`color{red}`） | 行と出現の両方（1 行に 1 件） | 110 | 0 |

- ブリーフの「94 行」は `{\color{red}` 行の数と一致する。ブリーフの「101 ブロック」は、上の 5 つの定義のどれでも再現できなかった（定義不明）。

### 設定ファイル
- **責務**: モデル定義、各 Stage の実験パラメータ、rebuttal の設定、デモ設定。
- **主なファイル**: `configs/models.yaml`（131 行）、`configs/v1_experiments.yaml`、`configs/v2_experiments.yaml`、`configs/v3_experiments.yaml`、`configs/scale_validation.yaml`、`demo/configs/demo.yaml`。rebuttal の設定は `Rebuttal Configs` を参照。
- **依存**: なし
- **解析範囲**: 深い（`models.yaml` の先頭 50 行（pass 1）。rebuttal の設定は `Rebuttal Configs` で全文を読了。他は未読）

### 統合CLI の子 Stage（Behavioral 段、V1 段、V2 段、V3 段）
- **Behavioral段**: `behavioral/primary/run_behavioral_emobank.py`（666 行）、`run_behavioral_aipsy.py`（574 行、作業ツリーで変更あり: +12 行）、`behavioral/analysis/`（3 件）。解析範囲は浅い（一覧と行数のみ）。
- **V1段**: `v1/primary/run_phase_a.py`（1339 行）、`run_phase_b.py`（778 行）、`run_phase_c.py`（1837 行）、`phase_c/`、`prepare_v1_phase_b_controls.py`。解析範囲は浅い。
- **V2段**: `v2/primary/run_rq1_rq2_cross_decoding.py`（783 行）、`run_rq3_causal_map.py`（1222 行）、`run_rq4_recovery_patching.py`（1019 行）、`run_confirmatory_analysis.py`（823 行）。解析範囲は浅い。
- **V3段**: `v3/primary/run_rq1_state_induction.py`（1157 行、作業ツリーで変更あり: +116/−17。G1-b が `sys.path` 経由で import する）、`run_rq2_spatiotemporal_maps.py`（822 行）、`run_rq3_path_mediation.py`（1033 行）、`run_confirmatory_replication.py`（1587 行）。解析範囲は浅い。
- **依存**: 尤度計算、活性化フックと介入、保存と完了判定。V3 は統合 CLI の gate 判定を受ける。
- **解析範囲**: 浅い（一覧、行数、作業ツリーの変更量のみ）

### Rebuttal Analysis Scripts
- **責務**: rebuttal の R 系と G 系の分析スクリプト。`scripts/rebuttal/` の 30 ファイルのうち、U0 の 9 件を除く 21 件（R1–R8 の 10 件、G1 の 7 件（共通モジュール `g1_common.py` を含む）、G2–G5 の 4 件）。
- **主なファイル**（項目ごとの対応。引数は `add_argument` の定義を `ast` で確認）:

| 項目 | ファイル（行数） | 役割 | 主な引数 |
|---|---|---|---|
| R1 | `r1_v3_gate_tables.py`（334） | V3 Gate の表（Appendix Q の復元）と閾値の感度 | `--config` |
| R2 | `r2_behavioral_coupling.py`（565） | 行動的 Reader–Self 結合（RQ4 の delta coupling）の再解析 | `--config`、`--output-root` |
| R2b | `r2b_wordcount_control.py`（596） | 語数交絡の感度分析（CPU） | `--config`、`--r2-long`、`--run-id` |
| R2c | `r2c_wordcount_recomputed.py`（405） | 本文から再計算した語数による感度分析（CPU） | `--config`、`--r2b-long`、`--r2-long`、`--run-id` |
| R3 | `r3_mode_flatness.py`（520） | 最頻値（argmax）による再解析と平坦化の診断 | `--config`、`--output-root` |
| R4 | `r4_v1_natural_shift.py`（539） | V1 の E3、E4 を自然な Clinical–Neutral 差の相対値で表す。`ICLR 2027_JP` の表を再現入力として読む | `--config`、`--paper-table-tex`、`--output-root` |
| R5 | `r5_v1_alignment.py`（617） | V1 E2 の分解と E4 注入ベクトルの診断。同じ表を読む | `--config`、`--paper-table-tex`、`--output-root` |
| R6 | `r6_corrections.py`（210） | Table 22（E4）の Primary 行と、V3 H1 の 2 基準 | `--config` |
| R7 | `r7_figures.py`（208） | 本文用の図（既存の保存結果だけ、GPU 不要） | `--config` |
| R8 | `r8_appendix_supplement_tables.py`（190） | 付録の補足表を `ICLR_2027/tables/` に書く（読み取り専用の入力） | `--repo-root`、`--out-dir`（必須） |
| G1 共通 | `g1_common.py`（469） | G1 の共有関数（候補の読込、再採点の補助） | なし |
| G1-a | `g1_rescore_behavioral.py`（443）、`g1_postprocess_behavioral.py`（1064） | 行動の再採点（GPU）と後処理（CPU） | 再採点: `--model-set`、`--model`、`--device`、`--batch-size`、`--limit`、`--stimulus-ids`、`--dry-run`、`--run-id`。後処理: `--g1-run`、`--model-tag`、`--allow-dry-run`、`--allow-missing-environment` |
| G1-b | `g1_rescore_v3_gate.py`（649）、`g1_postprocess_v3_gate.py`（934） | V3 Gate の再採点（GPU、`v3/primary/run_rq1_state_induction.py` を import）と後処理（CPU） | 再採点: `--family`、`--layer`、`--device`、`--dry-run`。後処理: `--g1b-run`、`--family`、`--allow-dry-run` |
| G1 環境差 | `g1_env_compare.py`（198）、`g1_select_env_check_ids.py`（159） | 3 者比較（主解析、G1 本番、別 GPU の再採点）（CPU）。40 刺激の選定（読み取り専用） | `--ids-file`、`--primary-csv`、`--g1-run`、`--check-run`、`--model-tag`、`--run-id`、`--out` |
| G2 | `g2_positive_control.py`（1024） | V3 陽性対照（Clinical の活性を Neutral へ置換して、測定系の感度を見る） | `--run-kind`、`--run-id`、`--approval-ref`、`--device`、`--batch-size`、`--preflight` |
| G3 | `g3_independent_gate.py`（1369） | 独立データでの Gate 再評価（discovery と confirmation） | `--phase`、`--run-kind`、`--discovery-run`、`--g2-verdict`、`--split-seed`、`--preflight` |
| G4 | `g4_free_generation.py`（797） | 自由生成（greedy の JSON）と固定候補の比較 | `--run-kind`、`--approval-ref`、`--preflight` |
| G5 | `g5_e4_redesign.py`（1141） | E4 の再設計（絶対状態の置換、R、O、P、OP の条件、陽性対照） | `--run-kind`、`--approval-ref`、`--preflight` |
| U0 | `u0_config.py`、`u0_gates.py`、`u0_model.py`、`u0_protection.py`、`u0_records.py`、`u0_runs.py`、`u0_split.py`、`u0_stats.py`、`u0_synthetic.py` | 共通基盤（`U0共通基盤` を参照） | 引数を持たない共通モジュール |

- **依存**: `reanalysis.py`、`scoring_variants.py`、`likelihood.py`、`models/registry.py`、U0 の共通モジュール、`v3/primary/run_rq1_state_induction.py`（G1-b の一部）。兄弟モジュールは `sys.path` 経由で import する。
- **既知の注意点**: スクリプトの更新時刻が run より後のものがある（`r2_behavioral_coupling.py` と `r3_mode_flatness.py` は 2026-11-12 17:12。R2、R3 の run は 08:31 と 08:33。`r2b_wordcount_control.py` は 11-13 15:09、R2b の run は 06:28。`g1_postprocess_behavioral.py` は 11-14 00:38）。manifest の `git_sha` は同一。
- **解析範囲**: 浅い（docstring、`add_argument` の定義、行数、更新時刻。関数の本体は未読。特に `g2_positive_control.py`、`g3_independent_gate.py`、`g4_free_generation.py`、`g5_e4_redesign.py`、`u0_model.py`、`u0_runs.py` は未読）

### テスト
- **責務**: 測定プロトコル、保存、モデル登録、統計、rebuttal の各ゲート、デモの単体試験。
- **主なファイル**: `tests/`（46 モジュール、`conftest.py` と `u0_fixtures.py` を含む）、`v1/tests/`（5 件）、`v3/tests/`（1 件、`test_causal_extensions.py`）。
- **rebuttal 関連**（名前だけ確認）: `test_rebuttal_g1.py`、`test_rebuttal_g1_postprocess.py`、`test_rebuttal_g1b_postprocess.py`、`test_rebuttal_g1b_prep.py`、`test_rebuttal_r2_r3.py`、`test_rebuttal_r2b.py`、`test_rebuttal_r2c.py`、`test_rebuttal_r4_r5.py`、`test_reanalysis.py`、`test_g2_positive_control.py`、`test_g3_independent_gate.py`、`test_g4_free_generation.py`、`test_g5_e4_redesign.py`、`test_u0_*.py`（8 件）。実データを読む再現テストを含む（`test_c0_reproduces_saved_r2_on_real_qwen_base`、`test_recomputed_mean_softmax_matches_stored_g1_run` などは pass 1 の記録の引用）。
- **依存**: 共有ライブラリ、stage スクリプト
- **解析範囲**: 浅い（ファイル名、`ls` による件数（`test_` を含む名前 46 件）。テストは実行していない）

### ビルドと依存関係
- **責務**: パッケージ定義、依存の固定、lint と pytest の設定、Python 版の固定。
- **主なファイル**: `pyproject.toml`、`uv.lock`（作業ツリーで変更あり）、`requirements.txt`、`setup_env.sh`、`.python-version`、`.gitignore`
- **依存**: なし
- **解析範囲**: 深い（pass 1 の読了の引き継ぎ: 全文と主要ライブラリの版。今回の `.gitignore` の確認は、`results/rebuttal/` が無視されないことの `git check-ignore`（一致なし）のみ）

### 補助ツール
- **責務**: 報告用の小さな集計（統計、Markdown 表、arousal 統計）。
- **主なファイル**: `tools/reporting/get_stats.py`、`get_md_tables.py`、`get_arousal_stats.py`
- **依存**: なし
- **解析範囲**: 未読（ファイル名のみ）

### デモサーバ
- **責務**: 論文の数値の表示、8 モデルの計測とステアリング、フル実験の起動（任意）。
- **主なファイル**: `demo/app/server.py`（295 行）、`service.py`（286 行）、`engine.py`（391 行）、`experiments.py`（681 行）、`protocols.py`（40 行）、`demo/scripts/`（4 件）
- **依存**: 尤度計算、モデル登録、論文の事前計算データ
- **解析範囲**: 深い（pass 1 の読了の引き継ぎ: docstring、HTTP ルート一覧。その他は浅い）

### デモ画面
- **責務**: ブラウザの画面（stdlib サーバに載る vanilla JS）。
- **主なファイル**: `demo/web/index.html`、`demo/web/style.css`、`demo/web/js/`
- **依存**: デモサーバ
- **解析範囲**: 未読（ファイル名のみ）
