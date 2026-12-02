# 開発者スキャンの結果（6 回目: G2・G5 の本体、G1 と R1〜R8 の一部の本体）

## Developer Code Scan Results

- リポジトリ: `emo2`（ルート `/mnt/nas/home/hiromi/src/emo2`）。brownfield、Python 3.12。
- 実施者: 開発担当の自動呼び出しが安全確認で通らなかったため、著者の指示（この会話の中で読む）により、会話の中で行った。コードと結果は読み取りだけで、テスト、ビルド、モデル推論、GPU の実行はしていない。`results/` の既存ファイルは変更していない。
- 起点: 5 度目の Request Changes。著者が選んだ範囲は「G2・G5 の本体」「G1 の残りと R1〜R8」。11/18 の提出が近いため、E1 と E2 に直結する部分を優先した。
- 方式: 公開済みの 9 文書を、新しい読みで更新した（バックアップと `results/` は変更していない）。

### 今回新たに読んだもの
- **G2**: `fit_directions`、`collect_full`、`compute_statistics`、`s2_identity_check`、`evaluate_gates`、`derive_verdict`（182〜551 行）。
- **G5**: `fit_transforms`、`apply_transform`、`stability_check`、`random_donors`（161〜295 行）、`pc_status`、`compute_statistics`、`positive_control_status`、`condition_verdicts`、`evaluate_gates`（591〜790 行）。
- **R1、R6**: 全文と `summary.json`。

### 主な発見（新規のもの）
1. **Gate 閾値と自然変位（E1 の根拠）**: 事前指定の Sufficiency 閾値 0.10 は、Clinical–Neutral の自然な Self 変位（V 0.0722、A 0.0851）の 1.39 倍と 1.18 倍で、自然変位そのものより大きい。点推定は自然変位の 1.8%（V）と 0.2%（A）。閾値を自然変位の割合に置き換えた 96 設定のうち GO は 0（R1）。旧 Gate は本番と再実行の両方で NO_GO。
2. **G2 の判定規則**: Δβ は P1 と S1（donor 平均）の β の差で、判定は常に `inconclusive`。G-N1 は自然差の平均の CI、G-N2 は n_eff・leverage・分母比、G-N3 は記録のみ。統計の基準は採用していない。
3. **G5 の判定規則**: 陽性対照（Self→Self）の状態は CI の位置だけで決め（`detected` など）、検出されない場合は条件の表示が `sensitivity_limited`、変換が不安定なら `exploratory_only` になる。判定は常に `inconclusive`。
4. **投稿版 Table 22 の行**: 8 モデルすべてで Primary 行ではなかった。Primary 行の最小 q_FDR は 0.353。V3 H1 は、論文の字句どおりの基準で 0/6、符号整列（事後的）で 2/6（後者は因果ピークが層 0）。

前の回までの発見（平坦化の数値、G1 の符号の感度、G5 の `started`、E1 の定数制約、論文の表と英語版）は維持している。

### Scan Coverage

#### 深く読んだ（`analyzed.paths`。121 パス、23 コンポーネント。深さの内訳は `component-inventory.md` の各「状態」）
- 前回の 119 パスに、R1、R6 の `summary.json` を加えた。スクリプトの本体の読みは、上記の範囲を含めて `component-inventory.md` に記録した。

#### 浅く見た（`shallow.paths`）
- G2・G5 の実行部（`execute`、`collect`、`build_engine`）、`u0_config`、`u0_split`、`u0_synthetic`、G1 の残り、R2〜R5、R7、R8 の処理の本体（規則までは読んだ）
- `results/rebuttal/` の残りの生データ、`iclr2027/tables/` の残りの内容、図の中身、英語版の本文、他の版の `.tex`、`docs/rebuttal_iclr2027/rebuttal_draft.md` の本文
- `src/affective_empathy_eval/` の上記以外、`v1/primary/`、`v2/primary/`、`v3/primary/`、`behavioral/`、`scripts/`、`scripts/jp_paper_review/`、`tests/`、`v1/tests/`、`v3/tests/`、`tools/reporting/`

#### 開かなかった
- `.venv`、キャッシュ、`__pycache__`、macOS の補助ファイル、AI-DLC 自身のファイル。

## Handoff Summary

- 9 文書は `aidlc/spaces/default/codekb/emo2/` へ公開済み（世代 `sha256:77bc5145…`）。scope block は `kind: partial`、深く読んだ 121 パスと 23 コンポーネント、浅い 20 パス。`--check` は VALID で現在のソースと一致。公開済みの前の版に対する比較は COVERS。
- 以前の版（jp-paper-review が作った版）と比べて、まだ深い分析から外れている可能性があるもの: R2〜R5、R7、R8 と G1 の残りの処理の本体、英語版の本文。
- 次の担当者へ: E1 は business-overview.md の R1 の行（閾値が自然変位を超える）、G2・G3 の設定、`u0_records` の定数。E2 は G1 の表と `identity_check`。E3 は `scale_3b`、`scale_7b`（revision なし）が起点になる。
