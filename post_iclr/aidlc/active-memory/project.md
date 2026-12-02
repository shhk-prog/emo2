<!-- AI-DLC keeps this copy in step with aidlc/spaces/default/memory/project.md. Edit that file; this copy is replaced. -->
# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance; contradictions with broader policy
> are rejected. Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

<!-- Project-specific specialisation. -->

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: NEVER [behavior] (affirmed [date]) -->
<!-- Example: NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
- 論文の修正箇所は Overleaf の PDF で赤字に見えるよう {\color{red} ...} で囲み、その中に修正日時・対応する査読指摘・修正前の文を LaTeX コメントで残す (learned 2026-11-16) <!-- cid:261116-jp-paper-review:intent-capture:49b04c39a318e28e524d6163950ab1d62e4943ee64cb3d386d8d62f2235f3500 -->
- 本文のページ数は OpenReview の PDF で数え、タイトル・著者名・謝辞・図表を含め、付録と参考文献は含めない (learned 2026-11-16) <!-- cid:261116-jp-paper-review:intent-capture:be237295ef3ed7917113cc3a9257afe46be25d0130fa5b2005a4dfede5514832 -->
- 著者が指定した比較対象や合格基準を、確認なしに別の基準へ置き換えない。置き換える案は別の確認項目として質問する (learned 2026-11-16) <!-- cid:261116-jp-paper-review:requirements-analysis:b38986f9d9b109ac14e2668f85194c9d242c44a963c9e62f7a4b53244652ef63 -->
- 本文のページ数の判定は、日本語原稿は手元で生成した PDF、英語原稿は実際に OpenReview へ提出する英語 PDF で行い、日本語版の合格を英語版の合格とみなさない（既存の「OpenReview の PDF で数える」は英語原稿に適用する） (learned 2026-11-16) <!-- cid:261116-jp-paper-review:requirements-analysis:4b18b413236fdf3541b3ef5b81c0dd8c8e4a2a38c2b7a238d227f33c7b8069e5 -->
