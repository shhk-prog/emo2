#!/usr/bin/env python3
"""R7: 本文用の図（既存の保存結果だけから作る。GPU 不要）。

- fig1_reader_self_coupling: モデル別の ΔR と ΔS の散布図（Valence / Arousal）。
  ΔR = R(clinical) − R(neutral)。r∆ と、Δ の大きさ（1–9 尺度）が読めるよう軸は共有しない。
- fig2_v1_layer_profiles: V1 の層別 Reader/Self デコード可能性（held-out R²）と、
  E3 の層別介入の大きさ（×10⁻³）を相対深さで並べる。
- fig3_v3_spatiotemporal: Qwen の V3 Discovery マップ C_V(l, t), C_A(l, t)。
  Gate の層（L14）を破線で示す。Gate 自体は prompt end で評価しており、その位置はマップに無い。
  このマップは Gate 不合格後の探索的解析である（キャプションで明記すること）。

色は 2 系列まで（Reader = slot 1 blue, Self = slot 2 orange）。マップは単色の連続スケール。
入力は読むだけで、出力は results/rebuttal/r7_figures/<run_id>/ に新規作成する。
"""

from __future__ import annotations

import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from affective_empathy_eval.reanalysis import (  # noqa: E402
    DEFAULT_CONFIG,
    ReanalysisRun,
    load_config,
    pearson,
)

READER = "#2a78d6"
SELF = "#eb6834"
INK = "#0b0b0b"
MUTED = "#52514e"
GRID = "#e4e3df"
LABEL = {
    "qwen": "Qwen 2.5",
    "llama": "Llama 3.2",
    "gemma": "Gemma 3",
    "olmo": "OLMo 2",
}


