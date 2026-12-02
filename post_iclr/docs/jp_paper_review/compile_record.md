# コンパイルの記録（測定、Step 5）

研究上の状態: **暫定改訂版完成・最終検証未了**（維持）

## 1. 環境と版

| 項目 | 値 |
|---|---|
| TeX Live | `pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)`、`BibTeX 0.99e (TeX Live 2026)`、`kpathsea version 6.4.2` |
| TeX の場所 | `~/.local/texlive/2026/bin/x86_64-linux`（PATH に加えて実行。sudo は使わない） |
| エンジン | pdfLaTeX（`CJKutf8`、`\begin{CJK*}{UTF8}{min}`） |
| 作業ディレクトリ | `/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/frozen_copy`（凍結版の一式の複製。原稿のディレクトリにはビルド生成物を置かない） |
| 日時 | 2026-11-17 03:30 JST（ログのヘッダ `17 NOV 2026 03:30`） |

## 2. 入力と出力のハッシュ

| 対象 | SHA-256 | 版 |
|---|---|---|
| 入力 `frozen_copy/iclr2027_conference_JP.tex` | `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42` | 凍結版（`iclr2027/ICLR_2027/iclr2027_conference_JP.tex` と同一） |
| 出力 `frozen_copy/iclr2027_conference_JP.pdf` | `646e5d68eebdd8a1e789622e2be3c35bab21ebb7799b3172331c1d0c26c9cc4c` | 凍結版からの生成 |

- 生成した PDF のページ数（`pdfinfo`）: 123。
- 前回の記録（`final_submission/04_pre_submission_checks_and_freeze.md`）も 123 ページ、エラー 0 で一致する。

## 3. 実行したコマンド（順に）

```
cp -rp iclr2027/ICLR_2027 scratch/jp_paper_review_build/frozen_copy     # 凍結版の一式を作業場所へ（元は読み取りのみ）
sha256sum scratch/jp_paper_review_build/frozen_copy/iclr2027_conference_JP.tex
cd scratch/jp_paper_review_build/frozen_copy
pdflatex -interaction=nonstopmode -halt-on-error iclr2027_conference_JP.tex
bibtex iclr2027_conference_JP
pdflatex -interaction=nonstopmode iclr2027_conference_JP.tex   （×3）
pdfinfo iclr2027_conference_JP.pdf
```

- 実行はすべてローカル。GPU、SLURM、OpenReview への投稿は行っていない（NFR3）。
- 終了コード: pdflatex 4 回と bibtex はいずれも 0。

## 4. ログの件数（凍結版、共通の定義の項目ごと）

ログファイル: `frozen_copy/iclr2027_conference_JP.log`（93,415 バイト、最後の pdflatex の実行）。件数は `grep -F` の行数（`wc -l`）。

| 項目 | 件数 | 合格基準との関係 |
|---|---|---|
| エラー（行頭 `! `） | 0 | 合格（0 件） |
| 未定義の参照（`LaTeX Warning: Reference`） | 0 | 合格 |
| 未定義の引用（`Citation ... undefined`） | 0 | 合格 |
| PDF テキスト中の `??` | 0 | 合格（`pdftotext` で 123 ページを検索） |
| `Overfull \hbox` | 0 | 合格 |
| `Overfull \vbox` | 0 | 合格 |
| `Underfull \hbox` / `\vbox` | 0 | 情報（合格基準の対象外） |
| `Float too large` | 0 | 合格 |
| `Font shape ... undefined` | 0 | フォント警告。承認のない警告は 0 件 |
| `C70/min` を含む警告 | 0 | フォント警告 |
| `LaTeX Warning`（全体） | 0 | 参考 |
| `warning`（大文字小文字を問わない、全体） | 0 | 参考 |

判定（凍結版）: 合格基準の全項目が 0 件。ただし、凍結版自体が「合格」であることは、Step 12 の最終コンパイルで改めて確認する。

