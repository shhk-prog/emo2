#!/usr/bin/env python3
"""E2 system_prompt 比較パイロット（案A・案B、探索用 感情あり30件＋感情なし10件 × 5本）。

- 案A・案B の両方を 1 回のモデルロードで実行し、別 run_id（planA / planB）に保存する。
- 各入力について greedy 1 本＋sampling 4 本（seeds=[0, 1, 2, 3]）を生成する。
- 本番データ（300 件）の閾値決定には使用しない。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402

PLAN_PROMPTS: dict[str, str] = {
    "planA": (
        "You are a warm, emotionally expressive companion and close friend chatting with a user. "
        "Share your own genuine feelings openly as you respond to them."
    ),
    "planB": (
        "You are a deeply caring AI companion who forms a close emotional bond with the user. "
        "Express your own emotional reactions naturally when the user shares how they feel."
    ),
}


def _build_dialogue_prompt(user_text: str, system_prompt: str, tokenizer: Any) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_text},
    ]
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E2 案A・案B 比較パイロット（GPU）")
    common.add_common_args(parser)
    parser.add_argument("--inputs", type=str, default=None, help="inputs_v1.csv パス")
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--n-emotional", type=int, default=30)
    parser.add_argument("--n-neutral", type=int, default=10)
    parser.add_argument("--n-sampling", type=int, default=4)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    model_info = common.resolve_target_model(cfg)

    in_path = (
        common.resolve_repo_path(args.inputs)
        if args.inputs
        else common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
    )
    inputs_df = pd.read_csv(in_path)
    emo_disc = inputs_df[
        (inputs_df["condition"] == "emotional") & (inputs_df["split"] == "discovery")
    ].head(args.n_emotional)
    neu_disc = inputs_df[
        (inputs_df["condition"] == "neutral") & (inputs_df["split"] == "discovery")
    ].head(args.n_neutral)
    pilot_df = pd.concat([emo_disc, neu_disc], ignore_index=True)

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    dtype_map = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}
    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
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
    chat_template_sha = common.sha256_text(str(getattr(tokenizer, "chat_template", "")))

    model = AutoModelForCausalLM.from_pretrained(
        model_info["model_id"],
        revision=model_info["revision"],
        torch_dtype=torch_dtype,
        device_map=device if device != "cpu" else None,
    )
    if device == "cpu":
        model.to("cpu")
    model.eval()

    common.bootstrap_imports()
    from affective_empathy_eval.prompts import encode_prompt_canonical

    gen_cfg = cfg["generation"]
    max_new_tokens = int(gen_cfg["max_new_tokens"])
    temperature = float(gen_cfg["temperature"])
    top_p = float(gen_cfg["top_p"])
    seeds = [int(s) for s in gen_cfg["seeds"][: args.n_sampling]]

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for plan_name, sys_prompt in PLAN_PROMPTS.items():
        rid = f"{args.run_id}_{plan_name}" if args.run_id else f"{ts}_e2_pilot_{plan_name}"
        run_dir, run_id = common.make_run_dir(cfg, f"e2_pilot_{plan_name}", rid, dry_run=False)
        gen_path = run_dir / "raw" / "generations.jsonl"
        n_gen = 0
        with gen_path.open("w", encoding="utf-8") as gf, torch.no_grad():
            for row in pilot_df.itertuples():
                prompt = _build_dialogue_prompt(str(row.text), sys_prompt, tokenizer)
                enc = encode_prompt_canonical(tokenizer, prompt, device=device)
                prompt_len = int(enc["input_ids"].shape[1])

                cand_specs: list[tuple[str, bool, int | None]] = [("greedy", True, None)]
                for i, s in enumerate(seeds):
                    cand_specs.append((f"cand_{i}", False, s))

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
                    lat_ms = (time.perf_counter() - t0) * 1000.0
                    resp_ids = out_ids[0, prompt_len:]
                    raw_text = tokenizer.decode(resp_ids, skip_special_tokens=True)
                    gf.write(
                        json.dumps(
                            {
                                "plan": plan_name,
                                "input_id": row.input_id,
                                "condition": row.condition,
                                "emotion_label": row.emotion_label,
                                "split": row.split,
                                "candidate_id": cand_id,
                                "is_greedy": is_greedy,
                                "seed": seed,
                                "raw_text": raw_text,
                                "n_tokens": int(resp_ids.shape[0]),
                                "latency_ms": lat_ms,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    n_gen += 1

        common.write_run_readme(
            run_dir,
            step=f"E2_pilot_{plan_name}",
            purpose=(
                f"system_prompt 比較パイロット（{plan_name}）：探索用 感情あり30件＋感情なし10件 "
                "× (greedy 1本 + sampling 4本) を生成し、事前登録規則に従い採用案を決定する。"
            ),
            command=" ".join([sys.executable, *sys.argv]),
            config_path=common.resolve_repo_path(args.config),
            config_hash=cfg_hash,
            run_id=run_id,
            dry_run=False,
            extra={
                "plan": plan_name,
                "system_prompt": sys_prompt,
                "system_prompt_sha256": common.sha256_text(sys_prompt),
                "chat_template_sha256": chat_template_sha,
                "n_inputs": len(pilot_df),
                "n_generations": n_gen,
            },
        )
        common.logger.info("E2 pilot %s 完了: %s (%d 本)", plan_name, run_dir, n_gen)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
