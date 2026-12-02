#!/usr/bin/env python3
"""段階 B 第 9 回: 本文の図を印刷サイズで作り直す（保存済みの結果だけを読む。GPU 不要）。

目的: 既存の図（figures/fig1..fig3）は 9.0〜13.0 in で作られ、本文では 0.3〜0.44 倍に縮小されるため、
フォントが 2〜3 pt になり判読できない。ここでは本文の印刷幅（5.5 in = 396 pt）で作り直す。

入力（読むだけ。results/ や data/raw/ には書かない）:
- behavioral/results/raw/aipsy_4split/behavioral_aipsy_{model}_4split.csv   （Fig.2 の散布図）
- results/derived/paper_summary/figure_data/figure_v1_1_decodability.csv    （Fig.3 の上段・中段）
- results/derived/paper_summary/figure_data/figure_v1_3_causal_map.csv      （Fig.3 の下段）
- v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json                 （Fig.4）
- v3/results/raw/v3_rq1_results.json                                       （Gate の層 resolved_relative_depth）

出力（新規のみ。既存のファイルがあれば停止する）: iclr2027/ICLR_2027/figures/r9_*.pdf
既存の図ファイル（fig1_*, fig2_*, fig3_*）は変更しない。

使い方: <repo>/.venv/bin/python scratch/jp_paper_review_build/r9_figures.py [--dry-run]
  --dry-run: 出力せず、読んだ値（散布図の r、Gate の層、ピーク）だけを標準出力に表示する。
"""

from __future__ import annotations

import argparse
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = "/mnt/nas/home/hiromi/src/emo2"
OUT_DIR = os.path.join(ROOT, "iclr2027", "ICLR_2027", "figures")
MODELS = [
    "qwen_base", "qwen_instruct", "llama_base", "llama_instruct",
    "gemma_base", "gemma_instruct", "olmo_base", "olmo_instruct",
]
TITLE = {
    "qwen": "Qwen 2.5", "llama": "Llama 3.2", "gemma": "Gemma 3", "olmo": "OLMo 2",
}
READER = "#2a78d6"
SELF = "#eb6834"
VAL_COLOR = "#2a78d6"
ARO_COLOR = "#1b9e77"
INK = "#0b0b0b"
MUTED = "#52514e"
GRID = "#e4e3df"

plt.rcParams.update({
    "font.size": 6.5,
    "axes.titlesize": 7,
    "axes.labelsize": 6.5,
    "xtick.labelsize": 6,
    "ytick.labelsize": 6,
    "legend.fontsize": 6.5,
})


def _title(model: str) -> str:
    fam, var = model.split("_")
    return f"{TITLE[fam]} {var.capitalize()}"


def _style(ax: plt.Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
        ax.spines[side].set_linewidth(0.5)
    ax.tick_params(colors=MUTED, width=0.5, length=2, pad=1)
    ax.grid(True, color=GRID, linewidth=0.4)
    ax.set_axisbelow(True)


def _save(fig: plt.Figure, name: str) -> None:
    path = os.path.join(OUT_DIR, name)
    if os.path.exists(path):
        raise SystemExit(f"既存のファイルがあるため停止: {path}")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"作成: {path}")


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1])


def scatter_panels(axis_key: str, axis_name: str) -> list[tuple[str, float]]:
    """8 モデルの ΔR と ΔS の散布図データ（描画用）と r を返す。"""
    out = []
    for model in MODELS:
        path = os.path.join(
            ROOT, "behavioral", "results", "raw", "aipsy_4split",
            f"behavioral_aipsy_{model}_4split.csv",
        )
        df = pd.read_csv(path)
        c = df[df["split"] == "clinical"].set_index("pair_id")
        n = df[df["split"] == "neutral"].set_index("pair_id")
        c, n = c.align(n, join="inner", axis=0)
        d_r = (c[f"r_{axis_key}"] - n[f"r_{axis_key}"]).to_numpy()
        d_s = (c[f"s_{axis_key}"] - n[f"s_{axis_key}"]).to_numpy()
        out.append((model, _pearson(d_r, d_s), d_r, d_s))
    return out


