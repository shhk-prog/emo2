"""2 つの G2 dry-run(基準と、別ジョブでの再現性の run)を比較する。読み取りのみ。

使い方: python compare_dry_runs.py <基準の run ディレクトリ> <比較する run ディレクトリ>
例:     python compare_dry_runs.py results/rebuttal/g2_positive_control/g2_qwen_dry_004 \
                                    results/rebuttal/g2_positive_control/g2_qwen_dry_006
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def load(d):
    d = Path(d)
    return {
        "dir": d,
        "manifest": json.loads((d / "manifest.json").read_text()),
        "s2": json.loads((d / "s2_check.json").read_text()),
        "records": pd.read_csv(d / "records.csv"),
        "raw": np.load(d / "raw_va.npz")["mean_log_likelihood"],
        "info": json.loads((d / "engine_info.json").read_text()),
    }


def pivot(df, col):
    return df.pivot(index="pair_id", columns="condition", values=col)


def main(a_dir, b_dir):
    a, b = load(a_dir), load(b_dir)
    ok = True

    def report(name, passed, detail=""):
        nonlocal ok
        ok &= bool(passed)
        print(f"[{'PASS' if passed else 'FAIL'}] {name} {detail}")

    for tag, r in (("基準", a), ("比較", b)):
        m = r["manifest"]
        report(
            f"{tag}: 実行状態",
            m["status"] == "completed" and m["execution_status"] == "success",
            f"({m['run_id']}, {m['run_kind']})",
        )
        report(f"{tag}: 科学的判定なし", m["scientific_verdict"] is None)
        pin = m.get("environment_pin") or {}
        report(
            f"{tag}: environment_pin の観測値が固定と一致",
            pin.get("pin") == {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}
            and pin.get("observed", {}).get("host") == "iag-03"
            and pin.get("observed", {}).get("gpu_name") == "NVIDIA H100 NVL",
            str(pin.get("observed")),
        )
        prot = m["protection"]
        report(f"{tag}: 保護対象の変化なし", prot.get("unchanged") is True)
        report(
            f"{tag}: S2−clean と clean 再計算が 0",
            r["s2"]["s2_max_abs_diff"] == {"V": 0.0, "A": 0.0}
            and r["s2"]["recompute_max_abs_diff"] == {"V": 0.0, "A": 0.0},
        )
        v = pivot(r["records"], "ev")
        w = pivot(r["records"], "ea")
        report(
            f"{tag}: records.csv でも S2 == clean(ビット一致)",
            (v.s2_identity == v.clean_neu).all() and (w.s2_identity == w.clean_neu).all(),
        )

    ma, mb = a["manifest"], b["manifest"]
    ca = {c["path"]: c["sha256"] for c in ma["code_state"]["code_files"]}
    cb = {c["path"]: c["sha256"] for c in mb["code_state"]["code_files"]}
    diff = sorted(k for k in set(ca) | set(cb) if ca.get(k) != cb.get(k))
    # 数値の計算に関わるファイルは厳密に同一であること。それ以外(ゲート、記録など)の差は、
    # 基準の run 以降の変更(例: environment_pin の追加)を示すだけなので、情報として表示する。
    numeric = (
        "src/affective_empathy_eval/",
        "scripts/rebuttal/u0_model.py",
        "scripts/rebuttal/u0_synthetic.py",
    )
    diff_num = [k for k in diff if k.startswith(numeric)]
    report("数値の計算に関わるコードの SHA-256 が基準と同一", not diff_num, str(diff_num or ""))
    other = [k for k in diff if k not in diff_num]
    if other:
        print(f"  (参考: 基準の run 以降に変更されたファイル = {other})")
    report("spec_ref が基準と同一", ma["spec_ref"]["sha256"] == mb["spec_ref"]["sha256"])
    report(
        "モデル・numerics が基準と同一",
        {k: a["info"][k] for k in ("model_id", "revision", "dtype", "attn_implementation")}
        == {k: b["info"][k] for k in ("model_id", "revision", "dtype", "attn_implementation")}
        and a["s2"]["numerics"] == b["s2"]["numerics"],
    )
    report(
        "GPU・ドライバ・torch が基準と同一",
        ma["environment"]["gpus"][0]["name"] == mb["environment"]["gpus"][0]["name"]
        and ma["environment"]["driver"] == mb["environment"]["driver"]
        and ma["environment"]["torch"] == mb["environment"]["torch"],
    )
    report(
        "別のジョブである(SLURM のジョブ ID が異なる)",
        ma["environment"]["slurm"]["job_id"] != mb["environment"]["slurm"]["job_id"],
        f"({ma['environment']['slurm']['job_id']} vs {mb['environment']['slurm']['job_id']})",
    )

    # ジョブ間の clean の再現性
    ra = a["records"].set_index(["condition", "pair_id"])[["ev", "ea"]]
    rb = b["records"].set_index(["condition", "pair_id"])[["ev", "ea"]].loc[ra.index]
    d = (ra - rb).abs()
    report(
        "ジョブ間: 全 record の E[V], E[A] がビット一致",
        (d.to_numpy() == 0).all(),
        f"(最大差 V={d.ev.max():.3e}, A={d.ea.max():.3e})",
    )
    report(
        "ジョブ間: raw の mean log-likelihood がビット一致",
        np.array_equal(a["raw"], b["raw"]),
        f"(最大差 {np.abs(a['raw'] - b['raw']).max():.3e})",
    )
    if not (d.to_numpy() == 0).all():
        by = d.groupby(level="condition").max()
        print("  条件別の最大差:\n", by.to_string())
        nz = (d.sum(axis=1) > 0).groupby(level="condition").sum()
        print("  非ゼロのペア数:", nz.to_dict())
    print("\n総合:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
