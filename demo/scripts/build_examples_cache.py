#!/usr/bin/env python3
"""入力例について API 応答を事前計算し、モデル無しでもデモが動くようにする（GPU 推奨）。

サーバと同じ DemoService を通して計算するので、キャッシュ値とライブ値は同じ経路で得られる。
- 計測: 4 ファミリー × 論文で評価したプロンプト条件（81 VA / 729 VAD / 話題統制）
- 介入: ステアリング方向キャッシュがあるファミリーだけ（スライダーの α と α スイープ）
出力は demo/cache/examples.json（上書き前に既存ファイルを .bak_<UTC> に退避する）。
合計尤度の表示（sum_view）はデモ専用（主解析外）で、論文の値ではない。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "demo"))

from app.engine import DemoEngine  # noqa: E402
from app.protocols import PROTOCOLS  # noqa: E402
from app.service import AXES, DemoService, cache_key  # noqa: E402


def slider_alphas(cfg: dict) -> list[float]:
    st = cfg["steering"]
    return sorted({round(float(a), 3) for a in st["protocol_alpha_grid"] + st["demo_sweep_grid"]})


def shrink(obj):
    """JSON を小さくするため浮動小数を有効数字 6 桁に丸める（表示用キャッシュ）。"""
    if isinstance(obj, float):
        return float(f"{obj:.6g}")
    if isinstance(obj, dict):
        return {k: shrink(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shrink(v) for v in obj]
    return obj


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(REPO_ROOT / "demo/configs/demo.yaml"))
    parser.add_argument("--device", default="cpu", help="例: cuda:0（GPU は事前承認が必要）")
    parser.add_argument("--families", nargs="+", default=None)
    parser.add_argument("--skip-steering", action="store_true", help="介入の事前計算を省く")
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    out = cfg["outputs"]
    families = args.families or list(cfg["families"])
    steering = {}
    for fam in families:
        meta_path = REPO_ROOT / out["steering_meta"].format(family=fam)
        if meta_path.exists():
            with open(meta_path, encoding="utf-8") as f:
                steering[fam] = (REPO_ROOT / out["steering_cache"].format(family=fam), json.load(f))

    engine = DemoEngine(cfg, device=args.device)
    svc = DemoService(cfg, engine, steering)

    aipsy = pd.read_csv(REPO_ROOT / cfg["sources"]["aipsy"])
    texts: list[str] = list(cfg["featured_sentences"])
    for pid in cfg["featured_pairs"]:
        rows = aipsy[aipsy["pair_id"] == pid]
        for split in ("clinical", "neutral"):
            texts.append(str(rows[rows["split"] == split]["text"].iloc[0]))
    texts = [svc._text(t) for t in texts]

    t0 = time.time()
    entries: dict[str, object] = {}
    for fam in families:
        for i, text in enumerate(texts):
            for protocol, spec in PROTOCOLS.items():
                for alignment, fmt in spec["conditions"]:
                    key = cache_key(
                        "measure",
                        text=text,
                        alignment=alignment,
                        format=fmt,
                        family=fam,
                        protocol=protocol,
                    )
                    entries[key] = svc.measure(text, alignment, fmt, fam, protocol)
            if fam in svc.steering and not args.skip_steering:
                for axis in AXES:
                    for alpha in slider_alphas(cfg):
                        k = cache_key("steer", text=text, axis=axis, alpha=alpha, family=fam)
                        entries[k] = svc.steer(text, axis, alpha, fam)
                    for grid in ("protocol", "demo"):
                        k = cache_key("sweep", text=text, axis=axis, grid=grid, family=fam)
                        entries[k] = svc.sweep(text, axis, grid, fam)
            print(f"  {fam} {i + 1}/{len(texts)} texts ({time.time() - t0:.0f}s)", flush=True)

    payload = {
        "meta": {
            "created_at_utc": datetime.now(UTC).isoformat(),
            "steering_demo_run_ids": {f: m["demo_run_id"] for f, (_, m) in steering.items()},
            "device": args.device,
            "engine": engine.status(),
            "families": families,
            "n_texts": len(texts),
            "slider_alphas": slider_alphas(cfg),
            "note": "sum_view はデモ専用（主解析外）。論文の主測定はトークン平均の対数尤度。",
        },
        "entries": shrink(entries),
    }
    path = REPO_ROOT / out["examples_cache"]
    if path.exists():
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        shutil.copy2(path, path.with_suffix(f".json.bak_{stamp}"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB, {len(entries)} entries)")


if __name__ == "__main__":
    main()
