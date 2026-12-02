#!/usr/bin/env bash
# CPU のみ。16 件の刺激 ID を、展開した 6ce8318 のコードで導出し直す（実行ログの確認とは別物）。
set -euo pipefail
source "$(dirname "$0")/common.sh"
git -C "$REPO" show "$COMMIT:v3/primary/run_rq3_path_mediation.py" > "$RUNROOT/config/rq3_6ce8318_original.py"
cd "$RUNROOT/code"
PYTHONPATH="$RUNROOT/code/src" CUDA_VISIBLE_DEVICES="" "$PY" "$REPO/docs/jp_paper_revision/rq3_id_derivation/derive_rq3_ids.py" "$RUNROOT/config/rq3_6ce8318_original.py" "$RUNROOT/derived_ids.json" 2>&1 | tail -3 | cut -c1-400
