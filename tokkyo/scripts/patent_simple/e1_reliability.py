#!/usr/bin/env python3
"""E1 自己方向の信頼性検証（隠れ状態 H_R/H_S の保存＋CPU 置換検定200回・分割半分100回）。

- --extract-hidden: EmoBank 1000 件の READER/SELF プロンプト末尾隠れ状態を抽出し npz 保存（GPU）。
- --analyze-only: 保存済み H_R/H_S と E1 の emobank_train_self_va.csv・subspaces.npz を用い、
  CPU のみで置換検定（200回）および分割半分安定性（100回）を算出する。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402


def _extract_hidden_rs(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    run_dir: Path,
    device_opt: str,
) -> Path:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import TaskType, build_prompt, encode_prompt_canonical

    dtype_map = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}
    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if device_opt == "auto" else device_opt
    )
    torch_dtype = (
        torch.float32
        if device == "cpu"
        else dtype_map.get(str(model_info["dtype"]), torch.bfloat16)
    )

    tokenizer = AutoTokenizer.from_pretrained(
        model_info["model_id"], revision=model_info["revision"]
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    if device == "cpu":
        model = AutoModelForCausalLM.from_pretrained(
            model_info["model_id"], revision=model_info["revision"], torch_dtype=torch_dtype
        )
        model.to("cpu")
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_info["model_id"],
            revision=model_info["revision"],
            torch_dtype=torch_dtype,
            device_map=device,
        )
    model.eval()
    adapter = get_model_adapter(model, model_info["adapter"])
    layers = model_info["layer_indices"]
    hidden_dim = int(model_info["hidden_dim"])

    eb_df = pd.read_csv(common.resolve_repo_path(cfg["data"]["emobank_path"]))
    split_name = str(cfg["directions"]["emobank_split_for_directions"])
    if split_name.lower() == "all":
        eb_use = eb_df.dropna(subset=["text", "reader_V", "reader_A"]).reset_index(drop=True)
    else:
        eb_use = (
            eb_df[eb_df["split"] == split_name]
            .dropna(subset=["text", "reader_V", "reader_A"])
            .reset_index(drop=True)
        )

    fmt = cfg["dialogue"]["format"]
    reader_prompts = [
        build_prompt(t, task=TaskType.READER, format_type=fmt, tokenizer=tokenizer)
        for t in eb_use["text"].tolist()
    ]
    self_prompts = [
        build_prompt(t, task=TaskType.SELF, format_type=fmt, tokenizer=tokenizer)
        for t in eb_use["text"].tolist()
    ]

    def capture_all(prompts: list[str]) -> dict[int, np.ndarray]:
        per_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
        with torch.no_grad():
            for p in prompts:
                enc = encode_prompt_canonical(tokenizer, p, device=device)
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
                        per_layer[l_idx].append(t[0, 0, :].float().cpu().numpy().astype(np.float16))
        return {l_idx: np.vstack(vecs) for l_idx, vecs in per_layer.items()}

    h_r = capture_all(reader_prompts)
    h_s = capture_all(self_prompts)

    payload: dict[str, Any] = {
        "layer_indices": np.asarray(layers, dtype=np.int64),
        "stimulus_ids": np.asarray(eb_use["stimulus_id"].astype(str).tolist(), dtype=object),
    }
    for l_idx in layers:
        payload[f"L{l_idx}_H_R"] = h_r[l_idx]
        payload[f"L{l_idx}_H_S"] = h_s[l_idx]
    out_npz = run_dir / "raw" / "emobank_hidden_rs.npz"
    np.savez(out_npz, **payload)
    return out_npz


def _unit_orth(vec: np.ndarray, q_r: np.ndarray) -> np.ndarray:
    res = vec - q_r @ (q_r.T @ vec)
    res = res - q_r @ (q_r.T @ res)
    n = float(np.linalg.norm(res))
    return res / (n + 1e-12)


def _analyze_reliability(
    cfg: dict[str, Any],
    hidden_npz_path: Path,
    e1_dir: Path,
    run_dir: Path,
    n_perm: int,
    n_splits: int,
) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import build_subspaces
    from affective_empathy_eval.interventions import extract_conditional_directions

    hid = np.load(hidden_npz_path, allow_pickle=True)
    sub = np.load(e1_dir / "derived" / "subspaces.npz")
    va_df = pd.read_csv(e1_dir / "raw" / "emobank_train_self_va.csv")

    reader_v = va_df["reader_V"].to_numpy(dtype=np.float64)
    reader_a = va_df["reader_A"].to_numpy(dtype=np.float64)
    self_v = va_df["self_E_V"].to_numpy(dtype=np.float64)
    self_a = va_df["self_E_A"].to_numpy(dtype=np.float64)
    n_samples = len(va_df)

    layers = [int(x) for x in hid["layer_indices"].tolist()]
    method = cfg["directions"]["method"]
    thresh = float(cfg["directions"].get("residual_norm_ratio_threshold", 0.10))
    rng = np.random.default_rng(int(cfg["data"]["seed"]))

    results: dict[str, Any] = {}
    for l_idx in layers:
        h_r = hid[f"L{l_idx}_H_R"].astype(np.float64)
        h_s = hid[f"L{l_idx}_H_S"].astype(np.float64)
        q_r = sub[f"L{l_idx}_q_r"].astype(np.float64)

        d_r_v, d_r_a = extract_conditional_directions(h_r, reader_v, reader_a, method=method)
        d_s_v, d_s_a = extract_conditional_directions(h_s, self_v, self_a, method=method)
        obs = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a, residual_norm_ratio_threshold=thresh)

        # (a) 置換検定（200 回）
        perm_v_ratio, perm_v_cos = [], []
        perm_a_ratio, perm_a_cos = [], []
        for _ in range(n_perm):
            p_idx = rng.permutation(n_samples)
            pv, pa = extract_conditional_directions(
                h_s, self_v[p_idx], self_a[p_idx], method=method
            )
            b_p = build_subspaces(d_r_v, d_r_a, pv, pa, residual_norm_ratio_threshold=thresh)
            perm_v_ratio.append(b_p.v_report.residual_norm_ratio)
            perm_v_cos.append(b_p.v_report.cos_to_reader_subspace)
            perm_a_ratio.append(b_p.a_report.residual_norm_ratio)
            perm_a_cos.append(b_p.a_report.cos_to_reader_subspace)

        def _perm_stats(obs_val: float, null_vals: list[float]) -> dict[str, float]:
            arr = np.asarray(null_vals, dtype=np.float64)
            return {
                "observed": float(obs_val),
                "null_mean": float(np.mean(arr)),
                "null_std": float(np.std(arr)),
                "null_q05": float(np.quantile(arr, 0.05)),
                "null_q95": float(np.quantile(arr, 0.95)),
                "p_ge_obs": float((np.sum(arr >= obs_val) + 1) / (len(arr) + 1)),
                "p_le_obs": float((np.sum(arr <= obs_val) + 1) / (len(arr) + 1)),
            }

        # (b) 分割半分安定性（100 回）
        cos_sv, cos_sa, cos_sp_v, cos_sp_a = [], [], [], []
        half = n_samples // 2
        for _ in range(n_splits):
            p_idx = rng.permutation(n_samples)
            i1, i2 = p_idx[:half], p_idx[half : 2 * half]
            v1, a1 = extract_conditional_directions(h_s[i1], self_v[i1], self_a[i1], method=method)
            v2, a2 = extract_conditional_directions(h_s[i2], self_v[i2], self_a[i2], method=method)
            cos_sv.append(float(np.dot(v1, v2)))
            cos_sa.append(float(np.dot(a1, a2)))
            cos_sp_v.append(float(np.dot(_unit_orth(v1, q_r), _unit_orth(v2, q_r))))
            cos_sp_a.append(float(np.dot(_unit_orth(a1, q_r), _unit_orth(a2, q_r))))

        def _split_stats(vals: list[float]) -> dict[str, float]:
            arr = np.asarray(vals, dtype=np.float64)
            return {
                "mean": float(np.mean(arr)),
                "std": float(np.std(arr)),
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
            }

        results[f"L{l_idx}"] = {
            "permutation_test": {
                "n_perm": n_perm,
                "v_residual_norm_ratio": _perm_stats(
                    obs.v_report.residual_norm_ratio, perm_v_ratio
                ),
                "v_cos_to_reader": _perm_stats(obs.v_report.cos_to_reader_subspace, perm_v_cos),
                "a_residual_norm_ratio": _perm_stats(
                    obs.a_report.residual_norm_ratio, perm_a_ratio
                ),
                "a_cos_to_reader": _perm_stats(obs.a_report.cos_to_reader_subspace, perm_a_cos),
            },
            "split_half_stability": {
                "n_splits": n_splits,
                "d_S_V_cos": _split_stats(cos_sv),
                "d_S_A_cos": _split_stats(cos_sa),
                "d_S_perp_V_cos": _split_stats(cos_sp_v),
                "d_S_perp_A_cos": _split_stats(cos_sp_a),
            },
        }

    out_json = run_dir / "derived" / "e1_reliability.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E1 自己方向の信頼性検証（置換検定・分割半分）")
    common.add_common_args(parser)
    parser.add_argument("--extract-hidden", action="store_true", help="H_R/H_S を抽出・保存（GPU）")
    parser.add_argument(
        "--analyze-only", action="store_true", help="CPU で置換検定・分割半分を実行"
    )
    parser.add_argument("--hidden-npz", type=str, default=None, help="既存の emobank_hidden_rs.npz")
    parser.add_argument("--e1-dir", type=str, required=True, help="E1 本番結果フォルダ")
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--n-perm", type=int, default=200)
    parser.add_argument("--n-splits", type=int, default=100)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    model_info = common.resolve_target_model(cfg)
    e1_dir = common.resolve_repo_path(args.e1_dir)

    run_dir, run_id = common.make_run_dir(cfg, "e1_reliability", args.run_id, dry_run=args.dry_run)

    extra: dict[str, Any] = {"e1_dir": str(e1_dir)}
    hidden_npz: Path | None = common.resolve_repo_path(args.hidden_npz) if args.hidden_npz else None
    if args.extract_hidden:
        hidden_npz = _extract_hidden_rs(cfg, model_info, run_dir, args.device)
        extra["hidden_npz"] = str(hidden_npz)
    if args.analyze_only:
        if hidden_npz is None or not hidden_npz.exists():
            raise FileNotFoundError("emobank_hidden_rs.npz が見つかりません。")
        _analyze_reliability(cfg, hidden_npz, e1_dir, run_dir, args.n_perm, args.n_splits)
        extra["n_perm"] = args.n_perm
        extra["n_splits"] = args.n_splits

    common.write_run_readme(
        run_dir,
        step="E1_reliability",
        purpose=(
            "EmoBank 1000件の H_R/H_S 保存および自己方向 d_S・d_S⊥ の"
            "置換検定（200回）・分割半分安定性（100回）を検証する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("E1 reliability 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
