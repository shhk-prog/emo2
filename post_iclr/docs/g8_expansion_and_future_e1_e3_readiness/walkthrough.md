# ウォークスルー: G8 多モデル拡張 & Future E1〜E3 本番実行準備

作成日: 2026-11-24（CPU 検証のみ・GPU 未実行）

---

## 1. 実施した作業一覧

### A. G8 多モデル拡張（EmoBank-192 / GoEmotions-192）
- 生成スクリプト [g8_generate_expansion_configs.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/rebuttal/g8_generate_expansion_configs.py) を作成・実行し、`g8/configs/` 配下に **12 本の新規 Stage 2 YAML** を生成した（既存 6 本の `g8_*_stage{1,2}.yaml` は不変）。
- 全 6 モデルについてローカルキャッシュから層数・相対深度 0.7407（単層・±2 窓）・チャットテンプレート SHA-256・`pad_to=320` 適合（最大結合長 ≤ 222）を検証済み:
  - 主対象 4 モデル（1B 全 4 ファミリ + 3B 全 2 ファミリ完遂）: `llama1b` (L=16, single=11), `gemma1b` (L=26, single=19), `olmo1b` (L=16, single=11), `qwen3b` (L=36, single=26)
  - 任意 7B/8B 2 モデル: `qwen7b` (L=28, single=20), `llama8b` (L=32, single=23)

