#!/usr/bin/env bash
#SBATCH --job-name=patent_e2_pilot
#SBATCH --partition=a6000
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_e2_pilot_%j.out
#SBATCH --error=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_e2_pilot_%j.err

set -euo pipefail

REPO_ROOT="/mnt/nas/home/hiromi/src/emo2"
PY="${REPO_ROOT}/post_iclr/.venv/bin/python"
CFG="${REPO_ROOT}/tokkyo/configs/patent_simple.yaml"
INPUTS="${REPO_ROOT}/tokkyo/data/processed/patent_simple/inputs_v1.csv"
SUBSPACES="${REPO_ROOT}/tokkyo/results/patent_simple/20261202_213715_e1_directions/derived/subspaces.npz"
RUN_ID="${RUN_ID:-$(date +%Y%m%d_%H%M%S)_e2_pilot}"

mkdir -p "${REPO_ROOT}/tokkyo/results/patent_simple"
cd "${REPO_ROOT}"

export PYTHONUNBUFFERED=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8

echo "[E2 Pilot Slurm] JobID=${SLURM_JOB_ID:-local} Node=$(hostname) GPU=${CUDA_VISIBLE_DEVICES:-none} RUN_ID=${RUN_ID}"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader || true

"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/e2_generate.py" \
  --config "${CFG}" \
  --inputs "${INPUTS}" \
  --subspaces "${SUBSPACES}" \
  --run-id "${RUN_ID}" \
  --pilot \
  --device cuda
