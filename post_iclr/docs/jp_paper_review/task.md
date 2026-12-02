# 作業タスク: 日本語版 ICLR 2027 論文の精査と修正（Code Generation 段階 A・前半）

- Intent: `261116-jp-paper-review`（ワークスペース `aidlc/spaces/default/intents/261116-jp-paper-review/`）
- 計画: `aidlc/spaces/default/intents/261116-jp-paper-review/construction/code-generation/code-generation-plan.md`
- テストの指示: `aidlc/spaces/default/intents/261116-jp-paper-review/construction/code-generation/unit-test-instructions.md`
- 要件: `aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md`
- 研究上の状態: 「暫定改訂版完成・最終検証未了」（維持する）
- 対象の範囲（今回の実行）: 計画の Step 1、2、3、4、5、6、8 のみ。Step 7（ICLR 採録水準の比較、別の担当者が実施）と Step 9 以降（原稿の修正）は行わない。
- 停止点: Step 8 の終わりで止まり、著者の確認を待つ（計画の段階 A の終わり）。

## 編集と保全の境界

- 編集対象は複製 `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex` だけ（この段階では作成のみで、内容は凍結版と同一）。
- 凍結版 `iclr2027_conference_JP.tex`（SHA-256 `1664d882…`）、`_moto.tex`（`6985c466…`）、`results/`、`data/raw/`（存在しない）、`backups/`、`rebuttal_draft.md`、`review.md`、`review2.md` は変更しない。一覧は `docs/jp_paper_review/protection_manifest_before.md`。
- GPU、SLURM、OpenReview への投稿は行わない。TeX は `~/.local/texlive/2026/bin/x86_64-linux` の版（TeX Live 2026）だけを使う。
- 測定のコンパイルと font 試行は `scratch/jp_paper_review_build/` で行う。

## 版の取り違えの防止

- 版は次の 3 つを区別して書く。
  - 凍結版（SHA-256 `1664d882…`、`pdf_check/after_fix12/build/` の `.tex` と同一）
  - 「2026-11-16 の版」と著者が呼ぶ `9e14669d…`（`pdf_check/after_fix11/build/` の `.tex`、および `backup_manuscript_review_fixes/` の `.tex.before`。凍結版とは別）
  - 作業の複製（作業開始時点は凍結版と同一）
- 件数は必ず版（ハッシュ）を併記する。
- 関係の詳細は `docs/jp_paper_review/version_relation.md` を参照する。
