#!/usr/bin/env bash
#SBATCH --job-name=patent_stageB
#SBATCH --partition=a6000
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:45:00
#SBATCH --output=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_stageB_%j.out
#SBATCH --error=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_stageB_%j.err

set -euo pipefail

REPO_ROOT="/mnt/nas/home/hiromi/src/emo2"
PY="${REPO_ROOT}/post_iclr/.venv/bin/python"
CFG="${REPO_ROOT}/tokkyo/configs/patent_simple.yaml"
TS="$(date +%Y%m%d_%H%M%S)"
RUN_3B="${TS}_stageB_llama3b"
RUN_1B="${TS}_stageB_llama1b"

STEPB_3B="${REPO_ROOT}/tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama"
STEPB_1B="${REPO_ROOT}/tokkyo/results/patent_simple/20261202_140221_stepB_primary_small_llama"

mkdir -p "${REPO_ROOT}/tokkyo/results/patent_simple"
cd "${REPO_ROOT}"

export PYTHONUNBUFFERED=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8

echo "[StageB Slurm] JobID=${SLURM_JOB_ID:-local} Node=$(hostname) GPU=${CUDA_VISIBLE_DEVICES:-none} RUN_3B=${RUN_3B} RUN_1B=${RUN_1B}"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader || true

"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/stageB_neutral_multiturn.py" \
  --config "${CFG}" \
  --model-set scale_3b \
  --family llama \
  --stepb-dir "${STEPB_3B}" \
  --run-id "${RUN_3B}" \
  --device cuda

"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/stageB_neutral_multiturn.py" \
  --config "${CFG}" \
  --model-set primary_small \
  --family llama \
  --stepb-dir "${STEPB_1B}" \
  --run-id "${RUN_1B}" \
  --device cuda

echo "STAGEB_DONE RUN_3B=${RUN_3B} RUN_1B=${RUN_1B}"
