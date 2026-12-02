# Build Instructions

## この手順の入力（コード生成の成果物）

- `code-generation-plan`（`aidlc/spaces/default/intents/261117-paper-review-check/construction/code-generation/code-generation-plan.md`）: 実装の手順と Testing Contract（test-after、Minimal、bugfix の枠）
- `unit-test-instructions`（同じ場所の `unit-test-instructions.md`）: ユニットのテストの実行コマンド（下の「Python のテストと検査」の最初のコマンド）
- `code-summary`（同じ場所の `code-summary.md`）: 作成・変更したファイルと、実行しなかったこと（日本語版の組版）

## 依存関係の導入

- Python は `.venv`（uv 管理、Python 3.12）を使う。グローバル環境には入れない。
- 未作成の場合: `./setup_env.sh`、または `uv venv .venv --python python3.12 && uv pip install -e ".[dev]"`。
- 日本語版の原稿の組版には、TeX Live（`pdflatex` と `bibtex`）が必要。この環境には無い。Overleaf を使う場合は、導入は不要。

## 環境設定

- この作業は、環境変数、サービス、GPU を使わない。
- 原稿の組版は、`iclr2027/overleaf_JP_rev_20261117/README_overleaf.txt` のとおり行う。

## ビルドのコマンド

### Python のテストと検査（この環境で実行できる）

```bash
.venv/bin/python -m pytest tests/test_jp_paper_review_green_checks.py tests/test_jp_paper_review_checks.py -q
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check scripts/jp_paper_review/green_checks.py tests/test_jp_paper_review_green_checks.py
.venv/bin/python -m ruff format --check scripts/jp_paper_review/green_checks.py tests/test_jp_paper_review_green_checks.py
```

### 日本語版の原稿の組版（Overleaf、または TeX Live のある環境で実行する）

作業用の複製を作ってから、複製の中でビルドする。原稿を直接ビルドしない。

```bash
cp -R iclr2027/overleaf_JP_rev_20261117 scratch/jp_paper_review_build/build_YYYYMMDD
cd scratch/jp_paper_review_build/build_YYYYMMDD
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex
bibtex iclr2027_conference_JP_rev
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex
pdflatex -interaction=nonstopmode iclr2027_conference_JP_rev.tex
```

Overleaf では、Compiler を「pdfLaTeX」、Main document を `iclr2027_conference_JP_rev.tex` にして、Recompile する。

## ビルドの確認

- ログ（`.log`）と PDF のテキストに、`scripts/jp_paper_review/green_checks.py` の `find_reference_problems`（未定義の参照・引用の警告）と `find_double_question_marks`（`??` の表示）を適用し、どちらも 0 件であること。
- PDF 上で、緑字（`{\color{green!50!black} ...}`）が緑として見えること。
- 本文のページ数（参考値）を、`pdfinfo` か Overleaf の表示で読む。

## 困ったとき

- `pdflatex: command not found`: TeX Live が無い環境。Overleaf で組版する。
- CJK のフォントの警告（太字・斜体・小型大文字の 3 件）は、凍結版と同じで、著者が技術例外として承認済み（`README_overleaf.txt`）。
- Overleaf の TeX Live の版が違うと、組版が変わることがある。本文のページ数は Overleaf で再確認する。
