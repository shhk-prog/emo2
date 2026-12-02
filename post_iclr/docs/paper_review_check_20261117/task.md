# 作業一覧: 査読対応の確認と緑字修正

作業の記録: `aidlc/spaces/default/intents/261117-paper-review-check/`（承認済みの計画: `construction/code-generation/code-generation-plan.md`）

対象の原稿: `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex`（日本語版の改訂版）

## 作業の範囲

- [x] Step 1: 構造と基準の記録（`baseline_manifest.md`）
- [x] Step 2: テスト実行環境の確認（既存テストの基準の結果は `baseline_manifest.md` の 5 節）
- [x] Step 3: コメントと回答の一覧化（`review_response_check.md` 第 1 節）
- [x] Step 4: 判定（`review_response_check.md` 第 2 節）
- [x] Step 5: 数値の照合（`review_response_check.md` 第 3 節）
- [x] Step 6: 緑字の検査関数（`scripts/jp_paper_review/green_checks.py`）
- [x] Step 7: 検査関数のテスト（`tests/test_jp_paper_review_green_checks.py`）
- [x] Step 8: 緑字の修正（`review_response_check.md` 第 4 節）
- [x] Step 9: 検査の実行（`walkthrough.md`）
- [ ] Step 10: 組版の確認（承認待ち。この作業ではビルドを実行しない。コマンドは `walkthrough.md` に提示する）
- [x] Step 11: 文書と追跡（`review_response_check.md`、`walkthrough.md`。`traceability.json` は呼び出し元が作る）

## 守ること

- `data/raw/` と `results/` の下は変更しない。
- 赤字の既存の箇所と、そのコメントは変更しない。
- 緑字の修正は、原稿の `iclr2027_conference_JP_rev.tex`（`overleaf_JP_rev_20261117`）だけに入れる。
- 著者が指定した比較対象や合格基準を、確認なしに別の基準へ置き換えない。
- GPU、モデル推論、LaTeX ビルドは実行しない（Step 10 は承認後）。
