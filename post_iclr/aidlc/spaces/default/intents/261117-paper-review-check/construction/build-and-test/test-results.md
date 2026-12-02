# Test Results

実行日: 2026-11-18（ワークスペースの時計）。Python は `.venv`（3.12）。`PYTHONDONTWRITEBYTECODE=1` と `-p no:cacheprovider` を付け、ワークスペースを書き換えないようにして実行した。

## ビルドの状態

| 項目 | 結果 |
|---|---|
| Python のテストと検査 | 成功（下記） |
| 日本語版の原稿の組版（pdflatex、bibtex） | **未実行。この環境に `pdflatex` と `bibtex` が無い**（`pdflatex: command not found`、`which` でも見つからない）。作業用の複製 `scratch/jp_paper_review_build/build_20261118` までは作成した |

## テストの結果

| コマンド | 結果 | 備考 |
|---|---|---|
| `.venv/bin/python -m pytest -p no:cacheprovider tests/test_jp_paper_review_green_checks.py tests/test_jp_paper_review_checks.py -q` | 18 passed, 1 skipped | 新規 9 件、既存 9 件の合格。既存の 1 件 skip は、既存テストの仕様（保護対象の記録を作る前は理由つきで skip） |
| `.venv/bin/python -m pytest -p no:cacheprovider -q`（全体、既定で `-m 'not slow'`） | 877 passed, 1 skipped, 3 deselected in 217.96s | 失敗 0 件。警告 5 件は `tests/test_confirmatory_pipeline.py` の統計の収束警告（既存の挙動で、この作業とは無関係） |
| `ruff check`（追加した 2 ファイル） | All checks passed | |
| `ruff format --check`（追加した 2 ファイル） | 2 files already formatted | |

- 行カバレッジの下限は、この作業に設けられていない（Minimal 戦略、bugfix の枠）。カバレッジの計測は行っていない。
- 緑字の検査を実際の原稿に適用した結果: 緑字 2 件（有効 2、コメント行 0）、記録の問題 0 件。
- 赤字の不変: 修正前の原稿（`iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`、SHA-256 `b84ad998…`）と、修正後の原稿との差は、追加 14 行、削除 0 行。

## 失敗の詳細

- 失敗したテストはない。
- **未検証の目標（Unverified）: 日本語版の組版**（下の Target Verification Matrix の T6、T7）。原因は、この環境に TeX が無いこと。

## 対処の記録

- 作業内の修正（最大 2 回の試行）: TeX は、この作業の計画に導入が書かれておらず、導入すると環境を変えるため、導入していない。
- 上流の原因の分類: 原稿やコードの欠陥ではなく、実行環境の制約である。コード生成に戻る修正（ライブラリ、版、フラグの変更）では解消しない。
- 候補となる解決策: （a）TeX Live を導入した環境（別のマシン、または Overleaf）で、`build-instructions.md` の手順を実行する。導入には、パッケージの管理者権限とネットワークが必要で、この環境では確認できていない。

## Loop-Back Log

（ループバックは行っていない。）
