#!/usr/bin/env python3
"""デモのステアリング用キャッシュを作る（GPU 推奨。V3 RQ1 の方向推定手順をなぞる）。

手順は v3/primary/run_rq1_state_induction.py の run_real_state_induction と同じ:
1. AIPsy Clinical–Neutral 192 pair を pair_id で train/test に分割（seed, train_ratio は v3 設定）
2. train の Clinical 文について、Self(chat) プロンプト prompt_end の層 l の隠れ状態と、
   Reader(chat) の 81 VA 期待値を求める
3. Ridge(alpha=1) で Reader 予測を目的変数に d_V, d_A を推定（Reader-grounded Primary）
4. σ_h = std(h_train @ d)、同ノルムのランダム方向・直交方向（seed+10, seed+100）を作る

さらにデモ表示用に、全 384 文（Clinical / Neutral）の d 方向への射影を保存する。
出力は demo/cache/ のみ（results/raw は書き換えない）。--family で 4 ファミリーのどれでも作れる
（論文で RQ1 を走らせたのは Qwen のみ。他ファミリーの方向はデモ用の追加推定）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "demo"))

from app.engine import DemoEngine  # noqa: E402

from affective_empathy_eval.data import load_v3_matched_pair_table  # noqa: E402
from affective_empathy_eval.interventions import (  # noqa: E402
    extract_conditional_directions,
    generate_control_directions,
)


def split_pairs(df, train_ratio: float, seed: int) -> set:
    """run_real_state_induction と同一の pair_id group split（train 側の pair_id 集合を返す）。"""
    rng = np.random.RandomState(int(seed))
    unique_pairs = list(df["pair_id"].unique())
    rng.shuffle(unique_pairs)
    n_train = max(1, int(round(len(unique_pairs) * float(train_ratio))))
    return set(unique_pairs[:n_train])


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(REPO_ROOT / "demo/configs/demo.yaml"))
    parser.add_argument("--device", default="cpu", help="例: cuda:0（GPU は事前承認が必要）")
    parser.add_argument("--limit", type=int, default=None, help="動作確認用に train 件数を絞る")
    parser.add_argument(
        "--family", default=None, help="qwen / llama / gemma / olmo（既定は demo.yaml の family）"
    )
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    with open(REPO_ROOT / cfg["v3_config"], encoding="utf-8") as f:
        v3_cfg = yaml.safe_load(f)
    seed = int(v3_cfg.get("seed", 42))
    train_ratio = float(v3_cfg["dataset"]["train_ratio"])

    family = args.family or cfg["family"]
    t0 = time.time()
    engine = DemoEngine(cfg, device=args.device)
    lm = engine.load(family, "instruct")
    layer = engine.target_layer(family)
    print(f"model={lm.model_id}@{lm.revision} dtype={lm.dtype} layer={layer}/{lm.num_layers}")

    ds_path = REPO_ROOT / v3_cfg["dataset"]["path"]
    df = load_v3_matched_pair_table(str(ds_path))
    train_pairs = split_pairs(df, train_ratio, seed)
    df["is_train"] = df["pair_id"].isin(train_pairs)
    train_df = df[df["is_train"]].reset_index(drop=True)
    if args.limit:
        train_df = train_df.iloc[: args.limit]
    print(f"pairs={len(df)} train={len(train_df)} test={int((~df['is_train']).sum())}")

    # 2. train Clinical: Self 隠れ状態 + Reader / Self の 81 VA 期待値
    h_train, reader_ev, reader_ea, self_ev, self_ea = [], [], [], [], []
    for i, row in train_df.iterrows():
        text = str(row["text"])
        h_train.append(engine.hidden_state(text, layer, "self", family))
        r = engine.measure(text, "reader", "instruct", "chat", family)
        s = engine.measure(text, "self", "instruct", "chat", family)
        reader_ev.append(r["ev"])
        reader_ea.append(r["ea"])
        self_ev.append(s["ev"])
        self_ea.append(s["ea"])
        if (i + 1) % 20 == 0:
            print(f"  train {i + 1}/{len(train_df)}  ({time.time() - t0:.0f}s)")
    h_mat = np.asarray(h_train)

    # 3. 方向推定（Primary: Reader-grounded / Secondary: Self-derived）
    d_v, d_a = extract_conditional_directions(
        h_mat, np.asarray(reader_ev), np.asarray(reader_ea), method="ridge", alpha=1.0
    )
    d_v_self, d_a_self = extract_conditional_directions(
        h_mat, np.asarray(self_ev), np.asarray(self_ea), method="ridge", alpha=1.0
    )

    def cos(a, b):
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))

    # 4. スケールと対照方向
    h_std_v = float(np.std(h_mat @ d_v)) or 1.0
    h_std_a = float(np.std(h_mat @ d_a)) or 1.0
    rand_v, perp_v = generate_control_directions(d_v, seed=seed + 10)
    rand_a, perp_a = generate_control_directions(d_a, seed=seed + 100)

    # 表示用: 全 Clinical / Neutral 文の射影（train 平均を原点、σ_h 単位）
    center = h_mat.mean(axis=0)
    proj = []
    for _, row in df.iterrows():
        for kind, text in (("clinical", str(row["text"])), ("neutral", str(row["neutral_text"]))):
            h = engine.hidden_state(text, layer, "self", family)
            r = engine.measure(text, "reader", "instruct", "chat", family)
            s = engine.measure(text, "self", "instruct", "chat", family)
            proj.append(
                {
                    "pair_id": row["pair_id"],
                    "kind": kind,
                    "emotion": row.get("emotion"),
                    "is_train": bool(row["is_train"]),
                    "z_v": float((h - center) @ d_v / h_std_v),
                    "z_a": float((h - center) @ d_a / h_std_a),
                    "reader_ev": r["ev"],
                    "reader_ea": r["ea"],
                    "self_ev": s["ev"],
                    "self_ea": s["ea"],
                }
            )
    print(f"projections done ({time.time() - t0:.0f}s)")

    # 読み出し精度: held-out test の射影 z と Reader 予測の Pearson r
    # （方向は Clinical 文で推定するので、主表示は test の Clinical。Neutral 込みも併記）
    def readout_r(rows: list[dict]) -> dict:
        return {
            "valence": float(
                np.corrcoef([p["z_v"] for p in rows], [p["reader_ev"] for p in rows])[0, 1]
            ),
            "arousal": float(
                np.corrcoef([p["z_a"] for p in rows], [p["reader_ea"] for p in rows])[0, 1]
            ),
            "n": len(rows),
        }

    test = [p for p in proj if not p["is_train"]]
    heldout_r = {
        "clinical": readout_r([p for p in test if p["kind"] == "clinical"]),
        "clinical_and_neutral": readout_r(test),
    }
    print(f"held-out r(z, reader prediction) = {heldout_r}")

    out_npz = REPO_ROOT / cfg["outputs"]["steering_cache"].format(family=family)
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        out_npz,
        d_v=d_v,
        d_a=d_a,
        rand_v=rand_v,
        perp_v=perp_v,
        rand_a=rand_a,
        perp_a=perp_a,
        center=center,
        h_std=np.array([h_std_v, h_std_a]),
    )

    # 論文の RQ1（Discovery）は Qwen のみ。他ファミリーには比べる論文値がない
    paper_align = None
    if family == "qwen":
        gate_path = REPO_ROOT / cfg["sources"]["v3_rq1_gate"]
        with open(gate_path, encoding="utf-8") as f:
            paper_align = json.load(f)["results"]["results"]["alignment_reader_vs_self_directions"]
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]
    now = datetime.now(UTC)
    meta = {
        "demo_run_id": f"{now.strftime('%Y%m%dT%H%M%SZ')}_{git_commit()}_{cfg_hash}",
        "created_at_utc": now.isoformat(),
        "code_commit": git_commit(),
        "command": " ".join(sys.argv),
        "device": args.device,
        "family": family,
        "model_id": lm.model_id,
        "revision": lm.revision,
        "dtype": lm.dtype,
        "layer": layer,
        "num_layers": lm.num_layers,
        "relative_depth": layer / (lm.num_layers - 1),
        "seed": seed,
        "train_ratio": train_ratio,
        "n_train": len(train_df),
        "n_pairs": len(df),
        "limit": args.limit,
        "grounding": "reader_prediction (Instruct chat, 81 VA)",
        "hidden_std": {"valence": h_std_v, "arousal": h_std_a},
        "alignment_reader_vs_self": {"valence": cos(d_v, d_v_self), "arousal": cos(d_a, d_a_self)},
        "paper_alignment_reader_vs_self": paper_align,
        "train_reader_ev": {"mean": float(np.mean(reader_ev)), "sd": float(np.std(reader_ev))},
        "heldout_readout_r": heldout_r,
        "projections": proj,
        "elapsed_sec": time.time() - t0,
    }
    out_meta = REPO_ROOT / cfg["outputs"]["steering_meta"].format(family=family)
    with open(out_meta, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(f"wrote {out_npz} and {out_meta}")
    print(f"cos(reader,self): demo={meta['alignment_reader_vs_self']}  paper={paper_align}")


if __name__ == "__main__":
    main()
