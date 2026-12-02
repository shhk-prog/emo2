# H100 実行手順書: G8 多モデル拡張 & Future E1〜E3

作成日: 2026-11-24
前提: **すべてのコマンドは `srun` 等で確保した H100 GPU ノード（例: `iag-03`）上で、著者が手動実行する。**
複数 GPU 並列実行にも対応するよう、`future/configs/*_prod.yaml` の `protect_roots` および `u0_protection.py` の `append_only_roots` は衝突しない設計になっています。

---

## 共通前処理（各 GPU ターミナルで最初に実行）

```bash
cd /mnt/nas/home/hiromi/src/emo2 && source .venv/bin/activate
export CUBLAS_WORKSPACE_CONFIG=:4096:8
DEV="cuda:0"
G8_REF="prod-g8-expand-20261124"
FUT_REF="decision_log:future_prod_20261124"
JOB_ID="${SLURM_JOB_ID:-manual_h100}"
```

---

## §1. G8 多モデル拡張（EmoBank-192 / GoEmotions-192）

完了済み Stage 1 ラン（`g8_emobank_s1_conf_001` / `g8_goemotions_s1_conf_001`）をゲート入力として、残りの Instruct モデルで Stage 2（Discovery → Confirmation）を実行します。

### §1-A. 主対象 4 モデル（`llama1b`, `gemma1b`, `olmo1b`, `qwen3b`）— 1B 全 4 ファミリ + 3B 全 2 ファミリ完遂

2 枚の H100 がある場合は、**GPU-A に `emobank`、GPU-B に `goemotions`** を割り当てると並列で数分〜十数分で完了します。

#### [GPU-A] EmoBank-192 × 4 モデル
```bash
S1_EMO="results/rebuttal/g8_independent_eval/g8_emobank_s1_conf_001"
for TAG in llama1b gemma1b olmo1b qwen3b; do
  echo "=== [G8 EmoBank] $TAG ==="
  python scripts/rebuttal/g8_independent_eval.py \
    --config "g8/configs/g8_emobank_stage2_${TAG}.yaml" \
    --phase discovery --run-kind production --run-id "g8_emobank_s2_${TAG}_disc_001" \
    --stage1-run-dir "$S1_EMO" \
    --approval-ref "$G8_REF" --device "$DEV" --batch-size 81 && \
  SEL=$(python -c "import json; print(json.load(open('results/rebuttal/g8_independent_eval/g8_emobank_s2_${TAG}_disc_001/selection.json')).get('selected') or '')") && \
  if [ -n "$SEL" ]; then
    python scripts/rebuttal/g8_independent_eval.py \
      --config "g8/configs/g8_emobank_stage2_${TAG}.yaml" \
      --phase confirmation --run-kind production --run-id "g8_emobank_s2_${TAG}_conf_001" \
      --stage1-run-dir "$S1_EMO" \
      --discovery-run-dir "results/rebuttal/g8_independent_eval/g8_emobank_s2_${TAG}_disc_001" \
      --approval-ref "$G8_REF" --device "$DEV" --batch-size 81
  else
    echo "[SKIP CONF] $TAG: no candidate selected"
  fi || { echo "FAILED: emobank $TAG"; break; }
done
```

#### [GPU-B] GoEmotions-192 × 4 モデル
```bash
S1_GOE="results/rebuttal/g8_independent_eval/g8_goemotions_s1_conf_001"
for TAG in llama1b gemma1b olmo1b qwen3b; do
  echo "=== [G8 GoEmotions] $TAG ==="
  python scripts/rebuttal/g8_independent_eval.py \
    --config "g8/configs/g8_goemotions_stage2_${TAG}.yaml" \
    --phase discovery --run-kind production --run-id "g8_goemotions_s2_${TAG}_disc_001" \
    --stage1-run-dir "$S1_GOE" \
    --approval-ref "$G8_REF" --device "$DEV" --batch-size 81 && \
  SEL=$(python -c "import json; print(json.load(open('results/rebuttal/g8_independent_eval/g8_goemotions_s2_${TAG}_disc_001/selection.json')).get('selected') or '')") && \
  if [ -n "$SEL" ]; then
    python scripts/rebuttal/g8_independent_eval.py \
      --config "g8/configs/g8_goemotions_stage2_${TAG}.yaml" \
      --phase confirmation --run-kind production --run-id "g8_goemotions_s2_${TAG}_conf_001" \
      --stage1-run-dir "$S1_GOE" \
      --discovery-run-dir "results/rebuttal/g8_independent_eval/g8_goemotions_s2_${TAG}_disc_001" \
      --approval-ref "$G8_REF" --device "$DEV" --batch-size 81
  else
    echo "[SKIP CONF] $TAG: no candidate selected"
  fi || { echo "FAILED: goemotions $TAG"; break; }
done
```

