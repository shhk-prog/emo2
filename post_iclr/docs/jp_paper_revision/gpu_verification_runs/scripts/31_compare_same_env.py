#!/usr/bin/env python3
"""同一環境での V3 RQ3 再実行（新しい RUNROOT）を、既存の A・B・C と比較する。標準ライブラリのみ・CPU のみ・読み取りのみ。

比較する項目: ①環境の同一性（ノード・GPU UUID・ドライバ・ライブラリ・CPU・カーネル）②実験条件（manifest、16 件の刺激、コード）
③最大効果・最大層・28 層の c_joint・刺激変位（d_stim と自然な総変位）・Confirmation の媒介減衰比・信頼区間
④実行間変動の記述（新しい実行 vs C を主、A・B は参考）。
**C を正式な追加検証として事後に採用した事実は変えない**。新しい結果も含めて再現性を評価する。判定は人が行う。

使い方: python3 31_compare_same_env.py --runroot <新しい RUNROOT> [--c-root <C の RUNROOT>] [--b-root <B の RUNROOT>]"""
import argparse, glob, json, math, re, statistics as st, sys
from pathlib import Path

REPO = Path("/mnt/nas/home/hiromi/src/emo2")
RUNS = REPO / "docs/jp_paper_revision/gpu_verification_runs"
ap = argparse.ArgumentParser()
ap.add_argument("--runroot", required=True)
ap.add_argument("--c-root", default=str(RUNS / "rq3_6ce8318_iag03_run2"))
ap.add_argument("--b-root", default=str(RUNS / "rq3_6ce8318_20261115"))
ap.add_argument("--a-raw", default=str(REPO / "v3/results/raw"))
ap.add_argument("--out", default=None)
a = ap.parse_args()
FN, MF = "v3_rq3_path_mediation_qwen.json", "manifest_rq3_qwen.json"
new_root, c_root, b_root, a_raw = Path(a.runroot), Path(a.c_root), Path(a.b_root), Path(a.a_raw)
L = []; P = L.append; verdict = []

def load(p): return json.load(open(p, encoding="utf-8"))
def disc(root_raw): return load(Path(root_raw) / FN)["results"]["discovery"]
def conf(root_raw): return load(Path(root_raw) / FN)["results"]["confirmation"]
def flat(d, p=""):
    o = {}
    if isinstance(d, dict):
        for k, v in d.items(): o.update(flat(v, p + "/" + k))
    elif isinstance(d, (int, float)) and not isinstance(d, bool): o[p] = d
    return o
def corr(x, y):
    mx, my = st.mean(x), st.mean(y); sx = math.sqrt(sum((i - mx) ** 2 for i in x)); sy = math.sqrt(sum((j - my) ** 2 for j in y))
    return sum((i - mx) * (j - my) for i, j in zip(x, y)) / (sx * sy) if sx and sy else float("nan")
def meta(root):
    fs = sorted(glob.glob(str(Path(root) / "logs" / "run_meta_*.txt")))
    t = Path(fs[-1]).read_text(encoding="utf-8", errors="replace") if fs else ""
    g = lambda pat: (re.search(pat, t) or [None, "?"])[1] if re.search(pat, t) else "?"
    m = re.search(r"\n([^\n,]+), (\S+), (\S+), (\d+ MiB), (\S+), (GPU-\S+)", t)
    return dict(host=g(r"host=(\S+)"), job=g(r"job=(\S+)"),
                gpu=m.group(1) if m else "?", driver=m.group(2) if m else "?", cap=m.group(3) if m else "?", mem=m.group(4) if m else "?",
                bus=m.group(5) if m else "?", uuid=m.group(6) if m else "?",
                libs=g(r"(torch \S+ cuda \S+ transformers \S+ numpy \S+ pandas \S+)"), cpu=g(r"Model name:\s*(.+)"), kernel=g(r"\n(\d+\.\d+\.\d+[-\w.]*)\n"))
