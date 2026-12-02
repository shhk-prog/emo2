#!/usr/bin/env bash
# V3 RQ3（Discovery）再実行。**GPU 診断が PASS のときだけ**実行する。SLURM の割り当ての中で実行する（srun 経由）。
# 出力は $RUNROOT/{raw,derived,logs} のみ。既存の v3/results 等には書かない。--force は使わない。
set -euo pipefail
source "$(dirname "$0")/common.sh"
DIAG="$RUNROOT/diag/DIAG_RESULT.json"
[ -f "$DIAG" ] || { echo "[中止] 診断結果がありません。先に 10_gpu_diag.sh を実行してください。" >&2; exit 1; }
[ -n "${SLURM_JOB_ID:-}" ] || { echo "[中止] SLURM の割り当ての外です。srun 経由で実行してください。" >&2; exit 1; }
"$PY" - "$DIAG" "${ACCEPT_WARN:-0}" <<'PYE'
import json, sys, os, datetime, subprocess
d = json.load(open(sys.argv[1])); acc = sys.argv[2] == "1"
st = d.get("status")
if st == "PASS_WITH_WARN" and not acc: sys.exit("[中止] 診断は警告付きです。内容を確認し、受け入れる場合のみ ACCEPT_WARN=1 を付けてください。")
if st not in ("PASS", "PASS_WITH_WARN"): sys.exit(f"[中止] 診断の結果が {st} です。")
if d.get("hostname") != os.uname().nodename: sys.exit(f"[中止] 診断したホスト({d.get('hostname')})と違います。")
age = (datetime.datetime.now().astimezone() - datetime.datetime.fromisoformat(d["timestamp"])).total_seconds()
if age > 12 * 3600: sys.exit("[中止] 診断が 12 時間より古いです。再診断してください。")
uuid = subprocess.run(["nvidia-smi", "--query-gpu=uuid", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
if uuid != d.get("gpu_uuid"): sys.exit(f"[中止] 今回割り当てられた GPU({uuid})は、診断した GPU({d.get('gpu_uuid')})と違います。再診断してください。")
req = os.environ.get("REQUIRE_GPU_UUID")
if req and uuid.replace("GPU-", "").lower() != req.replace("GPU-", "").lower(): sys.exit(f"[中止] 同一 GPU の要求（{req}）と、今回の GPU（{uuid}）が違います。同一環境の再実行としては実行しません。")
rn = os.environ.get("REQUIRE_NODE")
if rn and os.uname().nodename != rn: sys.exit(f"[中止] 同一ノードの要求（{rn}）と、今回のノード（{os.uname().nodename}）が違います。")
print("診断ゲート通過:", st, uuid)
PYE
[ ! -e "$RUNROOT/raw/manifest_rq3_qwen.json" ] || { echo "[中止] 既に実行済みの結果があります（上書きしません）。別の RUNROOT を使ってください。" >&2; exit 1; }
cd "$RUNROOT/code"
export PATH="$RUNROOT/bin:$PATH" PYTHONPATH="$RUNROOT/code/src" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$PY" -c "import affective_empathy_eval; assert '$RUNROOT/code/src' in affective_empathy_eval.__file__, affective_empathy_eval.__file__" 
# 実行前の記録
ts=$(date +%Y%m%dT%H%M%S); LOG="$RUNROOT/logs/rq3_$ts.log"
{ echo "start=$(date -Is) host=$(hostname) job=$SLURM_JOB_ID gpus=${SLURM_JOB_GPUS:-} cvd=${CUDA_VISIBLE_DEVICES:-}"
  echo "commit=$COMMIT model=$MODEL_ID rev=$MODEL_REV seed=$SEED data_sha256=$DATA_SHA256"
  "$PY" -c "import torch,transformers,numpy,pandas;print('torch',torch.__version__,'cuda',torch.version.cuda,'transformers',transformers.__version__,'numpy',numpy.__version__,'pandas',pandas.__version__)"
  nvidia-smi -L
  nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total,pci.bus_id,uuid --format=csv
  echo "partition=${SLURM_JOB_PARTITION:-} nodelist=${SLURM_JOB_NODELIST:-} cpus=$(nproc)"; lscpu | grep -E 'Model name'; uname -r
  scontrol show job "$SLURM_JOB_ID" 2>/dev/null | grep -E 'Partition=|NodeList=|AllocTRES'; } | tee "$RUNROOT/logs/run_meta_$ts.txt"
bash "$HERE_SCRIPTS/snapshot_protected.sh" "$RUNROOT/baseline/protected_before_run_$ts.txt" >/dev/null
set +e
"$PY" -u v3/primary/run_rq3_path_mediation.py --config "$RUNROOT/config/v3_experiments_jp.yaml" --models-config configs/models.yaml --device cuda 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
set -e
echo "end=$(date -Is) exit=$rc" | tee -a "$RUNROOT/logs/run_meta_$ts.txt"
bash "$HERE_SCRIPTS/snapshot_protected.sh" "$RUNROOT/baseline/protected_after_run_$ts.txt" >/dev/null
if diff -q "$RUNROOT/baseline/protected_before_run_$ts.txt" "$RUNROOT/baseline/protected_after_run_$ts.txt" >/dev/null; then echo "既存成果物: 変化なし（OK）"; else echo "[重大] 既存成果物に変化があります。直ちに報告してください:"; diff "$RUNROOT/baseline/protected_before_run_$ts.txt" "$RUNROOT/baseline/protected_after_run_$ts.txt" | head -20; exit 3; fi
exit $rc
