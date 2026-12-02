#!/usr/bin/env python3
"""再実行結果（隔離領域）と既存結果（読み取りのみ）の比較。標準ライブラリのみ・CPU のみ。
比較は 4 つに分けて報告する: (A) 実験条件の一致 (B) 入力・分割・刺激 ID (C) 数値差 (D) 集計方法。
さらに (E) 乱数・実行ごとの変動（--new2 を与えた場合のみ）。
**暫定基準（検出・調査用）の範囲内でも、再現成功とは判定しない**。判定は人が、A〜E を合わせて行う。
使い方: python3 30_compare.py --runroot <RUNROOT> [--new2 <2 回目の raw ディレクトリ>]"""
import argparse, json, re, sys, os, glob
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--runroot", required=True)
ap.add_argument("--old-raw", default="/mnt/nas/home/hiromi/src/emo2/v3/results/raw")
ap.add_argument("--old-log", default="/mnt/nas/home/hiromi/src/emo2/results/logs/production_v3_20260921_124547.log")
ap.add_argument("--derived-ids", default="/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/rq3_id_derivation/derived_rq3_ids_6ce8318.json")
ap.add_argument("--new2", default=None, help="（2 回目の再実行は許可されていない。許可が出た場合のみ使う）2 回目の raw ディレクトリ")
ap.add_argument("--out", default=None)
a = ap.parse_args()
root = Path(a.runroot); new_raw = root / "raw"; old_raw = Path(a.old_raw)
FN = "v3_rq3_path_mediation_qwen.json"; MF = "manifest_rq3_qwen.json"
L = []; P = L.append; flags = []
def load(p): return json.load(open(p, encoding="utf-8"))
if not (new_raw / FN).exists(): sys.exit(f"再実行の結果がありません: {new_raw/FN}")
old = load(old_raw / FN)["results"]["discovery"]; new = load(new_raw / FN)["results"]["discovery"]
P("# V3 RQ3 再実行と既存結果の比較（読み取りのみ）\n")
P(f"- 再実行: `{new_raw}`／既存: `{old_raw}`\n- **暫定基準は差異の検出・調査用。基準内でも『再現成功』とは判定しない。**\n")
# ---- A. 実験条件の一致
P("## A. 実験条件の一致\n\n| 項目 | 既存 | 再実行 | 一致 |\n|---|---|---|---|")
mo, mn = load(old_raw / MF), load(new_raw / MF)
def md(m): d = dict(m); d.update({k: v for k, v in (m.get("metadata") or {}).items()}); return d
do, dn = md(mo), md(mn)
keys = ["git_commit", "model_name", "model_revision", "tokenizer_revision", "dataset_hash", "config_hash", "seed", "candidate_space", "measurement_space", "actual_dtype", "template_mode", "prompt_version", "code_version", "sequence_likelihood_normalization", "temperature", "intervention_version"]
condfail = []
for k in keys:
    o, n = do.get(k), dn.get(k); ok = str(o) == str(n)
    if not ok: condfail.append(k)
    P(f"| {k} | {o} | {n} | {'○' if ok else '**×**'} |")
