#!/usr/bin/env bash
# 既存成果物の状態を記録する（読み取りのみ）。$1 = 出力ファイル
set -euo pipefail
source "$(dirname "$0")/common.sh"
out=$1; cd "$REPO"
{
  echo "## sha256: v3/results, configs, v1/data/processed"
  find v3/results configs v1/data/processed -type f ! -name '._*' ! -name '.DS_Store' -print0 | sort -z | xargs -0 sha256sum
  echo "## size+mtime: results (ハッシュは重いので省略)"
  find results -type f ! -name '._*' ! -name '.DS_Store' -printf '%p %s %T@\n' | sort
  echo "## size+mtime: behavioral/results v1/results v2/results"
  find behavioral/results v1/results v2/results -type f ! -name '._*' ! -name '.DS_Store' -printf '%p %s %T@\n' 2>/dev/null | sort
} > "$out"
echo "$(wc -l < "$out") 行を記録: $out"
