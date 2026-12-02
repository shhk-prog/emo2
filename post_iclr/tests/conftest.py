"""テスト共通の設定: scripts/rebuttal を import できるようにする(既存のテストと同じ流儀)。"""

import sys
from pathlib import Path

_RB = str(Path(__file__).resolve().parents[1] / "scripts" / "rebuttal")
if _RB not in sys.path:
    sys.path.insert(0, _RB)
