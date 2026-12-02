"""V3 RQ3 の 28 層プロファイルの照合（読み取り専用）。

一次データ（A・B・C の raw JSON）から results.discovery.c_joint_profile を読み、
docs/jp_paper_revision/gpu_verification_runs/rq3_rerun_analysis.md の §3.2 の表（c_joint ×10⁻³、
小数 2 桁）と照合する。どのファイルも書き換えない。出力は標準出力のみ。

使い方: python3 -I verify_rq3_28layer.py
"""
import json
import math
import re

REPO = "/mnt/nas/home/hiromi/src/emo2"
RAW = {
    "A": f"{REPO}/v3/results/raw/v3_rq3_path_mediation_qwen.json",
    "C": f"{REPO}/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_iag03_run2/raw/v3_rq3_path_mediation_qwen.json",
    "B": f"{REPO}/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115/raw/v3_rq3_path_mediation_qwen.json",
}
TABLE = f"{REPO}/docs/jp_paper_revision/gpu_verification_runs/rq3_rerun_analysis.md"


def load_profile(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    prof = data["results"]["discovery"]["c_joint_profile"]
    meta = {
        "completed_at": data.get("completed_at"),
        "model_id": data.get("model_id"),
        "dry_run": data.get("dry_run"),
        "n_layers": len(prof),
        "mediator_layer": data["results"]["discovery"].get("mediator_layer"),
    }
    return prof, meta


def parse_table():
    rows = {}
    pat = re.compile(r"^\|\s*(\d+)\s*\|\s*([-\d.]+)\s*\|\s*([-\d.]+)\s*\|\s*([-+\d.]+)\s*\|\s*([-\d.]+)\s*\|\s*([-+\d.]+)\s*\|")
    with open(TABLE, encoding="utf-8") as fh:
        for line in fh:
            m = pat.match(line.strip())
            if m:
                layer = int(m.group(1))
                rows[layer] = {
                    "A": float(m.group(2)),
                    "C": float(m.group(3)),
                    "C-A": float(m.group(4)),
                    "B": float(m.group(5)),
                    "B-A": float(m.group(6)),
                }
    return rows


def main():
    profs = {}
    for key, path in RAW.items():
        prof, meta = load_profile(path)
        profs[key] = prof
        print(f"{key}\t{path}\tcompleted_at={meta['completed_at']}\tmodel={meta['model_id']}\tdry_run={meta['dry_run']}\tlayers={meta['n_layers']}\tmediator_layer={meta['mediator_layer']}")
    table = parse_table()
    print(f"table_rows\t{len(table)}\tlayers={sorted(table)[:3]}..{sorted(table)[-1]}")

    # 1. 表の各値（2 桁）と一次データ（×1000）の照合
    mism = []
    for layer in range(28):
        for key in ("A", "C", "B"):
            raw_val = profs[key][layer] * 1000.0
            shown = round(raw_val, 2)
            tab = table[layer][key]
            if abs(shown - tab) > 1e-9:
                mism.append((layer, key, raw_val, tab))
    print(f"cell_checks\t{28 * 3}\tmismatch_at_2dp\t{len(mism)}")
    for layer, key, raw_val, tab in mism[:40]:
        print(f"  MISMATCH layer={layer} run={key} raw×1e3={raw_val:.6f} table={tab}")

    # 2. 差の列（C−A、B−A）の照合（表示桁の丸め誤差を許す）
    dmis = []
    for layer in range(28):
        ca = (profs["C"][layer] - profs["A"][layer]) * 1000.0
        ba = (profs["B"][layer] - profs["A"][layer]) * 1000.0
        if abs(round(ca, 2) - table[layer]["C-A"]) > 0.011:
            dmis.append(("C-A", layer, ca, table[layer]["C-A"]))
        if abs(round(ba, 2) - table[layer]["B-A"]) > 0.011:
            dmis.append(("B-A", layer, ba, table[layer]["B-A"]))
    print(f"diff_checks\t56\tmismatch\t{len(dmis)}")
    for name, layer, val, tab in dmis[:20]:
        print(f"  DIFF-MISMATCH {name} layer={layer} recomputed={val:.6f} table={tab}")

    # 3. 統計（28 層）の再計算: 相関、平均絶対差、最大絶対差（A と C、A と B、B と C）
    def pearson(x, y):
        mx = sum(x) / len(x)
        my = sum(y) / len(y)
        sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
        sxx = sum((a - mx) ** 2 for a in x)
        syy = sum((b - my) ** 2 for b in y)
        return sxy / math.sqrt(sxx * syy)

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    pairs = [("A", "C"), ("A", "B"), ("B", "C")]
    for p, q in pairs:
        x = profs[p]
        y = profs[q]
        diffs = [abs(a - b) for a, b in zip(x, y)]
        mx_i = max(range(28), key=lambda i: diffs[i])
        print(
            f"stat\t{p} vs {q}\tpearson={pearson(x, y):.4f}\tspearman={pearson(ranks(x), ranks(y)):.4f}"
            f"\tmean_abs_diff={sum(diffs) / 28:.3e}"
            f"\tmax_abs_diff={diffs[mx_i]:.6e} at layer {mx_i}"
        )

    # 4. 最大効果（max|c_joint|）と最大層
    for key in ("A", "C", "B"):
        prof = profs[key]
        mx_i = max(range(28), key=lambda i: abs(prof[i]))
        print(f"max_effect\t{key}\tvalue={prof[mx_i]:.9f}\tlayer={mx_i}")


if __name__ == "__main__":
    main()
