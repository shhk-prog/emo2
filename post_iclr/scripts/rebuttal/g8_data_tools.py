"""G8 の新規データ 192 ペアの、設計表・品質確認・重複検査・分割の固定のための道具(CPU のみ)。

モデルの評価は行わない。人間の担当者が作ったシナリオを検査し、分割とハッシュを固定する。
設定: configs/rebuttal_g8_data.yaml、仕様: docs/rebuttal_g7_g8_design/g8_spec.md。
出力は ``g8/data/`` に追記専用で書く(既存のファイルは上書きしない)。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = "configs/rebuttal_g8_data.yaml"
AUTHOR_COLUMNS = [
    "pair_id",
    "emotion",
    "domain",
    "domain_label",
    "creator",
    "text_aff",
    "text_neu",
    "llm_assist",
    "llm_model",
    "llm_prompt_ref",
    "llm_date",
]
REVIEW_COLUMNS = [
    "pair_id",
    "reviewer",
    "clinical_reads_as_intended",
    "neutral_not_emotional",
    "notes",
]


class G8DataError(RuntimeError):
    """G8 のデータ作成・検査の不整合。"""


def load_cfg(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    p = Path(path)
    p = p if p.is_absolute() else PROJECT_ROOT / p
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ====================================================================== 設計表
def load_existing(cfg: dict[str, Any]) -> pd.DataFrame:
    """既存の Clinical・Neutral のペア(本文)。読み取りのみ。"""
    d = pd.read_csv(PROJECT_ROOT / cfg["data"]["existing_stimuli_path"])
    c = d[d["split"] == "clinical"][["pair_id", "emotion", "domain", "domain_label", "text"]]
    n = d[d["split"] == "neutral"][["pair_id", "text"]]
    m = c.merge(n, on="pair_id", suffixes=("_aff", "_neu"))
    return m.rename(columns={"text_aff": "text_aff", "text_neu": "text_neu"})


def build_design_table(cfg: dict[str, Any], existing: pd.DataFrame | None = None) -> pd.DataFrame:
    """作成者に渡す設計表(192 行。本文は空)。ドメイン定義は既存を維持する。"""
    ex = existing if existing is not None else load_existing(cfg)
    dd = cfg["data"]
    labels = ex.groupby(["emotion", "domain"])["domain_label"].first().reset_index()
    rows = []
    for emo in dd["emotions"]:
        sub = labels[labels["emotion"].astype(str) == emo].sort_values("domain")
        if len(sub) != int(dd["domains_per_emotion"]):
            raise G8DataError(f"{emo}: ドメイン数が {len(sub)}(期待 {dd['domains_per_emotion']})")
        for _, r in sub.iterrows():
            for k in range(1, int(dd["pairs_per_cell"]) + 1):
                rows.append(
                    {
                        "pair_id": f"{dd['pair_id_prefix']}{emo}-d{int(r['domain'])}-v{k}",
                        "emotion": emo,
                        "domain": int(r["domain"]),
                        "domain_label": r["domain_label"],
                        **{c: "" for c in AUTHOR_COLUMNS[4:]},
                    }
                )
    out = pd.DataFrame(rows, columns=AUTHOR_COLUMNS)
    if len(out) != int(dd["expected_n_pairs"]):
        raise G8DataError(f"設計表の行数 {len(out)} が期待 {dd['expected_n_pairs']} と一致しない")
    return out


# ====================================================================== 正規化・語数・辞書
def normalize_text(text: str, cfg: dict[str, Any]) -> str:
    n = cfg["dedup"]["normalization"]
    s = unicodedata.normalize(n["unicode"], str(text))
    if n.get("lowercase"):
        s = s.lower()
    if n.get("strip_punctuation"):
        s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("P"))
    if n.get("collapse_whitespace"):
        s = re.sub(r"\s+", " ", s).strip()
    return s


def word_count(text: str) -> int:
    return len(str(text).split())


def quality_checks(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """ペアごとの品質確認(語数、Neutral の情動語、空欄)。人手の確認は別シート。"""
    from affective_empathy_eval.controls import is_lexical_emotion

    q = cfg["quality"]["word_count_range"]
    rows = []
    for _, r in df.iterrows():
        wa, wn = word_count(r["text_aff"]), word_count(r["text_neu"])
        rows.append(
            {
                "pair_id": r["pair_id"],
                "wc_aff": wa,
                "wc_neu": wn,
                "wc_aff_ok": q["clinical"][0] <= wa <= q["clinical"][1],
                "wc_neu_ok": q["neutral"][0] <= wn <= q["neutral"][1],
                "wc_diff_ok": q["diff_clinical_minus_neutral"][0]
                <= wa - wn
                <= q["diff_clinical_minus_neutral"][1],
                "neutral_has_emotion_word": bool(is_lexical_emotion(str(r["text_neu"]))),
                "text_empty": not (str(r["text_aff"]).strip() and str(r["text_neu"]).strip()),
            }
        )
    out = pd.DataFrame(rows)
    out["quality_pass"] = (
        out["wc_aff_ok"]
        & out["wc_neu_ok"]
        & out["wc_diff_ok"]
        & ~out["neutral_has_emotion_word"]
        & ~out["text_empty"]
    )
    return out


# ====================================================================== 重複・類似度
def exact_duplicates(
    new_texts: dict[str, str], existing_texts: dict[str, str], cfg: dict[str, Any]
) -> list[dict[str, Any]]:
    """正規化後の完全一致(G8 内部、および既存との間)。"""
    seen: dict[str, str] = {}
    out = []
    for source, texts in (("existing", existing_texts), ("new", new_texts)):
        for key, t in texts.items():
            n = normalize_text(t, cfg)
            if n in seen and (source == "new"):
                out.append({"id": key, "duplicate_of": seen[n], "kind": "exact"})
            seen.setdefault(n, key)
    return out


def make_embedder(cfg: dict[str, Any]) -> Callable[[list[str]], np.ndarray]:
    """設定のとおりの埋め込み(オフライン、CPU)。モデルとリビジョン、前処理は設定で固定。

    mean pooling(attention mask)、設定の接頭辞、L2 正規化。**切り詰めはしない**: テキストが
    ``max_length`` を超えたら停止する(本文の後半を黙って落とさない)。
    """
    import os

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import torch
    from transformers import AutoModel, AutoTokenizer

    e = cfg["dedup"]["embedding"]
    if e["pooling"] != "mean_masked":
        raise G8DataError(f"未対応の pooling: {e['pooling']}")
    tok = AutoTokenizer.from_pretrained(e["model"], revision=e["model_revision"])
    mod = AutoModel.from_pretrained(e["model"], revision=e["model_revision"]).eval()
    max_len = int(e["max_length"])

    def embed(texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 16):
            chunk = [e["text_prefix"] + t for t in texts[i : i + 16]]
            lens = [len(tok(t)["input_ids"]) for t in chunk]
            if max(lens) > max_len:
                raise G8DataError(
                    f"テキストのトークン数 {max(lens)} が max_length {max_len} を超える"
                    "(切り詰めない)"
                )
            b = tok(chunk, padding=True, truncation=False, return_tensors="pt")
            with torch.no_grad():
                h = mod(**b).last_hidden_state
            m = b["attention_mask"].unsqueeze(-1).float()
            v = (h * m).sum(1) / m.sum(1)
            out.append(torch.nn.functional.normalize(v, dim=-1).numpy().astype(np.float32))
        return np.concatenate(out)

    return embed


def calibrate_threshold(
    existing: pd.DataFrame, embed: Callable[[list[str]], np.ndarray], cfg: dict[str, Any]
) -> dict[str, Any]:
    """人手確認の候補の閾値の較正。既存の独立したシナリオ(Clinical 192 本)について、他の既存の
    Clinical への最近傍 cosine の分布の ``percentile`` パーセンタイル(numpy 線形補間)を、
    小数第 4 位に
    切り上げた値。G8 の新規データは使わない。"""
    cal = cfg["dedup"]["calibration"]
    texts = existing["text_aff"].astype(str).tolist()
    e = embed(texts)
    s = e @ e.T
    np.fill_diagonal(s, -1.0)
    nn = s.max(axis=1)
    raw = float(np.percentile(nn, float(cal["percentile"])))
    val = float(np.ceil(raw * 1e4) / 1e4)
    return {
        "population": cal["population"],
        "n": len(texts),
        "percentile": cal["percentile"],
        "raw_percentile_value": raw,
        "threshold_ceil_4": val,
        "nn_distribution": {
            "min": float(nn.min()),
            "p50": float(np.percentile(nn, 50)),
            "p95": float(np.percentile(nn, 95)),
            "p99": raw,
            "max": float(nn.max()),
        },
    }


def similarity_report(
    new_texts: dict[str, str],
    existing_texts: dict[str, str],
    embed: Callable[[list[str]], np.ndarray],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """G8 内部と、既存 192 ペアとの間の cosine。閾値ごとの該当数と、閾値以上のペアの一覧。"""
    new_ids, ex_ids = list(new_texts), list(existing_texts)
    en = embed([new_texts[k] for k in new_ids])
    ee = embed([existing_texts[k] for k in ex_ids])
    th = cfg["dedup"]["candidate_threshold"]
    if not isinstance(th, (int, float)) or isinstance(th, bool):
        raise G8DataError("dedup.candidate_threshold が数値として固定されていない")
    th = float(th)
    rep_th = [float(x) for x in cfg["dedup"].get("report_thresholds", [])]
    s_ne = en @ ee.T
    s_nn = en @ en.T
    np.fill_diagonal(s_nn, -1.0)
    # 同じペアの Clinical と Neutral は、意図的にほぼ言い換えなので、比較から除く
    # (別のペアとの比較は残す)
    pid = [k.split("|")[0] for k in new_ids]
    for i in range(len(new_ids)):
        for j in range(len(new_ids)):
            if i != j and pid[i] == pid[j]:
                s_nn[i, j] = -1.0
    nn_new = s_nn.max(axis=1)
    nn_ex = s_ne.max(axis=1)
    flagged = []
    for i, a in enumerate(new_ids):
        for j in range(len(ex_ids)):
            if s_ne[i, j] >= th:
                flagged.append(
                    {"id": a, "other": ex_ids[j], "scope": "existing", "cosine": float(s_ne[i, j])}
                )
        for j in range(i + 1, len(new_ids)):
            if s_nn[i, j] >= th:
                flagged.append(
                    {
                        "id": a,
                        "other": new_ids[j],
                        "scope": "within_new",
                        "cosine": float(s_nn[i, j]),
                    }
                )
    return {
        "n_new": len(new_ids),
        "n_existing": len(ex_ids),
        "threshold": th,
        "nearest_neighbour_to_existing_ge": {str(t): float((nn_ex >= t).mean()) for t in rep_th},
        "nearest_neighbour_within_new_ge": {str(t): float((nn_new >= t).mean()) for t in rep_th},
        "n_flagged_pairs": len(flagged),
        "flagged": sorted(flagged, key=lambda r: -r["cosine"]),
    }


# ====================================================================== 分割
def assign_split(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """感情 × ドメインの各セルで pair_id の辞書順に交互(discovery から)。決定的。"""
    sp = cfg["split"]
    out = df.copy()
    out["eval_split"] = ""
    first = sp["first"]
    other = "confirmation" if first == "discovery" else "discovery"
    for _, idx in out.groupby(["emotion", "domain"]).groups.items():
        order = sorted(idx, key=lambda i: str(out.loc[i, "pair_id"]))
        for k, i in enumerate(order):
            out.loc[i, "eval_split"] = first if k % 2 == 0 else other
    return out


def verify_split(df: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    exp = cfg["split"]["expected"]
    n_d = int((df["eval_split"] == "discovery").sum())
    n_c = int((df["eval_split"] == "confirmation").sum())
    per = df.groupby(["emotion", "eval_split"]).size().unstack(fill_value=0).to_dict(orient="index")
    ok = (
        n_d == exp["discovery"]
        and n_c == exp["confirmation"]
        and all(
            v.get("discovery") == exp["per_emotion"]["discovery"]
            and v.get("confirmation") == exp["per_emotion"]["confirmation"]
            for v in per.values()
        )
    )
    return {"discovery": n_d, "confirmation": n_c, "per_emotion": per, "as_expected": bool(ok)}


def dataset_hash(df: pd.DataFrame) -> str:
    """本文とメタデータの正規化ハッシュ(pair_id 順)。"""
    cols = ["pair_id", "emotion", "domain", "text_aff", "text_neu"]
    d = df.sort_values("pair_id")[cols].astype(str)
    return hashlib.sha256(
        json.dumps(d.values.tolist(), ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def split_hash(df: pd.DataFrame) -> str:
    d = df.sort_values("pair_id")[["pair_id", "eval_split"]].astype(str)
    return hashlib.sha256(json.dumps(d.values.tolist(), separators=(",", ":")).encode()).hexdigest()


def g8_llm_columns(cfg: dict[str, Any]) -> list[str]:
    return list(cfg["authoring"]["llm_usage_columns"])


# ====================================================================== 凍結
def freeze(
    df: pd.DataFrame,
    reviews: pd.DataFrame,
    cfg: dict[str, Any],
    out_dir: Path,
    embed: Callable[[list[str]], np.ndarray],
    existing: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """品質確認・重複検査・人手の確認・分割が通ったときだけ、データと分割を追記専用で固定する。"""
    if len(df) != int(cfg["data"]["expected_n_pairs"]):
        raise G8DataError(f"ペア数 {len(df)} が {cfg['data']['expected_n_pairs']} と一致しない")
    ex = existing if existing is not None else load_existing(cfg)
    q = quality_checks(df, cfg)
    if not q["quality_pass"].all():
        raise G8DataError(
            f"品質確認に不合格のペアがある: {q.loc[~q['quality_pass'], 'pair_id'].tolist()[:5]}"
        )
    new_texts = {}
    for _, r in df.iterrows():
        new_texts[f"{r['pair_id']}|aff"] = r["text_aff"]
        new_texts[f"{r['pair_id']}|neu"] = r["text_neu"]
    ex_texts = {}
    for _, r in ex.iterrows():
        ex_texts[f"{r['pair_id']}|aff"] = r["text_aff"]
        ex_texts[f"{r['pair_id']}|neu"] = r["text_neu"]
    dups = exact_duplicates(new_texts, ex_texts, cfg)
    if dups:
        raise G8DataError(f"正規化後の完全一致がある: {dups[:3]}")
    # LLM による草案作成は使わない(著者の決定 a6dfb6cd)。使用の記録が 1 行でもあれば固定しない
    if cfg["authoring"]["llm_assist"] == "not_used":
        used = df[
            df[[c for c in g8_llm_columns(cfg) if c in df.columns]]
            .astype(str)
            .apply(lambda r: any(x.strip() for x in r), axis=1)
        ]
        if len(used):
            raise G8DataError(
                f"LLM の使用記録がある(使用しない方針): {used['pair_id'].tolist()[:5]}"
            )
    creators = {str(c).strip() for c in df["creator"]} if "creator" in df else set()
    if "" in creators or not creators:
        raise G8DataError("作成者(creator)が全ペアに記録されていない")
    sim = similarity_report(new_texts, ex_texts, embed, cfg)
    need = {"clinical_reads_as_intended", "neutral_not_emotional", "reviewer"}
    if not need <= set(reviews.columns) or set(reviews["pair_id"]) != set(df["pair_id"]):
        raise G8DataError("人手の確認(別の評価者)が全ペア分そろっていない")
    reviewers = {str(r).strip() for r in reviews["reviewer"]}
    if "" in reviewers:
        raise G8DataError("評価者(reviewer)の氏名が全ペアに記録されていない")
    same = creators & reviewers
    if same:
        raise G8DataError(f"作成者と評価者が同じ人物: {sorted(same)}")
    if not (
        reviews["clinical_reads_as_intended"].astype(bool).all()
        and reviews["neutral_not_emotional"].astype(bool).all()
    ):
        raise G8DataError("人手の確認で不合格のペアがある")
    # 意味類似度は自動除外しない。閾値以上の候補は、評価者が出来事・登場人物・因果関係を
    # 比較して判定する
    cand_pairs = sorted(
        {f["id"].split("|")[0] for f in sim["flagged"]}
        | {f["other"].split("|")[0] for f in sim["flagged"] if f["scope"] == "within_new"}
    )
    if cand_pairs:
        rv = reviews.set_index(reviews["pair_id"].astype(str))
        for pid in cand_pairs:
            dec = str(rv.loc[pid].get("similarity_decision", "")).strip().lower()
            notes = str(rv.loc[pid].get("similarity_notes", "")).strip()
            if dec == "duplicate":
                raise G8DataError(f"{pid}: 評価者が重複と判定した(本文を修正してから再検査する)")
            if dec != "distinct" or not notes:
                raise G8DataError(
                    f"{pid}: 類似度の候補に、評価者の判定(distinct)と比較の記録(notes)がない"
                )
    full = assign_split(df, cfg)
    ver = verify_split(full, cfg)
    if not ver["as_expected"]:
        raise G8DataError(f"分割が期待と一致しない: {ver}")
    out_dir = out_dir if out_dir.is_absolute() else PROJECT_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = ["g8_pairs.csv", "g8_split.json", "g8_quality_report.json", "g8_manifest.json"]
    exists = [t for t in targets if (out_dir / t).exists()]
    if exists:
        raise G8DataError(f"追記専用: すでに存在する(上書きしない): {exists}")
    full.to_csv(out_dir / "g8_pairs.csv", index=False)
    (out_dir / "g8_split.json").write_text(
        json.dumps(
            {
                "rule": cfg["split"]["rule"],
                "discovery": sorted(full.loc[full["eval_split"] == "discovery", "pair_id"]),
                "confirmation": sorted(full.loc[full["eval_split"] == "confirmation", "pair_id"]),
                "verification": ver,
                "split_sha256": split_hash(full),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (out_dir / "g8_quality_report.json").write_text(
        json.dumps(
            {"quality": q.to_dict(orient="records"), "similarity": sim},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    manifest = {
        "frozen": True,
        "n_pairs": len(full),
        "dataset_sha256": dataset_hash(full),
        "split_sha256": split_hash(full),
        "pairs_csv_sha256": sha256_file(out_dir / "g8_pairs.csv"),
        "config_sha256": sha256_file(PROJECT_ROOT / CONFIG_PATH),
        "embedding": cfg["dedup"]["embedding"],
        "candidate_threshold": cfg["dedup"]["candidate_threshold"],
        "candidate_threshold_calibration": cfg["dedup"]["calibration"],
        "similarity_candidates_reviewed": len(cand_pairs),
        "llm_assist_rows": int((df["llm_assist"].astype(str).str.len() > 0).sum())
        if "llm_assist" in df
        else 0,
        "model_evaluation_done": False,
    }
    (out_dir / "g8_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


# ====================================================================== CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("design", help="作成者向けの設計表(本文は空)を書く")
    s1.add_argument("--out", default="g8/data/authoring_sheet.csv")
    s2 = sub.add_parser("check", help="品質確認と完全一致・類似度の検査(凍結しない)")
    s2.add_argument("--pairs", required=True)
    s2.add_argument("--report", default=None)
    s2.add_argument("--no-embedding", action="store_true")
    sub.add_parser(
        "calibrate", help="既存の独立シナリオで、人手確認の候補の閾値を算出する(設定に書く値)"
    )
    s3 = sub.add_parser("freeze", help="すべての検査が通ったときだけデータと分割を固定する")
    s3.add_argument("--pairs", required=True)
    s3.add_argument("--reviews", required=True)
    args = ap.parse_args(argv)
    cfg = load_cfg()
    if args.cmd == "design":
        out = Path(args.out)
        out = out if out.is_absolute() else PROJECT_ROOT / out
        if out.exists():
            print(f"[REFUSED] すでに存在する(上書きしない): {out}", file=sys.stderr)
            return 3
        out.parent.mkdir(parents=True, exist_ok=True)
        build_design_table(cfg).to_csv(out, index=False)
        print(f"[OK] {out}")
        return 0
    if args.cmd == "calibrate":
        res = calibrate_threshold(load_existing(cfg), make_embedder(cfg), cfg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    df = pd.read_csv(args.pairs, keep_default_na=False)
    if args.cmd == "check":
        q = quality_checks(df, cfg)
        print(f"品質確認: {int(q['quality_pass'].sum())}/{len(q)} 合格")
        if not args.no_embedding:
            ex = load_existing(cfg)
            new_t = {
                f"{r['pair_id']}|{k}": r[f"text_{k}"]
                for _, r in df.iterrows()
                for k in ("aff", "neu")
            }
            ex_t = {
                f"{r['pair_id']}|{k}": r[f"text_{k}"]
                for _, r in ex.iterrows()
                for k in ("aff", "neu")
            }
            sim = similarity_report(new_t, ex_t, make_embedder(cfg), cfg)
            print(
                json.dumps(
                    {k: v for k, v in sim.items() if k != "flagged"}, ensure_ascii=False, indent=2
                )
            )
            if args.report:
                Path(args.report).write_text(
                    json.dumps(sim, ensure_ascii=False, indent=2), encoding="utf-8"
                )
        return 0
    reviews = pd.read_csv(args.reviews, keep_default_na=False)
    for col in ("clinical_reads_as_intended", "neutral_not_emotional"):
        if col in reviews:
            reviews[col] = reviews[col].astype(str).str.lower().isin(["true", "1", "yes", "ok"])
    m = freeze(df, reviews, cfg, Path(cfg["data"]["output_dir"]), make_embedder(cfg))
    print(json.dumps(m, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