### §1-B. （任意）7B / 8B スケール追加確認（`qwen7b`, `llama8b`）
余裕があれば、上記ループの `for TAG in llama1b gemma1b olmo1b qwen3b` を `for TAG in qwen7b llama8b` に変えてそのまま実行できます（7B/8B の VRAM に余裕を持たせる場合は `--batch-size 27` または `81`）。

---

## §2. （任意）G8 人手最小対の作成・凍結・評価

人手で最小対（minimal pairs）を作成して評価する場合は、ローカル PC（または SSH ポートフォワーディング）で UI を起動して記入し、`freeze` 後に `configs/rebuttal_g8_eval_stage{1,2}.yaml` で評価します。

```bash
# 1) 作成 UI 起動（CPU、127.0.0.1 専用。リモートの場合は ssh -L 8765:127.0.0.1:8765 <host>）
python scripts/rebuttal/g8_authoring_ui.py --port 8765

# 2) 類似度検査・独立評価者記入・凍結（CPU）
python scripts/rebuttal/g8_data_tools.py similarity-check
python scripts/rebuttal/g8_data_tools.py freeze

# 3) H100 での Stage 1 → Stage 2 評価（凍結後に実行）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage1.yaml \
  --phase discovery --run-kind production --run-id g8_manual_s1_disc_001 \
  --approval-ref "$G8_REF" --device "$DEV" --batch-size 81
```

---

## §3. Future E1（陽性対照 & `min_sufficiency_slope` 探索的較正）

- 凍結刺激: `future/data/e1_goemotions_192.csv`（GoEmotions-192、Calibration 96 / Evaluation 96、非 EmoBank、AIPsy 重複 0）
- 確定 ID ファイル: `results/future/e1_stimulus_split/e1_split_001/ids.csv`（`decision_log.md` に事前登録済み）
- 本番設定: `future/configs/e1_positive_control_prod.yaml`（所要目安: 各 variant で数分〜20 分、VRAM 6–8 GB）

### Step 3-1: GPU dry-run（先頭 4 ペア、出力は `scratch/future_dry_run/`）
```bash
E1_CFG="future/configs/e1_positive_control_prod.yaml"
E1_STIM="future/data/e1_goemotions_192.csv"
E1_IDS="results/future/e1_stimulus_split/e1_split_001/ids.csv"

python scripts/future/e1_positive_control.py \
  --config "$E1_CFG" --run-kind dry_run --phase calibration --variant instruct \
  --run-id e1_dryinst_001 --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
  --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"
```

### Step 3-2: GPU 本番（`instruct` と `base` の calibration → evaluation）
```bash
for VAR in instruct base; do
  echo "=== [E1 PROD] $VAR calibration ==="
  python scripts/future/e1_positive_control.py \
    --config "$E1_CFG" --run-kind production --phase calibration --variant "$VAR" \
    --run-id "e1_cal${VAR}_001" --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
    --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV" && \
  echo "=== [E1 PROD] $VAR evaluation ===" && \
  python scripts/future/e1_positive_control.py \
    --config "$E1_CFG" --run-kind production --phase evaluation --variant "$VAR" \
    --run-id "e1_eval${VAR}_001" --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
    --h-cal "results/future/e1_positive_control/e1_cal${VAR}_001/h_cal.npy" \
    --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV" || { echo "FAILED E1 $VAR"; break; }
done
```

### Step 3-3: CPU 集計（較正閾値・判定の算出）
```bash
E1_PROV="future/data/e1_goemotions_192_provenance.json"
E1_INDEP="results/future/e1_stimulus_split/e1_split_001/independence.json"

for VAR in instruct base; do
  python scripts/future/e1_gate_calibration.py \
    --config "$E1_CFG" \
    --calibration-csv "results/future/e1_positive_control/e1_cal${VAR}_001/records.csv" \
    --evaluation-csv "results/future/e1_positive_control/e1_eval${VAR}_001/records.csv" \
    --independence-json "$E1_INDEP" \
    --stimuli-csv "$E1_STIM" --ids-csv "$E1_IDS" --provenance-json "$E1_PROV" \
    --run-id "e1_judge${VAR}_001"
done
```

