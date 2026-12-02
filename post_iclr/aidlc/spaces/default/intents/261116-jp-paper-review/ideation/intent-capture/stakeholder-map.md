# Stakeholder Map

## Key Stakeholders and Interests

| Stakeholder | Interest | Source |
|---|---|---|
| 論文の著者 | 日本語版の改稿を受け取り、後で自分で英語版（`iclr2027_conference.tex`）に反映する。そのため修正履歴（赤字、修正前の文のコメント、修正日時、対応する指摘）が必要。 | [Q1] [Q8] |
| 査読者（`review2.md` の指摘者） | 指摘への対応。 | [desc] |
| 査読者（`review.md` の他の査読者を含む） | 指摘を本文の改稿の参考にする。 | [Q12] |
| ICLR 2027 | 投稿先の会議。本文 10 ページ（OpenReview の PDF で、付録と参考文献を除く）の制約。 | [desc] [Q7] |

## Decision-Makers vs. Influencers

| Role | Who | Source |
|---|---|---|
| 意思決定者 | 論文の著者（改稿の範囲を決め、英語版への反映を自分で行う） | [Q1] [Q4] [Q5] |
| 判断を委ねられた者 | Claude（Q6 の情報源と手順で、ICLR の採録水準に達しているかを判断する） | [Q2] [Q6] |
| 影響を与える者 | 査読者（`review2.md` と `review.md` の指摘） | [desc] [Q12] |

## Communication Requirements

| Requirement | Source |
|---|---|
| 修正した各箇所を `{\color{red} ...}` で囲み、修正日時、対応（査読者と指摘番号）、修正前の文を LaTeX のコメントとして残す。英語版へ反映するときの作業履歴にする。 | [Q1] [Q8] |
| 修正箇所の一覧を作り、英語版との差分で赤字の外に変更が無いことを示す。 | [Q10] |
| ICLR 2027 への適合性の精査レポートを作る。 | [Q2] [Q6] |
| 確認できない数値は本文に入れず、指摘一覧で保留として示す。 | [Q3] |
| 報告は各段階の承認ゲートで行う。 | [Q12] |

## Assumptions & Open Questions

None.