### B. Future E1〜E2 本番実行ブロッカー 2 件の修正
既存コードの監査で発覚した本番実行時の致命的バグ 2 件を、既存テスト・上流 API 固定（`u0_model.py`, `u0_synthetic.py`）を一切壊さず修正した:
1. [future_runs.py](file:///mnt/nas/home/hiromi/src/emo2/src/affective_empathy_eval/future_runs.py): `take_digest` に `exclude_dirs` を追加し、`FutureRun.start` / `finish` で自身の出力先 `self.out_dir` を除外するよう修正。これにより `output_root` が `protect_roots` 配下であっても自身の新規出力を改変誤検知しなくなり、外部保護ファイルの改変は引き続き厳格に `failed` として検知される。
2. [e1_positive_control.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/future/e1_positive_control.py):
   - `filter_pairs_by_ids_role` を追加し、`--ids-file` 指定時に `role == args.phase`（`calibration` / `evaluation`）のペアのみを順序固定で抽出するよう修正（未フィルタだと `e1_gate_calibration.py` の `reverify_independence` で失敗する問題を解消）。
   - `variant == "base"` で `FormatAwareHFEngine(..., prompt_format="plain")` を使用し、V1/V2/V3/G1/E2 と整合する `plain` プロンプト＋境界正準化を行うよう修正（`instruct` は従来どおり `u0_model.HFEngine`）。

### C. Future E1・E2 本番凍結入力・設定・事前登録（CPU 完了済み）
既存テンプレート `configs/future_e{1,2,3}_*.yaml` は既存テストの不変条件を守るため無改変とし、本番用設定と凍結入力を `future/` 配下へ分離整備した:
- [prepare_e1_e2_inputs.py](file:///mnt/nas/home/hiromi/src/emo2/scripts/future/prepare_e1_e2_inputs.py) により決定論的に生成:
  - **E1 独立刺激**: [e1_goemotions_192.csv](file:///mnt/nas/home/hiromi/src/emo2/future/data/e1_goemotions_192.csv)（GoEmotions-192、`calibration` 96 / `evaluation` 96、非 EmoBank、AIPsy 重複 0）＋ [e1_goemotions_192_provenance.json](file:///mnt/nas/home/hiromi/src/emo2/future/data/e1_goemotions_192_provenance.json)
  - **E2 帰無対照プール**: [e2_goemotions_null_pool.csv](file:///mnt/nas/home/hiromi/src/emo2/future/data/e2_goemotions_null_pool.csv)（GoEmotions `simplified` `train` 1,000 文、Apache-2.0、非 EmoBank、AIPsy 重複 0）
- 本番設定: [e1_positive_control_prod.yaml](file:///mnt/nas/home/hiromi/src/emo2/future/configs/e1_positive_control_prod.yaml) / [e2_state_space_prod.yaml](file:///mnt/nas/home/hiromi/src/emo2/future/configs/e2_state_space_prod.yaml)
- CPU 前処理実行・完了済み:
  - `e1_stimulus_split.py` (`e1_split_001`): `independent: true`、`prot_ok: true`、`ids.csv` SHA-256 = `940a6b53484c6b915d613f8e6988b94a3959fb6531c50673bae2910bfdcc1626`
  - `e2_state_space.py make-controls` (`e2_ctl_001`): 帰無対照 200 件生成完了、`prot_ok: true`、AIPsy との完全一致 0・5-gram 近似重複 0
- [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/docs/decision_log.md) へ以下を追記済み（`approval_ref`: `decision_log:future_prod_20261124`）:
  - `FUTURE_PREREG e1 da0f9f50785eaea4f324da448255eef0e6a96dd3b0d9a75f0bf6b9d6e11b3e4f`
  - `FUTURE_STIMULI_FROZEN 940a6b53484c6b915d613f8e6988b94a3959fb6531c50673bae2910bfdcc1626`
  - `FUTURE_PREREG e2 26ba3f1c31dc1e5773b02706302aa430faad2d8d3e699406d686da55f7cf1f8d`

### D. Future E3（3B / 7B スケール検証）
- `scale_3b`（`Qwen2.5-3B` Base/Inst + `Llama-3.2-3B` Base/Inst、`behavioral` + `v1`）はローカルキャッシュ済み・`e3_preflight.py` 合格済みで即実行可能。
- `scale_7b` は事前登録ゲート `scale_7b_gate`（3B 完了記録 + 著者承認 + GPU 管理者承認）の解除手順を [gpu_run_commands.md](file:///mnt/nas/home/hiromi/src/emo2/docs/g8_expansion_and_future_e1_e3_readiness/gpu_run_commands.md) に記載。

---

## 2. 検証結果（すべて CPU）

- `ruff check`（変更・新規 5 ファイル）: **All checks passed!**
- `ruff format --check`（変更・新規 5 ファイル）: **5 files already formatted**
- `pytest -q`（10 テストファイル: `test_future_{prereg,e1,e2,e3,hardening}.py`, `test_g8_{independent_eval,public_datasets,authoring_ui,expansion_and_future_prod}.py`, `test_multimodel_configs_and_base.py`）: **194 passed in 26.65s**
- 固定済み上流ファイル不変確認:
  - `scripts/rebuttal/u0_model.py` SHA-256: `9eae248d17fcc9fe876792476769e21913c3d7df20aba3b632a5ce8d4be71a9e`（一致）
  - `scripts/rebuttal/u0_synthetic.py` SHA-256: `34dde4a49d1188b68c9d1431d3ec1e17c37e56acafaeaa5970609afd97ce34d8`（一致）
  - `configs/future_e{1,2,3}_*.yaml`・`configs/rebuttal_g{2..7}.yaml`: 無改変

---

## 3. H100 実行手順

すべてのコピー＆ペースト用 H100 コマンド（G8 拡張・G8 人手 UI・Future E1・E2・E3）は [gpu_run_commands.md](file:///mnt/nas/home/hiromi/src/emo2/docs/g8_expansion_and_future_e1_e3_readiness/gpu_run_commands.md) にまとめてあります。

---

## 4. 追記（2026-11-24）: ICLR 本編結果との完全分離監査と `run.py` 隔離バグ修正

ユーザー確認（「結果が ICLR のものと混じらないようになっているか」）を受けて全ステージの書き込み先を実コード監査したところ、`src/affective_empathy_eval/run.py` の `run_behavioral` / `run_v1` が `--model-set scale_3b` 指定時にサブスクリプトへ `--out-dir` / `--input-dir` / `--cache-dir` を渡しておらず、ICLR 本編の `behavioral/results/`・`v1/results/` に上書き・混入してしまうバグを発見・修正した:
- [run.py](file:///mnt/nas/home/hiromi/src/emo2/src/affective_empathy_eval/run.py): `model_set != "primary_small"` のとき、`behavioral` と `v1` の全サブスクリプト（および集計スクリプト・Phase C キャッシュ）を `results/ablation/{model_set}/{raw,derived,cache}/` へ完全隔離するよう修正（`primary_small` の挙動は不変）。
- [summarize_phase_c.py](file:///mnt/nas/home/hiromi/src/emo2/v1/primary/phase_c/summarize_phase_c.py): `--model-set` 引数（既定 `primary_small`）を追加し、`scale_3b` / `scale_7b` 集計時に該当コホートのみを読むよう修正。
- [test_g8_expansion_and_future_prod.py](file:///mnt/nas/home/hiromi/src/emo2/tests/test_g8_expansion_and_future_prod.py): `test_run_py_isolates_scale_3b_outputs_from_primary_iclr_results` を追加して全出力先隔離を自動検証。
