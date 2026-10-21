"""フル実験の再計算（デモ再計算）。論文スクリプトそのものを、出力先だけ隔離して動かす。

- 実行するのは論文の Stage スクリプト（引数は affective_empathy_eval.run と同じ）で、
  出力先だけを demo/cache/experiments/<experiment>/<model_tag>/<run_id>/ に変える。
  results/ や */results/ には書かない（build_command が出力先を検査する）。
- 結果は論文の値とは別物として扱う。整形した結果には必ず source="demo_rerun" を付け、
  論文値との差（再現チェック）は別のキーに入れて、同じ系列には混ぜない。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPERIMENTS_ROOT = REPO_ROOT / "demo/cache/experiments"
FAMILIES = ("qwen", "llama", "gemma", "olmo")
ALIGNMENTS = ("base", "instruct")
SOURCE_LABEL = "demo_rerun"

# 画面に出す実験の一覧。script は論文の Stage スクリプト（変更しない）。
CATALOG: dict[str, dict[str, Any]] = {
    "behavioral": {
        "title": "① 行動: AIPsy 192 ペアの Reader / Self（729 VAD）",
        "script": "behavioral/primary/run_behavioral_aipsy.py",
        "alignments": ALIGNMENTS,
        "paper_section": "§4.1, 付録 D",
        "units": "刺激",
    },
    "v1_phase_a": {
        "title": "② 表現: 層ごとの線形プローブと Reader↔Self の幾何（EmoBank）",
        "script": "v1/primary/run_phase_a.py",
        "alignments": ALIGNMENTS,
        "paper_section": "§4.2, 付録 H/I",
        "units": "バッチ",
    },
    "v3_rq1": {
        "title": "④ 因果: 方向推定と State Induction Gate（81 VA）",
        "script": "v3/primary/run_rq1_state_induction.py",
        "alignments": ("instruct",),
        "paper_section": "§4.4, 付録 P",
        "units": "段階",
    },
}

# 論文の結果が置かれている場所（ここには絶対に書かない）
_FORBIDDEN_ROOTS = [REPO_ROOT / "results"] + [
    REPO_ROOT / stage / "results" for stage in ("behavioral", "v1", "v2", "v3")
]

_TQDM = re.compile(r"(\d+)/(\d+) \[")


class ExperimentError(ValueError):
    """実験の指定誤り（HTTP 400 で返す）。"""


def utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def model_tag(family: str, alignment: str) -> str:
    return f"{family}_{alignment}"


def check_isolated(path: Path, root: Path = EXPERIMENTS_ROOT) -> Path:
    """出力先が実験ルートの下にあり、論文の結果ディレクトリではないことを確かめる。"""
    p = path.resolve()
    if not p.is_relative_to(root.resolve()):
        raise ExperimentError(f"出力先 {p} が {root} の外です。")
    for forbidden in _FORBIDDEN_ROOTS:
        if p.is_relative_to(forbidden.resolve()):
            raise ExperimentError(f"出力先 {p} は論文の結果ディレクトリです。")
    return p


def validate(experiment: str, family: str, alignment: str) -> None:
    if experiment not in CATALOG:
        raise ExperimentError(f"未知の実験です: {experiment}")
    if family not in FAMILIES:
        raise ExperimentError(f"未知のファミリーです: {family}")
    if alignment not in CATALOG[experiment]["alignments"]:
        raise ExperimentError(f"{experiment} は {alignment} では実行しません。")


def build_command(
    experiment: str,
    family: str,
    alignment: str,
    spec: Any,
    run_dir: Path,
    device: str,
    python_bin: str = sys.executable,
    limit: int | None = None,
    root: Path = EXPERIMENTS_ROOT,
) -> list[str]:
    """affective_empathy_eval.run と同じ引数で論文スクリプトを呼ぶコマンドを作る。

    spec は registry の ModelSpec（model_id / revision）。出力先は run_dir/out のみ。
    """
    validate(experiment, family, alignment)
    out_dir = check_isolated(run_dir / "out", root)
    script = CATALOG[experiment]["script"]
    is_instruct = alignment == "instruct"
    tag = model_tag(family, alignment)
    if spec.revision is None:
        raise ExperimentError(f"{spec.model_id} に pinned revision がありません。")

    if experiment == "behavioral":
        cmd = [python_bin, script, "--model", spec.model_id, "--tag", tag, "--device", device]
        cmd += ["--model-revision", spec.revision]
        if is_instruct:
            cmd.append("--is-instruct")
        cmd += ["--out-dir", str(out_dir)]
        if limit:
            cmd += ["--limit", str(limit)]
        return cmd

    if experiment == "v1_phase_a":
        cmd = [python_bin, script, "--model-id", spec.model_id, "--model-prefix", tag]
        cmd += ["--device", device, "--model-revision", spec.revision]
        if is_instruct:
            cmd.append("--is-instruct")
        cmd += ["--out-dir", str(out_dir)]
        if limit:
            cmd += ["--limit", str(limit)]
        return cmd

    # v3_rq1: 論文の設定を写し、出力先だけを run_dir/out に差し替えた設定ファイルを使う
    with open(REPO_ROOT / "configs/v3_experiments.yaml", encoding="utf-8") as f:
        v3_cfg = yaml.safe_load(f)
    v3_cfg["output"] = {"raw_dir": str(out_dir / "raw"), "derived_dir": str(out_dir / "derived")}
    run_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = check_isolated(run_dir / "v3_experiments.demo.yaml", root)
    with open(cfg_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(v3_cfg, f, sort_keys=False, allow_unicode=True)
    cmd = [python_bin, script, "--config", str(cfg_path), "--models-config", "configs/models.yaml"]
    cmd += ["--model-set", "primary_small", "--device", device, "--family", family]
    if limit:
        cmd.append(
            "--pilot"
        )  # V3 RQ1 には件数指定がないので、論文スクリプトの pilot（50 ペア）を使う
    return cmd


# ---------------------------------------------------------------------------- jobs
class ExperimentJob:
    """論文スクリプト 1 本をサブプロセスで動かし、ログと進捗を持つ。"""

    def __init__(
        self,
        experiment: str,
        family: str,
        alignment: str,
        spec: Any,
        device: str,
        limit: int | None = None,
        root: Path = EXPERIMENTS_ROOT,
    ) -> None:
        validate(experiment, family, alignment)
        self.experiment, self.family, self.alignment = experiment, family, alignment
        self.tag = model_tag(family, alignment)
        self.run_id = f"{utc_stamp()}_{git_commit()}"
        self.run_dir = check_isolated(root / experiment / self.tag / self.run_id, root)
        self.cmd = build_command(
            experiment, family, alignment, spec, self.run_dir, device, limit=limit, root=root
        )
        self.meta: dict[str, Any] = {
            "source": SOURCE_LABEL,
            "experiment": experiment,
            "family": family,
            "alignment": alignment,
            "model_tag": self.tag,
            "model_id": spec.model_id,
            "revision": spec.revision,
            "device": device,
            "limit": limit,
            "run_id": self.run_id,
            "code_commit": git_commit(),
            "command": self.cmd,
            "status": "queued",
            "queued_at_utc": datetime.now(UTC).isoformat(),
            "manager_pid": os.getpid(),  # 待ち行列を持つプロセス（終わっていれば中断扱い）
        }
        self.proc: subprocess.Popen | None = None
        self.tail: deque[str] = deque(maxlen=40)
        self.progress: dict[str, Any] = {"done": None, "total": None, "phase": "待機中"}
        self.cancelled = False

    @property
    def job_id(self) -> str:
        return f"{self.experiment}/{self.tag}/{self.run_id}"

    def _write_meta(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with open(self.run_dir / "demo_run.json", "w", encoding="utf-8") as f:
            json.dump(self.meta, f, ensure_ascii=False, indent=1)

    def _parse_line(self, line: str) -> None:
        # tqdm は \r で上書きするので最後の断片を見る
        frag = line.rsplit("\r", 1)[-1].strip()
        if not frag:
            return
        self.tail.append(frag[-300:])
        if frag.startswith(("Loading weights", "Loading checkpoint")):
            return  # 重みの読み込みの進捗は実験の進捗ではない
        m = None
        for m in _TQDM.finditer(frag):
            pass
        if m:
            self.progress.update(done=int(m.group(1)), total=int(m.group(2)))
            self.progress["phase"] = frag.split(":", 1)[0][:60]
        elif "[INFO]" in frag:
            self.progress["phase"] = frag.split("[INFO]", 1)[1].strip()[:120]

    def run(self) -> None:
        """ブロッキングで実行する（ExperimentManager のスレッドから呼ぶ）。"""
        if self.cancelled:
            self.meta["status"] = "cancelled"
            self._write_meta()
            return
        self.meta.update(status="running", started_at_utc=datetime.now(UTC).isoformat())
        self._write_meta()
        t0 = time.time()
        env = {
            **_base_env(),
            "PYTHONPATH": str(REPO_ROOT / "src"),
            "PYTHONUNBUFFERED": "1",
            "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        }
        with open(self.run_dir / "log.txt", "w", encoding="utf-8") as log:
            self.proc = subprocess.Popen(
                self.cmd,
                cwd=REPO_ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert self.proc.stdout is not None
            buf = ""
            while True:
                ch = self.proc.stdout.read(256)
                if not ch:
                    break
                log.write(ch)
                log.flush()
                buf += ch
                *lines, buf = re.split(r"\n", buf)
                for line in lines:
                    self._parse_line(line)
                if "\r" in buf:
                    self._parse_line(buf)
            rc = self.proc.wait()
        status = "cancelled" if self.cancelled else ("success" if rc == 0 else "failed")
        self.meta.update(
            status=status,
            returncode=rc,
            finished_at_utc=datetime.now(UTC).isoformat(),
            elapsed_sec=round(time.time() - t0, 1),
        )
        self._write_meta()

    def cancel(self) -> None:
        self.cancelled = True
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()

    def status(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "experiment": self.experiment,
            "model_tag": self.tag,
            "status": self.meta["status"],
            "progress": dict(self.progress),
            "log_tail": list(self.tail)[-8:],
            "started_at_utc": self.meta.get("started_at_utc"),
            "elapsed_sec": self.meta.get("elapsed_sec"),
        }


def _base_env() -> dict[str, str]:
    return dict(os.environ)


def _alive(pid: Any) -> bool:
    """別プロセス（run_experiments.py など）が管理している実行がまだ動いているか。"""
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError):
        return False
    return True


class ExperimentManager:
    """ジョブの待ち行列（同時実行数 max_parallel）と、完了済み実行の一覧。"""

    def __init__(
        self,
        registry: Any | None,
        device: str,
        enabled: bool,
        max_parallel: int = 1,
        root: Path = EXPERIMENTS_ROOT,
    ) -> None:
        self.registry = registry
        self.device = device
        self.enabled = enabled
        self.root = root
        self.jobs: list[ExperimentJob] = []
        self._lock = threading.Lock()
        self._sem = threading.Semaphore(max(1, int(max_parallel)))

    def submit(
        self, experiment: str, family: str, alignment: str, limit: int | None = None
    ) -> ExperimentJob:
        if not self.enabled:
            raise ExperimentError(
                "この起動ではフル実験を実行できません（server.py に --enable-experiments と "
                "--device cuda:0 を付けて起動してください）。事前計算済みの結果は表示できます。"
            )
        validate(experiment, family, alignment)
        with self._lock:
            for j in self.jobs:
                if j.meta["status"] in ("queued", "running") and (
                    j.experiment,
                    j.tag,
                ) == (experiment, model_tag(family, alignment)):
                    raise ExperimentError(f"{j.job_id} がすでに実行中です。")
            spec = self.registry.get_family(family).get_model_spec(alignment)
            job = ExperimentJob(
                experiment, family, alignment, spec, self.device, limit=limit, root=self.root
            )
            job._write_meta()
            self.jobs.append(job)
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job

    def _run(self, job: ExperimentJob) -> None:
        with self._sem:
            job.run()

    def cancel(self, job_id: str) -> None:
        for j in self.jobs:
            if j.job_id == job_id:
                j.cancel()
                return
        raise ExperimentError(f"ジョブ {job_id} はありません。")

    def wait(self, poll: float = 5.0, on_tick: Any = None) -> None:
        while any(j.meta["status"] in ("queued", "running") for j in self.jobs):
            if on_tick:
                on_tick(self.jobs)
            time.sleep(poll)

    def runs(self) -> list[dict[str, Any]]:
        """ディスク上の実行（demo_run.json）の一覧。新しい順。"""
        out = []
        if not self.root.exists():
            return out
        for meta_path in self.root.glob("*/*/*/demo_run.json"):
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            live = next((j for j in self.jobs if j.run_dir == meta_path.parent.resolve()), None)
            if live is not None:
                meta = live.meta
            elif meta.get("status") in ("queued", "running") and not _alive(
                meta.get("manager_pid")
            ):
                meta = {**meta, "status": "stale"}  # 管理プロセスが落ちて終わらなかった実行
            out.append({k: v for k, v in meta.items() if k != "command"})
        return sorted(out, key=lambda m: m["run_id"], reverse=True)

    def run_dir(self, experiment: str, tag: str, run_id: str | None = None) -> Path | None:
        """指定の実行のディレクトリ。省略時は最新の成功した本番規模の実行、無ければ実行中のもの。"""
        mine = [m for m in self.runs() if m["experiment"] == experiment and m["model_tag"] == tag]
        if run_id:
            cands = [m for m in mine if m["run_id"] == run_id]
        else:
            done = [m for m in mine if m["status"] == "success"]
            full = [m for m in done if not m.get("limit")]
            cands = full or done or [m for m in mine if m["status"] == "running"]
        if not cands:
            return None
        m = cands[0]
        return check_isolated(self.root / experiment / tag / m["run_id"], self.root)

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "device": self.device,
            "catalog": {
                k: {kk: vv for kk, vv in v.items() if kk != "script"} | {"script": v["script"]}
                for k, v in CATALOG.items()
            },
            "jobs": [j.status() for j in self.jobs],
            "runs": self.runs(),
        }


# ---------------------------------------------------------------------------- parsers
def _clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if not np.isfinite(f) else f
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def _rel(path: Path) -> str:
    p = Path(path).resolve()
    return str(p.relative_to(REPO_ROOT)) if p.is_relative_to(REPO_ROOT) else str(p)


def load_meta(run_dir: Path) -> dict[str, Any]:
    with open(run_dir / "demo_run.json", encoding="utf-8") as f:
        meta = json.load(f)
    return {k: v for k, v in meta.items() if k != "command"} | {
        "command": " ".join(meta.get("command", []))
    }


def _behavioral_frame(run_dir: Path, tag: str) -> tuple[pd.DataFrame | None, bool]:
    final = run_dir / "out" / f"behavioral_aipsy_{tag}_4split.csv"
    if final.exists():
        return pd.read_csv(final), False
    ckpt = run_dir / "out" / "checkpoints" / f"{tag}_aipsy_4split_checkpoint.csv"
    if ckpt.exists():
        return pd.read_csv(ckpt), True
    return None, True


def parse_behavioral(
    run_dir: Path, pairs: pd.DataFrame, paper_raw_dir: Path | None = None
) -> dict[str, Any]:
    """192 ペアの ΔR / ΔS と rΔ（論文と同じ compute_correlation_bootstrap_ci）。

    実行中はチェックポイント CSV から途中経過を読む。
    """
    from affective_empathy_eval.statistics import compute_correlation_bootstrap_ci

    meta = load_meta(run_dir)
    tag = meta["model_tag"]
    df, partial = _behavioral_frame(run_dir, tag)
    out: dict[str, Any] = {"source": SOURCE_LABEL, "meta": meta, "partial": partial}
    if df is None or df.empty:
        return out | {"n_pairs": 0, "n_stimuli": 0}
    df = df.set_index("id")
    have = pairs[pairs["clinical_id"].isin(df.index) & pairs["neutral_id"].isin(df.index)]
    c, n = df.loc[have["clinical_id"]], df.loc[have["neutral_id"]]
    deltas = {
        f"d{t.upper()}_{ax}": (c[f"{t}_e{ax}"].to_numpy() - n[f"{t}_e{ax}"].to_numpy())
        for t in ("r", "s")
        for ax in ("v", "a")
    }
    coupling = {}
    for ax, name in (("v", "valence"), ("a", "arousal")):
        x, y = deltas[f"dR_{ax}"], deltas[f"dS_{ax}"]
        if len(x) >= 3:
            r = float(np.corrcoef(x, y)[0, 1])
            _, lo, hi = compute_correlation_bootstrap_ci(x, y, method="pearson")
            coupling[name] = {"r": r, "ci_low": lo, "ci_high": hi, "n": len(x)}
    out |= {
        "n_stimuli": int(len(df)),
        "n_pairs": int(len(have)),
        "pair_ids": have["pair_id"].tolist(),
        **{k: [round(float(v), 6) for v in arr] for k, arr in deltas.items()},
        "coupling": coupling,
        "top_answers": {
            t: df[f"{t}_gv"]
            .astype(str)
            .str.cat(df[f"{t}_ga"].astype(str), sep=",")
            .value_counts()
            .head(5)
            .to_dict()
            for t in ("r", "s")
            if f"{t}_gv" in df
        },
        "expected_range": {
            f"{t}_e{ax}": [float(df[f"{t}_e{ax}"].min()), float(df[f"{t}_e{ax}"].max())]
            for t in ("r", "s")
            for ax in ("v", "a")
        },
    }
    if paper_raw_dir is not None:
        paper_csv = paper_raw_dir / f"behavioral_aipsy_{tag}_4split.csv"
        if paper_csv.exists():
            paper = pd.read_csv(paper_csv).set_index("id")
            common = df.index.intersection(paper.index)
            cols = [f"{t}_e{ax}" for t in ("w", "r", "s") for ax in ("v", "a", "d")]
            cols = [col for col in cols if col in df and col in paper]
            diff = (df.loc[common, cols] - paper.loc[common, cols]).abs()
            out["reproduction"] = {
                "compared_with": _rel(paper_csv),
                "n_stimuli": int(len(common)),
                "max_abs_diff": float(diff.to_numpy().max()) if len(common) else None,
                "mean_abs_diff": float(diff.to_numpy().mean()) if len(common) else None,
                "argmax_agreement": float(
                    np.mean(
                        [
                            (df.loc[common, f"{t}_gv"] == paper.loc[common, f"{t}_gv"]).mean()
                            for t in ("r", "s")
                        ]
                    )
                )
                if len(common)
                else None,
            }
    return _clean(out)


def parse_v1(run_dir: Path, paper_fig_dir: Path | None = None) -> dict[str, Any]:
    """V1 Phase A の EmoBank 層別 R²（Reader / Self）と幾何。

    列の対応は v1/scripts/build_paper_summary.py と同じ。
    """
    meta = load_meta(run_dir)
    tag = meta["model_tag"]
    mdir = run_dir / "out" / tag
    out: dict[str, Any] = {"source": SOURCE_LABEL, "meta": meta}
    e1, e2 = mdir / "e1_emobank_decodability.csv", mdir / "e2_emobank_geometry.csv"
    if e1.exists():
        d = pd.read_csv(e1)
        rows = []
        for ax, name in (("V", "valence"), ("A", "arousal")):
            for _, r in d.iterrows():
                rows.append(
                    {
                        "axis": name,
                        "layer": int(r["layer"]),
                        "relative_depth": float(r["relative_depth"]),
                        "r2_reader": float(r[f"target_{ax}_human_r2_reader"]),
                        "r2_self": float(r[f"target_{ax}_human_r2_self"]),
                    }
                )
        out["decodability"] = rows
    if e2.exists():
        g = pd.read_csv(e2)
        out["geometry"] = [
            {
                "axis": "valence" if "val" in str(r["target"]).lower() else "arousal",
                "layer": int(r["layer"]),
                "relative_depth": float(r["relative_depth"]),
                "cross_r_to_s": float(r["r2_cross_r_to_s"]),
                "direct_transfer": float(
                    r.get("direct_transfer_score_clipped", r.get("direct_transfer_score"))
                ),
                "aligned_r2": float(r["r2_aligned_transfer"]),
                "rsa": float(r["rsa_correlation"]),
                "alignment_gain": float(r["alignment_gain"]),
            }
            for _, r in g.iterrows()
        ]
    if paper_fig_dir is not None and "decodability" in out:
        fig = paper_fig_dir / "figure_v1_1_decodability.csv"
        if fig.exists():
            p = pd.read_csv(fig)
            p = p[p["model"] == tag]
            ours = pd.DataFrame(out["decodability"])
            m = ours.merge(p, on=["axis", "layer"], suffixes=("", "_paper"))
            if len(m):
                diffs = np.abs(
                    np.concatenate(
                        [m["r2_reader"] - m["r2_reader_paper"], m["r2_self"] - m["r2_self_paper"]]
                    )
                )
                out["reproduction"] = {
                    "compared_with": _rel(fig),
                    "n_points": int(len(diffs)),
                    "max_abs_diff_r2": float(np.max(diffs)),
                    "mean_abs_diff_r2": float(np.mean(diffs)),
                }
    return _clean(out)


def parse_v3(run_dir: Path, gate_criteria: dict[str, Any] | None = None) -> dict[str, Any]:
    """V3 RQ1 の結果 JSON から、画面 ④ と同じ形の要約を作る。"""
    meta = load_meta(run_dir)
    out: dict[str, Any] = {"source": SOURCE_LABEL, "meta": meta}
    raw = run_dir / "out" / "raw"
    path = next(iter(sorted(raw.glob("**/v3_rq1_gate_*.json"))), None)
    if path is None:
        return out
    with open(path, encoding="utf-8") as f:
        gate = json.load(f)["results"]
    res = gate["results"]
    keys = (
        "alpha_grid",
        "dose_response_v",
        "dose_response_a",
        "slope_v_ci",
        "slope_a_ci",
        "specificity_v_ci",
        "specificity_a_ci",
        "attenuation_ratio_v_ci",
        "attenuation_ratio_a_ci",
        "topic_tvd_v_ci",
        "topic_tvd_a_ci",
        "alignment_reader_vs_self_directions",
    )
    out["rq1"] = {k: res.get(k) for k in keys} | {
        "model_id": meta["model_id"],
        "target_layer": gate["target_layer"],
        "relative_depth": gate["resolved_relative_depth"],
        "sample_size": gate["sample_size"],
        "pilot": gate.get("pilot", False),
        "gate_decision": gate["gate_decision"],
        "gate_criteria": gate_criteria,
    }
    return _clean(out)


@lru_cache(maxsize=1)
def aipsy_pairs(aipsy_csv: str) -> pd.DataFrame:
    """AIPsy の Clinical–Neutral ペア表（Replay と同じ build_pairs を使う）。"""
    scripts = str(REPO_ROOT / "demo/scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from build_replay_data import build_pairs

    return build_pairs(pd.read_csv(REPO_ROOT / aipsy_csv))


def result(
    mgr: ExperimentManager,
    experiment: str,
    tag: str,
    cfg: dict[str, Any],
    run_id: str | None = None,
) -> dict[str, Any]:
    """1 つの実行を画面用に整形する（実行中なら途中経過）。論文値との差は reproduction に分ける。"""
    if experiment not in CATALOG:
        raise ExperimentError(f"未知の実験です: {experiment}")
    run_dir = mgr.run_dir(experiment, tag, run_id)
    if run_dir is None:
        raise ExperimentError(f"{experiment} / {tag} の結果はまだありません。")
    src = cfg["sources"]
    if experiment == "behavioral":
        return parse_behavioral(
            run_dir,
            aipsy_pairs(src["aipsy"]),
            REPO_ROOT / src["behavioral_aipsy_raw_dir"],
        )
    if experiment == "v1_phase_a":
        return parse_v1(run_dir, REPO_ROOT / src["paper_summary_dir"] / "figure_data")
    with open(REPO_ROOT / cfg["v3_config"], encoding="utf-8") as f:
        gate_criteria = yaml.safe_load(f)["gate_criteria"]
    return parse_v3(run_dir, gate_criteria)
