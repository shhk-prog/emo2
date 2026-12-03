"""1203/followup 共通のパス解決と post_iclr 再利用モジュールの import 補助。

iclr2027_submitted/ と post_iclr/ は読み取り専用の参照元として扱い、
post_iclr の既存実装（u0_model, u0_stats, u0_protection, u0_records, u0_runs,
affective_empathy_eval.prompts 等）はコピーせず sys.path 経由で再利用する。
"""

from __future__ import annotations

from pathlib import Path
import sys

FOLLOWUP_ROOT: Path = Path(__file__).resolve().parents[2]  # .../emo2/1203
EMO2_ROOT: Path = FOLLOWUP_ROOT.parent  # .../emo2
POST_ICLR_ROOT: Path = EMO2_ROOT / "post_iclr"
ICLR_SUBMITTED_ROOT: Path = EMO2_ROOT / "iclr2027_submitted"

POST_ICLR_SRC: Path = POST_ICLR_ROOT / "src"
POST_ICLR_REBUTTAL_SCRIPTS: Path = POST_ICLR_ROOT / "scripts" / "rebuttal"
POST_ICLR_FUTURE_SCRIPTS: Path = POST_ICLR_ROOT / "scripts" / "future"

# 保護対象（ICLR 原本と post_iclr 結果）
DEFAULT_PROTECT_ROOTS: tuple[Path, ...] = (
    ICLR_SUBMITTED_ROOT / "behavioral" / "results",
    ICLR_SUBMITTED_ROOT / "v1" / "results",
    ICLR_SUBMITTED_ROOT / "v3" / "results",
    ICLR_SUBMITTED_ROOT / "results" / "derived",
    POST_ICLR_ROOT / "results" / "rebuttal",
    POST_ICLR_ROOT / "results" / "future",
    POST_ICLR_ROOT / "results" / "ablation",
)


def ensure_post_iclr_imports() -> None:
    """post_iclr の src/ および scripts/rebuttal/ を sys.path に追加する（冪等）。"""
    for p in (FOLLOWUP_ROOT / "src", POST_ICLR_SRC, POST_ICLR_REBUTTAL_SCRIPTS):
        s = str(p)
        if p.exists() and s not in sys.path:
            sys.path.insert(0, s)
