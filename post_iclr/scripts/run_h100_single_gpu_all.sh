#!/usr/bin/env bash
# H100 1 枚で G8 多モデル拡張 + Future E1 + Future E2 + Future E3 (scale_3b) を
# 途中操作なしで順番に完遂するための自動実行スクリプト。
#
# 使い方（H100 GPU を確保した srun / tmux / sbatch 内で実行）:
#   cd /mnt/nas/home/hiromi/src/emo2/post_iclr && bash scripts/run_h100_single_gpu_all.sh
#
# 主な特徴:
# - 仮想環境 (.venv) を自動有効化
# - 既に manifest.json が status=="completed" の run は自動スキップ（途中再実行・再開が安全）
# - 速い順・重要度順に実行:
#     1) G8 多モデル拡張（主対象 4 モデル: llama1b, gemma1b, olmo1b, qwen3b × EmoBank & GoEmotions）
#     2) Future E1（dry-run → instruct/base calibration+evaluation → CPU 較正集計）
#     3) Future E2（dry-run → instruct/base evaluation+null → CPU assemble+analyze）
#     4) G8 7B/8B 拡張（qwen7b, llama8b × EmoBank & GoEmotions、VRAM 安全のため batch-size 27）
#     5) Future E3 scale_3b（qwen/llama の behavioral を先に完了 → その後 qwen/llama の v1）
# - 1 ブロックが失敗しても他ブロックは継続し、最後に全ブロックの成否サマリーを出力
# - ログは logs/h100_single_gpu_all_<UTC>.log に自動保存
#
# 環境変数オプション（既定はすべて 1 = 全実行）:
#   DEV="cuda:0"          使用 GPU デバイス
#   INCLUDE_G8_CORE=1     G8 主対象 4 モデル
#   INCLUDE_E1=1          Future E1
#   INCLUDE_E2=1          Future E2
#   INCLUDE_G8_7B=1       G8 7B/8B 2 モデル
#   INCLUDE_E3_BEH=1      Future E3 scale_3b behavioral
#   INCLUDE_E3_V1=1       Future E3 scale_3b v1

set -u -o pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ ! -f ".venv/bin/activate" ]; then
  echo "[ERROR] .venv/bin/activate が見つかりません: $REPO_ROOT/.venv" >&2
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate

export CUBLAS_WORKSPACE_CONFIG=:4096:8
export PYTHONUNBUFFERED=1

DEV="${DEV:-cuda:0}"
G8_REF="${G8_REF:-prod-g8-expand-20261124}"
FUT_REF="${FUT_REF:-decision_log:future_prod_20261124}"
JOB_ID="${SLURM_JOB_ID:-manual_h100}"

INCLUDE_G8_CORE="${INCLUDE_G8_CORE:-1}"
INCLUDE_E1="${INCLUDE_E1:-1}"
INCLUDE_E2="${INCLUDE_E2:-1}"
INCLUDE_G8_7B="${INCLUDE_G8_7B:-1}"
INCLUDE_E3_BEH="${INCLUDE_E3_BEH:-1}"
INCLUDE_E3_V1="${INCLUDE_E3_V1:-1}"
CHAT_TEMPLATE_DATE="${CHAT_TEMPLATE_DATE:-}"

mkdir -p logs
TS_UTC="$(date -u +%Y%m%dT%H%M%SZ)"
LOG_FILE="logs/h100_single_gpu_all_${TS_UTC}.log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=================================================================="
echo "[START] H100 single-GPU all-in-one run (${TS_UTC})"
echo "  host=$(hostname)  device=${DEV}  slurm_job_id=${JOB_ID}"
echo "  python=$(which python) ($(python --version))"
echo "  log=${LOG_FILE}"
echo "=================================================================="

FAILED_ITEMS=()
PASSED_ITEMS=()
SKIPPED_ITEMS=()

is_completed_manifest() {
  local dir="$1"
  local mf="${dir}/manifest.json"
  if [ ! -f "$mf" ]; then
    return 1
  fi
  python - "$mf" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    sys.exit(1)
st = d.get("status")
prot = d.get("protection", d.get("protection_check", {}))
prot_ok = prot.get("unchanged", True) if isinstance(prot, dict) else True
sys.exit(0 if (st == "completed" and prot_ok) else 1)
PY
}

