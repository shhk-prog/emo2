#!/usr/bin/env bash
# CPU のみ。実行時 commit 6ce8318 のコードを git archive で隔離領域へ展開し、出力先を隔離した設定を作る。
# 既存の v3/results・results・configs・.git には一切書き込まない（読み取りのみ）。
set -euo pipefail
source "$(dirname "$0")/common.sh"
if [ -e "$RUNROOT/code" ]; then
  echo "[中止] $RUNROOT/code が既に存在します（上書きしません）。別の RUNROOT を指定してください。" >&2; exit 1
fi
mkdir -p "$RUNROOT"/{code,raw,derived,logs,diag,config,baseline,bin}
cd "$REPO"
git rev-parse --verify "$COMMIT^{commit}" >/dev/null
echo "実行時 commit: $(git rev-parse $COMMIT)"
# 1) 実行時 commit のコードを展開（.git は作らない。作業ツリーも使わない）
git archive "$COMMIT" src configs v3/primary/run_rq3_path_mediation.py v1/data/processed/aipsy_4split_all.csv | tar -x -C "$RUNROOT/code"
# 2) 入力データのハッシュ確認（manifest の dataset_hash 192b57bbb0dc27e5 と一致するはず）
got=$(sha256sum "$RUNROOT/code/v1/data/processed/aipsy_4split_all.csv" | cut -d' ' -f1)
[ "$got" = "$DATA_SHA256" ] || { echo "[中止] データのハッシュ不一致: $got" >&2; exit 1; }
echo "データ sha256 一致: $got"
# 3) 戻り値を変えないログ 1 行（選ばれた 16 件の ID）を、展開したコピーにだけ追加する
"$PY" - "$RUNROOT/code/v3/primary/run_rq3_path_mediation.py" <<'PYE'
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
key = '        selected_disc_idx = stratified_causal_subset(disc_df, n_samples=16, seed=seed, stratify_col="target_emotion")\n'
assert s.count(key) == 1
add = '        logger.info("[VERIFY] selected_disc_idx=%s ids=%s" % (list(selected_disc_idx), [str(disc_df.iloc[i]["id"]) for i in selected_disc_idx]))\n'
open(p, "w", encoding="utf-8").write(s.replace(key, key + add))
PYE
git show "$COMMIT:v3/primary/run_rq3_path_mediation.py" | diff - "$RUNROOT/code/v3/primary/run_rq3_path_mediation.py" > "$RUNROOT/config/code_diff_vs_6ce8318.diff" || true
echo "コード差分（ログ 1 行のみのはず）: $(grep -c '^>' "$RUNROOT/config/code_diff_vs_6ce8318.diff") 行追加、$(grep -c '^<' "$RUNROOT/config/code_diff_vs_6ce8318.diff") 行削除"
# 4) 出力先を隔離した設定のコピー（configs/ 本体は変更しない）
"$PY" - "$RUNROOT" <<'PYE'
import sys, re
root = sys.argv[1]
s = open(f"{root}/code/configs/v3_experiments.yaml", encoding="utf-8").read()
s2 = re.sub(r'(?m)^(\s*)raw_dir:.*$', rf'\1raw_dir: "{root}/raw"', s)
s2 = re.sub(r'(?m)^(\s*)derived_dir:.*$', rf'\1derived_dir: "{root}/derived"', s2)
assert s2 != s and s2.count(f'{root}/raw') == 1 and s2.count(f'{root}/derived') == 1
open(f"{root}/config/v3_experiments_jp.yaml", "w", encoding="utf-8").write(s2)
PYE
diff "$RUNROOT/code/configs/v3_experiments.yaml" "$RUNROOT/config/v3_experiments_jp.yaml" > "$RUNROOT/config/config_diff.diff" || true
cat "$RUNROOT/config/config_diff.diff"
# 5) 実験の最後に読む入力（RQ1 の結果、RQ2 の因果部位）を、隔離領域へ「コピー」（元は読み取りのみ）
cp -p "$REPO/v3/results/raw/v3_rq1_results.json" "$RUNROOT/raw/v3_rq1_results.json"
cp -p "$REPO/v3/results/derived/v3_rq2_causal_sites.json" "$RUNROOT/derived/v3_rq2_causal_sites.json"
sha256sum "$RUNROOT/raw/v3_rq1_results.json" "$RUNROOT/derived/v3_rq2_causal_sites.json" > "$RUNROOT/baseline/copied_inputs.sha256"
# 6) git の commit 表示を、使用コードの commit にする shim（manifest の git_commit が main の HEAD にならないようにする）
cat > "$RUNROOT/bin/git" <<SHIM
#!/usr/bin/env bash
if [ "\$1" = "rev-parse" ] && [ "\$2" = "--short" ] && [ "\$3" = "HEAD" ]; then echo $COMMIT; exit 0; fi
exec /usr/bin/git "\$@"
SHIM
chmod +x "$RUNROOT/bin/git"
# 7) 既存成果物の基準ハッシュ（実行後に比較する。読み取りのみ）
bash "$HERE_SCRIPTS/snapshot_protected.sh" "$RUNROOT/baseline/protected_before.txt"
echo "準備完了: $RUNROOT"
