#!/usr/bin/env bash
# GPU 診断。**SLURM の割り当ての中で**実行する（srun 経由）。診断が PASS 以外なら終了コード 1。
# 結果は $RUNROOT/diag/DIAG_RESULT.json に書く（実験スクリプトが、この結果を確認してから実行する）。
set -uo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$RUNROOT/diag"; ts=$(date +%Y%m%dT%H%M%S); log="$RUNROOT/diag/diag_$ts.log"
{
  echo "=== $(date -Is) host=$(hostname) SLURM_JOB_ID=${SLURM_JOB_ID:-なし} ==="
  env | grep -E '^(SLURM_(JOB_ID|JOB_GPUS|STEP_GPUS|GPUS_ON_NODE|JOB_NODELIST|JOB_PARTITION)|CUDA_VISIBLE_DEVICES|GPU_DEVICE_ORDINAL)=' | sort
  echo "--- nvidia-smi"; nvidia-smi 2>&1
  echo "--- nvidia-smi -q (ECC/温度/電力/クロック)"; nvidia-smi -q -d ECC,TEMPERATURE,POWER,PERFORMANCE,MEMORY 2>&1 | head -120
} > "$log" 2>&1
echo "ログ: $log"
out=$(CUDA_LAUNCH_BLOCKING=1 timeout 600 "$PY" "$HERE_SCRIPTS/gpu_diag.py" 2>&1); rc=$?
echo "$out" >> "$log"
json=$(echo "$out" | grep '^DIAG_JSON=' | tail -1 | sed 's/^DIAG_JSON=//')
if [ -z "$json" ]; then
  json='{"status":"FAIL","failures":["診断スクリプトが結果を出力しなかった（タイムアウトまたは異常終了）"],"warnings":[]}'
fi
echo "$json" | "$PY" -c "
import json,sys,datetime
d=json.load(sys.stdin); d['timestamp']=datetime.datetime.now().astimezone().isoformat(); d['hostname']=d.get('hostname')
json.dump(d,open('$RUNROOT/diag/DIAG_RESULT.json','w'),ensure_ascii=False,indent=1)
print('診断結果:',d['status']); [print('  [FAIL]',x) for x in d.get('failures',[])]; [print('  [WARN]',x) for x in d.get('warnings',[])]
print('  GPU UUID:',d.get('gpu_uuid'),' 割り当て:',d.get('env',{}).get('SLURM_JOB_GPUS'),' 可視:',d.get('env',{}).get('CUDA_VISIBLE_DEVICES'))
"
status=$("$PY" -c "import json;print(json.load(open('$RUNROOT/diag/DIAG_RESULT.json'))['status'])")
if [ "$status" = "PASS" ]; then echo "→ PASS。次は 20_run_rq3.sh（別コマンド）を実行できます。"; exit 0
elif [ "$status" = "PASS_WITH_WARN" ]; then echo "→ 警告あり。内容を確認し、受け入れる場合のみ 20_run_rq3.sh を ACCEPT_WARN=1 で実行してください。"; exit 0
else echo "→ FAIL。本実験は実行しないでください。ログ: $log" >&2; exit 1; fi