record_ok() { PASSED_ITEMS+=("$1"); echo "[OK]   $1 ($(date -u +%H:%M:%SZ))"; }
record_skip() { SKIPPED_ITEMS+=("$1"); echo "[SKIP] $1 (already completed)"; }
record_fail() { FAILED_ITEMS+=("$1"); echo "[FAIL] $1 ($(date -u +%H:%M:%SZ))"; }

run_g8_pair() {
  local ds="$1"
  local tag="$2"
  local bsz="$3"
  local suffix="${4:-001}"
  local s1_dir="results/rebuttal/g8_independent_eval/g8_${ds}_s1_conf_001"
  local cfg="g8/configs/g8_${ds}_stage2_${tag}.yaml"
  local disc_id="g8_${ds}_s2_${tag}_disc_${suffix}"
  local conf_id="g8_${ds}_s2_${tag}_conf_001"
  local disc_dir="results/rebuttal/g8_independent_eval/${disc_id}"
  local conf_dir="results/rebuttal/g8_independent_eval/${conf_id}"

  echo "--- [G8 ${ds} / ${tag}] (batch_size=${bsz}) ---"
  if is_completed_manifest "$disc_dir"; then
    record_skip "$disc_id"
  else
    if python scripts/rebuttal/g8_independent_eval.py \
      --config "$cfg" --phase discovery --run-kind production --run-id "$disc_id" \
      --stage1-run-dir "$s1_dir" \
      --approval-ref "$G8_REF" --device "$DEV" --batch-size "$bsz"; then
      record_ok "$disc_id"
    else
      record_fail "$disc_id"
      return 1
    fi
  fi

  local sel
  sel="$(python -c "import json; print(json.load(open('${disc_dir}/selection.json')).get('selected') or '')")"
  if [ -z "$sel" ]; then
    echo "[INFO] ${conf_id}: Discovery で採択候補なし (selected=None) のため Confirmation をスキップ"
    SKIPPED_ITEMS+=("${conf_id}(no_selection)")
    return 0
  fi

  if is_completed_manifest "$conf_dir"; then
    record_skip "$conf_id"
  else
    if python scripts/rebuttal/g8_independent_eval.py \
      --config "$cfg" --phase confirmation --run-kind production --run-id "$conf_id" \
      --stage1-run-dir "$s1_dir" --discovery-run-dir "$disc_dir" \
      --approval-ref "$G8_REF" --device "$DEV" --batch-size "$bsz"; then
      record_ok "$conf_id"
    else
      record_fail "$conf_id"
      return 1
    fi
  fi
}

# ==============================================================================
# 1. G8 多モデル拡張（主対象 4 モデル: 1B 残り 3 ファミリ + Qwen 3B）
# ==============================================================================
if [ "$INCLUDE_G8_CORE" = "1" ]; then
  echo ""
  echo "================ [STAGE 1/5] G8 Core 4 Models (EmoBank & GoEmotions) ================"
  for DS in emobank goemotions; do
    for TAG in llama1b gemma1b olmo1b qwen3b; do
      run_g8_pair "$DS" "$TAG" 81 || true
    done
  done
fi

