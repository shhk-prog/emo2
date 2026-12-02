#!/usr/bin/env bash
# CPU のみ・重みを読まない dry-run。出力が隔離領域（raw/dry_run, derived/dry_run）に出ることだけを確認する。
set -euo pipefail
source "$(dirname "$0")/common.sh"
cd "$RUNROOT/code"
export PATH="$RUNROOT/bin:$PATH" PYTHONPATH="$RUNROOT/code/src" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES=""
"$PY" -c "import affective_empathy_eval,sys; print('import 元:', affective_empathy_eval.__file__)" | tee "$RUNROOT/logs/import_check.txt"
grep -q "$RUNROOT/code/src" "$RUNROOT/logs/import_check.txt" || { echo "[中止] 展開したコードを import していません" >&2; exit 1; }
"$PY" -u v3/primary/run_rq3_path_mediation.py --config "$RUNROOT/config/v3_experiments_jp.yaml" --models-config configs/models.yaml --dry-run --device cpu 2>&1 | tee "$RUNROOT/logs/dryrun_$(date +%Y%m%dT%H%M%S).log" | tail -15
echo "--- dry-run の出力先（隔離領域のみのはず）"; find "$RUNROOT/raw" "$RUNROOT/derived" -type f -newer "$RUNROOT/baseline/protected_before.txt" | head
bash "$HERE_SCRIPTS/snapshot_protected.sh" "$RUNROOT/baseline/protected_after_dryrun.txt" >/dev/null
diff -q "$RUNROOT/baseline/protected_before.txt" "$RUNROOT/baseline/protected_after_dryrun.txt" && echo "既存成果物は変化なし"
