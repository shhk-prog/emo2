"""U0 共通基盤: pair_id 単位の Discovery / Confirmation 分割(契約 C3、BR3.1〜3.3)。

分割は pair_id 単位で、互いに素・和集合が全体と一致することを検証する。Confirmation の pair_id は、
部位選択・方向推定・閾値調整・変換学習に使ってはならない(``assert_discovery_only``)。
emotion 層化などの層化のキーは、引数 ``strata``(pair_id → ラベル)で受け取る汎用の形にする。
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import numpy as np
import u0_records as rec


class SplitError(ValueError):
    """分割の検証に失敗したとき。code に split_not_disjoint などを入れる。"""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


class ConfirmationLeakError(RuntimeError):
    """Confirmation の pair_id を、選択・推定・調整・学習の入力に渡そうとしたとき。"""


def sha256_ids(ids: Iterable[Any]) -> str:
    """ソートした pair_id の一覧の SHA-256(契約 C3 の *_pair_ids_sha256)。"""
    text = "\n".join(sorted(str(i) for i in ids))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_split(disc: Iterable[Any], conf: Iterable[Any], universe: Iterable[Any]) -> None:
    d, c, u = {str(x) for x in disc}, {str(x) for x in conf}, {str(x) for x in universe}
    if not d or not c:
        raise SplitError("split_empty", "Discovery と Confirmation はどちらも 1 件以上が必要")
    if d & c:
        raise SplitError("split_not_disjoint", f"共通の pair_id がある: {sorted(d & c)[:5]}")
    if d | c != u:
        raise SplitError("split_not_exhaustive", "和集合がデータの pair_id 全体と一致しない")


def split_pair_ids(
    pair_ids: Iterable[Any],
    seed: int,
    ratio: tuple[float, float] = (0.5, 0.5),
    strata: Mapping[Any, Any] | None = None,
) -> tuple[list[str], list[str]]:
    """pair_id を seed で並べ替えて Discovery と Confirmation に分ける(層化は任意)。

    同じ入力と seed で同じ分割になる(入力の順序に依存しない)。重複する pair_id は拒否する。
    """
    ids = [str(p) for p in pair_ids]
    if len(set(ids)) != len(ids):
        raise SplitError("duplicate_pair_id", "pair_id が重複している")
    r0, r1 = ratio
    if r0 <= 0 or r1 <= 0 or abs((r0 + r1) - 1.0) > 1e-9:
        raise SplitError("ratio_invalid", f"比率が不正: {ratio}")
    unique = sorted(ids)
    groups: dict[Any, list[str]] = {}
    if strata is None:
        groups["_all"] = unique
    else:
        smap = {str(k): v for k, v in strata.items()}
        missing = [p for p in unique if p not in smap]
        if missing:
            raise SplitError("strata_missing", f"層化のラベルがない pair_id: {missing[:5]}")
        for p in unique:
            groups.setdefault(smap[p], []).append(p)
    rng = np.random.default_rng(int(seed))
    disc: list[str] = []
    conf: list[str] = []
    for key in sorted(groups, key=str):
        members = groups[key]
        order = rng.permutation(len(members))
        n_disc = int(np.floor(len(members) * r0 + 0.5))
        for rank, idx in enumerate(order):
            (disc if rank < n_disc else conf).append(members[int(idx)])
    verify_split(disc, conf, unique)
    return sorted(disc), sorted(conf)


def build_split_record(
    *,
    seed: int,
    ratio: tuple[float, float],
    disc: list[str],
    conf: list[str],
    source_dataset: dict[str, str],
    prior_usage_review: dict[str, str],
) -> dict[str, Any]:
    """SplitRecord(split.json の本体。pair_id の一覧は ``split_document`` が加える)。"""
    verify_split(disc, conf, [*disc, *conf])
    record = {
        "split_schema_version": 1,
        "unit_of_split": "pair_id",
        "seed": int(seed),
        "ratio": [float(ratio[0]), float(ratio[1])],
        "discovery_pair_ids_sha256": sha256_ids(disc),
        "confirmation_pair_ids_sha256": sha256_ids(conf),
        "n_discovery": len(disc),
        "n_confirmation": len(conf),
        "disjoint_verified": True,
        "source_dataset": source_dataset,
        "prior_usage_review": prior_usage_review,
    }
    rec.validate_split_record(record)
    return record


def split_document(record: dict[str, Any], disc: list[str], conf: list[str]) -> dict[str, Any]:
    return {**record, "discovery_pair_ids": list(disc), "confirmation_pair_ids": list(conf)}


def write_split(run: Any, record: dict[str, Any], disc: list[str], conf: list[str]) -> str:
    """split.json を run の出力先に書く。戻り値は split.json の SHA-256。"""
    run.write_json("split.json", split_document(record, disc, conf))
    return run.outputs["split.json"]


def load_split(path: str | Path) -> dict[str, Any]:
    """split.json を読み、一覧とハッシュ、互いに素であることを再検証する。"""
    import json

    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    disc, conf = doc["discovery_pair_ids"], doc["confirmation_pair_ids"]
    verify_split(disc, conf, [*disc, *conf])
    if sha256_ids(disc) != doc["discovery_pair_ids_sha256"]:
        raise SplitError("hash_mismatch", "discovery_pair_ids のハッシュが一致しない")
    if sha256_ids(conf) != doc["confirmation_pair_ids_sha256"]:
        raise SplitError("hash_mismatch", "confirmation_pair_ids のハッシュが一致しない")
    rec.validate_split_record(doc)
    return doc


def assert_discovery_only(
    ids_used: Iterable[Any], confirmation_ids: Iterable[Any], what: str = "選択・推定・調整・学習"
) -> None:
    """``what`` の入力に Confirmation の pair_id が含まれていれば拒否する(BR3.3)。"""
    leaked = {str(i) for i in ids_used} & {str(c) for c in confirmation_ids}
    if leaked:
        raise ConfirmationLeakError(
            f"{what}の入力に Confirmation の pair_id が含まれている: {sorted(leaked)[:5]}"
        )
