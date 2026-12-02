# 作業の記録（walkthrough）

このファイルは、Code Generation 段階 A の前半（Step 1、2、3、4、5、6、8）の実行の経過を時系列で記録する。Step 15 の完成版は、段階 B の後に書く。

## Step 1 プロジェクト構成と設定の骨組み（2026-11-17 03:26 JST 頃）

- 記録の作成: `task.md`、`implementation_plan.md`、`walkthrough.md`、`protection_manifest_before.md`（新規。既存の記録は無かった）。
- 作業場所: `scratch/jp_paper_review_build/`（`README.md` を置いて作成）。
- 保護対象の確認: 凍結版 `1664d882…`、`_moto.tex` `6985c466…`、`rebuttal_draft.md` `3e93af71…`、`review.md` `00ab320d…`、`review2.md` `6b2355c1…` が、要件の値と一致した。`results/` は 576 件、`results/rebuttal/` は 397 件、バックアップは 23 件。`data/raw/` は存在しない。
- 複製: `cp -p iclr2027/ICLR_2027/iclr2027_conference_JP.tex iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`。両方とも `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42`。
- 既存の静的検証スクリプトの確認（再利用の可否）: 後述の `static_check.py` の項を参照。

### 既存の静的検証スクリプト（`static_check.py`）

- 所在: `docs/jp_paper_revision/baseline_20261115/backup_pdffix/static_check.py`（502 行）、`docs/jp_paper_revision/baseline_20261116/backup_manuscript_h100nvl/static_check.py.before`（554 行）。
- 内容: 赤字ブロックの検査 T1〜T9（波括弧、修正日時と修正前コメント、修正前の原稿との差分、参照、xcolor、出典注記、整合性の語句）。
- 再利用の判断: 直接は再利用しない。理由は次のとおり。
  - 比較の基準を `docs/...` の 2026-11-15 時点の `.before` ファイル（`intents/261114-jp-paper-revision/.../original/` を参照する記述）に固定しており、今回の基準（凍結版）と版が違う。
  - 出力（`pdf_check/after_fix3/static_check_T1-T10.txt`）では、赤字ブロック 92 件（2026-11-15 時点）を数えており、今回の定義（101 件）と一致しない。
  - T4 の差分の規則（V3 新設小節のマーカー）は、今回の版には当てはまらない。
- 代わりに、新しい確認スクリプト `scripts/jp_paper_review/checks.py` を作る（Step 3）。T1〜T9 のうち、今回も使う考え方（修正日時と修正前コメントの完備、参照の定義）は、テストの対象として取り入れる。

## Step 2 テスト実行環境と TeX Live（2026-11-17）

- 計画の `runner_step`: `source .venv/bin/activate` 相当として `.venv/bin/python` を使う。`python -m pytest --version` は `pytest 9.1.1`（Python 3.12.3）。
- TeX Live（`~/.local/texlive/2026/bin/x86_64-linux` を PATH に加えて確認）: `pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)`、`BibTeX 0.99e (TeX Live 2026)`、`kpathsea version 6.4.2`。
- sudo、グローバルな pip は使っていない。

## Step 3 確認スクリプトとテスト（完了）

- 実装: `scripts/jp_paper_review/__init__.py`、`scripts/jp_paper_review/checks.py`（標準ライブラリのみ。赤字の数え方、赤字ブロックの記録の完備、対応表の完備、move_log の完備、検証語の検索と対応づけ、英語版差分の ID と区分、保護対象の差分、ハッシュの検査）。
- テスト: `tests/test_jp_paper_review_checks.py`（9 件）。各関数に正常系と異常系を 1 つ以上（コメント行の赤字、書式の違い、欠けた入力、ハッシュの不一致）。
- 実行結果: `.venv/bin/python -m pytest tests/test_jp_paper_review_checks.py -q -rs` の結果は `8 passed, 1 skipped`。skip は `test_regression_protected_files_unchanged` で、理由は「`protection_manifest_after.md` が無いため、回帰確認を行わない（Step 13 で作成する。この skip は合格ではない）」。空振りの合格にはしていない。
- ruff: `ruff check scripts/jp_paper_review tests/test_jp_paper_review_checks.py` は All checks passed。`ruff format --check` は 3 files already formatted（整形は新規ファイルだけに適用）。
- 既存のテストの全体実行（`python -m pytest -q`）は、この段階では行っていない（Build and Test で実行する。この作業は既存のコードを変えていない）。
- `pyproject.toml` は変更していない。
- 実装上の判断: 赤字ブロックの記録の検査は、修正日時の行を含む連続したコメント行の範囲を 1 ブロックの記録とみなす。凍結版では、6 ブロックで対応の行が無いことを検出した（`red_count_record.md` の 4 節）。

## Step 4 記録の様式（完了）

- `page_count_record.md`: 先頭に 10 ページ規定の出典（ICLR 2027 Author Guidelines）を記録。公式ページの取得では、投稿時は 9 ページ、rebuttal と camera-ready で 10 ページ（参考文献と付録は含まない）。原文の逐語の確認は著者に残す。
- `verification_status.md`: 検証の対象、判定の基準（合格・不合格・未検証）、3 区分、数値の照合の基準を先頭に明文化。
- `english_diff.md`: 対応 ID の規則（分割・統合・移動）、英語原稿のハッシュ、3 区分と列名を明文化。

## Step 5 測定（完了、読み取りのみ）

