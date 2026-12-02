#!/usr/bin/env bash
# E3 スケール検証（3B/7B）の SLURM ジョブ定義【案。投入しない】
#
# 使い方（著者が実行）:
#   export APPROVAL_REF="<承認の参照>"
#   export MODEL_SET=scale_3b                      # scale_3b か scale_7b
#   export FAMILY=qwen                             # qwen か llama
#   export STAGE=behavioral                        # behavioral か v1
#   sbatch scripts/future/slurm/e3_scale.sbatch
#
# 7B（scale_7b）は、開始条件 3 つ（3B の完了・著者承認・GPU 管理者承認）が configs/future_e3_scale.yaml の
# scale_7b_gate に記録されるまで、e3_preflight.py が停止するのでジョブは進まない。
# 7B の time・mem は、3B の実測と管理者の確認のあとで決める（下の値は 3B 用）。
# V1 は所要時間の見積もりの確度が低い（推定。Behavioral の 2〜3 倍以上）ので、3B の Behavioral の実測を
# 見てから投入する。分割して再開できるよう、family ごと・Stage ごとに別ジョブにする。
#SBATCH --job-name=e3_scale
#SBATCH --partition=h100
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
source .venv/bin/activate

: "${APPROVAL_REF:?承認の参照がない（GPU 実行は個別承認が必要）}"
: "${MODEL_SET:?}" "${FAMILY:?}" "${STAGE:?}"

# 前提検査（revision 固定・family/Stage の制限・7B の開始条件）。通らなければ停止
python scripts/future/e3_preflight.py --model-set "${MODEL_SET}" --family "${FAMILY}" \
  --stage "${STAGE}" > /dev/null

# 既存の run.py（出力は results/ablation/<model_set>/ に隔離される）
python -m affective_empathy_eval.run --stage "${STAGE}" --model-set "${MODEL_SET}" \
  --family "${FAMILY}" --device cuda:0