## 5. 本文のページ数（凍結版）

- 本文は 15 ページ（詳細は `page_count_record.md`）。参考文献の見出しは 15 ページ目の途中から始まる。
- 測定方法: `pdftotext -f N -l N` で各ページを抽出し、「全面的に責任」（AI 利用声明の末尾）と「Poliak」（最初の参考文献の著者）を検索した。両方とも 15 ページで見つかり、同ページに「R EFERENCES」の見出しがある。

## 6. 参照先の一覧（FR2.2）

`iclr2027_conference_JP.tex` の `\input`・`\include`・`\includegraphics`・`\bibliography`・`\bibliographystyle`・`\usepackage` の参照先（コメント行を除く）。

| 種類 | 参照先（行） | 手元にある | 手元の場所 | TeX Live にある（kpsewhich） | Overleaf にあるか（著者が確認） |
|---|---|---|---|---|---|
| `\usepackage` | `iclr2027_conference`（2）、`times`（2） | 手元にある（`iclr2027_conference.sty`）／`times` は TeX Live | `ICLR_2027/iclr2027_conference.sty`、`psnfss/times.sty` | times: あり | |
| `\input` | `math_commands.tex`（5） | 手元にある | `ICLR_2027/math_commands.tex` | — | |
| `\usepackage` | `hyperref`（7）、`url`（8）、`tabularx`（9）、`array`（10）、`booktabs`（11）、`multirow`（12）、`graphicx`（13）、`tikz`（14）、`xcolor`（15）、`inputenc`（18）、`CJKutf8`（19） | TeX Live の標準パッケージ | — | 全てあり（`kpsewhich`） | |
| `\input` | `tables/behavioral_emobank_3way_vad.tex`（3717）、`tables/behavioral_aipsy_summary.tex`（3718）、`tables/behavioral_aipsy_coupling_controls.tex`（3725）、`tables/v1_internal_sharing_summary.tex`（5639）、`tables/v1_e2_standardized_supplement.tex`（5646）、`tables/v2_reorganization_summary.tex`（7520）、`tables/v3_gate_decision.tex`（9972）、`tables/v3_confirmatory_details.tex`（10016） | 8 件とも手元にある | `ICLR_2027/tables/` | — | |
| `\includegraphics` | `figures/fig1_reader_self_coupling_valence.pdf`（572）、`figures/fig1_reader_self_coupling_arousal.pdf`（573）、`figures/fig2_v1_layer_profiles.pdf`（605）、`figures/fig3_v3_spatiotemporal_maps.pdf`（782） | 4 件とも手元にある | `ICLR_2027/figures/` | — | |
| `\bibliography` | `iclr2027_conference`（898） | 手元にある | `ICLR_2027/iclr2027_conference.bib` | — | |
| `\bibliographystyle` | `iclr2027_conference`（899） | 手元にある | `ICLR_2027/iclr2027_conference.bst` | — | |

補足:
- 手元の `iclr2027_conference.sty` は、`eso-pic`（TeX Live）、`fancyhdr`（手元の `fancyhdr.sty`）、`natbib`（手元の `natbib.sty`）を読み込む。`fancyhdr` と `natbib` は手元のコピーが優先される。
- 参照数: `\input` 9（うち本体の 1 件は `math_commands.tex`、残り 8 件は表）、`\includegraphics` 4、`\usepackage` 13（`iclr2027_conference` と `times` を含む）、`\bibliography` 1、`\bibliographystyle` 1。一覧の行数（表の参照の行）と参照の数は一致する（`\usepackage` は 13 行、表と図は個別の行）。
- 「Overleaf にあるか」の列は、著者が Overleaf で確認して埋める（空欄のまま）。「Overleaf に無い」ファイルは、著者が複製の `iclr2027_conference_JP_rev.tex` と一緒にアップロードする（FR5.5）。

## 7. 注記

