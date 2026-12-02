#!/usr/bin/env python3
"""段階 B 第 10 回: 本文の図 3（V1 の層別プロファイル）を本文用に再構成する（保存済みの結果だけを読む。GPU 不要）。

既存の r9_figures.py の読み込み関数と配色・スタイルを再利用する（新しいデータ処理はしない）。
- 本文用（r10_fig3_v1_body.pdf）: 2 行 × 4 列。列はモデル族（Qwen、Llama、Gemma、OLMo）。
  上段: Valence の held-out デコード可能性 R²（Reader 青、Self 橙）。下段: E3 の層別介入による VA 出力のシフト（×10⁻³）。
  Base は実線、Instruct は破線。行ごとに縦軸を共通にする。Arousal のデコード可能性は付録の図（r9_fig3_v1_layer_profiles_print.pdf、既存）に残す。
- 出力は新規のみ（既存ファイルがあれば停止）。図の数値は変えない（同じ CSV の値）。

使い方: <repo>/.venv/bin/python scratch/jp_paper_review_build/r10_figures.py [--dry-run]
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import r9_figures as r9  # noqa: E402

FAMILIES = ["qwen", "llama", "gemma", "olmo"]


def fig_v1_body(dry: bool) -> None:
    dec = pd.read_csv(os.path.join(
        r9.ROOT, "results", "derived", "paper_summary", "figure_data", "figure_v1_1_decodability.csv"))
    cau = pd.read_csv(os.path.join(
        r9.ROOT, "results", "derived", "paper_summary", "figure_data", "figure_v1_3_causal_map.csv"))
    print(f"V1 body: decodability rows={len(dec)}, causal rows={len(cau)}")
    if dry:
        return
    # v2: 印刷上 6 pt 以上を確保するため、目盛り・軸ラベルを 7 pt に上げた（v1 は 6 pt で、印刷上 5.9 pt になった）
    plt.rcParams.update({"xtick.labelsize": 7, "ytick.labelsize": 7, "axes.labelsize": 7, "font.size": 7})
    fig, axes = plt.subplots(2, 4, figsize=(5.5, 2.75), sharey="row", constrained_layout=True)
    for j, fam in enumerate(FAMILIES):
        for var, ls in (("base", "-"), ("instruct", "--")):
            model = f"{fam}_{var}"
            sub = dec[(dec["model"] == model) & (dec["axis"] == "valence")].sort_values("relative_depth")
            axes[0, j].plot(sub["relative_depth"], sub["r2_reader"], color=r9.READER, linewidth=1.0, linestyle=ls)
            axes[0, j].plot(sub["relative_depth"], sub["r2_self"], color=r9.SELF, linewidth=1.0, linestyle=ls)
            cs = cau[cau["model"] == model].sort_values("relative_depth")
            axes[1, j].plot(cs["relative_depth"], cs["magnitude_reader"] * 1e3, color=r9.READER, linewidth=1.0, linestyle=ls)
            axes[1, j].plot(cs["relative_depth"], cs["magnitude_self"] * 1e3, color=r9.SELF, linewidth=1.0, linestyle=ls)
        axes[0, j].set_title(r9.TITLE[fam], color=r9.INK, pad=2, fontsize=7)
        axes[1, j].set_xlabel("relative depth", fontsize=6.5)
        axes[1, j].set_xticks([0.0, 0.5, 1.0])
        for i in range(2):
            axes[i, j].locator_params(nbins=3)
            r9._style(axes[i, j])
    axes[0, 0].set_ylabel("Valence R²", fontsize=7)
    axes[1, 0].set_ylabel("E3 shift (×10⁻³)", fontsize=7)
    handles = [
        plt.Line2D([], [], color=r9.READER, linewidth=1.0, label="Reader"),
        plt.Line2D([], [], color=r9.SELF, linewidth=1.0, label="Self"),
        plt.Line2D([], [], color=r9.INK, linewidth=1.0, linestyle="-", label="Base"),
        plt.Line2D([], [], color=r9.INK, linewidth=1.0, linestyle="--", label="Instruct"),
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=4, frameon=False, fontsize=7)
    path = os.path.join(r9.OUT_DIR, "r10_fig3_v1_body_v2.pdf")
    if os.path.exists(path):
        raise SystemExit(f"既存のファイルがあるため停止: {path}")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"作成: {path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fig_v1_body(args.dry_run)


if __name__ == "__main__":
    main()


def fig2_valence_v2(dry: bool) -> None:
    """図 2（Valence の Reader–Self 散布図）。内容・数値は r9 と同じ。文字を 7 pt にした版（v2）。"""
    panels = r9.scatter_panels("ev", "Valence")
    print("Valence r (v2): " + ", ".join(f"{m}={r:.2f}" for m, r, _, _ in panels))
    if dry:
        return
    plt.rcParams.update({"xtick.labelsize": 7, "ytick.labelsize": 7, "font.size": 7})
    fig, axes = plt.subplots(2, 4, figsize=(5.5, 2.75), constrained_layout=True)
    for ax, (model, r, d_r, d_s) in zip(axes.ravel(), panels):
        ax.scatter(d_r, d_s, s=3.5, color=r9.READER, alpha=0.6, linewidths=0)
        ax.axhline(0, color=r9.MUTED, linewidth=0.4)
        ax.axvline(0, color=r9.MUTED, linewidth=0.4)
        ax.set_title(r9._title(model), color=r9.INK, pad=2, fontsize=7)
        ax.text(0.04, 0.95, f"r = {r:.2f}", transform=ax.transAxes, fontsize=7, color=r9.INK, va="top")
        ax.locator_params(nbins=4)
        r9._style(ax)
    fig.supxlabel("Reader Δv (clinical − neutral, 1–9 scale)", fontsize=7)
    fig.supylabel("Self Δv (clinical − neutral)", fontsize=7)
    path = os.path.join(r9.OUT_DIR, "r10_fig2_reader_self_valence_v2.pdf")
    if os.path.exists(path):
        raise SystemExit(f"既存のファイルがあるため停止: {path}")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"作成: {path}")


if __name__ == "__main__" and os.environ.get("R10_FIG2") == "1":
    fig2_valence_v2(False)
