# Code Generation Plan: 日本語版 ICLR 2027 論文の精査と修正

## Summary

- Builds: 日本語原稿の複製（`iclr2027_conference_JP_rev.tex`）の修正と、測定・精査・対応表・検証状態の記録（`docs/jp_paper_review/`）、記録を検査する確認スクリプト
- Touches: `iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex`（新規の複製）、`docs/jp_paper_review/`（新規）、`scripts/jp_paper_review/`（新規）、`tests/test_jp_paper_review_checks.py`（新規）。凍結版、`_moto.tex`、`results/`、投稿済みの査読回答は変更しない
- Tests: 9 件（確認スクリプトの単体テスト 8 件 + 凍結版とバックアップ・保護対象の差分 0 件の回帰確認 1 件）。Minimal、test-after

## 前提

- 上流: `inception/requirements-analysis/requirements.md`（FR1〜FR6、NFR1〜NFR5）。Units Generation は `bugfix` のスコープで省略されているため、Unit は無く、zero-Unit の 1 回の実装として進める。
- 編集対象は複製だけ。凍結版（SHA-256 `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42`）と `_moto.tex`（`6985c4663bdfbcb00eda7a15e4955f1caeffe3e05769c6bce9fb59e7ec78ccc6`）は変更しない。
- 測定のコンパイルは、原稿のディレクトリの外の作業ディレクトリ `scratch/jp_paper_review_build/` で行う（`scratch/` は pytest の収集対象外）。
- GPU、SLURM、OpenReview への投稿は行わない。`results/` は読み取りだけ。
- 2 段階で進める。段階 A（Step 1〜Step 8）は、準備、測定、精査、報告で、原稿を修正しない。段階 A の終わりに著者へ報告し、著者の「進めてよい」を受けてから、段階 B（Step 9〜Step 15）の原稿の修正に進む（Q2 の答え C は、A と B の後に本文の修正を行うとしているため）。

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "bugfix",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra`, `classic` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Include a targeted regression for the bug or vulnerability.",
      "Keep the existing test suite green."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:933f32e0a09112bec79e6ad9d9b07d8fa79b601a7b325fbe1f9a283f191ae54c",
  "contract_sha256": "sha256:8b88443a8c617567a1344d4ec2a14fc8e4e0abe702a4048e68bc207a690b0910"
}
```

テストの層の扱い: この作業にデータモデル、データアクセス、API、フロントエンドの層は無い（論文の改稿と記録の作成）。適用できる層は「業務ロジックに相当する、記録と原稿を検査する確認スクリプト」だけで、test-after に従い、スクリプトを実装した後に、そのテストを書いて実行する（Step 3）。

## 実装の手順

### 段階 A: 準備、測定、精査、報告（原稿を修正しない）

- [x] Step 1 プロジェクト構成と設定の骨組み（FR1、NFR1、NFR2、NFR4）
  - `docs/jp_paper_review/` に `task.md`、`implementation_plan.md`、`walkthrough.md` を作る（既存の記録は上書きしない）。
  - `scratch/jp_paper_review_build/`（測定のコンパイルの作業場所）を作る。
  - 保護対象のファイル一覧と SHA-256 を `protection_manifest_before.md` に記録する。対象は、`results/`（`results/rebuttal/` を含む）、`data/raw/`、`inception/reverse-engineering/backups/`、凍結版、`_moto.tex`、`docs/rebuttal_iclr2027/rebuttal_draft.md`、`iclr2027/ICLR_2027/review.md`、`review2.md`。
  - 凍結版と `_moto.tex` の SHA-256 を確認し、複製 `iclr2027_conference_JP_rev.tex` を `cp -p` で作り、ハッシュが凍結版と一致することを確認する（FR1.1）。
  - 前回の静的検証スクリプト（`static_check.py`）の場所を確認し、再利用できるかを記録する。