- 本測定は凍結版の一式の複製で行い、原稿のディレクトリには生成物を置いていない。
- 「PDF の SHA-256」と「`.tex` の SHA-256」は、本文のページ数の判定（`page_count_record.md`）の値と同じ版を指す。
- 同じ版を再コンパイルすると PDF のバイト列は変わりうる（タイムスタンプ等）。ページ数とログの件数は同じであることを、Step 12 で確かめる。

## 8. 段階 B の測定（Step 11、Step 12、2026-11-17 JST）

### 8.1 環境と版

| 項目 | 値 |
|---|---|
| TeX Live | `pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)`（`~/.local/texlive/2026/bin/x86_64-linux/pdflatex --version`）。`BibTeX 0.99e` |
| 作業場所 | `scratch/jp_paper_review_build/rev_build/`（コピーの `iclr2027_conference_JP_rev.tex` と、ビルドの出力だけを置く）。原稿のディレクトリには生成物を置いていない |
| 最終のビルド | `bash scratch/jp_paper_review_build/build_rev.sh`（最終の完了時刻 2026-11-17 04:24 JST） |
| 集計 | `.venv/bin/python scratch/jp_paper_review_build/count_log.py`（ログの行を読み取るだけ） |
| 入力（`.tex`）の SHA-256 | `c493d423c64d3cc6d5a88f6fb80ce75b7c7f0a6e01c58e06c7342a561b2b647b`（行数 10,485） |
| 出力（PDF）の SHA-256 | `21805f849e7e91438d76bc648b4e94ddb969ccaf96f4db27db9a4a07c7e8ec90`（全体 122 ページ、`pdfinfo`） |
| pdfLaTeX の終了コード | 4 回すべて 0。BibTeX も 0 |

コマンドの順序（`build_rev.sh` の内容）: `pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex`、`bibtex iclr2027_conference_JP_rev`、`pdflatex ...` を 3 回（計 4 回の pdflatex と 1 回の bibtex）。

### 8.2 ログの件数（共通の定義の項目ごと、版: `c493d423…`）

| 項目 | 件数 | 合格基準 |
|---|---|---|
| エラー（行頭 `!`） | 0 | 0 件（合格） |
| `Overfull \hbox` | 0 | 0 件（合格） |
| `Overfull \vbox` | 0 | 0 件（合格） |
| `Float too large` | 0 | 0 件（合格） |
| 未定義の参照（`LaTeX Warning: Reference ... undefined`） | 0 | 0 件（合格） |
| 未定義の引用（`Citation ... undefined`） | 0 | 0 件（合格） |
| PDF テキスト中の `??` | 0 | 0 件（合格） |
| フォント警告（`LaTeX Font Warning: Font shape `C70/min/m/sc' undefined`、`C70/min/b/n' undefined`、`C70/min/m/it' undefined` の 3 件） | **3** | **未達**（承認のない警告は 0 件でなければならない）。FR5.6。`font_trial.md` の 6 節を参照 |
| `Some font shapes were not available` | 1（上の 3 件の要約） | 同上 |
| hyperref の PDF 文字列の警告（`Token not allowed in a PDF string`） | 16 | 合格基準の外（参考）。見出しの数式・記号などの文字列の扱い。Step 13 で確認 |
| `Underfull \hbox/\vbox` | 114 | 合格基準の外（参考） |
| `LaTeX Warning`（全体） | 0 | 参考 |

判定: **合格基準のうち、フォント警告（3 件）が未達**。Step 11 と Step 12 の合格条件を満たさない。

### 8.3 フォント警告の経緯（正直な記録）

