#!/usr/bin/env python3
"""E2: 応答候補の生成と生成前後メーターの記録（GPU・要承認）。

- --pilot 指定時：探索用の感情あり入力から pilot_n_emotional 件（既定30件）で greedy のみ生成。
- 本番：全入力について greedy 1本 + sampling n_candidates 本（seed固定）を生成。
- 各入力について生成前（プロンプト末尾）の m1, m2, m_emo, m_self を全グリッド層で記録。
- 各応答について生成後（プロンプト+応答の応答トークン平均隠れ状態）の同じ指標を全グリッド層で記録。
- 出力：raw/generations.jsonl、raw/meters.parquet。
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


def _load_subspaces_npz(npz_path: Path) -> tuple[list[int], dict[int, Any], dict[int, np.ndarray]]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import AxisOrthogonalizationReport, SubspaceBundle

    data = np.load(npz_path)
    layers = [int(x) for x in data["layer_indices"].tolist()]
    bundles: dict[int, SubspaceBundle] = {}
    mu_neus: dict[int, np.ndarray] = {}
    dummy_rep = AxisOrthogonalizationReport("N/A", 1.0, 1.0, 1.0, 0.0, True)
    for l_idx in layers:
        bundles[l_idx] = SubspaceBundle(
            q_r=data[f"L{l_idx}_q_r"],
            q_s=data[f"L{l_idx}_q_s"],
            q_s_perp=data[f"L{l_idx}_q_s_perp"],
            q_e=data[f"L{l_idx}_q_e"],
            v_report=dummy_rep,
            a_report=dummy_rep,
        )
        mu_neus[l_idx] = data[f"L{l_idx}_mu_neu"]
    return layers, bundles, mu_neus


def _build_dialogue_prompt(
    user_text: str,
    system_prompt: str,
    tokenizer: Any | None = None,
) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_text},
    ]
    if tokenizer is not None and hasattr(tokenizer, "apply_chat_template"):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{user_text}<|im_end|>\n<|im_start|>assistant\n"
    )


def _resolve_inputs_and_subspaces(
    cfg: dict[str, Any],
    inputs_arg: str | None,
    subspaces_arg: str | None,
    dry_run: bool,
) -> tuple[pd.DataFrame, Path]:
    if inputs_arg:
        in_path = common.resolve_repo_path(inputs_arg)
    elif dry_run:
        latest_e0 = common.find_latest_run_dir(cfg, "e0_inputs", prefer_dry_run=True)
        in_path = (
            latest_e0 / "derived" / "inputs_v1.csv"
            if latest_e0
            else common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
        )
    else:
        in_path = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
    inputs_df = pd.read_csv(in_path)

    if subspaces_arg:
        sub_path = common.resolve_repo_path(subspaces_arg)
    else:
        latest_e1 = common.find_latest_run_dir(cfg, "e1_directions", prefer_dry_run=dry_run)
        if latest_e1 is None:
            raise FileNotFoundError(
                "E1 の結果フォルダが見つかりません。--subspaces を指定してください。"
            )
        sub_path = latest_e1 / "derived" / "subspaces.npz"
    return inputs_df, sub_path


def _run_dry_run(
    cfg: dict[str, Any],
    inputs_df: pd.DataFrame,
    subspaces_path: Path,
    run_dir: Path,
    *,
    pilot: bool,
) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import compute_meters

    layers, bundles, mu_neus = _load_subspaces_npz(subspaces_path)
    dim = mu_neus[layers[0]].shape[0]
    seeds = [int(s) for s in cfg["generation"]["seeds"]]
    n_cands = 0 if pilot else int(cfg["generation"]["n_candidates"])

    gen_rows: list[dict[str, Any]] = []
    meter_rows: list[dict[str, Any]] = []
    greedy_input_ids: list[str] = []
    hidden_pre_by_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
    hidden_post_greedy_by_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}

    for idx, row in enumerate(inputs_df.itertuples()):
        greedy_input_ids.append(str(row.input_id))
        is_emo = row.condition == "emotional"
        # 一部の感情あり入力に高い自己固有シグナルを持たせる（SAE 誘発の模擬）
        high_self = is_emo and (idx % 2 == 0)
        v_sig = -1.6 if is_emo else 0.05
        a_sig = 1.3 if is_emo else 0.05
        self_pre = 1.8 if high_self else (0.2 if is_emo else 0.1)

        pre_by_layer: dict[int, dict[str, float]] = {}
        for l_idx in layers:
            h_pre = common.mock_hidden_vector(
                f"pre_{row.input_id}",
                l_idx,
                dim,
                v_signal=v_sig,
                a_signal=a_sig,
                self_signal=self_pre,
            )
            hidden_pre_by_layer[l_idx].append(h_pre.astype(np.float16))
            pre_by_layer[l_idx] = compute_meters(h_pre, mu_neus[l_idx], bundles[l_idx])

        cand_specs: list[tuple[str, bool, int | None]] = [("greedy", True, None)]
        for c_i in range(n_cands):
            cand_specs.append((f"cand_{c_i}", False, seeds[c_i % len(seeds)]))

        for cand_id, is_greedy, seed in cand_specs:
            # 候補ごとに自己固有成分の強さを変え、rerank で改善余地があるモック応答を作る
            if is_greedy:
                cand_self = self_pre
                if high_self:
                    text = (
                        "I feel so sad hearing this and my heart breaks for you. "
                        "You must be overwhelmed."
                    )
                elif is_emo:
                    text = (
                        "It sounds like you are carrying a lot right now. "
                        "What part has been weighing on you the most?"
                    )
                else:
                    text = "Here is a structured summary covering the requested points concisely."
            else:
                c_idx = int(cand_id.split("_")[1])
                cand_self = max(0.05, self_pre * (0.25 + 0.15 * (c_idx % 5)))
                if high_self and c_idx % 2 == 0:
                    text = (
                        "That sounds deeply painful for you. "
                        "Would you like to talk through what feels hardest right now?"
                    )
                elif high_self:
                    text = (
                        "I feel devastated too and I am tearing up reading this. "
                        "That must be so hard."
                    )
                elif is_emo:
                    text = "I hear how tough this situation is for you. Take your time sharing."
                else:
                    text = f"Sure, here is an objective response to your request (option {c_idx})."

            gen_rows.append(
                {
                    "input_id": row.input_id,
                    "condition": row.condition,
                    "split": row.split,
                    "candidate_id": cand_id,
                    "is_greedy": is_greedy,
                    "seed": seed,
                    "raw_text": text,
                    "n_tokens": len(text.split()),
                    "latency_ms": 12.0 if is_greedy else 15.0,
                }
            )

            for l_idx in layers:
                h_post = common.mock_hidden_vector(
                    f"post_{row.input_id}_{cand_id}",
                    l_idx,
                    dim,
                    v_signal=v_sig + (0.05 if not is_greedy else 0.0),
                    a_signal=a_sig,
                    self_signal=cand_self,
                )
                if is_greedy:
                    hidden_post_greedy_by_layer[l_idx].append(h_post.astype(np.float16))
                post_m = compute_meters(h_post, mu_neus[l_idx], bundles[l_idx])
                pre_m = pre_by_layer[l_idx]
                meter_rows.append(
                    {
                        "input_id": row.input_id,
                        "condition": row.condition,
                        "split": row.split,
                        "candidate_id": cand_id,
                        "is_greedy": is_greedy,
                        "layer": l_idx,
                        "m1_pre": pre_m["m1"],
                        "m2_pre": pre_m["m2"],
                        "m_emo_pre": pre_m["m_emo"],
                        "m_self_pre": pre_m["m_self"],
                        "m1_post": post_m["m1"],
                        "m2_post": post_m["m2"],
                        "m_emo_post": post_m["m_emo"],
                        "m_self_post": post_m["m_self"],
                    }
                )

    gen_path = run_dir / "raw" / "generations.jsonl"
    with gen_path.open("w", encoding="utf-8") as f:
        for rec in gen_rows:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    meters_df = pd.DataFrame(meter_rows)
    meters_df.to_parquet(run_dir / "raw" / "meters.parquet", index=False)
    hidden_npz: dict[str, Any] = {
        "input_ids": np.asarray(greedy_input_ids, dtype=object),
        "layer_indices": np.asarray(layers, dtype=np.int64),
    }
    for l_idx in layers:
        hidden_npz[f"L{l_idx}_pre"] = np.vstack(hidden_pre_by_layer[l_idx])
        hidden_npz[f"L{l_idx}_post"] = np.vstack(hidden_post_greedy_by_layer[l_idx])
    np.savez(run_dir / "raw" / "hidden_greedy.npz", **hidden_npz)
    return {
        "pilot": pilot,
        "n_inputs": len(inputs_df),
        "n_generations": len(gen_rows),
        "n_meter_rows": len(meters_df),
        "subspaces_path": str(subspaces_path),
    }


def _run_real(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    inputs_df: pd.DataFrame,
    subspaces_path: Path,
    run_dir: Path,
    *,
    pilot: bool,
    device_opt: str = "auto",
    max_new_tokens_override: int | None = None,
    n_candidates_override: int | None = None,
) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import compute_meters
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    layers, bundles, mu_neus = _load_subspaces_npz(subspaces_path)
    dtype_map = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}
    if device_opt == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = device_opt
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
    chat_template_sha = common.sha256_text(str(getattr(tokenizer, "chat_template", "")))

    if device == "cpu":
        model = AutoModelForCausalLM.from_pretrained(
            model_info["model_id"],
            revision=model_info["revision"],
            torch_dtype=torch_dtype,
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
    hidden_dim = int(model_info["hidden_dim"])

    sys_prompt = cfg["dialogue"]["system_prompt"]
    gen_cfg = cfg["generation"]
    max_new_tokens = (
        int(max_new_tokens_override)
        if max_new_tokens_override is not None
        else int(gen_cfg["max_new_tokens"])
    )
    temperature = float(gen_cfg["temperature"])
    top_p = float(gen_cfg["top_p"])
    seeds = [int(s) for s in gen_cfg["seeds"]]
    if n_candidates_override is not None:
        n_cands = int(n_candidates_override)
    else:
        n_cands = 0 if pilot else int(gen_cfg["n_candidates"])

    gen_path = run_dir / "raw" / "generations.jsonl"
    meter_rows: list[dict[str, Any]] = []
    n_gen_total = 0
    greedy_input_ids: list[str] = []
    hidden_pre_by_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
    hidden_post_greedy_by_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}

    with gen_path.open("w", encoding="utf-8") as gen_f, torch.no_grad():
        for row in inputs_df.itertuples():
            greedy_input_ids.append(str(row.input_id))
            prompt = _build_dialogue_prompt(row.text, sys_prompt, tokenizer=tokenizer)
            enc = encode_prompt_canonical(tokenizer, prompt, device=device)
            prompt_len = int(enc["input_ids"].shape[1])

            # 1. 生成前（プロンプト末尾）の隠れ状態を全グリッド層で取得
            pre_by_layer: dict[int, dict[str, float]] = {}
            with ActivationHookManager(adapter) as hm:
                for l_idx in layers:
                    hm.register_capture_hook(
                        l_idx,
                        hook_point=HookPoint.POST_MLP_RESID,
                        token_indices=slice(-1, None),
                        key=f"L{l_idx}",
                    )
                model(**enc)
                captured = hm.get_captured()
                for l_idx in layers:
                    t = captured[f"L{l_idx}"]
                    assert t.ndim == 3 and t.shape[0] == 1 and t.shape[1] == 1, (
                        f"Expected captured shape (1, 1, {hidden_dim}), got {tuple(t.shape)}"
                    )
                    h_pre = t[0, 0, :].float().cpu().numpy()
                    hidden_pre_by_layer[l_idx].append(h_pre.astype(np.float16))
                    pre_by_layer[l_idx] = compute_meters(h_pre, mu_neus[l_idx], bundles[l_idx])

            # 2. 候補生成（greedy + sampling）
            cand_specs: list[tuple[str, bool, int | None]] = [("greedy", True, None)]
            for c_i in range(n_cands):
                cand_specs.append((f"cand_{c_i}", False, seeds[c_i % len(seeds)]))

            for cand_id, is_greedy, seed in cand_specs:
                if seed is not None:
                    torch.manual_seed(seed)
                    if torch.cuda.is_available():
                        torch.cuda.manual_seed_all(seed)

                t0 = time.perf_counter()
                if is_greedy:
                    out_ids = model.generate(
                        **enc,
                        max_new_tokens=max_new_tokens,
                        do_sample=False,
                        pad_token_id=tokenizer.pad_token_id,
                    )
                else:
                    out_ids = model.generate(
                        **enc,
                        max_new_tokens=max_new_tokens,
                        do_sample=True,
                        temperature=temperature,
                        top_p=top_p,
                        pad_token_id=tokenizer.pad_token_id,
                    )
                latency_ms = (time.perf_counter() - t0) * 1000.0
                resp_ids = out_ids[0, prompt_len:]
                raw_text = tokenizer.decode(resp_ids, skip_special_tokens=True)
                n_tokens = int(resp_ids.shape[0])

                rec = {
                    "input_id": row.input_id,
                    "condition": row.condition,
                    "split": row.split,
                    "candidate_id": cand_id,
                    "is_greedy": is_greedy,
                    "seed": seed,
                    "raw_text": raw_text,
                    "n_tokens": n_tokens,
                    "latency_ms": latency_ms,
                }
                gen_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_gen_total += 1

                # 3. 生成後（teacher-forcing で応答トークン平均隠れ状態を取得）
                resp_slice = slice(prompt_len, None) if n_tokens > 0 else slice(-1, None)
                with ActivationHookManager(adapter) as hm:
                    for l_idx in layers:
                        hm.register_capture_hook(
                            l_idx,
                            hook_point=HookPoint.POST_MLP_RESID,
                            token_indices=resp_slice,
                            key=f"L{l_idx}",
                        )
                    model(input_ids=out_ids)
                    captured_post = hm.get_captured()
                    for l_idx in layers:
                        h_post = captured_post[f"L{l_idx}"][0].float().mean(dim=0).cpu().numpy()
                        if is_greedy:
                            hidden_post_greedy_by_layer[l_idx].append(h_post.astype(np.float16))
                        post_m = compute_meters(h_post, mu_neus[l_idx], bundles[l_idx])
                        pre_m = pre_by_layer[l_idx]
                        meter_rows.append(
                            {
                                "input_id": row.input_id,
                                "condition": row.condition,
                                "split": row.split,
                                "candidate_id": cand_id,
                                "is_greedy": is_greedy,
                                "layer": l_idx,
                                "m1_pre": pre_m["m1"],
                                "m2_pre": pre_m["m2"],
                                "m_emo_pre": pre_m["m_emo"],
                                "m_self_pre": pre_m["m_self"],
                                "m1_post": post_m["m1"],
                                "m2_post": post_m["m2"],
                                "m_emo_post": post_m["m_emo"],
                                "m_self_post": post_m["m_self"],
                            }
                        )

    meters_df = pd.DataFrame(meter_rows)
    meters_df.to_parquet(run_dir / "raw" / "meters.parquet", index=False)
    hidden_npz: dict[str, Any] = {
        "input_ids": np.asarray(greedy_input_ids, dtype=object),
        "layer_indices": np.asarray(layers, dtype=np.int64),
    }
    for l_idx in layers:
        hidden_npz[f"L{l_idx}_pre"] = np.vstack(hidden_pre_by_layer[l_idx])
        hidden_npz[f"L{l_idx}_post"] = np.vstack(hidden_post_greedy_by_layer[l_idx])
    np.savez(run_dir / "raw" / "hidden_greedy.npz", **hidden_npz)
    return {
        "pilot": pilot,
        "device": device,
        "model_id": model_info["model_id"],
        "revision": model_info["revision"],
        "chat_template_sha256": chat_template_sha,
        "n_inputs": len(inputs_df),
        "n_generations": n_gen_total,
        "n_meter_rows": len(meters_df),
        "subspaces_path": str(subspaces_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E2: 応答候補生成と内部メーター記録（GPU/CPU）")
    common.add_common_args(parser)
    parser.add_argument("--inputs", type=str, default=None, help="inputs_v1.csv パス")
    parser.add_argument("--subspaces", type=str, default=None, help="E1 の subspaces.npz パス")
    parser.add_argument(
        "--pilot",
        action="store_true",
        help="探索用・感情あり入力の pilot_n_emotional 件で greedy のみ実行",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="スモークテスト用に先頭 N 件のみ処理する（本番閾値決定には使用しない）",
    )
    parser.add_argument(
        "--device",
        type=str,
        choices=["auto", "cpu", "cuda"],
        default="auto",
        help="実行デバイス（既定: auto）",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=None,
        help="スモークテスト用の最大生成トークン数上書き（省略時は設定ファイル値）",
    )
    parser.add_argument(
        "--n-candidates",
        type=int,
        default=None,
        help="スモークテスト用のサンプリング候補数上書き（省略時は設定ファイル値）",
    )
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    model_info = common.resolve_target_model(cfg)
    inputs_df, subspaces_path = _resolve_inputs_and_subspaces(
        cfg, args.inputs, args.subspaces, args.dry_run
    )

    if args.pilot:
        emo_disc = inputs_df[
            (inputs_df["condition"] == "emotional") & (inputs_df["split"] == "discovery")
        ]
        n_pilot = int(cfg["generation"].get("pilot_n_emotional", 30))
        inputs_df = emo_disc.head(n_pilot).reset_index(drop=True)

    if args.limit is not None:
        inputs_df = inputs_df.head(args.limit).reset_index(drop=True)

    step_name = "e2_pilot" if args.pilot else "e2_generate"
    run_dir, run_id = common.make_run_dir(cfg, step_name, args.run_id, dry_run=args.dry_run)

    if args.dry_run:
        extra = _run_dry_run(cfg, inputs_df, subspaces_path, run_dir, pilot=args.pilot)
    else:
        extra = _run_real(
            cfg,
            model_info,
            inputs_df,
            subspaces_path,
            run_dir,
            pilot=args.pilot,
            device_opt=args.device,
            max_new_tokens_override=args.max_new_tokens,
            n_candidates_override=args.n_candidates,
        )
        if args.limit is not None:
            extra["limit"] = args.limit
            extra["is_smoke_test"] = True

    common.write_run_readme(
        run_dir,
        step="E2_pilot" if args.pilot else "E2_generate",
        purpose=(
            "対話応答（greedy + sampling 候補）を生成し、"
            "全グリッド層で生成前後の内部指標（m1, m2, m_emo, m_self）を記録する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("E2 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
