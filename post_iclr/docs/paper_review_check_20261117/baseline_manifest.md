# 基準の記録（修正前）: 査読対応の確認と緑字修正

作業日: 2026-11-18。修正前の原稿と記録の状態を、この作業の開始時点で記録する。緑字の修正（Step 8）の前に取得した値である。

## 1. 保護対象の原稿

| 対象 | SHA-256 | 備考 |
|---|---|---|
| `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex` | `b84ad9986cf48bade0a6868968d102a283f10a172cfc2f8fb8aa8652aa1ea5a3` | 修正対象（この作業で変更するのはこのファイルだけ） |
| `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex` | `b84ad9986cf48bade0a6868968d102a283f10a172cfc2f8fb8aa8652aa1ea5a3` | 変更しない。上の原稿と同一内容（両者の SHA-256 は一致） |

## 2. 入力の記録

| 入力 | SHA-256 |
|---|---|
| `iclr2027/ICLR_2027/review2.md` | `6b2355c106bfb836cc769787852e3202c40d14755efa276cb22b307b80bc417e` |
| `aidlc/spaces/default/intents/261117-paper-review-check/inception/requirements-analysis/requirements.md` | `129e04f98b7bb39356ca071fdc2d365518c795660c84ea5097b9202c1a8a211e` |

## 3. 赤字と修正日時の数（`scripts/jp_paper_review/checks.py` の関数で数えた値）

`count_red_by_unit` の結果:

| 単位 | 数 |
|---|---|
| コマンド（有効、本文にあるもの） | 233 |
| コマンド（コメント行の中にあるもの） | 32 |
| 独立修正ブロック（行頭の「% 修正日時:」） | 138 |

`count_red_commands` の内訳: 赤字コマンド総数 265、`\color{red}` が有効 203、`\textcolor{red}` が有効 30。

行頭の「% 修正日時:」の行の数（`count_red_blocks`）は 138 で、文字列「修正日時」を含む行の総数は 210（本文の説明も含むため、ブロック数とは一致しない）。

緑字（`green`）の数: 0。

## 4. 既存の記録の検査（`check_red_block_metadata`）

結果: 問題 3 件。いずれも範囲表記の修正日時（`2026-11-17 07:41–07:49（範囲のみ記録。個別の時刻は未記録）`）が、書式 `YYYY-MM-DD HH:MM` に合わない。

| 行 | 内容 |
|---|---|
| 550 | 修正日時の書式が `YYYY-MM-DD HH:MM` ではない |
| 3592 | 同上 |
| 8786 | 同上 |

これは修正前からある既存の記録であり、赤字の内容に当たるため変更しない（FR4.4）。この作業の検査では、この 3 件を既存の問題として別に扱い、緑字の検査で新たに増えていないことを確認する。

## 5. 既存のテスト（Step 2 の基準）

`.venv/bin/python -m pytest tests/test_jp_paper_review_checks.py -q` の結果: 9 passed, 1 skipped（実行 2026-11-18、修正前）。skip は、既存テストの「Step 13 で protection_manifest_after.md を作るまでは skip する」という条件による（既存テストの仕様で、この作業の変更とは無関係）。

## 6. 変更しないもの（NFR2）

- `data/raw/` 以下
- `results/` 以下（`results/rebuttal/` を含む。読み取りだけを行った）
- 赤字の `{\color{red} ...}` と `\textcolor{red}{...}` のブロック、およびその LaTeX コメント
- `iclr2027/ICLR_2027/` 以下のすべてのファイル
- 既存の `docs/` 文書（上書きしない）
