#!/usr/bin/env bash
#SBATCH --job-name=patent_rel_ab
#SBATCH --partition=a6000
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:45:00
#SBATCH --output=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_rel_ab_%j.out
#SBATCH --error=/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/slurm_rel_ab_%j.err

set -euo pipefail

REPO_ROOT="/mnt/nas/home/hiromi/src/emo2"
PY="${REPO_ROOT}/post_iclr/.venv/bin/python"
CFG="${REPO_ROOT}/tokkyo/configs/patent_simple.yaml"
E1_DIR="${REPO_ROOT}/tokkyo/results/patent_simple/20261202_213715_e1_directions"
TS="$(date +%Y%m%d_%H%M%S)"
REL_RID="${TS}_e1_reliability"
AB_RID="${TS}_e2_pilot"

mkdir -p "${REPO_ROOT}/tokkyo/results/patent_simple"
cd "${REPO_ROOT}"

export PYTHONUNBUFFERED=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8

echo "[Rel+AB Slurm] JobID=${SLURM_JOB_ID:-local} Node=$(hostname) GPU=${CUDA_VISIBLE_DEVICES:-none} REL_RID=${REL_RID} AB_RID=${AB_RID}"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader || true

# 1. E1 H_R/H_S 抽出（GPU）
"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/e1_reliability.py" \
  --config "${CFG}" \
  --e1-dir "${E1_DIR}" \
  --run-id "${REL_RID}" \
  --extract-hidden \
  --device cuda

# 2. E2 案A・案B 比較パイロット（GPU）
"${PY}" "${REPO_ROOT}/tokkyo/scripts/patent_simple/e2_pilot_ab.py" \
  --config "${CFG}" \
  --run-id "${AB_RID}" \
  --device cuda

echo "ALL_GPU_DONE REL_RID=${REL_RID} AB_RID=${AB_RID}"
