# Code Summary: U1 G2 陽性対照

承認済みの一括実装計画(`docs/rebuttal_g2_g5_implementation/implementation_plan.md`)に従い、2026-11-16 に U0 の run の中で実装した。この Unit のコード計画は、実装後に後追いで記録し、同日に本人が承認した(事前承認があったとは記録しない)。GPU は実行していない。

## 作成したファイル

- `configs/rebuttal_g2.yaml`: spec / experiment / upstream / runtime / required。τ と G-N2 の基準は `null`。dry-run は τ を要求しない。
- `scripts/rebuttal/g2_positive_control.py`: P1 / S1 / S2 / P2 / S3、Δβ とペア単位 bootstrap、dry-run、production(`g2_verdict.json`)、`--preflight`、cpu_test。
- `tests/test_g2_positive_control.py`: 19 件。

## 検証

- 単体 19 件合格、全体 628 件合格(3 件は除外)。新規ファイルの ruff は合格。行カバレッジ 90%。
- cpu_test の CLI が最後まで通り、manifest が検証に通る。保護の前後比較は変化なし。
- 実機のモデルは未実行。

## 変更していないもの

既存のコード、結果、未コミットの変更。`likelihood.py` の `raw_recorder` への依存は manifest の `runtime_capabilities` と `uncommitted_code_dependencies` に記録する。

## 未決(config の pending)

`upstream.s2_tolerance`(dry-run の実測後)、`upstream.gn2_criteria`(結果を見る前に固定)。科学的判定は常に `inconclusive`。