---

## §4. Future E2（状態空間 81 / 729 / 125 / 27 感度分析）

- 729 状態は既存 G1 保存値を再利用（`check-g1` で Qwen Base / Instruct 両方の完全一致を確認済み）。
- 帰無対照 200 件は `results/future/e2_null_controls/e2_ctl_001/controls.json` に生成済み（GoEmotions `train` Apache-2.0、非 EmoBank、AIPsy 重複 0）。
- 本番設定: `future/configs/e2_state_space_prod.yaml`（所要目安: `va81` evaluation 約 10–15 分 + null calibration 約 30–50 分、VRAM 6–8 GB）

### Step 4-1: GPU dry-run（先頭 4 ペア、出力は `scratch/future_dry_run/`）
```bash
E2_CFG="future/configs/e2_state_space_prod.yaml"
E2_CTL="results/future/e2_null_controls/e2_ctl_001/controls.json"

python scripts/future/e2_state_space.py --config "$E2_CFG" score \
  --variant instruct --phase evaluation --run-kind dry_run --run-id e2_dryinst_001 \
  --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"
```

### Step 4-2: GPU 本番（`instruct` と `base` の evaluation [va81] + calibration [null 200]）
```bash
for VAR in instruct base; do
  echo "=== [E2 PROD] $VAR evaluation (va81) ==="
  python scripts/future/e2_state_space.py --config "$E2_CFG" score \
    --variant "$VAR" --phase evaluation --run-kind production --run-id "e2_eval${VAR}_001" \
    --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV" && \
  echo "=== [E2 PROD] $VAR calibration (null controls 200) ===" && \
  python scripts/future/e2_state_space.py --config "$E2_CFG" score \
    --variant "$VAR" --phase calibration --run-kind production --run-id "e2_null${VAR}_001" \
    --controls-json "$E2_CTL" \
    --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV" || { echo "FAILED E2 $VAR"; break; }
done
```

### Step 4-3: CPU 結合 & 解析（G1 729 状態との結合 + 同値性・識別性判定）
```bash
for VAR in instruct base; do
  python scripts/future/e2_state_space.py --config "$E2_CFG" assemble \
    --variant "$VAR" \
    --va81-npz "results/future/e2_state_space/e2_eval${VAR}_001/va81_scores.npz" \
    --run-id "e2_asm${VAR}_001" && \
  python scripts/future/e2_state_space.py --config "$E2_CFG" analyze \
    --scores-npz "results/future/e2_assemble/e2_asm${VAR}_001/scores.npz" \
    --null-npz "results/future/e2_state_space/e2_null${VAR}_001/null_scores.npz" \
    --model-tag "qwen_${VAR}" \
    --run-id "e2_ana${VAR}_001" || { echo "FAILED E2 CPU $VAR"; break; }
done
```

---

## §5. Future E3（3B / 7B スケール検証：`behavioral` + `v1`）

### §5-A. `scale_3b`（`Qwen2.5-3B` Base/Inst + `Llama-3.2-3B` Base/Inst）— 今すぐ実行可

`results/ablation/scale_3b/` へ隔離出力されるため、既存 `primary_small` の結果には一切影響しません。
所要目安（H100 1 枚あたり）: `behavioral` 約 2–5 時間（2 ファミリ合計）、`v1` は重いためまず `behavioral` を先行させて実測時間を確認するのが安全です。

#### [GPU-A] `scale_3b` — `qwen`
```bash
python scripts/future/e3_preflight.py --model-set scale_3b --family qwen --stage behavioral > /dev/null && \
python -m affective_empathy_eval.run --stage behavioral --model-set scale_3b --family qwen --device "$DEV" && \
python scripts/future/e3_preflight.py --model-set scale_3b --family qwen --stage v1 > /dev/null && \
python -m affective_empathy_eval.run --stage v1 --model-set scale_3b --family qwen --device "$DEV"
```