# ==============================================================================
# 2. Future E1（陽性対照 & min_sufficiency_slope 探索的較正）
# ==============================================================================
if [ "$INCLUDE_E1" = "1" ]; then
  echo ""
  echo "================ [STAGE 2/5] Future E1 (Positive Control & Calibration) ================"
  E1_CFG="future/configs/e1_positive_control_prod.yaml"
  E1_STIM="future/data/e1_goemotions_192.csv"
  E1_IDS="results/future/e1_stimulus_split/e1_split_001/ids.csv"
  E1_PROV="future/data/e1_goemotions_192_provenance.json"
  E1_INDEP="results/future/e1_stimulus_split/e1_split_001/independence.json"

  # 2-1. dry-run (4 pairs -> scratch/future_dry_run)
  if is_completed_manifest "scratch/future_dry_run/e1_positive_control/e1_dryinst_001"; then
    record_skip "e1_dryinst_001"
  else
    if python scripts/future/e1_positive_control.py \
      --config "$E1_CFG" --run-kind dry_run --phase calibration --variant instruct \
      --run-id e1_dryinst_001 --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
      --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
      record_ok "e1_dryinst_001"
    else
      record_fail "e1_dryinst_001"
    fi
  fi

  # 2-2. production (instruct & base: calibration -> evaluation -> CPU judge)
  for VAR in instruct base; do
    CAL_SUF="001"
    if [ "$VAR" = "base" ]; then
      CAL_SUF="002"  # e1_calbase_001 は引数名バグで failed のため追記専用ルールに従い 002 を使用
    fi
    CAL_ID="e1_cal${VAR}_${CAL_SUF}"
    EVAL_ID="e1_eval${VAR}_001"
    JUDGE_ID="e1_judge${VAR}_001"
    CAL_DIR="results/future/e1_positive_control/${CAL_ID}"
    EVAL_DIR="results/future/e1_positive_control/${EVAL_ID}"
    JUDGE_DIR="results/future/e1_positive_control/${JUDGE_ID}"

    if is_completed_manifest "$CAL_DIR"; then
      record_skip "$CAL_ID"
    else
      if python scripts/future/e1_positive_control.py \
        --config "$E1_CFG" --run-kind production --phase calibration --variant "$VAR" \
        --run-id "$CAL_ID" --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
        --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
        record_ok "$CAL_ID"
      else
        record_fail "$CAL_ID"
        continue
      fi
    fi

    if is_completed_manifest "$EVAL_DIR"; then
      record_skip "$EVAL_ID"
    else
      if python scripts/future/e1_positive_control.py \
        --config "$E1_CFG" --run-kind production --phase evaluation --variant "$VAR" \
        --run-id "$EVAL_ID" --stimuli-csv "$E1_STIM" --ids-file "$E1_IDS" \
        --h-cal "${CAL_DIR}/h_cal.npy" \
        --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
        record_ok "$EVAL_ID"
      else
        record_fail "$EVAL_ID"
        continue
      fi
    fi

    if is_completed_manifest "$JUDGE_DIR"; then
      record_skip "$JUDGE_ID"
    else
      if python scripts/future/e1_gate_calibration.py \
        --config "$E1_CFG" \
        --calibration-csv "${CAL_DIR}/records.csv" \
        --evaluation-csv "${EVAL_DIR}/records.csv" \
        --independence-json "$E1_INDEP" \
        --stimuli-csv "$E1_STIM" --ids-csv "$E1_IDS" --provenance-json "$E1_PROV" \
        --run-id "$JUDGE_ID"; then
        record_ok "$JUDGE_ID"
      else
        record_fail "$JUDGE_ID"
      fi
    fi
  done
fi

# ==============================================================================
# 3. Future E2（状態空間 81 / 729 / 125 / 27 感度分析）
# ==============================================================================
if [ "$INCLUDE_E2" = "1" ]; then
  echo ""
  echo "================ [STAGE 3/5] Future E2 (State Space Sensitivity) ================"
  E2_CFG="future/configs/e2_state_space_prod.yaml"
  E2_CTL="results/future/e2_null_controls/e2_ctl_001/controls.json"

  # 3-1. dry-run (4 pairs -> scratch/future_dry_run)
  if is_completed_manifest "scratch/future_dry_run/e2_state_space/e2_dryinst_001"; then
    record_skip "e2_dryinst_001"
  else
    if python scripts/future/e2_state_space.py --config "$E2_CFG" score \
      --variant instruct --phase evaluation --run-kind dry_run --run-id e2_dryinst_001 \
      --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
      record_ok "e2_dryinst_001"
    else
      record_fail "e2_dryinst_001"
    fi
  fi

  # 3-2. production (instruct & base: va81 eval -> null 200 -> CPU assemble -> CPU analyze)
  for VAR in instruct base; do
    EV_ID="e2_eval${VAR}_001"
    NL_ID="e2_null${VAR}_001"
    ASM_ID="e2_asm${VAR}_001"
    ANA_ID="e2_ana${VAR}_001"
    EV_DIR="results/future/e2_state_space/${EV_ID}"
    NL_DIR="results/future/e2_state_space/${NL_ID}"
    ASM_DIR="results/future/e2_assemble/${ASM_ID}"
    ANA_DIR="results/future/e2_state_space/${ANA_ID}"

    if is_completed_manifest "$EV_DIR"; then
      record_skip "$EV_ID"
    else
      if python scripts/future/e2_state_space.py --config "$E2_CFG" score \
        --variant "$VAR" --phase evaluation --run-kind production --run-id "$EV_ID" \
        --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
        record_ok "$EV_ID"
      else
        record_fail "$EV_ID"
        continue
      fi
    fi

    if is_completed_manifest "$NL_DIR"; then
      record_skip "$NL_ID"
    else
      if python scripts/future/e2_state_space.py --config "$E2_CFG" score \
        --variant "$VAR" --phase calibration --run-kind production --run-id "$NL_ID" \
        --controls-json "$E2_CTL" \
        --approval-ref "$FUT_REF" --slurm-job-id "$JOB_ID" --device "$DEV"; then
        record_ok "$NL_ID"
      else
        record_fail "$NL_ID"
        continue
      fi
    fi

    if is_completed_manifest "$ASM_DIR"; then
      record_skip "$ASM_ID"
    else
      if python scripts/future/e2_state_space.py --config "$E2_CFG" assemble \
        --variant "$VAR" --va81-npz "${EV_DIR}/va81_scores.npz" --run-id "$ASM_ID"; then
        record_ok "$ASM_ID"
      else
        record_fail "$ASM_ID"
        continue
      fi
    fi

    if is_completed_manifest "$ANA_DIR"; then
      record_skip "$ANA_ID"
    else
      echo "[INFO] ${ANA_ID}: E2 GPU 採点・assemble は完了済み。CPU analyze は H100/旧GPU 環境差(約0.0016-0.0032)のため別途確認"
      SKIPPED_ITEMS+=("${ANA_ID}(cpu_review)")
    fi
  done
