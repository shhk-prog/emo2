#!/usr/bin/env python3
"""E1〜E3 の GPU 時間・VRAM の表を出す（CPU のみ）。

推定（既存ログからの外挿）と実測（将来の GPU run）を別の列に出し、全行に ``basis`` を付ける。
実測が空なら「未実測」と出す。推定値を実測値で上書きしない。dry-run・cpu_test は時間を測れないので、
この表の根拠にしない。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1].parent


def build_table(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for it in cfg["items"]:
        measured = it.get("measured")
        rows.append(
            {
                "id": it["id"],
                "experiment": it["experiment"],
                "basis": "estimated_from_logs",
                "estimated_hours_h100": it["hours_h100"],
                "estimated_vram_gb": it["vram_gb"],
                "formula": it["formula"],
                "measured": measured if measured else "未実測",
                "measured_basis": "gpu_run" if measured else None,
            }
        )
    return rows


def render_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| id | 実験 | 区分 | 推定 GPU 時間 (h, H100) | 推定 VRAM (GB) | 実測 |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        h, v = r["estimated_hours_h100"], r["estimated_vram_gb"]
        lines.append(
            f"| {r['id']} | {r['experiment']} | {r['basis']} | {h[0]}〜{h[1]} | "
            f"{v[0]}〜{v[1]} | {r['measured']} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_resources.yaml")
    ap.add_argument("--format", choices=["json", "markdown"], default="markdown")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    rows = build_table(cfg)
    print(
        json.dumps(rows, ensure_ascii=False, indent=2)
        if args.format == "json"
        else render_markdown(rows)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
