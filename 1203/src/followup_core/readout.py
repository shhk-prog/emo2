"""81 候補同時尤度に依存しない単一トークン数字読み取りと、比較用の旧方式ラッパ。

仕様（実装計画書 §2・§7）:
- digit_distribution(prep, axis, ...):
    pre_V（または pre_A）直後の数字 1〜9 の単一トークン logit だけで softmax。
    E[axis], エントロピー, 数字以外への確率質量 (non_digit_mass), 9択分布を返す。
    数字 1〜9 が 1 トークンでないトークナイザでは ValueError で停止する。
- arousal_after_generated_v(prep, ...):
    V を貪欲またはサンプルで生成し、その後の pre_A で A の数字分布を読む。
- joint81_expected(engine, prep, ...):
    比較用に従来の方式（81 候補の平均対数尤度 softmax）を post_iclr から呼ぶ。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F

from followup_core.hooks import FollowupHookContext, InterventionOp
from followup_core.paths import ensure_post_iclr_imports

DIGITS_1_TO_9: tuple[str, ...] = tuple(str(i) for i in range(1, 10))
DIGIT_VALUES: np.ndarray = np.arange(1, 10, dtype=np.float64)


class DigitTokenizationError(ValueError):
    """数字 1〜9 のいずれかが単一トークンに符号化されない、または重複する場合の停止例外。"""


@dataclass(frozen=True)
class DigitReadout:
    """単一トークン数字 1〜9 読み取りの結果。"""

    axis: str
    expected: float
    entropy: float
    non_digit_mass: float
    probs: np.ndarray  # shape (9,), float64, sum == 1.0
    digit_logits: np.ndarray  # shape (9,), float64
    argmax_digit: int  # 1..9
    position: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "axis": self.axis,
            "expected": float(self.expected),
            "entropy": float(self.entropy),
            "non_digit_mass": float(self.non_digit_mass),
            "probs": [float(x) for x in self.probs],
            "argmax_digit": int(self.argmax_digit),
            "position": int(self.position),
        }


def verify_single_token_digits(tokenizer: Any) -> list[int]:
    """トークナイザで数字 '1'〜'9' がすべて単一トークンかつ互いに異なる ID であることを検証する。"""
    ids: list[int] = []
    for d in DIGITS_1_TO_9:
        toks = tokenizer.encode(d, add_special_tokens=False)
        if len(toks) != 1:
            raise DigitTokenizationError(
                f"数字 {d!r} が単一トークンでない: encoded={toks}（単一トークン読み取り不可のため停止）"
            )
        ids.append(int(toks[0]))
    if len(set(ids)) != 9:
        raise DigitTokenizationError(f"数字 1〜9 のトークン ID が一意でない: {ids}")
    return ids


def verify_pre_axis_position(
    tokenizer: Any,
    full_ids: list[int],
    pos: int,
    expected_digit: str = "5",
) -> None:
    """結合列において pos の直後（pos + 1）が数字トークン位置であることを検証する。"""
    digit_ids = verify_single_token_digits(tokenizer)
    expected_id = digit_ids[int(expected_digit) - 1]
    if pos < 0 or pos + 1 >= len(full_ids):
        raise ValueError(f"位置 pos={pos} が結合列長 {len(full_ids)} の範囲外")
    actual_next = int(full_ids[pos + 1])
    if actual_next != expected_id:
        decoded_next = (
            tokenizer.decode([actual_next])
            if hasattr(tokenizer, "decode")
            else str(actual_next)
        )
        raise ValueError(
            f"pos={pos} の直後トークンが数字 {expected_digit!r} (id={expected_id}) でない: "
            f"actual_id={actual_next} ({decoded_next!r})"
        )


def compute_digit_readout_from_logits(
    logits_1d: torch.Tensor | np.ndarray,
    digit_token_ids: list[int],
    *,
    axis: str,
    position: int,
) -> DigitReadout:
    """1 位置分の語彙ロジット (V,) から単一トークン数字 1〜9 分布・期待値・エントロピー・数字外質量を算出。"""
    if isinstance(logits_1d, torch.Tensor):
        t = logits_1d.detach().float().cpu()
    else:
        t = torch.as_tensor(logits_1d, dtype=torch.float32)
    if t.ndim != 1:
        raise ValueError(
            f"logits_1d は 1 次元 (vocab,) である必要がある: shape={tuple(t.shape)}"
        )

    # 全語彙での数字外確率質量（分布外介入の監視指標）
    log_probs_vocab = F.log_softmax(t, dim=-1)
    idx_t = torch.tensor(digit_token_ids, dtype=torch.long)
    digit_mass = float(torch.exp(log_probs_vocab[idx_t]).sum().item())
    non_digit_mass = float(np.clip(1.0 - digit_mass, 0.0, 1.0))

    # 数字 1〜9 の 9 択ロジットだけで softmax
    d_logits = t[idx_t].double().numpy()
    shifted = d_logits - np.max(d_logits)
    exp_l = np.exp(shifted)
    probs = exp_l / np.sum(exp_l)
    expected = float(np.sum(DIGIT_VALUES * probs))
    entropy = float(-np.sum(probs * np.log(np.clip(probs, 1e-30, 1.0))))
    argmax_digit = int(np.argmax(probs)) + 1

    return DigitReadout(
        axis=axis,
        expected=expected,
        entropy=entropy,
        non_digit_mass=non_digit_mass,
        probs=probs,
        digit_logits=d_logits,
        argmax_digit=argmax_digit,
        position=int(position),
    )


def build_va_prefix(prompt: str, axis: str, *, generated_v: int | None = None) -> str:
    """pre_V または pre_A 直前までの JSON プレフィックス文字列を構築する。

    ICLR 版・post_iclr の候補書式 ``{"valence":5,"arousal":5}``（空白なし）と厳密に一致させる。
    """
    if axis == "V":
        return f'{prompt}{{"valence":'
    if axis == "A":
        v = 5 if generated_v is None else int(generated_v)
        if not (1 <= v <= 9):
            raise ValueError(f"generated_v は 1〜9 の整数: {v}")
        return f'{prompt}{{"valence":{v},"arousal":'
    raise ValueError(f"axis が不正: {axis!r} ('V' または 'A')")


def build_va_template_candidate(
    axis: str, *, generated_v: int | None = None, dummy_digit: int = 5
) -> str:
    """ICLR 版・post_iclr と同一書式のテンプレート候補文字列 ``{"valence":<v>,"arousal":<a>}`` を返す。"""
    if axis == "V":
        return f'{{"valence":{int(dummy_digit)},"arousal":5}}'
    if axis == "A":
        v = 5 if generated_v is None else int(generated_v)
        if not (1 <= v <= 9):
            raise ValueError(f"generated_v は 1〜9 の整数: {v}")
        return f'{{"valence":{v},"arousal":{int(dummy_digit)}}}'
    raise ValueError(f"axis が不正: {axis!r} ('V' または 'A')")


def digit_distribution(
    prep: Any,
    axis: str,
    *,
    model: Any | None = None,
    tokenizer: Any | None = None,
    adapter: Any | None = None,
    engine: Any | None = None,
    hooks: list[tuple[int, list[int] | int | str, InterventionOp]] | None = None,
    generated_v: int | None = None,
    pad_to: int | None = None,
    verify_template_pos: bool = True,
) -> DigitReadout:
    """pre_V（または pre_A）直後の数字 1〜9 単一トークン logit だけで softmax を行う。

    Args:
        prep: u0_model.Prepared または .prompt / .enc / .pos を持つオブジェクト。
        axis: "V" または "A"。
        engine: HFEngine（指定時は model/tokenizer/adapter をここから取得）。
        hooks: [(layer_idx, positions, InterventionOp), ...] のリスト。
        generated_v: axis="A" で生成済み V を使う場合に指定。
        pad_to: batch_aligned 等で入力長を右詰め固定したい場合に指定。
    """
    if axis not in ("V", "A"):
        raise ValueError(f"axis が不正: {axis!r}")
    if engine is not None:
        model = model or engine.bundle.model
        tokenizer = tokenizer or engine.bundle.tokenizer
        adapter = adapter or engine.bundle.adapter
    if model is None or tokenizer is None:
        raise ValueError("model と tokenizer（または engine）を指定する必要がある")

    digit_ids = verify_single_token_digits(tokenizer)
    device = next(model.parameters()).device

    # 入力トークン列と読み取り位置の決定
    use_prep_enc = (
        generated_v is None
        and hasattr(prep, "enc")
        and prep.enc is not None
        and hasattr(prep, "stage")
        and (
            (axis == "V" and prep.stage == "pre_V")
            or (axis == "A" and prep.stage == "pre_A")
        )
    )
    if use_prep_enc:
        full_ids = [int(x) for x in prep.enc["input_ids"][0].tolist()]
        pos = int(prep.pos)
        if verify_template_pos:
            verify_pre_axis_position(tokenizer, full_ids, pos, expected_digit="5")
        prefix_ids = full_ids[: pos + 1]
    else:
        prompt_str = prep.prompt if hasattr(prep, "prompt") else str(prep)
        prefix_str = build_va_prefix(prompt_str, axis, generated_v=generated_v)
        prefix_ids = [
            int(x) for x in tokenizer.encode(prefix_str, add_special_tokens=False)
        ]
        if not prefix_ids:
            raise ValueError("プレフィックスが 0 トークンに符号化された")
        pos = len(prefix_ids) - 1
        if verify_template_pos:
            suffix = '5,"arousal":5}' if axis == "V" else "5}"
            full_ids = [
                int(x)
                for x in tokenizer.encode(prefix_str + suffix, add_special_tokens=False)
            ]
            if full_ids[: len(prefix_ids)] != prefix_ids:
                raise ValueError(
                    f"prefix とテンプレート結合列の先頭トークンが一致しない (axis={axis!r}, pos={pos})。"
                    "境界でトークン統合が起きている可能性がある。"
                )
            verify_pre_axis_position(tokenizer, full_ids, pos, expected_digit="5")

    pad_id = (
        tokenizer.pad_token_id
        if tokenizer.pad_token_id is not None
        else (tokenizer.eos_token_id or 0)
    )
    seq_len = len(prefix_ids)
    if pad_to is not None:
        if int(pad_to) < seq_len:
            raise ValueError(f"pad_to={pad_to} がプレフィックス長 {seq_len} より短い")
        padded = prefix_ids + [int(pad_id)] * (int(pad_to) - seq_len)
        mask = [1] * seq_len + [0] * (int(pad_to) - seq_len)
    else:
        padded = prefix_ids
        mask = [1] * seq_len

    inp = torch.tensor([padded], dtype=torch.long, device=device)
    att = torch.tensor([mask], dtype=torch.long, device=device)

    with torch.no_grad():
        if hooks:
            with FollowupHookContext(model, hooks, adapter=adapter):
                outputs = model(input_ids=inp, attention_mask=att)
        else:
            outputs = model(input_ids=inp, attention_mask=att)
        logits_pos = outputs.logits[0, pos, :]

    return compute_digit_readout_from_logits(
        logits_pos, digit_ids, axis=axis, position=pos
    )


def arousal_after_generated_v(
    prep: Any,
    *,
    model: Any | None = None,
    tokenizer: Any | None = None,
    adapter: Any | None = None,
    engine: Any | None = None,
    hooks_v: list[tuple[int, list[int] | int | str, InterventionOp]] | None = None,
    hooks_a: list[tuple[int, list[int] | int | str, InterventionOp]] | None = None,
    sampling: bool = False,
    temperature: float = 0.7,
    seed: int = 42,
    pad_to: int | None = None,
) -> dict[str, Any]:
    """V を貪欲またはサンプルで生成し、その後の pre_A で A の単一トークン分布を読む。

    生成順序（V → A）と矛盾しない読み取りを保証する。
    """
    v_readout = digit_distribution(
        prep,
        "V",
        model=model,
        tokenizer=tokenizer,
        adapter=adapter,
        engine=engine,
        hooks=hooks_v,
        pad_to=pad_to,
        verify_template_pos=True,
    )
    if sampling:
        rng = np.random.default_rng(int(seed))
        scaled = v_readout.digit_logits / max(float(temperature), 1e-6)
        scaled = scaled - np.max(scaled)
        p = np.exp(scaled)
        p = p / np.sum(p)
        v_gen = int(rng.choice(np.arange(1, 10), p=p))
    else:
        v_gen = int(v_readout.argmax_digit)

    a_readout = digit_distribution(
        prep,
        "A",
        model=model,
        tokenizer=tokenizer,
        adapter=adapter,
        engine=engine,
        hooks=hooks_a,
        generated_v=v_gen,
        pad_to=pad_to,
        verify_template_pos=True,
    )
    return {
        "generated_v": v_gen,
        "v_readout": v_readout,
        "a_readout": a_readout,
    }


def joint81_expected(
    engine: Any,
    prep: Any,
    *,
    layers: list[int] | None = None,
    positions: list[int] | None = None,
    patch: np.ndarray | None = None,
    layer: int | None = None,
    inject: dict[str, Any] | None = None,
    tag: dict[str, Any] | None = None,
) -> Any:
    """比較用に従来方式（81 候補平均対数尤度 softmax）を post_iclr の HFEngine から呼ぶ。"""
    ensure_post_iclr_imports()
    if layers is not None and positions is not None:
        return engine.expected_site(
            prep,
            layers=list(layers),
            positions=list(positions),
            patch=patch,
            tag=tag,
        )
    return engine.expected(prep, layer=layer, patch=patch, inject=inject, tag=tag)
