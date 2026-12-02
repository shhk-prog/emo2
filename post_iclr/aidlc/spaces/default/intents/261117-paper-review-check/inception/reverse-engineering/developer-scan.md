# 開発者コードスキャン: 論文改訂（日本語版）と査読対応の照合

- 作業: 査読・著者回答と、改訂版原稿の対応状況の読み取り確認（読み取り専用）
- 対象リポジトリ: `emo2`（未登録のプロジェクトルート）
- スキャン範囲: 焦点（Focused）。既存の codekb ストアは STALE のため、今回の実行の範囲だけで scope block を記録する
- スナップショット head_commit: `bb1560cd4d10a28b70b5c8057f5a6405da5b1cf4`
- 深さ: Minimal

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `iclr2027/ICLR_2027/review2.md`（全文。3 名の査読者、著者回答、査読者の追加コメント）
  - `iclr2027/overleaf_JP_rev_20261117/README_overleaf.txt`（全文）
  - `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex`（構造のみ。見出し、`\input`、図の読込、`\label`、赤字の件数、LaTeX コメントの対応記録の位置。本文の文章は読んでいない）
  - `iclr2027/overleaf_JP_rev_20261117/` の直下（スタイル、bib、`tables/` 8 件、`figures/` 7 件。ファイル名と本文からの参照のみ確認）
- **Skimmed only**:
  - `scripts/rebuttal/`: 35 ファイルのうち 8 ファイル（`g1_rescore_behavioral.py`、`g2_positive_control.py`、`g5_e4_redesign.py`、`r1_v3_gate_tables.py`、`r2_behavioral_coupling.py`、`r3_mode_flatness.py`、`r6_corrections.py`、`u0_runs.py`）の冒頭の説明のみ
  - `results/rebuttal/`: ディレクトリ構成のみ。生データ・集計値は開いていない
  - `docs/rebuttal_iclr2027/`: ファイル一覧のみ（`rebuttal_draft.md` は約 233 KB のため未読）
  - `docs/jp_paper_revision/`: `handoff.md` の冒頭 2.5 KB のみ。他の文書は一覧のみ
  - `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex` の本文（約 572 KB、10,791 行）は未読。見出し構造と 4 か所の改訂コメントを確認した
- **Left out**:
  - AI-DLC の導入物（`.claude/` ほか、`aidlc/` ワークスペース）。読んでいない
  - `._*`、`.DS_Store`、`__pycache__/`、git 管理外の生成物。読んでいない
  - `iclr2027/overleaf_JP_rev_20261117.zip`（配布用の圧縮物。展開していない）

### Packages Found
- 論文原稿（日本語版） — LaTeX 文書 — LaTeX（CJKutf8） — 改訂版の本文・付録（`iclr2027_conference_JP_rev.tex`）
- 査読・回答の記録 — Markdown — 査読者 3 名のコメントと著者回答（`review2.md`）
- 組版パッケージ — LaTeX スタイル・bib・bst・マクロ — LaTeX（`iclr2027_conference.sty`、`.bst`、`.bib`、`math_commands.tex` ほか）
- 再解析スクリプト（未読のため詳細不明） — Python — `scripts/rebuttal/`（G1〜G6、R1〜R8、U0 の名前で分かる範囲のみ）

### Build System
- **Type**: pdfLaTeX（既定）＋ BibTeX
- **Config Files**: `README_overleaf.txt`（Overleaf 手順）、`iclr2027_conference.sty`、`iclr2027_conference.bst`
- **Build Dependencies**: `iclr2027_conference_JP_rev.tex` → `math_commands.tex`（`\input`）、`iclr2027_conference.bib`、`tables/*.tex`（8 件）、`figures/*.pdf`（7 件）
- 本文の参照: 手元の TeX Live 2026 で pdfLaTeX 4 回＋ BibTeX。本文 10 ページ以内、結論は 10 ページ目（README の記載。未再確認）

### APIs Discovered
- 該当なし（読み取り専用の文書・スクリプト群。外部 API は確認していない）

### Frameworks & Libraries
- CJKutf8 — 版未記載 — 日本語の組版（フォントの警告 3 件は承認済みの技術例外と README に記載）
- natbib、fancyhdr — 同梱（`natbib.sty`、`fancyhdr.sty`）— 参考文献・ヘッダ

