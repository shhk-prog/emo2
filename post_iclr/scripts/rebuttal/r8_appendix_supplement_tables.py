#!/usr/bin/env python3
"""付録の補足表を、保存済みの rebuttal 解析結果（読み取り専用）から生成する。

- behavioral_aipsy_coupling_controls.tex: 表14相当（Behavioral の Reader–Self 結合）への補足。
  感情カテゴリー・感情×ドメイン・Writer を統制した偏相関。出典: R2 の r2_long.csv。
- v1_e2_standardized_supplement.tex: 表19相当（V1 E2 の直接クロスデコード）への補足。
  Table 19 の層（整列改善量が最大の層を事後選択）と、Reader のデコード最良層での、
  直接 R² とタスク別標準化後の R²。出典: R5 の e2_decomposition.csv。

数値は保存結果の値を書式化するだけで、再計算・補完はしない。
修正日時: 2026-11-15 JST。対応 Reviewer: 56jh W3（修正08）、56jh W4・Vt8r W2（修正10）。

使い方:
    python3 scripts/rebuttal/r8_appendix_supplement_tables.py --repo-root . --out-dir iclr2027/ICLR_2027/tables
"""

import argparse
import csv
import glob
import os

MODELS = [
    ("qwen_base", "Qwen Base"),
    ("qwen_instruct", "Qwen Instruct"),
    ("llama_base", "Llama Base"),
    ("llama_instruct", "Llama Instruct"),
    ("gemma_base", "Gemma Base"),
    ("gemma_instruct", "Gemma Instruct"),
    ("olmo_base", "OLMo Base"),
    ("olmo_instruct", "OLMo Instruct"),
]


def newest(repo_root, pattern):
    hits = sorted(glob.glob(os.path.join(repo_root, pattern)))
    if not hits:
        raise FileNotFoundError(pattern)
    return hits[-1]


def tex_num(x, d=3):
    s = f"{x:.{d}f}"
    return "$-$" + s[1:] if s.startswith("-") else s


def fmt_ci(est, lo, hi, d=3):
    return f"{tex_num(est, d)} [{tex_num(lo, d)}, {tex_num(hi, d)}]"


HEADER = [
    "% [REVISION 2026-11-15 JST / 新規挿入の補足表]",
    "% 生成: scripts/rebuttal/r8_appendix_supplement_tables.py（保存済みの解析結果を書式化するだけ）",
    "% 詳細: docs/jp_paper_revision/table_revision_log.md",
]


def coupling_controls(repo_root):
    src = newest(repo_root, "results/rebuttal/r2_behavioral_coupling/*/r2_long.csv")
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    idx = {(r["model"], r["axis"], r["analysis"]): r for r in rows}
    lines = HEADER + [
        f"% 出典: {os.path.relpath(src, repo_root)}",
        r"\begin{table}[htbp]",
        r"\centering",
        r"\small",
        r"% 再修正日時: 2026-11-15 02:51（PDF 検証で、キャプションが黒で表示されたため、本文を \textcolor{red} で囲んだ。文言・ラベルは不変）",
        r"% 修正前: キャプション本文に赤字の指定なし（\caption{…} のまま）",
        r"\caption{\textcolor{red}{AIPsy RQ4への補足（事後解析）：Reader--Self変化量相関と、統制変数を加えた偏相関。感情カテゴリー、"
        r"感情カテゴリー$\times$ドメインの48セル、およびWriterの変化量を統制した。95\%信頼区間は、"
        r"ペア単位のブートストラップによる。Writerを統制すると相関は大きく低下し、結合は課題非特異的な成分を大きく含む。}}",
        r"\label{tab:behavioral_aipsy_coupling_controls}",
        r"% 再修正日時: 2026-11-15 03:53（新規追加部分は赤字とする方針により、表の本体（tabular と Note）を赤字化。数値・文言・配置は不変）",
        r"% 修正前: 表の本体に赤字の指定なし（tabular と Note は黒）",
        r"\resizebox{\linewidth}{!}{%",
        r"{\color{red}\begin{tabular}{ll cccc}",
        r"\toprule",
        r"\textbf{Model} & \textbf{Axis} & \textbf{$r(\Delta R,\Delta S)$ [95\% CI]} & \textbf{感情統制の偏相関} & "
        r"\textbf{感情$\times$ドメイン（48セル）統制の偏相関} & \textbf{Writer統制の偏相関} \\",
        r"\midrule",
    ]
    for key, label in MODELS:
        for ax, ax_label in (("V", "Valence"), ("A", "Arousal")):
            cells = []
            for an in (
                "delta_coupling",
                "partial_emotion",
                "partial_emotion_x_domain_cells",
                "partial_dW",
            ):
                r = idx[(key, ax, an)]
                cells.append(fmt_ci(float(r["estimate"]), float(r["ci_low"]), float(r["ci_high"])))
            lines.append(
                f"{label if ax == 'V' else '':<14} & {ax_label:<8} & " + " & ".join(cells) + r" \\"
            )
        if key != MODELS[-1][0]:
            lines.append(r"\midrule")
    lines += [
        r"\bottomrule",
        r"\end{tabular}}%",
        r"}",
        r"\vspace{1ex}",
        r"\begin{minipage}{\linewidth}",
        r"\footnotesize\color{red}",
        r"\textbf{Note:} 事後解析。数値は保存済みの解析結果（R2）を書式化したもので、生の出力ログからの再計算は行っていない。"
        r"感情カテゴリーまたは感情$\times$ドメインを統制しても偏相関の信頼区間の下限は0を超えるが、"
        r"Writerを統制すると偏相関は$-0.153$〜$0.432$に低下する。これは、観測された結合が共有された情動特異的処理の直接的な証拠ではなく、"
        r"課題非特異的な成分を大きく含む記述的な共変動であることを示す。",
        r"\end{minipage}",
        r"\end{table}",
    ]
    return "\n".join(lines) + "\n"