def ids(root):
    fs = sorted(glob.glob(str(Path(root) / "logs" / "rq3_*.log")))
    t = Path(fs[-1]).read_text(encoding="utf-8", errors="replace") if fs else ""
    m = re.search(r"\[VERIFY\] selected_disc_idx=(\[[^\]]*\]) ids=(\[[^\]]*\])", t)
    return eval(m.group(2)) if m else None

if not (new_root / "raw" / FN).exists(): sys.exit(f"新しい実行の結果がありません: {new_root/'raw'/FN}")
N, C = disc(new_root / "raw"), disc(c_root / "raw"); B = disc(b_root / "raw"); A = disc(a_raw)
cN, cC, cB, cA = conf(new_root / "raw"), conf(c_root / "raw"), conf(b_root / "raw"), conf(a_raw)

P("# V3 RQ3 同一環境での再実行と、既存の A・B・C との比較（読み取りのみ）\n")
P(f"- 新しい実行: `{new_root}`／C（正式な追加検証）: `{c_root}`／B（保持）: `{b_root}`／A（元の実験）: `{a_raw}`")
P("- **C を事後に正式採用した事実は変更しない。新しい結果も含めて再現性を評価する。判定は人が行う。**\n")

# ---- 1. 環境の同一性
mN, mC, mB = meta(new_root), meta(c_root), meta(b_root)
P("## 1. 環境の同一性（新しい実行 vs C）\n\n| 項目 | C | 新しい実行 | 一致 | （参考）B |\n|---|---|---|---|---|")
same_keys = ["host", "gpu", "uuid", "bus", "driver", "cap", "mem", "libs", "cpu", "kernel"]
bad = []
for k in same_keys:
    ok = mN[k] == mC[k] and mN[k] != "?"
    if not ok: bad.append(k)
    P(f"| {k} | {mC[k]} | {mN[k]} | {'○' if ok else '**×**'} | {mB[k]} |")
P(f"| SLURM ジョブ | {mC['job']} | {mN['job']} | （同一ジョブの内か別ジョブか） | {mB['job']} |")
envsame = not bad
P(f"\n**同一環境の条件（ノード・GPU UUID・PCI バス ID・ドライバ・ライブラリ・CPU・カーネルがすべて一致）: {'満たす' if envsame else '満たさない: ' + ', '.join(bad)}**")
if not envsame: P("→ 満たさない場合、この実行を『同一環境での再実行』として扱わない。状況を報告する。")
verdict.append(("環境の同一性", "満たす" if envsame else "満たさない（" + ", ".join(bad) + "）"))

# ---- 2. 実験条件・刺激・コード
P("\n## 2. 実験条件・刺激 16 件・コード\n")
mfn, mfc = load(new_root / "raw" / MF), load(c_root / "raw" / MF)
def md(m): d = dict(m); d.update(m.get("metadata") or {}); return d
dn, dc = md(mfn), md(mfc)
keys = ["git_commit", "model_name", "model_revision", "tokenizer_revision", "dataset_hash", "config_hash", "seed", "candidate_space", "actual_dtype", "template_mode", "prompt_version", "code_version", "sequence_likelihood_normalization", "temperature"]
cf = [k for k in keys if str(dn.get(k)) != str(dc.get(k))]
P(f"- manifest の 14 項目（commit・モデル revision・データ hash・config hash・seed・dtype ほか）: {'すべて一致' if not cf else '**不一致: ' + ', '.join(cf) + '**'}（`run_id`・`timestamp` は一致しない）")
iN, iC = ids(new_root), ids(c_root)
P(f"- 16 件の刺激 ID（新しい実行のログ vs C のログ）: {'完全一致' if iN and iN == iC else '**不一致または確認不能**'}")
dj = REPO / "docs/jp_paper_revision/rq3_id_derivation/derived_rq3_ids_6ce8318.json"
if dj.exists() and iN:
    der = [r["id"] for r in load(dj)["selected"]]; P(f"- 16 件の刺激 ID（新しい実行のログ vs CPU 導出）: {'完全一致' if iN == der else '**不一致**'}")
