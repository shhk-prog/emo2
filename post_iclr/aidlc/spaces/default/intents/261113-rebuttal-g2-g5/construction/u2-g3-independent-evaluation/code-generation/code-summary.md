# Code Summary: U2 G3 独立 Gate 再評価

承認済みの一括実装計画（`docs/rebuttal_g2_g5_implementation/implementation_plan.md`）に従い、2026-11-16 に U0 の run の中で実装した。この Unit のコード計画は、実装後に後追いで記録し、同日に本人が承認した（事前承認があったとは記録しない）。GPU は実行していない。

## 作成したファイル

- `configs/rebuttal_g3.yaml`: spec / experiment / upstream / runtime / required（phase 別の必須列を持つ）。
- `scripts/rebuttal/g3_independent_gate.py`: discovery（新 seed の分割、全層 × 3 位置の交差検証 R² による層選択、方向・対照・中立平均、選択済み設定のハッシュ）、confirmation（Confirmation の pair だけで旧 Gate の 4 指標を記述的に評価）、`--preflight`、cpu_test。
- `tests/test_g3_independent_gate.py`: 39 件。

## 科学的制約

- 旧 Gate の GO/NO_GO は `legacy_gate`（記述的な旧 Gate 判定）に別記録。確認的な科学的判定は導入していない。科学的判定は `inconclusive` / `not_applicable` のみ。
- production の confirmation は、G2 の `g2_verdict.json` の検証と `g2_additional_approval` の照合が通るまで、出力先を作る前に拒否する。`--run-id` 必須。

## 別途の確認が必要な、実装時に決めた科学的細部

次は仕様に細部がなく、実装時に決めた。**あなたの確認が済むまで暫定**であり、`pending_and_approvals.md` の 3 に維持する。
- pre_V / pre_A では topic TVD を評価せず `not_evaluable` とする（TVD は prompt_end でだけ定義されるため）。
- recalibration の副次評価は `not_evaluated`。

## 検証

単体 39 件合格、全体 628 件合格（3 件は除外）。新規ファイルの ruff は合格。行カバレッジ 94%。cpu_test の CLI（discovery、confirmation）が通る。実機のモデルは未実行。

## 変更していないもの

既存のコード、結果、未コミットの変更。`raw_recorder` への依存は manifest に記録する。

## 未決（config の pending）

`split_seed`、`selection_protocol`、`control_seed`、`p_exploratory_design`、`rq2_causal_pair_ids_file`、`recalibration_reference_natural_shift`、`discovery_run`、`g2_verdict_path`、`g2_additional_approval`。