def e2_supplement(repo_root):
    src = newest(repo_root, "results/rebuttal/r5_v1_alignment/*/e2_decomposition.csv")
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    idx = {(r["model"], r["axis"], r["selection"]): r for r in rows}
    lines = HEADER + [
        f"% 出典: {os.path.relpath(src, repo_root)}",
        r"\begin{table}[htbp]",
        r"\centering",
        r"\small",
        r"% 再修正日時: 2026-11-15 02:51（PDF 検証で、キャプションが黒で表示されたため、本文を \textcolor{red} で囲んだ。文言・ラベルは不変）",
        r"% 修正前: キャプション本文に赤字の指定なし（\caption{…} のまま）",
        r"\caption{\textcolor{red}{V1 E2への補足（事後解析）：直接クロスデコード（Reader$\rightarrow$Self）の決定係数$R^2$と、"
        r"タスクごとの標準化後の$R^2$。表\ref{tab:v1_shared_geometry}の層は、整列改善量が最大の層を事後選択したものである。"
        r"比較のため、Readerのデコード性能が最大の層でも評価した。}}",
        r"\label{tab:v1_e2_standardized_supplement}",
        r"% 再修正日時: 2026-11-15 03:53（新規追加部分は赤字とする方針により、表の本体（tabular と Note）を赤字化。数値・文言・配置は不変）",
        r"% 修正前: 表の本体に赤字の指定なし（tabular と Note は黒）",
        r"\resizebox{\linewidth}{!}{%",
        r"{\color{red}\begin{tabular}{ll cc cc cc}",
        r"\toprule",
        r" & & \multicolumn{3}{c}{\textbf{表\ref{tab:v1_shared_geometry}の層（整列改善量最大、事後選択）}} & "
        r"\multicolumn{3}{c}{\textbf{Readerのデコード最良層}} \\",
        r"\cmidrule(lr){3-5} \cmidrule(lr){6-8}",
        r"\textbf{Model} & \textbf{Axis} & \textbf{層} & \textbf{直接 $R^2$} & \textbf{標準化後 $R^2$} & "
        r"\textbf{層} & \textbf{直接 $R^2$} & \textbf{標準化後 $R^2$} \\",
        r"\midrule",
    ]
    for key, label in MODELS:
        for ax, ax_label in (("valence", "Valence"), ("arousal", "Arousal")):
            cells = []
            for sel in ("table19_max_alignment_gain", "e1_reader_peak"):
                r = idx[(key, ax, sel)]
                cells += [
                    f"L{int(float(r['layer']))}",
                    tex_num(float(r["r2_cross_r_to_s"]), 2),
                    tex_num(float(r["r2_cross_r_to_s_task_scaled"]), 2),
                ]
            lines.append(
                f"{label if ax == 'valence' else '':<14} & {ax_label:<8} & "
                + " & ".join(cells)
                + r" \\"
            )
        if key != MODELS[-1][0]:
            lines.append(r"\midrule")
    lines += [
        r"\bottomrule",
        r"\end{tabular}}%",
        r"}",
        r"\vspace{1ex}",
        r"\begin{minipage}{\linewidth}",
        r"\footnotesize\color{red}",
        r"\textbf{Note:} 事後解析。数値は保存済みの解析結果（R5）を書式化したもので、生の出力ログからの再計算は行っていない。"
        r"標準化はタスクごとに行う。大きな負の$R^2$には、タスク間のオフセットとスケールの不一致、およびprobeの汎化性能の問題が含まれる。"
        r"この結果は、座標系の不一致が直接転移の失敗にどの程度寄与したかを決めるものではない。",
        r"\end{minipage}",
        r"\end{table}",
    ]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo-root", default=".")
    p.add_argument("--out-dir", required=True)
    a = p.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    for name, fn in (
        ("behavioral_aipsy_coupling_controls.tex", coupling_controls),
        ("v1_e2_standardized_supplement.tex", e2_supplement),
    ):
        with open(os.path.join(a.out_dir, name), "w", encoding="utf-8") as f:
            f.write(fn(a.repo_root))
        print(f"[+] {name}")


if __name__ == "__main__":
    main()