- [x] Step 2 既存のテスト実行環境の確認（Testing Contract の runner_step）
  - `.venv` の `python -m pytest --version` を実行し、確認スクリプトのテスト用の単体コマンド（`python -m pytest tests/test_jp_paper_review_checks.py -q`）が動くことを記録する。`pytest` の既定の `-m 'not slow'` と `pythonpath` を変えない。
  - 手元の TeX Live（`pdflatex`、`bibtex`、`kpsewhich`）の版を記録する（FR2.5）。使えなければ、sudo を使わないインストールのコマンドを提示して、著者の実行を待つ。
- [x] Step 3 確認スクリプトの実装と、そのテスト（業務ロジックに相当する層。FR2.3、FR4.4、FR4.7、FR4.8、FR5.2、FR5.3、FR6.2、NFR2）
  - `scripts/jp_paper_review/checks.py` に、次の関数を実装する: 赤字コマンド数と独立修正ブロック数の数え方（FR2.3 の定義を引数にする）、赤字ブロックの記録の完備（修正日時の書式 `YYYY-MM-DD HH:MM`、対応、修正前の文）の検査、対応表の完備（空の位置の行）の検査、`move_log.md` の完備の検査、「検証済み」を示す語の検索と `verification_status.md` への対応づけ、保護対象の前後のハッシュ差分の検査、凍結版と `_moto.tex` のハッシュの検査。
  - `tests/test_jp_paper_review_checks.py` に、各関数に 1 つずつのテストを書き（8 件）、実行する。
- [x] Step 4 出典と基準の確認、記録の様式の確定（FR5.7、FR2.3、FR6.1、FR5.3）
  - ICLR 2027 の公式規定（本文 10 ページ、参考文献と付録は含まない）の出典 URL と適用時点を確認し、`page_count_record.md` の先頭に記録する。確認できなければ「未確認」と書き、ページ数の最終判定を合格としない。
  - `verification_status.md` の先頭に、検証対象ごとの合格・不合格・未検証の判定基準を明文化する。
  - `english_diff.md` の先頭に、段落の分割・統合・移動のときの対応 ID の扱い（変更前後の対応 ID を追跡する表）を定める。
- [x] Step 5 現状の測定（読み取りのみ。FR2.1、FR2.2、FR2.3、NFR1）
  - `scratch/jp_paper_review_build/` で、凍結版の複製を pdfLaTeX 4 回 + BibTeX でコンパイルし、本文のページ数（参考文献の見出しの直前まで）、エラーと警告（共通の定義の項目ごと）を `compile_record.md` に記録する。コマンド、TeX Live の版、日時、`.tex` と PDF の SHA-256 を添える。
  - `\input`・`\include`・`\includegraphics`・`\bibliography`・`\usepackage` の参照先を一覧にし、「手元にある / 無い」を分類する。「Overleaf にあるか」は、著者が確認する欄として空けておく。
  - 赤字を、コマンド数と独立修正ブロック数で数える（凍結版と、複製の作業開始時点のそれぞれ。版とハッシュを併記する）。数え方を定義し、前回の 101 件を再現できるかを記録する。
- [x] Step 6 査読指摘の一覧と対応表、重要な項目の一覧（FR2.4、FR2.7）
  - `review2.md` と `review.md` の、3 人の査読者（56jh、ncUV、Vt8r）の指摘を全件抜き出し、指摘 ID を付けて `review_correspondence.md` を作る。前回の `final_review_matrix.md`（31 項目）との差を記録する。
  - `key_claims.md` に、重要な結論（C-n）、撤回した主張（T-n）、限界（L-n）を ID 付きで一覧にする。A・B・C の再実行結果の不一致と、C を代表とした事後の判断を限界の項目に入れる。
  - `verification_status.md` に、検証の対象、証拠ファイル、検証状態（一次データ検証済み / 集計値との照合のみ / 未検証）の初版を作る。前回の未了項目を引き継ぐ。