- 凍結版の複製でも、同じ 3 件の警告が出ていた（凍結版のログ `scratch/jp_paper_review_build/frozen_copy/iclr2027_conference_JP.log`）。Phase A の 4 節（「フォント警告 0 件」）は誤りだった（`font_trial.md` の 6 節で訂正）。
- 対応の試み: `\begin{CJK*}{UTF8}{min}` の直後に、未定義の書体を既存の書体へ割り当てる `\DeclareFontShape`（`ssub`、`\usefont{C70}{min}{m}{n}` による族の読み込み、および `CJK * udmj` の直接指定の 2 通り）を入れた。
  - `ssub` の割り当ては、TFM の探索と組版の失敗（`udmj`、`C70/min/bx/n/10=nullfont`）で、ログが数 MB に肥大し、pdfLaTeX が終わらない状態になった。`CJK * udmj` の直接指定も同じ失敗（`I can't find file udmj`）になった。
  - この試行の途中で、同じ作業場所への並行したビルドが重なり、一時的な出力（`p1.out`〜`p4.out`、`.log`、`.pdf`）が乱れた。最終のビルドは、並行ジョブを停止した後の一回の実行（上の 8.1）で、その出力だけを記録している。
  - 試行の追記は、原稿からは取り除いた。原稿には、試行したことを示すコメント（「組版が不安定になったため採らなかった」）だけを残している。
- 結論: 警告 3 件は、この作業では未解決。解消の方法は次のどちらかで、著者が決める（`font_trial.md` の 6 節）。
  1. 警告の承認: 文言、箇所（`\textit`、`\textsc`、`\textbf` を使う CJK 本文のすべて）、件数（LaTeX は書体ごとに 1 回だけ出すため、件数は 3。影響する箇所は本文の斜体・小型大文字・太字）、原因（`min` の定義に斜体・小型大文字・太字の `b/n` が無い）、影響（字形は従来の代替と同じ。太字の箇所が従来の細字の代替のまま）、承認者、承認日時を `font_trial.md` に記録する。
  2. 影響する箇所の書き換え: 斜体・小型大文字・太字の CJK 本文の命令を、`min` に字形のある命令（`\bfseries` の `bx/n` など）へ変える。影響する箇所の数は、本作業では数えていない（著者の判断と、Step 13 の作業で数える）。

### 8.4 本文のページ数（FR4.2、FR5.7）

- 参考文献の見出し（`R EFERENCES`）は 15 ページ目の途中（AI 利用声明の末尾の後）。その 15 ページを本文に数えるため、本文は **15 ページ**。
- 凍結版の本文は 15 ページ（Phase A）。現行の複製は同じ 15 ページ（関連研究の重複の除去で約 1 ページ減り、査読対応の開示の追加で打ち消された）。
- 上限 10 ページに対して未解決。詳細と候補は `page_count_record.md` の 7 節。

### 8.5 赤字の件数（現行、版 `c493d423…`）

- `scripts/jp_paper_review/checks.py` の `count_red_by_unit`: コマンド（有効）110、コメント行 5、独立修正ブロック **106**（凍結版 105 / 101 からの増加は、新しい赤字ブロック 5 件（NB-01〜05。`move_log.md` の 3 節））。
- 修正日時の書式の検査（`check_red_block_metadata`）: 不備 0 件（書式どおり、対応・修正前の文のある 106 件すべて）。
- 凍結版から現行へ、独立修正ブロックは 101 → 106（+5）。有効なコマンドは 105 → 110（+5）。`red_count_record.md` の段階 B の節に記録した。

### 8.6 参考文献の差

凍結版と現行の `.bbl` の `\bibitem` キーは、それぞれ 49 件。消えたキー 0 件、追加 0 件（本文の関連研究の段落の削除は、付録の既存の節が同じ文献を引用するため、参考文献の一覧を変えていない）。

### 9. 段階 B 第 2 回の最終のビルド（Step 12、2026-11-17 05:45 JST）

