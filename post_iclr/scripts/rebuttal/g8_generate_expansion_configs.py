#!/usr/bin/env python3
"""G8 独立公開データセット（EmoBank-192 / GoEmotions-192）の多モデル Stage 2 拡張 YAML を生成する。

既存の `g8/configs/g8_*_stage{1,2}.yaml` は変更せず、新規ファイルのみを `g8/configs/` に生成する。
各モデルの層数・相対深度 0.7407（単層・±2 窓）・テンプレート SHA-256 をローカルキャッシュから
厳密に検証したうえで書き出す（CPU のみ、GPU 不使用）。
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml
from transformers import AutoConfig, AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
G8_CONFIGS_DIR = ROOT / "g8" / "configs"
MODELS_YAML = ROOT / "configs" / "models.yaml"

# 相対深度 20 / 27 (= 0.74074074...) — G6/G7/G8 Stage 1 (Qwen2.5-1.5B, L=28 -> single=20) と同一規則
TARGET_REL_DEPTH = 20.0 / 27.0

EXPANSION_MODELS: list[dict[str, str]] = [
    {
        "tag": "llama1b",
        "model_set": "primary_small",
        "family": "llama",
        "variant": "instruct",
        "tier": "core",
    },
    {
        "tag": "gemma1b",
        "model_set": "primary_small",
        "family": "gemma",
        "variant": "instruct",
        "tier": "core",
    },
    {
        "tag": "olmo1b",
        "model_set": "primary_small",
        "family": "olmo",
        "variant": "instruct",
        "tier": "core",
    },
    {
        "tag": "qwen3b",
        "model_set": "scale_3b",
        "family": "qwen",
        "variant": "instruct",
        "tier": "core",
    },
    {
        "tag": "qwen7b",
        "model_set": "scale_7b",
        "family": "qwen",
        "variant": "instruct",
        "tier": "optional_7b",
    },
    {
        "tag": "llama8b",
        "model_set": "scale_7b",
        "family": "llama",
        "variant": "instruct",
        "tier": "optional_7b",
    },
]

DATASETS: list[dict[str, str]] = [
    {"name": "emobank", "template": "g8_emobank_stage2.yaml"},
    {"name": "goemotions", "template": "g8_goemotions_stage2.yaml"},
]


def inspect_model_spec(models_cfg: dict[str, Any], entry: dict[str, str]) -> dict[str, Any]:
    """ローカルキャッシュからモデル層数とチャットテンプレート SHA-256 を取得する。"""
    mset = models_cfg["model_sets"][entry["model_set"]]
    fam = mset[entry["family"]]
    var = entry["variant"]
    model_id = fam[var]
    revision = fam[f"{var}_revision"]
    cfg = AutoConfig.from_pretrained(model_id, revision=revision, local_files_only=True)
    tok = AutoTokenizer.from_pretrained(model_id, revision=revision, local_files_only=True)
    n_layers = int(cfg.num_hidden_layers)
    single = round(TARGET_REL_DEPTH * (n_layers - 1))
    window = list(range(max(0, single - 2), min(n_layers - 1, single + 2) + 1))
    tpl = getattr(tok, "chat_template", None)
    if not isinstance(tpl, str) or not tpl:
        raise RuntimeError(f"chat_template が存在しない: {model_id}")
    tpl_sha = hashlib.sha256(tpl.encode("utf-8")).hexdigest()
    return {
        "model_id": model_id,
        "revision": revision,
        "n_layers": n_layers,
        "single": single,
        "window": window,
        "chat_template_sha256": tpl_sha,
    }


def generate_configs() -> list[dict[str, Any]]:
    models_cfg = yaml.safe_load(MODELS_YAML.read_text(encoding="utf-8"))
    summary: list[dict[str, Any]] = []
    for entry in EXPANSION_MODELS:
        info = inspect_model_spec(models_cfg, entry)
        for ds in DATASETS:
            tpl_path = G8_CONFIGS_DIR / ds["template"]
            cfg = copy.deepcopy(yaml.safe_load(tpl_path.read_text(encoding="utf-8")))
            cfg["spec"]["model"]["model_set"] = entry["model_set"]
            cfg["spec"]["model"]["family"] = entry["family"]
            cfg["spec"]["model"]["variant"] = entry["variant"]
            cfg["spec"]["model"]["prompt_format"] = "chat"
            cfg["spec"]["model"]["expected_chat_template_sha256"] = info["chat_template_sha256"]
            cfg["spec"]["sites"]["n_layers"] = info["n_layers"]
            cfg["spec"]["sites"]["layers"]["single"] = [info["single"]]
            cfg["spec"]["sites"]["layers"]["window"] = info["window"]
            out_name = f"g8_{ds['name']}_stage2_{entry['tag']}.yaml"
            out_path = G8_CONFIGS_DIR / out_name
            header = (
                f"# G8 多モデル拡張設定: {ds['name']} / Stage 2 ({entry['tag']})\n"
                f"# モデル: {info['model_id']} (set={entry['model_set']}, L={info['n_layers']}, "
                f"single={info['single']}, window={info['window']})\n"
                "# 結果を見て spec を変更しないこと。\n"
            )
            out_path.write_text(
                header + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
            summary.append(
                {
                    "file": str(out_path.relative_to(ROOT)),
                    "dataset": ds["name"],
                    "tag": entry["tag"],
                    "tier": entry["tier"],
                    **info,
                }
            )
    return summary


def main() -> int:
    rows = generate_configs()
    print(json.dumps({"generated": len(rows), "configs": rows}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
