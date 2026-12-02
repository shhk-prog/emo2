#!/usr/bin/env bash
# 元の実験 A（2026-09-21、V3 RQ3、15:20:53〜15:29:19 JST）の実行 GPU を調べるための、読み取り専用の検索。
# 何も書き込まず、GPU・SLURM のジョブ投入もしない。出力は標準出力のみ。
# 他の実験（V1・V2・Behavioral・G1・デモ）のログと混同しないよう、対象を 2026-09-21 のパイプラインログに限定して表示する。
set -uo pipefail
REPO=/mnt/nas/home/hiromi/src/emo2
PIPE=$REPO/results/logs/production_v3_20260921_124547.log      # RQ3 を実行したパイプライン（--force --force-after-no-go）
cd "$REPO"

echo "=== 1. パイプラインログのヘッダ（Device・Git SHA・uv.lock・Extra Args。GPU 型番・ホスト名の記載の有無）"
sed -n 1,12p "$PIPE" | cut -c1-120

echo; echo "=== 2. 各段の開始時刻（RQ3 の窓: 子プロセスが動いていた時間）"
grep -n 'Executing:' "$PIPE" | sed -E 's/--models-config.*//' | cut -c1-150

echo; echo "=== 3. manifest の時刻（UTC。JST は +9 時間）と commit・run_id"
python3 - <<'PYE'
import json, glob
for f in sorted(glob.glob('v3/results/raw/manifest_*.json')):
    m = json.load(open(f))
    print(f"{f.split('/')[-1]:34s} {m.get('timestamp_utc','')[:19]}Z commit={m.get('git_commit')} run_id={m.get('run_id')}")
PYE

echo; echo "=== 4. パイプラインログ内の CUDA OOM 警告（device・free・total）と、それを出した段（前後の Executing 行で判断）"
grep -n 'memory allocation failed with OOM' "$PIPE" | sed -E 's/while trying to allocate/alloc/' | cut -c1-210

echo; echo "=== 5. RQ3 の窓（15:20:53〜15:29:19）に入る OOM 警告の有無（全 Sept ログ）"
python3 - <<'PYE'
import re, glob
rows = []
for f in sorted(glob.glob('results/logs/production_*.log')):
    for i, l in enumerate(open(f, encoding='utf8', errors='replace', newline='\n')):
        m = re.match(r'\[W(\d{1,2})(\d\d) (\d\d:\d\d:\d\d)\.\d+ .*OOM on device (\d+).*\(free: (\d+), total: (\d+)\)', l)
        if m: rows.append((f"{int(m.group(1)):02d}-{m.group(2)}", m.group(3), f.split('/')[-1], i + 1, m.group(4), int(m.group(5)), int(m.group(6))))
print(f"OOM 警告の総数 {len(rows)} 件 / ログ {len(set(r[2] for r in rows))} 本。device と total の組:", sorted(set((r[4], r[6]) for r in rows)))
win = [r for r in rows if r[0] == '09-21' and '15:20:53' <= r[1] <= '15:29:19']
print("RQ3 の窓の OOM 警告:", len(win), "件")
near = [r for r in rows if r[0] == '09-21' and '15:15:00' <= r[1] <= '15:40:00']
for r in near: print("  近傍:", r[1], r[2], f"行{r[3]}", "free(GB)=%.2f" % (r[5] / 1e9), "total=%d" % r[6])
PYE

echo; echo "=== 6. SLURM・GPU の識別子がログに残っているか（残っていなければ『なし』）"
for pat in 'SLURM_JOB_ID' 'SLURM_STEP_GPUS' 'CUDA_VISIBLE_DEVICES' 'NVIDIA' 'H100' 'H200' 'UUID' 'GPU-'; do
  n=$(grep -c -e "$pat" "$PIPE" 2>/dev/null || true); echo "  $pat: ${n:-0} 行"
done

echo; echo "=== 7. 当時のジョブ投入スクリプトの手がかり（run_production_v3.sh の記録項目）"
grep -n -i 'hostname\|SLURM\|nvidia-smi\|CUDA_VISIBLE' scripts/run_production_v3.sh | head -5 || true
echo "  （上に行が出なければ、当時のラッパーはホスト名・SLURM 変数・nvidia-smi を記録していない）"

echo; echo "=== 8. SLURM の履歴（sacct）。DB に接続できなければここで終了（同じ確認を繰り返さない。管理者へ照会する）"
sacct -u "$USER" -S 2026-09-21T12:00:00 -E 2026-09-21T17:00:00 -X -o JobID,JobName%20,Partition,NodeList,AllocTRES%50,Start,End,State 2>&1 | head -12

echo; echo "=== 9. 現在のノード構成（参考。当時の構成ではない）"
sinfo -N -o '%N %P %G' 2>&1 | sort -u | head -14

echo; echo "=== 10. mtime は信頼しない（NAS のクロック差）: ログ内の時刻と mtime の比較"
for f in production_v3_20260921_123336.log production_v3_20260921_124547.log; do
  echo "  $f: mtime=$(stat -c '%y' results/logs/$f | cut -c1-19)  ヘッダ=$(sed -n 3p results/logs/$f)"
done
