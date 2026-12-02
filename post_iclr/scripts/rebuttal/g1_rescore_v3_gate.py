#!/usr/bin/env python3
"""G1-b: V3 RQ1 State Induction Gate の再採点（候補ごとの summed log-likelihood を保存する）。

v3/primary/run_rq1_state_induction.py の run_real_state_induction を、RQ1 本番 main() と同じ引数
（configs/v3_experiments.yaml の alpha 格子・分割比・seed・対照本数・閾値、レジストリの
revision 固定モデル、層 = round(relative_depth * (L-1))）でそのまま呼ぶ。raw_recorder で各尤度計算
（train の Self/Reader、test の clean neutral / clean affective / d_V・d_A 注入の alpha 格子 /
random・orthogonal 対照 K 本 / 部分空間除去 / Topic clean・注入）の候補ごとの summed LL と
トークン数を受け取り、条件タグと一緒に保存する。介入やゲート判定のコードは複製しない。

出力（results/rebuttal/g1_scoring/<run_id>/v3_gate/<family>/、ReanalysisRun）:
  records.csv          尤度計算 1 回 = 1 行の条件タグ（phase, condition, pair_id, axis, alpha, ...）
  raw_va.npz           81 VA 候補の summed LL / トークン数（records.csv の VA 行と同順）
  raw_topic.npz        Topic 候補の summed LL / トークン数（records.csv の TOPIC 行と同順）
  rq1_results.json     run_real_state_induction の戻り値とゲート判定（本番 run のみ）
  reproducibility_vs_primary.csv  既存 v3_rq1_results.json とのゲート量の比較（本番 run のみ）
  structure_check.csv  記録数・形状の構造チェック（VA 2182・Topic 174 など）。不合格なら run を
                       合格扱いにしない（結果は保存したまま、manifest status=verification_failed）
  model_info.json      実行環境（ホスト・OS・GPU・torch/CUDA/cuDNN・実際の dtype・attention 実装）
                       と、実行に関わる Python ファイルの SHA-256（code_sha256）

終了コード: 0 = 正常、1 = 構造チェック不合格、2 = ゲート判定が主解析と異なる（非再現。結果は
そのまま保存し隠さない）、3 = 実行前の GPU 確認に失敗（run は作らない）。

--dry-run はモデル重みを読まない。同じスキーマの合成記録を作り、後処理の入力構造を確認する。
tokenizer がローカル HF キャッシュにあれば local_files_only=True で読み、候補トークン数を実測する。
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import (  # noqa: E402,F401  (PROJECT_ROOT: sys.path にプロジェクトルートを入れる)
    PROJECT_ROOT,
    code_bundle_sha256,
    collect_code_hashes,
    collect_g1b_environment,
    git_path_states,
    preflight_cuda_problems,
    v3_gate_structure_checks,
)

from affective_empathy_eval.data import load_v3_matched_pair_table  # noqa: E402
from affective_empathy_eval.likelihood import (  # noqa: E402
    build_va_candidates,
    canonicalize_prompt_candidate_boundary,
    prepare_joint_sequence_with_boundary,
    validate_sequence_likelihood_protocol,
)
from affective_empathy_eval.models.registry import (  # noqa: E402
    get_registry,
    resolve_architecture_dims,
    resolve_instruct_target_from_args,
)
from affective_empathy_eval.prompts import TOPIC_OPTIONS, TaskType, build_prompt  # noqa: E402
from affective_empathy_eval.reanalysis import ReanalysisRun, load_config, resolve  # noqa: E402

DEFAULT_G1_CONFIG = "configs/rebuttal_g1_scoring.yaml"
TAG_COLUMNS = [
    "record_index",
    "phase",
    "condition",
    "pair_id",
    "row_id",
    "axis",
    "alpha",
    "control_k",
    "candidate_space",
    "space_index",
]
# gate の比較に使う RQ1 結果のキー（CI 付き）
GATE_RESULT_KEYS = [
    "slope_v_ci",
    "slope_a_ci",
    "specificity_v_ci",
    "specificity_a_ci",
    "attenuation_ratio_v_ci",
    "attenuation_ratio_a_ci",
    "topic_tvd_v_ci",
    "topic_tvd_a_ci",
]


def topic_candidate_strings() -> list[str]:
    """run_real_state_induction と同じ Topic 候補文字列。"""
    return [f'{{"topic": "{opt}"}}' for opt in TOPIC_OPTIONS]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="G1-b: V3 RQ1 Gate 再採点（summed LL 保存）")
    p.add_argument("--config", default=DEFAULT_G1_CONFIG)
    p.add_argument("--model-set", default=None, help="既定は config の model_set")
    p.add_argument("--family", default=None, help="既定は config の v3_gate.family")
    p.add_argument("--layer", type=int, default=None, help="既定は relative_depth から算出")
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--dry-run", action="store_true", help="重みを読まず合成記録で出力構造を確認")
    p.add_argument("--run-id", default=None, help="本番では必須（未使用の run_id を明示する）")
    args = p.parse_args(argv)
    if not args.dry_run and not args.run_id:
        p.error("本番実行では --run-id が必須です（未使用の run_id を明示する）")
    return args


class V3RawCollector:
    """run_real_state_induction の raw_recorder(record) を受けて、条件タグと配列に分ける。"""

    def __init__(self) -> None:
        self.records: list[dict] = []

    def __call__(self, record: dict) -> None:
        self.records.append(
            {
                k: (np.array(v, copy=True) if isinstance(v, np.ndarray) else v)
                for k, v in record.items()
            }
        )

    def to_tables(self) -> tuple[pd.DataFrame, dict[str, dict[str, np.ndarray]]]:
        return records_to_tables(self.records)


def records_to_tables(
    records: list[dict],
) -> tuple[pd.DataFrame, dict[str, dict[str, np.ndarray]]]:
    rows = []
    arrays: dict[str, dict[str, list]] = {}
    for i, rec in enumerate(records):
        space = str(rec["candidate_space"])
        bucket = arrays.setdefault(space, {"sum": [], "ntok": [], "nsc": []})
        rows.append(
            {
                "record_index": i,
                "phase": rec["phase"],
                "condition": rec["condition"],
                "pair_id": rec.get("pair_id"),
                "row_id": rec.get("row_id"),
                "axis": rec.get("axis", ""),
                "alpha": float(rec["alpha"]) if rec.get("alpha") is not None else np.nan,
                "control_k": int(rec["control_k"]) if rec.get("control_k") is not None else -1,
                "candidate_space": space,
                "space_index": len(bucket["sum"]),
            }
        )
        bucket["sum"].append(np.asarray(rec["sum_log_likelihood"], dtype=np.float64))
        bucket["ntok"].append(np.asarray(rec["n_candidate_tokens"], dtype=np.int64))
        bucket["nsc"].append(np.asarray(rec["n_scored_tokens"], dtype=np.int64))
    out = {
        space: {
            "sum_log_likelihood": np.vstack(b["sum"]),
            "n_candidate_tokens": np.vstack(b["ntok"]),
            "n_scored_tokens": np.vstack(b["nsc"]),
        }
        for space, b in arrays.items()
    }
    return pd.DataFrame(rows, columns=TAG_COLUMNS), out


def split_pairs_like_rq1(df: pd.DataFrame, train_ratio: float, seed: int):
    """dry-run 用: run_real_state_induction と同じ pair_id Group split（RandomState.shuffle）。"""
    rng = np.random.RandomState(int(seed))
    unique_pairs = list(df["pair_id"].unique())
    rng.shuffle(unique_pairs)
    n_train = max(1, int(round(len(unique_pairs) * float(train_ratio))))
    train_pairs = set(unique_pairs[:n_train])
    mask = df["pair_id"].isin(train_pairs)
    return df[mask].reset_index(drop=True), df[~mask].reset_index(drop=True)


def synthesize_dry_run_records(
    df: pd.DataFrame,
    v3_cfg: dict,
    n_tok_va: np.ndarray,
    n_tok_topic: np.ndarray,
    dry_cfg: dict,
) -> list[dict]:
    """RQ1 と同じ呼び出し構造・タグの合成記録（重みを使わない。数値は解釈しない）。"""
    seed = int(v3_cfg.get("seed", 42))
    rng = np.random.default_rng(seed)
    iv = v3_cfg["interventions"]
    alpha_grid = [float(a) for a in iv["alpha_grid"]]
    ref_alpha = float(iv.get("specificity_reference_alpha", 1.0))
    k_ctrl = max(1, int(iv.get("num_random_controls", 5)))
    train_df, test_df = split_pairs_like_rq1(
        df, v3_cfg.get("dataset", {}).get("train_ratio", 0.7), seed
    )
    va = np.asarray([[c["valence"], c["arousal"]] for c in build_va_candidates()], float)
    sig = float(dry_cfg["signal_scale"])
    noise = float(dry_cfg["noise_scale"])

    def va_raw(center_v: float, center_a: float) -> dict:
        d2 = ((va[:, 0] - center_v) ** 2 + (va[:, 1] - center_a) ** 2) / 16.0
        s = -1.5 * n_tok_va - sig * d2 + noise * rng.standard_normal(len(va))
        return {
            "sum_log_likelihood": s,
            "n_candidate_tokens": n_tok_va.copy(),
            "n_scored_tokens": n_tok_va.copy(),
        }

    def topic_raw(shift: float) -> dict:
        s = (
            -1.0 * n_tok_topic
            + shift * np.arange(len(n_tok_topic))
            + noise * rng.standard_normal(len(n_tok_topic))
        )
        return {
            "sum_log_likelihood": s,
            "n_candidate_tokens": n_tok_topic.copy(),
            "n_scored_tokens": n_tok_topic.copy(),
        }

    recs: list[dict] = []

    def add(phase, cond, row, raw, space="VA_81", **extra):
        recs.append(
            {
                "phase": phase,
                "condition": cond,
                "pair_id": row.get("pair_id"),
                "row_id": row.get("id"),
                "candidate_space": space,
                **extra,
                **raw,
            }
        )

    for _, row in train_df.iterrows():
        cv = 5.0 + rng.normal(0, 1.0)
        ca = 5.0 + rng.normal(0, 1.0)
        add("train", "train_self", row, va_raw(cv, ca))
        add("train", "train_reader", row, va_raw(cv, ca))
    for _, row in test_df.iterrows():
        nv, na = 5.0, 4.5
        add("test", "clean_neu", row, va_raw(nv, na))
        add("test", "clean_aff", row, va_raw(nv - 1.5, na + 1.0))
        for alpha in alpha_grid:
            add("test", "inject_affect", row, va_raw(nv + 0.6 * alpha, na), axis="v", alpha=alpha)
            add("test", "inject_affect", row, va_raw(nv, na + 0.5 * alpha), axis="a", alpha=alpha)
        for axis in ("v", "a"):
            for cond in ("inject_random", "inject_orthogonal"):
                for k in range(k_ctrl):
                    add("test", cond, row, va_raw(nv, na), axis=axis, alpha=ref_alpha, control_k=k)
        add("test", "ablate_subspace", row, va_raw(nv - 1.0, na + 0.6))
        add("test", "topic_clean", row, topic_raw(0.0), "TOPIC")
        add("test", "topic_inject_affect", row, topic_raw(0.05), "TOPIC", axis="v", alpha=1.0)
        add("test", "topic_inject_affect", row, topic_raw(0.05), "TOPIC", axis="a", alpha=1.0)
    return recs


def load_tokenizer_local(model_id: str, revision: str):
    try:
        from transformers import AutoTokenizer

        tok = AutoTokenizer.from_pretrained(
            model_id, revision=revision, trust_remote_code=True, local_files_only=True
        )
    except Exception as e:  # noqa: BLE001 - dry-run では tokenizer が無くても続ける
        return None, f"{type(e).__name__}: {e}"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok, None


def candidate_token_counts(tokenizer, prompt: str, candidates: list[str]) -> np.ndarray:
    out = np.zeros(len(candidates), dtype=np.int64)
    for j, c in enumerate(candidates):
        sp, sc = canonicalize_prompt_candidate_boundary(prompt, c)
        ids, start = prepare_joint_sequence_with_boundary(
            prompt=sp, candidate=sc, tokenizer=tokenizer, require_strict_prefix=True
        )
        out[j] = len(ids) - start
    return out


def _ci_triplet(res: dict, key: str) -> tuple[float, float, float]:
    c = res.get(key, {})
    return (
        float(c.get("point", np.nan)),
        float(c.get("ci_lower", np.nan)),
        float(c.get("ci_upper", np.nan)),
    )


def compare_with_primary(new_results: dict, new_gate: dict, primary_payload: dict) -> pd.DataFrame:
    prim = primary_payload.get("results", {})
    prim_gate = primary_payload.get("gate_decision", {})
    rows = []
    for key in GATE_RESULT_KEYS:
        p_pt, p_lo, p_hi = _ci_triplet(prim, key)
        n_pt, n_lo, n_hi = _ci_triplet(new_results, key)
        rows.append(
            {
                "quantity": key,
                "primary_point": p_pt,
                "rerun_point": n_pt,
                "primary_ci_lower": p_lo,
                "rerun_ci_lower": n_lo,
                "primary_ci_upper": p_hi,
                "rerun_ci_upper": n_hi,
                "abs_diff_point": abs(n_pt - p_pt),
            }
        )
    for key in ("decision_valence", "decision_arousal", "decision"):
        rows.append(
            {
                "quantity": f"gate:{key}",
                "primary_point": prim_gate.get(key),
                "rerun_point": new_gate.get(key),
            }
        )
    return pd.DataFrame(rows)


@contextlib.contextmanager
def capture_model_load(store: dict):
    """AutoModelForCausalLM.from_pretrained を素通しで包み、読み込んだモデルの実際の dtype・
    attention 実装・デバイスを記録する（モデルの参照は持たない。読み込みの引数・結果は変えない）。

    run_real_state_induction はモデルを関数内で読み込んで破棄するので、外から観測するための
    ものである。主解析のコードは変更しない。
    """
    from transformers import AutoModelForCausalLM as Auto

    own = "from_pretrained" in Auto.__dict__
    saved = Auto.__dict__.get("from_pretrained")
    orig = Auto.from_pretrained

    def wrapped(*a, **kw):
        model = orig(*a, **kw)
        try:
            p0 = next(model.parameters())
            store.setdefault("loads", []).append(
                {
                    "requested_torch_dtype": str(kw.get("torch_dtype")),
                    "requested_device_map": str(kw.get("device_map")),
                    "actual_dtype": str(p0.dtype),
                    "actual_device": str(p0.device),
                    "attn_implementation": str(getattr(model.config, "_attn_implementation", None)),
                    "model_class": type(model).__name__,
                    "n_parameters": int(sum(x.numel() for x in model.parameters())),
                }
            )
        except Exception as e:  # noqa: BLE001 - 記録だけなので失敗しても続ける
            store.setdefault("loads", []).append({"error": f"{type(e).__name__}: {e}"})
        return model

    Auto.from_pretrained = wrapped
    try:
        yield store
    finally:
        if own:
            Auto.from_pretrained = saved
        else:
            del Auto.from_pretrained


def primary_reproduction(new_gate: dict, primary_payload: dict, cmp_df: pd.DataFrame) -> dict:
    """主解析（v3_rq1_results.json）との比較の要約。判定が違えば非再現として記録する。"""
    prim = primary_payload.get("gate_decision", {}).get("decision")
    new = new_gate.get("decision")
    pts = cmp_df[~cmp_df["quantity"].astype(str).str.startswith("gate:")]
    return {
        "decision_primary": prim,
        "decision_rerun": new,
        "reproduced": bool(prim == new),
        "status": "reproduced" if prim == new else "non_reproduction",
        "max_abs_diff_point": float(pts["abs_diff_point"].max()),
        "note": "別 GPU・別時刻・別コミットの run との比較。判定が違っても閾値は変えずそのまま報告",
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, cfg_hash = load_config(args.config)
    gcfg = cfg["v3_gate"]
    v3_cfg_path = resolve(gcfg["v3_config"])
    v3_cfg = yaml.safe_load(v3_cfg_path.read_text(encoding="utf-8"))
    validate_sequence_likelihood_protocol(v3_cfg)
    # 実行環境の記録。本番は run を作る前に GPU を確認し、問題があれば run_id を使わずに止める
    # （dry-run は GPU に触れない）。モデル重みはここでは読まない。
    env = collect_g1b_environment("cpu" if args.dry_run else args.device)
    if not args.dry_run:
        problems = preflight_cuda_problems(env, args.device)
        if problems:
            print("[G1-b] 実行前の確認に失敗。run を作らずに停止します:", file=sys.stderr)
            for msg in problems:
                print(f"  - {msg}", file=sys.stderr)
            print(json.dumps(env, ensure_ascii=False, indent=2, default=str), file=sys.stderr)
            return 3

    family = (args.family or gcfg["family"]).lower()
    if family != str(v3_cfg.get("target_family", family)).lower():
        raise ValueError(
            f"family={family} が v3_config の target_family="
            f"{v3_cfg.get('target_family')} と異なります"
        )
    model_set = args.model_set or cfg["model_set"]
    models_config = resolve(cfg["models_config"])
    fam_key, model_id = resolve_instruct_target_from_args(
        SimpleNamespace(model_set=model_set, family=family, base_model=None, instruct_model=None),
        models_config,
        fallback_family=v3_cfg.get("target_family"),
    )
    registry = get_registry(models_config, model_set=model_set)
    revision = registry.get_family(fam_key).get_model_spec("instruct").revision
    if not revision:
        raise ValueError(f"pinned revision が必須です: {model_id}")
    num_layers = resolve_architecture_dims(model_id, revision)[0]
    rel_depth = float(gcfg["relative_depth"])
    layer = args.layer if args.layer is not None else int(round(rel_depth * (num_layers - 1)))

    ds_path = resolve(v3_cfg["dataset"]["path"])
    df = load_v3_matched_pair_table(str(ds_path))

    with ReanalysisRun.start(
        cfg["analysis"], args.config, cfg_hash, cfg["output_root"], run_id=args.run_id
    ) as run:
        run.notes.append(f"dry_run={str(bool(args.dry_run)).lower()}")
        if args.dry_run:
            run.notes.append("dry_run: モデル重みを読まない合成記録。数値は解釈しない。")
        run.notes.append("kind=g1b_v3_gate_rescore（主解析を置き換えない感度分析用の記録）")
        run.notes.append(
            "方向 d_V, d_A・h_std・mu_neu は主解析（mean-softmax の Reader 予測）で推定した"
            "ものを固定し、"
            "後処理では結果側の採点だけを変える"
        )
        run.register_input(v3_cfg_path)
        run.register_input(models_config)
        run.register_input(ds_path)
        if not args.dry_run:
            # evaluate_go_no_go_gate / run_real_state_induction を先に import し、実行に使う
            # ファイルを sys.modules から漏れなく拾えるようにする
            import v3.primary.run_rq1_state_induction  # noqa: F401
        code_hashes = collect_code_hashes(
            [
                "scripts/rebuttal/g1_rescore_v3_gate.py",
                "scripts/rebuttal/g1_common.py",
                "v3/primary/run_rq1_state_induction.py",
                "src/affective_empathy_eval/likelihood.py",
            ]
        )
        for rel in code_hashes:
            run.register_input(rel)
        sub = f"v3_gate/{fam_key}"
        t0 = time.time()
        info = {
            "family": fam_key,
            "model_id": model_id,
            "model_revision": revision,
            "num_layers": num_layers,
            "target_layer": layer,
            "relative_depth_requested": rel_depth,
            "relative_depth_resolved": float(layer / (num_layers - 1)) if num_layers > 1 else 0.5,
            "device": args.device,
            "dry_run": bool(args.dry_run),
            "n_matched_pairs": len(df),
            "alpha_grid": v3_cfg["interventions"]["alpha_grid"],
            "num_random_controls": int(v3_cfg["interventions"].get("num_random_controls", 5)),
            "specificity_reference_alpha": float(
                v3_cfg["interventions"].get("specificity_reference_alpha", 1.0)
            ),
            "train_ratio": float(v3_cfg.get("dataset", {}).get("train_ratio", 0.7)),
            "seed": int(v3_cfg.get("seed", 42)),
            "gate_criteria": v3_cfg["gate_criteria"],
            "topic_candidates": topic_candidate_strings(),
            "runtime_environment": env,
            "code_sha256": code_hashes,
            "code_bundle_sha256": code_bundle_sha256(code_hashes),
            "code_git_state": git_path_states(list(code_hashes)),
            "gate_criteria_source": gcfg["v3_config"],
        }
        model_load: dict = {}

        if args.dry_run:
            tok, tok_err = load_tokenizer_local(model_id, revision)
            n_va = np.full(81, int(gcfg["dry_run"]["fallback_n_tokens"]), dtype=np.int64)
            n_topic = np.full(len(TOPIC_OPTIONS), 6, dtype=np.int64)
            if tok is not None:
                row = df.iloc[0]
                p_self = build_prompt(
                    row["text"], task=TaskType.SELF, format_type="chat", tokenizer=tok
                )
                p_ctrl = build_prompt(
                    row["neutral_text"],
                    task=TaskType.CONTROL_TOPIC,
                    format_type="chat",
                    tokenizer=tok,
                )
                n_va = candidate_token_counts(
                    tok, p_self, [c["json_str"] for c in build_va_candidates()]
                )
                n_topic = candidate_token_counts(tok, p_ctrl, topic_candidate_strings())
                info["n_tokens_source"] = "local_tokenizer_first_pair"
            else:
                info["n_tokens_source"] = f"fallback_constant ({tok_err})"
            records = synthesize_dry_run_records(df, v3_cfg, n_va, n_topic, gcfg["dry_run"])
            info["actual_dtype"] = "none (dry_run: weights not loaded)"
            info["attn_implementation"] = None
            results = None
        else:
            from v3.primary.run_rq1_state_induction import (
                evaluate_go_no_go_gate,
                run_real_state_induction,
            )

            iv = v3_cfg["interventions"]
            sl_cfg = v3_cfg.get("sequence_likelihood", {})
            collector = V3RawCollector()
            with capture_model_load(model_load):
                results = run_real_state_induction(
                    df=df,
                    alpha_grid=iv["alpha_grid"],
                    model_id=model_id,
                    target_layer=layer,
                    specificity_reference_alpha=float(iv.get("specificity_reference_alpha", 1.0)),
                    device=args.device,
                    batch_size=v3_cfg.get("inference", {}).get("batch_size", 81),
                    train_ratio=float(v3_cfg.get("dataset", {}).get("train_ratio", 0.7)),
                    seed=int(v3_cfg.get("seed", 42)),
                    num_random_controls=int(iv.get("num_random_controls", 5)),
                    normalize_length=bool(sl_cfg.get("normalize_length", True)),
                    temperature=float(sl_cfg.get("temperature", 1.0)),
                    dry_run=False,
                    raw_recorder=collector,
                )
            records = collector.records
            loads = model_load.get("loads", [])
            info["model_load"] = loads
            first = loads[0] if loads else {}
            info["actual_dtype"] = first.get("actual_dtype")
            info["attn_implementation"] = first.get("attn_implementation")
            info["runtime_environment_after_run"] = collect_g1b_environment(args.device)
            gate = evaluate_go_no_go_gate(results, v3_cfg["gate_criteria"])
            run.write_json(
                f"{sub}/rq1_results.json",
                {"target_layer": layer, "results": results, "gate_decision": gate},
            )
            prim_path = resolve(gcfg["primary_results"])
            if prim_path.is_file():
                run.register_input(prim_path)
                prim = json.loads(prim_path.read_text(encoding="utf-8"))
                info["primary_target_layer"] = prim.get("target_layer")
                cmp_df = compare_with_primary(results, gate, prim)
                run.write_csv(f"{sub}/reproducibility_vs_primary.csv", cmp_df)
                repro = primary_reproduction(gate, prim, cmp_df)
                info["primary_reproduction"] = repro
                if not repro["reproduced"]:
                    run.notes.append(
                        f"非再現: ゲート判定が主解析と異なる（主解析={repro['decision_primary']}、"
                        f"今回={repro['decision_rerun']}）。閾値は変えず結果をそのまま保存した"
                    )

        tags, arrays = records_to_tables(records)
        store_dtype = np.dtype(gcfg["sum_ll_dtype"])
        run.write_csv(f"{sub}/records.csv", tags)
        for space, fname in (("VA_81", "raw_va.npz"), ("TOPIC", "raw_topic.npz")):
            a = arrays.get(space)
            if a is None:
                # 空間ごと欠けている場合も、結果を保存したまま構造チェックで不合格にする
                info[f"n_records_{space}"] = 0
                continue
            path = run.output_path(f"{sub}/{fname}")
            np.savez_compressed(
                path,
                sum_log_likelihood=a["sum_log_likelihood"].astype(store_dtype),
                n_candidate_tokens=a["n_candidate_tokens"].astype(np.int16),
                n_scored_tokens=a["n_scored_tokens"].astype(np.int16),
            )
            run.register_output(f"{sub}/{fname}")
            info[f"n_records_{space}"] = int(a["sum_log_likelihood"].shape[0])
            info[f"n_candidate_tokens_{space}_min"] = int(a["n_candidate_tokens"].min())
            info[f"n_candidate_tokens_{space}_max"] = int(a["n_candidate_tokens"].max())
        info["condition_counts"] = (
            tags.groupby(["phase", "condition"]).size().rename("n").reset_index().to_dict("records")
        )

        # 構造チェック（VA 2182・Topic 174 など）。不合格でも結果は消さず、合格扱いにしない
        iv = v3_cfg["interventions"]
        struct = pd.DataFrame(
            v3_gate_structure_checks(
                tags,
                arrays.get("VA_81", {}).get("sum_log_likelihood", np.empty((0, 0))).shape,
                arrays.get("TOPIC", {}).get("sum_log_likelihood", np.empty((0, 0))).shape,
                gcfg["expected_records"],
                n_alpha=len(iv["alpha_grid"]),
                n_controls=max(1, int(iv.get("num_random_controls", 5))),
                n_topic_candidates=len(TOPIC_OPTIONS),
            )
        )
        struct["value"] = struct["value"].astype(str)
        struct["expected"] = struct["expected"].astype(str)
        run.write_csv(f"{sub}/structure_check.csv", struct)
        structure_ok = bool(struct["passed"].all())
        info["structure_check"] = {
            "passed": structure_ok,
            "failed": struct.loc[~struct["passed"], "check"].tolist(),
        }
        if not structure_ok:
            run.notes.append(
                f"構造チェック不合格: {info['structure_check']['failed']}。結果は保存したが"
                "合格扱いにしない"
            )
        info["elapsed_sec"] = round(time.time() - t0, 1)
        run.write_json(f"{sub}/model_info.json", info)
        repro = info.get("primary_reproduction")
        run.write_json(
            "run_info.json",
            {
                "kind": "g1b_v3_gate_rescore",
                "dry_run": bool(args.dry_run),
                "family": fam_key,
                "device": args.device,
                "structure_check_passed": structure_ok,
                "primary_reproduction": repro["status"] if repro else "not_available",
            },
        )
        manifest = run.finish(
            status="completed" if structure_ok else "verification_failed",
            error=None
            if structure_ok
            else f"構造チェック不合格: {info['structure_check']['failed']}",
        )
    print(f"[G1-b] 出力: {run.out_dir}")
    print(f"[G1-b] manifest: {manifest}")
    if not structure_ok:
        print(f"[G1-b] 構造チェック不合格（合格扱いにしない）: {info['structure_check']['failed']}")
        return 1
    if repro and not repro["reproduced"]:
        print(
            "[G1-b] 非再現: ゲート判定が主解析と異なる "
            f"(主解析={repro['decision_primary']}, 今回={repro['decision_rerun']})。"
            "閾値は変えず、結果をそのまま報告すること"
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
