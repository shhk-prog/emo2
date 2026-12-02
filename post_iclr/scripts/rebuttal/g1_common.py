"""Rebuttal G1（スコアリングの再評価）のスクリプト間で共有する小さな関数。

- モデル短縮名（qwen_base など）→ configs/models.yaml のレジストリ解決（revision 必須）
- 尤度計算の記録（raw_recorder）を配列にまとめるコレクタ
- 729 VAD の確率から Behavioral raw CSV と同じ列（w_ev, ..., s_p555）を作る関数
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
for _p in (PROJECT_ROOT, PROJECT_ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from affective_empathy_eval.models.registry import ModelRegistry  # noqa: E402

BEHAVIORAL_TASKS = ("writer", "reader", "self")
BEHAVIORAL_DIMS = ("ev", "ea", "ed")
NEUTRAL_TRIPLET = (5, 5, 5)


@dataclass(frozen=True)
class ResolvedModel:
    tag: str
    family: str
    alignment: str
    model_id: str
    revision: str
    is_instruct: bool
    registry_inference_dtype: str


def resolve_model_tag(tag: str, models_config: str | Path, model_set: str) -> ResolvedModel:
    """`<family>_<base|instruct>` をレジストリから解決する。revision が無ければ例外。"""
    if "_" not in tag:
        raise ValueError(f"モデル短縮名は <family>_<base|instruct> 形式: {tag!r}")
    family, alignment = tag.rsplit("_", 1)
    if alignment not in ("base", "instruct"):
        raise ValueError(f"alignment は base / instruct のいずれか: {tag!r}")
    registry = ModelRegistry(Path(models_config), model_set=model_set)
    fam = registry.get_family(family)
    if fam.family_id != family:
        raise KeyError(f"family が一致しません: {family!r} -> {fam.family_id!r}")
    spec = fam.get_model_spec(alignment)
    if not spec.model_id:
        raise KeyError(f"model_id が未定義です: {tag}")
    if not spec.revision:
        raise ValueError(
            f"本番相当の再採点には pinned revision が必須です: {tag} ({spec.model_id})"
        )
    return ResolvedModel(
        tag=tag,
        family=family,
        alignment=alignment,
        model_id=spec.model_id,
        revision=spec.revision,
        is_instruct=alignment == "instruct",
        registry_inference_dtype=str(getattr(fam, "inference_dtype", "bfloat16")),
    )


class BehavioralRawCollector:
    """evaluate_aipsy_stimuli の raw_recorder(stimulus_id, task, raw) を受けて配列にまとめる。"""

    def __init__(self) -> None:
        self.records: dict[tuple[Any, str], dict[str, np.ndarray]] = {}

    def __call__(self, stimulus_id: Any, task: str, raw: dict[str, np.ndarray]) -> None:
        key = (stimulus_id, task)
        if key in self.records:
            raise ValueError(f"同じ (刺激, 課題) が 2 回記録されました: {key}")
        self.records[key] = {k: np.array(v, copy=True) for k, v in raw.items()}

    def to_arrays(self, stimulus_ids: list[Any], n_candidates: int) -> dict[str, np.ndarray]:
        n = len(stimulus_ids)
        shape = (n, len(BEHAVIORAL_TASKS), n_candidates)
        sum_ll = np.full(shape, np.nan, dtype=np.float64)
        n_tok = np.zeros(shape, dtype=np.int64)
        n_scored = np.zeros(shape, dtype=np.int64)
        for i, sid in enumerate(stimulus_ids):
            for t, task in enumerate(BEHAVIORAL_TASKS):
                rec = self.records.get((sid, task))
                if rec is None:
                    raise KeyError(f"記録がありません: ({sid}, {task})")
                sum_ll[i, t] = rec["sum_log_likelihood"]
                n_tok[i, t] = rec["n_candidate_tokens"]
                n_scored[i, t] = rec["n_scored_tokens"]
        if len(self.records) != n * len(BEHAVIORAL_TASKS):
            raise ValueError(
                f"記録数が一致しません: {len(self.records)} != {n * len(BEHAVIORAL_TASKS)}"
            )
        return {
            "sum_log_likelihood": sum_ll,
            "n_candidate_tokens": n_tok,
            "n_scored_tokens": n_scored,
        }


def behavioral_columns_from_probs(
    probs: np.ndarray,
    vad_triplets: list[tuple[int, int, int]],
) -> dict[str, np.ndarray]:
    """(N, 3, 729) の確率から raw CSV と同じ列を作る（evaluate_aipsy_stimuli と同じ定義）。

    E 列は期待値、g 列は確率最大の候補（np.argmax。同点は先頭）、p555 は (5,5,5) の確率。
    """
    p = np.asarray(probs, dtype=np.float64)
    trip = np.asarray(vad_triplets, dtype=np.float64)
    if p.ndim != 3 or p.shape[1] != len(BEHAVIORAL_TASKS) or p.shape[2] != len(trip):
        raise ValueError(f"probs の形状が不正です: {p.shape}")
    neutral_idx = list(map(tuple, vad_triplets)).index(NEUTRAL_TRIPLET)
    cols: dict[str, np.ndarray] = {}
    for t, task in enumerate(BEHAVIORAL_TASKS):
        pt = p[:, t, :]
        e = pt @ trip
        g = trip[np.argmax(pt, axis=1)].astype(int)
        pre = task[0]
        cols[f"{pre}_ev"] = e[:, 0]
        cols[f"{pre}_ea"] = e[:, 1]
        cols[f"{pre}_ed"] = e[:, 2]
        cols[f"{pre}_gv"] = g[:, 0]
        cols[f"{pre}_ga"] = g[:, 1]
        cols[f"{pre}_gd"] = g[:, 2]
        cols[f"{pre}_p555"] = pt[:, neutral_idx]
    return cols


def behavioral_score_columns() -> list[str]:
    return [
        f"{task[0]}_{c}"
        for task in BEHAVIORAL_TASKS
        for c in ("ev", "ea", "ed", "gv", "ga", "gd", "p555")
    ]


def replace_score_columns(meta_df: pd.DataFrame, cols: dict[str, np.ndarray]) -> pd.DataFrame:
    """刺激メタデータ列を保ち、スコア列だけを差し替えた DataFrame（列順は raw CSV と同じ）。"""
    base = meta_df.drop(columns=[c for c in behavioral_score_columns() if c in meta_df.columns])
    out = base.reset_index(drop=True).copy()
    for name in behavioral_score_columns():
        out[name] = cols[name]
    return out


def compare_columns(
    new_df: pd.DataFrame,
    ref_df: pd.DataFrame,
    key: str = "id",
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """同じ刺激（key で突き合わせ）について列ごとの一致度（相関・最大差・平均差・一致率）。"""
    columns = columns or behavioral_score_columns()
    merged = pd.merge(
        new_df[[key, *columns]], ref_df[[key, *columns]], on=key, suffixes=("_new", "_ref")
    )
    rows = []
    for c in columns:
        a = merged[f"{c}_new"].to_numpy(dtype=float)
        b = merged[f"{c}_ref"].to_numpy(dtype=float)
        d = np.abs(a - b)
        r = (
            float(np.corrcoef(a, b)[0, 1])
            if len(a) >= 3 and np.std(a) > 0 and np.std(b) > 0
            else float("nan")
        )
        rows.append(
            {
                "column": c,
                "n_matched": len(merged),
                "pearson_r": r,
                "max_abs_diff": float(np.max(d)) if len(d) else float("nan"),
                "mean_abs_diff": float(np.mean(d)) if len(d) else float("nan"),
                "exact_match_rate": float(np.mean(a == b)) if len(d) else float("nan"),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 刺激 ID の明示指定（G1 環境差検証用）。元データの行は一切変更しない。
# ---------------------------------------------------------------------------
def parse_stimulus_ids(ids_arg: str | None, ids_file: str | Path | None) -> list[str]:
    """--stimulus-ids（カンマ区切り）と --stimulus-ids-file（1 行 1 ID、# 以降は注釈）を結合する。

    空白は除去する。重複は黙って落とさず ValueError にする（刺激の二重採点を防ぐ）。
    """
    ids: list[str] = []
    if ids_arg:
        ids.extend(s.strip() for s in ids_arg.split(",") if s.strip())
    if ids_file:
        for line in Path(ids_file).read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                ids.append(line)
    if not ids:
        raise ValueError("刺激 ID が空です（--stimulus-ids / --stimulus-ids-file を確認）")
    seen: set[str] = set()
    dup = sorted({i for i in ids if i in seen or seen.add(i)})
    if dup:
        raise ValueError(f"刺激 ID が重複しています: {dup}")
    return ids


def select_stimuli(df: pd.DataFrame, ids: list[str], key: str = "id") -> pd.DataFrame:
    """ID に一致する行を、元データの順序のまま取り出す（行の内容は変更しない）。

    指定 ID が元データに無い場合、または元データ側の ID が重複している場合は ValueError。
    返す DataFrame の index は元データの行番号を保つ。
    """
    if key not in df.columns:
        raise ValueError(f"元データに列 {key!r} がありません")
    if df[key].astype(str).duplicated().any():
        raise ValueError(f"元データの {key} が重複しています")
    present = set(df[key].astype(str))
    missing = [i for i in ids if i not in present]
    if missing:
        raise ValueError(f"元データに存在しない刺激 ID: {missing}")
    wanted = set(ids)
    return df[df[key].astype(str).isin(wanted)]


def _smi_query(fields: str, index: str | None) -> dict[str, str]:
    import subprocess

    cmd = ["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader"]
    if index is not None:
        cmd.insert(1, f"--id={index}")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": f"{type(e).__name__}: {e}"}
    if r.returncode != 0:
        return {"error": (r.stderr or r.stdout).strip()[-300:]}
    vals = [v.strip() for v in r.stdout.strip().splitlines()[0].split(",")]
    return dict(zip(fields.split(","), vals, strict=False))


def collect_runtime_environment(device: str) -> dict[str, Any]:
    """実行環境の記録（採点値には影響しない）。GPU 計算は行わない。

    ホスト、torch / CUDA / cuDNN、GPU 名・UUID・PCI バス・ドライバ、環境変数、
    attention 実装の既定を返す。取得できない項目は理由付きで残す。
    """
    import os
    import platform
    import socket

    env: dict[str, Any] = {
        "host": socket.gethostname(),
        "platform": platform.platform(),
        "CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "PYTORCH_CUDA_ALLOC_CONF": os.environ.get("PYTORCH_CUDA_ALLOC_CONF"),
        "device_arg": device,
    }
    try:
        import torch

        env["torch"] = torch.__version__
        env["torch_cuda"] = torch.version.cuda
        env["cudnn"] = torch.backends.cudnn.version()
        env["cuda_available"] = bool(torch.cuda.is_available())
        if device.startswith("cuda") and torch.cuda.is_available():
            idx = torch.device(device).index or 0
            props = torch.cuda.get_device_properties(idx)
            env["torch_device_name"] = props.name
            env["torch_device_capability"] = f"{props.major}.{props.minor}"
            env["torch_device_total_memory_mib"] = props.total_memory // (1024 * 1024)
            env["torch_device_uuid"] = str(getattr(props, "uuid", ""))
    except Exception as e:  # noqa: BLE001 - 記録だけなので失敗しても続ける
        env["torch_error"] = f"{type(e).__name__}: {e}"
    # nvidia-smi は CUDA_VISIBLE_DEVICES の影響を受けないので、UUID で物理 GPU を引く
    uuid = env.get("torch_device_uuid") or ""
    if uuid:
        smi_id = uuid if uuid.startswith("GPU-") else f"GPU-{uuid}"
        env["nvidia_smi"] = _smi_query(
            "index,pci.bus_id,name,uuid,driver_version,memory.total", smi_id
        )
    return env


# ---------------------------------------------------------------------------
# G1-b（V3 Gate 再採点）: 記録の構造チェック・環境・コード記録
# ---------------------------------------------------------------------------
def expected_v3_gate_structure(
    n_train_rows: int, n_test_rows: int, n_alpha: int, n_controls: int, n_topic: int = 3
) -> dict[str, int]:
    """RQ1 の 1 回の run が残すはずの尤度計算の回数（式）。

    train 行: Self・Reader の 2 回。test 行: clean_neu・clean_aff・ablate_subspace の 3 回、
    inject_affect は 2 軸 x alpha 格子、対照（random・orthogonal）は 2 条件 x 2 軸 x K 本。
    Topic は test 行ごとに topic_clean 1 回と topic_inject_affect 2 軸。
    """
    va = n_train_rows * 2 + n_test_rows * (3 + 2 * n_alpha + 4 * n_controls)
    return {"VA_81": va, "TOPIC": n_test_rows * n_topic}


def v3_gate_structure_checks(
    tags: pd.DataFrame,
    va_shape: tuple[int, ...],
    topic_shape: tuple[int, ...],
    expected: dict[str, int],
    n_alpha: int,
    n_controls: int,
    n_va_candidates: int = 81,
    n_topic_candidates: int = 7,
) -> list[dict[str, Any]]:
    """G1-b の記録が想定どおりの構造かを確かめる。1 つでも不合格なら run は合格扱いにしない。

    expected は設定（v3_gate.expected_records）の固定値。式で求めた値との一致も確かめる。
    """
    rows: list[dict[str, Any]] = []

    def add(name: str, value: Any, want: Any, passed: bool) -> None:
        rows.append({"check": name, "value": value, "expected": want, "passed": bool(passed)})

    n_va = int((tags["candidate_space"] == "VA_81").sum())
    n_tp = int((tags["candidate_space"] == "TOPIC").sum())
    train_ids = tags.loc[tags["phase"] == "train", "row_id"].nunique()
    test_ids = tags.loc[tags["phase"] == "test", "row_id"].nunique()
    add("n_records_VA_81", n_va, expected["VA_81"], n_va == int(expected["VA_81"]))
    add("n_records_TOPIC", n_tp, expected["TOPIC"], n_tp == int(expected["TOPIC"]))
    add("n_train_rows", int(train_ids), expected["train_rows"], train_ids == expected["train_rows"])
    add("n_test_rows", int(test_ids), expected["test_rows"], test_ids == expected["test_rows"])
    formula = expected_v3_gate_structure(int(train_ids), int(test_ids), n_alpha, n_controls)
    add("n_records_VA_81_equals_formula", n_va, formula["VA_81"], n_va == formula["VA_81"])
    add("n_records_TOPIC_equals_formula", n_tp, formula["TOPIC"], n_tp == formula["TOPIC"])
    add(
        "config_expected_equals_formula",
        f"{expected['VA_81']}/{expected['TOPIC']}",
        f"{formula['VA_81']}/{formula['TOPIC']}",
        expected["VA_81"] == formula["VA_81"] and expected["TOPIC"] == formula["TOPIC"],
    )
    add(
        "raw_va_shape",
        list(va_shape),
        [n_va, n_va_candidates],
        tuple(va_shape) == (n_va, n_va_candidates),
    )
    add(
        "raw_topic_shape",
        list(topic_shape),
        [n_tp, n_topic_candidates],
        tuple(topic_shape) == (n_tp, n_topic_candidates),
    )
    dup = int(tags.duplicated(["phase", "condition", "row_id", "axis", "alpha", "control_k"]).sum())
    add("no_duplicate_condition_records", dup, 0, dup == 0)
    return rows


def git_path_states(paths: list[str]) -> dict[str, str]:
    """各ファイルの git 上の状態（clean / modified / untracked / unknown）。"""
    import subprocess

    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--", *paths],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        ).stdout
    except Exception:  # noqa: BLE001 - 記録だけなので失敗しても続ける
        return dict.fromkeys(paths, "unknown")
    state = dict.fromkeys(paths, "clean")
    for line in out.splitlines():
        code, name = line[:2], line[3:].strip().strip('"')
        if name in state:
            state[name] = "untracked" if code == "??" else "modified"
    return state


def collect_code_hashes(extra_files: list[str | Path] | None = None) -> dict[str, str]:
    """この実行で読み込まれたプロジェクト内の Python ファイルの SHA-256（.venv は除く）。

    sys.modules から集めるので、実行に関係するファイルだけが入る。extra_files は import の
    有無に関わらず必ず含める。Git の SHA だけに頼らずコードを特定するために使う。
    """
    import hashlib

    paths: set[Path] = set()
    for mod in list(sys.modules.values()):
        f = getattr(mod, "__file__", None)
        if not f or not str(f).endswith(".py"):
            continue
        if not Path(f).is_absolute() or not Path(f).is_file():
            continue  # 相対パスの __file__ を持つモジュール（cwd 依存で誤判定する）などは除く
        p = Path(f).resolve()
        try:
            rel = p.relative_to(PROJECT_ROOT)
        except ValueError:
            continue
        if rel.parts and rel.parts[0] in (".venv", "venv", "site-packages"):
            continue
        paths.add(p)
    for f in extra_files or []:
        p = Path(f)
        paths.add((p if p.is_absolute() else PROJECT_ROOT / p).resolve())
    out: dict[str, str] = {}
    for p in sorted(paths):
        h = hashlib.sha256()
        h.update(p.read_bytes())
        out[p.relative_to(PROJECT_ROOT).as_posix()] = h.hexdigest()
    return out


def code_bundle_sha256(code_hashes: dict[str, str]) -> str:
    """ファイル名と SHA-256 の並びから作る束の SHA-256（コードの同一性の比較用）。"""
    import hashlib

    text = "\n".join(f"{k}  {v}" for k, v in sorted(code_hashes.items()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def collect_g1b_environment(device: str) -> dict[str, Any]:
    """G1-a と同じ collect_runtime_environment に OS・カーネルと SLURM の割り当てを足す。"""
    import os

    env = collect_runtime_environment(device)
    u = os.uname()
    env["os_uname"] = {"sysname": u.sysname, "release": u.release, "machine": u.machine}
    env["slurm"] = {
        k: os.environ.get(k)
        for k in (
            "SLURM_JOB_ID",
            "SLURM_JOB_NODELIST",
            "SLURM_JOB_PARTITION",
            "SLURM_JOB_GPUS",
            "SLURM_GPUS_ON_NODE",
            "SLURM_CPUS_PER_TASK",
        )
    }
    try:
        import torch

        env["torch_bf16_supported"] = (
            bool(torch.cuda.is_bf16_supported()) if torch.cuda.is_available() else None
        )
    except Exception as e:  # noqa: BLE001 - 記録のみ
        env["torch_bf16_error"] = f"{type(e).__name__}: {e}"
    return env


def preflight_cuda_problems(env: dict[str, Any], device: str) -> list[str]:
    """本番（GPU）実行の前に止めるべき問題。空なら続行してよい。モデル重みは読まない。"""
    problems: list[str] = []
    if not device.startswith("cuda"):
        problems.append(f"本番は CUDA 上で実行する（device={device}）")
    if env.get("torch_error"):
        problems.append(f"torch の初期化に失敗: {env['torch_error']}")
    if not env.get("cuda_available"):
        problems.append("torch.cuda.is_available() が False（CUDA の初期化に失敗）")
    elif not env.get("torch_device_name"):
        problems.append(f"{device} のデバイス情報を取得できない")
    if env.get("torch_bf16_supported") is False:
        problems.append("この GPU は bfloat16 に対応しない（主解析と同じ dtype にならない）")
    uuid = env.get("torch_device_uuid")
    smi = env.get("nvidia_smi") or {}
    if uuid and smi.get("error"):
        problems.append(f"nvidia-smi の照会に失敗: {smi['error']}")
    return problems