P("\n注: 再実行の `git_commit` は、使用コードの commit（6ce8318）を表示する shim による記録（実コードは 6ce8318 ＋ログ 1 行。`config/code_diff_vs_6ce8318.diff` を参照）。`run_id`・`timestamp` は一致しない（正常）。")
P("`config_hash` は設定の内容（データのパス・seed など）から計算され、出力先を含まないので、一致するはず。")
flags.append(("A 実験条件", "不一致あり: " + ", ".join(condfail) if condfail else "一致"))
# ---- A2. 実行環境の差異（記録）
P("\n### A2. 実行環境の差異（記録。数値差の原因の候補として扱う）\n")
metas = sorted(glob.glob(str(root / "logs" / "run_meta_*.txt")))
mtxt = Path(metas[-1]).read_text(encoding="utf-8", errors="replace") if metas else ""
dg = root / "diag" / "DIAG_RESULT.json"
dj = json.load(open(dg, encoding="utf-8")) if dg.exists() else {}
P("| 項目 | 元の実行（2026-09-21） | 今回 |\n|---|---|---|")
P(f"| GPU | **個別には未確定**（著者確認: 研究全体では主に H200、一部に iag-02・iag-03 の H100 系。manifest・ログに型番なし。元ログの OOM 警告の総メモリは H100 系の値と一致するが、型番を確定する証拠ではない） | {dj.get('torch_device', {}).get('name', '（診断結果なし）')}（compute capability {dj.get('torch_device', {}).get('capability', '?')}、UUID {dj.get('gpu_uuid', '?')}） |")
P(f"| ホスト・パーティション | 記録なし | {dj.get('hostname', '?')}／{(dj.get('env') or {}).get('SLURM_JOB_ID', '?')}（run_meta を参照） |")
P(f"| dtype | {do.get('actual_dtype')} | {dn.get('actual_dtype')} |")
m = re.search(r"torch ([\S]+) cuda ([\S]+) transformers ([\S]+) numpy ([\S]+) pandas ([\S]+)", mtxt)
P(f"| torch / CUDA / transformers / numpy / pandas | uv.lock（6ce8318）: torch 2.14.0 / transformers 5.17.0 / numpy 2.5.3 / pandas 3.0.6（実際の版は不明） | {' / '.join(m.groups()) if m else '（run_meta なし）'} |")
P("\nA の実行 GPU が未確定のため、A と今回の差を特定の GPU 機種の違いに帰属させることはできない。B と C もノード・GPU 表示名・ドライバが異なり、環境差と実行間変動を分離できない。数値差の原因は、環境差・乱数・コード差を分けて評価し、断定しない（区分 C・E）。")
flags.append(("A2 実行環境", f"GPU={dj.get('torch_device', {}).get('name', '?')}（A の GPU は個別未確定）"))
# ---- B. 入力・分割・刺激 ID（導出と、ログの確認を分ける）
P("\n## B. 入力・分割・刺激 ID\n")
der = load(a.derived_ids)
P("**区分 1: 導出（CPU・コード 6ce8318 から計算）**\n")
P(f"- 導出した 16 件: `{[r['id'] for r in der['selected']]}`（`{a.derived_ids}`）")
P(f"- 導出の分割: Discovery {der['n_discovery']} / Confirmation {der['n_confirmation']}、ペアは分離: {der['disjoint']}、16 件が Discovery の内側: {der['selected_pair_ids_subset_of_discovery_pairs']}\n")
P("**区分 2: 既存の実行ログの記述（2026-09-21 の本番実行）**\n")
olog = Path(a.old_log).read_text(encoding="utf-8", errors="replace") if Path(a.old_log).exists() else ""
m = re.search(r"Group split on pair_id: (\d+) pairs Discovery \((\d+) samples\), (\d+) pairs Confirmation \((\d+) samples\)", olog)
P(f"- 既存ログの分割: `{m.group(0) if m else '（見つからない）'}`（※ログには 16 件の ID は出ない）")
P(f"- 導出の分割とログの分割: {'一致' if m and (int(m.group(1)), int(m.group(3))) == (der['n_discovery_pairs'], der['n_confirmation_pairs']) else '**不一致または確認不能**'}\n")
P("**区分 3: 再実行のログ（今回の実測）**\n")
nlogs = sorted(glob.glob(str(root / "logs" / "rq3_*.log")))
nlog = Path(nlogs[-1]).read_text(encoding="utf-8", errors="replace") if nlogs else ""
m2 = re.search(r"\[VERIFY\] selected_disc_idx=(\[[^\]]*\]) ids=(\[[^\]]*\])", nlog)
ids_new = eval(m2.group(2)) if m2 else None
P(f"- 再実行ログの 16 件: `{ids_new}`")
idok = ids_new == [r["id"] for r in der["selected"]] if ids_new else None
P(f"- **導出と再実行ログの ID**: {'完全一致' if idok else ('**不一致**' if idok is False else '**確認不能（[VERIFY] 行がない）**')}")
m3 = re.search(r"Group split on pair_id: .*", nlog); P(f"- 再実行ログの分割: `{m3.group(0) if m3 else '（見つからない）'}`")
flags.append(("B 分割・ID", "導出と再実行ログが一致" if idok else "不一致または確認不能"))
# ---- C. 数値差
P("\n## C. 数値差（Discovery の主要出力）\n")
def cmp_list(name, o, n, tol_abs, tol_rel=None):
    d = [abs(x - y) for x, y in zip(o, n)]; i = max(range(len(d)), key=d.__getitem__)
    scale = max(abs(x) for x in o) or 1.0
    P(f"- `{name}`（{len(o)} 層）: 最大絶対差 {d[i]:.3e}（層 {i}、既存 {o[i]:.6g}、再実行 {n[i]:.6g}）、最大値に対する相対 {d[i]/scale:.3%}")
    return d[i], d[i] / scale
