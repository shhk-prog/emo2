# scripts/future: 採録に向けた新実験（E1・E2・E3）

計画: `aidlc/spaces/default/intents/261117-acceptance-experiment-pl/construction/code-generation/code-generation-plan.md`。
**このディレクトリのスクリプトは、GPU を投入しない。** GPU の実行は著者が、run_id ごとに承認したうえで、
自分で `sbatch` / `srun` する。ここに書いたコマンドは、承認後に著者が実行するための案。

## 共通の約束

- 出力は新しい `run_id` の `results/future/<analysis>/<run_id>/`（E3 は `results/ablation/<model_set>/`）。
  既存の `results/` は変更しない。既存の run_id・出力先は上書きできない（`future_runs.py`）。
- `u0_*`（G6 が並行作業中）は変更しない。E1・E2 は専用の run 管理（`future_runs.py`）を使う。
- 位置づけ（E1）: **探索的な較正**。得られた閾値を既存の Gate に直接適用せず、Gate の較正完了とも、
  Gate 全体の GO とも主張しない（出力は `min_sufficiency_slope` 1 項目の判定）。
- EmoBank 3-way の実データは、利用条件の確認まで取り込まない（`license_confirmed: false`）。
- 第二者レビューは未実施（Requirements Analysis・本ステージとも）。

## 実行の前提（CPU・承認不要。いまの環境で実行できる確認）

```bash
source .venv/bin/activate
python -m pytest tests/test_future_prereg.py tests/test_future_e1.py tests/test_future_e2.py tests/test_future_e3.py tests/test_future_hardening.py -q
python scripts/future/e1_positive_control.py --run-kind production --run-id e1_plan_001 --dry-run   # 重み・GPU・出力なし
python scripts/future/e2_state_space.py score --variant base --phase evaluation --run-kind dry_run --run-id e2_plan_001 --dry-run
python scripts/future/e2_state_space.py check-g1 --variant instruct   # G1 の保存値の互換性（メタデータのみ）
python scripts/future/e2_state_space.py check-g1 --variant base
python scripts/future/e3_preflight.py --model-set scale_3b --architecture
python scripts/future/estimate_resources.py
```

## E1（最優先）: 陽性対照・`min_sufficiency_slope` の探索的な較正

1. （著者）新規刺激集合を用意し、出所の記録（JSON）を付ける。EmoBank 以外。
2. （CPU）独立性の検査と分割: `python scripts/future/e1_stimulus_split.py --stimuli-csv <csv> --provenance-json <json> --run-id e1_split_001`
3. （著者）出力の `ids.csv` の SHA-256 を `docs/decision_log.md` に登録する（`FUTURE_STIMULI_FROZEN <sha256>`）。
   設定の spec ハッシュも登録する（`FUTURE_PREREG e1 <spec_hash>`。ハッシュは `--dry-run` で表示される）。
4. （GPU・承認後）dry_run → 較正 → 評価。`scripts/future/slurm/e1_positive_control.sbatch` の先頭の使い方を参照。
5. （CPU）`python scripts/future/e1_gate_calibration.py --calibration-csv ... --evaluation-csv ... --independence-json ... --stimuli-csv <確定済みの刺激 csv> --ids-csv <ids.csv> --provenance-json <出所の json> --run-id e1_judge_001`
   - 独立性は、申告の JSON ではなく、刺激 CSV・確定済み ID ファイル（決定ログの登録ハッシュと照合）・出所の記録・
     既存の 192 ペアから**再計算**する。`--stimuli-csv` `--ids-csv` `--provenance-json` が揃わなければ独立と扱わず、
     確証的ラベルは出ない。申告が独立で再計算が独立でなければ拒否する。

## 共通の注意（GPU 実行・run 管理）

- **承認参照**は `decision_log:ID` / `message:ID` / `ticket:ID` の形式。**形式の検査のみ**で、承認の記録そのものとの
  照合はしない（`run_start.json` の `approval_check` に明記）。run_id ごとの承認は著者が確認する。
- **上流コードの固定**: E1・E2 の設定の `spec.upstream_api` に、読み取り専用で参照する
  `scripts/rebuttal/u0_model.py`・`u0_synthetic.py` の SHA-256 と関数の引数名を固定している。
  cpu_test・dry_run・production の開始時に照合し、**不一致なら停止する**（G6 の変更を確認して著者が固定値を更新する）。
  現在のハッシュは `run_start.json` の `upstream_api_check` に残る。
- **dry_run・cpu_test の出力は `scratch/`** に隔離される（`results/` 配下は拒否）。
  GPU の dry_run は `scratch/future_dry_run`、CPU のテストは `scratch/future_cpu_test`。

## E2: 状態数を絞った感度分析

1. （CPU）`python scripts/future/e2_precheck.py --run-id e2_pre_001`（δ・片側 5%・M の根拠と推定精度）。
   結果と採用値の根拠を `docs/decision_log.md` に登録してから進む（評価データを見る前）。
2. （CPU）G1 の互換性: `check-g1`。**不一致なら停止し、729 状態の追加 GPU 実行の承認を求める**（自動では実行しない）。
3. （GPU・承認後）va81 の評価の採点: `scripts/future/slurm/e2_state_space.sbatch`（PHASE=evaluation）。
4. （保留・U13）帰無対照: EmoBank の利用条件の確認後に `make-controls` → `score`（PHASE=calibration）。
5. （CPU）`assemble`（va81 と G1 の保存値を結合）→ `analyze`。判定は「基準の範囲で矛盾なし」か「未確認」。

## E3: 3B/7B のスケール検証（優先度低）

- 前提検査とコマンド案: `python scripts/future/e3_preflight.py --model-set scale_3b`
- **7B は、`configs/future_e3_scale.yaml` の `scale_7b_gate` の 3 項目が、記録で確認できるまでコマンドが出ない。**
  自己申告の値だけでは通らない: 3B の対象 4 モデル × behavioral・v1 の実行記録（`results/ablation/scale_3b` の
  manifest と summary）、`scale_3b_completed` が指す docs の記録、決定ログの
  `FUTURE_E3_7B_AUTHOR_APPROVAL` / `FUTURE_E3_7B_GPU_ADMIN_APPROVAL` の行（`decision_log:ID` と一致）が必要。
  管理者への確認が実施前の必須条件。
- 実行本体は既存の `python -m affective_empathy_eval.run`。`scripts/future/slurm/e3_scale.sbatch`。
  `run.py --dry-run` は `results/ablation/<model_set>/dry_run/` に書き込むため、この環境では実行していない。

## GPU 実行のあとの記録

- `manifest.json` の `summary.measurement`（所要時間・VRAM のピーク）を、`configs/future_resources.yaml` の
  `measured` に記入する（推定値は上書きしない）。結果が出るたびに `docs/<topic>/` に記録を残す。