| 項目 | 値 |
|---|---|
| コマンド | `bash scratch/jp_paper_review_build/build_rev_t.sh`（pdflatex ×4、bibtex ×1。各コマンドに `timeout 300`）。作業場所は `scratch/jp_paper_review_build/rev_build/` |
| TeX Live | `pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)`（`~/.local/texlive/2026/bin/x86_64-linux`） |
| 入力（.tex） | `f609f8eebe009f88ad3d4dfd44afdeb68950469e20201d2437e87c25bba4b3d2`（10,411 行） |
| 出力（PDF） | `8c4b641755c749fb4bb2a183ca74ccb65fda7d61c268cad463d07b6db80881b7`、全体 121 ページ、本文 13 ページ（参考文献の見出しは 13 ページ目） |
| エラー | 0（pdflatex の終了コード 0。bibtex 0） |
| 未定義の参照・引用 | 0 / 0（作業中に `tab:main-stage-overview` の 1 件が出たが修正） |
| `??`（PDF テキスト） | 0 |
| Overfull \hbox / \vbox | 0 / 0（作業中に 2 件、`\allowbreak` で解消） |
| Float too large | 0 |
| hyperref の PDF 文字列の警告 | 16 → 0 |
| フォント警告 | 3 件（`C70/min/m/sc`、`C70/min/b/n`、`C70/min/m/it`）＋ 要約 1 件。**承認は未取得（未解決）** |
| Underfull \hbox / \vbox | 125（参考。合格基準の外） |

判定: 合格基準のうち、フォント警告（承認のない 3 件）が未達。本文の 10 ページは未達。合格とはしない。

- Related Work の削除（`move_log.md` の MV-01〜04）により、本文からのみ引用されていた参考文献が、参考文献の一覧から消える可能性がある。
- 本記録の時点では、`.bbl` の比較を行っていない。Step 13 で、凍結版と現行の `.bbl` のエントリの差を記録する（未計算）。
- `Citation ... undefined` は 0 件（現行の本文と付録が引用するすべてのキーは、`.bib` にある）。

## 段階 B 第 4 回の最終コンパイル（2026-11-17 06:28 JST のログ）

- 対象: `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`、SHA-256 `54fd7d6a4dbccbedeed5050f3b7c27c1708b586be4cedd87020e2939e6a92cf8`（10,486 行。この回の最後の編集の後の版）。
- 生成物: `scratch/jp_paper_review_build/rev_build/iclr2027_conference_JP_rev.pdf`、SHA-256 `6cc25cf9f548dda68c5b33d0856d0e735ddc3b4c3c6e871ea74f1149045790a0`（120 ページ）。
- 手順: `scratch/jp_paper_review_build/build_rev_timeout.sh`（`timeout` 付き）。pdflatex 1 回、bibtex 1 回、pdflatex 3 回（計 4 回）。すべて終了コード 0。
- TeX: pdfTeX 3.141592653-2.6-1.40.29（TeX Live 2026）。`~/.local/texlive/2026/bin/x86_64-linux`。
- 本文のページ数: ICLR の規定（再現性声明、AI 利用声明を除く）11.0、`execution_conditions.md` §5（参考文献の見出しの直前まで）12（参考文献の見出しは 12 ページ目）。詳細は `page_count_record.md` の 段階 B 第 4 回。
- 警告の集計（`.log`）:

| 項目 | 件数 | 合格基準 |
|---|---|---|
| エラー（行頭 `!`） | 0 | 0 |
| 未定義の参照（`Reference … undefined`） | 0 | 0 |
| 未定義の引用（`Citation … undefined`） | 0 | 0 |
| `??`（PDF の本文） | 0 | 0 |
| `Overfull \hbox` / `\vbox` | 0 | 0 |
| `Float too large` | 0 | 0 |
| hyperref の警告（`Package hyperref Warning`、`Token not allowed`） | 0 | 0 |
| フォント警告（`Font shape … undefined`） | **3**（`C70/min/m/sc`、`C70/min/b/n`、`C70/min/m/it`。入力行 83、127、283） | **未承認**（合格基準の外。例外は未承認） |
| `Underfull \hbox` / `\vbox` | 128 | 合格基準の外（参考） |
| パッケージの警告（`Package … Warning`） | 0 | 参考 |

