#!/usr/bin/env python3
"""フル実験（デモ再計算）を事前計算する。論文スクリプトを出力先だけ隔離して動かす（GPU）。

出力は demo/cache/experiments/<experiment>/<model_tag>/<run_id>/ のみ（results/ には書かない）。
既存の実行は消さず、毎回新しい run_id のディレクトリを作る。

例:
    .venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --parallel 6
    .venv/bin/python demo/scripts/run_experiments.py --device cuda:0 \
        --experiments v3_rq1 --families llama
    .venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --limit 6   # 動作確認
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "demo"))

from app.experiments import CATALOG, FAMILIES, ExperimentManager  # noqa: E402

from affective_empathy_eval.models.registry import get_registry  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--device", required=True, help="例: cuda:0（GPU は事前承認が必要）")
    parser.add_argument("--experiments", nargs="+", default=list(CATALOG), choices=list(CATALOG))
    parser.add_argument("--families", nargs="+", default=list(FAMILIES), choices=list(FAMILIES))
    parser.add_argument("--alignments", nargs="+", default=["base", "instruct"])
    parser.add_argument("--parallel", type=int, default=1, help="同時に動かすスクリプト数")
    parser.add_argument("--limit", type=int, default=None, help="動作確認用（V3 は pilot）")
    args = parser.parse_args()

    mgr = ExperimentManager(
        get_registry(model_set="primary_small"),
        device=args.device,
        enabled=True,
        max_parallel=args.parallel,
    )
    for exp in args.experiments:
        for fam in args.families:
            for ali in args.alignments:
                if ali in CATALOG[exp]["alignments"]:
                    job = mgr.submit(exp, fam, ali, limit=args.limit)
                    print(f"queued {job.job_id}", flush=True)

    t0 = time.time()

    def tick(jobs):
        line = []
        for j in jobs:
            st, pr = j.meta["status"], j.progress
            if st == "running" and pr.get("total"):
                line.append(f"{j.experiment}/{j.tag} {pr['done']}/{pr['total']}")
            elif st in ("success", "failed", "cancelled"):
                line.append(f"{j.experiment}/{j.tag} {st}")
        print(f"[{time.time() - t0:6.0f}s] " + " | ".join(line), flush=True)

    mgr.wait(poll=60.0, on_tick=tick)
    tick(mgr.jobs)
    failed = [j for j in mgr.jobs if j.meta["status"] != "success"]
    for j in failed:
        print(f"FAILED {j.job_id}: see {j.run_dir / 'log.txt'}", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