res = {}
for k in ("c_joint_profile", "d_stim_v_profile", "d_stim_a_profile", "d_stim_joint_profile"):
    res[k] = cmp_list(k, old[k], new[k], None)
for k in ("stimulus_peak_layer", "mediator_layer"):
    P(f"- `{k}`: 既存 {old[k]} / 再実行 {new[k]} → {'一致' if old[k] == new[k] else '**不一致**'}")
P("\n暫定基準（検出用）: 離散値（層）は完全一致。`c_joint_profile` は最大値の ±10%、プロファイル全体は最大値に対する相対差 5% を『要調査の目安』とする。")
th = {"c_joint_profile": 0.10, "d_stim_v_profile": 0.05, "d_stim_a_profile": 0.05, "d_stim_joint_profile": 0.05}
over = [k for k, v in res.items() if v[1] > th[k]]
disc = [k for k in ("stimulus_peak_layer", "mediator_layer") if old[k] != new[k]]
flags.append(("C 数値差", ("目安を超過: " + ", ".join(over) if over else "目安の範囲内（これだけでは再現成功の根拠にしない）") + ("／離散値の不一致: " + ", ".join(disc) if disc else "")))
# ---- D. 集計方法
P("\n## D. 集計方法（0.0055 の定義）\n")
agg = lambda prof: max(prof, key=abs)
ao, an = agg(old["c_joint_profile"]), agg(new["c_joint_profile"])
lo, ln = old["c_joint_profile"].index(ao), new["c_joint_profile"].index(an)
P(f"- 集計 = `max |c_joint_profile|`（16 件・α=1.0・prompt_end・全層の (C_V+C_A)/2 の最大）。既存ファイルからこの集計を今回再計算: {ao:.7g}（層 {lo}）。論文・回答の『0.0055』= {round(ao, 4)}（小数 4 桁）")
P(f"- 再実行: {an:.7g}（層 {ln}）。小数 4 桁で {round(an, 4)} → 0.0055 と {'一致' if round(an, 4) == 0.0055 else '**不一致**'}／ピーク層 {'一致' if lo == ln else '**不一致**'}")
P("- 集計方法の差（平均か最大か、絶対値の扱い、丸め）は、数値差の原因として切り分ける。上の値は同一の集計を新旧両方に適用した結果。")
flags.append(("D 集計方法", f"同一集計で 既存 {ao:.5f}（層{lo}）/ 再実行 {an:.5f}（層{ln}）"))
# ---- E. 乱数・実行間変動
if a.new2:
    n2 = load(Path(a.new2) / FN)["results"]["discovery"]
    P("\n## E. 乱数・実行ごとの変動（再実行 1 と 2 の差）\n")
    P("同じ条件で 2 回実行した差は、既存結果との差を解釈する基準になる（既存との差が、実行間変動より大きいかを見る）。\n")
    r2 = {}
    for k in ("c_joint_profile", "d_stim_joint_profile"):
        r2[k] = cmp_list(k + "（再実行 1 vs 2）", new[k], n2[k], None)
    for k in ("c_joint_profile", "d_stim_joint_profile"):
        P(f"- `{k}`: 既存と再実行 1 の差（相対 {res[k][1]:.3%}）／再実行 1 と 2 の差（相対 {r2[k][1]:.3%}）")
    flags.append(("E 実行間変動", f"c_joint 相対差 {r2['c_joint_profile'][1]:.3%}"))
else:
    P("\n## E. 乱数・実行ごとの変動\n\n（**2 回目の再実行は許可されていないため、評価しない**。実行間変動の大きさは不明のまま。区分 C の数値差は、乱数・環境差・コード差を分離できないものとして扱う。）")
    flags.append(("E 実行間変動", "評価しない（2 回目は未許可。変動の大きさは不明）"))
P("\n## 総括（A〜E を分けて示す。判定は人が行う）\n\n| 区分 | 結果 |\n|---|---|")
for k, v in flags: P(f"| {k} | {v} |")
out = Path(a.out) if a.out else root / "compare" / "compare_report.md"
out.parent.mkdir(parents=True, exist_ok=True); out.write_text("\n".join(L), encoding="utf-8"); print("\n".join(L)); print(f"\n[保存] {out}")
