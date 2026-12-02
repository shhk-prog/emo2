#!/usr/bin/env python3
"""G1 環境差検証の 3 者比較: 主解析 / G1 本番（既存）/ 別 GPU での再採点（追加実験）。CPU のみ。

同じ刺激 ID・同じ課題について、次の 3 つの組を比べる:
  new_vs_g1       追加実験と G1 本番（実行環境だけが違う。ビット一致が期待される比較）
  new_vs_primary  追加実験と主解析
  g1_vs_primary   G1 本番と主解析（既知の不一致）
各組で、期待値（V/A/D）の最大絶対差、最頻値の一致、`raw_scores.npz` の summed LL のビット一致
（追加実験と G1 本番のみ。主解析は summed LL を保存していない）を群別・課題別に集計する。

判定は docs/decision_log.md に事前記録した基準を機械的に適用するだけで、基準は変更しない。
出力は results/rebuttal/g1_env_check/<run_id>/（新規。既存の結果は読むだけ）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import BEHAVIORAL_TASKS  # noqa: E402

from affective_empathy_eval.reanalysis import ReanalysisRun, resolve  # noqa: E402

TASK_KEYS = dict(zip(BEHAVIORAL_TASKS, "wrs", strict=True))
EPS_E = 1e-6  # 当初基準と同じ「期待値が動いた」判定（変更しない）
PAIRS = ("new_vs_g1", "new_vs_primary", "g1_vs_primary")


def parse_ids_file(path: str | Path) -> tuple[list[str], dict[str, str]]:
    """ID ファイルから ID と群（行末コメントの最初の語）を読む。"""
    ids: list[str] = []
    group: dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        body, _, comment = line.partition("#")
        sid = body.strip()
        if sid:
            ids.append(sid)
            group[sid] = comment.strip().split()[0] if comment.strip() else "ungrouped"
    return ids, group


def _cols(df: pd.DataFrame, k: str) -> tuple[np.ndarray, np.ndarray]:
    e = np.stack([df[f"{k}_e{x}"].to_numpy(float) for x in "vad"], axis=1)
    g = np.stack([df[f"{k}_g{x}"].to_numpy(int) for x in "vad"], axis=1)
    return e, g


def compare_runs(
    ids: list[str],
    group: dict[str, str],
    primary: pd.DataFrame,
    g1: pd.DataFrame,
    g1_sum_ll: dict[str, np.ndarray],
    new: pd.DataFrame,
    new_sum_ll: dict[str, np.ndarray],
) -> pd.DataFrame:
    """刺激×課題ごとの行を返す。sum_ll は {stimulus_id: (3, 729)}。"""
    frames = {}
    for name, df in (("primary", primary), ("g1", g1), ("new", new)):
        d = df.set_index(df["id"].astype(str))
        missing = [i for i in ids if i not in d.index]
        if missing:
            raise ValueError(f"{name} に刺激 ID が無い: {missing}")
        if d.index.duplicated().any():
            raise ValueError(f"{name} の id が重複")
        frames[name] = d.loc[ids]
    rows = []
    for t, task in enumerate(BEHAVIORAL_TASKS):
        k = TASK_KEYS[task]
        data = {n: _cols(f, k) for n, f in frames.items()}
        for i, sid in enumerate(ids):
            row = {"id": sid, "group": group.get(sid, "ungrouped"), "task": task}
            for pair in PAIRS:
                a, b = pair.split("_vs_")
                ea, ga = data[a][0][i], data[a][1][i]
                eb, gb = data[b][0][i], data[b][1][i]
                row[f"{pair}_max_abs_dE"] = float(np.max(np.abs(ea - eb)))
                row[f"{pair}_E_changed"] = bool(np.max(np.abs(ea - eb)) > EPS_E)
                row[f"{pair}_mode_equal"] = bool((ga == gb).all())
            s_new, s_g1 = new_sum_ll[sid][t], g1_sum_ll[sid][t]
            row["new_vs_g1_sumLL_bit_identical"] = bool(np.array_equal(s_new, s_g1))
            row["new_vs_g1_sumLL_max_abs_diff"] = float(
                np.max(np.abs(s_new.astype(float) - s_g1.astype(float)))
            )
            rows.append(row)
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> dict:
    """事前記録の基準に沿った集計。判定語は決定ログの O1/O2/O2a と同じ定義。"""
    out: dict = {"n_pairs": int(len(df)), "n_stimuli": int(df["id"].nunique())}
    for pair in PAIRS:
        out[pair] = {
            "E_changed_pairs": int(df[f"{pair}_E_changed"].sum()),
            "mode_unequal_pairs": int((~df[f"{pair}_mode_equal"]).sum()),
            "max_abs_dE": float(df[f"{pair}_max_abs_dE"].max()),
            "by_group_E_changed": {
                g: int(s[f"{pair}_E_changed"].sum()) for g, s in df.groupby("group")
            },
            "by_task_E_changed": {
                t: int(s[f"{pair}_E_changed"].sum()) for t, s in df.groupby("task")
            },
        }
    out["new_vs_g1"]["sumLL_not_bit_identical_pairs"] = int(
        (~df["new_vs_g1_sumLL_bit_identical"]).sum()
    )
    out["new_vs_g1"]["sumLL_max_abs_diff"] = float(df["new_vs_g1_sumLL_max_abs_diff"].max())
    # 新規と主解析で、G1 と主解析が食い違った組が再び一致するか
    gp = df["g1_vs_primary_E_changed"]
    out["new_matches_primary_where_g1_differs"] = {
        "n_g1_vs_primary_changed_pairs": int(gp.sum()),
        "of_which_new_vs_primary_unchanged": int((gp & ~df["new_vs_primary_E_changed"]).sum()),
    }
    changed_new_g1 = int((~df["new_vs_g1_sumLL_bit_identical"]).sum())
    c_pairs = df[df["group"] == "C_stable_ctrl"]
    non_c_changed = int(
        (~df[df["group"] != "C_stable_ctrl"]["new_vs_g1_sumLL_bit_identical"]).sum()
    )
    c_changed = int((~c_pairs["new_vs_g1_sumLL_bit_identical"]).sum())
    if changed_new_g1 == 0:
        verdict = "O1"
    elif c_changed == 0 and non_c_changed > 0:
        verdict = "O2a"
    else:
        verdict = "O2"
    out["verdict"] = verdict
    out["verdict_inputs"] = {
        "pairs_not_bit_identical_new_vs_g1": changed_new_g1,
        "in_C_stable_ctrl": c_changed,
        "outside_C": non_c_changed,
    }
    return out


def load_npz_sum_ll(path: Path) -> dict[str, np.ndarray]:
    z = np.load(path, allow_pickle=False)
    return {str(i): z["sum_log_likelihood"][n] for n, i in enumerate(z["stimulus_id"])}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids-file", default="configs/rebuttal_g1_env_check_ids.txt")
    ap.add_argument(
        "--primary-csv",
        default="behavioral/results/raw/aipsy_4split/behavioral_aipsy_qwen_base_4split.csv",
    )
    ap.add_argument("--g1-run", default="results/rebuttal/g1_scoring/g1_beh_qwen_base_001")
    ap.add_argument("--check-run", required=True, help="追加実験の run ディレクトリ")
    ap.add_argument("--model-tag", default="qwen_base")
    ap.add_argument("--output-root", default="results/rebuttal")
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args(argv)

    ids, group = parse_ids_file(resolve(args.ids_file))
    sub = f"behavioral/{args.model_tag}"
    csv_name = f"behavioral_aipsy_{args.model_tag}_4split.csv"
    g1_dir, new_dir = resolve(args.g1_run) / sub, resolve(args.check_run) / sub
    primary = pd.read_csv(resolve(args.primary_csv))
    g1 = pd.read_csv(g1_dir / csv_name)
    new = pd.read_csv(new_dir / csv_name)
    df = compare_runs(
        ids,
        group,
        primary,
        g1,
        load_npz_sum_ll(g1_dir / "raw_scores.npz"),
        new,
        load_npz_sum_ll(new_dir / "raw_scores.npz"),
    )
    summary = summarize(df)
    with ReanalysisRun.start(
        "g1_env_check", args.ids_file, "n/a", args.output_root, run_id=args.run_id
    ) as run:
        for p in (
            resolve(args.ids_file),
            resolve(args.primary_csv),
            g1_dir / csv_name,
            g1_dir / "raw_scores.npz",
            new_dir / csv_name,
            new_dir / "raw_scores.npz",
        ):
            run.register_input(p)
        run.write_csv("pairs.csv", df)
        run.write_json("summary.json", summary)
        manifest = run.finish()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"[G1 env] 出力: {run.out_dir}\n[G1 env] manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
