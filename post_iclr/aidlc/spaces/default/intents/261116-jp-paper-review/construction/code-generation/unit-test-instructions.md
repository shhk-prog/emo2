# 確認スクリプトのテスト手順

対象: `scripts/jp_paper_review/checks.py`（論文の改稿の記録と原稿を検査する確認スクリプト）。zero-Unit の実装なので、Unit の指定は無い。

## テストの枠組み

- テストのフレームワークは、プロジェクトの既存の `pytest`（`pyproject.toml`、`.venv`、Python 3.12）。設定（`pythonpath = ["src", "."]`、既定の `-m 'not slow'`）は変えない。
- 確認スクリプトは標準ライブラリだけで書く。依存関係を追加しない。
- テストは `tests/test_jp_paper_review_checks.py` に置く。テストの入力は、`tmp_path` に作る小さな `.tex` と記録（Markdown）の例で、実際の原稿、`results/`、GPU、ネットワークを使わない。

## 実行するコマンド（この作業のテストだけ）

実行前の確認（runner の準備）:

```bash
source .venv/bin/activate
python -m pytest --version
```

この作業のテスト（単体）:

```bash
python -m pytest tests/test_jp_paper_review_checks.py -q
```

プロジェクト全体のテスト（`python -m pytest -q`）は、この作業では変更しないコードの回帰確認として、Build and Test で実行する。この作業の変更は、新しい `scripts/jp_paper_review/` と `tests/test_jp_paper_review_checks.py` だけで、既存のコードは変えない。

## テストの内容（9 件、Minimal）

要件ごとに 1 件を基本とし、検査の関数ごとに最も狭いレベルで確かめる。

| テスト | 内容 | 要件 |
|---|---|---|
| `test_count_red_commands_and_blocks` | `\color{red}` と `\textcolor{red}` のコマンド数、独立修正ブロック数を、単位別に数える。コメント行の件数を区別する | FR2.3 |
| `test_red_block_metadata_complete` | 赤字ブロックの内側に、修正日時（`YYYY-MM-DD HH:MM`）、対応、修正前の文のコメントがあることを検査する。欠けたブロックを検出する | FR4.4 |
| `test_correspondence_table_complete` | 対応表で、指摘の総数と行数が一致し、位置が空の行（保留を除く）を検出する | FR2.4、FR4.1、FR4.7 |
| `test_move_log_complete` | `move_log.md` の行で、移動元、移動先、修正前の文章、修正日時、対応する指摘が空の行を検出する | FR4.8 |
| `test_verified_wording_search` | 検索の基準の語（`検証済み`、`確認した` など）を本文（コメント行を除く）で検索し、状態が「一次データ検証済み」ではない行への対応づけを検査する | FR6.2 |
| `test_english_diff_ids` | 差分の記録で、対応 ID が重複せず、区分が 3 つのいずれかで、追加差分に赤字の内外が書かれていることを検査する | FR5.3 |
| `test_protection_manifest_diff` | 前後の一覧とハッシュの差を検出する（差が 0 件なら合格） | NFR2 |
| `test_frozen_hashes` | 凍結版と `_moto.tex` のハッシュが、期待値（引数）と一致するかを検査する。一致しない場合を検出する | FR1.1 |
| `test_regression_protected_files_unchanged` | 回帰テスト（実際の記録に対して実行）。凍結版、`_moto.tex`、保護対象のハッシュが、作業の前後で一致する。Step 13 で、`protection_manifest_before.md` と `protection_manifest_after.md` に対して実行する | FR1.1、NFR2 |

エラー・端末の事例: 各関数のテストに、1 件以上の不合格の事例（欠けた入力、書式の違い）を含める（フェーズの基準: 正常系 + 2 件の異常系 / 端末の事例）。コメント行の赤字、空の記録、ハッシュの不一致を使う。

## 期待するカバレッジ

- このテストは、確認スクリプトの分岐（合格と不合格の両方）を網羅することを目標にする。行カバレッジの床は、`bugfix` のスコープで追加の床が無いため設定しない。プロジェクト全体の行カバレッジの床は、Testing Contract に無い。Build and Test が、全体のテストで確認する。
- 閾値の設定（`pyproject.toml` など）を、この作業で変更しない。

## モック・スタブの方針

- ファイルの入出力は、`tmp_path` の小さなファイルで行い、モックを使わない。
- TeX（`pdflatex`、`bibtex`）の実行は、この単体テストの対象外とする。コンパイルの結果の検証は、`compile_record.md` と、Step 5・Step 12 の実際のコンパイルで行う。
- ネットワーク、`results/`、GPU は使わない。

## テストデータの管理

- テストの入力は、テスト関数の中、または `tmp_path` に作り、リポジトリにテスト用のデータファイルを増やさない。
- 実際の原稿と記録に対する検査（`test_regression_protected_files_unchanged` と、Step 12・Step 13 の検査）は、`docs/jp_paper_review/` の記録を引数で渡して実行し、結果を `walkthrough.md` に記録する。凍結版、`results/` は読み取りだけで、テストが書き換えない。

## この作業で実行しないテスト

- LaTeX のコンパイルの合否は、このテストではなく、`compile_record.md` の実測で確認する。
- Overleaf での確認と、英語版の本文のページ数は、著者が行う（FR5.5、FR5.7）。この単体テストの対象に含めない。