import hashlib, os
def tree_hash(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("._"): h.update(str(p.relative_to(root)).encode()); h.update(p.read_bytes())
    return h.hexdigest()[:16]
try:
    tn, tc = tree_hash(new_root / "code"), tree_hash(c_root / "code")
    P(f"- 展開したコード（`code/`）のハッシュ: C `{tc}`／新しい実行 `{tn}` → {'一致' if tn == tc else '**不一致**'}")
except Exception as e:
    P(f"- コードのハッシュ: 確認不能（{e}）")
verdict.append(("実験条件・16 件・コード", "一致" if not cf and iN and iN == iC else "不一致または確認不能"))

# ---- 3. 結果の比較
def cmpl(x, y):
    d = [b - a_ for a_, b in zip(x, y)]; i = max(range(len(d)), key=lambda j: abs(d[j]))
    return dict(exact=sum(1 for v in d if v == 0), maxabs=abs(d[i]), at=i, corr=corr(x, y), mean=st.mean(d))
def top(c):
    t = sorted(range(len(c)), key=lambda i: -abs(c[i])); return t[0], c[t[0]], t[1], c[t[1]]
P("\n## 3. 結果の比較\n\n### 3.1 最大効果と最大層\n\n| | A 元の実験 | B 保持 | C 正式採用 | **新しい実行** |\n|---|---|---|---|---|")
for nm, D in (("最大効果 max abs の c_joint", None),):
    P("| 最大効果 | " + " | ".join(f"{top(X['c_joint_profile'])[1]:.9f}" for X in (A, B, C, N)) + " |")
    P("| 最大効果の層 | " + " | ".join(f"L{top(X['c_joint_profile'])[0]}" for X in (A, B, C, N)) + " |")
    P("| 1 位と 2 位の差（%） | " + " | ".join(f"{100*(abs(top(X['c_joint_profile'])[1])-abs(top(X['c_joint_profile'])[3]))/abs(top(X['c_joint_profile'])[1]):.2f}" for X in (A, B, C, N)) + " |")
    P("| mediator_layer | " + " | ".join(str(X["mediator_layer"]) for X in (A, B, C, N)) + " |")
    P("| stimulus_peak_layer | " + " | ".join(str(X["stimulus_peak_layer"]) for X in (A, B, C, N)) + " |")
P("\n### 3.2 28 層のプロファイル（新しい実行 vs 各実行）\n\n| プロファイル | 比較 | ビット一致の層数 | 最大絶対差（層） | 相関 | 平均差 |\n|---|---|---|---|---|---|")
for key, nm in (("c_joint_profile", "c_joint（因果効果）"), ("d_stim_joint_profile", "d_stim_joint（刺激変位・デコード可能性）"), ("d_stim_v_profile", "d_stim_v"), ("d_stim_a_profile", "d_stim_a")):
    for lab, X in (("vs C", C), ("vs A", A), ("vs B", B)):
        r = cmpl(X[key], N[key]); P(f"| {nm} | {lab} | {r['exact']}/{len(N[key])} | {r['maxabs']:.3e}（L{r['at']}） | {r['corr']:.4f} | {r['mean']:+.2e} |")
rc = cmpl(C["c_joint_profile"], N["c_joint_profile"])
verdict.append(("c_joint 28 層（新 vs C）", f"ビット一致 {rc['exact']}/28、最大絶対差 {rc['maxabs']:.2e}、相関 {rc['corr']:.4f}"))
verdict.append(("最大効果・層（新 vs C）", f"{top(N['c_joint_profile'])[1]:.9f}（L{top(N['c_joint_profile'])[0]}）vs {top(C['c_joint_profile'])[1]:.9f}（L{top(C['c_joint_profile'])[0]}）"))

P("\n### 3.3 Confirmation（刺激変位＝自然な総変位、媒介減衰、信頼区間）\n")
fN, fC, fB, fA = flat(cN), flat(cC), flat(cB), flat(cA)
rows = [("/valence/total_affective_shift/mean", "自然な総変位 V"), ("/arousal/total_affective_shift/mean", "自然な総変位 A"),
        ("/valence/mediated_attenuation/mean", "M（V）"), ("/valence/mediated_attenuation/ci_lower", "M（V）CI 下限"), ("/valence/mediated_attenuation/ci_upper", "M（V）CI 上限"),
        ("/arousal/mediated_attenuation/mean", "M（A）"), ("/arousal/mediated_attenuation/ci_lower", "M（A）CI 下限"), ("/arousal/mediated_attenuation/ci_upper", "M（A）CI 上限"),
        ("/valence/attenuation_ratio/mean", "減衰比（V）"), ("/valence/attenuation_ratio/ci_lower", "減衰比（V）CI 下限"), ("/valence/attenuation_ratio/ci_upper", "減衰比（V）CI 上限"),
        ("/arousal/attenuation_ratio/mean", "減衰比（A）"), ("/arousal/attenuation_ratio/ci_lower", "減衰比（A）CI 下限"), ("/arousal/attenuation_ratio/ci_upper", "減衰比（A）CI 上限"),
        ("/random_subspace_control/valence/net_attenuation_vs_random/mean", "M_net（V）"), ("/random_subspace_control/arousal/net_attenuation_vs_random/mean", "M_net（A）"),
        ("/n_valid_ratio_v", "有効サンプル V"), ("/n_valid_ratio_a", "有効サンプル A"), ("/mediator_layer", "mediator 層")]
P("| 指標 | A | B | C | **新しい実行** | 新 vs C |\n|---|---|---|---|---|---|")
for k, nm in rows:
    vals = [f.get(k) for f in (fA, fB, fC, fN)]
    fmt = lambda v: "?" if v is None else (f"{v:.6g}")
    dcn = "" if vals[2] is None or vals[3] is None else ("同一" if vals[2] == vals[3] else f"{vals[3]-vals[2]:+.3g}")
    P(f"| {nm} | " + " | ".join(fmt(v) for v in vals) + f" | {dcn} |")
cis = [k for k, _ in rows if "ci_lower" in k]
zero = all(fN[k] < 0 < fN[k.replace("ci_lower", "ci_upper")] for k in cis if "mediated_attenuation" in k)
P(f"\n- 新しい実行の M の 95% CI（V・A）が 0 を含む: {'はい' if zero else '**いいえ**'}")
verdict.append(("Confirmation（新 vs C）", f"減衰比 V {fN['/valence/attenuation_ratio/mean']:.4g}（C {fC['/valence/attenuation_ratio/mean']:.4g}）、A {fN['/arousal/attenuation_ratio/mean']:.4g}（C {fC['/arousal/attenuation_ratio/mean']:.4g}）"))

P("\n## 4. 実行間変動の記述（新しい実行 vs C が同一環境の場合のみ意味を持つ）\n")
if envsame and rc["exact"] == 28:
    P("- 同一環境（同一 GPU・ノード・ドライバ・ライブラリ）の 2 回の実行で、c_joint の 28 層が**ビット一致**した。この環境では実行間変動が検出されなかった（1 回の確認）。したがって、A・B と C の差には、実行環境の差（または A の未確認の実行条件）が寄与している可能性が高まるが、原因を断定しない。")
elif envsame:
    P(f"- 同一環境の 2 回の実行で、c_joint の 28 層は**ビット一致しなかった**（一致 {rc['exact']}/28、最大絶対差 {rc['maxabs']:.3e}）。**同一環境でも、実行間変動が存在する**。A・B と C の差が、環境差ではなく実行間変動の範囲内にあるかは、この差の大きさ（最大絶対差）と、A vs C の最大絶対差（0.001865）・B vs C（0.00193）との比較で評価する（1 回の差であり、変動の分布は推定できない）。")
else:
    P("- 環境の同一性が満たされていないため、この実行は『同一環境での再実行』として扱わず、実行間変動の評価には使わない。")
P("\n## 総括（判定は人が行う）\n\n| 項目 | 結果 |\n|---|---|")
for k, v in verdict: P(f"| {k} | {v} |")
out = Path(a.out) if a.out else new_root / "compare" / "compare_same_env_report.md"
out.parent.mkdir(parents=True, exist_ok=True); out.write_text("\n".join(L), encoding="utf-8"); print("\n".join(L)); print(f"\n[保存] {out}")
