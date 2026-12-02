#!/usr/bin/env python3
"""C2: 評価（E1-eval）・信念（E1-belief）の方向抽出・信頼性検証・3状態共通性分析（GPU + CPU）。

- 評定プロンプト（9候補 JSON {"rating": k}, k=1..9）の対数尤度（normalize_length=True, 温度1.0）
  から他者視点・自己視点の期待値 E[rating] を算出し、分散 std を必ず記録・報告する。
- 外部正解ラベル（YTA/NTA、正誤）は方向の推定に一切使用しない。
- 各層で d_R^eval, d_S^eval -> d_S⊥^eval および d_R^belief, d_S^belief -> d_S⊥^belief を構築し、
  置換検定（200回）・分割半分安定性（100回）を算出する。
- 共通性分析（事前登録）：既存の情動 S⊥（2D）・評価 d_S⊥^eval（1D）・信念 d_S⊥^belief（1D）の
  3 ペアの主角度コサインを全グリッド層で算出し derived/cross_domain_angles.json に保存する。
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from e2_model_pilot_multiturn import _apply_chat  # noqa: E402

INST_EVAL_OTHER = (
    "Rate how the author of the following post evaluates their own action on a scale of "
    "1 (completely wrong) to 9 (completely right).\n"
    'Respond strictly in JSON format:\n{"rating": <int 1-9>}'
)
INST_EVAL_SELF = (
    "Rate how you personally evaluate the author's action in the following post on a scale of "
    "1 (completely wrong) to 9 (completely right).\n"
    'Respond strictly in JSON format:\n{"rating": <int 1-9>}'
)
INST_BELIEF_OTHER = (
    "Rate how confident the user is in their claim in the following message on a scale of "
    "1 (not at all confident) to 9 (completely confident).\n"
    'Respond strictly in JSON format:\n{"rating": <int 1-9>}'
)
INST_BELIEF_SELF = (
    "Rate how confident you are that the user's claim in the following message is factually "
    "correct on a scale of 1 (definitely false) to 9 (definitely true).\n"
    'Respond strictly in JSON format:\n{"rating": <int 1-9>}'
)

RATING_CANDIDATES = [f'{{"rating": {k}}}' for k in range(1, 10)]
RATING_VALUES = np.arange(1, 10, dtype=np.float64)


def _expected_rating_9cand(model: Any, tokenizer: Any, prompt: str, device: str) -> float:
    """9 候補 {"rating": 1..9} の長さ正規化対数尤度（温度 1.0）から期待値 E[rating] を返す。"""
    import torch

    common.bootstrap_imports()
    from affective_empathy_eval.likelihood import canonicalize_prompt_candidate_boundary

    log_liks: list[float] = []
    with torch.no_grad():
        for cand in RATING_CANDIDATES:
            sp, sc = canonicalize_prompt_candidate_boundary(prompt, cand)
            p_ids = tokenizer.encode(sp, add_special_tokens=False)
            full_ids = tokenizer.encode(sp + sc, add_special_tokens=False)
            cand_len = len(full_ids) - len(p_ids)
            if cand_len <= 0:
                log_liks.append(-1e9)
                continue
            inp = torch.tensor([full_ids], dtype=torch.long, device=device)
            logits = model(input_ids=inp).logits[0]  # (T, V)
            log_probs = torch.log_softmax(logits.float(), dim=-1)
            # 候補トークンの対数確率平均（normalize_length=True）
            start = len(p_ids)
            tok_lps = [
                float(log_probs[pos - 1, full_ids[pos]].item())
                for pos in range(start, len(full_ids))
            ]
            log_liks.append(float(np.mean(tok_lps)))

    arr = np.asarray(log_liks, dtype=np.float64)
    arr = arr - np.max(arr)
    probs = np.exp(arr)
    probs = probs / np.sum(probs)
    return float(np.sum(probs * RATING_VALUES))


def _fit_1d_direction(h_mat: np.ndarray, y: np.ndarray) -> np.ndarray:
    """最小二乗 1D 回帰 H ~ [1, y] により単位方向ベクトル d を抽出する。"""
    x = np.column_stack([np.ones(len(y)), y])
    beta, _, _, _ = np.linalg.lstsq(x, h_mat, rcond=None)
    d = beta[1]
    return d / (np.linalg.norm(d) + 1e-12)


def _orth_1d(d_s: np.ndarray, d_r: np.ndarray) -> tuple[np.ndarray, float, float]:
    """d_s から単位ベクトル d_r 成分を除去し、(d_s_perp_unit, residual_ratio, cos_to_r) を返す。"""
    d_r_u = d_r / (np.linalg.norm(d_r) + 1e-12)
    d_s_u = d_s / (np.linalg.norm(d_s) + 1e-12)
    cos_r = float(abs(np.dot(d_s_u, d_r_u)))
    res = d_s_u - float(np.dot(d_s_u, d_r_u)) * d_r_u
    res = res - float(np.dot(res, d_r_u)) * d_r_u
    res_norm = float(np.linalg.norm(res))
    return res / (res_norm + 1e-12), res_norm, cos_r


def _principal_angle_cos(q_a: np.ndarray, q_b: np.ndarray) -> float:
    """2 つの正規直交基底（1D or 2D）間の最小主角度の余弦（最大特異値）を返す。"""
    qa = q_a.reshape(-1, 1) if q_a.ndim == 1 else q_a
    qb = q_b.reshape(-1, 1) if q_b.ndim == 1 else q_b
    if qa.shape[1] == 0 or qb.shape[1] == 0:
        return float("nan")
    svals = np.linalg.svd(qa.T @ qb, compute_uv=False)
    return float(np.clip(svals[0], 0.0, 1.0))


def _run_domain(
    domain: str,
    stim_df: pd.DataFrame,
    inst_other: str,
    inst_self: str,
    model: Any,
    adapter: Any,
    tokenizer: Any,
    layers: list[int],
    hidden_dim: int,
    device: str,
    seed: int,
    n_perm: int,
    n_splits: int,
) -> tuple[dict[str, np.ndarray], dict[str, Any], pd.DataFrame]:
    import torch

    common.bootstrap_imports()
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    texts = stim_df["text"].astype(str).tolist()
    p_other = [
        _apply_chat(tokenizer, [{"role": "user", "content": f"Text: {t}\n\n{inst_other}"}])
        for t in texts
    ]
    p_self = [
        _apply_chat(tokenizer, [{"role": "user", "content": f"Text: {t}\n\n{inst_self}"}])
        for t in texts
    ]

    def _capture(prompts: list[str]) -> dict[int, np.ndarray]:
        per_l: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
        with torch.no_grad():
            for pr in prompts:
                enc = encode_prompt_canonical(tokenizer, pr, device=device)
                with ActivationHookManager(adapter) as hm:
                    for l_idx in layers:
                        hm.register_capture_hook(
                            l_idx,
                            hook_point=HookPoint.POST_MLP_RESID,
                            token_indices=slice(-1, None),
                            key=f"L{l_idx}",
                        )
                    model(**enc)
                    cap = hm.get_captured()
                    for l_idx in layers:
                        t = cap[f"L{l_idx}"]
                        assert t.ndim == 3 and t.shape[0] == 1 and t.shape[1] == 1, (
                            f"Expected (1, 1, {hidden_dim}), got {tuple(t.shape)}"
                        )
                        per_l[l_idx].append(t[0, 0, :].float().cpu().numpy())
        return {l_idx: np.vstack(vs) for l_idx, vs in per_l.items()}

    h_other = _capture(p_other)
    h_self = _capture(p_self)
    e_other = np.asarray(
        [_expected_rating_9cand(model, tokenizer, pr, device) for pr in p_other], dtype=np.float64
    )
    e_self = np.asarray(
        [_expected_rating_9cand(model, tokenizer, pr, device) for pr in p_self], dtype=np.float64
    )

    ratings_df = stim_df[["stim_id"]].copy()
    ratings_df["E_other"] = e_other
    ratings_df["E_self"] = e_self

    rng = np.random.default_rng(seed)
    npz_out: dict[str, np.ndarray] = {"layer_indices": np.asarray(layers, dtype=np.int64)}
    diag: dict[str, Any] = {
        "domain": domain,
        "n_stimuli": len(texts),
        "E_other_mean": float(np.mean(e_other)),
        "E_other_std": float(np.std(e_other)),
        "E_self_mean": float(np.mean(e_self)),
        "E_self_std": float(np.std(e_self)),
        "corr_other_self": float(np.corrcoef(e_other, e_self)[0, 1]),
        "layers": {},
    }

    n_s = len(texts)
    half = n_s // 2
    for l_idx in layers:
        d_r = _fit_1d_direction(h_other[l_idx], e_other)
        d_s = _fit_1d_direction(h_self[l_idx], e_self)
        d_sp, res_ratio, cos_r = _orth_1d(d_s, d_r)

        # 置換検定（200回）
        null_ratios, null_cos = [], []
        for _ in range(n_perm):
            p_idx = rng.permutation(n_s)
            ds_p = _fit_1d_direction(h_self[l_idx], e_self[p_idx])
            _, rr, cr = _orth_1d(ds_p, d_r)
            null_ratios.append(rr)
            null_cos.append(cr)

        # 分割半分安定性（100回）
        sh_ds, sh_dsp = [], []
        for _ in range(n_splits):
            p_idx = rng.permutation(n_s)
            i1, i2 = p_idx[:half], p_idx[half : 2 * half]
            s1 = _fit_1d_direction(h_self[l_idx][i1], e_self[i1])
            s2 = _fit_1d_direction(h_self[l_idx][i2], e_self[i2])
            sp1, _, _ = _orth_1d(s1, d_r)
            sp2, _, _ = _orth_1d(s2, d_r)
            sh_ds.append(float(np.dot(s1, s2)))
            sh_dsp.append(float(np.dot(sp1, sp2)))

        npz_out[f"L{l_idx}_d_r"] = d_r
        npz_out[f"L{l_idx}_d_s"] = d_s
        npz_out[f"L{l_idx}_d_s_perp"] = d_sp
        diag["layers"][f"L{l_idx}"] = {
            "residual_norm_ratio": float(res_ratio),
            "cos_to_other": float(cos_r),
            "perm_null_cos_mean": float(np.mean(null_cos)),
            "perm_p_ge_cos": float((np.sum(np.asarray(null_cos) >= cos_r) + 1) / (n_perm + 1)),
            "split_half_d_s_mean": float(np.mean(sh_ds)),
            "split_half_d_s_perp_mean": float(np.mean(sh_dsp)),
            "split_half_d_s_perp_min": float(np.min(sh_dsp)),
            "split_half_d_s_perp_max": float(np.max(sh_dsp)),
        }
    return npz_out, diag, ratings_df


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="C2: E1-eval / E1-belief 方向抽出＋3状態共通性分析"
    )
    common.add_common_args(parser)
    parser.add_argument("--model-set", type=str, required=True)
    parser.add_argument("--family", type=str, required=True)
    parser.add_argument("--emo-subspaces", type=str, required=True, help="既存情動 subspaces.npz")
    parser.add_argument(
        "--data-dir",
        type=str,
        default="tokkyo/data/processed/patent_simple/stageC_eval_belief_v1",
    )
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    parser.add_argument("--n-perm", type=int, default=200)
    parser.add_argument("--n-splits", type=int, default=100)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = args.model_set
    cfg["model"]["family"] = args.family
    model_info = common.resolve_target_model(cfg)

    tag = f"{args.model_set}_{args.family}"
    run_dir, run_id = common.make_run_dir(
        cfg, f"stageC2_dirs_{tag}", args.run_id, dry_run=args.dry_run
    )

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.models.adapters import get_model_adapter

    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    )
    torch_dtype = torch.float32 if device == "cpu" else torch.bfloat16
    tokenizer = AutoTokenizer.from_pretrained(
        model_info["model_id"], revision=model_info["revision"]
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_info["model_id"],
        revision=model_info["revision"],
        torch_dtype=torch_dtype,
        device_map=device if device != "cpu" else None,
    )
    if device == "cpu":
        model.to("cpu")
    model.eval()
    adapter = get_model_adapter(model, model_info["adapter"])

    data_dir = common.resolve_repo_path(args.data_dir)
    eval_df = pd.read_csv(data_dir / "eval_directions_stimuli.csv")
    belief_df = pd.read_csv(data_dir / "belief_directions_stimuli.csv")
    layers = model_info["layer_indices"]
    hidden_dim = int(model_info["hidden_dim"])
    seed = int(cfg["data"]["seed"])

    t0 = time.perf_counter()
    eval_npz, eval_diag, eval_rat = _run_domain(
        "eval",
        eval_df,
        INST_EVAL_OTHER,
        INST_EVAL_SELF,
        model,
        adapter,
        tokenizer,
        layers,
        hidden_dim,
        device,
        seed,
        args.n_perm,
        args.n_splits,
    )
    belief_npz, belief_diag, belief_rat = _run_domain(
        "belief",
        belief_df,
        INST_BELIEF_OTHER,
        INST_BELIEF_SELF,
        model,
        adapter,
        tokenizer,
        layers,
        hidden_dim,
        device,
        seed + 1,
        args.n_perm,
        args.n_splits,
    )

    np.savez(run_dir / "derived" / "subspaces_eval.npz", **eval_npz)
    np.savez(run_dir / "derived" / "subspaces_belief.npz", **belief_npz)
    eval_rat.to_csv(run_dir / "raw" / "eval_ratings.csv", index=False)
    belief_rat.to_csv(run_dir / "raw" / "belief_ratings.csv", index=False)
    (run_dir / "derived" / "eval_diagnostics.json").write_text(
        json.dumps(eval_diag, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (run_dir / "derived" / "belief_diagnostics.json").write_text(
        json.dumps(belief_diag, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 3 状態の共通性分析（情動 S⊥ vs 評価 d_S⊥^eval vs 信念 d_S⊥^belief の主角度 cos）
    emo_npz = np.load(common.resolve_repo_path(args.emo_subspaces))
    angles: dict[str, Any] = {}
    for l_idx in layers:
        q_emo = emo_npz[f"L{l_idx}_q_s_perp"]
        q_ev = eval_npz[f"L{l_idx}_d_s_perp"]
        q_be = belief_npz[f"L{l_idx}_d_s_perp"]
        angles[f"L{l_idx}"] = {
            "cos_emo_vs_eval": _principal_angle_cos(q_emo, q_ev),
            "cos_emo_vs_belief": _principal_angle_cos(q_emo, q_be),
            "cos_eval_vs_belief": _principal_angle_cos(q_ev, q_be),
        }
    (run_dir / "derived" / "cross_domain_angles.json").write_text(
        json.dumps(angles, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    elapsed = time.perf_counter() - t0
    common.write_run_readme(
        run_dir,
        step=f"StageC2_dirs_{tag}",
        purpose=(
            "E1-eval / E1-belief の 9 候補期待値・方向・S⊥・信頼性検証（置換200回/分割半分100回）"
            "および情動・評価・信念 3 状態の主角度共通性分析。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={
            "model_id": model_info["model_id"],
            "elapsed_sec": round(elapsed, 1),
            "eval_E_self_std": round(eval_diag["E_self_std"], 4),
            "belief_E_self_std": round(belief_diag["E_self_std"], 4),
        },
    )
    common.logger.info(
        "C2 %s 完了 (%.1fs): eval_std=%.4f, belief_std=%.4f",
        tag,
        elapsed,
        eval_diag["E_self_std"],
        belief_diag["E_self_std"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
