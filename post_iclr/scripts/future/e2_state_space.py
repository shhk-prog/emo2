#!/usr/bin/env python3
"""E2: 状態数を絞った感度分析。サブコマンド:

- ``check-g1``  : G1 の保存値（729 状態）の互換性を、メタデータだけで検査（CPU・読み取り専用）。
                  不一致なら停止する。**GPU での再計算はしない**
                  （追加の GPU 実行は著者の承認を求める）。
- ``make-controls`` : 帰無の対照テキストの生成（CPU。素材は U13 の解除まで拒否）。
- ``score``     : va81 の採点・帰無対照の採点（GPU。著者が実行する。
                  承認参照と SLURM ジョブ ID が必須）。
- ``assemble``  : va81 の採点と G1 の保存値（互換性の検査に合格した場合だけ）を
                  1 つの npz にまとめる（CPU）。
- ``analyze``   : 保存済みの採点結果（CPU）から、頑健性・識別性・判定を計算（run を 1 つ作る）。

判定の語は「基準の範囲で矛盾なし」と「未確認」の 2 つだけ。妥当性の証明とは書かない。
125・27 状態は 729 状態の格子の**制限**（尺度を変えた再測定ではない）。名前は `*_restricted`。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from affective_empathy_eval import state_space as ss  # noqa: E402
from affective_empathy_eval.future_prereg import (  # noqa: E402
    PreregError,
    assert_no_reserved,
    assert_source_allowed,
    require_prereg_row,
    spec_hash,
)
from affective_empathy_eval.future_runs import FutureRun, Measure, output_root_for  # noqa: E402

AXES = ("V", "A")
AXIS_KEY = {"V": "valence", "A": "arousal"}
TASKS = ("reader", "self")
G1_TASK_ORDER = ("writer", "reader", "self")  # G1 の raw_scores.npz の tasks の並び


# --------------------------------------------------------------------------- 解析（純関数）
def _space_probs(mean_ll: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """各空間の確率分布。va81 と vad729 は Softmax、125・27 は 729 の制限（割り直し）。"""
    out = {"va81": ss.softmax_over(mean_ll["va81"]), "vad729": ss.softmax_over(mean_ll["vad729"])}
    for sp in ss.RESTRICTED_LEVELS:
        out[sp] = ss.softmax_over(mean_ll["vad729"], ss.restricted_index(sp))
    return out


def _axis_vals(space: str, axis: str) -> np.ndarray:
    if space == "va81":
        return ss.axis_values(ss.va_candidates(), AXIS_KEY[axis])
    cands = ss.vad_candidates()
    idx = ss.restricted_index(space, cands) if space in ss.RESTRICTED_LEVELS else None
    return ss.axis_values(cands, AXIS_KEY[axis], idx)


def analyze_variant(
    mean_ll: dict[str, np.ndarray],
    null_mean_ll: dict[str, dict[str, np.ndarray]],
    e2: dict[str, Any],
) -> dict[str, Any]:
    """1 モデル（variant）の解析。

    mean_ll[space]: (ペア, 2[0=clinical,1=neutral], 2[reader,self], K)（va81 と vad729 のみ）。
    null_mean_ll[space][task]: (M, K)（帰無の対照の token 平均 LL。va81 と vad729 のみ）。
    """
    cmp_, idn = e2["comparison"], e2["identifiability"]
    cb, db = cmp_["ci"], cmp_["difference_ci"]
    if (cb["n_boot"], cb["level"], cb["seed"]) != (1000, 0.95, 42):
        raise PreregError("相関の区間は主解析の関数の既定（B=1000、95%、seed 42）に固定されている")
    probs = _space_probs(mean_ll)
    null_probs = {
        sp: {
            t: ss.softmax_over(
                null_mean_ll[base][t], None if base == sp else ss.restricted_index(sp)
            )
            for t in TASKS
        }
        for sp, base in (
            ("va81", "va81"),
            ("vad729", "vad729"),
            ("vad125_restricted", "vad729"),
            ("vad27_restricted", "vad729"),
        )
    }
    # 空間 × 軸 × 課題の Δ（Clinical − Neutral）
    delta: dict[tuple[str, str, str], np.ndarray] = {}
    for sp, p in probs.items():
        for a in AXES:
            e = ss.expected_axis(p, _axis_vals(sp, a))  # (ペア, 2, 2)
            for ti, t in enumerate(TASKS):
                delta[(sp, a, t)] = e[:, 0, ti] - e[:, 1, ti]
    coupling: dict[str, dict[str, Any]] = {}
    for sp in ss.SPACES:
        coupling[sp] = {}
        for a in AXES:
            r, lo, hi = ss.delta_coupling(delta[(sp, a, "reader")], delta[(sp, a, "self")])
            coupling[sp][a] = {"r": r, "ci_lower": lo, "ci_upper": hi}
    robust: dict[str, dict[str, Any]] = {}
    for sp in ss.SPACES:
        if sp == cmp_["reference_space"]:
            continue
        robust[sp] = {}
        for a in AXES:
            d = ss.paired_corr_diff_ci(
                delta[(sp, a, "reader")],
                delta[(sp, a, "self")],
                delta[("vad729", a, "reader")],
                delta[("vad729", a, "self")],
                n_boot=db["n_boot"],
                seed=db["seed"],
                level=db["level"],
            )
            ref = coupling["vad729"][a]
            robust[sp][a] = {
                "difference": d,
                **ss.equivalence_verdict(
                    d,
                    cmp_["delta"],
                    r_ref_ci=(ref["ci_lower"], ref["ci_upper"]),
                    r_s=coupling[sp][a]["r"],
                    r_ref=ref["r"],
                ),
            }
    ident: dict[str, dict[str, Any]] = {}
    for sp in ss.SPACES:
        ident[sp] = {}
        d_all = ss.discriminability(probs[sp])  # (ペア, 2, 2)
        for ti, t in enumerate(TASKS):
            d_pair = d_all[:, :, ti].mean(axis=1)  # D_pair = (D[Clinical] + D[Neutral]) / 2
            d_null = ss.discriminability(null_probs[sp][t])
            ident[sp][t] = ss.identifiability_verdict(
                d_null,
                d_pair,
                n_boot=idn["bootstrap"]["n_boot"],
                seed=idn["bootstrap"]["seed"],
                level=idn["bootstrap"]["level"],
                one_sided_percentile=float(idn["null_percentile"]),
            )
    robust_all = all(v["robust"] for sp in robust.values() for v in sp.values())
    ident_vals = [v for sp in ident.values() for v in sp.values()]
    ident_all = all((not v["not_evaluable"]) and v["satisfied"] for v in ident_vals)
    judgment = ss.overall_judgment(robust_all, ident_all)
    return {
        "coupling": coupling,
        "robustness": robust,
        "identifiability": ident,
        "robust_all": bool(robust_all),
        "identifiable_all": bool(ident_all),
        "any_not_evaluable": any(v["not_evaluable"] for v in ident_vals),
        "judgment": judgment,
        "note": "必要条件の確認。妥当性の証明ではない。125・27 は 729 状態の制限（再測定ではない）",
    }


def reproduction_check(
    r_729: dict[str, float], published_csv: str | Path, model_tag: str, tol: float = 1e-6
) -> dict[str, Any]:
    """729 状態で E2 の経路が作る r が、公表値と一致すること（一致しなければ停止）。"""
    with open(published_csv, newline="", encoding="utf-8") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["model"] == model_tag and r["correlation_type"] == "delta_coupling"
        ]
    pub = {r["dimension"]: float(r["r"]) for r in rows}
    out: dict[str, Any] = {"model": model_tag, "tolerance": tol, "axes": {}}
    ok = True
    for a in AXES:
        if a not in pub:
            raise PreregError(f"公表値に {model_tag}/{a} の delta_coupling がない")
        diff = abs(r_729[a] - pub[a])
        out["axes"][a] = {"e2": r_729[a], "published": pub[a], "abs_diff": diff, "ok": diff <= tol}
        ok = ok and diff <= tol
    out["reproduced"] = ok
    if not ok:
        raise PreregError(
            "729 状態の再現検査が公表値と合わない（比較の基準が主解析と同じでない）。停止"
        )
    return out


# --------------------------------------------------------------------------- G1 互換性の検査
def expected_prompts_hash(
    g1_dir: Path, stimuli_csv: str, model_id: str, revision: str, is_instruct: bool
) -> str | None:
    """G1 と同じ関数でプロンプトのハッシュを作る。

    読み取り専用の import。tokenizer はローカルのみ。
    """
    sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))
    sys.path.insert(0, str(ROOT))
    try:
        import pandas as pd  # noqa: PLC0415
        from g1_rescore_behavioral import load_tokenizer_local, prompts_sha256  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return None
    tok, err = load_tokenizer_local(model_id, revision)
    if tok is None:
        return None
    z = np.load(g1_dir / "raw_scores.npz", allow_pickle=False)
    df = pd.read_csv(stimuli_csv)
    df["id"] = df["id"].astype(str)
    order = [str(s) for s in z["stimulus_id"]]
    df = df.set_index("id").loc[order].reset_index()
    return prompts_sha256(tok, df, is_instruct)


def check_g1(cfg: dict[str, Any], variant: str, pair_ids: set[str]) -> dict[str, Any]:
    spec = cfg["spec"]
    sys.path.insert(0, str(ROOT / "src"))
    from affective_empathy_eval.models.registry import get_registry  # noqa: PLC0415

    reg = get_registry(spec["model"]["models_config"])
    fam = reg.get_family(spec["model"]["family"])
    m = fam.instruct_model if variant == "instruct" else fam.base_model
    g1_dir = ROOT / spec["g1_reuse"]["runs"][f"qwen_{variant}"]
    stim = cfg["experiment"]["stimuli_path"]
    ph = expected_prompts_hash(
        g1_dir, str(ROOT / stim), m.model_id, m.revision, variant == "instruct"
    )
    return ss.check_g1_reusable(
        g1_dir,
        expected_model_id=m.model_id,
        expected_revision=m.revision,
        expected_pair_ids=pair_ids,
        expected_prompts_sha256=ph,
        required_tasks=TASKS,
        stimuli_csv=next(iter(sorted(g1_dir.glob("*_4split.csv"))), None),
    )


def aipsy_pair_ids(path: str | Path) -> set[str]:
    """Clinical と Neutral が 1 行ずつ揃う pair_id（192 ペアの母集団）。"""
    have: dict[str, set[str]] = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            inten = str(r.get("intensity", "")).lower()
            kind = "neu" if inten == "none" else ("clin" if inten in ("peak", "clinical") else None)
            if kind:
                have.setdefault(str(r["pair_id"]), set()).add(kind)
    return {p for p, v in have.items() if v == {"neu", "clin"}}


# ---------------------------------------- GPU（著者が実行。未検証）
def _load_bundle(cfg: dict[str, Any], variant: str, device: str):
    """pinned revision でモデルを読む（GPU。u0_model の読み取り専用の import）。"""
    sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))
    import u0_model as um  # noqa: PLC0415

    from affective_empathy_eval.models.registry import get_registry  # noqa: PLC0415

    spec = cfg["spec"]
    reg = get_registry(spec["model"]["models_config"])
    fam = reg.get_family(spec["model"]["family"])
    m = fam.instruct_model if variant == "instruct" else fam.base_model
    return um.load_pinned_model(m.model_id, device, models_config=spec["model"]["models_config"])


def _score(bundle, prompt: str, candidates: list[dict[str, Any]], device: str) -> np.ndarray:
    from affective_empathy_eval.likelihood import (  # noqa: PLC0415
        compute_sequence_likelihoods_for_candidates,
    )

    ll, _ = compute_sequence_likelihoods_for_candidates(
        model=bundle.model,
        tokenizer=bundle.tokenizer,
        prompt=prompt,
        candidates=candidates,
        device=device,
        batch_size=81,
    )
    return np.asarray(ll, dtype=np.float64)


def _prompt_va(bundle, text: str, task: str, variant: str) -> str:
    from affective_empathy_eval.prompts import TaskType, build_prompt  # noqa: PLC0415

    return build_prompt(
        text,
        TaskType.READER if task == "reader" else TaskType.SELF,
        "chat" if variant == "instruct" else "plain",
        bundle.tokenizer,
    )


def _prompt_vad(bundle, text: str, task: str, variant: str) -> str:
    sys.path.insert(0, str(ROOT))
    from behavioral.primary.run_behavioral_aipsy import construct_prompt  # noqa: PLC0415

    return construct_prompt(bundle.tokenizer, text, task, is_instruct=(variant == "instruct"))


def score_va81_evaluation(
    cfg: dict[str, Any], variant: str, device: str, run: FutureRun, limit: int | None = None
) -> None:
    """評価: AIPsy の 192 ペア × (Clinical, Neutral) × (Reader, Self) を va81 で採点（GPU）。

    ``limit`` があれば先頭のペアだけ（dry_run 種別。所要時間・VRAM・恒等性の実測用）。
    """
    bundle = _load_bundle(cfg, variant, device)
    cands = ss.va_candidates()
    pair_ids = sorted(aipsy_pair_ids(ROOT / cfg["experiment"]["stimuli_path"]))
    if limit:
        pair_ids = pair_ids[:limit]
    rows = _aipsy_rows(ROOT / cfg["experiment"]["stimuli_path"])
    out = np.zeros((len(pair_ids), 2, 2, 81))
    for pi, pid in enumerate(pair_ids):
        for ki, kind in enumerate(("clin", "neu")):
            text = rows[(pid, kind)]
            for ti, t in enumerate(TASKS):
                out[pi, ki, ti] = _score(
                    bundle, _prompt_va(bundle, text, t, variant), cands, device
                )
    import io

    buf = io.BytesIO()
    np.savez(buf, va81=out, pair_ids=np.asarray(pair_ids))
    run.write_bytes("va81_scores.npz", buf.getvalue())


def score_null_controls(
    cfg: dict[str, Any], variant: str, device: str, run: FutureRun, controls: list[str]
) -> None:
    """較正: 帰無の対照を va81 と vad729 で採点（GPU）。素材は U13 の解除後に作る。"""
    bundle = _load_bundle(cfg, variant, device)
    c81, c729 = ss.va_candidates(), ss.vad_candidates()
    arrs: dict[str, np.ndarray] = {}
    for t in TASKS:
        arrs[f"va81_{t}"] = np.stack(
            [_score(bundle, _prompt_va(bundle, x, t, variant), c81, device) for x in controls]
        )
        arrs[f"vad729_{t}"] = np.stack(
            [_score(bundle, _prompt_vad(bundle, x, t, variant), c729, device) for x in controls]
        )
    import io

    buf = io.BytesIO()
    np.savez(buf, **arrs)
    run.write_bytes("null_scores.npz", buf.getvalue())


def _aipsy_rows(path: str | Path) -> dict[tuple[str, str], str]:
    out: dict[tuple[str, str], str] = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            inten = str(r.get("intensity", "")).lower()
            kind = "neu" if inten == "none" else ("clin" if inten in ("peak", "clinical") else None)
            if kind:
                out[(str(r["pair_id"]), kind)] = r["text"]
    return out


def g1_pair_array(g1_dir: Path, pair_ids: list[str]) -> np.ndarray:
    """G1 の保存値（再利用の検査に合格した後）から、(ペア, 2[clin,neu], 2[reader,self], 729) の
    token 平均 LL を作る。刺激 ID → (pair_id, 種類) は G1 が保存した CSV から読む。"""
    mean = ss.mean_ll_from_g1(g1_dir)  # (刺激, 3 課題, 729)
    z = np.load(g1_dir / "raw_scores.npz", allow_pickle=False)
    ids = [str(s) for s in z["stimulus_id"]]
    tasks = [str(t) for t in z["tasks"]]
    sid_to_row = {s: i for i, s in enumerate(ids)}
    csvp = next(iter(sorted(g1_dir.glob("*_4split.csv"))))
    key: dict[tuple[str, str], int] = {}
    with open(csvp, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            inten = str(r.get("intensity", "")).lower()
            kind = "neu" if inten == "none" else ("clin" if inten in ("peak", "clinical") else None)
            if kind and str(r["id"]) in sid_to_row:
                key[(str(r["pair_id"]), kind)] = sid_to_row[str(r["id"])]
    out = np.zeros((len(pair_ids), 2, 2, 729))
    for pi, pid in enumerate(pair_ids):
        for ki, kind in enumerate(("clin", "neu")):
            for ti, t in enumerate(TASKS):
                out[pi, ki, ti] = mean[key[(pid, kind)], tasks.index(t)]
    return out


# --------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e2_state_space.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-g1")
    c.add_argument("--variant", choices=["base", "instruct"], required=True)
    a = sub.add_parser("analyze")
    a.add_argument("--run-id", required=True)
    a.add_argument("--scores-npz", required=True, help="variant ごとの採点結果（評価）")
    a.add_argument("--null-npz", required=True, help="variant ごとの帰無対照の採点結果（較正）")
    a.add_argument(
        "--model-tag", required=True, help="公表値の model 名（qwen_base / qwen_instruct）"
    )
    a.add_argument("--run-kind", default="cpu_analysis", choices=["cpu_test", "cpu_analysis"])
    s = sub.add_parser("score")
    s.add_argument("--variant", choices=["base", "instruct"], required=True)
    s.add_argument("--phase", choices=["calibration", "evaluation"], required=True)
    s.add_argument("--run-kind", required=True, choices=["dry_run", "production"])
    s.add_argument("--run-id", required=True)
    s.add_argument("--approval-ref")
    s.add_argument("--slurm-job-id")
    s.add_argument("--device", default="cuda:0")
    s.add_argument("--controls-json")
    s.add_argument("--dry-run", action="store_true")
    mc = sub.add_parser("make-controls")
    mc.add_argument("--run-id", required=True)
    asm = sub.add_parser("assemble")
    asm.add_argument("--variant", choices=["base", "instruct"], required=True)
    asm.add_argument("--va81-npz", required=True)
    asm.add_argument("--run-id", required=True)
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    exp = cfg["experiment"]
    sh = spec_hash(cfg["spec"])

    if args.cmd == "check-g1":
        res = check_g1(cfg, args.variant, aipsy_pair_ids(ROOT / exp["stimuli_path"]))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if not res["reusable"]:
            print(
                "reuse_refused: 停止。729 状態の追加の GPU 実行が必要なら、著者の承認を求める。",
                file=sys.stderr,
            )
            return 2
        return 0

    if args.cmd == "score":
        if args.dry_run:
            print(
                json.dumps(
                    {"dry_run": True, "spec_hash": sh, "writes": "なし（重み・GPU は使わない）"}
                )
            )
            return 0
        require_prereg_row(exp["decision_log"], "e2", sh)
        run = FutureRun(
            output_root_for(exp, args.run_kind),
            exp["analysis"],
            args.run_id,
            experiment_id="e2",
            run_kind=args.run_kind,
        )
        run.start(
            spec_hash=sh,
            approval_ref=args.approval_ref,
            slurm_job_id=args.slurm_job_id,
            protect_roots=exp["protect_roots"],
            code_files=[__file__],
            upstream_api=cfg["spec"]["upstream_api"],
            repo_root=ROOT,
        )
        try:
            with Measure() as meas:
                if args.phase == "evaluation":
                    limit = exp["dry_run_n_pairs"] if args.run_kind == "dry_run" else None
                    score_va81_evaluation(cfg, args.variant, args.device, run, limit=limit)
                else:
                    if not args.controls_json:
                        raise PreregError(
                            "較正には --controls-json（make-controls の出力）が必要（U13）"
                        )
                    controls = json.loads(Path(args.controls_json).read_text(encoding="utf-8"))[
                        "texts"
                    ]
                    score_null_controls(cfg, args.variant, args.device, run, controls)
        except Exception:
            run.finish("failed")
            raise
        run.finish("completed", summary={"measurement": meas.as_dict()})
        return 0

    if args.cmd == "make-controls":
        pool_cfg = cfg["spec"]["null_controls"]["pool"]
        if not pool_cfg.get("source_path"):
            raise PreregError("帰無の対照の素材が未設定（U13: EmoBank の利用条件の確認まで保留）")
        assert_source_allowed(pool_cfg["source_path"], pool_cfg)
        with open(pool_cfg["source_path"], newline="", encoding="utf-8") as f:
            pool = [r["text"] for r in csv.DictReader(f)]
        with open(ROOT / exp["stimuli_path"], newline="", encoding="utf-8") as f:
            wc = [int(r["word_count"]) for r in csv.DictReader(f) if r.get("word_count")]
        nc = cfg["spec"]["null_controls"]
        texts = ss.build_control_texts(pool, wc, nc["m"], seed=nc["seed"])
        run = FutureRun(
            exp["output_root"],
            "e2_null_controls",
            args.run_id,
            experiment_id="e2",
            run_kind="cpu_analysis",
            inputs=[pool_cfg["source_path"]],
        )
        run.start(spec_hash=sh, protect_roots=exp["protect_roots"], code_files=[__file__])
        run.write_json("controls.json", {"texts": texts, "m": nc["m"], "seed": nc["seed"]})
        run.finish("completed")
        return 0

    if args.cmd == "assemble":
        pair_ids = sorted(aipsy_pair_ids(ROOT / exp["stimuli_path"]))
        res = check_g1(cfg, args.variant, set(pair_ids))
        ss.require_g1_reusable(res)  # 不一致なら停止（GPU 再計算はしない）
        g1_dir = ROOT / cfg["spec"]["g1_reuse"]["runs"][f"qwen_{args.variant}"]
        va81 = np.load(args.va81_npz)
        if [str(p) for p in va81["pair_ids"]] != pair_ids:
            raise PreregError("va81 の採点結果の pair_id が、G1 側の pair 集合と一致しない")
        run = FutureRun(
            exp["output_root"],
            "e2_assemble",
            args.run_id,
            experiment_id="e2",
            run_kind="cpu_analysis",
            inputs=[args.va81_npz],
        )
        run.start(spec_hash=sh, protect_roots=exp["protect_roots"], code_files=[__file__])
        import io

        buf = io.BytesIO()
        np.savez(
            buf,
            va81=va81["va81"],
            vad729=g1_pair_array(g1_dir, pair_ids),
            pair_ids=np.asarray(pair_ids),
        )
        run.write_bytes("scores.npz", buf.getvalue())
        run.write_json("g1_compat.json", res)
        run.finish("completed")
        return 0

    # analyze（CPU）
    if args.run_kind == "cpu_analysis":
        require_prereg_row(exp["decision_log"], "e2", sh)
    root = output_root_for(exp, args.run_kind)
    run = FutureRun(
        root,
        exp["analysis"],
        args.run_id,
        experiment_id="e2",
        run_kind=args.run_kind,
        inputs=[args.scores_npz, args.null_npz],
    )
    run.start(
        spec_hash=sh,
        protect_roots=exp["protect_roots"],
        code_files=[__file__],
        upstream_api=cfg["spec"]["upstream_api"],
        repo_root=ROOT,
    )
    try:
        z, zn = np.load(args.scores_npz), np.load(args.null_npz)
        mean_ll = {"va81": z["va81"], "vad729": z["vad729"]}
        null = {sp: {t: zn[f"{sp}_{t}"] for t in TASKS} for sp in ("va81", "vad729")}
        res = analyze_variant(mean_ll, null, cfg["spec"])
        r729 = {a: res["coupling"]["vad729"][a]["r"] for a in AXES}
        res["reproduction"] = reproduction_check(
            r729, ROOT / cfg["spec"]["comparison"]["published_csv"], args.model_tag
        )
        assert_no_reserved(res, "e2_result")
        run.write_json("e2_result.json", res)
        run.finish("completed", summary={"judgment": res["judgment"]})
    except Exception:
        run.finish("failed")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
