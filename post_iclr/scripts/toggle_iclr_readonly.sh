#!/usr/bin/env bash
# ICLR 2027 提出版フォルダの読み取り専用ロックを切り替えるユーティリティ。
# post_iclr/ 内の ICLR 参照（behavioral/results, v1/data, v1/results, v3/results, results/derived）は
# emo2/iclr2027_submitted/ へのシンボリックリンクのため、iclr2027_submitted をロックすれば自動的に読み取り専用になります。
#
# 使い方:
#   bash scripts/toggle_iclr_readonly.sh status         # ロック状態の確認
#   bash scripts/toggle_iclr_readonly.sh lock           # emo2/iclr2027_submitted をロック
#   bash scripts/toggle_iclr_readonly.sh unlock         # emo2/iclr2027_submitted のロックを解除
#   bash scripts/toggle_iclr_readonly.sh lock-all       # 物理避難先 ../emo2_iclr2027_frozen も含めて全ロック
#   bash scripts/toggle_iclr_readonly.sh unlock-all     # 物理避難先も含めて全解除

set -euo pipefail

POST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EMO2_DIR="$(cd "${POST_DIR}/.." && pwd)"
SUBMITTED_DIR="${EMO2_DIR}/iclr2027_submitted"
FROZEN_DIR="$(cd "${EMO2_DIR}/.." && pwd)/emo2_iclr2027_frozen"

cmd="${1:-status}"

lock_path() {
  local p="$1"
  if [ -e "$p" ]; then
    chmod -R a-w "$p"
    echo "[LOCKED]   $p"
  else
    echo "[MISSING]  $p"
  fi
}

unlock_path() {
  local p="$1"
  if [ -e "$p" ]; then
    chmod -R u+w "$p"
    echo "[UNLOCKED] $p"
  else
    echo "[MISSING]  $p"
  fi
}

status_path() {
  local p="$1"
  if [ ! -e "$p" ]; then
    echo "[MISSING]  $p"
  elif [ -w "$p" ]; then
    echo "[WRITABLE] $p"
  else
    echo "[READONLY] $p"
  fi
}

case "$cmd" in
  lock)
    lock_path "$SUBMITTED_DIR"
    ;;
  unlock)
    unlock_path "$SUBMITTED_DIR"
    ;;
  lock-all)
    lock_path "$SUBMITTED_DIR"
    lock_path "$FROZEN_DIR"
    ;;
  unlock-all)
    unlock_path "$SUBMITTED_DIR"
    unlock_path "$FROZEN_DIR"
    ;;
  status)
    echo "=== 1. emo2/iclr2027_submitted/（post_iclr からの参照元） ==="
    status_path "$SUBMITTED_DIR"
    echo "=== 2. src/emo2_iclr2027_frozen/（src 直下の物理避難バックアップ） ==="
    status_path "$FROZEN_DIR"
    echo "=== 3. post_iclr/ 内の読み取り専用リンク解決先 ==="
    for rel in behavioral/results v1/data v1/results v3/results results/derived; do
      status_path "${POST_DIR}/${rel}"
    done
    ;;
  *)
    echo "Usage: $0 {status|lock|unlock|lock-all|unlock-all}" >&2
    exit 2
    ;;
esac
