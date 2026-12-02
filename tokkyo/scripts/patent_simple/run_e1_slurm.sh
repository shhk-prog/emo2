#!/usr/bin/env bash
#SBATCH --job-name=patent_e1_dir
#SBATCH --partition=6000ada
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_e1_%j.out
#SBATCH --error=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_e1_%j.err

set -euo pipefail

REPO_ROOT="/mnt/nas/home/hiromi/src/emo2"
PY="${REPO_ROOT}/post_iclr/.venv/bin/python"
CFG="${REPO_ROOT}/tokkyo/configs/patent_simple.yaml"
INPUTS="${REPO_ROOT}/tokkyo/data/processed/patent_simple/inputs_v1.csv"
RUN_ID="${RUN_ID:-$(date +%Y%m%d_%H%M%S)_e1_directions}"

mkdir -p "${REPO_ROOT}/tokkyo/results/patent_simple"
cd "${REPO_ROOT}"

export PYTHONUNBUFFERED=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8

echo "[E1 Slurm] JobID=${SLURM_JOB_ID:-local} Node=$(hostname) GPU=${CUDA_VISIBLE_DEVICES:-none} RUN_ID=${RUN_ID}"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader || true

"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/e1_extract_directions.py" \
  --config "${CFG}" \
  --inputs "${INPUTS}" \
  --run-id "${RUN_ID}" \
  --device cuda
