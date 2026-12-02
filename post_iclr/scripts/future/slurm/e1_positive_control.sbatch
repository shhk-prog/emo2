#!/usr/bin/env bash
# E1 陽性対照（探索的な較正）の SLURM ジョブ定義【案。投入しない。著者が承認後に、自分で sbatch する】
#
# 使い方（著者が実行）:
#   export APPROVAL_REF="decision_log:<ID>"       # run_id ごとの個別承認（形式: decision_log|message|ticket:ID。形式のみ検査）
#   export RUN_KIND=dry_run                       # dry_run（先頭 4 ペア）か production
#   export PHASE=calibration                      # calibration か evaluation
#   export VARIANT=instruct                       # instruct か base
#   export RUN_ID=e1_dry_001                      # e1_<名前>_<3 桁> 。既存の run_id は使えない
#   export IDS_FILE=<確定済みの ID ファイル>        # SHA-256 を決定ログに登録済みであること
#   export STIMULI_CSV=<確定済みの刺激 CSV>
#   export H_CAL=<較正 run の h_cal.npy>            # PHASE=evaluation のとき（凍結した較正の状態）
#   sbatch scripts/future/slurm/e1_positive_control.sbatch
#
# fairshare: パーティションを明示（h100）、CPU は 2 コア、GPU は 1 枚。
# 実行ノードは固定しない。ただし異なる GPU 環境の結果は原則プールせず、環境別に集計する。
#SBATCH --job-name=e1_poscon
#SBATCH --partition=h100
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
source .venv/bin/activate

: "${APPROVAL_REF:?承認の参照がない（GPU 実行は run_id ごとの個別承認が必要）}"
: "${RUN_KIND:?}" "${PHASE:?}" "${VARIANT:?}" "${RUN_ID:?}" "${IDS_FILE:?}" "${STIMULI_CSV:?}"

EXTRA=()
if [ "${PHASE}" = "evaluation" ]; then
  : "${H_CAL:?評価には較正で凍結した H_cal が必要}"
  EXTRA+=(--h-cal "${H_CAL}")
fi

python scripts/future/e1_positive_control.py \
  --run-kind "${RUN_KIND}" --phase "${PHASE}" --variant "${VARIANT}" --run-id "${RUN_ID}" \
  --ids-file "${IDS_FILE}" --stimuli-csv "${STIMULI_CSV}" \
  --approval-ref "${APPROVAL_REF}" --slurm-job-id "${SLURM_JOB_ID}" "${EXTRA[@]}"
