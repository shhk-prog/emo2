#!/usr/bin/env python3
"""B2：単一トークン読み取り vs 81 候補同時尤度による G8 主要セル再評価（GPU 用）。

仕様（実装計画書 §3・§7）:
- 対象: qwen1.5b / qwen7b / llama8b × emobank / goemotions
- 介入: single-token-pre_V および single-token-prompt_end での全状態置換（full_replace）
- 比較: (a) 単一トークン数字 1〜9 読み取り（digit_distribution）と (b) 81 候補同時尤度（joint81_expected）
- 事前検査: 自分自身ドナーの恒等性（logit ビット一致）と数字 1〜9 単一トークン性を検証してから実行
- dry-run: --dry-run 指定時は先頭 8 ペアのみで所要時間を実測
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from followup_core.hooks import full_replace
from followup_core.paths import (
    FOLLOWUP_ROOT,
    POST_ICLR_ROOT,
    ensure_post_iclr_imports,
)
from followup_core.readout import (
    digit_distribution,
    joint81_expected,
    verify_single_token_digits,
)
from followup_core.runner import FollowupRun, make_run_id
from followup_core.sites import resolve_site
from followup_core.stats import slope_beta

ensure_post_iclr_imports()
import u0_model
import u0_stats


def _load_g8_pairs(
    dataset: str, phase: str, *, limit: int | None = None
) -> pd.DataFrame:
    data_dir = POST_ICLR_ROOT / "g8" / "data" / f"{dataset}_192"
    df = pd.read_csv(data_dir / "g8_pairs.csv")
    split = json.loads((data_dir / "g8_split.json").read_text(encoding="utf-8"))
    key = "discovery" if phase == "disc" else "confirmation"
    pair_ids = (
        set(split[key]) if isinstance(split[key], list) else set(split[key]["pair_ids"])
    )
    sub = df[df["pair_id"].isin(pair_ids)].copy().reset_index(drop=True)
    if limit is not None and limit > 0:
        sub = sub.head(int(limit)).reset_index(drop=True)
    return sub


def _make_random_donors(n_pairs: int, k: int, seed: int) -> np.ndarray:
    """自分自身を除く k 本のランダムドナー添字行列 (n_pairs, k) を決定的に生成する。"""
    rng = np.random.default_rng(int(seed))
    out = np.zeros((n_pairs, k), dtype=np.int64)
    for i in range(n_pairs):
        pool = [j for j in range(n_pairs) if j != i]
        out[i] = rng.choice(pool, size=min(k, len(pool)), replace=False)
    return out


def run_b2_for_model_dataset(
    model_key: str,
    dataset: str,
    phase: str,
    *,
    device: str,
    out_root: Path,
    dry_run: bool = False,
    seq: int = 1,
    run_id: str | None = None,
) -> Path:
    cfg = yaml.safe_load(
        (FOLLOWUP_ROOT / "b_measurement" / "configs" / "b2_b3_models.yaml").read_text(
            encoding="utf-8"
        )
    )
    b2_cfg = cfg["b2"]
    site = resolve_site(model_key, position="pre_V")
    n_limit = int(b2_cfg["dry_run_n_pairs"]) if dry_run else None
    pairs_df = _load_g8_pairs(dataset, phase, limit=n_limit)

    rid = run_id or make_run_id(
        "B2" + ("dry" if dry_run else ""), model_key, dataset, phase, seq
    )
    t_start = time.perf_counter()

    with FollowupRun(
        out_root,
        rid,
        "B2",
        extra_meta={
            "model_key": model_key,
            "model_id": site.model_id,
            "dataset": dataset,
            "phase": phase,
            "dry_run": dry_run,
        },
    ) as run:
        bundle = u0_model.load_pinned_model(
            site.model_id,
            device=device,
            models_config=str(POST_ICLR_ROOT / "configs" / "models.yaml"),
        )
        # 1) 単一トークン数字 1〜9 検証（不一致なら即停止）
        digit_ids = verify_single_token_digits(bundle.tokenizer)

        numerics = u0_model.Numerics(
            capture_mode="batch_aligned", pad_to=int(b2_cfg["pad_to"])
        )
        engine = u0_model.HFEngine(
            bundle,
            layer=site.single_layer,
            space="va81",
            batch_size=int(b2_cfg["batch_size"]),
            numerics=numerics,
        )

        # 2) 恒等性検査（自分自身ドナーでビット一致）
        sample_text = str(pairs_df.iloc[0]["text_neutral"])
        id_checks: dict[str, Any] = {}
        for pos_name in b2_cfg["positions"]:
            prep_chk = engine.prepare(sample_text, task="self", stage=pos_name)
            h_self = engine.capture_site(
                prep_chk, [site.single_layer], [prep_chk.pos]
            )  # (1, 1, d)
            ro_clean = digit_distribution(
                prep_chk, "V", engine=engine, pad_to=int(b2_cfg["pad_to"])
            )
            ro_self = digit_distribution(
                prep_chk,
                "V",
                engine=engine,
                hooks=[(site.single_layer, [prep_chk.pos], full_replace(h_self[0, 0]))],
                pad_to=int(b2_cfg["pad_to"]),
            )
            max_diff = float(
                np.max(np.abs(ro_clean.digit_logits - ro_self.digit_logits))
            )
            id_checks[pos_name] = {
                "max_logit_abs_diff": max_diff,
                "passed": max_diff == 0.0,
            }
        run.write_json(
            "identity_check.json", {"digit_token_ids": digit_ids, "checks": id_checks}
        )

        donors = _make_random_donors(
            len(pairs_df), int(b2_cfg["k_random_donors"]), int(b2_cfg["seed"])
        )
        summary_rows: list[dict[str, Any]] = []
        detail_rows: list[dict[str, Any]] = []

        for pos_name in b2_cfg["positions"]:
            # 全ペアの clean 状態と clinical 活性を事前捕捉
            preps_neu, preps_cli, h_cli_list = [], [], []
            clean_st_neu, clean_st_cli, clean_j81_neu, clean_j81_cli = [], [], [], []
            nd_clean_list = []

            for _, r in pairs_df.iterrows():
                t_neu = str(r["text_neutral"])
                t_cli = str(r["text_affective"])
                p_neu = engine.prepare(t_neu, task="self", stage=pos_name)
                p_cli = engine.prepare(t_cli, task="self", stage=pos_name)
                h_cli = engine.capture_site(
                    p_cli, [site.single_layer], [p_cli.pos]
                )  # (1, 1, d)

                ro_n = digit_distribution(
                    p_neu, "V", engine=engine, pad_to=int(b2_cfg["pad_to"])
                )
                ro_c = digit_distribution(
                    p_cli, "V", engine=engine, pad_to=int(b2_cfg["pad_to"])
                )
                j_n = joint81_expected(
                    engine,
                    p_neu,
                    layers=[site.single_layer],
                    positions=[p_neu.pos],
                    patch=None,
                )
                j_c = joint81_expected(
                    engine,
                    p_cli,
                    layers=[site.single_layer],
                    positions=[p_cli.pos],
                    patch=None,
                )

                preps_neu.append(p_neu)
                preps_cli.append(p_cli)
                h_cli_list.append(h_cli)
                clean_st_neu.append(ro_n.expected)
                clean_st_cli.append(ro_c.expected)
                nd_clean_list.append(ro_n.non_digit_mass)
                clean_j81_neu.append(j_n.ev)
                clean_j81_cli.append(j_c.ev)

            nat_st = np.asarray(clean_st_cli) - np.asarray(clean_st_neu)
            nat_j81 = np.asarray(clean_j81_cli) - np.asarray(clean_j81_neu)

            # Matched + Random donors
            s_own_st, s_own_j81 = np.zeros(len(pairs_df)), np.zeros(len(pairs_df))
            s_rand_st = np.zeros((len(pairs_df), donors.shape[1]))
            s_rand_j81 = np.zeros((len(pairs_df), donors.shape[1]))
            nd_matched_list = []

            for i in range(len(pairs_df)):
                p_neu = preps_neu[i]
                h_own = h_cli_list[i]
                ro_m = digit_distribution(
                    p_neu,
                    "V",
                    engine=engine,
                    hooks=[(site.single_layer, [p_neu.pos], full_replace(h_own[0, 0]))],
                    pad_to=int(b2_cfg["pad_to"]),
                )
                j_m = joint81_expected(
                    engine,
                    p_neu,
                    layers=[site.single_layer],
                    positions=[p_neu.pos],
                    patch=h_own,
                )
                s_own_st[i] = ro_m.expected - clean_st_neu[i]
                s_own_j81[i] = j_m.ev - clean_j81_neu[i]
                nd_matched_list.append(ro_m.non_digit_mass)

                for k_idx, d_idx in enumerate(donors[i]):
                    h_d = h_cli_list[int(d_idx)]
                    ro_d = digit_distribution(
                        p_neu,
                        "V",
                        engine=engine,
                        hooks=[
                            (site.single_layer, [p_neu.pos], full_replace(h_d[0, 0]))
                        ],
                        pad_to=int(b2_cfg["pad_to"]),
                    )
                    j_d = joint81_expected(
                        engine,
                        p_neu,
                        layers=[site.single_layer],
                        positions=[p_neu.pos],
                        patch=h_d,
                    )
                    s_rand_st[i, k_idx] = ro_d.expected - clean_st_neu[i]
                    s_rand_j81[i, k_idx] = j_d.ev - clean_j81_neu[i]

                detail_rows.append(
                    {
                        "pair_id": pairs_df.iloc[i]["pair_id"],
                        "position": pos_name,
                        "nat_single_token_V": float(nat_st[i]),
                        "shift_own_single_token_V": float(s_own_st[i]),
                        "shift_rand_mean_single_token_V": float(np.mean(s_rand_st[i])),
                        "non_digit_mass_clean": float(nd_clean_list[i]),
                        "non_digit_mass_matched": float(nd_matched_list[i]),
                        "nat_joint81_V": float(nat_j81[i]),
                        "shift_own_joint81_V": float(s_own_j81[i]),
                        "shift_rand_mean_joint81_V": float(np.mean(s_rand_j81[i])),
                    }
                )

            # 統計集計（single_token vs joint81）
            for readout_name, s_own, s_rand, nat in (
                ("single_token_digit", s_own_st, s_rand_st, nat_st),
                ("joint81_mean_ll", s_own_j81, s_rand_j81, nat_j81),
            ):
                b_res = slope_beta(
                    s_own, nat, n_boot=int(b2_cfg["n_boot"]), seed=int(b2_cfg["seed"])
                )
                db_boot = u0_stats.bootstrap_many(
                    {"delta_beta": lambda so, sr, n: u0_stats.delta_beta(so, sr, n)},
                    {"so": s_own, "sr": s_rand, "n": nat},
                    n_boot=int(b2_cfg["n_boot"]),
                    seed=int(b2_cfg["seed"]),
                )["delta_beta"]
                summary_rows.append(
                    {
                        "model": model_key,
                        "dataset": dataset,
                        "phase": phase,
                        "layer": site.single_layer,
                        "position": pos_name,
                        "readout": readout_name,
                        "n_pairs": len(pairs_df),
                        "beta_matched": b_res["point"],
                        "beta_ci_low": b_res["ci_lower"],
                        "beta_ci_high": b_res["ci_upper"],
                        "delta_beta": float(db_boot["estimate"]),
                        "delta_beta_ci_low": float(db_boot["ci_lower"]),
                        "delta_beta_ci_high": float(db_boot["ci_upper"]),
                        "mean_non_digit_mass_clean": float(np.mean(nd_clean_list))
                        if readout_name == "single_token_digit"
                        else np.nan,
                        "mean_non_digit_mass_matched": float(np.mean(nd_matched_list))
                        if readout_name == "single_token_digit"
                        else np.nan,
                    }
                )

        pd.DataFrame(summary_rows).to_csv(
            run.path("b2_single_token_vs_joint81.csv"), index=False
        )
        pd.DataFrame(detail_rows).to_csv(run.path("b2_pair_level.csv"), index=False)
        run.write_json(
            "b2_summary.json",
            {
                "elapsed_sec": round(time.perf_counter() - t_start, 2),
                "n_pairs": len(pairs_df),
                "rows": summary_rows,
            },
        )
        print(f"[B2 OK] {run.out_dir} ({time.perf_counter() - t_start:.1f}s)")
        return run.out_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="B2: Single-token digit vs joint81 re-evaluation of G8"
    )
    parser.add_argument(
        "--model", type=str, required=True, choices=["qwen1.5b", "qwen7b", "llama8b"]
    )
    parser.add_argument(
        "--dataset", type=str, required=True, choices=["emobank", "goemotions"]
    )
    parser.add_argument("--phase", type=str, default="conf", choices=["disc", "conf"])
    parser.add_argument("--device", type=str, default="cuda:0")
    parser.add_argument(
        "--out-root", type=str, default=str(FOLLOWUP_ROOT / "b_measurement" / "results")
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--seq", type=int, default=1)
    parser.add_argument("--run-id", type=str, default=None)
    args = parser.parse_args()

    run_b2_for_model_dataset(
        args.model,
        args.dataset,
        args.phase,
        device=args.device,
        out_root=Path(args.out_root),
        dry_run=args.dry_run,
        seq=args.seq,
        run_id=args.run_id,
    )


if __name__ == "__main__":
    main()
