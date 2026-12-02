# Cross-Unit Traceability

この作業はユニットに分けていない（ゼロユニット）。要件の ID ごとの対応を、`aidlc engine sensor-traceability --stage build-and-test` の出力から書く。

## 判定

**不合格（2 件が未対応）**: FR4.2 と FR5.1 が、まだ作られていない（コード生成の段階で `Deferred` とした）。いずれも、日本語版の組版が実行できないことに由来する。

## ID ごとの対応

| ID | 対応 | 担当 | 対象のファイル |
|---|---|---|---|
| FR1.1 | 対応済 | code-generation | `docs/paper_review_check_20261117/review_response_check.md` |
| FR1.2 | 対応済 | code-generation | 同上 |
| FR2.1 | 対応済 | code-generation | 同上 |
| FR2.2 | 対応済 | code-generation | 同上 |
| FR2.3 | 対応済 | code-generation | 同上 |
| FR3.1 | 対応済 | code-generation | 同上 |
| FR3.2 | 対応済 | code-generation | 同上 |
| FR3.3 | 対応済 | code-generation | 同上 |
| FR4.1 | 対応済 | code-generation | `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex` |
| FR4.2 | **未対応** | code-generation（Deferred） | コマンド数の検査は `tests/test_jp_paper_review_green_checks.py` で確認済み。受け入れ条件（ビルドと PDF 上の緑字の表示）が未確認 |
| FR4.3 | 対応済 | code-generation | `tests/test_jp_paper_review_green_checks.py` |
| FR4.4 | 対応済 | code-generation | 同上 |
| FR5.1 | **未対応** | code-generation（Deferred） | 静的検査（参照切れ 0 件、重複ラベル 0 件、引用キー 49 件が `.bib` にある）は `review_response_check.md` 第 5 節。ビルドは未実行 |
| FR6.1 | 対応済 | code-generation | `docs/paper_review_check_20261117/review_response_check.md` |
| NFR1 | 対応済 | code-generation | 同上 |
| NFR2 | 対応済 | code-generation | `docs/paper_review_check_20261117/baseline_manifest.md` |
| NFR3 | 対応済 | code-generation | `docs/paper_review_check_20261117/review_response_check.md` |
| NFR4 | 対応済 | code-generation | 同上 |

## 覆われていない要素

- FR4.2（受け入れ条件のうち、ビルドと PDF 上の緑字の表示）
- FR5.1（組版の合否）

どちらも、Overleaf（または TeX のある環境）で `build-instructions.md` の手順を実行すれば確認できる。承認のゲートで、この不足を示す。