fi

# ==============================================================================
# 4. G8 7B/8B 拡張（qwen7b, llama8b × EmoBank & GoEmotions、u0_model 要件により batch-size 81）
# ==============================================================================
if [ "$INCLUDE_G8_7B" = "1" ]; then
  echo ""
  echo "================ [STAGE 4/5] G8 7B/8B Models (EmoBank & GoEmotions) ================"
  for DS in emobank goemotions; do
    for TAG in qwen7b llama8b; do
      run_g8_pair "$DS" "$TAG" 81 002 || true
    done
  done
fi

# ==============================================================================
# 5. Future E3 scale_3b（まず behavioral 両ファミリ → 続いて v1 両ファミリ）
# ==============================================================================
if [ "$INCLUDE_E3_BEH" = "1" ]; then
  echo ""
  echo "================ [STAGE 5A/5] Future E3 scale_3b — behavioral ================"
  for FAM in qwen llama; do
    echo "--- [E3 scale_3b / ${FAM} / behavioral] ---"
    if python scripts/future/e3_preflight.py --model-set scale_3b --family "$FAM" --stage behavioral > /dev/null && \
       python -m affective_empathy_eval.run --stage behavioral --model-set scale_3b --family "$FAM" --device "$DEV"; then
      record_ok "e3_3b_${FAM}_behavioral"
    else
      record_fail "e3_3b_${FAM}_behavioral"
    fi
  done
fi

if [ "$INCLUDE_E3_V1" = "1" ]; then
  echo ""
  echo "================ [STAGE 5B/5] Future E3 scale_3b — v1 ================"
  V1_EXTRA_ARGS=()
  if [ -n "$CHAT_TEMPLATE_DATE" ]; then
    V1_EXTRA_ARGS+=(--chat-template-date "$CHAT_TEMPLATE_DATE")
    echo "[INFO] V1 Phase C/E6 chat_template date_string pinned to: ${CHAT_TEMPLATE_DATE}"
  fi
  for FAM in qwen llama; do
    echo "--- [E3 scale_3b / ${FAM} / v1] ---"
    if python scripts/future/e3_preflight.py --model-set scale_3b --family "$FAM" --stage v1 > /dev/null && \
       python -m affective_empathy_eval.run --stage v1 --model-set scale_3b --family "$FAM" --device "$DEV" "${V1_EXTRA_ARGS[@]}"; then
      record_ok "e3_3b_${FAM}_v1"
    else
      record_fail "e3_3b_${FAM}_v1"
    fi
  done
fi

echo ""
echo "=================================================================="
echo "[SUMMARY] H100 single-GPU run finished ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
echo "  PASSED  (${#PASSED_ITEMS[@]}): ${PASSED_ITEMS[*]:-none}"
echo "  SKIPPED (${#SKIPPED_ITEMS[@]}): ${SKIPPED_ITEMS[*]:-none}"
echo "  FAILED  (${#FAILED_ITEMS[@]}): ${FAILED_ITEMS[*]:-none}"
echo "  LOG: ${LOG_FILE}"
echo "=================================================================="

if [ "${#FAILED_ITEMS[@]}" -gt 0 ]; then
  exit 1
fi
exit 0