- 凍結版の複製（`scratch/jp_paper_review_build/frozen_copy/`）を pdfLaTeX 4 回 + BibTeX で TeX Live 2026 のコンパイル。エラー、未定義の参照と引用、`??`、Overfull、Underfull、Float too large、フォント警告、C70/min の件数はすべて 0。
- 本文のページ数（凍結版）: 15 ページ（参考文献の見出しが 15 ページ目の途中から始まる）。FR4.2 の上限 10 ページを超える。
- 赤字の数え方: コマンド数（有効 105、コメント行 5、合計 110）、独立修正ブロック数 101（`% 修正日時: YYYY-MM-DD HH:MM` の行の数）。前回の 101 件を再現できた。
- 版の関係: `1664d882…` は凍結版。`9e14669d…` は別の版（`pdf_check/after_fix11/build/` と `backup_manuscript_review_fixes/`）。詳細は `version_relation.md`。
- 参照の一覧（FR2.2）は `compile_record.md` の 6 節。すべて手元にある（TeX Live の標準パッケージを含む）。「Overleaf にあるか」は著者の欄として空けてある。

## Step 6 査読指摘の対応表・重要な項目・検証状態の初版（完了）

- `review_correspondence.md`: 査読指摘は 19 件（56jh 7、ncUV 5、Vt8r 7（追加コメント 1 件を含む））。状況は 対応済み 13、部分対応 4、保留 2、未対応 0。保留は Vt8r-Q1 と Vt8r-C1（新たな解析が必要）。位置は、凍結版の `.tex` 行とPDF ページ（語句の検索による近似）。
- `key_claims.md`: 重要な結論 C-1〜C-6、撤回した主張 T-1〜T-5、限界 L-1〜L-8。A・B・C の再実行の不一致と、C を代表とした事後の判断は L-5 に入れた。
- `verification_status.md`: 初版の表（VS-01〜VS-11）、検索の基準の語の 22 件の対応づけ、前回の未了項目の引き継ぎ、未解消の矛盾の候補（U-1〜U-3）。根拠の未特定が 2 件（52.9、6.590）あり、未解消の矛盾の有無は未判定。

## Step 8 フォント代替の試行（完了）

- `font_trial.md`: 基準の `min`（警告 0）、`gbsn`（警告 0、本文 122 ページ）、`song`（致命的エラー、`cyberb` の TFM が無い）。例外の候補は 0 件。

## 段階 A の状態

- Step 1〜6、Step 8: 完了。Step 7（ICLR 採録水準の比較）は実施していない（別の担当者）。
- Step 9〜15: 実施していない（段階 B は著者の確認の後）。
- 作業中に検出した、この作業の外の変化: `results/` に `g2_qwen_prod_001`（GPU の実行の出力）が増えていた（`protection_manifest_before.md` の注記）。著者の確認が必要。

## 段階 B（Code Generation、Step 9〜12、2026-11-17 JST）

実行した手順（時系列）:

1. 並行作業の記録（`parallel_author_work.md`）: `results/` の再数（583 件、+7）、`g2_qwen_prod_001` の 12 件の更新時刻（02:42〜03:20）、G2 は実行済み（inconclusive）、G3〜G5 は実装中（実行記録なし）。
2. Step 9: 6 件の赤字ブロックに対応の行を補完。10018 行の日時を HH:MM に。本文の修正（Gate の閾値と 96 件・12 通り、E4 の判定不能、Vt8r-C1 の限界、A4 の事後的な層の選択、検証語の 10 件の表現の修正、付録の 4 件の表現の修正）。`move_log.md`、`red_count_record.md`、`verification_status.md`、`pending_numbers.md`、`rerun_judgement.md` を作成・更新。
3. Step 10（未解決）: 関連研究の本文の重複 4 段落を削除し、概観の段落に置き換えた（付録に同内容の節がある。`move_log.md` の MV-01〜05）。図のサイズを縮めた（LY-01〜04）。本文は 15 ページのまま（Gate の推定値などの開示の追加で打ち消された）。候補は `page_count_record.md` の 7.3。
4. Step 11（未解決）: Overfull、Float、未定義の参照・引用、`??` は 0 件。フォント警告は 3 件（凍結版にも存在。Phase A の 0 件の記録は誤り）。割り当ての試行は組版が不安定になり採らなかった（`font_trial.md` の 6 節、`compile_record.md` の 8.3）。
5. Step 12: 最終のビルド（`build_rev.sh`）。エラー 0、フォント警告 3（未達）。日本語版の判定: 未解決（15 ページ）。英語版は著者、未了。
6. 確認: `pytest tests/test_jp_paper_review_checks.py -q` → 8 passed、1 skipped（回帰の確認は Step 13 で作る `protection_manifest_after.md` が必要なため）。`ruff check` → All checks passed。

作業の途中で起きたこと（正直な記録）:

- フォント割り当ての試行で、pdfLaTeX が終わらない状態になり、並行のビルドが重なって一時的な出力が乱れた。最終のビルドは、並行ジョブを止めた後の一回の実行。原稿の変更は、試行の結果を示すコメントだけを残した。
- 作業の途中で、`sed -i` を 1 回使った（`positions.py` のパスの書き換え。指示に反する操作だった）。直後に、作った `.bak` を削除し、以後は Python のファイル書き込みを使わずに、ファイル編集ツールだけで修正した。`positions.py` の内容は、パスの書き換えのみ。
- 凍結版と `_moto.tex` のハッシュは、作業の前後で変わっていない（下の確認）。
