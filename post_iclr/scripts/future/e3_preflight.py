#!/usr/bin/env python3
"""E3: 3B/7B のスケール検証の前提検査とコマンド案の生成（CPU のみ。GPU・SLURM は使わない）。

実行本体は既存の ``python -m affective_empathy_eval.run``（新コードなし）。ここでは次を検査する:
- revision の固定（本番は必須）、family（qwen・llama）と Stage（behavioral・v1）の制限
- 7B の開始条件 3 つ（3B の完了・著者承認・GPU 管理者承認）。
  揃っていなければ 7B のコマンドを出さずに停止
- 規模以外の差の表（層数、隠れ次元、注意方式、語彙・トークナイザの版、候補のトークン長、revision）

``run.py --dry-run`` は ``results/ablation/<model_set>/dry_run/`` に書き込むため、
既存の results を変えない
方針により、このスクリプトは実行しない。コマンドを組み立てて表示するだけ。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

ALLOWED_FAMILIES = ("qwen", "llama")
ALLOWED_STAGES = ("behavioral", "v1")
ALLOWED_SETS = ("scale_3b", "scale_7b")


class PreflightError(RuntimeError):
    """前提の検査に失敗したとき（コマンドは出さずに停止する）。"""


def load_yaml(path: str | Path) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def check_revisions(models: dict[str, Any], model_set: str, families: list[str]) -> dict[str, Any]:
    """対象 family の Base・Instruct の revision がすべて固定されていること。"""
    sets = models["model_sets"]
    if model_set not in sets:
        raise PreflightError(f"model set がない: {model_set}")
    out: dict[str, Any] = {}
    missing: list[str] = []
    for fam in families:
        cfg = sets[model_set].get(fam)
        if cfg is None:
            raise PreflightError(f"{model_set} に family がない: {fam}")
        for role in ("base", "instruct"):
            rev = cfg.get(f"{role}_revision")
            out[f"{fam}_{role}"] = {"model_id": cfg[role], "revision": rev}
            if not rev:
                missing.append(f"{model_set}/{fam}/{role}")
    if missing:
        raise PreflightError("revision_unpinned: " + ", ".join(missing))
    return out


def check_scope(families: list[str], stages: list[str], model_sets: list[str]) -> None:
    bad_f = [f for f in families if f not in ALLOWED_FAMILIES]
    bad_s = [s for s in stages if s not in ALLOWED_STAGES]
    bad_m = [m for m in model_sets if m not in ALLOWED_SETS]
    if bad_f or bad_s or bad_m:
        raise PreflightError(
            f"対象外の指定（family={bad_f}、stage={bad_s}、model_set={bad_m}）。"
            f"許可: family={list(ALLOWED_FAMILIES)}、stage={list(ALLOWED_STAGES)}、"
            f"model_set={list(ALLOWED_SETS)}"
        )


APPROVAL_MARKERS = {
    "author_approval_ref": "FUTURE_E3_7B_AUTHOR_APPROVAL",
    "gpu_admin_approval_ref": "FUTURE_E3_7B_GPU_ADMIN_APPROVAL",
}
DECISION_LOG_REF_RE = re.compile(r"^decision_log:([A-Za-z0-9][A-Za-z0-9_.-]{3,63})$")


def completed_3b_runs(
    results_root: Path, models: dict[str, Any], families: list[str], stages: list[str]
) -> tuple[list[str], list[str]]:
    """3B の完了を、実際の実行記録から確かめる（自己申告の文字列は見ない）。

    対象 family の Base・Instruct × Stage の各組について、``results_root`` 配下に、
    (1) ``dry_run`` でない ``*_manifest.json``（model_name が model_id、model_revision が
    固定した revision に一致。run_type が Stage 名で始まる）と、
    (2) 同じ接頭辞の ``*_summary.json`` で
    ``execution_success`` が真のものがあること。戻り値: (確認できた組, 確認できなかった組)。
    """
    sets = models["model_sets"]["scale_3b"]
    manifests = sorted(results_root.rglob("*_manifest.json")) if results_root.is_dir() else []
    found: list[str] = []
    missing: list[str] = []
    for fam in families:
        for role in ("base", "instruct"):
            model_id = sets[fam][role]
            revision = sets[fam].get(f"{role}_revision")
            for stage in stages:
                key = f"{fam}/{role}/{stage}"
                ok = False
                for mp in manifests:
                    try:
                        m = json.loads(mp.read_text(encoding="utf-8"))
                        sp = mp.with_name(mp.name.removesuffix("_manifest.json") + "_summary.json")
                        s = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
                    except (OSError, ValueError):
                        continue
                    if (
                        m.get("dry_run") is False
                        and m.get("model_name") == model_id
                        and revision
                        and m.get("model_revision") == revision
                        and str(m.get("run_type", "")).startswith(stage)
                        and s.get("execution_success") is True
                    ):
                        ok = True
                        break
                (found if ok else missing).append(key)
    return found, missing


def check_7b_gate(
    gate: dict[str, Any],
    *,
    root: Path,
    models: dict[str, Any],
    families: list[str],
    stages: list[str],
    decision_log: str | Path,
    results_root: str | Path,
) -> dict[str, Any]:
    """7B の開始条件 3 つを、**記録**で確かめる（U2。自己申告の文字列だけでは通さない）。

    1. 3B の完了: 対象 4 モデル × Stage の完了を ``results/ablation/scale_3b`` の実行記録
       （manifest と summary）で確認し、``scale_3b_completed`` が指す docs の記録ファイルが
       実在すること。
    2. 著者の承認: ``author_approval_ref``（``decision_log:ID``）を含み、
       ``FUTURE_E3_7B_AUTHOR_APPROVAL`` を含む行が決定ログにあること。
    3. GPU 管理者の承認: 同様に ``FUTURE_E3_7B_GPU_ADMIN_APPROVAL`` の行。

    承認の行は、決定ログ（git 管理）にあるという意味での記録であり、承認した人の本人確認までは
    しない。実施前に著者が行の内容を確認する。
    """
    from affective_empathy_eval.future_prereg import decision_log_has  # noqa: PLC0415

    gate = gate or {}
    problems: list[str] = []
    found, missing = completed_3b_runs(Path(root) / results_root, models, families, stages)
    if missing:
        problems.append("scale_3b_runs_not_confirmed: " + ", ".join(missing))
    rec = gate.get("scale_3b_completed")
    if not (rec and (Path(root) / str(rec)).is_file()):
        problems.append("scale_3b_completed: docs の完了記録のファイルが実在しない")
    refs: dict[str, str | None] = {}
    for key, marker in APPROVAL_MARKERS.items():
        raw = gate.get(key)
        m = DECISION_LOG_REF_RE.match(str(raw or ""))
        if not m:
            problems.append(f"{key}: 形式が不正（decision_log:ID）")
            refs[key] = None
            continue
        refs[key] = m.group(1)
        if not decision_log_has(Path(root) / decision_log, marker, m.group(1)):
            problems.append(f"{key}: 決定ログに {marker} と {m.group(1)} を含む行がない")
    if problems:
        raise PreflightError(
            "scale_7b_gate_incomplete: " + "; ".join(problems) + "（7B のコマンドは出さない。"
            "GPU 管理者の承認の根拠・手続きは未確定。管理者への確認が実施前の必須条件）"
        )
    return {"completed_3b_runs": found, "approval_rows": refs}


def build_commands(model_set: str, families: list[str], stages: list[str]) -> list[dict[str, str]]:
    """run.py のコマンド案（--dry-run 用と、承認後のみの本番用）。投入・実行はしない。"""
    cmds = []
    for fam in families:
        for stage in stages:
            base = (
                f"python -m affective_empathy_eval.run --stage {stage} --model-set {model_set} "
                f"--family {fam}"
            )
            cmds.append(
                {
                    "kind": "dry_run",
                    "model_set": model_set,
                    "family": fam,
                    "stage": stage,
                    "command": base + " --dry-run",
                }
            )
            cmds.append(
                {
                    "kind": "production_after_approval_only",
                    "model_set": model_set,
                    "family": fam,
                    "stage": stage,
                    "command": base + " --device cuda:0",
                }
            )
    return cmds


def architecture_row(model_id: str, revision: str) -> dict[str, Any]:
    """規模以外の差。ローカルの HF キャッシュだけから読む（ダウンロードしない）。無ければ None。"""
    row: dict[str, Any] = {"model_id": model_id, "pinned_revision": revision}
    try:
        from transformers import AutoConfig, AutoTokenizer  # noqa: PLC0415

        c = AutoConfig.from_pretrained(model_id, revision=revision, local_files_only=True)
        heads, kv = getattr(c, "num_attention_heads", None), getattr(c, "num_key_value_heads", None)
        row.update(
            num_layers=getattr(c, "num_hidden_layers", None),
            hidden_size=getattr(c, "hidden_size", None),
            attention_kind=("GQA" if (kv and heads and kv < heads) else "MHA") if heads else None,
            num_attention_heads=heads,
            num_key_value_heads=kv,
            vocab_size=getattr(c, "vocab_size", None),
        )
        tok = AutoTokenizer.from_pretrained(model_id, revision=revision, local_files_only=True)
        import transformers  # noqa: PLC0415

        row.update(
            tokenizer_class=type(tok).__name__,
            tokenizer_vocab=len(tok),
            transformers_version=transformers.__version__,
        )
        from affective_empathy_eval.state_space import (  # noqa: PLC0415
            va_candidates,
            vad_candidates,
        )

        for name, cands in (("va81", va_candidates()), ("vad729", vad_candidates())):
            lens = {len(tok(c["json_str"], add_special_tokens=False)["input_ids"]) for c in cands}
            row[f"candidate_token_length_{name}"] = sorted(lens)
        row["candidate_length_basis"] = (
            "standalone_tokenization(approx; joint tokenization differs)"
        )
    except Exception as e:  # noqa: BLE001
        row["unavailable"] = f"{type(e).__name__}: {e}"
    return row


def preflight(
    cfg: dict[str, Any],
    models: dict[str, Any],
    *,
    model_sets: list[str],
    families: list[str],
    stages: list[str],
    with_architecture: bool = False,
    root: Path = ROOT,
) -> dict[str, Any]:
    check_scope(families, stages, model_sets)
    result: dict[str, Any] = {"model_sets": {}, "commands": []}
    for ms in model_sets:
        revs = check_revisions(models, ms, families)
        if ms == "scale_7b":
            # 3B の完了は 3B の revision 固定が前提（check_revisions の後）
            result["scale_7b_gate_evidence"] = check_7b_gate(
                cfg["spec"].get("scale_7b_gate", {}),
                root=root,
                models=models,
                families=families,
                stages=stages,
                decision_log=cfg["experiment"]["decision_log"],
                results_root=cfg["spec"]["model_sets"]["scale_3b"]["output_root"],
            )
        entry: dict[str, Any] = {
            "revisions": revs,
            "output_root": cfg["spec"]["model_sets"][ms]["output_root"],
        }
        if with_architecture:
            entry["architecture"] = {
                k: architecture_row(v["model_id"], v["revision"]) for k, v in revs.items()
            }
        result["model_sets"][ms] = entry
        result["commands"].extend(build_commands(ms, families, stages))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/future_e3_scale.yaml")
    ap.add_argument("--model-set", action="append", choices=list(ALLOWED_SETS))
    ap.add_argument("--family", action="append")
    ap.add_argument("--stage", action="append")
    ap.add_argument(
        "--architecture", action="store_true", help="規模以外の差の表（ローカルキャッシュのみ）"
    )
    args = ap.parse_args(argv)
    cfg = load_yaml(args.config)
    models = load_yaml(cfg["spec"]["models_config"])
    try:
        res = preflight(
            cfg,
            models,
            model_sets=args.model_set or ["scale_3b"],
            families=args.family or cfg["spec"]["families"],
            stages=args.stage or cfg["spec"]["stages"],
            with_architecture=args.architecture,
        )
    except PreflightError as e:
        print(f"preflight_refused: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
