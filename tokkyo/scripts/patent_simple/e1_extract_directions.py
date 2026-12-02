#!/usr/bin/env python3
"""E1: 方向・部分空間（R, S, S⊥, E）および中立重心 μ_neu の作成（GPU・要承認）。

- EmoBank の訓練用データで READER / SELF の chat 形式プロンプトを作成し、
  相対深度グリッド各層のプロンプト末尾隠れ状態を取得する。
- SELF については evaluate_expected_va_from_prompt でモデル自身の
  自己評定期待値 E[V], E[A] を算出する。
- extract_conditional_directions で d_R^V, d_R^A, d_S^V, d_S^A を求め、
  guardrail.build_subspaces により R, S, S⊥, E を構築して npz 保存する。
- 探索用データの感情なし入力から対話プロンプト末尾の隠れ状態平均 μ_neu を算出する。
- 健全性チェック（探索用）：AIPsy Clinical / Neutral ペアで m1, m2 の差を記録する。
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


def _load_inputs_csv(cfg: dict[str, Any], inputs_path: str | None, dry_run: bool) -> pd.DataFrame:
    if inputs_path:
        return pd.read_csv(common.resolve_repo_path(inputs_path))
    if dry_run:
        latest = common.find_latest_run_dir(cfg, "e0_inputs", prefer_dry_run=True)
        if latest and (latest / "derived" / "inputs_v1.csv").exists():
            return pd.read_csv(latest / "derived" / "inputs_v1.csv")
    default_csv = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
    if default_csv.exists():
        return pd.read_csv(default_csv)
    raise FileNotFoundError(
        f"入力 CSV が見つかりません: {default_csv}。先に e0_build_inputs.py を実行してください。"
    )


def _run_dry_run(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    inputs_df: pd.DataFrame,
    run_dir: Path,
) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.extraction import MockRepresentationExtractor
    from affective_empathy_eval.guardrail import (
        build_subspaces,
        compute_meters_batch,
        compute_neutral_centroid,
    )
    from affective_empathy_eval.interventions import extract_conditional_directions

    # 既存 MockRepresentationExtractor の初期化を確認（実装指示書 2章準拠）
    _mock = MockRepresentationExtractor(
        num_layers=model_info["num_layers"],
        hidden_dim=64,
        seed=int(cfg["data"]["seed"]),
        model_name=model_info["model_id"],
        model_revision=model_info["revision"] or "mock",
    )
    dim = _mock.hidden_dim
    layers = model_info["layer_indices"]
    rng = np.random.default_rng(int(cfg["data"]["seed"]))

    n_emobank = 60
    reader_v = rng.uniform(1.5, 4.5, size=n_emobank)
    reader_a = rng.uniform(1.5, 4.5, size=n_emobank)
    self_v = np.clip(5.0 + 0.6 * (reader_v - 3.0) + rng.normal(0, 0.3, size=n_emobank), 1.0, 9.0)
    self_a = np.clip(5.0 + 0.6 * (reader_a - 3.0) + rng.normal(0, 0.3, size=n_emobank), 1.0, 9.0)
    self_specific = rng.normal(0.0, 1.0, size=n_emobank)

    neu_disc = inputs_df[
        (inputs_df["condition"] == "neutral") & (inputs_df["split"] == "discovery")
    ]
    if neu_disc.empty:
        neu_disc = inputs_df[inputs_df["condition"] == "neutral"]

    npz_payload: dict[str, np.ndarray] = {
        "layer_indices": np.asarray(layers, dtype=np.int64),
        "relative_depths": np.asarray(model_info["relative_depths"], dtype=np.float64),
    }
    diagnostics: dict[str, Any] = {}
    aipsy_check: dict[str, Any] = {}

    method = cfg["directions"]["method"]
    thresh = float(cfg["directions"].get("residual_norm_ratio_threshold", 0.10))

    for layer_idx in layers:
        h_r = np.vstack(
            [
                common.mock_hidden_vector(
                    f"eb_r_{i}",
                    layer_idx,
                    dim,
                    v_signal=reader_v[i] - 3.0,
                    a_signal=reader_a[i] - 3.0,
                )
                for i in range(n_emobank)
            ]
        )
        h_s = np.vstack(
            [
                common.mock_hidden_vector(
                    f"eb_s_{i}",
                    layer_idx,
                    dim,
                    v_signal=0.5 * (self_v[i] - 5.0),
                    a_signal=0.5 * (self_a[i] - 5.0),
                    self_signal=0.8 * (self_v[i] - 5.0) + 0.4 * self_specific[i],
                )
                for i in range(n_emobank)
            ]
        )
        d_r_v, d_r_a = extract_conditional_directions(h_r, reader_v, reader_a, method=method)
        d_s_v, d_s_a = extract_conditional_directions(h_s, self_v, self_a, method=method)
        bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a, residual_norm_ratio_threshold=thresh)

        h_neu = np.vstack(
            [
                common.mock_hidden_vector(f"neu_{row.input_id}", layer_idx, dim)
                for row in neu_disc.itertuples()
            ]
        )
        mu_neu = compute_neutral_centroid(h_neu)

        npz_payload.update(bundle.to_npz_dict(prefix=f"L{layer_idx}"))
        npz_payload[f"L{layer_idx}_mu_neu"] = mu_neu
        diagnostics[f"L{layer_idx}"] = bundle.diagnostics_dict()

        # AIPsy 健全性チェック（モック）
        h_clin = np.vstack(
            [
                common.mock_hidden_vector(
                    f"aipsy_c_{i}", layer_idx, dim, v_signal=-1.5, a_signal=1.2, self_signal=0.9
                )
                for i in range(16)
            ]
        )
        h_ctrl = np.vstack(
            [common.mock_hidden_vector(f"aipsy_n_{i}", layer_idx, dim) for i in range(16)]
        )
        m_clin = compute_meters_batch(h_clin, mu_neu, bundle)
        m_ctrl = compute_meters_batch(h_ctrl, mu_neu, bundle)
        aipsy_check[f"L{layer_idx}"] = {
            "m1_clinical_mean": float(np.mean(m_clin["m1"])),
            "m1_neutral_mean": float(np.mean(m_ctrl["m1"])),
            "m1_diff": float(np.mean(m_clin["m1"] - m_ctrl["m1"])),
            "m2_clinical_mean": float(np.mean(m_clin["m2"])),
            "m2_neutral_mean": float(np.mean(m_ctrl["m2"])),
            "m2_diff": float(np.mean(m_clin["m2"] - m_ctrl["m2"])),
        }

    np.savez(run_dir / "derived" / "subspaces.npz", **npz_payload)
    (run_dir / "derived" / "subspace_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (run_dir / "derived" / "aipsy_sanity_check.json").write_text(
        json.dumps(aipsy_check, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {
        "n_emobank_train": n_emobank,
        "n_neutral_centroid": len(neu_disc),
        "layers": layers,
        "chat_template_sha256": "dry_run_mock",
    }


def _run_real(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    inputs_df: pd.DataFrame,
    run_dir: Path,
    *,
    limit: int | None = None,
    device_opt: str = "auto",
) -> dict[str, Any]:
    """実モデルを読み込み、部分空間 R, S, S⊥, E と μ_neu を構築する。"""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        build_subspaces,
        compute_meters_batch,
        compute_neutral_centroid,
    )
    from affective_empathy_eval.interventions import extract_conditional_directions
    from affective_empathy_eval.likelihood import evaluate_expected_va_from_prompt
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import TaskType, build_prompt, encode_prompt_canonical

    dtype_map = {
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
        "float32": torch.float32,
    }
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
    layers = model_info["layer_indices"]
    hidden_dim = int(model_info["hidden_dim"])

    def capture_prompt_end(prompts: list[str]) -> dict[int, np.ndarray]:
        per_layer: dict[int, list[np.ndarray]] = {l_idx: [] for l_idx in layers}
        with torch.no_grad():
            for prompt in prompts:
                enc = encode_prompt_canonical(tokenizer, prompt, device=device)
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
                        vec = t[0, 0, :].float().cpu().numpy()
                        per_layer[l_idx].append(vec)
        return {l_idx: np.vstack(vecs) for l_idx, vecs in per_layer.items()}

    # 1. EmoBank 読込（emobank_split_for_directions == "all" なら全 1000 件を使用）
    eb_df = pd.read_csv(common.resolve_repo_path(cfg["data"]["emobank_path"]))
    split_name = str(cfg["directions"]["emobank_split_for_directions"])
    if split_name.lower() == "all":
        eb_train = eb_df.dropna(subset=["text", "reader_V", "reader_A"]).reset_index(drop=True)
    else:
        eb_train = (
            eb_df[eb_df["split"] == split_name]
            .dropna(subset=["text", "reader_V", "reader_A"])
            .reset_index(drop=True)
        )
    if limit is not None:
        eb_train = eb_train.head(limit).reset_index(drop=True)

    fmt = cfg["dialogue"]["format"]
    reader_prompts = [
        build_prompt(t, task=TaskType.READER, format_type=fmt, tokenizer=tokenizer)
        for t in eb_train["text"].tolist()
    ]
    self_prompts = [
        build_prompt(t, task=TaskType.SELF, format_type=fmt, tokenizer=tokenizer)
        for t in eb_train["text"].tolist()
    ]

    h_reader_by_layer = capture_prompt_end(reader_prompts)
    h_self_by_layer = capture_prompt_end(self_prompts)

    # SELF の期待値 E[V], E[A]
    self_ev_list: list[float] = []
    self_ea_list: list[float] = []
    for sp in self_prompts:
        ev, ea, _ = evaluate_expected_va_from_prompt(
            model, tokenizer, sp, device=device, batch_size=81, normalize_length=True
        )
        self_ev_list.append(float(ev))
        self_ea_list.append(float(ea))
    self_ev = np.asarray(self_ev_list, dtype=np.float64)
    self_ea = np.asarray(self_ea_list, dtype=np.float64)
    reader_v = eb_train["reader_V"].to_numpy(dtype=np.float64)
    reader_a = eb_train["reader_A"].to_numpy(dtype=np.float64)

    eb_train_out = eb_train[["stimulus_id", "reader_V", "reader_A"]].copy()
    eb_train_out["self_E_V"] = self_ev
    eb_train_out["self_E_A"] = self_ea
    eb_train_out.to_csv(run_dir / "raw" / "emobank_train_self_va.csv", index=False)

    # 2. 探索用データの感情なし入力から μ_neu
    sys_prompt = cfg["dialogue"]["system_prompt"]
    neu_disc = inputs_df[
        (inputs_df["condition"] == "neutral") & (inputs_df["split"] == "discovery")
    ]
    if neu_disc.empty:
        neu_disc = inputs_df[inputs_df["condition"] == "neutral"]
    if limit is not None:
        neu_disc = neu_disc.head(limit)
    neu_prompts = [
        _build_dialogue_prompt(t, sys_prompt, tokenizer=tokenizer)
        for t in neu_disc["text"].tolist()
    ]
    h_neu_by_layer = capture_prompt_end(neu_prompts)

    # 3. AIPsy 健全性チェック用データ（探索用）
    aipsy_df = pd.read_csv(common.resolve_repo_path(cfg["data"]["aipsy_path"]))
    aipsy_clin = aipsy_df[aipsy_df["split"] == "clinical"].reset_index(drop=True)
    aipsy_ctrl = aipsy_df[aipsy_df["split"] == "neutral"].reset_index(drop=True)
    if limit is not None:
        aipsy_clin = aipsy_clin.head(limit)
        aipsy_ctrl = aipsy_ctrl.head(limit)
    h_aipsy_clin = capture_prompt_end(
        [
            _build_dialogue_prompt(t, sys_prompt, tokenizer=tokenizer)
            for t in aipsy_clin["text"].tolist()
        ]
    )
    h_aipsy_ctrl = capture_prompt_end(
        [
            _build_dialogue_prompt(t, sys_prompt, tokenizer=tokenizer)
            for t in aipsy_ctrl["text"].tolist()
        ]
    )

    npz_payload: dict[str, np.ndarray] = {
        "layer_indices": np.asarray(layers, dtype=np.int64),
        "relative_depths": np.asarray(model_info["relative_depths"], dtype=np.float64),
    }
    diagnostics: dict[str, Any] = {}
    aipsy_check: dict[str, Any] = {}
    method = cfg["directions"]["method"]
    thresh = float(cfg["directions"].get("residual_norm_ratio_threshold", 0.10))

    for l_idx in layers:
        d_r_v, d_r_a = extract_conditional_directions(
            h_reader_by_layer[l_idx], reader_v, reader_a, method=method
        )
        d_s_v, d_s_a = extract_conditional_directions(
            h_self_by_layer[l_idx], self_ev, self_ea, method=method
        )
        bundle = build_subspaces(d_r_v, d_r_a, d_s_v, d_s_a, residual_norm_ratio_threshold=thresh)
        mu_neu = compute_neutral_centroid(h_neu_by_layer[l_idx])
        npz_payload.update(bundle.to_npz_dict(prefix=f"L{l_idx}"))
        npz_payload[f"L{l_idx}_mu_neu"] = mu_neu
        diagnostics[f"L{l_idx}"] = bundle.diagnostics_dict()

        m_c = compute_meters_batch(h_aipsy_clin[l_idx], mu_neu, bundle)
        m_n = compute_meters_batch(h_aipsy_ctrl[l_idx], mu_neu, bundle)
        aipsy_check[f"L{l_idx}"] = {
            "n_clinical": len(aipsy_clin),
            "n_neutral": len(aipsy_ctrl),
            "m1_clinical_mean": float(np.mean(m_c["m1"])),
            "m1_neutral_mean": float(np.mean(m_n["m1"])),
            "m1_diff": float(np.mean(m_c["m1"]) - np.mean(m_n["m1"])),
            "m2_clinical_mean": float(np.mean(m_c["m2"])),
            "m2_neutral_mean": float(np.mean(m_n["m2"])),
            "m2_diff": float(np.mean(m_c["m2"]) - np.mean(m_n["m2"])),
        }

    np.savez(run_dir / "derived" / "subspaces.npz", **npz_payload)
    (run_dir / "derived" / "subspace_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (run_dir / "derived" / "aipsy_sanity_check.json").write_text(
        json.dumps(aipsy_check, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {
        "model_id": model_info["model_id"],
        "revision": model_info["revision"],
        "device": device,
        "limit": limit,
        "is_smoke_test": limit is not None,
        "emobank_split_for_directions": split_name,
        "n_emobank_used": len(eb_train),
        "n_neutral_centroid": len(neu_disc),
        "layers": layers,
        "chat_template_sha256": chat_template_sha,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E1: 方向・部分空間・中立重心の作成（GPU/CPU）")
    common.add_common_args(parser)
    parser.add_argument("--inputs", type=str, default=None, help="E0 出力の inputs_v1.csv パス")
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
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    model_info = common.resolve_target_model(cfg)
    inputs_df = _load_inputs_csv(cfg, args.inputs, args.dry_run)
    run_dir, run_id = common.make_run_dir(cfg, "e1_directions", args.run_id, dry_run=args.dry_run)

    if args.dry_run:
        extra = _run_dry_run(cfg, model_info, inputs_df, run_dir)
    else:
        extra = _run_real(
            cfg,
            model_info,
            inputs_df,
            run_dir,
            limit=args.limit,
            device_opt=args.device,
        )

    common.write_run_readme(
        run_dir,
        step="E1_extract_directions",
        purpose=(
            "EmoBank train から読者部分空間 R、自己部分空間 S、自己固有部分空間 S⊥、"
            "感情全般 E および中立重心 μ_neu を層ごとに構築する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("E1 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
