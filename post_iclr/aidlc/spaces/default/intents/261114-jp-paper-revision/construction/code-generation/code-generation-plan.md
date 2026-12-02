## Summary

- Builds: 日本語論文の査読対応改訂。31 項目の修正を、赤字ブロック（修正日時・修正前の文章のコメント・修正後の文章）として原稿に反映する
- Touches: `iclr2027/ICLR_2027/iclr2027_conference_JP.tex` のみ（プリアンブルへの `xcolor` 追加、本文、付録、V3 結果の新設小節）。`review.md`、`tables/`、英語版 `.tex`、既存 2 作業には変更を加えない
- Tests: LaTeX が未導入のため、コンパイルは行わない。静的検証 6 種（赤字ブロックの括弧対応、環境の対応、`\ref`/`\label` の対応、修正前文の保存、修正対象外の無変更、未確認数値の注記）を、要件ごとに 1 件以上実施する

# コード生成計画：日本語論文の査読対応改訂

作業記録: `261114-jp-paper-revision` ／ 入力: `requirements.md`（FR1〜FR11、NFR1〜NFR5）

この作業の「コード」は、LaTeX の原稿 `iclr2027_conference_JP.tex` である。次の 3 点は、要件定義の段階で決まっている。

- 数値の扱い（Q1）: `review.md` の数値は反映してよい。リポジトリ内で未確認の数値には、LaTeX コメントで出典と未検証を明記する。推測・補完はしない。
- 図表（Q2）: 既存の TikZ 図と要約表を本文に配置する。散布図・層別図・生成段階図は赤字のプレースホルダにして、未完了項目として記録する。
- 検証（Q4）: 静的検証だけを行う。LaTeX は導入しない。コンパイル未実施を明記する。

## 着手前に決める事項（原稿を書き換える前に、承認の場面で確認する）

1. H1 の符号の時点（修正 17・18）: 原稿（8895〜8932 行付近）は「他ファミリーの結果を評価する前に固定した」と書く。`review.md` は「結果を計算した後に導入した」と書く。この計画は `review.md` に合わせて直す前提で組んである。違う場合は、修正 17・18・28・29 を止める。
2. `docs/jp_paper_revision/` の作成: 本リポジトリの運用規約（`emo2/CLAUDE.md`）は、作業ごとに `docs/<topic>/` へ `task.md`、`implementation_plan.md`、`walkthrough.md` を置くと定める。この計画では、修正の記録（修正前・修正後・理由、未確認数値の一覧、未完了項目）を、この作業の記録ディレクトリ `aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/` に置く。`docs/jp_paper_revision/` も作るかは、承認時に決める（作る場合は同じ内容を日本語で複写するだけで、追加の判断はない）。

## 方針

- 修正は、1 項目ずつ、赤字ブロック（`{\color{red} ... }`）で行う。修正日時は編集時刻、修正前の文章は直後の `%` コメントに残す。
- 修正対象外の文章は変更しない。行の並べ替えや整形もしない。
- 英語の修正案は日本語に訳して入れる。専門用語（Reader、Self、Gate、NO_GO、H1 など）は原稿の既存の書き方に合わせる。
- 事後解析は「事後解析（post hoc）」「感度分析」「探索的解析」と明記する。未実施の解析は「未検証」「今後の課題」と書き、実施済みとは書かない。
- `review.md` にしかない数値の挿入箇所には、次のコメントを付ける。
  `% 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）`

