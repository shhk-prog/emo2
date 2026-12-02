# Code Generation Plan Approval

AI-DLC writes this file when it asks you to approve the plan. To answer here
instead of in chat, write your answer after `[Answer]:` and tell me in chat when you are done.

## Plan Approval

Approve the code plan for u1-g2-positive-control?

- Builds: G2（V3 陽性対照）の実験スクリプトと config。P1 / S1 / S2 / P2 / S3 の各条件、Δβ とペア単位 bootstrap、dry-run（S2 と clean の再計算で τ を測る）、production（`g2_verdict.json` を出力）。科学的判定は常に `inconclusive`
- Touches: `scripts/rebuttal/g2_positive_control.py`、`configs/rebuttal_g2.yaml`、`tests/test_g2_positive_control.py`（すべて新規）。U0 の共通モジュールを呼ぶだけで、既存コード・結果・未コミット変更は変更しない
- Tests: CPU・合成エンジンのみ（19 件）。GPU は使わない
- **この計画は、実装を後追いで記録するものです。** 2026-11-16 の一括実装（承認済みの統合計画 `docs/rebuttal_g2_g5_implementation/implementation_plan.md`）で、U1 のコードは U0 の run の中で先に書かれました。U1 の Unit ごとの記録を整えるため、ここで書かれた内容と検証を計画として示し、Plan App...
- Already changed before you approved (38 files): iclr2027/ICLR_2027/figures/fig1_reader_self_coupling_arousal.pdf, iclr2027/ICLR_2027/figures/fig1_reader_self_coupling_valence.pdf, iclr2027/ICLR_2027/figures/fig2_v1_layer_profiles.pdf, iclr2027/ICLR_2027/figures/fig3_v3_spatiotemporal_maps.pdf, iclr2027/ICLR_2027/iclr2027_conference_JP.tex, iclr2027/ICLR_2027/review.md, iclr2027/ICLR_2027/tables/behavioral_aipsy_coupling_controls.tex, iclr2027/ICLR_2027/tables/behavioral_aipsy_summary.tex, iclr2027/ICLR_2027/tables/v1_e2_standardized_supplement.tex, iclr2027/ICLR_2027/tables/v1_internal_sharing_summary.tex (and 28 more).

Full plan: aidlc/spaces/default/intents/261113-rebuttal-g2-g5/construction/u1-g2-positive-control/code-generation/code-generation-plan.md
Test instructions: aidlc/spaces/default/intents/261113-rebuttal-g2-g5/construction/u1-g2-positive-control/code-generation/unit-test-instructions.md

[Approval Fingerprint]: sha256:v3:4d2a71a0152bc32dc29f87c6ee34eeb1060df07c991a41ecba36fbdcbcd4085b
[Planned Source]: 56345853813596584c74c301e9181337e3eae688226182a2a7bf12522ecf9d3e

- A. Approve Plan
- B. Request Changes
- C. I'll edit the files

[Answer]: A. Approve Plan
