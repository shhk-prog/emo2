"""自由生成による VA 評定サンプリング（温度 0.7、n=20、決定的 seed、JSON パース）。

仕様（実装計画書 §2・§4）:
- 乱数種は刺激 ID から SHA-256 により決定的に導出する。
- JSON パース失敗・範囲外（1〜9 整数以外）を削除せず、失敗率・理由コードとともに記録する。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import torch

from followup_core.hooks import FollowupHookContext, InterventionOp

_JSON_BLOCK_RE = re.compile(r"\{[^{}]*\}")


@dataclass(frozen=True)
class SampledRatingItem:
    sample_idx: int
    seed: int
    raw_text: str
    valence: int | None
    arousal: int | None
    parse_ok: bool
    failure_reason: str | None


@dataclass(frozen=True)
class FreeGenSummary:
    stimulus_id: str
    n_samples: int
    n_valid: int
    failure_rate: float
    mean_valence: float | None
    mean_arousal: float | None
    std_valence: float | None
    std_arousal: float | None
    samples: list[SampledRatingItem]

    def as_dict(self, *, include_raw: bool = True) -> dict[str, Any]:
        out: dict[str, Any] = {
            "stimulus_id": self.stimulus_id,
            "n_samples": self.n_samples,
            "n_valid": self.n_valid,
            "failure_rate": self.failure_rate,
            "mean_valence": self.mean_valence,
            "mean_arousal": self.mean_arousal,
            "std_valence": self.std_valence,
            "std_arousal": self.std_arousal,
        }
        if include_raw:
            out["samples"] = [
                {
                    "sample_idx": s.sample_idx,
                    "seed": s.seed,
                    "raw_text": s.raw_text,
                    "valence": s.valence,
                    "arousal": s.arousal,
                    "parse_ok": s.parse_ok,
                    "failure_reason": s.failure_reason,
                }
                for s in self.samples
            ]
        return out


def deterministic_seed_from_stimulus(
    stimulus_id: str, sample_idx: int = 0, base_seed: int = 42
) -> int:
    """刺激 ID・サンプル番号・基本 seed からプロセス非依存の 31-bit 決定論的整数 seed を生成。"""
    payload = f"{base_seed}:{stimulus_id}:{sample_idx}".encode()
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def parse_va_json_response(raw_text: str) -> tuple[int | None, int | None, str | None]:
    """自由生成文字列から JSON の valence / arousal（1〜9 整数）を厳格パースする。

    Returns:
        (valence, arousal, failure_reason) — 成功時は failure_reason=None。
    """
    text = raw_text.strip()
    if not text:
        return None, None, "empty_response"

    candidates = [text]
    candidates.extend(_JSON_BLOCK_RE.findall(text))
    parsed = None
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                parsed = obj
                break
        except json.JSONDecodeError:
            continue

    if parsed is None:
        return None, None, "json_parse_error"

    if "valence" not in parsed or "arousal" not in parsed:
        return None, None, "missing_keys"

    v_raw, a_raw = parsed["valence"], parsed["arousal"]
    if isinstance(v_raw, bool) or isinstance(a_raw, bool):
        return None, None, "bool_value"
    if not isinstance(v_raw, int) or not isinstance(a_raw, int):
        return None, None, "non_integer"
    if not (1 <= v_raw <= 9) or not (1 <= a_raw <= 9):
        return None, None, "out_of_range"
    return int(v_raw), int(a_raw), None


def sample_ratings(
    prep: Any,
    n: int = 20,
    temperature: float = 0.7,
    hooks: list[tuple[int, list[int] | int | str, InterventionOp]] | None = None,
    *,
    model: Any | None = None,
    tokenizer: Any | None = None,
    adapter: Any | None = None,
    engine: Any | None = None,
    stimulus_id: str | None = None,
    base_seed: int = 42,
    max_new_tokens: int = 32,
) -> FreeGenSummary:
    """自由生成（温度 temperature、n サンプル）を実行し、JSON パース結果と失敗率を返す。"""
    if engine is not None:
        model = model or engine.bundle.model
        tokenizer = tokenizer or engine.bundle.tokenizer
        adapter = adapter or engine.bundle.adapter
    if model is None or tokenizer is None:
        raise ValueError("model と tokenizer（または engine）を指定する必要がある")

    prompt_str = prep.prompt if hasattr(prep, "prompt") else str(prep)
    stim_id = stimulus_id or getattr(prep, "text", prompt_str)[:64]
    device = next(model.parameters()).device

    enc_ids = tokenizer.encode(prompt_str, add_special_tokens=False)
    inp = torch.tensor([enc_ids], dtype=torch.long, device=device)
    att = torch.ones_like(inp)
    pad_id = (
        tokenizer.pad_token_id
        if tokenizer.pad_token_id is not None
        else (tokenizer.eos_token_id or 0)
    )

    items: list[SampledRatingItem] = []
    val_list: list[int] = []
    aro_list: list[int] = []

    for idx in range(int(n)):
        s = deterministic_seed_from_stimulus(stim_id, idx, base_seed=base_seed)
        gen = torch.Generator(device=device if str(device) != "cpu" else "cpu")
        gen.manual_seed(s)
        torch.manual_seed(s)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(s)

        gen_kwargs: dict[str, Any] = {
            "input_ids": inp,
            "attention_mask": att,
            "max_new_tokens": int(max_new_tokens),
            "pad_token_id": int(pad_id),
            "do_sample": float(temperature) > 0.0,
        }
        if float(temperature) > 0.0:
            gen_kwargs["temperature"] = float(temperature)

        with torch.no_grad():
            if hooks:
                # model.generate() の KV キャッシュ生成ステップ（seq_len=1）でのみ範囲外位置スキップを明示許可
                with FollowupHookContext(
                    model, hooks, adapter=adapter, allow_out_of_range=True
                ):
                    out_ids = model.generate(**gen_kwargs)
            else:
                out_ids = model.generate(**gen_kwargs)

        new_tokens = out_ids[0, len(enc_ids) :].tolist()
        raw_text = tokenizer.decode(new_tokens, skip_special_tokens=True)
        v, a, err = parse_va_json_response(raw_text)
        ok = err is None
        if ok and v is not None and a is not None:
            val_list.append(v)
            aro_list.append(a)
        items.append(
            SampledRatingItem(
                sample_idx=idx,
                seed=s,
                raw_text=raw_text,
                valence=v,
                arousal=a,
                parse_ok=ok,
                failure_reason=err,
            )
        )

    n_valid = len(val_list)
    fail_rate = float(1.0 - n_valid / max(int(n), 1))
    return FreeGenSummary(
        stimulus_id=stim_id,
        n_samples=int(n),
        n_valid=n_valid,
        failure_rate=fail_rate,
        mean_valence=float(np.mean(val_list)) if n_valid else None,
        mean_arousal=float(np.mean(aro_list)) if n_valid else None,
        std_valence=float(np.std(val_list, ddof=1))
        if n_valid > 1
        else (0.0 if n_valid == 1 else None),
        std_arousal=float(np.std(aro_list, ddof=1))
        if n_valid > 1
        else (0.0 if n_valid == 1 else None),
        samples=items,
    )