#### [GPU-B] `scale_3b` — `llama`
```bash
python scripts/future/e3_preflight.py --model-set scale_3b --family llama --stage behavioral > /dev/null && \
python -m affective_empathy_eval.run --stage behavioral --model-set scale_3b --family llama --device "$DEV" && \
python scripts/future/e3_preflight.py --model-set scale_3b --family llama --stage v1 > /dev/null && \
python -m affective_empathy_eval.run --stage v1 --model-set scale_3b --family llama --device "$DEV"
```

### §5-B. `scale_7b`（`Qwen2.5-7B` + `Llama-3.1-8B`）— 3B 完了後のゲート解除手順
事前登録ルール（`configs/future_e3_scale.yaml` の `scale_7b_gate`）により、以下 3 点が記録で確認できるまで `e3_preflight.py` が停止します:
1. `results/ablation/scale_3b/` に 4 モデル × `{behavioral, v1}` の完了 `manifest.json` / `summary.json` が揃い、完了記録を `docs/` に作成する。
2. `docs/decision_log.md` に `FUTURE_E3_7B_AUTHOR_APPROVAL <ID>` と `FUTURE_E3_7B_GPU_ADMIN_APPROVAL <ID>` を追記する。
3. 別設定ファイル（例 `future/configs/e3_scale_7b_prod.yaml`）の `scale_7b_gate` に上記 3 項目を記入して `e3_preflight.py --config future/configs/e3_scale_7b_prod.yaml --model-set scale_7b` を通したうえで実行する。

---

## 推奨実行順序（H100 2 枚並列の効率順）
1. **最速（計 15〜30 分）**: **§1-A（G8 多モデル拡張 4 モデル × 2 データセット）** → GPU-A: EmoBank / GPU-B: GoEmotions
2. **短時間（計 40〜60 分）**: **§3（Future E1）**（GPU-A）と **§4（Future E2）**（GPU-B）を並列実行 → 完了後に CPU で Step 3-3 / Step 4-3 を実行
3. **任意（計 15〜25 分）**: **§1-B（G8 7B/8B 拡張）**
4. **長時間（数時間〜）**: **§5-A（Future E3 `scale_3b`）** → GPU-A: `qwen` / GPU-B: `llama`（まず `behavioral`、その後 `v1`）

---

## §6. H100 1 枚で全実験を自動連続実行（途中操作不要）

H100 GPU 1 枚で **G8 拡張（主対象 4 モデル + 7B/8B 2 モデル）→ Future E1（GPU + CPU 集計）→ Future E2（GPU + CPU 結合・解析）→ Future E3 `scale_3b`（`behavioral` 両ファミリ → `v1` 両ファミリ）** までを途中操作なしで一括実行する場合は、専用スクリプト [run_h100_single_gpu_all.sh](file:///mnt/nas/home/hiromi/src/emo2/scripts/run_h100_single_gpu_all.sh) を実行します。

### 実行コマンド（これ 1 行のみ）
```bash
cd /mnt/nas/home/hiromi/src/emo2 && bash scripts/run_h100_single_gpu_all.sh
```

### このスクリプトの安全機能
- **途中再開・再実行対応**: 既に `manifest.json` が `status == "completed"` かつ保護検査合格の run は自動スキップします（E3 の `run.py` もキャッシュ済み完了結果を自動スキップ）。途中で SLURM 時間切れになっても、同じ 1 行を再実行するだけで続きから再開できます。
- **価値が高く速い順の実行**: 先に G8 主対象（約 20 分）→ E1（約 20 分）→ E2（約 50 分）→ G8 7B/8B（約 25 分、`--batch-size 27` で OOM 回避）→ E3 `behavioral`（両ファミリ）→ 最後に長時間の E3 `v1` を実行するため、時間切れが起きても前半の結果は確実に残ります。
- **ブロック単位の障害隔離**: 仮に 1 ブロックで失敗しても残りのブロックを継続実行し、最後に `PASSED / SKIPPED / FAILED` の一覧と完全ログ（`logs/h100_single_gpu_all_<UTC>.log`）を出力します。
- **一部だけ除外したい場合**: 環境変数で切り替え可能です（例: 長時間の E3 `v1` だけ外して先に他を全部回す場合）:
  ```bash
  cd /mnt/nas/home/hiromi/src/emo2 && INCLUDE_E3_V1=0 bash scripts/run_h100_single_gpu_all.sh
  ```