def _style(ax: plt.Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
        ax.spines[side].set_linewidth(0.6)
    ax.tick_params(colors=MUTED, labelsize=7, width=0.6)
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


def _title(model: str) -> str:
    fam, var = model.split("_")
    return f"{LABEL[fam]} {var.capitalize()}"


def save(run: ReanalysisRun, fig: plt.Figure, stem: str) -> None:
    for ext in ("pdf", "png"):
        name = f"{stem}.{ext}"
        fig.savefig(run.output_path(name), dpi=200, bbox_inches="tight")
        run.register_output(name)
    plt.close(fig)


def fig_coupling(run: ReanalysisRun, cfg: dict) -> pd.DataFrame:
    rows = []
    for axis_key, axis in (("ev", "Valence"), ("ea", "Arousal")):
        fig, axes = plt.subplots(2, 4, figsize=(9.0, 4.6), constrained_layout=True)
        for ax, model in zip(axes.ravel(), cfg["models"]):
            df = pd.read_csv(
                run.register_input(cfg["r7_figures"]["coupling_raw_glob"].format(model=model))
            )
            c = df[df["split"] == "clinical"].set_index("pair_id")
            n = df[df["split"] == "neutral"].set_index("pair_id")
            c, n = c.align(n, join="inner", axis=0)
            d_r = (c[f"r_{axis_key}"] - n[f"r_{axis_key}"]).to_numpy()
            d_s = (c[f"s_{axis_key}"] - n[f"s_{axis_key}"]).to_numpy()
            r = pearson(d_r, d_s)
            rows.append(
                {
                    "model": model,
                    "axis": axis.lower(),
                    "n": len(d_r),
                    "r_delta": r,
                    "sd_delta_reader": float(np.std(d_r, ddof=1)),
                    "sd_delta_self": float(np.std(d_s, ddof=1)),
                }
            )
            ax.scatter(d_r, d_s, s=9, color=READER, alpha=0.55, linewidths=0)
            ax.axhline(0, color=MUTED, linewidth=0.5)
            ax.axvline(0, color=MUTED, linewidth=0.5)
            ax.set_title(_title(model), fontsize=8, color=INK)
            ax.text(
                0.03,
                0.95,
                f"r = {r:.2f}",
                transform=ax.transAxes,
                fontsize=7,
                color=INK,
                va="top",
            )
            _style(ax)
        fig.supxlabel(f"Reader Δ{axis[0]} (clinical − neutral, 1–9 scale)", fontsize=8)
        fig.supylabel(f"Self Δ{axis[0]} (clinical − neutral)", fontsize=8)
        save(run, fig, f"fig1_reader_self_coupling_{axis.lower()}")
    return pd.DataFrame(rows)


def fig_layer_profiles(run: ReanalysisRun, cfg: dict) -> None:
    dec = pd.read_csv(run.register_input(cfg["r7_figures"]["v1_decodability"]))
    cau = pd.read_csv(run.register_input(cfg["r7_figures"]["v1_causal_map"]))
    fig, axes = plt.subplots(3, 8, figsize=(13.0, 5.2), sharex=True, constrained_layout=True)
    for j, model in enumerate(cfg["models"]):
        for i, axis in enumerate(("valence", "arousal")):
            ax = axes[i, j]
            sub = dec[(dec["model"] == model) & (dec["axis"] == axis)].sort_values("relative_depth")
            ax.plot(sub["relative_depth"], sub["r2_reader"], color=READER, linewidth=1.5)
            ax.plot(sub["relative_depth"], sub["r2_self"], color=SELF, linewidth=1.5)
            if j == 0:
                ax.set_ylabel(f"{axis.capitalize()}\nheld-out R²", fontsize=7)
            if i == 0:
                ax.set_title(_title(model), fontsize=8, color=INK)
            _style(ax)
        ax = axes[2, j]
        sub = cau[cau["model"] == model].sort_values("relative_depth")
        ax.plot(sub["relative_depth"], sub["magnitude_reader"] * 1e3, color=READER, linewidth=1.5)
        ax.plot(sub["relative_depth"], sub["magnitude_self"] * 1e3, color=SELF, linewidth=1.5)
        if j == 0:
            ax.set_ylabel("E3 shift\n(×10⁻³)", fontsize=7)
        ax.set_xlabel("relative depth", fontsize=7)
        _style(ax)
    handles = [
        plt.Line2D([], [], color=READER, linewidth=1.5, label="Reader"),
        plt.Line2D([], [], color=SELF, linewidth=1.5, label="Self"),
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=2, fontsize=8, frameon=False)
    save(run, fig, "fig2_v1_layer_profiles")


def fig_v3_maps(run: ReanalysisRun, cfg: dict) -> dict:
    d = json.load(open(run.register_input(cfg["r7_figures"]["v3_maps"])))
    rq1 = json.load(open(run.register_input(cfg["r1_v3_gate"]["primary_run"])))
    d["gate_reference_relative_depth"] = float(rq1["resolved_relative_depth"])
    stages = d["semantic_stages"]
    depths = np.asarray(d["relative_depths"], dtype=float)
    out = {"n_causal_intervention_samples": d.get("n_causal_intervention_samples")}
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 4.0), constrained_layout=True)
    for ax, key, name in zip(axes, ("C_V", "C_A"), ("Valence", "Arousal")):
        m = np.asarray(d["maps"][key], dtype=float)
        im = ax.imshow(m, aspect="auto", origin="lower", cmap="Blues", interpolation="nearest")
        ax.set_xticks(range(len(stages)), stages, rotation=40, ha="right", fontsize=7)
        yt = list(range(0, len(depths), 3))
        ax.set_yticks(yt, [f"{depths[k]:.2f}" for k in yt], fontsize=7)
        ax.set_ylabel("relative depth", fontsize=7)
        ax.set_title(f"Causal displacement {key} ({name})", fontsize=8, color=INK)
        # Gate は prompt end（このマップに無い位置）で評価したので、層だけを破線で示す
        gate_layer = int(np.argmin(np.abs(depths - d["gate_reference_relative_depth"])))
        ax.axhline(gate_layer, color=SELF, linewidth=1.2, linestyle="--")
        ax.text(
            len(stages) - 0.55,
            gate_layer + 0.4,
            "Gate layer (L14; Gate evaluated at prompt end)",
            fontsize=6,
            color=INK,
            ha="right",
            va="bottom",
        )
        peak = np.unravel_index(int(np.nanargmax(m)), m.shape)
        out[key] = {
            "max": float(np.nanmax(m)),
            "peak_layer": int(peak[0]),
            "peak_relative_depth": float(depths[peak[0]]),
            "peak_stage": stages[peak[1]],
            "gate_layer": gate_layer,
            "candidate_start_at_gate_layer": float(m[gate_layer, stages.index("candidate_start")]),
            "max_at_gate_layer": float(np.nanmax(m[gate_layer])),
        }
        cb = fig.colorbar(im, ax=ax, shrink=0.8)
        cb.ax.tick_params(labelsize=6)
    save(run, fig, "fig3_v3_spatiotemporal_maps")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = ap.parse_args()
    cfg, cfg_hash = load_config(args.config)
    with ReanalysisRun.start("r7_figures", args.config, cfg_hash, cfg["output_root"]) as run:
        run.register_input(args.config)
        coupling = fig_coupling(run, cfg)
        run.write_csv("fig1_values.csv", coupling)
        fig_layer_profiles(run, cfg)
        maps = fig_v3_maps(run, cfg)
        run.write_json("summary.json", {"fig3_v3_maps": maps})
        print(json.dumps({"fig3_v3_maps": maps}, ensure_ascii=False, indent=2))
        print(f"manifest: {run.finish()}")


if __name__ == "__main__":
    main()
