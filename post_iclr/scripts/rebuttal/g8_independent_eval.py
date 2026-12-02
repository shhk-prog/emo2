"""G8: 独立新規 192 ペアデータでの 2 段階検証(感度再校正 + 必要性再設計)。

事前登録: docs/rebuttal_g7_g8_design/g8_spec.md (§1〜§8)。
G6 の P-5(停止判定)は変更せず、独立な新規データセット(g8/data/g8_pairs.csv)で測定法の
成立を確認する別実験(replaces_primary_analysis: false)。

- 入力は ``g8_data_tools.py freeze`` により固定された ``g8_pairs.csv``・``g8_split.json``・
  ``g8_manifest.json`` に限定し、未固定・ハッシュ不一致は出力先を作る前に拒否する。
- Stage 1(Qwen2.5-1.5B-Instruct):
  - ``--phase discovery``: Discovery 96 ペアで G6 の 12 構成(感度: P-0〜P-3)と G7 の
    pre_A 4 構成(必要性: N-0〜N-3、Discovery 内 fit/eval 分割)を評価し、辞書式で 1 構成を選ぶ。
  - ``--phase confirmation``: Discovery で 1 構成が選ばれた場合に限り、Confirmation 96 ペアで
    その 1 構成の感度と、Discovery 全体で fit した部分空間による pre_A 必要性を評価する。
- Stage 2(Llama-3.2-3B-Instruct):
  - ``spec.model.expected_chat_template_sha256`` を実行時に照合し、不一致なら即停止する(§7.3)。
  - Stage 1 Confirmation が完了し ``stage1_gate_passed: true`` でなければ本番を拒否(§7.4)。

GPU 実行は ``--approval-ref`` と SLURM のジョブ ID が必須。AI は GPU 実行を行わない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g5_e4_redesign as g5  # noqa: E402
import g6_sensitivity as g6  # noqa: E402
import g7_necessity as g7  # noqa: E402
import g8_data_tools as g8data  # noqa: E402
import u0_config as cfgmod  # noqa: E402
import u0_gates as gates  # noqa: E402
import u0_model as um  # noqa: E402
import u0_multimodel as umm  # noqa: E402
import u0_protection as prot  # noqa: E402
import u0_runs as runs  # noqa: E402
import u0_split as sp  # noqa: E402
import u0_stats as st  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "scripts/rebuttal/g8_independent_eval.py"
EXIT_REFUSED = 3
AXES = ("V", "A")

LABEL_ESTABLISHED = "method_established_independent"
LABEL_NOT_ESTABLISHED = "method_not_established_independent"

INTERPRETATION_CONSTRAINTS = [
    "G8 は独立新規 192 ペアでの測定法検証であり、G6 の P-5 停止判定や主解析を置き換えない。",
    "段階 1 の成立は『新規データでの測定法の成立』であり、情動の因果表現の特定を意味しない。",
    "段階 2(Llama-3.2-3B-Instruct)は、段階 1 の成立を前提とした異系列一般化の記述である。",
    "符号 σ は G6・G7 と同じ事前固定表(AIPSY_EXPECTED_DIRECTION v1.0.0)であり、"
    "結果を見て変更しない。",
    "A 軸の自然な差が期待方向と逆であっても符号は変更せず、"
    "P-0a/N-0a 不成立(not_evaluable)として記録する。",
]


class G8EvalError(RuntimeError):
    """G8 のデータ固定・ゲート・設定・チャットテンプレート照合の違反。"""


# ====================================================================== 検証・設定変換
def _necessity_spec_view(spec: dict[str, Any]) -> dict[str, Any]:
    """G8 の spec から G7 の純粋関数が受け取る形式の spec ビューを構築する。"""
    return {
        "sites": {
            "n_layers": int(spec["sites"]["n_layers"]),
            "layers": dict(spec["sites"]["layers"]),
            "span_len": int(spec["sites"]["span_len"]),
            "positions": list(spec["necessity_sites"]["positions"]),
        },
        "configs": {
            "registered_config_ids": list(spec["necessity_sites"]["registered_config_ids"])
        },
        "necessity": dict(spec["necessity"]),
        "criteria": dict(spec["necessity_criteria"]),
        "sign_table": dict(spec["sign_table"]),
        "axes": list(spec["axes"]),
        "stats": dict(spec["stats"]),
    }


def verify_frozen_g8_data(spec: dict[str, Any], base: Path = PROJECT_ROOT) -> dict[str, Any]:
    """``g8_data_tools.py freeze`` 済みデータを読み込み、全ハッシュを検証する。"""
    d = spec["data"]
    pairs_p = Path(d["pairs_csv"])
    split_p = Path(d["split_json"])
    manifest_p = Path(d["manifest_json"])
    pairs_p = pairs_p if pairs_p.is_absolute() else base / pairs_p
    split_p = split_p if split_p.is_absolute() else base / split_p
    manifest_p = manifest_p if manifest_p.is_absolute() else base / manifest_p

    missing = [str(p) for p in (pairs_p, split_p, manifest_p) if not p.is_file()]
    if missing:
        raise G8EvalError(
            "G8 の固定済みデータが見つからない"
            f"(先に g8_data_tools.py freeze を完了すること): {missing}"
        )
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    if manifest.get("frozen") is not True:
        raise G8EvalError("g8_manifest.json の frozen が true ではない")
    split_doc = json.loads(split_p.read_text(encoding="utf-8"))
    df = pd.read_csv(pairs_p)

    # ファイル SHA-256・内容ハッシュ・分割ハッシュをすべて再計算して照合
    actual_csv_sha = g8data.sha256_file(pairs_p)
    if actual_csv_sha != manifest.get("pairs_csv_sha256"):
        raise G8EvalError("g8_pairs.csv の SHA-256 が g8_manifest.json と一致しない")
    actual_ds_sha = g8data.dataset_hash(df)
    if actual_ds_sha != manifest.get("dataset_sha256"):
        raise G8EvalError("g8_pairs.csv の dataset_sha256 が g8_manifest.json と一致しない")
    actual_sp_sha = g8data.split_hash(df)
    if actual_sp_sha != manifest.get("split_sha256") or actual_sp_sha != split_doc.get(
        "split_sha256"
    ):
        raise G8EvalError("分割ハッシュが g8_manifest.json / g8_split.json と一致しない")

    disc = sorted(df.loc[df["eval_split"] == "discovery", "pair_id"].astype(str))
    conf = sorted(df.loc[df["eval_split"] == "confirmation", "pair_id"].astype(str))
    if disc != sorted(split_doc.get("discovery", [])) or conf != sorted(
        split_doc.get("confirmation", [])
    ):
        raise G8EvalError("g8_pairs.csv と g8_split.json の discovery/confirmation が一致しない")
    exp_d = int(d["expected_n_discovery"])
    exp_c = int(d["expected_n_confirmation"])
    if len(disc) != exp_d or len(conf) != exp_c:
        raise G8EvalError(
            f"分割件数 ({len(disc)}/{len(conf)}) が期待 ({exp_d}/{exp_c}) と一致しない"
        )
    sp.verify_split(disc, conf, [*disc, *conf])

    # G6・G7 の関数が使う列名 target_emotion_aff を付与(元の emotion 列は保持)
    df = df.copy()
    df["target_emotion_aff"] = df["emotion"].astype(str)
    return {
        "df": df,
        "manifest": manifest,
        "split": split_doc,
        "pairs_path": pairs_p,
        "split_path": split_p,
        "manifest_path": manifest_p,
    }


def verify_chat_template_sha256(engine: Any, spec: dict[str, Any]) -> dict[str, Any]:
    """``expected_chat_template_sha256`` が設定されている場合、実測値と照合する(§7.3)。"""
    expected = (spec.get("model") or {}).get("expected_chat_template_sha256")
    info = engine.model_info()
    observed = info.get("chat_template_sha256")
    if expected is not None and observed != str(expected):
        raise G8EvalError(
            f"チャットテンプレートの SHA-256 が固定値と一致しない: "
            f"want={expected}, observed={observed}"
        )
    return {
        "expected": expected,
        "observed": observed,
        "matched": expected is None or observed == expected,
    }


def load_stage1_gate(stage1_dir: Path) -> dict[str, Any]:
    """Stage 1 の Confirmation run を検証し、Stage 2 へ進めるか確認する(§7.4)。"""
    d = Path(stage1_dir)
    if runs.run_state(d) != "completed":
        raise gates.GateError("stage1_incomplete", f"Stage 1 run が完了していない: {d}")
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if (
        m.get("experiment_id") != "g8"
        or m.get("g8_stage") != "stage1"
        or m.get("g8_phase") != "confirmation"
    ):
        raise gates.GateError("stage1_wrong_run", "G8 Stage 1 の Confirmation run ではない")
    s_path = d / "summary.json"
    if not s_path.is_file():
        raise gates.GateError("stage1_summary_missing", f"Stage 1 の summary.json がない: {d}")
    summary = json.loads(s_path.read_text(encoding="utf-8"))
    passed = bool((summary.get("g8_final") or {}).get("stage1_gate_passed"))
    if not passed:
        raise gates.GateError(
            "stage1_not_established",
            "Stage 1 で測定法が成立していないため、Stage 2(異系列 3B)には進まない(g8_spec.md §7.4)",
        )
    return {
        "run_id": d.name,
        "manifest_sha256": hashlib.sha256((d / "manifest.json").read_bytes()).hexdigest(),
        "summary_sha256": hashlib.sha256(s_path.read_bytes()).hexdigest(),
        "g8_final": summary["g8_final"],
    }


def load_discovery_selection(discovery_dir: Path) -> dict[str, Any]:
    """同一 stage の Discovery run の selection.json を検証して返す。"""
    d = Path(discovery_dir)
    if runs.run_state(d) != "completed":
        raise gates.GateError("discovery_incomplete", f"Discovery run が完了していない: {d}")
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if m.get("experiment_id") != "g8" or m.get("g8_phase") != "discovery":
        raise gates.GateError("discovery_wrong_run", "G8 の Discovery run ではない")
    sp_file = d / "selection.json"
    if not sp_file.is_file():
        raise gates.GateError("selection_missing", f"selection.json がない: {d}")
    sel = json.loads(sp_file.read_text(encoding="utf-8"))
    sel["_sha256"] = hashlib.sha256(sp_file.read_bytes()).hexdigest()
    sel["_run_id"] = d.name
    sel["_stage"] = m.get("g8_stage")
    return sel


def select_config_for_axes(
    results: dict[str, Any], configs: list[dict[str, Any]], target_axes: list[str]
) -> dict[str, Any]:
    """事前固定の辞書式優先順位で、``target_axes`` がすべて成功する最初の構成を選ぶ。"""
    passing_target: list[str] = []
    passing_both: list[str] = []
    for c in configs:
        cid = c["config_id"]
        r = results[cid]
        if all(r["axes"][ax]["axis_status"] == "success" for ax in target_axes):
            passing_target.append(cid)
        if r["all_axes_success"]:
            passing_both.append(cid)
    return {
        "target_axes": list(target_axes),
        "selected": passing_target[0] if passing_target else None,
        "n_passing_target_axes": len(passing_target),
        "passing_target_axes_config_ids": passing_target,
        "n_passing_both_axes": len(passing_both),
        "passing_both_axes_config_ids": passing_both,
    }


def final_g8_verdict(
    sens_results: dict[str, Any],
    selected_id: str,
    target_axes: list[str],
    nec_results: dict[str, Any],
) -> dict[str, Any]:
    """Confirmation の 1 構成の感度判定と、必要性判定の統合記録。"""
    r = sens_results[selected_id]
    target_ok = all(r["axes"][ax]["axis_status"] == "success" for ax in target_axes)
    both_ok = bool(r["all_axes_success"])
    nec_target_ok = any(
        all(nr["axes"][ax]["axis_status"] == "success" for ax in target_axes)
        for nr in nec_results.values()
    )
    return {
        "selected_config_id": selected_id,
        "target_axes": list(target_axes),
        "sensitivity_target_axes_passed": target_ok,
        "sensitivity_both_axes_passed": both_ok,
        "necessity_any_config_target_axes_passed": nec_target_ok,
        "stage1_gate_passed": target_ok,
        "g8_status": LABEL_ESTABLISHED if target_ok else LABEL_NOT_ESTABLISHED,
        "per_axis_sensitivity_status": {ax: r["axes"][ax]["axis_status"] for ax in AXES},
    }


# ====================================================================== CLI / 実行
def parse_args(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/rebuttal_g8_eval_stage1.yaml")
    ap.add_argument("--run-kind", choices=cfgmod.RUN_KINDS, required=True)
    ap.add_argument("--phase", choices=("discovery", "confirmation"), default="discovery")
    ap.add_argument("--discovery-run-dir", default=None)
    ap.add_argument("--stage1-run-dir", default=None)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--approval-ref", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--output-root", default=None)
    ap.add_argument("--preflight", action="store_true")
    return ap.parse_args(argv)


def preflight_report(
    cfg: dict[str, Any],
    run_kind: str,
    approval_ref: str | None,
    phase: str | None = None,
    environ=None,
    env_probe=None,
    base: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    problems: list[str] = []
    try:
        gates.enforce(cfg, run_kind, approval_ref, environ, phase=phase, env_probe=env_probe)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        problems.append(str(e))
    reg: dict[str, Any] = {}
    try:
        configs = g6.build_configs(cfg["spec"])
        nec_configs = g7.build_configs(_necessity_spec_view(cfg["spec"]))
        reg = {
            "n_sensitivity_configs": len(configs),
            "sensitivity_registry_sha256": g6.registry_sha256(configs),
            "n_necessity_configs": len(nec_configs),
            "necessity_registry_sha256": g7.registry_sha256(nec_configs),
        }
    except Exception as e:  # noqa: BLE001
        problems.append(f"構成の検査に失敗: {e}")
    frozen_info: dict[str, Any] = {"ok": False}
    try:
        loaded = verify_frozen_g8_data(cfg["spec"], base=base)
        frozen_info = {
            "ok": True,
            "n_pairs": len(loaded["df"]),
            "dataset_sha256": loaded["manifest"]["dataset_sha256"],
            "split_sha256": loaded["manifest"]["split_sha256"],
        }
    except Exception as e:  # noqa: BLE001
        frozen_info = {"ok": False, "error": str(e)}
        if run_kind != "cpu_test":
            problems.append(str(e))
    if cfg["spec"].get("stage") == "stage2" and run_kind == "production":
        s1 = (cfg.get("upstream") or {}).get("stage1_confirmation_run")
        if not cfgmod.is_pending(s1):
            try:
                p = Path(s1)
                load_stage1_gate(p if p.is_absolute() else base / p)
            except gates.GateError as e:
                problems.append(str(e))
    if phase == "confirmation" and run_kind == "production":
        dd = (cfg.get("upstream") or {}).get("discovery_run")
        if not cfgmod.is_pending(dd):
            try:
                p = Path(dd)
                sel = load_discovery_selection(p if p.is_absolute() else base / p)
                if sel["selected"] is None:
                    problems.append(
                        "Discovery で構成が選ばれていない(P-5)。Confirmation に進まない"
                    )
            except gates.GateError as e:
                problems.append(str(e))
    return {
        "run_kind": run_kind,
        "stage": cfg["spec"].get("stage"),
        "phase": phase,
        "ready": not problems,
        "problems": problems,
        "frozen_data": frozen_info,
        "registry": reg,
        "pending": cfgmod.pending_keys(cfg, run_kind, phase),
    }


def build_engine(cfg: dict[str, Any]):
    from affective_empathy_eval.models.registry import get_registry

    spec, rt = cfg["spec"], cfg["runtime"]
    cfgpath = str(PROJECT_ROOT / spec["model"]["models_config"])
    registry = get_registry(cfgpath, spec["model"]["model_set"])
    model_id = (
        registry.get_family(spec["model"]["family"])
        .get_model_spec(spec["model"]["variant"])
        .model_id
    )
    bundle = umm.load_pinned_model_from_set(
        model_id,
        rt["device"],
        models_config=cfgpath,
        model_set=spec["model"]["model_set"],
    )
    return g7.AblationHFEngine(
        bundle,
        layer=int(spec["sites"]["layers"]["single"][0]),
        space="va81",
        batch_size=int(rt["batch_size"]),
        numerics=um.Numerics.from_spec(spec),
        format_type=umm.resolve_prompt_format(spec),
    )


def execute(
    cfg: dict[str, Any],
    args,
    *,
    engine=None,
    world: pd.DataFrame | None = None,
    u0_cfg=None,
    env_probe=None,
    base: Path = PROJECT_ROOT,
) -> Path:
    spec, exp, up = cfg["spec"], cfg["experiment"], cfg["upstream"]
    run_kind = args.run_kind
    phase = "discovery" if run_kind == "dry_run" else args.phase
    stage = str(spec["stage"])
    gates.check_gpu_preconditions(run_kind, args.approval_ref)
    env_record = gates.check_environment_pin(cfg, run_kind, env_probe)
    if u0_cfg is None:
        u0_cfg = yaml.safe_load((PROJECT_ROOT / exp["u0_config"]).read_text(encoding="utf-8"))

    sens_configs = g6.build_configs(spec)
    sens_reg_sha = g6.registry_sha256(sens_configs)
    nec_spec = _necessity_spec_view(spec)
    nec_configs = g7.build_configs(nec_spec)
    nec_reg_sha = g7.registry_sha256(nec_configs)
    tau = float(up["identity_tolerance"])
    if tau != 0.0:
        raise G8EvalError("identity_tolerance は 0.0 に固定(緩めない)")

    upstream_runs: list[dict[str, Any]] = []
    stage1_gate_info: dict[str, Any] | None = None
    if stage == "stage2" and run_kind == "production":
        s1_dir = Path(up["stage1_confirmation_run"])
        s1_dir = s1_dir if s1_dir.is_absolute() else base / s1_dir
        stage1_gate_info = load_stage1_gate(s1_dir)
        upstream_runs.append(
            {
                "run_id": stage1_gate_info["run_id"],
                "manifest_sha256": stage1_gate_info["manifest_sha256"],
                "relation": "stage1_confirmation_gate",
            }
        )

    selection: dict[str, Any] | None = None
    if phase == "confirmation" and run_kind != "dry_run":
        if run_kind == "production" or not cfgmod.is_pending(up.get("discovery_run")):
            ddir = Path(up["discovery_run"])
            ddir = ddir if ddir.is_absolute() else base / ddir
            selection = load_discovery_selection(ddir)
            if selection.get("_stage") != stage:
                raise G8EvalError(
                    f"Discovery の stage ({selection.get('_stage')}) と一致しない ({stage})"
                )
            if selection["registry_sha256"] != sens_reg_sha:
                raise G8EvalError("Discovery と構成の登録ハッシュが一致しない")
            if selection["selected"] is None:
                raise G8EvalError("Discovery で構成が選ばれていない(P-5)。Confirmation へ進まない")
            upstream_runs.append(
                {
                    "run_id": selection["_run_id"],
                    "manifest_sha256": hashlib.sha256(
                        (ddir / "manifest.json").read_bytes()
                    ).hexdigest(),
                    "relation": "discovery_selection",
                }
            )

    frozen_bundle = None
    if world is None:
        frozen_bundle = verify_frozen_g8_data(spec, base=base)
        pairs = frozen_bundle["df"]
    else:
        pairs = world.copy()
        if "target_emotion_aff" not in pairs.columns and "emotion" in pairs.columns:
            pairs["target_emotion_aff"] = pairs["emotion"].astype(str)

    spec_sha = cfgmod.spec_sha256(cfg)
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()
    root = args.output_root or (
        exp["cpu_test_output_root"] if run_kind == "cpu_test" else exp["output_root"]
    )
    run = runs.U0Run.allocate(
        root,
        exp["analysis"],
        "g8",
        run_kind,
        run_id=args.run_id,
        git_sha=runs.git_head_sha(),
        config_sha256=cfg_hash,
        pattern=u0_cfg["run_id"]["pattern"],
    )
    rel_out = (
        str(run.out_dir.resolve().relative_to(PROJECT_ROOT))
        if PROJECT_ROOT in run.out_dir.resolve().parents
        else None
    )
    declared: list[str] = []
    if frozen_bundle is not None and run_kind != "cpu_test":
        for p in (
            frozen_bundle["pairs_path"],
            frozen_bundle["split_path"],
            frozen_bundle["manifest_path"],
        ):
            run.register_input(p)
            declared.append(str(p))

    before = prot.protection_from_config(u0_cfg, run_output_dir=rel_out, declared_inputs=declared)
    run.protection_probe = lambda: prot.compare_digests_from_config(
        u0_cfg,
        before,
        prot.protection_from_config(u0_cfg, run_output_dir=rel_out, declared_inputs=declared),
    )
    approval = None
    if run_kind != "cpu_test":
        approval = gates.build_approval_record(
            run_kind,
            args.approval_ref,
            run.run_id,
            gates.conditions_from_env(sys.argv, cfg["runtime"].get("device") or "", None),
        )
    code_state = runs.build_code_state(
        SCRIPT, [(args.config, "config"), (exp["u0_config"], "config")]
    )
    environment = runs.build_environment(cfg["runtime"].get("device") or "cpu", run_kind)

    with run:
        run.begin(
            command=list(sys.argv),
            code_state=code_state,
            environment=environment,
            protection_before=before,
            config_path=args.config,
            config_sha256=cfg_hash,
            seeds={
                "bootstrap": spec["stats"]["bootstrap"]["seed"],
                "donor": up["random_donor_spec"]["seed"],
                "random_subspace": spec["necessity"]["random_control"]["seed"],
            },
            approval=approval,
            spec_ref={"path": args.config, "sha256": spec_sha},
            upstream_runs=upstream_runs,
            extra={
                "determinism": gates.determinism_record(),
                "environment_pin": env_record,
                "numerics": um.Numerics.from_spec(spec).as_dict(),
                "g8_stage": stage,
                "g8_phase": phase,
                "sensitivity_registry_sha256": sens_reg_sha,
                "necessity_registry_sha256": nec_reg_sha,
            },
        )
        disc_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "discovery"]
        conf_idx = [i for i in range(len(pairs)) if pairs["eval_split"].iloc[i] == "confirmation"]
        disc_ids = sorted(pairs["pair_id"].iloc[disc_idx].astype(str))
        conf_ids = sorted(pairs["pair_id"].iloc[conf_idx].astype(str))
        sp.verify_split(disc_ids, conf_ids, [*disc_ids, *conf_ids])

        if run_kind == "dry_run":
            n_dry = int(exp["dry_run_n_pairs"])
            eval_idx = disc_idx[:n_dry]
        else:
            eval_idx = disc_idx if phase == "discovery" else conf_idx
        used_ids = set(pairs["pair_id"].iloc[eval_idx].astype(str))
        if phase == "discovery" and used_ids & set(conf_ids):
            raise sp.ConfirmationLeakError("Discovery に Confirmation ペアが含まれる")
        if phase == "confirmation" and run_kind != "dry_run" and used_ids & set(disc_ids):
            raise sp.ConfirmationLeakError("Confirmation に Discovery ペアが含まれる")
        rows = pairs.iloc[eval_idx].reset_index(drop=True)

        if engine is None:
            engine = build_engine(cfg)
        tpl_check = verify_chat_template_sha256(engine, spec)
        run.write_json("chat_template_check.json", tpl_check)
        want = um.Numerics.from_spec(spec)
        if getattr(engine, "numerics", None) != want:
            raise RuntimeError(
                "quality_gate_failed:numerics_mismatch "
                f"{getattr(engine, 'numerics', None)} != {want}"
            )
        n_layers = int(getattr(engine, "n_layers", spec["sites"]["n_layers"]))
        if n_layers != int(spec["sites"]["n_layers"]):
            raise G8EvalError(f"モデルの層数 {n_layers} が spec.sites.n_layers と一致しない")

        # 数値規約(pad_to)の事前検査
        check_rows = (
            pairs.iloc[disc_idx + conf_idx]
            if phase == "confirmation" and run_kind != "dry_run"
            else rows
        )
        items = []
        for _, r in check_rows.iterrows():
            items += [(r["text_neu"], "self"), (r["text_aff"], "self")]
        numerics_report = engine.validate_numerics(items)
        run.write_json("numerics.json", {"evaluation": numerics_report, "spec_sha256": spec_sha})

        # ---- 1) 感度評価(G6 準拠)
        eval_sens_configs = sens_configs
        if selection is not None:
            eval_sens_configs = [c for c in sens_configs if c["config_id"] == selection["selected"]]
        t0 = time.time()
        sens_inputs, sens_positions = g6.collect_pair_inputs(
            engine,
            rows,
            eval_sens_configs,
            n_layers,
            int(spec["sites"]["span_len"]),
            pre_a_state=spec["sites"].get("pre_A_state", "row_wise"),
        )
        n_id = (
            min(int(exp["identity_check_n_pairs"]["dry_run"]), len(sens_inputs))
            if run_kind == "dry_run"
            else min(int(exp["identity_check_n_pairs"]["production"]), len(sens_inputs))
        )
        pos_all = sorted(
            {c["position"] for c in eval_sens_configs}, key=["prompt_end", "pre_V", "pre_A"].index
        )
        pre_clean = []
        for pi in sens_inputs[:n_id]:
            neu = {}
            for pos in pos_all:
                e = pi[pos]
                neu[pos] = engine.expected_site(
                    e["p_neu"], layers=[0], positions=e["positions_neu"][-1:], patch=None
                )
            pre_clean.append({"neu": neu})
        sens_id_chk = g6.identity_precheck(
            engine, sens_inputs[:n_id], eval_sens_configs, pre_clean, tau
        )
        run.write_json("sensitivity_identity_check.json", sens_id_chk)
        if sens_id_chk["within_tolerance"] is False:
            raise g6.IdentityGateError(sens_id_chk)

        # ---- 2) 必要性評価(G7 準拠: pre_A 4 構成)
        if phase == "discovery" or run_kind == "dry_run":
            fit_pos, eval_pos = g7.split_fit_eval(rows)
            nec_all_inputs = g7.collect_inputs(
                engine, rows, nec_configs, int(spec["sites"]["span_len"])
            )
            nec_fit_inputs = [nec_all_inputs[i] for i in fit_pos]
            nec_eval_inputs = [nec_all_inputs[i] for i in eval_pos]
        else:
            # Confirmation: Discovery 96 全体で Q・μ_neu を推定し、Confirmation 96 で評価(漏洩なし)
            disc_rows = pairs.iloc[disc_idx].reset_index(drop=True)
            nec_fit_inputs = g7.collect_inputs(
                engine, disc_rows, nec_configs, int(spec["sites"]["span_len"])
            )
            nec_eval_inputs = g7.collect_inputs(
                engine, rows, nec_configs, int(spec["sites"]["span_len"])
            )
        sub = g7.fit_subspaces(nec_fit_inputs, nec_spec)
        run.write_json(
            "subspace_diagnostics.json",
            {
                "per_layer": {str(k): v for k, v in sub["diag"].items()},
                "n_fit": len(nec_fit_inputs),
                "n_eval": len(nec_eval_inputs),
            },
        )
        nec_raw = g7.evaluate(engine, nec_eval_inputs, nec_configs, sub, nec_spec)
        nec_id_chk = g7.identity_report(nec_raw, tau)
        run.write_json("necessity_identity_check.json", nec_id_chk)
        if not nec_id_chk["within_tolerance"]:
            raise g7.IdentityGateError(nec_id_chk)

        model_name = f"{spec['model']['family']}_{spec['model']['variant']}"
        if run_kind == "dry_run":
            donors_dry = g5.random_donors(len(sens_inputs), up["random_donor_spec"])[
                : min(4, len(sens_inputs))
            ]
            _discarded = g6.evaluate_configs(
                engine,
                sens_inputs,
                eval_sens_configs,
                donors_dry,
                [],
                tolerance=tau,
                reference_positions=list(spec["reference_all_layers"]["positions"]),
                n_recipients=len(donors_dry),
            )
            del _discarded
            run.write_json(
                "dry_run_check.json",
                {
                    "stage": stage,
                    "n_pairs": len(rows),
                    "sensitivity_identity_max_abs_diff": sens_id_chk["max_gated_abs_diff"],
                    "necessity_identity_max_abs_diff": nec_id_chk["max_abs_diff"],
                    "chat_template_check": tpl_check,
                    "numerics": numerics_report,
                    "elapsed_seconds": time.time() - t0,
                    "note": "dry_run: 技術検証のみ。効果は保存しない",
                },
            )
            run.write_json("engine_info.json", engine.model_info())
            run.finish(
                "completed",
                protection_check=run.protection_probe(),
                negative_result_saved=True,
                scientific_verdict=None,
                notes="dry_run: 判定は行わない",
            )
            return run.out_dir

        # ---- 本番 / cpu_test の全評価
        donors = g5.random_donors(len(sens_inputs), up["random_donor_spec"])
        log: list[dict[str, Any]] = []
        sens_raw = g6.evaluate_configs(
            engine,
            sens_inputs,
            eval_sens_configs,
            donors,
            log,
            tolerance=tau,
            reference_positions=[
                p for p in spec["reference_all_layers"]["positions"] if p in pos_all
            ],
        )
        emotions = rows["target_emotion_aff"].astype(str).tolist()
        sens_results = g6.compute_config_results(sens_raw, eval_sens_configs, spec, emotions)
        ref = g6.reference_all_layers_summary(
            sens_raw, spec, list(sens_raw["reference_all_layers"])
        )
        nec_results = g7.compute_config_results(nec_raw, nec_configs, nec_spec)
        target_axes = list(spec["selection"]["target_axes"])

        summary: dict[str, Any] = {
            "summary_schema_version": 1,
            "experiment_id": "g8",
            "run_id": run.run_id,
            "stage": stage,
            "phase": phase,
            "model": model_name,
            "scientific_verdict": "inconclusive",
            "verdict_reasons": ["independent_method_validation_not_confirmatory_hypothesis_test"],
            "replaces_primary_analysis": False,
            "negative_result": False,
            "interpretation_constraints": INTERPRETATION_CONSTRAINTS,
            "chat_template_check": tpl_check,
            "sensitivity_results": sens_results,
            "reference_all_layers": ref,
            "necessity_results": nec_results,
            "numerics": numerics_report,
            "data_manifest": frozen_bundle["manifest"] if frozen_bundle else {"synthetic": True},
            "spec_ref": {"path": args.config, "sha256": spec_sha},
        }
        if phase == "discovery":
            sel = select_config_for_axes(sens_results, sens_configs, target_axes)
            sel_doc = {
                "stage": stage,
                "phase": "discovery",
                "run_id": run.run_id,
                "registry_sha256": sens_reg_sha,
                **sel,
                "priority_order": [c["config_id"] for c in sens_configs],
            }
            run.write_json("selection.json", sel_doc)
            summary["selection"] = sel_doc
            summary["negative_result"] = sel["selected"] is None
        else:
            selected_id = eval_sens_configs[0]["config_id"]
            g8_final = final_g8_verdict(sens_results, selected_id, target_axes, nec_results)
            summary["g8_final"] = g8_final
            summary["selected_from"] = {
                "discovery_run_id": selection["_run_id"] if selection else None,
                "selection_sha256": selection["_sha256"] if selection else None,
            }
            if stage1_gate_info is not None:
                summary["stage1_gate"] = stage1_gate_info
            summary["negative_result"] = not g8_final["stage1_gate_passed"]

        st.assert_confirmatory_free(summary, "summary")
        run.write_csv(
            "sensitivity_results_table.csv",
            g6.build_results_table(sens_results, run_id=run.run_id, model=model_name, phase=phase),
        )
        run.write_csv(
            "necessity_results_table.csv",
            g7.build_results_table(nec_results, run_id=run.run_id, model=model_name),
        )
        run.write_json("summary.json", summary)
        run.write_csv("records.csv", pd.DataFrame(log))
        run.write_json("engine_info.json", engine.model_info())
        gates.assert_negative_result_saved(
            run, ("sensitivity_results_table.csv", "necessity_results_table.csv", "summary.json")
        )
        run.finish(
            "completed",
            protection_check=run.protection_probe(),
            negative_result_saved=True,
            scientific_verdict="inconclusive",
            extra={
                "g8_stage": stage,
                "g8_phase": phase,
                "sensitivity_registry_sha256": sens_reg_sha,
            },
        )
    return run.out_dir


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, _ = cfgmod.load_config(PROJECT_ROOT / args.config)
    cfg = cfgmod.with_runtime(
        cfg,
        {
            "device": args.device,
            "batch_size": args.batch_size,
            "run_kind": args.run_kind,
            "approval_ref": args.approval_ref,
            "phase": args.phase,
        },
    )
    if args.discovery_run_dir:
        cfg["upstream"]["discovery_run"] = args.discovery_run_dir
    if args.stage1_run_dir:
        cfg["upstream"]["stage1_confirmation_run"] = args.stage1_run_dir
    phase = None if args.run_kind == "dry_run" else args.phase
    if args.preflight:
        report = preflight_report(cfg, args.run_kind, args.approval_ref, phase=phase)
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        return 0 if report["ready"] else EXIT_REFUSED
    try:
        gates.enforce(cfg, args.run_kind, args.approval_ref, phase=phase)
    except (cfgmod.PendingConfigError, gates.GateError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return EXIT_REFUSED
    if args.run_kind == "cpu_test":
        eng = g7.AblationSyntheticEngine(
            layer=20, n_layers=28, peak_layer=20, numerics=um.Numerics.from_spec(cfg["spec"])
        )
        out = execute(cfg, args, engine=eng, world=g6.synthetic_world(40))
    else:
        out = execute(cfg, args)
    print(f"[OK] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