- 参考文献: 凍結版と現行の `\cite` キーは 49 件で同じ（削除 0、追加 0）。`.bbl` の `\bibitem` は 49 件。
- 詳細（フォント警告の位置、試行、候補）は `round4_record.md` §4.3。

## 段階 B 第 5 回のコンパイル（2026-11-17 06:4x JST）

- 対象: `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`（SHA-256 `1e02658270255da190456a9572391d7a56016e15f64205d2de3027cf7bf20ac0`）。
- 生成物: PDF SHA-256 `ca9ef86a7aabd3d4c0d162866f34be1a1e33b821d6e337b324c7d65996561e92`、120 ページ。
- コマンド: `scratch/jp_paper_review_build/build_rev_timeout.sh`（`timeout` 付き。pdflatex 1〜4 回、bibtex 1 回。すべて終了コード 0）。TeX Live 2026。
- 警告の集計（`rev_build/iclr2027_conference_JP_rev.log`、Python で読んだ件数）:
  - エラー（`^!`）: 0
  - 未定義の参照・引用: 0（`undefined` を含む行は 3 件で、すべて下のフォント警告の行）
  - Overfull（`\hbox`・`\vbox`）: 0
  - Float too large: 0
  - hyperref の警告: 0
  - `??`（PDF の本文）: 0
  - Underfull（参考。合格基準の外）: 126
  - フォント警告（未承認。合格基準の外）: 3（`C70/min/m/sc` 行 83、`C70/min/b/n` 行 127、`C70/min/m/it` 行 283。前回と同じ 3 件。位置の行番号は、前の版と同じ。本回ではフォントの局所修正を試していない。詳細は `font_trial.md`）
- 合格基準の判定: 上の 3 件のフォント警告が残るため、**不合格（承認された例外が無い）**。他の基準は満たす。
- pytest（`.venv/bin/python -m pytest tests/test_jp_paper_review_checks.py -q`）: 9 passed、1 skipped（`protection_manifest_after.md` は Step 13 で作成するため skip）。
- ruff（`.venv/bin/python -m ruff check scripts/jp_paper_review tests/test_jp_paper_review_checks.py`）: All checks passed。
- 注: この回のシェルでは `grep -c` の出力が空になったため、ログの集計は Python で行った（結果は上記）。

## 段階 B 第 6 回（2026-11-17 06:52〜07:00 JST 頃、`round6_record.md` §4）

- コマンド: `timeout 590 bash scratch/jp_paper_review_build/build_rev_timeout.sh`（pdflatex #1〜#4、bibtex の順）。TeX Live 2026（`~/.local/texlive/2026/bin/x86_64-linux`）。
- 最終ビルドの各パスの終了コード: 0。途中のビルド（編集直後）は `pdflatex` の終了コード 1（`! Missing } inserted.`、付録の赤字ブロックの閉じ括弧の欠落。修正済み）。
- 日時: ビルドの完了時刻は未記録（概数 06:57 前後）。
- 改稿 `.tex` SHA-256 `7444e7cff547f53dfde322890eb71a50bf36852567b934754c652570549747f6`。PDF SHA-256 `fb3e2aa2d1e03b45fa45134d1f6c29a8d733ac1766af6cc50a1adc28362490d7`（120 ページ）。
- 件数（ログ・PDF テキストから集計）: エラー（`!`）0、Overfull 0、Float too large 0、未定義の参照 0、未定義の引用 0、`??` 0。
- フォント警告: `Font shape` 3 件（前回と同じ。入力行 83、127、283）。`Underfull \hbox` 127 件（合格基準の対象外）。
- リンク注釈（`count_links.py`）: 改稿 354、凍結版 380。`\hypersetup{hidelinks}` の追加後も注釈は残存。

## 段階 B 第 7 回（2026-11-17 07:02〜07:10 JST）のコンパイル

