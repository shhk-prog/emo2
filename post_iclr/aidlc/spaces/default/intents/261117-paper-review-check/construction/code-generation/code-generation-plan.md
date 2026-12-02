# Code Generation Plan: 査読対応の確認と緑字修正

## Summary

- Builds: 査読者コメントと著者回答への対応の確認レポートと、不足箇所の緑字修正、緑字の自動検査（スクリプトとテスト）
- Touches: `docs/paper_review_check_20261117/`（新規）、`scripts/jp_paper_review/green_checks.py`（新規）、`tests/test_jp_paper_review_green_checks.py`（新規）、`iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex`（緑字の追記と修正のみ）
- Tests: 7 件程度（FR4.2〜FR4.4 と FR5.1 の検査関数の単体テスト、既存の `tests/test_jp_paper_review_checks.py` の回帰確認）

## この計画で決めたこと（承認で確定します。変えたいときは Request Changes で教えてください）

要件分析のレビューで残った懸念（R-01〜R-05）のうち、次の 5 点は、この計画で次のように決めます。

1. **判定の定義（R-01、R-03）**: 判定の 4 段階は次のとおりです。確認の基準（Q1=C の 4 段階）は変えません。定義だけを書き足します。
   - 対応済: 査読者が求めた、または回答が約束した論点のすべてに対し、原稿の該当箇所に、求められた検証・説明・データのいずれかが示されている。
   - 部分対応: 論点の一部にだけ示されている。
   - 未対応: どの論点にも示されていない。
   - 対象外: 査読者のコメントが原稿の変更を求めておらず（肯定的な評価、評価点、倫理フラグなど）、回答も原稿での対応を約束していない。
   - 約束のない項目でも、査読者が原稿での対応を求めている場合は「対象外」にしません。上の定義で判定し、「未対応」「部分対応」なら緑字の追記の対象にします（Q3=B のとおり）。
2. **修正する原稿（R-04）**: `iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex` だけを直します。`iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex` は直しません。両者の差分は確認レポートに書きます。
3. **成果物の置き場（R-05）**: プロジェクトの作業ルールに合わせ、`docs/paper_review_check_20261117/` を新規に作り、`task.md`、`implementation_plan.md`、`walkthrough.md`、確認レポート `review_response_check.md` を置きます。既存の文書は上書きしません。
4. **組版の合否（R-02）**: 日本語版をビルドし、`??` の表示、未定義の参照・引用の警告が 1 件でもあれば不合格として直し、再ビルドします。確認の対象は「緑字の追記箇所と、改訂コメントのある追加箇所（`% 修正日時:` が付いた箇所）」とします。
5. **ページ数（R-08）**: 緑字の追記で本文のページ数が増える可能性があります。判定は今回の範囲外ですが、ビルドした PDF の本文ページ数を参考値として確認レポートに書きます。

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

この作業のテスト対象の層は、業務ロジック（緑字・赤字・組版ログの検査関数）だけです。データモデル、データアクセス、API、フロントエンドの層は、この作業にないため省きます。方法論は test-after（実装してから、その層のテストを書いて実行）です。

## Steps

- [ ] Step 1: 構造と基準の記録（要件 NFR2、NFR4）。`docs/paper_review_check_20261117/` に `task.md`、`implementation_plan.md`、`walkthrough.md` を作る（既存の文書は上書きしない）。修正前の原稿の SHA-256 と、赤字ブロックの数（`scripts/jp_paper_review/checks.py` の `sha256_of` と `count_red_by_unit`）を、`docs/paper_review_check_20261117/baseline_manifest.md` に記録する。
- [ ] Step 2: テスト実行環境の確認。`.venv/bin/python -m pytest tests/test_jp_paper_review_checks.py -q` が通ることを確認し、その結果を `unit-test-instructions.md` の基準として記録する（既存のテストを緑のまま保つ）。
- [ ] Step 3: コメントと回答の一覧化（FR1.1、FR1.2）。`review2.md` から、56jh の W1〜W7、ncUV の W1〜W3 と Q1〜Q2、Vt8r の W1〜W2 と Q1〜Q4、および Vt8r の再コメントを項目ごとに一覧にし、`review_response_check.md` の第 1 節に書く。
- [ ] Step 4: 判定（FR2.1〜FR2.3）。上の定義で、各項目を 4 段階のいずれか 1 つに判定する。根拠として、原稿の該当箇所（節、図表、行番号）を書く。原稿本文は、この段階で初めて章ごとに読む。
- [ ] Step 5: 数値の照合（FR3.1〜FR3.3）。著者回答に書かれたすべての数値を、原稿の本文・表と、`results/rebuttal/` の集計値と照合する。照合に使ったファイル名と項目名、原稿の該当行、回答の該当文を書く。判断できないものは、そう書く。
- [ ] Step 6: 緑字の検査関数の実装（FR4.2、FR4.3、FR4.4、FR5.1）。`scripts/jp_paper_review/green_checks.py` を新規に作る。既存の `checks.py` の関数を再利用し、次の関数を持つ。
  - 緑字のコマンド数を数える関数
  - 各緑字ブロックに、修正日時・対応・修正前の文のコメントがあるかを検査する関数（赤字の `check_red_block_metadata` と同じ形）
  - 修正前後で赤字のブロックが変わっていないことを検査する関数
  - LaTeX のログに、`??` の表示、未定義の参照・引用の警告があるかを検出する関数