- [x] Step 7 ICLR 採録水準との比較レポート（FR3）
  - `paper_selection.md` に、範囲（ICLR 2024〜2026 の採録論文）、手順、除外の基準、選んだ 20〜30 本（各年 5 本以上、ID・題名・年・採否・出典）を記録する。
  - 比較レポート `iclr_fit_report.md` に、4 観点の評価と出典、「Claude の判断」の節を書く。出典のない主張を書かず、確認できない情報は「未確認」とする。
  - 弱点の一覧に、本文または付録での対応案、または対応しない理由を付ける。
- [x] Step 8 フォント代替の試行と、段階 A の報告（FR2.6）
  - `scratch/jp_paper_review_build/` の複製で、太字・斜体・スモールキャップの代替フォントを試し、警告の件数を `font_trial.md` に記録する。残った警告は、例外の候補として、様式（文言、箇所、件数、原因、影響）で記録する。
  - 段階 A の結果（本文ページ数、エラー・警告の件数、赤字の数え方と件数、対応表の件数、弱点の一覧、Claude の判断、未確認の事項）を、著者に報告する。**ここで止まり、著者の確認を待つ。** 著者が、優先順位や例外を確認してから、段階 B に進む。

### 段階 B: 原稿の修正（著者の確認の後）

- [x] Step 9 査読指摘への対応の反映（FR4.1、FR4.3、FR4.4、FR4.5、FR4.6、FR6.2）
  - 複製に、`review2.md` で約束した変更をすべて反映し、3 人の査読者のすべての指摘への対応を、本文または付録の既存の節に反映する。付録の節構成は変えない。精査で見つかった弱点のうち、補強できるものを補強する。
  - 修正した各箇所を `{\color{red} ...}` で囲み、中に、修正日時、対応する指摘、修正前の文のコメントを残す。前回の赤字は維持する。
  - 新しい数値は、`results/` と `results/rebuttal/` に記録があり、再確認できるものに限る。確認できない数値は、本文に入れず、`pending_numbers.md` に載せる。再実験の値は、4 条件への該当と根拠の案を `rerun_judgement.md` に書き、著者が判定する。
  - 「モデルが感情を感じる」とは書かない。検証済みを示す語は、検証状態が「一次データ検証済み」の項目だけに使う。
- [ ] Step 10 本文の 10 ページへの圧縮（FR4.2、FR4.8、FR4.9）
  - 優先順位は、(1) 科学的正確性と査読上の重要事項の保持、(2) 本文に必要な説明の確保、(3) 詳細の付録移動。10 ページを満たせない場合は、自動で削除せず、「未解決」として `page_count_record.md` に記録し、移動候補を添えて著者に判断を求める。
  - 本文から付録へ移した内容、削除した文は、`move_log.md` に、移動元、移動先、修正前の文章、修正日時、対応する指摘を記録する。移動先に、赤字ブロックと修正前の文のコメントを付ける。
  - `body_comprehension_check.md` に、6 項目（研究目的、実験設計、主要結果、主要な数値、限界、結論）の判定を記録する。付録を読まないと主要結論を理解できない項目が 1 件でもあれば、直すまで完了としない。
- [ ] Step 11 コンパイルの警告の解消（FR5.1、FR5.4、FR5.6）
  - `Overfull \hbox`、`Overfull \vbox`、`Float too large` を 0 件にする（図表の寸法の調整。内容は変えない）。
  - フォント警告は、代替フォントで 0 件にする。残す例外があれば、`font_trial.md` に、文言、箇所、件数、原因、影響を記録し、著者の個別の承認を得る。承認のない警告が 0 件であることを合格条件とする。
- [ ] Step 12 最終のコンパイルと本文ページ数の判定（FR5.1、FR5.7）
  - 複製を、手元で（`scratch/jp_paper_review_build/`）、pdfLaTeX 4 回 + BibTeX でコンパイルし、合格基準（エラー、未定義の参照・引用、`??`、Overfull、Float too large、未承認のフォント警告が、すべて 0 件）を確かめる。
  - 日本語版の判定（本文のページ数、生成元の記録、合格または未解決）を、`page_count_record.md` の「日本語版の判定」に記録する。「英語版の判定」は「著者、未了」と書く。10 ページ規定の出典が未確認なら、最終判定を合格としない。
