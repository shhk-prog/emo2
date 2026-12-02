#!/usr/bin/env python3
"""E1: 新規刺激集合の取り込み検査と、較正用・評価用の分割（CPU のみ。GPU・モデルは使わない）。

新刺激集合は、いずれの GPU run より前に確定する（U4）。確定 = このスクリプトが出す ID ファイルの
SHA-256 を `docs/decision_log.md` に `FUTURE_STIMULI_FROZEN` の行で登録すること（著者が行う）。
独立性（②較正・評価の分離、③少なくとも一方が既存 192 ペアと独立、⑤出所の記録）を検査し、
満たさなければ
確証的な判定を禁止する（e1_gate_calibration が `confirmatory: false` に固定する）。

入力 CSV の列: pair_id, text_neu, text_aff, emotion、任意で role（calibration / evaluation）。
出所の記録（JSON）: creator, created_on, method, derived_from_existing, text_sha256。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from affective_empathy_eval.future_prereg import (  # noqa: E402
    PreregError,
    assert_source_allowed,
    check_independence,
    sha256_file,
)
from affective_empathy_eval.future_runs import FutureRun, output_root_for  # noqa: E402

REQUIRED_COLUMNS = ("pair_id", "text_neu", "text_aff", "emotion")


def read_pairs(path: str | Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise PreregError(f"空の刺激ファイル: {path}")
    missing = [c for c in REQUIRED_COLUMNS if c not in rows[0]]
    if missing:
        raise PreregError(f"刺激ファイルに必要な列がない: {missing}")
    ids = [r["pair_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise PreregError("pair_id が重複している")
    return rows


def read_existing(path: str | Path) -> list[dict[str, str]]:
    """既存の AIPsy（192 ペアを含む）の pair_id と本文。"""
    with open(path, newline="", encoding="utf-8") as f:
        return [{"pair_id": str(r["pair_id"]), "text": r["text"]} for r in csv.DictReader(f)]


def split_pairs(
    rows: list[dict[str, str]], seed: int = 42, calib_fraction: float = 0.5
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """role 列があればそれに従い、なければ seed 固定で pair 単位に分ける。"""
    if all(r.get("role") in ("calibration", "evaluation") for r in rows):
        return (
            [r for r in rows if r["role"] == "calibration"],
            [r for r in rows if r["role"] == "evaluation"],
        )
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(rows))
    k = int(round(len(rows) * calib_fraction))
    cal = [rows[i] for i in sorted(idx[:k])]
    ev = [rows[i] for i in sorted(idx[k:])]
    return cal, ev


def as_text_records(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    out = []
    for r in rows:
        out.append({"pair_id": r["pair_id"], "text": r["text_neu"]})
        out.append({"pair_id": r["pair_id"], "text": r["text_aff"]})
    return out


def ids_file_bytes(cal: list[dict[str, str]], ev: list[dict[str, str]]) -> bytes:
    """確定する ID ファイル（pair_id と本文の SHA-256。ハッシュを決定ログに登録する）。"""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["role", "pair_id", "text_neu_sha256", "text_aff_sha256"])
    for role, rs in (("calibration", cal), ("evaluation", ev)):
        for r in sorted(rs, key=lambda x: x["pair_id"]):
            w.writerow(
                [
                    role,
                    r["pair_id"],
                    hashlib.sha256(r["text_neu"].encode()).hexdigest(),
                    hashlib.sha256(r["text_aff"].encode()).hexdigest(),
                ]
            )
    return buf.getvalue().encode()


def run_split(
    rows: list[dict[str, str]],
    existing: list[dict[str, str]],
    provenance: dict[str, Any] | None,
    *,
    seed: int = 42,
    shingle_n: int = 5,
    jaccard_ge: float = 0.5,
) -> dict[str, Any]:
    cal, ev = split_pairs(rows, seed=seed)
    indep = check_independence(
        as_text_records(cal),
        as_text_records(ev),
        existing,
        provenance=provenance,
        shingle_n=shingle_n,
        jaccard_ge=jaccard_ge,
    )
    return {
        "calibration": cal,
        "evaluation": ev,
        "independence": indep,
        "ids_bytes": ids_file_bytes(cal, ev),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e1_positive_control.yaml")
    ap.add_argument("--stimuli-csv", required=True)
    ap.add_argument("--provenance-json", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--run-kind", default="cpu_analysis", choices=["cpu_test", "cpu_analysis"])
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    st, exp = cfg["spec"]["stimuli"], cfg["experiment"]
    assert_source_allowed(args.stimuli_csv, {"license_confirmed": False})
    rows = read_pairs(args.stimuli_csv)
    prov = json.loads(Path(args.provenance_json).read_text(encoding="utf-8"))
    prov_ok = prov.get("text_sha256") == sha256_file(args.stimuli_csv)
    existing = read_existing(st["existing_pairs_path"])
    res = run_split(
        rows,
        existing,
        prov,
        shingle_n=st["near_duplicate"]["shingle_n"],
        jaccard_ge=st["near_duplicate"]["jaccard_ge"],
    )
    res["independence"]["provenance_hash_matches_file"] = prov_ok
    if not prov_ok:
        res["independence"]["independent"] = False
    root = output_root_for(exp, args.run_kind)
    run = FutureRun(
        root,
        "e1_stimulus_split",
        args.run_id,
        experiment_id="e1",
        run_kind=args.run_kind,
        inputs=[args.stimuli_csv, args.provenance_json],
    )
    run.start(
        spec_hash=hashlib.sha256(Path(args.config).read_bytes()).hexdigest(),
        protect_roots=exp["protect_roots"],
        code_files=[__file__],
        upstream_api=cfg["spec"]["upstream_api"],
        repo_root=ROOT,
    )
    try:
        run.write_bytes("ids.csv", res["ids_bytes"])
        run.write_json("independence.json", res["independence"])
        run.finish("completed", summary={"independent": res["independence"]["independent"]})
    except Exception:
        run.finish("failed")
        raise
    print(
        json.dumps(
            {"independent": res["independence"]["independent"], "out": str(run.out_dir)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
