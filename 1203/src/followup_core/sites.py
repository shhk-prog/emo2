"""モデルごとの介入層・窓・スパン設定を post_iclr/g8/configs/ から解決するモジュール。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from followup_core.paths import POST_ICLR_ROOT

# G8 で測定系が成立した主モデル 6 種の canonical エイリアス -> G8 YAML パス（post_iclr 相対）
MODEL_TO_G8_CONFIG: dict[str, str] = {
    "qwen1.5b": "configs/rebuttal_g8_eval_stage1.yaml",
    "qwen_1.5b": "configs/rebuttal_g8_eval_stage1.yaml",
    "Qwen/Qwen2.5-1.5B-Instruct": "configs/rebuttal_g8_eval_stage1.yaml",
    "llama3b": "configs/rebuttal_g8_eval_stage2.yaml",
    "llama_3b": "configs/rebuttal_g8_eval_stage2.yaml",
    "meta-llama/Llama-3.2-3B-Instruct": "configs/rebuttal_g8_eval_stage2.yaml",
    "gemma1b": "g8/configs/g8_emobank_stage2_gemma1b.yaml",
    "gemma_1b": "g8/configs/g8_emobank_stage2_gemma1b.yaml",
    "google/gemma-3-1b-it": "g8/configs/g8_emobank_stage2_gemma1b.yaml",
    "qwen3b": "g8/configs/g8_emobank_stage2_qwen3b.yaml",
    "qwen_3b": "g8/configs/g8_emobank_stage2_qwen3b.yaml",
    "Qwen/Qwen2.5-3B-Instruct": "g8/configs/g8_emobank_stage2_qwen3b.yaml",
    "qwen7b": "g8/configs/g8_emobank_stage2_qwen7b.yaml",
    "qwen_7b": "g8/configs/g8_emobank_stage2_qwen7b.yaml",
    "Qwen/Qwen2.5-7B-Instruct": "g8/configs/g8_emobank_stage2_qwen7b.yaml",
    "llama8b": "g8/configs/g8_emobank_stage2_llama8b.yaml",
    "llama_8b": "g8/configs/g8_emobank_stage2_llama8b.yaml",
    "meta-llama/Llama-3.1-8B-Instruct": "g8/configs/g8_emobank_stage2_llama8b.yaml",
    "llama1b": "g8/configs/g8_emobank_stage2_llama1b.yaml",
    "olmo1b": "g8/configs/g8_emobank_stage2_olmo1b.yaml",
}


@dataclass(frozen=True)
class SiteSpec:
    model_key: str
    model_id: str
    model_set: str
    family: str
    variant: str
    n_layers: int
    single_layer: int
    window_layers: tuple[int, ...]
    position: str
    span_len: int
    rel_depth: float
    source_config: str


def _resolve_model_id_from_registry(model_set: str, family: str, variant: str) -> str:
    models_yaml = POST_ICLR_ROOT / "configs" / "models.yaml"
    data = yaml.safe_load(models_yaml.read_text(encoding="utf-8"))
    sets = data.get("model_sets", data)
    fam_block = sets[model_set][family]
    key = f"{variant}_model" if f"{variant}_model" in fam_block else variant
    entry = fam_block[key]
    return str(entry["model_id"] if isinstance(entry, dict) else entry)


def resolve_site(
    model: str,
    position: str = "pre_V",
    rel_depth: float | None = None,
    *,
    config_path: str | Path | None = None,
) -> SiteSpec:
    """モデル名（または G8 設定パス）から層・窓・スパン長・モデル ID を解決する。

    rel_depth が明示された場合は int(round(rel_depth * (n_layers - 1))) で単一層を上書きする。
    """
    if position not in ("prompt_end", "pre_V", "pre_A"):
        raise ValueError(f"position が不正: {position!r}")

    if config_path is not None:
        cfg_p = Path(config_path)
    else:
        if model not in MODEL_TO_G8_CONFIG:
            raise KeyError(
                f"未知のモデルキー: {model!r}（登録済み: {sorted(set(MODEL_TO_G8_CONFIG))}）"
            )
        cfg_p = POST_ICLR_ROOT / MODEL_TO_G8_CONFIG[model]

    cfg: dict[str, Any] = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    spec = cfg["spec"]
    m_spec = spec["model"]
    s_spec = spec["sites"]

    n_layers = int(s_spec["n_layers"])
    single_list = [int(x) for x in s_spec["layers"]["single"]]
    window_list = tuple(int(x) for x in s_spec["layers"]["window"])
    if rel_depth is not None:
        if not (0.0 <= float(rel_depth) <= 1.0):
            raise ValueError(f"rel_depth は [0, 1]: {rel_depth}")
        single_layer = round(float(rel_depth) * (n_layers - 1))
        lo = max(0, single_layer - 2)
        hi = min(n_layers - 1, single_layer + 2)
        window_list = tuple(range(lo, hi + 1))
        eff_depth = single_layer / max(n_layers - 1, 1)
    else:
        single_layer = single_list[0]
        eff_depth = single_layer / max(n_layers - 1, 1)

    model_set = str(m_spec.get("model_set", "primary_small"))
    family = str(m_spec["family"])
    variant = str(m_spec.get("variant", "instruct"))
    model_id = str(
        m_spec.get("model_id")
        or _resolve_model_id_from_registry(model_set, family, variant)
    )

    return SiteSpec(
        model_key=model,
        model_id=model_id,
        model_set=model_set,
        family=family,
        variant=variant,
        n_layers=n_layers,
        single_layer=single_layer,
        window_layers=window_list,
        position=position,
        span_len=int(s_spec.get("span_len", 8)),
        rel_depth=float(eff_depth),
        source_config=str(cfg_p),
    )