- [ ] Step 7: 検査関数のテスト（Step 6 の実装の後）。`tests/test_jp_paper_review_green_checks.py` に、FR4.2、FR4.3、FR4.4、FR5.1 の各 1 件（正常系）と、失敗系 2 件（コメント欠落の検出、未定義の参照の検出）を書き、実行する。
- [ ] Step 8: 緑字の修正（FR4.1〜FR4.4）。判定が「未対応」「部分対応」の項目について、`overleaf_JP_rev_20261117` の原稿を、`{\color{green!50!black} ...}` で囲んで直す。各箇所に、修正日時・対応する査読指摘・修正前の文を、LaTeX コメントで残す。既存の赤字の箇所は変えない。修正した箇所と理由は、確認レポートの第 4 節に一覧にする。
- [ ] Step 9: 検査の実行。Step 8 の後に、`green_checks.py` で緑字のコメント、赤字の不変、を検査する。不合格なら直して再実行する。
- [ ] Step 10: 組版の確認（FR5.1）。日本語版を、`README_overleaf.txt` のとおり pdfLaTeX と BibTeX でビルドする。実行前に、コマンドを提示して承認を取る。ログを検査し、`??`、未定義の参照・引用の警告が 0 件であることを確認する。1 件でもあれば直して再ビルドする。本文のページ数は参考値として記録する。
- [ ] Step 11: 文書と追跡（FR6.1、NFR1、NFR3）。確認レポートに、一覧、判定、数値の照合、緑字の修正の一覧、組版の確認、`ICLR_2027` の原稿との差分、残った問い（R-06〜R-09 の扱いを含む）をまとめる。`walkthrough.md` に、実行した手順と結果を書く。`traceability.json` を作る。

- [x] Step 12: 緑字の検査の修正（レビューの R-04、FR4.3）。`scripts/jp_paper_review/green_checks.py` の `check_green_block_metadata` を、緑字のコマンドを起点に調べる形に直す（修正日時、対応、修正前の文のどれが欠けても検出する）。失敗系のテストを 2 件足す（修正日時の欠落、対応の欠落）。`tests/test_jp_paper_review_green_checks.py` が 9 件になり、既存の `tests/test_jp_paper_review_checks.py` とともに通ることを確認する。
- [x] Step 13: 記録の訂正（レビューの R-03、R-05、R-06）。`docs/paper_review_check_20261117/review_response_check.md` に、計画の決定 1 からの差（部分対応 5 件のうち緑字は 2 件。56jh W1、Vt8r Q1、R5 は著者の確認待ち）を第 4 節に書き、Q-9 の平均エントロピーの書き方を「`results/rebuttal/` では確認できず、原稿の付録 app:sequence_likelihood に記載されている」に直す。`traceability.json` の FR4.2 を、ビルドと PDF 上の表示が未確認であることが分かる形に直す。
  - レビューの R-01（本文の定義の重複）と R-02（用語の混在）は、赤字の内の文と過去の判断に関わるため、直さず、確認レポートの著者への確認事項（Q-4、Q-10 の周辺）に残す。

## 要件との対応

| Plan step | 要件 |
|---|---|
| Step 1 | NFR2、NFR4 |
| Step 3 | FR1.1、FR1.2 |
| Step 4 | FR2.1、FR2.2、FR2.3、NFR1 |
| Step 5 | FR3.1、FR3.2、FR3.3、NFR3 |
| Step 6、7 | FR4.2、FR4.3、FR4.4、FR5.1 |
| Step 8、9 | FR4.1、FR4.2、FR4.3、FR4.4 |
| Step 12 | FR4.3 |
| Step 13 | FR4.2、NFR1、FR6.1 |
| Step 10 | FR5.1 |
| Step 11 | FR6.1、NFR1、NFR3、NFR4 |

## 守ること

- `data/raw/` と `results/` の下は変更しない（NFR2）。
- 既存の赤字の箇所と、その LaTeX コメントは変更しない（FR4.4）。
- 著者が指定した比較対象や合格基準を、確認なしに別の基準へ置き換えない。置き換える案は、別の確認項目として質問する（プロジェクトの規約）。
- ビルドの実行は、コマンドを提示して承認を取ってから行う。GPU は使わない。
