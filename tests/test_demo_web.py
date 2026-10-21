"""デモのフロント（demo/web）の静的な整合チェック。"""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "demo" / "web"


def test_data_goto_targets_exist():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    sections = set(re.findall(r'<section class="step" id="([^"]+)"', html))
    targets = set(re.findall(r'data-goto="([^"]+)"', html))
    assert targets, "data-goto が見つからない"
    assert targets <= sections, f"存在しない遷移先: {sorted(targets - sections)}"


def test_map_and_lines_reference_known_works():
    js = (WEB / "js" / "related.js").read_text(encoding="utf-8")
    works_block = js.split("export const LINES")[0]
    known = set(re.findall(r"^  (\w+): \{$", works_block, flags=re.M))
    used = set(re.findall(r'"(\w+\d{4}\w*)"', js.split("export const LINES")[1]))
    assert used, "参照される文献キーが見つからない"
    assert used <= known, f"WORKS にないキー: {sorted(used - known)}"
