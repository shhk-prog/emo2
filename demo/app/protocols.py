"""論文で使ったプロンプトの系統（torch に依存しない表。engine と service で共有する）。

conditions は論文で実際に評価した (alignment, format) の組。
- va81:   V2 / V3（Reader / Self、81 VA）。Base は plain、Instruct は chat と matched-plain
- vad729: Behavioral / V1（Writer / Reader / Self、729 VAD）。
          Base は "Task:" 形式、Instruct は system+user の chat
- topic:  V3 の話題統制（4 択の話題分類）。Instruct chat のみ
"""

from __future__ import annotations

from typing import Any

PROTOCOLS: dict[str, dict[str, Any]] = {
    "va81": {
        "tasks": ("reader", "self"),
        "space": "VA_81",
        "conditions": (("base", "plain"), ("instruct", "chat"), ("instruct", "matched_plain")),
    },
    "vad729": {
        "tasks": ("writer", "reader", "self"),
        "space": "VAD_729",
        "conditions": (("base", "plain"), ("instruct", "chat")),
    },
    "topic": {
        "tasks": ("control_topic",),
        "space": "TOPIC_4",
        "conditions": (("instruct", "chat"),),
    },
}


def check_condition(protocol: str, alignment: str, fmt: str, task: str | None = None) -> None:
    """論文で評価していない組み合わせなら ValueError。"""
    if protocol not in PROTOCOLS:
        raise ValueError(f"未対応のプロンプト系統です: {protocol}")
    if task is not None and task not in PROTOCOLS[protocol]["tasks"]:
        raise ValueError(f"{protocol} に課題 {task} はありません。")
    if (alignment, fmt) not in PROTOCOLS[protocol]["conditions"]:
        raise ValueError(f"論文で評価していない組み合わせです: {protocol} / {alignment} / {fmt}")
