# タスク一覧: G2〜G5 の一括実装(U0〜U4)

状態の凡例: [x] 完了、[ ] 未完了(理由つき)。GPU の実行は許可されていないため、GPU を要するものは「未実行」と書く。

## 承認と原資料の確認

- [x] 現在の Intent を、G2〜G5 全体を扱う `261113-rebuttal-g2-g5` に切り替えた(Plan Approval は無効化していない)。
- [x] stage1〜3、V1〜V9、`pytest-cov`、developer の限定 dispatch の承認を、原資料(当時の会話記録)で確認した → `approval_evidence.md`。
- [x] 一括実装計画を作成し、正式承認を取得した(計画、NFR4.12 の改訂と C6 の `sensitivity_limited`、サブエージェントの範囲、U0 計画の版)→ `implementation_plan.md`。

## 実装(すべて CPU・モックで検証)

- [x] U0: `configs/rebuttal_u0.yaml`、`u0_config.py`、`u0_records.py`、`u0_runs.py`、`u0_protection.py`、`u0_split.py`、`u0_gates.py`、`u0_stats.py`、`u0_model.py`、`u0_synthetic.py`
- [x] G2: `configs/rebuttal_g2.yaml`、`g2_positive_control.py`(dry-run は S2 と clean のみ)
- [x] G3: `configs/rebuttal_g3.yaml`、`g3_independent_gate.py`(discovery と confirmation の 2 段階、pre_V/pre_A を含む)
- [x] G4: `configs/rebuttal_g4.yaml`、`g4_free_generation.py`
- [x] G5: `configs/rebuttal_g5.yaml`、`g5_e4_redesign.py`
- [x] 各実験の `--preflight`(必須設定と承認の状況の一覧、出力先もモデルも作らない)
- [x] 未確定の値は config の `null` で管理し、dry-run と本番の起動時に拒否する(`cpu_test` は拒否しない)

## 検証

- [x] 新規テスト 284 件が合格(U0 共通 142、G2 19、G3 39、G4 41、G5 43)
- [x] 全体の `pytest -q`: 623 passed、3 deselected(基線 341 + 新規 282)。回帰なし
- [x] `ruff check` と `ruff format --check`(新規 27 ファイル)が合格
- [x] 新規コードの行カバレッジ 93%(各モジュール 82% 以上)
- [x] manifest と run_id の検証(U0 のテスト。各実験の cpu_test で manifest が検証に通る)
- [x] 既存結果の不変性(各実験の cpu_test で、保護範囲の前後比較が変化なし)
- [x] 各実験の CLI(cpu_test)が最後まで通る(G2、G3 discovery、G3 confirmation、G4、G5)
- [ ] 承認済みの検証コマンドの `ruff check` の完全な合格 — JP 側の `scripts/rebuttal/r8_appendix_supplement_tables.py` の 13 件の E501 が残る(私のファイルではない。触れていない)
- [ ] 実機のモデルでの検証 — **未実行**(GPU 不許可)。最初の確認は dry-run

## 文書

- [x] `gpu_run_commands.md`(GPU 実行コマンド)
- [x] `pending_and_approvals.md`(未確定設定と、必要な GPU 承認の一覧)
- [x] `walkthrough.md`
- [ ] AI-DLC の U0 の手順の完了 — 成果物(`code-summary.md`、`source-manifest.json`、`traceability.json`)は揃ったが、エンジンが U0 のビルドの手順を返し続け、先に進まない(`walkthrough.md`)
- [ ] U1〜U4 の AI-DLC の記録(エンジンが Unit ごとの手順を要求する。進行は `walkthrough.md` を参照)

## これから(あなたの判断・実行が必要なもの)

- 未確定の値の決定(`pending_and_approvals.md`)
- G2 dry-run の承認と実行(あなたが srun の中で)→ τ の固定 → G2 本番の承認
- G3、G4、G5 の GPU 承認(run_id ごと)
