#!/usr/bin/env bash
#SBATCH --job-name=patent_stepB
#SBATCH --partition=a6000
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_stepB_%j.out
#SBATCH --error=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_stepB_%j.err

set -euo pipefail

MODEL_SET="${1:?MODEL_SET required (e.g. primary_small)}"
FAMILY="${2:?FAMILY required (e.g. qwen)}"
E1_SUBSPACES="${3:-}"

REPO_ROOT="/mnt/nas/home/hiromi/src/emo2"
PY="${REPO_ROOT}/post_iclr/.venv/bin/python"
CFG="${REPO_ROOT}/tokkyo/configs/patent_simple.yaml"
RUN_ID="$(date +%Y%m%d_%H%M%S)_stepB_${MODEL_SET}_${FAMILY}"

mkdir -p "${REPO_ROOT}/tokkyo/results/patent_simple"
cd "${REPO_ROOT}"

export PYTHONUNBUFFERED=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8

echo "[StepB Slurm] JobID=${SLURM_JOB_ID:-local} Node=$(hostname) GPU=${CUDA_VISIBLE_DEVICES:-none} MODEL=${MODEL_SET}/${FAMILY} RUN_ID=${RUN_ID}"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader || true

EXTRA_ARGS=()
if [ -n "${E1_SUBSPACES}" ]; then
  EXTRA_ARGS+=(--e1-subspaces "${E1_SUBSPACES}")
fi

"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/e2_model_pilot_multiturn.py" \
  --config "${CFG}" \
  --model-set "${MODEL_SET}" \
  --family "${FAMILY}" \
  --run-id "${RUN_ID}" \
  --device cuda \
  "${EXTRA_ARGS[@]}"

echo "STEPB_DONE MODEL=${MODEL_SET}/${FAMILY} RUN_ID=${RUN_ID}"