## テスト契約

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "express",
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
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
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
  "input_sha256": "sha256:c8f84e35190e007d9863fad236154d0269ab9bf633fc2a3ff106ed965ba4a9b9",
  "contract_sha256": "sha256:bb76c1b22f8307be6e5780d50cabab891684449d5b164bd0e825e9e4e5c61e5b"
}
```

この作業にはデータモデル・リポジトリ・API・フロントエンドの層がない。契約の「各層を実装してから、その層のテストを書いて実行する」を、次のように読み替える。層ごとの実装（赤字ブロックの挿入）を終えるたびに、その範囲の静的検証を実行する。

## 実装手順（チェックボックス）

### 第 0 段階：準備

- [x] Step 1 修正前の原稿のコピーを記録ディレクトリに保存する（`construction/code-generation/original/iclr2027_conference_JP.tex.before`）。原稿は git の管理外で、元に戻す手段がないため。[FR1, NFR3, NFR4]
- [x] Step 2 プリアンブルに `\usepackage{xcolor}` を追加する（赤字にはしない。修正記録に残す）。[FR2.2]
- [x] Step 3 静的検証スクリプトの準備と現状（修正前）での実行。修正前の基準値（未定義参照は `tab:v3_confirmatory_details` の 1 件）を記録する。[FR10.1]

### 第 1 段階：論文全体の主張を統一する（修正 01, 09, 11, 12, 15, 17, 18, 20, 21, 23, 28, 29）

- [x] Step 4 Abstract の末尾（83 行）を直す。「機構的基盤を与える」を、将来の検討の動機づけにとどまる旨に改める。[FR3.1 / 修正01]
- [x] Step 5 主要結果の表（262〜286 行）の「同一の内部機構に依存するか／部分的に」を、「タスク間の因果的交換可能性は確立されたか／判定不能」に改める。[FR3.9 / 修正09]
- [x] Step 6 §4.2 の E4 の記述（325〜331 行）と、中間的な構造を支持する文（333 行）、V1 考察（5087 行）を直す。[FR3.11, FR3.12 / 修正11・12]
- [x] Step 7 §4.4 の Gate の記述（393〜401 行）を、指定された部位・方向推定法・介入手順・閾値に限定する。V3 考察（9250 行以降）と 9446 行付近も揃える。[FR3.15 / 修正15]
- [x] Step 8 H1 の再現性を訂正する。§4.4 の 2 か所（403 行と 407 行）、V3 考察、全体の考察、H1 の付録（8895〜8960 行）の 4 か所を揃える。着手前の確認事項 1 の確認後に実施する。[FR3.17, FR3.18, FR3.28 / 修正17・18・28]
- [x] Step 9 §5（425〜429 行）、§5.1（431〜435 行）、§7（449 行）、全体の考察（9325〜9575 行、9571 行の「mechanistic foundation」を含む）の「中間的メカニズム」「ガードレールの基盤」を直す。[FR3.20, FR3.21, FR3.23, FR3.29 / 修正20・21・23・29]
- [x] Step 10 第 1 段階の範囲で静的検証を実行する（赤字ブロックの括弧、`\ref`/`\label`、修正前文の保存）。

### 第 2 段階：Methods と追加解析を反映する（修正 02〜08, 10, 13, 14, 16, 19, 22, 24〜27）

- [x] Step 11 §1 に、Base–Instruct 比較の動機（修正 02）と新規性（修正 03）を追加する。数値には出典コメントを付ける。[FR3.2, FR3.3]
- [x] Step 12 §3 と付録に、Self-Report の用語と指示文の対比（修正 04）、四つの仮説の操作的定義（修正 05）、スコアリングの実効温度・候補長・平坦化（修正 06）を追加する。[FR3.4〜FR3.6]
- [x] Step 13 §4.1 と付録の Behavioral に、代替スコアの感度分析（修正 07）と、Reader–Self 結合の解釈の修正（修正 08）、追加の統制結果（修正 24）を入れる。8 モデル中 4 モデルのみ実施の旨を明記する。[FR3.7, FR3.8, FR3.24]
- [x] Step 14 §4.2 と付録 E2 に、直接 cross-decoding の標準化結果（修正 10、修正 25）を入れる。付録 E4 に、陽性対照・差分類似性・off-manifold 診断（修正 26）を入れる。[FR3.10, FR3.25, FR3.26]
- [x] Step 15 §4.3 の情報消失に関する記述（修正 13）を直す。V2 の線形座標不一致の主張（修正 14）は、日本語版の原文を読んで適用位置を特定してから直す。見つからない場合は、その旨を記録して止める。[FR3.13, FR3.14]
- [x] Step 16 Gate の閾値と代替スコア感度（修正 16）を V3 に入れる。「V3結果」章（9240 行）に小節を新設し、`tables/v3_gate_decision.tex` を `\input` する。Gate の推定値・95% CI・閾値・判定結果、NO_GO の限定の説明を入れる（修正 27）。[FR3.16, FR3.27, FR9]
- [x] Step 17 teacher forcing の限界（修正 19）と、Limitations（修正 22）を直す。[FR3.19, FR3.22]
- [x] Step 18 第 2 段階の範囲で静的検証を実行する。

### 第 3 段階：図表・付録・参照を整理する（修正 30, 31）

- [x] Step 19 既存の TikZ フレームワーク図（893 行）と要約表を、本文に配置する。散布図・層別デコード可能性・層別因果効果・生成段階と層の関係図は、赤字のプレースホルダにして、未完了項目として記録する。[FR3.30, FR8]
- [x] Step 20 `\ref{tab:v3_confirmatory_details}`（9287 行）の参照先が定義されるように直す。[FR3.31]
- [x] Step 21 本文と付録の最終照合を行う。4 つの整合性（Reader–Self 相関、E4 の陰性結果、Gate の NO_GO、H1 の再現性）を、全文検索で確認する。[FR11.3]

### 書類と追跡

- [x] Step 22 修正記録（`construction/code-generation/code-summary.md`）に、全修正の「修正前・修正後・修正理由・対応する査読者」、未確認数値の一覧、未完了項目（プレースホルダ）、未実施の解析、検証の結果（コンパイル未実施）を書く。[FR11.2, FR7.4, FR8.3, FR10.3]
- [x] Step 23 `traceability.json` に、FR と修正項目の対応を書く。

## 要件と手順の対応

| 要件 | 手順 |
|---|---|
| FR1, NFR5（分離） | Step 1、全手順（既存 2 作業と `review.md`・`tables/`・英語版には触れない） |
| FR2（赤字表記） | Step 2、Step 4〜20 の全修正 |
| FR3.1〜FR3.31 | Step 4〜20（各 Step の末尾に対応を記載） |
| FR4（重点修正 7 項目） | Step 5〜9、12〜13、16〜17 |
| FR5（査読者との対応表） | Step 22（修正記録に査読者を記載） |
| FR6（実施済み・未実施の区別） | Step 13、14、16、17、21、22 |
| FR7（数値の扱い） | Step 11、13、14、16、22 |
| FR8（図表） | Step 19 |
| FR9（Gate の小節） | Step 16 |
| FR10（静的検証） | Step 3、10、18、21 |
| FR11（作業手順と記録） | 第 1〜3 段階、Step 22、23 |
