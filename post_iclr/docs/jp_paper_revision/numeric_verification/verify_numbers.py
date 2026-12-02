#!/usr/bin/env python3
"""U-2・U-3: 日本語原稿の「review.md にのみ由来する数値」16+1 ブロックを、リポジトリ内の保存済み結果と照合する。

読み取り専用。原稿・結果・表は変更しない。リポジトリのルートから実行する:
    python3 -I docs/jp_paper_revision/numeric_verification/verify_numbers.py

照合の水準（出力の「水準」列）:
  S = 保存済みの再集計結果（results/rebuttal/*、v3/results/raw/*、behavioral/results/derived/*）との照合
  ※ GPU での再推論や、生の出力ログからの完全な再計算は行っていない。
判定: 一致 / 一致(丸め) / 不一致 / 検証不能
"""
import csv
import glob
import json
import math
import os

ROOT = os.getcwd()
RB = "results/rebuttal"
rows = []  # (block, claim, manuscript, computed, verdict, source)


def g(pattern):
    hits = sorted(glob.glob(os.path.join(ROOT, pattern)))
    if not hits:
        raise FileNotFoundError(pattern)
    return hits[0]


def rd(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def add(block, claim, ms, comp, ok, src):
    rows.append((block, claim, ms, comp, ok, src))


def rnd_ok(value, ms, digits):
    return round(value, digits) == round(ms, digits)


# --- B1 (原稿 111 行付近): EmoBank の完全中立 (5,5,5) 割合 ---
nr = {r["model"]: r for r in rd(g("behavioral/results/derived/emobank_3way_summary/behavioral_emobank_neutral_rates.csv"))}
add("B1", "Qwen Instruct Self の (5,5,5) 割合", "41.4%", f"{float(nr['qwen_instruct']['s_exact_neutral_pct']):.1f}%",
    "一致" if rnd_ok(float(nr["qwen_instruct"]["s_exact_neutral_pct"]), 41.4, 1) else "不一致", "behavioral_emobank_neutral_rates.csv")
add("B1", "OLMo Instruct Self の (5,5,5) 割合", "76.9%", f"{float(nr['olmo_instruct']['s_exact_neutral_pct']):.1f}%",
    "一致" if rnd_ok(float(nr["olmo_instruct"]["s_exact_neutral_pct"]), 76.9, 1) else "不一致", "同上")
base = [float(nr[m]["s_exact_neutral_pct"]) for m in ("qwen_base", "llama_base", "gemma_base", "olmo_base")]
add("B1", "Base 4 モデルの Self の (5,5,5) 割合は約 0–1.5%", "0–1.5%", f"{min(base):.1f}–{max(base):.1f}%",
    "一致" if min(base) >= 0 and max(base) <= 1.5 else "不一致", "同上")
add("B1", "Llama Instruct・Gemma Instruct は 0%", "0%",
    f"{nr['llama_instruct']['s_exact_neutral_pct']}% / {nr['gemma_instruct']['s_exact_neutral_pct']}%",
    "一致" if float(nr["llama_instruct"]["s_exact_neutral_pct"]) == 0 and float(nr["gemma_instruct"]["s_exact_neutral_pct"]) == 0 else "不一致", "同上")

# --- B2・B8 (207・2074 行付近): 候補長とエントロピー ---
tl = rd(g(f"{RB}/r3_mode_flatness/*/r3_candidate_token_lengths.csv"))
lens = sorted({int(json.loads(r["unique_lengths"])[0]) for r in tl})
add("B2/B8", "候補長（729 空間 15・17、81 空間 10・12。各モデル・空間内で全候補が同長）", "10, 12, 15, 17", ", ".join(map(str, lens)),
    "一致" if lens == [10, 12, 15, 17] and all(r["all_equal_length"] == "True" for r in tl) else "不一致", "r3_candidate_token_lengths.csv")
vs = [r for r in rd(g(f"{RB}/g1_scoring/g1_post_qwen_base_004/variant_summary.csv")) if r["variant"] == "mean_softmax" and r["role"] == "primary_reproduction"]
ent = [float(r["entropy_mean"]) for r in vs]
uni = float(vs[0]["entropy_max_possible"])
add("B2/B8", "Qwen Base 729 空間の平均エントロピー（mean-softmax）", "6.590 nat", ", ".join(f"{e:.4f}" for e in ent),
    "一致(丸め)" if all(round(e, 3) == 6.590 for e in ent) else "不一致", "g1_post_qwen_base_004/variant_summary.csv")
add("B2/B8", "一様分布のエントロピー ln729", "6.592 nat", f"{uni:.4f}", "一致(丸め)" if round(uni, 3) == 6.592 else "不一致", "同上（ln729）")

# --- B3・B9 (499・3535 行付近): 統制後の偏相関 ---
r2 = rd(g(f"{RB}/r2_behavioral_coupling/*/r2_long.csv"))


def rng(analysis, axes=("V", "A")):
    v = [float(r["estimate"]) for r in r2 if r["analysis"] == analysis and r["axis"] in axes and r["estimate"] not in ("", "nan")]
    lo = [float(r["ci_low"]) for r in r2 if r["analysis"] == analysis and r["axis"] in axes and r["ci_low"] not in ("", "nan")]
    return min(v), max(v), min(lo)


for an, ms, label in (("delta_coupling", (0.56, 0.93), "Δ 相関（主解析）"),
                      ("partial_emotion", (0.543, 0.927), "感情カテゴリー統制後の偏相関"),
                      ("partial_emotion_x_domain_cells", (0.483, 0.940), "感情×ドメイン 48 セル統制後の偏相関"),
                      ("partial_dW", (-0.153, 0.432), "Writer 統制後の偏相関")):
    lo, hi, cil = rng(an)
    d = 2 if an == "delta_coupling" else 3
    ok = rnd_ok(lo, ms[0], d) and rnd_ok(hi, ms[1], d)
    add("B3/B9", f"{label}（8 モデル × V/A）", f"{ms[0]}–{ms[1]}", f"{lo:.3f}–{hi:.3f}（CI 下限の最小 {cil:.3f}）", "一致" if ok else "不一致", "r2_long.csv")
for an in ("partial_emotion", "partial_emotion_x_domain_cells"):
    add("B3/B9", f"{an} の 95%CI 下限はすべて 0 超", "> 0", f"最小 {rng(an)[2]:.3f}", "一致" if rng(an)[2] > 0 else "不一致", "r2_long.csv")

# --- B4 (506 行付近): Qwen Base の代替スコアと 4 モデルの Writer 統制 ---
cp = {(r["variant"], r["axis"]): r for r in rd(g(f"{RB}/g1_scoring/g1_post_qwen_base_004/coupling.csv"))}
for var, ms in (("primary_raw_csv", (0.809, 0.866)), ("sum_softmax", (0.880, 0.911)), ("mode", (0.441, 0.442))):
    v, a = float(cp[(var, "V")]["r_RS"]), float(cp[(var, "A")]["r_RS"])
    lo = min(float(cp[(var, "V")]["r_RS_ci_low"]), float(cp[(var, "A")]["r_RS_ci_low"]))
    add("B4", f"Qwen Base の Reader–Self Δ 相関（{var}）", f"{ms[0]}/{ms[1]}", f"{v:.3f}/{a:.3f}（CI 下限の最小 {lo:.3f}）",
        "一致" if rnd_ok(v, ms[0], 3) and rnd_ok(a, ms[1], 3) and lo > 0 else "不一致", "g1_post_qwen_base_004/coupling.csv")
runs = ("g1_post_qwen_base_004", "g1a_post_qwen_instruct_003", "g1a_post_gemma_base_002", "g1a_post_olmo_instruct_002")
pw, cross = [], []
for rn in runs:
    for r in rd(g(f"{RB}/g1_scoring/{rn}/coupling.csv")):
        if r["variant"] in ("mean_softmax", "sum_softmax"):
            pw.append(float(r["partial_RS_given_W"]))
            if float(r["partial_RS_given_W_ci_low"]) <= 0:
                cross.append((rn, r["variant"], r["axis"]))
add("B4", "4 モデルの Writer 統制後の偏相関（mean/sum、V/A/D）", "0.09–0.47", f"{min(pw):.3f}–{max(pw):.3f}",
    "一致" if rnd_ok(min(pw), 0.09, 2) and rnd_ok(max(pw), 0.47, 2) else "不一致", "4 つの g1 後処理 run の coupling.csv")
add("B4", "一部の条件で CI が 0 を含む", "あり", f"{len(cross)} 条件", "一致" if cross else "不一致", "同上")

# --- B5・B10 (539・4296 行付近): 直接 cross-decoding の R² ---
e2 = [r for r in rd(g(f"{RB}/r5_v1_alignment/*/e2_decomposition.csv")) if r["model"] == "qwen_base" and r["axis"] == "valence"]
sel = {r["selection"]: r for r in e2}
t19, rp = sel["table19_max_alignment_gain"], sel["e1_reader_peak"]
for name, r, a, b in (("Table 19 の層（L15）", t19, -52.9, -4.7), ("Reader のデコード最良の層（L22）", rp, -9.6, -2.8)):
    x, y = float(r["r2_cross_r_to_s"]), float(r["r2_cross_r_to_s_task_scaled"])
    add("B5/B10", f"Qwen Base Valence、Reader→Self の R²、{name}: 直接 → タスク別標準化後", f"{a} → {b}", f"{x:.1f} → {y:.1f}",
        "一致(丸め)" if rnd_ok(x, a, 1) and rnd_ok(y, b, 1) else "不一致", "r5 e2_decomposition.csv")

# --- B6・B11 (562・5115 行付近): E4 の cosine・Self→Self・Mahalanobis ---
dg = rd(g(f"{RB}/r5_v1_alignment/*/e4_injection_vector_diagnostics.csv"))
cm = [float(r["cos_matched_mean"]) for r in dg]
cr = [float(r["cos_random_donor_mean"]) for r in dg]
add("B11", "cosine（対応刺激、8 モデルの平均値の範囲）", "0.571–0.957", f"{min(cm):.3f}–{max(cm):.3f}", "一致" if rnd_ok(min(cm), 0.571, 3) and rnd_ok(max(cm), 0.957, 3) else "不一致", "e4_injection_vector_diagnostics.csv")
add("B11", "cosine（ランダム刺激）", "0.069–0.143", f"{min(cr):.3f}–{max(cr):.3f}", "一致" if rnd_ok(min(cr), 0.069, 3) and rnd_ok(max(cr), 0.143, 3) else "不一致", "同上")
mh = rd(g(f"{RB}/r5_v1_alignment/*/e4_injection_mahalanobis.csv"))


def ex(model, state):
    return [float(r["exceed_rate"]) for r in mh if r["model"] == model and r["state"] == state and r["alpha"] not in ("",) and float(r["alpha"]) == 1.0][0]


add("B11", "Mahalanobis 95 パーセンタイル超過率（対応、α=1）Qwen Base / Gemma Instruct", "34% / 67%",
    f"{ex('qwen_base', 's_neu_plus_alpha_matched_reader_delta') * 100:.1f}% / {ex('gemma_instruct', 's_neu_plus_alpha_matched_reader_delta') * 100:.1f}%",
    "一致(丸め)" if round(ex("qwen_base", "s_neu_plus_alpha_matched_reader_delta") * 100) == 34 and round(ex("gemma_instruct", "s_neu_plus_alpha_matched_reader_delta") * 100) == 67 else "不一致", "e4_injection_mahalanobis.csv")
rr = [float(r["exceed_rate"]) for r in mh if r["state"] == "s_neu_plus_alpha_random_donor_reader_delta" and float(r["alpha"]) == 1.0]
add("B11", "ランダム対照の超過率（α=1）", "69–92%", f"{min(rr) * 100:.1f}–{max(rr) * 100:.1f}%", "一致(丸め)" if round(min(rr) * 100) == 69 and round(max(rr) * 100) == 92 else "不一致", "同上")
t22 = rd(g(f"{RB}/r6_corrections/*/table22_e4_primary.csv"))
s2s = sorted(abs(float(r["self_to_self"])) for r in t22)
add("B6/B11", "Self→Self 陽性対照の効果は約 10^-3 にとどまる", "約 10^-3", f"|効果| 最小 {s2s[0]:.1e}、中央値 {s2s[len(s2s) // 2]:.1e}、最大 {s2s[-1]:.1e}",
    "一致(丸め)" if s2s[-1] < 5e-3 and s2s[len(s2s) // 2] < 2e-3 else "不一致", "r6 table22_e4_primary.csv（最大が 10^-3 の桁、中央値は 5×10^-4）。Qwen Base は 10^-4 以下")

# --- B7 (648・661 行付近) と B12〜B15 (9685〜9719 行付近): V3 Gate ---
r1d = os.path.dirname(g(f"{RB}/r1_v3_gate/*/summary.json"))
s1 = json.load(open(os.path.join(r1d, "summary.json"), encoding="utf-8"))
pc = s1["prespecified_criteria"]
add("B12(17件目)", "事前規定の閾値（Suff 0.10、Spec 0.05、Endog 0.05、TVD 上限 0.15）", "0.10/0.05/0.05/0.15",
    f"{pc['min_sufficiency_slope']}/{pc['min_specificity_diff']}/{pc['min_necessity_attenuation']}/{pc['max_topic_tvd']}",
    "一致" if (pc["min_sufficiency_slope"], pc["min_specificity_diff"], pc["min_necessity_attenuation"], pc["max_topic_tvd"]) == (0.1, 0.05, 0.05, 0.15) else "不一致", "r1 summary.json")
gc = {(r["axis"], r["criterion"]): r for r in rd(os.path.join(r1d, "gate_criteria_all_runs.csv")) if r["run"] == "primary"}
crit_names = {r["criterion"] for r in rd(os.path.join(r1d, "gate_criteria_all_runs.csv"))}
spec = {"sufficiency_slope": ((0.00129, 0.00043, 0.00212), (0.00017, -0.00005, 0.00039)),
        "specificity": ((-0.00147, -0.00248, -0.00044), (-0.00011, -0.00042, 0.00022))}
for crit, (v, a) in spec.items():
    for ax, ms in (("valence", v), ("arousal", a)):
        r = gc[(ax, crit)]
        comp = tuple(float(r[k]) for k in ("point", "ci_low", "ci_high"))
        add("B13", f"Gate {crit}（{ax}）点推定・CI", str(ms), "(" + ", ".join(f"{c:.5f}" for c in comp) + ")",
            "一致(丸め)" if all(round(c, 5) == m for c, m in zip(comp, ms)) else "不一致", "gate_criteria_all_runs.csv（primary）")
ar_name = [c for c in crit_names if "attenuation" in c or "endog" in c][0]
tv_name = [c for c in crit_names if "tvd" in c or "topic" in c][0]
for crit, a_ms, v_ms, d in ((ar_name, (0.0082, 0.0013, 0.0162), (-0.0075, -0.0366, 0.0216), 4), (tv_name, (0.0039, 0.0033, 0.0045), (0.0036, 0.0031, 0.0043), 4)):
    for ax, ms in (("valence", v_ms), ("arousal", a_ms)):
        r = gc[(ax, crit)]
        comp = tuple(float(r[k]) for k in ("point", "ci_low", "ci_high"))
        add("B13", f"Gate {crit}（{ax}）点推定・CI", str(ms), "(" + ", ".join(f"{c:.4f}" for c in comp) + ")",
            "一致(丸め)" if all(round(c, d) == m for c, m in zip(comp, ms)) else "不一致", "同上")
nat = s1["natural_self_shift_confirmation"]
add("B14", "自然なClinical–Neutral変位 V/A", "0.072/0.085", f"{nat['valence']:.4f}/{nat['arousal']:.4f}", "一致(丸め)" if round(nat["valence"], 3) == 0.072 and round(nat["arousal"], 3) == 0.085 else "不一致", "r1 summary.json")
add("B14", "閾値設定 96 種類で GO となる設定", "0 件", f"{s1['sensitivity']['n_settings']} 設定中 GO {s1['sensitivity']['n_settings_GO']}", "一致" if s1["sensitivity"]["n_settings"] == 96 and s1["sensitivity"]["n_settings_GO"] == 0 else "不一致", "r1 summary.json")
gd = rd(g(f"{RB}/g1_scoring/g1b_post_qwen_001/gate_decisions.csv"))
add("B14", "12 種類の代替スコア方式の Gate 判定", "全て NO_GO（V・A）", f"{len(gd)} 方式、NO_GO/NO_GO {sum(1 for r in gd if r['decision_valence'] == 'NO_GO' and r['decision_arousal'] == 'NO_GO')} 方式",
    "一致" if len(gd) == 12 and all(r["decision_valence"] == "NO_GO" and r["decision_arousal"] == "NO_GO" for r in gd) else "不一致", "g1b_post_qwen_001/gate_decisions.csv")
rel = s1["relative_to_natural_shift"]
add("B15", "Gate Sufficiency 点推定 / 自然変位 V・A", "1.8% / 0.2%", f"{rel['valence']['sufficiency_point_over_natural_shift'] * 100:.2f}% / {rel['arousal']['sufficiency_point_over_natural_shift'] * 100:.2f}%",
    "一致(丸め)" if round(rel["valence"]["sufficiency_point_over_natural_shift"] * 100, 1) == 1.8 and round(rel["arousal"]["sufficiency_point_over_natural_shift"] * 100, 1) == 0.2 else "不一致", "r1 summary.json")
e3 = [r for r in rd(g(f"{RB}/r4_v1_natural_shift/*/e3_relative_to_natural.csv")) if r["split"] == "all"]
mp = [float(r["median_pairwise_ratio"]) for r in e3]
add("B15", "V1 の相対効果の範囲: review.md の回答・rebuttal_draft の値（原稿は 2026-11-14 22:30 に 0.328 へ訂正済み）", "0.039–0.329", f"{min(mp):.4f}–{max(mp):.4f}（3 桁の丸めで 0.039–0.328）",
    "不一致" if round(max(mp), 3) != 0.329 else "一致", "r4 e3_relative_to_natural.csv（split=all, 16 行）。最大値 0.32822 は 0.328 に丸まる。0.329 は再現できない。査読回答側の訂正要否は最終提出前に確認")
add("B15", "V1 の相対効果の範囲: 訂正後の原稿の値", "0.039–0.328", f"{min(mp):.4f}–{max(mp):.4f}",
    "一致(丸め)" if rnd_ok(min(mp), 0.039, 3) and rnd_ok(max(mp), 0.328, 3) else "不一致", "同上")
sh = [float(r["estimate"]) for r in r2 if r["analysis"] == "shuffle_null_mean" and r["axis"] in ("V", "A") and r["estimate"] not in ("", "nan")]
ms_ = [float(r["estimate"]) for r in r2 if r["analysis"] == "matched_minus_shuffle_null_mean" and r["axis"] in ("V", "A") and r["estimate"] not in ("", "nan")]
add("B3/B9", "入れ替え後の相関 0.60–0.94、対応ありより低くなったのは 16 条件中 4 条件（最大差 0.03）", "0.60–0.94、4/16、0.03",
    f"{min(sh):.3f}–{max(sh):.3f}、{sum(1 for x in ms_ if x > 0)}/{len(ms_)}、最大 {max(ms_):.3f}", "一致(丸め)" if round(min(sh), 2) == 0.60 and round(max(sh), 2) == 0.94 and sum(1 for x in ms_ if x > 0) == 4 and round(max(ms_), 2) == 0.03 else "不一致", "r2_long.csv（shuffle_null_mean、matched_minus_shuffle_null_mean）")
s2 = sorted(abs(float(r["self_to_self"])) for r in t22)
add("B6/B11", "Self→Self の |効果| の中央値 5.4×10^-4、範囲 6×10^-5〜2.7×10^-3、16 条件", "5.4e-4、6e-5〜2.7e-3",
    f"{s2[len(s2) // 2 - 1] / 2 + s2[len(s2) // 2] / 2:.1e}、{s2[0]:.1e}〜{s2[-1]:.1e}、{len(s2)} 条件",
    "一致(丸め)" if len(s2) == 16 and round((s2[7] + s2[8]) / 2 * 1e4, 1) == 5.4 and round(s2[0] * 1e5) == 6 and round(s2[-1] * 1e3, 1) == 2.7 else "不一致", "r6 table22_e4_primary.csv")

# --- B7 (648・661 行付近): L14・相対深さ・0.0055・0.74–0.78・n=15 ---
add("B7", "Gate の介入層 L14・相対深さ 0.519", "L14, 0.519", f"L{s1['decision_checks']['primary']['target_layer']}, {14 / 27:.3f}", "一致(丸め)" if s1["decision_checks"]["primary"]["target_layer"] == 14 and round(14 / 27, 3) == 0.519 else "不一致", "r1 summary.json、27 = 層数 28 − 1")
pm = json.load(open(g("v3/results/raw/v3_path_mediation_qwen.json"), encoding="utf-8"))["discovery"]["c_joint_profile"]
add("B7", "RQ3 Discovery の全層注入の最大効果", "0.0055", f"{max(pm):.5f}（層 {pm.index(max(pm))}）", "一致(丸め)" if round(max(pm), 4) == 0.0055 else "不一致",
    "v3_path_mediation_qwen.json の discovery.c_joint_profile の最大。条件（prompt_end・decoding 方向・Discovery 96 ペア）の記述は rebuttal_draft に依存し、このファイルの値からは確認していない")
dm = json.load(open(g("v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json"), encoding="utf-8"))
ed = dm["dissociation_summary"]["empirical_discovery"]
add("B7", "探索的な最大因果効果の相対深さ（Valence・Arousal）と標本数", "約 0.74–0.78、n=15",
    f"{ed['valence']['relative_depth']:.3f}（{ed['valence']['peak_stage']}）、{ed['arousal']['relative_depth']:.3f}（{ed['arousal']['peak_stage']}）、n={dm['n_intervene_samples']}",
    "一致(丸め)" if round(ed["valence"]["relative_depth"], 2) == 0.74 and round(ed["arousal"]["relative_depth"], 2) == 0.78 and dm["n_intervene_samples"] == 15 else "不一致", "v3_discovery_spatiotemporal_maps_qwen.json")

# --- H1: 2 つの基準 ---
h1 = rd(g(f"{RB}/r6_corrections/*/h1_replication_two_criteria.csv"))
lit = [r["pass_literal_p49"] for r in h1]
sa = {(r["family"], r["axis"]): r["pass_sign_aligned_post_hoc"] for r in h1}
add("H1", "元の符号なし基準（付録 P.49）は 3 系列 × 2 軸とも不合格", "全て不合格", f"合格 {lit.count('True')} / {len(lit)}", "一致" if lit.count("True") == 0 else "不一致", "r6 h1_replication_two_criteria.csv")
add("H1", "符号付き基準（事後導入）で合格: Llama 3.2・OLMo 2 の Valence のみ", "Llama V, OLMo V", ", ".join(f"{k[0]} {k[1]}" for k, v in sa.items() if v == "True"),
    "一致" if [k for k, v in sa.items() if v == "True"] == [("Llama 3.2", "valence"), ("OLMo 2", "valence")] else "不一致", "同上")
l0 = {(r["family"], r["axis"]): r["causal_peak_at_layer0"] for r in h1}
add("H1", "Llama・OLMo の Valence の合格は因果ピークが第 0 層による", "第 0 層", f"Llama V {l0[('Llama 3.2', 'valence')]}、OLMo V {l0[('OLMo 2', 'valence')]}",
    "一致" if l0[("Llama 3.2", "valence")] == "True" and l0[("OLMo 2", "valence")] == "True" else "不一致", "同上")

# --- V2: q = 0.044 ---
t = open(g("iclr2027/ICLR_2027/tables/v2_h3_causal_lmm.tex"), encoding="utf-8").read()
ok = "0.000163" in t and "0.044" in t
add("V2", "Post-training × Task（Valence、Primary）β=1.63×10^-4、FDR q=0.044", "1.63e-4, 0.044", "表に 0.000163 と 0.044 あり" if ok else "なし", "一致" if ok else "不一致", "tables/v2_h3_causal_lmm.tex（論文の表。一次の実行結果ではない）")

# 出力
print("U-2・U-3 数値照合（読み取り専用）")
print("水準: 保存済みの再集計結果との照合（GPU の再推論・生ログからの完全再計算は未実施）\n")
cnt = {}
for b, c, m, comp, v, s in rows:
    cnt[v] = cnt.get(v, 0) + 1
    print(f"[{v}] {b} | {c}\n    原稿: {m}\n    再計算/保存値: {comp}\n    出典: {s}")
print("\n集計:", cnt)