def fig_scatter(axis_key: str, axis_name: str, name: str, dry: bool) -> None:
    panels = scatter_panels(axis_key, axis_name)
    print(f"{axis_name} r: " + ", ".join(f"{m}={r:.2f}" for m, r, _, _ in panels))
    if dry:
        return
    fig, axes = plt.subplots(2, 4, figsize=(5.5, 2.75), constrained_layout=True)
    for ax, (model, r, d_r, d_s) in zip(axes.ravel(), panels):
        ax.scatter(d_r, d_s, s=3.5, color=READER, alpha=0.6, linewidths=0)
        ax.axhline(0, color=MUTED, linewidth=0.4)
        ax.axvline(0, color=MUTED, linewidth=0.4)
        ax.set_title(_title(model), color=INK, pad=2)
        ax.text(0.04, 0.95, f"r = {r:.2f}", transform=ax.transAxes,
                fontsize=6, color=INK, va="top")
        ax.locator_params(nbins=4)
        _style(ax)
    fig.supxlabel(f"Reader Δ{axis_name[0]} (clinical − neutral, 1–9 scale)", fontsize=6.5)
    fig.supylabel(f"Self Δ{axis_name[0]} (clinical − neutral)", fontsize=6.5)
    _save(fig, name)


def fig_v1_profiles(dry: bool) -> None:
    dec = pd.read_csv(os.path.join(
        ROOT, "results", "derived", "paper_summary", "figure_data", "figure_v1_1_decodability.csv"))
    cau = pd.read_csv(os.path.join(
        ROOT, "results", "derived", "paper_summary", "figure_data", "figure_v1_3_causal_map.csv"))
    print(f"V1 rows: decodability={len(dec)}, causal={len(cau)}")
    if dry:
        return
    fig, axes = plt.subplots(3, 8, figsize=(5.5, 3.0), sharex=True, constrained_layout=True)
    for j, model in enumerate(MODELS):
        for i, axis in enumerate(("valence", "arousal")):
            ax = axes[i, j]
            sub = dec[(dec["model"] == model) & (dec["axis"] == axis)].sort_values("relative_depth")
            ax.plot(sub["relative_depth"], sub["r2_reader"], color=READER, linewidth=1.0)
            ax.plot(sub["relative_depth"], sub["r2_self"], color=SELF, linewidth=1.0)
            if i == 0:
                ax.set_title(_title(model), color=INK, pad=2)
            if j == 0:
                ax.set_ylabel(f"{axis.capitalize()}\nR²", fontsize=6)
            ax.locator_params(nbins=3)
            _style(ax)
        ax = axes[2, j]
        sub = cau[cau["model"] == model].sort_values("relative_depth")
        ax.plot(sub["relative_depth"], sub["magnitude_reader"] * 1e3, color=READER, linewidth=1.0)
        ax.plot(sub["relative_depth"], sub["magnitude_self"] * 1e3, color=SELF, linewidth=1.0)
        if j == 0:
            ax.set_ylabel("E3 shift\n(×10⁻³)", fontsize=6)
        ax.set_xlabel("relative depth", fontsize=6)
        ax.set_xticks([0.0, 0.5, 1.0])
        ax.locator_params(axis="y", nbins=3)
        _style(ax)
    handles = [
        plt.Line2D([], [], color=READER, linewidth=1.0, label="Reader"),
        plt.Line2D([], [], color=SELF, linewidth=1.0, label="Self"),
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=2, frameon=False)
    _save(fig, "r9_fig3_v1_layer_profiles_print.pdf")


def v3_data() -> dict:
    d = json.load(open(os.path.join(ROOT, "v3", "results", "raw",
                                    "v3_discovery_spatiotemporal_maps_qwen.json")))
    rq1 = json.load(open(os.path.join(ROOT, "v3", "results", "raw", "v3_rq1_results.json")))
    d["gate_depth"] = float(rq1["resolved_relative_depth"])
    return d


