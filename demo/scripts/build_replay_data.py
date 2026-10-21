#!/usr/bin/env python3
"""論文の集計結果と保存済み生データから、デモの Replay 用 JSON を作る。

入力はすべて読み取りのみ（results/derived/paper_summary、behavioral/results/raw、
v3/results/raw、v1/data/processed）。尤度も介入も再計算しない。
出力 JSON には各入力ファイルの SHA-256 を埋め込み、数値を元ファイルへ遡れるようにする。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
FAMILIES = ("qwen", "llama", "gemma", "olmo")
ALIGNMENTS = ("base", "instruct")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def clean(obj: Any) -> Any:
    """NaN/inf を None にし、numpy 型を素の Python 型へ変換する（JSON 互換）。"""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


class SourceTracker:
    """読み込んだファイルとそのハッシュを記録する。"""

    def __init__(self) -> None:
        self.sources: dict[str, str] = {}

    def csv(self, path: Path) -> pd.DataFrame:
        self.sources[str(path.relative_to(REPO_ROOT))] = sha256_file(path)
        return pd.read_csv(path)

    def json(self, path: Path) -> Any:
        self.sources[str(path.relative_to(REPO_ROOT))] = sha256_file(path)
        with open(path, encoding="utf-8") as f:
            return json.load(f)


def records(df: pd.DataFrame, columns: list[str] | None = None) -> list[dict[str, Any]]:
    if columns is not None:
        df = df[columns]
    return clean(df.to_dict(orient="records"))


def build_pairs(aipsy: pd.DataFrame) -> pd.DataFrame:
    """AIPsy の Clinical 行と、同一 pair_id の Neutral 行を横に並べる。"""
    clin = aipsy[aipsy["split"] == "clinical"][
        ["pair_id", "id", "emotion", "domain_label", "text"]
    ].rename(columns={"id": "clinical_id", "text": "clinical_text"})
    neu = aipsy[aipsy["split"] == "neutral"][["pair_id", "id", "text"]].rename(
        columns={"id": "neutral_id", "text": "neutral_text"}
    )
    pairs = clin.merge(neu, on="pair_id", how="inner", validate="one_to_one")
    return pairs.sort_values("pair_id").reset_index(drop=True)


def build_behavioral(
    tracker: SourceTracker, raw_dir: Path, pairs: pd.DataFrame, b5: pd.DataFrame
) -> dict[str, Any]:
    """192 ペアの ΔR / ΔS（Clinical − Neutral、729 VAD 期待値）をモデルごとに作る。"""
    models: dict[str, Any] = {}
    checks: list[dict[str, Any]] = []
    for fam in FAMILIES:
        for ali in ALIGNMENTS:
            tag = f"{fam}_{ali}"
            path = raw_dir / f"behavioral_aipsy_{tag}_4split.csv"
            df = tracker.csv(path).set_index("id")
            manifest_path = raw_dir / f"behavioral_aipsy_{tag}_manifest.json"
            manifest = tracker.json(manifest_path) if manifest_path.exists() else {}
            c = df.loc[pairs["clinical_id"]]
            n = df.loc[pairs["neutral_id"]]
            delta = {
                "dR_v": c["r_ev"].to_numpy() - n["r_ev"].to_numpy(),
                "dR_a": c["r_ea"].to_numpy() - n["r_ea"].to_numpy(),
                "dS_v": c["s_ev"].to_numpy() - n["s_ev"].to_numpy(),
                "dS_a": c["s_ea"].to_numpy() - n["s_ea"].to_numpy(),
            }
            models[tag] = {
                "family": fam,
                "alignment": ali,
                "run_id": manifest.get("run_id"),
                "candidate_space": manifest.get("candidate_space", "VAD_729"),
                **{k: [round(float(x), 6) for x in v] for k, v in delta.items()},
            }
            # 論文表 table_b5（delta_pearson_r）との突合せ
            for axis, key in (("valence", "v"), ("arousal", "a")):
                r = float(np.corrcoef(delta[f"dR_{key}"], delta[f"dS_{key}"])[0, 1])
                row = b5[(b5["model"] == tag) & (b5["axis"] == axis)]
                paper_r = float(row["delta_pearson_r"].iloc[0]) if len(row) else None
                checks.append(
                    {
                        "model": tag,
                        "axis": axis,
                        "recomputed_r": r,
                        "paper_table_r": paper_r,
                        "abs_diff": None if paper_r is None else abs(r - paper_r),
                    }
                )
    return {"models": models, "consistency_checks": checks}


def build_v3(
    tracker: SourceTracker, gate_path: Path, maps_path: Path, v3_cfg: dict[str, Any]
) -> dict[str, Any]:
    gate = tracker.json(gate_path)["results"]
    res = gate["results"]
    maps_json = tracker.json(maps_path)["results"]
    maps = maps_json["maps"]
    return {
        "rq1": {
            "model_id": tracker_model_id(gate_path),
            "target_layer": gate["target_layer"],
            "relative_depth": gate["resolved_relative_depth"],
            "sample_size": gate["sample_size"],
            "alpha_grid": res["alpha_grid"],
            "dose_response_v": res["dose_response_v"],
            "dose_response_a": res["dose_response_a"],
            "slope_v_ci": res["slope_v_ci"],
            "slope_a_ci": res["slope_a_ci"],
            "specificity_v_ci": res["specificity_v_ci"],
            "specificity_a_ci": res["specificity_a_ci"],
            "attenuation_ratio_v_ci": res["attenuation_ratio_v_ci"],
            "attenuation_ratio_a_ci": res["attenuation_ratio_a_ci"],
            "topic_tvd_v_ci": res["topic_tvd_v_ci"],
            "topic_tvd_a_ci": res["topic_tvd_a_ci"],
            "alignment_reader_vs_self_directions": res["alignment_reader_vs_self_directions"],
            "gate_decision": gate["gate_decision"],
            "gate_criteria": v3_cfg["gate_criteria"],
        },
        "rq2": {
            "relative_depths": maps_json["relative_depths"],
            "primary_stage": maps_json["primary_stage"],
            # D_*/C_* は [層][生成段階] の行列。列の並びは semantic_stages
            "semantic_stages": maps_json["semantic_stages"],
            "D_V": maps["D_V"],
            "D_A": maps["D_A"],
            "C_V": maps["C_V"],
            "C_A": maps["C_A"],
            "dissociation_summary": {
                k: maps_json["dissociation_summary"][k] for k in ("valence", "arousal")
            },
            "analysis_role": maps_json.get("analysis_role", "discovery"),
        },
    }


def tracker_model_id(gate_path: Path) -> str:
    with open(gate_path, encoding="utf-8") as f:
        return json.load(f)["metadata"]["model_id"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(REPO_ROOT / "demo/configs/demo.yaml"))
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    src = cfg["sources"]
    with open(REPO_ROOT / cfg["v3_config"], encoding="utf-8") as f:
        v3_cfg = yaml.safe_load(f)

    tracker = SourceTracker()
    ps = REPO_ROOT / src["paper_summary_dir"]
    fig = ps / "figure_data"
    tab = ps / "tables"

    aipsy = tracker.csv(REPO_ROOT / src["aipsy"])
    pairs = build_pairs(aipsy)
    b5 = tracker.csv(tab / "table_b5_coupling.csv")

    behavioral = build_behavioral(tracker, REPO_ROOT / src["behavioral_aipsy_raw_dir"], pairs, b5)
    behavioral["coupling_summary"] = records(tracker.csv(fig / "figure_b4_coupling_summary.csv"))
    behavioral["emobank_corr"] = records(tracker.csv(tab / "table_b1_emobank_correspondence.csv"))
    behavioral["sensitivity"] = records(tracker.csv(fig / "figure_b2_sensitivity.csv"))

    v1 = {
        "decodability": records(tracker.csv(fig / "figure_v1_1_decodability.csv")),
        "geometry": records(tracker.csv(fig / "figure_v1_2_geometry.csv")),
        "shared_geometry": records(
            tracker.csv(tab / "table_v1_2_shared_geometry.csv"),
            [
                "model",
                "axis",
                "layer",
                "relative_depth",
                "rsa",
                "cross_r_to_s",
                "direct_mean",
                "aligned_r2",
            ],
        ),
        "peak_decodability": records(tracker.csv(tab / "table_v1_1_peak_decodability.csv")),
        "interchangeability": records(tracker.csv(tab / "table_v1_5_interchangeability.csv")),
    }
    v2 = {
        "geometry": records(tracker.csv(tab / "table_v2_1_geometry.csv")),
        "recovery": records(tracker.csv(tab / "table_v2_4_recovery.csv")),
        "lmm": records(tracker.csv(tab / "table_v2_3c_lmm.csv")),
        "confirmatory": records(tracker.csv(tab / "table_v2_confirmatory.csv")),
    }
    v3 = build_v3(tracker, REPO_ROOT / src["v3_rq1_gate"], REPO_ROOT / src["v3_rq2_maps"], v3_cfg)
    v3["gate_table"] = records(tracker.csv(tab / "table_v3_1_gate.csv"))
    v3["confirmatory_matrix"] = records(tracker.csv(tab / "table_v3_confirmatory_matrix.csv"))
    v3["confirmatory"] = records(tracker.csv(tab / "table_v3_4_confirmatory.csv"))

    out = {
        "meta": {
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "code_commit": git_commit(),
            "generator": "demo/scripts/build_replay_data.py",
            "sources_sha256": tracker.sources,
        },
        "pairs": records(pairs),
        "behavioral": behavioral,
        "v1": v1,
        "v2": v2,
        "v3": v3,
    }
    out_path = REPO_ROOT / cfg["outputs"]["replay_json"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(clean(out), f, ensure_ascii=False, separators=(",", ":"))

    worst = max(c["abs_diff"] or 0.0 for c in behavioral["consistency_checks"])
    print(f"wrote {out_path} ({out_path.stat().st_size / 1024:.0f} KiB)")
    print(f"pairs={len(pairs)}  max |r_recomputed - r_table_b5| = {worst:.2e}")


if __name__ == "__main__":
    main()
