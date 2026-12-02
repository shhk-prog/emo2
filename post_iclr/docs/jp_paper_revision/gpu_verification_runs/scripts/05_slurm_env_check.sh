#!/usr/bin/env bash
# SLURM の設定と GPU 割り当ての確認（GPU の計算はしない。nvidia-smi -L など表示のみ）。
# SLURM の割り当ての中で実行する（srun 経由、または対話セッションの中）。結果は $RUNROOT/diag/env_check_*.txt。
set -uo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$RUNROOT/diag"; f="$RUNROOT/diag/env_check_$(date +%Y%m%dT%H%M%S).txt"
{
  echo "=== $(date -Is) host=$(hostname) ==="
  echo "--- SLURM の環境変数"; env | grep -E '^(SLURM_(JOB_ID|JOB_NAME|JOB_PARTITION|JOB_NODELIST|JOB_GPUS|STEP_GPUS|GPUS_ON_NODE|CPUS_PER_TASK|MEM_PER_NODE)|CUDA_VISIBLE_DEVICES|GPU_DEVICE_ORDINAL)=' | sort
  if [ -n "${SLURM_JOB_ID:-}" ]; then echo "--- scontrol show job"; scontrol show job "$SLURM_JOB_ID" 2>&1 | grep -E 'JobId=|Partition=|NodeList=|AllocTRES|TresPerNode|RunTime|TimeLimit' ; fi
  echo "--- パーティション"; scontrol show partition "${SLURM_JOB_PARTITION:-h100}" 2>&1 | grep -E 'PartitionName|MaxTime|State|Nodes='
  echo "--- ノード"; scontrol show node "$(hostname -s)" 2>&1 | grep -E 'NodeName|Gres|State|Reason|OS='
  echo "--- GPU（表示のみ）"; nvidia-smi -L 2>&1
  nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total,pci.bus_id,uuid --format=csv 2>&1
  echo "--- CPU / OS"; lscpu | grep -E 'Model name|^CPU\(s\)'; uname -r
  echo "--- この節点から見えるパスとキャッシュ"
  for p in "$REPO" "$PY" "$HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-1.5B-Instruct/snapshots/$MODEL_REV" "$REPO/v1/data/processed/aipsy_4split_all.csv"; do [ -e "$p" ] && echo "あり: $p" || echo "**なし**: $p"; done
  echo "--- git commit 6ce8318 が参照できるか"; git -C "$REPO" cat-file -t "$COMMIT" 2>&1
  echo "--- Python / torch のバージョン（CUDA は初期化しない）"
  "$PY" -c "import torch,sys;print(sys.version.split()[0],'torch',torch.__version__,'cuda_build',torch.version.cuda)" 2>&1
} 2>&1 | tee "$f"
echo "保存: $f"