### Test Coverage
- **Test Directories**: 該当なし（この作業は文書の照合であり、テストは対象外）
- **Test Frameworks**: 該当なし
- **Coverage Config**: 該当なし

### Code Quality Indicators
- **Linting**: 該当なし
- **CI/CD**: 該当なし
- **Documentation**: `README_overleaf.txt`（使い方と注意）。`docs/jp_paper_revision/` に作業記録（handoff、最終報告、対応表）が多数ある

### Technical Debt Signals
- 原稿に改訂の履歴コメント（`% 修正前:`、`% 対応:`、`% 2026-11-17 ...追記`）が大量にある。赤字 `{\color{red}` は 214 件。改訂の対応番号に「要確認」と付いたまま確定していない箇所がある（例: 原稿の 10303 行、10406 行の `% 対応: 要確認`。Vt8r Q4 の判定基準の付録 P.49 と、修正番号の対応が一意に決まっていないと記録されている）
- `handoff.md` の状態表は 2026-11-14 時点の古い記録で、本文の冒頭に「最新ではない」と注記がある
- 回答の数値と、`docs/jp_paper_revision/` の訂正案（`rebuttal_correction_proposals.md`、後述）の数値が一致しない可能性がある（Handoff Summary を参照）

## Handoff Summary
- **Intent-relevant finding**: 査読者 3 名（56jh 評価 2、ncUV 評価 1、Vt8r 評価 2）に対し、著者回答（2026-11-14 20:14〜20:20）は 56jh の W1〜W7、ncUV の W1〜W3 と Q1〜Q2、Vt8r の W1〜W2 と Q1〜Q4 に分かれている（`review2.md` 1〜411 行）。Vt8r は 2026-11-15 に追加コメントを出し、主要な結論を「より狭い主張」として受け入れた。回答が約束した改訂（図の追加、Appendix Q の復元、主張の撤回、用語の定義）と、改訂版 .tex の対応箇所（例: 原稿の V3 結果の節 `sec:v3-gate-quantitative`、10250 行付近）を照合する必要がある。
- **照合で確認すべき数値（回答と既存記録の差）**:
  1. Vt8r W1 の回答は、V1 の介入効果と自然な Clinical–Neutral 変化の比を「0.039–0.329」とする。`docs/jp_paper_revision/` の訂正案は「0.329→0.328」の修正を挙げている。どちらが正しいかは `results/rebuttal/` の集計値で確かめる必要がある。
  2. 56jh W3 の回答は、Writer 統制後の Reader–Self 偏相関を「−0.153〜0.432」（8 モデル）とし、Vt8r Q1 の回答は「0.09〜0.47」（4 モデル、summed 尤度）とする。対象が違うため矛盾とは限らないが、本文で範囲を明示する必要がある。
  3. V3 Gate の充足性の閾値 0.1 と自然変位 0.072 / 0.085 の関係、および 1.8% / 0.2% の比は、回答内で計算上は整合する（0.00129 / 0.072 ≈ 1.8%、0.00017 / 0.085 ≈ 0.2%）。ただし集計の出所は未確認。
  4. 原稿の改訂コメントには「要確認」の修正番号（付録 P.49 と Table 19 の対応）が残っている。査読者 Vt8r の Q4 の回答（符号の揃え後の判定）と本文の記述が一致するかを確認する。
- **Risks / follow-up**:
  - 本スキャンは焦点の範囲を深く読んでいない。本文の章ごとの文章、`scripts/rebuttal/` の大半、`results/rebuttal/` の数値、`docs/rebuttal_iclr2027/rebuttal_draft.md` は未読である。照合の判定（回答どおりに直ったか）は、次の段階で本文・結果ファイルを読んで行う必要がある。
  - 本文の赤字の修正記録（LaTeX コメント）は、プロジェクトの規約（修正日時・対応する査読指摘・修正前の文）に沿って残す。今回の照合の編集は緑字で行うと著者が指定している（規約の赤字とは別扱い）。
  - 本文のページ数は、日本語原稿は手元の PDF、英語原稿は OpenReview 提出用の英語 PDF で判定する（プロジェクトの記憶に記録済み）。
