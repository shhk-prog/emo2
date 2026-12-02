# PDF 内のリンク注釈（/Subtype /Link）を数える（標準ライブラリのみ。圧縮ストリームを展開して走査する）。
# 使い方: python3 -I count_links.py <pdf> [<pdf> ...]
import re
import sys
import zlib


def count(path):
    data = open(path, "rb").read()
    total_links = 0
    total_uri = 0
    total_goto = 0
    for m in re.finditer(rb"stream\r?\n", data):
        start = m.end()
        end = data.find(b"endstream", start)
        if end < 0:
            continue
        raw = data[start:end]
        try:
            text = zlib.decompress(raw)
        except Exception:
            text = raw
        total_links += len(re.findall(rb"/Subtype\s*/Link", text))
        total_uri += len(re.findall(rb"/URI\s*\(", text))
        total_goto += len(re.findall(rb"/GoTo\b", text))
    # 圧縮されていない通常のオブジェクトも数える
    total_links += len(re.findall(rb"/Subtype\s*/Link", data))
    total_uri += len(re.findall(rb"/URI\s*\(", data))
    total_goto += len(re.findall(rb"/GoTo\b", data))
    return total_links, total_uri, total_goto


for p in sys.argv[1:]:
    links, uri, goto = count(p)
    print(f"{p}\n  Link annotations={links}  URI actions={uri}  GoTo actions={goto}")