def v3_summary(d: dict) -> None:
    depths = np.asarray(d["relative_depths"], dtype=float)
    stages = d["semantic_stages"]
    gate_layer = int(np.argmin(np.abs(depths - d["gate_depth"])))
    print(f"Gate: depth={d['gate_depth']:.3f}, layer index={gate_layer}")
    for key in ("C_V", "C_A"):
        m = np.asarray(d["maps"][key], dtype=float)
        k, s = np.unravel_index(int(np.nanargmax(m)), m.shape)
        print(f"{key}: max={np.nanmax(m):.6f} depth={depths[k]:.3f} stage={stages[s]}")


def fig_v3_summary(d: dict, dry: bool) -> None:
    v3_summary(d)
    if dry:
        return
    depths = np.asarray(d["relative_depths"], dtype=float)
    stages = d["semantic_stages"]
    fig, ax = plt.subplots(figsize=(5.5, 1.9), constrained_layout=True)
    for key, name, color in (("C_V", "Valence", VAL_COLOR), ("C_A", "Arousal", ARO_COLOR)):
        m = np.asarray(d["maps"][key], dtype=float)
        row_max = np.nanmax(m, axis=1)
        k = int(np.nanargmax(np.nanmax(m, axis=1)))
        s = int(np.nanargmax(m[k]))
        ax.plot(depths, row_max * 1e3, color=color, linewidth=1.1, label=f"{name}")
        ax.plot([depths[k]], [row_max[k] * 1e3], "o", color=color, markersize=3)
        ax.annotate(f"peak L{k}, {depths[k]:.2f}, {stages[s]}",
                    (depths[k], row_max[k] * 1e3), xytext=(4, 3), textcoords="offset points",
                    fontsize=6, color=color)
    ax.axvline(d["gate_depth"], color=SELF, linestyle="--", linewidth=0.9)
    ax.text(d["gate_depth"] - 0.01, ax.get_ylim()[1] * 0.92,
            "Gate layer (L14, 0.52)", fontsize=6, color=SELF, ha="right", va="top")
    ax.set_xlabel("relative depth (max over generation stages)", fontsize=6.5)
    ax.set_ylabel("max causal displacement\n(×10⁻³)", fontsize=6.5)
    ax.legend(frameon=False, loc="upper left", fontsize=6.5)
    _style(ax)
    _save(fig, "r9_fig4_v3_summary.pdf")


def fig_v3_full(d: dict, dry: bool) -> None:
    if dry:
        return
    depths = np.asarray(d["relative_depths"], dtype=float)
    stages = d["semantic_stages"]
    fig, axes = plt.subplots(1, 2, figsize=(5.5, 2.7), constrained_layout=True)
    for ax, key, name in zip(axes, ("C_V", "C_A"), ("Valence", "Arousal")):
        m = np.asarray(d["maps"][key], dtype=float)
        im = ax.imshow(m, aspect="auto", origin="lower", cmap="Blues", interpolation="nearest")
        ax.set_xticks(range(len(stages)), stages, rotation=45, ha="right", fontsize=5.5)
        yt = list(range(0, len(depths), 3))
        ax.set_yticks(yt, [f"{depths[k]:.2f}" for k in yt], fontsize=5.5)
        ax.set_ylabel("relative depth", fontsize=6)
        ax.set_title(f"C_{name[0]} ({name})", fontsize=6.5, color=INK)
        gate_layer = int(np.argmin(np.abs(depths - d["gate_depth"])))
        ax.axhline(gate_layer, color=SELF, linewidth=0.9, linestyle="--")
        cb = fig.colorbar(im, ax=ax, shrink=0.85, pad=0.02)
        cb.ax.tick_params(labelsize=5.5, length=2)
    fig.text(0.5, -0.02, "Dashed line: Gate layer (L14, evaluated at prompt end, not shown in map).",
             ha="center", fontsize=5.5)
    _save(fig, "r9_fig4_v3_spatiotemporal_full.pdf")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    dry = args.dry_run
    fig_scatter("ev", "Valence", "r9_fig2_reader_self_valence_print.pdf", dry)
    fig_scatter("ea", "Arousal", "r9_fig2b_reader_self_arousal_print.pdf", dry)
    fig_v1_profiles(dry)
    d = v3_data()
    fig_v3_summary(d, dry)
    fig_v3_full(d, dry)


if __name__ == "__main__":
    main()
