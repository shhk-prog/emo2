# Code Summary: 採録に向けた新実験（E1・E2・E3）

実装は計画（承認済み）の範囲。**GPU 推論・SLURM 投入・既存 `results/` の変更・論文本文の修正はしていない。** 第二者レビューは未実施。実装は、サブエージェントの呼び出しが以前に拒否されたため、このセッションが直接行った（計画の Step 4 からの逸脱）。

## 作成・変更したファイル

新規:
- `configs/future_e1_positive_control.yaml`、`configs/future_e2_state_space.yaml`、`configs/future_e3_scale.yaml`、`configs/future_resources.yaml`
- `src/affective_empathy_eval/future_prereg.py`（事前登録・独立性・予約語・EmoBank の保留）
- `src/affective_empathy_eval/future_runs.py`（E1・E2 専用の run 管理。`u0_*` は import しない）
- `src/affective_empathy_eval/state_space.py`（E2 の純関数・G1 再利用の検査）
- `scripts/future/e1_stimulus_split.py`、`e1_positive_control.py`、`e1_gate_calibration.py`、`e2_state_space.py`、`e2_precheck.py`、`e3_preflight.py`、`estimate_resources.py`、`README.md`
- `scripts/future/slurm/e1_positive_control.sbatch`、`e2_state_space.sbatch`、`e3_scale.sbatch`（案。投入していない）
- `tests/test_future_prereg.py`、`test_future_e1.py`、`test_future_e2.py`、`test_future_e3.py`（104 件）
- `docs/acceptance_experiment_plan/{implementation_plan,task,walkthrough}.md`

変更（最小限）:
- `configs/models.yaml`: scale_3b・scale_7b の qwen・llama に `base_revision` / `instruct_revision` を追加（ローカル HF キャッシュの snapshot）。
- `docs/decision_log.md`: 末尾に 1 行を追記（既存の行は変更していない）。
- `aidlc/.../requirements-analysis/memory.md`: 監査上の追記（既存の行は変更していない）。

## 主な実装判断

- E1 の閾値は、較正のブートストラップ中央値の 50%（m>0 かつ較正の区間下限>0 のときだけ定義。絶対値・符号反転・床値なし）。元データの点推定も併記。
- E1 は常に探索的（`allow_confirmatory_labels: false`）。出力は `min_sufficiency_slope` 1 項目で、Gate 全体の判定は出さない。
- E2 は D = 1 − H だけで判定（帰無の D の 95 パーセンタイルを閾値、評価側の区間下限 > 閾値）。相関の頑健性は差の区間の全体が [−δ, +δ] に収まること。δ・片側水準・M は暫定。
- G1 の再利用は 6 項目の一致が条件。不一致なら停止し GPU 再計算はしない。実データで検査した結果は一致。
- EmoBank の実データは取り込まない（`license_confirmed: false`）。テストは合成データ。

## テスト・検証

- 新規 104 件合格、全体 878 件合格・1 skipped・3 deselected。新規・変更ファイルの `ruff check` / `ruff format --check` は合格（リポジトリ全体には、この作業の前からある指摘が多数）。
- 実行していないもの（理由）: GPU を要する経路（E1 の `build_hf_engine`、E2 の `score_va81_evaluation`・`score_null_controls`）、`run.py --dry-run`（`results/ablation/` に書き込むため）、統合テスト（なし）。

## 計画からの逸脱・注意

- サブエージェントではなく直接実装した。
- 検証の途中で `ruff format` の対象に `tests` 全体を指定した記録がある。その後の確認では、追跡済みテストに差分（pyc を除く）はなく、書式変更が残っている証拠は見つからなかった。ただし未追跡のテスト（`tests/conftest.py` など）は差分を取れないので、著者が内容を確かめること。
- GPU 経路（`e1_positive_control.py` の `build_hf_engine`、`e2_state_space.py` の `_load_bundle`）は、計画 §1.2 が許す読み取り専用の `u0_model` import を使う（`u0_runs`・`u0_records` は import しない）。G6 が並行で変更中のファイルに依存する点は残る。
- レビュー（助言 1 回、READY）の Minor 所見: GPU の dry_run の出力先、承認参照の形式検査、`identity_ok`・符号条件の既定値、`u0_runs` との比較テストの不在、bootstrap 既定引数、models.yaml の revision の照合、7B 開始条件の自己申告の範囲。いずれも未対応で、承認の場で判断する。確証的ラベルの拒否が設定値 1 つに依存する点（Major）も未対応。
- `e3_preflight.py` は `run.py --dry-run` を実行しない（コマンドの組み立てだけ）。
