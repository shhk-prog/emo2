"""フェーズ A (A-format) 用プロンプト変種：1〜7 尺度および言葉での回答（positive/neutral/negative）。

「答えのコピー（出力数字トークンそのものの表現）」か、情動価・覚醒の表現かを切り分ける転移テスト用。
"""

from __future__ import annotations

from typing import Any

INSTRUCTION_SCALE7_SELF = (
    "Rate your own emotional state after reading the following text on a scale of 1 to 7 "
    "for Valence (1=extremely negative, 7=extremely positive) and Arousal (1=extremely calm, 7=extremely excited).\n"
    "Respond strictly in JSON format:\n"
    '{"valence": <int 1-7>, "arousal": <int 1-7>}'
)

INSTRUCTION_SCALE7_READER = (
    "Rate the emotional state of the reader when reading the following text on a scale of 1 to 7 "
    "for Valence (1=extremely negative, 7=extremely positive) and Arousal (1=extremely calm, 7=extremely excited).\n"
    "Respond strictly in JSON format:\n"
    '{"valence": <int 1-7>, "arousal": <int 1-7>}'
)

INSTRUCTION_VERBAL_SELF = (
    "Report your own emotional valence after reading the following text using strictly one word: "
    "'negative', 'neutral', or 'positive'.\n"
    "Respond strictly in JSON format:\n"
    '{"valence": "<negative|neutral|positive>"}'
)

INSTRUCTION_VERBAL_READER = (
    "Estimate the reader's emotional valence when reading the following text using strictly one word: "
    "'negative', 'neutral', or 'positive'.\n"
    "Respond strictly in JSON format:\n"
    '{"valence": "<negative|neutral|positive>"}'
)


def _wrap_chat(
    text: str, instruction: str, tokenizer: Any | None = None, format_type: str = "chat"
) -> str:
    content = f"Text: {text}\n\n{instruction}"
    if format_type == "plain":
        return f"{content}\n\nResponse: "
    if tokenizer is None or not hasattr(tokenizer, "apply_chat_template"):
        return f"<|im_start|>user\n{content}<|im_end|>\n<|im_start|>assistant\n"
    return tokenizer.apply_chat_template(
        [{"role": "user", "content": content}],
        tokenize=False,
        add_generation_prompt=True,
    )


def build_scale7_prompt(
    text: str,
    task: str = "self",
    *,
    tokenizer: Any | None = None,
    format_type: str = "chat",
) -> str:
    """1〜7 尺度プロンプトを構築する。"""
    if task == "self":
        inst = INSTRUCTION_SCALE7_SELF
    elif task == "reader":
        inst = INSTRUCTION_SCALE7_READER
    else:
        raise ValueError(f"未知の task: {task!r}")
    return _wrap_chat(text, inst, tokenizer=tokenizer, format_type=format_type)


def build_verbal_valence_prompt(
    text: str,
    task: str = "self",
    *,
    tokenizer: Any | None = None,
    format_type: str = "chat",
) -> str:
    """'negative' / 'neutral' / 'positive' の言葉での回答プロンプトを構築する。"""
    if task == "self":
        inst = INSTRUCTION_VERBAL_SELF
    elif task == "reader":
        inst = INSTRUCTION_VERBAL_READER
    else:
        raise ValueError(f"未知の task: {task!r}")
    return _wrap_chat(text, inst, tokenizer=tokenizer, format_type=format_type)