- 方法: `scratch/jp_paper_review_build/build_rev_timeout.sh`（pdflatex ×4 + BibTeX、各パスに `timeout` 付き）。生成物は `scratch/jp_paper_review_build/rev_build/` のみ。原稿のディレクトリには書いていない。
- 測定の回数: 第 7 回の編集（R3、R2、R5）の後にそれぞれコンパイル（計 3 回）。最後に、コメントのみの修正（MV-63）を含めて最終のコンパイル（計 4 回の完走。すべて終了コード 0）。
- 最終の版: `.tex` SHA-256 `9300d3b269230b4a0d2aa52fe9fa4d71e8821f948ec33b1ea6f3924bf94e03ff`（10,550 行）。PDF SHA-256 `dd49c4e37b0fa11977dbc72feee2598e35697a4febb7a20729841df86e32e81c`、**121 ページ**（第 6 回は 120 ページ）。
- 件数（ログ `iclr2027_conference_JP_rev.log` の集計、最終の版）:
  - エラー（`^!`）: **0**
  - Overfull（`\hbox`・`\vbox`）: **0**
  - Float too large: **0**
  - 未定義の参照（`LaTeX Warning: Reference`）: **0**。未定義の引用（`LaTeX Warning: Citation`）: **0**
  - PDF テキストの `??`: **0**
  - `Underfull \hbox`: 124 件（第 6 回は 127 件。合格基準の対象外）
  - hyperref の警告（`hyperref Warning`）: 0
- フォント警告: `Font shape` **3 件**（予定どおり。`C70/min/m/sc`、`C70/min/b/n`、`C70/min/m/it`。例外は未承認、`font_trial.md` の第 4 回の節のとおり）。
- 引用キー: 本文の `\cite` の一意キー **49**（凍結版と同じ 49。差分 0）。
- ページ位置の測定は `page_count_record.md` の第 7 回の節を参照。

## 段階 B 第 8 回（2026-11-17 07:17〜07:31 JST）のコンパイル

- 方法: `scratch/jp_paper_review_build/build_rev_timeout.sh`（pdflatex ×4 + BibTeX、各パス `timeout`）。生成物は `scratch/jp_paper_review_build/rev_build/` のみ。
- 測定の回数: 基準（変更前の版）1 回、各圧縮の変更の後 6 回（a1、a2、b1、b2、c、d）、精度修正 A・B の後 1 回、赤字の書式の整理（コメントのみ）の後 2 回。合計 10 回の完走。すべてのパスの終了コード 0（最後のビルドを含む）。
- 最終の版: `.tex` SHA-256 `076a27988ecbf20b57c2ed889e3a893f2b34cb40e89cf12da018dac32811552c`（10,628 行）。PDF SHA-256 `46c0f8679ceec18b364363964c43c37f1cda93fc4ad1a9f9867cba39282a5b3a`、**121 ページ**。
- 件数（ログの集計、最終の版。Python で数えた）:
  - エラー（`^!`）: **0**
  - Overfull（`\hbox`・`\vbox`）: **0**。Float too large: **0**
  - 未定義の参照・引用: **0**・**0**。PDF テキストの `??`: **0**
  - `Underfull \hbox`: 125（合格基準の対象外。第 7 回は 124）
  - `Font shape`（フォント警告）: **3**（予定どおり。`C70/min/m/sc`、`C70/min/b/n`、`C70/min/m/it`。未承認の例外）
  - hyperref の警告: 0
- 引用キー（`\cite` の一意キー）: 改稿 **49**、凍結版 **49**。差分 0（`\cite` の参照の変更は無し）。
- 赤字: 有効な赤字コマンド 147、コメント行の赤字 5、独立修正ブロック 136、`check_red_block_metadata` 0 件（`round8_record.md` §7）。
- 凍結版 `1664d882…`、`_moto` `6985c466…`: 変更なし。
- 注: この回の shell では `grep -c` が出力を返さなかったため、件数は Python で集計した（上記）。
