#!/usr/bin/env python3
"""G1-a: Behavioral AIPsy 4-split の再採点（候補ごとの summed log-likelihood を保存する）。

behavioral/primary/run_behavioral_aipsy.py と同じ刺激・プロンプト・モデル（revision 固定）・
候補（729 VAD）・dtype・測定プロトコル（token mean, T=1）で 3 課題（Writer/Reader/Self）を採点する。
採点には同スクリプトの evaluate_aipsy_stimuli をそのまま呼び、raw_recorder で
刺激×課題×729 の summed LL とトークン数だけを追加で受け取る。プロンプトや列の計算は複製しない。

出力（results/rebuttal/g1_scoring/<run_id>/、ReanalysisRun）:
  behavioral/<tag>/raw_scores.npz                      summed LL (N,3,729) / トークン数 / 刺激 ID
  behavioral/<tag>/behavioral_aipsy_<tag>_4split.csv   主解析 raw CSV と同じ形式（mean-softmax）
  behavioral/<tag>/reproducibility_vs_primary.csv      既存 raw CSV との一致度（相関・最大差）
  behavioral/<tag>/model_info.json                     モデル・revision・dtype・ハッシュ・所要時間
  run_info.json, manifest.json

--dry-run はモデル重みを読まない。summed LL は合成値（数値は解釈しない）。tokenizer が
ローカル HF キャッシュにあれば local_files_only=True で読み、候補トークン数とプロンプトの
ハッシュだけを実測する。既存の results/ には書き込まない。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from g1_common import (  # noqa: E402
    BEHAVIORAL_TASKS,
    BehavioralRawCollector,
    behavioral_columns_from_probs,
    collect_runtime_environment,
    compare_columns,
    parse_stimulus_ids,
    replace_score_columns,
    resolve_model_tag,
    select_stimuli,
)

from affective_empathy_eval.likelihood import (  # noqa: E402
    canonicalize_prompt_candidate_boundary,
    prepare_joint_sequence_with_boundary,
)
from affective_empathy_eval.manifests import (  # noqa: E402
    compute_file_hash,
    compute_string_or_dict_hash,
)
from affective_empathy_eval.reanalysis import ReanalysisRun, load_config, resolve  # noqa: E402
from affective_empathy_eval.scoring_variants import ScoreVariant, variant_probs  # noqa: E402
from behavioral.primary.run_behavioral_aipsy import (  # noqa: E402
    build_candidates,
    construct_prompt,
    evaluate_aipsy_stimuli,
)

DEFAULT_G1_CONFIG = "configs/rebuttal_g1_scoring.yaml"
MEAN_SOFTMAX = ScoreVariant(name="mean_softmax", base="mean", temperature=1.0)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="G1-a: Behavioral AIPsy 再採点（summed LL 保存）")
    p.add_argument("--config", default=DEFAULT_G1_CONFIG)
    p.add_argument("--model-set", default=None, help="既定は config の model_set")
    p.add_argument(
        "--model",
        action="append",
        default=None,
        help="短縮名（例: qwen_base）。複数指定可。'all' で config の behavioral.models 全部",
    )
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--batch-size", type=int, default=None)
    p.add_argument("--limit", type=int, default=0, help="先頭 N 刺激だけ（確認用。0 は全件）")
    p.add_argument(
        "--stimulus-ids",
        default=None,
        help="採点する刺激 ID（カンマ区切り）。元データの順序・内容のまま部分集合だけ採点する",
    )
    p.add_argument(
        "--stimulus-ids-file",
        default=None,
        help="採点する刺激 ID のファイル（1 行 1 ID、# 以降はコメント）",
    )
    p.add_argument("--dry-run", action="store_true", help="重みを読まず合成値で出力構造を確認")
    p.add_argument("--run-id", default=None)
    args = p.parse_args(argv)
    if args.limit > 0 and (args.stimulus_ids or args.stimulus_ids_file):
        p.error("--limit と --stimulus-ids/--stimulus-ids-file は同時に指定できません")
    return args


def resolve_model_list(requested: list[str] | None, cfg: dict) -> list[str]:
    allowed = list(cfg["behavioral"]["models"])
    if not requested:
        raise ValueError("--model を 1 つ以上指定してください（'all' で全モデル）")
    if requested == ["all"]:
        return allowed
    unknown = [m for m in requested if m not in allowed]
    if unknown:
        raise ValueError(f"config の behavioral.models に無いモデル: {unknown}")
    return list(requested)


def load_tokenizer_local(model_id: str, revision: str):
    """ローカル HF キャッシュだけから tokenizer を読む（ダウンロードしない）。無ければ None。"""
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
    """compute_sequence_likelihoods_for_candidates と同じ境界処理での候補トークン数 c_len。"""
    out = np.zeros(len(candidates), dtype=np.int64)
    for j, c in enumerate(candidates):
        sp, sc = canonicalize_prompt_candidate_boundary(prompt, c)
        ids, start = prepare_joint_sequence_with_boundary(
            prompt=sp, candidate=sc, tokenizer=tokenizer, require_strict_prefix=True
        )
        out[j] = len(ids) - start
    return out


def prompts_sha256(tokenizer, df: pd.DataFrame, is_instruct: bool) -> str:
    h = hashlib.sha256()
    for _, row in df.iterrows():
        for task in BEHAVIORAL_TASKS:
            h.update(
                construct_prompt(tokenizer, row["text"], task, is_instruct=is_instruct).encode()
            )
            h.update(b"\0")
    return h.hexdigest()


def synthesize_dry_run_raw(
    df: pd.DataFrame,
    triplets: list[tuple[int, int, int]],
    n_tokens_per_task: np.ndarray,
    dry_cfg: dict,
    seed: int,
) -> dict[str, np.ndarray]:
    """dry-run 用の合成 summed LL（重みを使わない）。AIPsy の方向表に沿う弱い刺激依存成分を持つ。"""
    from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION

    rng = np.random.default_rng(seed)
    trip = np.asarray(triplets, dtype=np.float64)
    shift = {"neutral": 0.0, "moderate": 0.8, "clinical": 1.6}
    n = len(df)
    c = len(triplets)
    sum_ll = np.zeros((n, len(BEHAVIORAL_TASKS), c), dtype=np.float64)
    for i, (_, row) in enumerate(df.iterrows()):
        emo = str(row.get("emotion", "")).lower().strip()
        scale = shift.get(str(row.get("split", "")).lower().strip(), 0.1)
        d = AIPSY_EXPECTED_DIRECTION.get(emo, {})
        target = 5.0 + scale * np.array([d.get("V", 0), d.get("A", 0), d.get("D", 0)], dtype=float)
        dist2 = np.sum((trip - target) ** 2, axis=1) / 16.0
        for t in range(len(BEHAVIORAL_TASKS)):
            m = n_tokens_per_task[t].astype(np.float64)
            sum_ll[i, t] = (
                -1.5 * m
                - float(dry_cfg["signal_scale"]) * dist2
                + float(dry_cfg["noise_scale"]) * rng.standard_normal(c)
            )
    n_tok = np.broadcast_to(n_tokens_per_task[None, :, :], sum_ll.shape).astype(np.int64)
    return {
        "sum_log_likelihood": sum_ll,
        "n_candidate_tokens": n_tok.copy(),
        "n_scored_tokens": n_tok.copy(),
    }


def load_model(model_id: str, revision: str, device: str):
    """run_behavioral_aipsy.py main() と同じ読み込み（CUDA なら bfloat16、CPU なら float32）。"""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    torch_dtype = torch.bfloat16 if device != "cpu" and torch.cuda.is_available() else torch.float32
    if device.startswith("cuda:"):
        device_map = device
    elif device == "cuda":
        device_map = "auto"
    else:
        device_map = None
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        revision=revision,
        torch_dtype=torch_dtype,
        device_map=device_map,
        trust_remote_code=True,
    )
    if device_map is None:
        model = model.to(device)
    model.eval()
    dtype_str = "bfloat16" if torch_dtype == torch.bfloat16 else "float32"
    return model, tokenizer, dtype_str


def score_with_model(
    model,
    tokenizer,
    device: str,
    stimuli_path: Path,
    is_instruct: bool,
    limit: int,
    batch_size: int,
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """evaluate_aipsy_stimuli（主解析と同一の採点）を呼び、summed LL を記録する。"""
    candidates, triplets = build_candidates()
    collector = BehavioralRawCollector()
    res_df = evaluate_aipsy_stimuli(
        model,
        tokenizer,
        device,
        candidates,
        triplets,
        stimuli_path=str(stimuli_path),
        is_instruct=is_instruct,
        limit=limit,
        batch_size=batch_size,
        checkpoint_path=None,
        checkpoint_meta_path=None,
        expected_meta=None,
        raw_recorder=collector,
    )
    ids = res_df["id"].tolist()
    raw = collector.to_arrays(ids, len(candidates))
    return res_df, raw


def process_model(
    run: ReanalysisRun,
    tag: str,
    cfg: dict,
    args: argparse.Namespace,
    stim_path: Path,
    df_stim: pd.DataFrame,
    score_stim_path: Path | None = None,
    subset_info: dict | None = None,
) -> dict:
    bcfg = cfg["behavioral"]
    model_set = args.model_set or cfg["model_set"]
    rm = resolve_model_tag(tag, resolve(cfg["models_config"]), model_set)
    candidates, triplets = build_candidates()
    sub = f"behavioral/{tag}"
    t0 = time.time()
    info: dict = {
        "tag": tag,
        "model_id": rm.model_id,
        "model_revision": rm.revision,
        "is_instruct": rm.is_instruct,
        "registry_inference_dtype": rm.registry_inference_dtype,
        "device": args.device,
        "dry_run": bool(args.dry_run),
        "n_stimuli": len(df_stim),
        "limit": args.limit,
        "candidate_space": "VAD_729",
        "candidate_hash": compute_string_or_dict_hash(candidates),
        "dataset_hash": compute_file_hash(stim_path),
        "sequence_likelihood_normalization": "token_mean",
        "temperature": 1.0,
        "batch_size": args.batch_size or int(bcfg["batch_size"]),
    }
    if subset_info is not None:
        # dataset_hash は元データ全体のハッシュのまま（主解析 manifest との一致確認に使う）
        info["stimulus_subset"] = subset_info

    if args.dry_run:
        tok, tok_err = load_tokenizer_local(rm.model_id, rm.revision)
        n_tok_task = np.full(
            (len(BEHAVIORAL_TASKS), len(candidates)), int(bcfg["dry_run"]["fallback_n_tokens"])
        )
        if tok is not None:
            first_text = df_stim.iloc[0]["text"]
            for t, task in enumerate(BEHAVIORAL_TASKS):
                prompt = construct_prompt(tok, first_text, task, is_instruct=rm.is_instruct)
                n_tok_task[t] = candidate_token_counts(tok, prompt, candidates)
            info["prompts_sha256"] = prompts_sha256(tok, df_stim, rm.is_instruct)
            info["n_tokens_source"] = "local_tokenizer_first_stimulus"
        else:
            info["n_tokens_source"] = f"fallback_constant ({tok_err})"
        info["actual_dtype"] = "none (dry_run: weights not loaded)"
        raw = synthesize_dry_run_raw(df_stim, triplets, n_tok_task, bcfg["dry_run"], cfg["seed"])
        probs = variant_probs(raw["sum_log_likelihood"], raw["n_candidate_tokens"], MEAN_SOFTMAX)
        res_df = replace_score_columns(df_stim, behavioral_columns_from_probs(probs, triplets))
    else:
        model, tok, dtype_str = load_model(rm.model_id, rm.revision, args.device)
        info["actual_dtype"] = dtype_str
        info["runtime_environment"] = collect_runtime_environment(args.device)
        try:
            info["attn_implementation"] = str(getattr(model.config, "_attn_implementation", None))
        except Exception:  # noqa: BLE001 - 記録のみ
            info["attn_implementation"] = None
        info["prompts_sha256"] = prompts_sha256(tok, df_stim, rm.is_instruct)
        info["n_tokens_source"] = "measured_during_scoring"
        res_df, raw = score_with_model(
            model,
            tok,
            args.device,
            score_stim_path or stim_path,
            rm.is_instruct,
            args.limit,
            info["batch_size"],
        )
        del model

    # 保存値から mean-softmax を再構成し、evaluate_aipsy_stimuli の列と一致することを確認する
    store_dtype = np.dtype(bcfg["sum_ll_dtype"])
    stored_sum_ll = raw["sum_log_likelihood"].astype(store_dtype)
    recon = behavioral_columns_from_probs(
        variant_probs(stored_sum_ll, raw["n_candidate_tokens"], MEAN_SOFTMAX), triplets
    )
    recon_df = replace_score_columns(res_df, recon)
    recon_check = compare_columns(recon_df, res_df)
    info["stored_mean_softmax_max_abs_diff_E"] = float(
        recon_check[recon_check["column"].str.match(r"^[wrs]_e[vad]$")]["max_abs_diff"].max()
    )

    ntok = raw["n_candidate_tokens"]
    info["n_candidate_tokens_min"] = int(ntok.min())
    info["n_candidate_tokens_max"] = int(ntok.max())
    info["all_candidates_same_length"] = bool(ntok.min() == ntok.max())
    info["n_scored_equals_n_tokens"] = bool(np.array_equal(raw["n_scored_tokens"], ntok))
    info["elapsed_sec"] = round(time.time() - t0, 1)

    npz_path = run.output_path(f"{sub}/raw_scores.npz")
    np.savez_compressed(
        npz_path,
        sum_log_likelihood=stored_sum_ll,
        n_candidate_tokens=ntok.astype(np.int16),
        n_scored_tokens=raw["n_scored_tokens"].astype(np.int16),
        stimulus_id=np.asarray(res_df["id"].astype(str).tolist()),
        tasks=np.asarray(BEHAVIORAL_TASKS),
        candidate_vad=np.asarray(triplets, dtype=np.int8),
        candidate_json=np.asarray(candidates),
    )
    run.register_output(f"{sub}/raw_scores.npz")
    run.write_csv(f"{sub}/behavioral_aipsy_{tag}_4split.csv", res_df)
    run.write_csv(f"{sub}/stored_mean_softmax_reconstruction.csv", recon_check)

    # 既存 raw CSV との一致度（読むだけ）
    ref_path = resolve(bcfg["primary_raw_glob"].format(model=tag))
    if ref_path.is_file():
        run.register_input(ref_path)
        ref_df = pd.read_csv(ref_path)
        run.write_csv(f"{sub}/reproducibility_vs_primary.csv", compare_columns(res_df, ref_df))
        man_path = resolve(bcfg["primary_manifest_glob"].format(model=tag))
        if man_path.is_file():
            run.register_input(man_path)
            pm = json.loads(man_path.read_text(encoding="utf-8"))
            pcfg = pm.get("config", {})
            info["primary_manifest_consistency"] = {
                "model_id": pcfg.get("model_id") == rm.model_id,
                "model_revision": pcfg.get("model_revision") == rm.revision,
                "candidate_hash": pcfg.get("candidate_hash") == info["candidate_hash"],
                "dataset_hash": pcfg.get("dataset_hash") == info["dataset_hash"],
                "is_instruct": pcfg.get("is_instruct") == rm.is_instruct,
                "primary_actual_dtype": pcfg.get("actual_dtype"),
            }
    else:
        run.notes.append(f"{tag}: 既存 raw CSV が無いので再現性比較を省略 ({ref_path})")

    run.write_json(f"{sub}/model_info.json", info)
    return info


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg, cfg_hash = load_config(args.config)
    models = resolve_model_list(args.model, cfg)
    stim_path = resolve(cfg["behavioral"]["stimuli"])

    with ReanalysisRun.start(
        cfg["analysis"], args.config, cfg_hash, cfg["output_root"], run_id=args.run_id
    ) as run:
        run.notes.append(f"dry_run={str(bool(args.dry_run)).lower()}")
        if args.dry_run:
            run.notes.append("dry_run: モデル重みを読まない合成値。数値は解釈しない。")
        run.notes.append("kind=g1a_behavioral_rescore（主解析を置き換えない感度分析用の記録）")
        run.register_input(stim_path)
        run.register_input(resolve(cfg["models_config"]))
        df_stim = pd.read_csv(stim_path)
        score_stim_path = None
        subset_info = None
        if args.stimulus_ids or args.stimulus_ids_file:
            ids = parse_stimulus_ids(args.stimulus_ids, args.stimulus_ids_file)
            if args.stimulus_ids_file:
                run.register_input(args.stimulus_ids_file)
            sub = select_stimuli(df_stim, ids)
            # 部分集合は run の出力ディレクトリにだけ書く（元データは読むだけ）。
            # 評価関数が読み戻す内容と一致することを確認してから採点に使う。
            score_stim_path = run.write_csv("stimuli_subset.csv", sub)
            df_stim = pd.read_csv(score_stim_path)
            if not df_stim.equals(sub.reset_index(drop=True)):
                raise RuntimeError("刺激の部分集合 CSV が元データの行と一致しません")
            subset_info = {
                "n": len(df_stim),
                "ids_in_dataset_order": df_stim["id"].astype(str).tolist(),
                "ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
                "order": "dataset_order",
            }
            run.notes.append(f"stimulus_ids: {len(df_stim)} 刺激（元データの順序）")
        elif args.limit > 0:
            df_stim = df_stim.head(args.limit)
            run.notes.append(f"limit={args.limit}（先頭 {args.limit} 刺激のみ）")
        infos = [
            process_model(run, tag, cfg, args, stim_path, df_stim, score_stim_path, subset_info)
            for tag in models
        ]
        run.write_json(
            "run_info.json",
            {
                "kind": "g1a_behavioral_rescore",
                "dry_run": bool(args.dry_run),
                "models": models,
                "device": args.device,
                "limit": args.limit,
                "stimulus_subset": subset_info,
                "model_info": infos,
            },
        )
        manifest = run.finish()
    print(f"[G1-a] 出力: {run.out_dir}")
    print(f"[G1-a] manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
