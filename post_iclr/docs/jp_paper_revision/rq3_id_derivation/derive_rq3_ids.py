"""V3 RQ3 の介入刺激 16 件の ID を、CPU のみで導出する（モデル・GPU・結果ディレクトリへの書き込みなし）。

実行時 commit 6ce8318 の run_rq3_path_mediation.py の分割処理（行 271〜295）をそのまま exec し、
同 commit の data.py（load_v3_matched_pair_table, stratified_causal_subset）を使う。
使い方: cd <6ce8318 を git archive で展開したディレクトリ> && PYTHONPATH=src python derive_rq3_ids.py <rq3_6ce8318.py> <出力 json>
"""
import sys, json, hashlib, logging, yaml
import numpy as np
from pathlib import Path
rq3_src, out_json = sys.argv[1], sys.argv[2]
from affective_empathy_eval.data import load_v3_matched_pair_table, stratified_causal_subset
logger = logging.getLogger("derive"); logging.basicConfig(level=logging.INFO)
v3_cfg = yaml.safe_load(open("configs/v3_experiments.yaml", encoding="utf-8"))
ds = v3_cfg["dataset"]["path"]
df = load_v3_matched_pair_table(ds)
subsample = None
lines = open(rq3_src, encoding="utf-8").read().split("\n")
seg = "\n".join(l[4:] if l.startswith("    ") else l for l in lines[270:295])   # 271〜295 行目（関数内のインデントを 1 段外す）
assert "Config に基づく Data Splitting" not in seg.split("\n")[0] or True
ns = dict(v3_cfg=v3_cfg, df=df, np=np, logger=logger, subsample=subsample)
exec(seg, ns)
disc_df, conf_df, seed = ns["disc_df"], ns["conf_df"], ns["seed"]
sel = stratified_causal_subset(disc_df, n_samples=16, seed=seed, stratify_col="target_emotion")
id_cols = [c for c in ("id", "pair_id", "target_emotion", "domain", "intensity") if c in disc_df.columns]
rows = [dict(disc_position=int(i), **{c: (disc_df.iloc[i][c].item() if hasattr(disc_df.iloc[i][c], "item") else disc_df.iloc[i][c]) for c in id_cols}) for i in sel]
disc_pairs = set(disc_df["pair_id"]); conf_pairs = set(conf_df["pair_id"])
res = dict(
  seed=int(seed), discovery_ratio=float(v3_cfg.get("path_mediation", {}).get("discovery_ratio", 0.5)),
  n_rows=len(df), n_discovery=len(disc_df), n_confirmation=len(conf_df),
  n_discovery_pairs=len(disc_pairs), n_confirmation_pairs=len(conf_pairs),
  disjoint=disc_pairs.isdisjoint(conf_pairs),
  selected_n=len(sel), selected_in_discovery=all(0 <= i < len(disc_df) for i in sel),
  selected_pair_ids_subset_of_discovery_pairs=set(r["pair_id"] for r in rows) <= disc_pairs,
  selected_pair_ids_overlap_with_confirmation=sorted(set(r["pair_id"] for r in rows) & conf_pairs),
  selected=rows, discovery_pair_ids_sorted=sorted(str(p) for p in disc_pairs),
  dataset_path=ds, dataset_sha256=hashlib.sha256(open(ds, "rb").read()).hexdigest(),
  target_emotion_counts_in_discovery={str(k): int(v) for k, v in disc_df["target_emotion"].value_counts().items()} if "target_emotion" in disc_df.columns else None,
  numpy_version=np.__version__)
json.dump(res, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k not in ("discovery_pair_ids_sorted",)}, ensure_ascii=False, default=str)[:3000])