- [ ] Step 13 記録の照合（FR4.7、FR5.2、FR5.3、FR6.1、FR6.2、NFR2）
  - 赤字の修正箇所の一覧を作り、コマンド数と独立修正ブロック数のそれぞれで、照合する。
  - 英語版（`iclr2027_conference.tex`）との差分を、段落・図表・数値・主張の単位で、対応 ID を付けて 3 区分に分類する。基準版と修正版のハッシュを保存し、既存差分と今回の追加差分を分離する。
  - `review_correspondence.md` を最終の位置（節名、`.tex` の行番号、PDF のページ）で更新する。`verification_status.md` を更新し、検索の基準の語で本文を検索して対応づける。
  - 保護対象の一覧とハッシュを `protection_manifest_after.md` に記録し、前後の差が 0 件であることを確かめる。凍結版と `_moto.tex` のハッシュを再確認する。この確認は、回帰テスト（Step 3 のスクリプトを実際の記録に対して実行する 1 件、`test_regression_protected_files_unchanged`）として実行する。
- [ ] Step 14 Overleaf での確認の準備（FR5.5）
  - Overleaf にアップロードするファイル（`iclr2027_conference_JP_rev.tex` と、「Overleaf に無い」ファイル）の一覧を `overleaf_check.md` に作る。著者が Overleaf で確認し、結果（TeX Live の版、ページ数、ログの件数）を記録する手順を書く。Overleaf の結果は互換性の確認であり、本文 10 ページの判定元を切り替えない。
- [ ] Step 15 ドキュメントとトレーサビリティ
  - `code-summary.md` に、作成・変更したファイル、主な判断、テストの結果、計画からの逸脱を書く。`docs/jp_paper_review/walkthrough.md` を完成させる。`traceability.json` を `aidlc engine sensor-traceability` で作り、FR・NFR ごとに実装または記録のファイルを対応づける。
  - 研究上の状態「暫定改訂版完成・最終検証未了」を維持する。未検証を検証済みと書かない。

## 要件との対応

| 要件 | 手順 |
|---|---|
| FR1.1、FR1.2 | Step 1、Step 13 |
| FR2.1〜FR2.3 | Step 5 |
| FR2.4、FR2.7 | Step 6 |
| FR2.5 | Step 2 |
| FR2.6 | Step 8、Step 11 |
| FR3.1〜FR3.3 | Step 7 |
| FR4.1、FR4.3〜FR4.6 | Step 9 |
| FR4.2、FR4.8、FR4.9 | Step 10 |
| FR4.4、FR4.7 | Step 3、Step 9、Step 13 |
| FR5.1、FR5.4、FR5.6 | Step 11、Step 12 |
| FR5.2、FR5.3 | Step 13 |
| FR5.5 | Step 14 |
| FR5.7 | Step 4、Step 12 |
| FR6.1、FR6.2 | Step 4、Step 6、Step 9、Step 13 |
| NFR1 | Step 1、Step 5、Step 12 |
| NFR2 | Step 1、Step 13 |
| NFR3 | 全手順（GPU、SLURM、OpenReview への投稿を行わない。実行コマンドを `compile_record.md` に記録する） |
| NFR4 | Step 1、Step 15 |
| NFR5 | Step 5、Step 12、Step 13 |

## 設定ファイル

- 追加する設定は無い（`pyproject.toml` の pytest 設定は変更しない）。確認スクリプトの対象のパス、版のハッシュは、スクリプトの引数と `docs/jp_paper_review/` の記録で渡し、コードに直書きしない。

## 補足

- 著者の判断が要る事項: 再実験の値の判定（FR4.5）、10 ページに収まらない場合の移動候補（FR4.2）、フォント警告の例外の承認（FR5.6）、Overleaf での確認と、英語版の最終判定（FR5.5、FR5.7）。
- 著者が確認する未確定事項: 複製のファイル名（`iclr2027_conference_JP_rev.tex`）、Overleaf の TeX Live の版。
