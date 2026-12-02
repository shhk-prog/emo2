#!/usr/bin/env python3
"""段階 B 第 11 回: 図 4（V3 要約図）の注釈を印刷上 7 pt 以上にした版を作る（既存の保存済み結果のみ。GPU 不要）。
r9_figures.py の読み込み・配色・スタイルを再利用する。内容・数値・軸は変えない。出力は新規ファイルのみ。
"""
import sys
sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import r9_figures as r9  # noqa: E402


def fig4_v2() -> None:
    d = r9.v3_data()
    depths = np.asarray(d["relative_depths"], dtype=float)
    stages = d["semantic_stages"]
    # 印刷幅 \textwidth ≒ 396 pt に対して図は 5.5 in = 396 pt。bbox の余白で僅かに縮むため 7.3 pt で作り、印刷上 7 pt 以上にする
    fs = 7.3
    plt.rcParams.update({"font.size": fs, "xtick.labelsize": fs, "ytick.labelsize": fs, "axes.labelsize": fs})
    fig, ax = plt.subplots(figsize=(5.5, 1.65), constrained_layout=True)
    ymax_all = max(np.nanmax(np.asarray(d["maps"][k], dtype=float)) for k in ("C_V", "C_A")) * 1e3
    ax.set_ylim(0, ymax_all * 1.55)
    for key, name, color, dx, dy in (("C_V", "Valence", r9.VAL_COLOR, 4, -12), ("C_A", "Arousal", r9.ARO_COLOR, -4, 3)):
        m = np.asarray(d["maps"][key], dtype=float)
        row_max = np.nanmax(m, axis=1)
        k = int(np.nanargmax(row_max))
        s = int(np.nanargmax(m[k]))
        ax.plot(depths, row_max * 1e3, color=color, linewidth=1.1,
                label=f"{name}: peak L{k}, {depths[k]:.2f}, {stages[s]}")
        ax.plot([depths[k]], [row_max[k] * 1e3], "o", color=color, markersize=3)
    ax.axvline(d["gate_depth"], color=r9.SELF, linestyle="--", linewidth=0.9)
    ax.text(d["gate_depth"] - 0.01, ax.get_ylim()[1] * 0.97, "Gate layer (L14, 0.52)",
            fontsize=fs, color=r9.SELF, ha="right", va="top")
    ax.set_xlabel("relative depth (max over generation stages)", fontsize=fs)
    ax.set_ylabel("max causal displacement\n(×10⁻³)", fontsize=fs)
    ax.legend(frameon=False, loc="upper right", fontsize=fs, ncol=1)
    r9._style(ax)
    r9._save(fig, "r11_fig4_v3_summary_v2.pdf")


if __name__ == "__main__":
    fig4_v2()


def fig3_full(models: list[str], name: str) -> None:
    """付録の図 3（8 モデル全パネル）を、4 モデルずつの 2 図に分け、文字を 7 pt 以上にする。内容・データは r9_fig_v1_profiles と同じ。"""
    import os
    import pandas as pd
    base = os.path.join(r9.ROOT, "results", "derived", "paper_summary", "figure_data")
    dec = pd.read_csv(os.path.join(base, "figure_v1_1_decodability.csv"))
    cau = pd.read_csv(os.path.join(base, "figure_v1_3_causal_map.csv"))
    fs = 7.3
    plt.rcParams.update({"font.size": fs, "xtick.labelsize": fs, "ytick.labelsize": fs, "axes.labelsize": fs})
    fig, axes = plt.subplots(3, len(models), figsize=(5.5, 4.0), sharex=True, constrained_layout=True)
    for j, model in enumerate(models):
        for i, axis in enumerate(("valence", "arousal")):
            ax = axes[i, j]
            sub = dec[(dec["model"] == model) & (dec["axis"] == axis)].sort_values("relative_depth")
            ax.plot(sub["relative_depth"], sub["r2_reader"], color=r9.READER, linewidth=1.0)
            ax.plot(sub["relative_depth"], sub["r2_self"], color=r9.SELF, linewidth=1.0)
            if i == 0:
                ax.set_title(r9._title(model), color=r9.INK, pad=2, fontsize=fs)
            if j == 0:
                ax.set_ylabel(f"{axis.capitalize()}\nR²", fontsize=fs)
            ax.locator_params(nbins=3)
            r9._style(ax)
        ax = axes[2, j]
        sub = cau[cau["model"] == model].sort_values("relative_depth")
        ax.plot(sub["relative_depth"], sub["magnitude_reader"] * 1e3, color=r9.READER, linewidth=1.0)
        ax.plot(sub["relative_depth"], sub["magnitude_self"] * 1e3, color=r9.SELF, linewidth=1.0)
        if j == 0:
            ax.set_ylabel("E3 shift\n(×10⁻³)", fontsize=fs)
        ax.set_xlabel("relative depth", fontsize=fs)
        ax.set_xticks([0.0, 0.5, 1.0])
        ax.locator_params(axis="y", nbins=3)
        r9._style(ax)
    handles = [plt.Line2D([], [], color=r9.READER, linewidth=1.0, label="Reader"),
               plt.Line2D([], [], color=r9.SELF, linewidth=1.0, label="Self")]
    fig.legend(handles=handles, loc="outside upper center", ncol=2, frameon=False, fontsize=fs)
    r9._save(fig, name)
