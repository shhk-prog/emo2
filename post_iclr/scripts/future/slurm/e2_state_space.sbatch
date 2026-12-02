#!/usr/bin/env bash
# E2 状態数の感度分析の採点（va81・帰無対照）の SLURM ジョブ定義【案。投入しない】
#
# 使い方（著者が実行）:
#   export APPROVAL_REF="decision_log:<ID>"   # 形式: decision_log|message|ticket:ID（形式のみ検査）
#   export RUN_KIND=dry_run                       # dry_run（先頭 4 ペア）か production
#   export PHASE=evaluation                       # evaluation（va81 の採点）か calibration（帰無対照）
#   export VARIANT=instruct                       # instruct か base
#   export RUN_ID=e2_dry_001
#   export CONTROLS_JSON=<make-controls の出力>     # PHASE=calibration のとき（U13 の解除後）
#   sbatch scripts/future/slurm/e2_state_space.sbatch
#
# 729 状態は G1 の保存値を再利用する（e2_state_space.py check-g1 / assemble。CPU）。不一致なら停止し、
# 729 の追加の GPU 実行は別途承認を求める（この sbatch には含めない）。
#SBATCH --job-name=e2_state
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
: "${RUN_KIND:?}" "${PHASE:?}" "${VARIANT:?}" "${RUN_ID:?}"

EXTRA=()
if [ "${PHASE}" = "calibration" ]; then
  : "${CONTROLS_JSON:?較正には make-controls の出力が必要（EmoBank の利用条件の確認まで保留）}"
  EXTRA+=(--controls-json "${CONTROLS_JSON}")
fi

python scripts/future/e2_state_space.py score \
  --variant "${VARIANT}" --phase "${PHASE}" --run-kind "${RUN_KIND}" --run-id "${RUN_ID}" \
  --approval-ref "${APPROVAL_REF}" --slurm-job-id "${SLURM_JOB_ID}" "${EXTRA[@]}"
