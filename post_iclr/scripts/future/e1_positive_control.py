#!/usr/bin/env python3
"""E1: 陽性対照の実行（強い対照・現実的な対照）。
GPU 実行は著者が行う（このスクリプトは投入しない）。

現実的な対照（U12。探索的な較正）: L14・prompt_end・Self 課題。
Gate と同じ注入の機構・同じ α 格子で、
注入する向きだけを、ペアごとの自然な差の向き u_i = unit(h_aff − h_neu) にする。
  h' = h_neu + α · σ_i · u_i,   σ_i = std(H_cal @ u_i)（Gate の np.std(H_train @ d) に対応。
  H_cal は較正データの Neutral の状態。**評価では較正で凍結した H_cal を使い、再推定しない**）
  shift_i^a(α) = E_a[注入後] − E_a[clean の Neutral]、γ_i^a = 固定の符号表 σ_{e,a} × OLS の傾き。
強い対照: Neutral の全層の prompt_end の状態を Clinical の状態に置換（案。G6 の全層置換に対応）。
副次: 同じ層での matched donor 置換の β_matched（判定には使わない）。

run 種別: cpu_test（合成 Engine）/ dry_run（GPU。先頭 4 ペアだけ。恒等性・最大結合長・所要時間）/
production（GPU。--phase calibration|evaluation）。GPU は承認参照と SLURM ジョブ ID が必須。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(Path(__file__).resolve().parent)]

from e1_gate_calibration import per_pair_slopes  # noqa: E402

from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION  # noqa: E402
from affective_empathy_eval.future_prereg import (  # noqa: E402
    PreregError,
    assert_no_reserved,
    require_prereg_row,
    require_stimuli_frozen,
    spec_hash,
)
from affective_empathy_eval.future_runs import FutureRun, Measure, output_root_for  # noqa: E402

AXES = ("V", "A")


class IdentityError(RuntimeError):
    """α=0 の shift が 0.0 でない（恒等性の不成立。run を停止する）。"""


class Engine(Protocol):
    n_layers: int

    def prepare(self, text: str) -> Any: ...
    def clean(self, prep: Any) -> tuple[float, float]: ...
    def site_state(self, prep: Any, layers: list[int]) -> np.ndarray: ...
    def patched(self, prep: Any, layers: list[int], states: np.ndarray) -> tuple[float, float]: ...


# ---------------------------------------- 合成 Engine（cpu_test）
class SyntheticEngine:
    """線形の合成モデル。傾きが解析的に分かる（テスト用。モデルの重みは使わない）。"""

    def __init__(self, d: int = 16, n_layers: int = 28, site_layer: int = 14, seed: int = 7):
        self.d, self.n_layers, self.site_layer = d, n_layers, site_layer
        rng = np.random.default_rng(seed)
        self.w = {"V": rng.standard_normal(d), "A": rng.standard_normal(d)}
        self.gain = {"V": 0.5, "A": 0.3}
        self.seed = seed

    def _emb(self, text: str) -> np.ndarray:
        h = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
        return np.random.default_rng(h).standard_normal(self.d)

    def prepare(self, text: str) -> dict[str, Any]:
        return {"text": text, "base": self._emb(text)}

    def _e(self, ax: str, state_site: np.ndarray) -> float:
        return float(5.0 + self.gain[ax] * (state_site @ self.w[ax]) / np.sqrt(self.d))

    def clean(self, prep: dict[str, Any]) -> tuple[float, float]:
        s = prep["base"] + 0.01 * self.site_layer
        return self._e("V", s), self._e("A", s)

    def site_state(self, prep: dict[str, Any], layers: list[int]) -> np.ndarray:
        return np.stack([prep["base"] + 0.01 * li for li in layers])

    def patched(
        self, prep: dict[str, Any], layers: list[int], states: np.ndarray
    ) -> tuple[float, float]:
        s = prep["base"] + 0.01 * self.site_layer
        for i, li in enumerate(layers):
            if li == self.site_layer:
                s = states[i]
        if len(layers) == self.n_layers:  # 全層の置換: 全層の寄与の平均
            s = np.mean(states, axis=0)
        return self._e("V", s), self._e("A", s)


def synthetic_pairs(n: int, seed: int = 1, shift: float = 1.0) -> list[dict[str, Any]]:
    """合成のペア。Clinical は Neutral の埋め込みに V・A の向きの差を足した本文として扱う。"""
    rng = np.random.default_rng(seed)
    emos = list(AIPSY_EXPECTED_DIRECTION)
    return [
        {
            "pair_id": f"syn_{seed}_{i:03d}",
            "emotion": emos[i % len(emos)],
            "text_neu": f"neutral text {seed} {i} {rng.integers(1_000_000)}",
            "text_aff": f"affect text {seed} {i} {rng.integers(1_000_000)}",
        }
        for i in range(n)
    ]


# ---------------------------------------- HF Engine（GPU。著者が実行）
def build_hf_engine(cfg: dict[str, Any], variant: str, device: str) -> Engine:
    """u0_model.HFEngine の読み取り専用の import（G6 が並行作業中なので書き換えない）。

    GPU 実行時のみ。
    """
    sys.path.insert(0, str(ROOT / "scripts" / "rebuttal"))
    import u0_model as um  # noqa: PLC0415

    from affective_empathy_eval.models.registry import get_registry  # noqa: PLC0415

    spec = cfg["spec"]
    reg = get_registry(spec["model"]["models_config"])
    fam = reg.get_family(spec["model"]["family"])
    model_id = fam.instruct_model.model_id if variant == "instruct" else fam.base_model.model_id
    bundle = um.load_pinned_model(model_id, device, models_config=spec["model"]["models_config"])
    if variant == "base":
        import u0_multimodel as umm  # noqa: PLC0415

        eng: Any = umm.FormatAwareHFEngine(
            bundle,
            layer=spec["site"]["layer"],
            space="va81",
            batch_size=81,
            numerics=um.Numerics.from_spec(spec),
            format_type="plain",
        )
    else:
        eng = um.HFEngine(
            bundle,
            layer=spec["site"]["layer"],
            space="va81",
            batch_size=81,
            numerics=um.Numerics.from_spec(spec),
        )

    class _Adapter:
        n_layers = eng.n_layers

        def prepare(self, text: str) -> Any:
            return eng.prepare(text, "self")

        def clean(self, prep: Any) -> tuple[float, float]:
            r = eng.expected_site(prep, layers=[spec["site"]["layer"]], positions=[prep.pos])
            return r.ev, r.ea

        def site_state(self, prep: Any, layers: list[int]) -> np.ndarray:
            return eng.capture_site(prep, list(layers), [prep.pos])[:, 0, :]

        def patched(self, prep: Any, layers: list[int], states: np.ndarray) -> tuple[float, float]:
            r = eng.expected_site(
                prep,
                layers=list(layers),
                positions=[prep.pos],
                patch=np.asarray(states, dtype=np.float32)[:, None, :],
            )
            return r.ev, r.ea

    return _Adapter()


# --------------------------------------------------------------------------- 収集
def sign_for(emotion: str, axis: str) -> int:
    s = AIPSY_EXPECTED_DIRECTION.get(str(emotion).lower().strip(), {}).get(axis)
    if s is None:
        raise PreregError(f"符号表にない感情: {emotion!r}（観測の符号で代用しない）")
    return int(s)


def collect(
    engine: Engine,
    pairs: list[dict[str, Any]],
    spec: dict[str, Any],
    *,
    h_cal: np.ndarray | None,
) -> dict[str, Any]:
    """1 phase の収集。``h_cal`` が None なら較正（この phase の Neutral の状態から凍結する）。"""
    layer = spec["site"]["layer"]
    grid = list(spec["slope_spec"]["alpha_grid"])
    items = []
    for p in pairs:
        prep_n, prep_a = engine.prepare(p["text_neu"]), engine.prepare(p["text_aff"])
        h_n = engine.site_state(prep_n, [layer])[0]
        h_a = engine.site_state(prep_a, [layer])[0]
        diff = h_a - h_n
        norm = float(np.linalg.norm(diff))
        if norm == 0.0:
            raise PreregError(f"自然な差が 0 のペア: {p['pair_id']}（退化。向きを定義できない）")
        items.append(
            {
                "p": p,
                "prep_n": prep_n,
                "prep_a": prep_a,
                "h_n": h_n,
                "h_a": h_a,
                "u": diff / norm,
                "clean_n": engine.clean(prep_n),
                "clean_a": engine.clean(prep_a),
            }
        )
    frozen = np.stack([it["h_n"] for it in items]) if h_cal is None else np.asarray(h_cal)
    all_layers = list(range(engine.n_layers))
    rows: list[dict[str, Any]] = []
    max_identity = 0.0
    sig_all = []
    for it in items:
        u = it["u"]
        sigma = float(np.std(frozen @ u)) or 1.0  # Gate と同じ `or 1.0`
        sig_all.append(sigma)
        shifts = {a: [] for a in AXES}
        for alpha in grid:
            state = (it["h_n"] + alpha * sigma * u)[None, :]
            ev, ea = engine.patched(it["prep_n"], [layer], state)
            for a, val in zip(AXES, (ev, ea), strict=True):
                shifts[a].append(val - it["clean_n"][AXES.index(a)])
            if alpha == 0.0:
                max_identity = max(max_identity, abs(shifts["V"][-1]), abs(shifts["A"][-1]))
        if max_identity != 0.0:
            raise IdentityError(f"α=0 の shift が 0.0 でない: {max_identity!r}（run を停止）")
        # 強い対照（全層の置換）と副次の matched donor 置換（同じ層）
        donor_all = engine.site_state(it["prep_a"], all_layers)
        ev_s, ea_s = engine.patched(it["prep_n"], all_layers, donor_all)
        ev_m, ea_m = engine.patched(it["prep_n"], [layer], it["h_a"][None, :])
        for ai, a in enumerate(AXES):
            sgn = sign_for(it["p"]["emotion"], a)
            nat = it["clean_a"][ai] - it["clean_n"][ai]
            gamma_raw = float(per_pair_slopes(grid, np.asarray([shifts[a]]))[0])
            rows.append(
                {
                    "pair_id": it["p"]["pair_id"],
                    "axis": a,
                    "emotion": it["p"]["emotion"],
                    "gamma": sgn * gamma_raw,
                    "gamma_raw": gamma_raw,
                    "sigma": sigma,
                    "natural_displacement": nat,
                    "aligned_natural": sgn * nat,
                    "strong_shift": (ev_s, ea_s)[ai] - it["clean_n"][ai],
                    "matched_shift": (ev_m, ea_m)[ai] - it["clean_n"][ai],
                    **{
                        f"shift_alpha_{al:+.1f}": sh for al, sh in zip(grid, shifts[a], strict=True)
                    },
                }
            )
    return {
        "rows": rows,
        "h_cal": frozen,
        "max_identity_abs_diff": max_identity,
        "sigma_summary": {"min": float(min(sig_all)), "max": float(max(sig_all))},
    }


def write_rows_csv(run: FutureRun, name: str, rows: list[dict[str, Any]]) -> None:
    import io

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    run.write_text(name, buf.getvalue())


def beta_matched_secondary(rows: list[dict[str, Any]]) -> dict[str, float]:
    """副次: β_matched = Σ s·n / Σ n²（判定には使わない）。"""
    out = {}
    for a in AXES:
        r = [x for x in rows if x["axis"] == a]
        n = np.asarray([x["natural_displacement"] for x in r])
        s = np.asarray([x["matched_shift"] for x in r])
        out[a] = float(np.sum(s * n) / np.sum(n**2)) if float(np.sum(n**2)) > 0 else float("nan")
    return out


# --------------------------------------------------------------------------- CLI
def load_pairs_csv(path: str | Path) -> list[dict[str, Any]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def filter_pairs_by_ids_role(
    pairs: list[dict[str, Any]], ids_file: str | Path, phase: str
) -> list[dict[str, Any]]:
    """確定済み ids.csv の ``role == phase`` に該当するペアだけを順序固定で返す。"""
    with open(ids_file, newline="", encoding="utf-8") as f:
        role_ids = [str(r["pair_id"]) for r in csv.DictReader(f) if r.get("role") == phase]
    if not role_ids:
        raise PreregError(f"ids_file に phase={phase!r} のペアがない: {ids_file}")
    by_id = {str(p["pair_id"]): p for p in pairs}
    missing = [pid for pid in role_ids if pid not in by_id]
    if missing:
        raise PreregError(f"ids_file の pair_id が stimuli_csv にない: {missing[:5]}")
    return [by_id[pid] for pid in role_ids]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e1_positive_control.yaml")
    ap.add_argument("--run-kind", required=True, choices=["cpu_test", "dry_run", "production"])
    ap.add_argument("--phase", choices=["calibration", "evaluation"], default="calibration")
    ap.add_argument("--variant", choices=["base", "instruct"], default="instruct")
    ap.add_argument("--run-id", required=True)
    ap.add_argument(
        "--stimuli-csv", help="確定済みの新刺激集合（pair_id,text_neu,text_aff,emotion）"
    )
    ap.add_argument(
        "--ids-file", help="確定済みの ID ファイル（SHA-256 が決定ログに登録済みであること）"
    )
    ap.add_argument("--h-cal", help="評価時: 較正で凍結した H_cal（.npy）")
    ap.add_argument("--approval-ref")
    ap.add_argument("--slurm-job-id")
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument(
        "--dry-run", action="store_true", help="重みを載せず、計画と事前検査だけ表示する"
    )
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    exp, spec = cfg["experiment"], cfg["spec"]
    sh = spec_hash(spec)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "run_kind": args.run_kind,
                    "phase": args.phase,
                    "spec_hash": sh,
                    "slope_spec_hash": spec_hash(spec["slope_spec"]),
                    "site": spec["site"],
                    "writes": "なし（重み・GPU・出力は使わない）",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    gpu = args.run_kind in ("dry_run", "production")
    ids_digest = None
    if gpu:
        require_prereg_row(exp["decision_log"], "e1", sh)
        if not args.ids_file:
            raise PreregError("GPU run には確定済みの ID ファイルが必要（U4）")
        ids_digest = require_stimuli_frozen(args.ids_file, exp["decision_log"])
    root = output_root_for(exp, args.run_kind)
    run = FutureRun(
        root,
        exp["analysis"],
        args.run_id,
        experiment_id="e1",
        run_kind=args.run_kind,
        inputs=[p for p in (args.stimuli_csv, args.ids_file, args.h_cal) if p],
    )
    run.start(
        spec_hash=sh,
        approval_ref=args.approval_ref,
        slurm_job_id=args.slurm_job_id,
        protect_roots=exp["protect_roots"],
        code_files=[__file__],
        upstream_api=spec["upstream_api"],
        repo_root=ROOT,
        stimuli_sha256=ids_digest,
        extra={
            "slope_spec_hash": spec_hash(spec["slope_spec"]),
            "phase": args.phase,
            "variant": args.variant,
        },
    )
    try:
        if args.run_kind == "cpu_test":
            engine: Engine = SyntheticEngine()
            pairs = synthetic_pairs(exp["dry_run_n_pairs"] * 3)
        else:
            engine = build_hf_engine(cfg, args.variant, args.device)
            pairs = load_pairs_csv(args.stimuli_csv)
            if args.ids_file:
                pairs = filter_pairs_by_ids_role(pairs, args.ids_file, args.phase)
            if args.run_kind == "dry_run":
                pairs = pairs[: exp["dry_run_n_pairs"]]
        h_cal = np.load(args.h_cal) if (args.phase == "evaluation" and args.h_cal) else None
        if args.phase == "evaluation" and h_cal is None:
            raise PreregError(
                "評価には較正で凍結した H_cal（--h-cal）が必要（評価側で再推定しない）"
            )
        with Measure() as meas:
            res = collect(engine, pairs, spec, h_cal=h_cal)
        write_rows_csv(run, "records.csv", res["rows"])
        if args.phase == "calibration":
            import io

            buf = io.BytesIO()
            np.save(buf, res["h_cal"])
            run.write_bytes("h_cal.npy", buf.getvalue())
        summary = {
            "phase": args.phase,
            "n_pairs": len(pairs),
            "max_identity_abs_diff": res["max_identity_abs_diff"],
            "sigma_summary": res["sigma_summary"],
            "beta_matched_secondary": beta_matched_secondary(res["rows"]),
            "calibration_status": "exploratory",
            "gate_claim": "none",
            "slope_spec_hash": spec_hash(spec["slope_spec"]),
            "measurement": {
                **meas.as_dict(),
                "n_pairs": len(pairs),
                "seconds_per_pair": (meas.elapsed_sec or 0.0) / max(1, len(pairs)),
            },
        }
        assert_no_reserved(summary, "e1_summary")
        run.write_json("summary.json", summary)
        run.finish("completed", summary=summary)
    except Exception:
        run.finish("failed")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
