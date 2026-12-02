"""デモ API の中身。engine があればその場で計算し、無ければ事前計算キャッシュを引く。

計算結果はメモリ上にだけ持ち、ファイルには保存しない（デモ専用・主解析外）。
キャッシュの生成は demo/scripts/build_examples_cache.py が同じ関数を呼んで行う。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from app.protocols import PROTOCOLS, check_condition

AXES = {"v": "valence", "a": "arousal"}
CONTROLS = ("affect", "random", "orthogonal")
ALIGNMENTS = ("base", "instruct")
# 互換: V2 / V3（81 VA）で論文が評価した 3 条件
MEASURE_CONDITIONS = PROTOCOLS["va81"]["conditions"]


class RequestError(ValueError):
    """クライアント側の入力誤り（HTTP 400 で返す）。"""


def cache_key(kind: str, **params: Any) -> str:
    return json.dumps({"kind": kind, **params}, sort_keys=True, ensure_ascii=False)


def load_steering(npz_path: Path) -> dict[str, Any] | None:
    """build_steering_cache.py が作った方向ベクトル（d / ランダム / 直交、中心、σ_h）を読む。"""
    if npz_path is None or not Path(npz_path).exists():
        return None
    z = np.load(npz_path)
    return {
        "directions": {
            "v": {"affect": z["d_v"], "random": z["rand_v"], "orthogonal": z["perp_v"]},
            "a": {"affect": z["d_a"], "random": z["rand_a"], "orthogonal": z["perp_a"]},
        },
        "center": z["center"],
        "hidden_std": {"v": float(z["h_std"][0]), "a": float(z["h_std"][1])},
    }


class DemoService:
    def __init__(
        self,
        cfg: dict[str, Any],
        engine: Any | None,
        steering: dict[str, tuple[Path, dict[str, Any] | None]] | None = None,
        cache: dict[str, Any] | None = None,
    ) -> None:
        """steering は {family: (npz のパス, メタ JSON)}。"""
        self.cfg = cfg
        self.engine = engine
        self.cache = cache or {}
        self.families: list[str] = list(cfg.get("families", [cfg.get("family", "qwen")]))
        self.default_family: str = cfg.get("family", self.families[0])
        self.steering: dict[str, dict[str, Any]] = {}
        for fam, (npz, meta) in (steering or {}).items():
            loaded = load_steering(npz)
            if loaded is not None and meta is not None:
                self.steering[fam] = {**loaded, "meta": meta}
        self._measure_cached = lru_cache(maxsize=1024)(self._measure_uncached)
        self._steer_cached = lru_cache(maxsize=8192)(self._steer_uncached)
        self._projection_cached = lru_cache(maxsize=1024)(self._projection_uncached)

    # ------------------------------------------------------------ validation
    def _text(self, text: Any) -> str:
        if not isinstance(text, str) or not text.strip():
            raise RequestError("文を入力してください。")
        text = text.strip()
        limit = int(self.cfg.get("max_text_chars", 1500))
        if len(text) > limit:
            raise RequestError(f"文が長すぎます（{len(text)} 文字 > {limit} 文字）。")
        return text

    def _family(self, family: Any) -> str:
        family = family or self.default_family
        if family not in self.families:
            raise RequestError(f"未対応のファミリーです: {family}")
        return family

    def _axis(self, axis: Any) -> str:
        if axis not in AXES:
            raise RequestError("axis は 'v' か 'a' です。")
        return axis

    def _alpha(self, alpha: Any) -> float:
        try:
            a = float(alpha)
        except (TypeError, ValueError) as e:
            raise RequestError("alpha は数値です。") from e
        lim = float(self.cfg["steering"]["demo_alpha_max"])
        if not -lim <= a <= lim:
            raise RequestError(f"alpha は ±{lim} の範囲です。")
        return round(a, 3)

    def is_protocol_alpha(self, alpha: float) -> bool:
        grid = self.cfg["steering"]["protocol_alpha_grid"]
        return min(grid) <= alpha <= max(grid)

    @property
    def live(self) -> bool:
        return self.engine is not None

    def _from_cache(self, key: str) -> Any:
        if key in self.cache:
            return self.cache[key]
        raise RequestError(
            "モデル未ロードのキャッシュモードです。この入力は事前計算されていないため、"
            "入力例から選んでください"
            "（GPU 付きで server.py --device cuda:0 を起動すると任意の文を計算できます）。"
        )

    # ------------------------------------------------------------ measure
    def _measure_uncached(
        self, text: str, alignment: str, fmt: str, family: str, protocol: str
    ) -> dict[str, Any]:
        tasks = PROTOCOLS[protocol]["tasks"]
        out: dict[str, Any] = {
            "text": text,
            "family": family,
            "alignment": alignment,
            "format": fmt,
            "protocol": protocol,
            "tasks": list(tasks),
        }
        for task in tasks:  # 課題ごとに独立した forward pass（会話履歴を共有しない）
            out[task] = self.engine.measure(text, task, alignment, fmt, family, protocol)
        return out

    def measure(
        self,
        text: Any,
        alignment: str = "instruct",
        fmt: str = "chat",
        family: Any = None,
        protocol: str = "va81",
    ) -> dict[str, Any]:
        text, family = self._text(text), self._family(family)
        try:
            check_condition(protocol, alignment, fmt)
        except ValueError as e:
            raise RequestError(str(e)) from e
        key = cache_key(
            "measure", text=text, alignment=alignment, format=fmt, family=family, protocol=protocol
        )
        if not self.live:
            return self._from_cache(key)
        return self._measure_cached(text, alignment, fmt, family, protocol)

    # ------------------------------------------------------------ gallery
    def gallery(self, limit: int = 80) -> list[dict[str, Any]]:
        """事前計算キャッシュから、最頻答えが (5,5) 以外になった計測を集める。"""
        items = []
        for key, entry in self.cache.items():
            k = json.loads(key)
            if k.get("kind") != "measure" or k.get("protocol") == "topic":
                continue
            for task in entry.get("tasks", []):
                r = entry[task]
                top = r["top"]
                if (top["valence"], top["arousal"]) == (5, 5):
                    continue
                items.append(
                    {
                        "text": entry["text"],
                        "family": entry["family"],
                        "alignment": entry["alignment"],
                        "format": entry["format"],
                        "protocol": entry["protocol"],
                        "task": task,
                        "top": top,
                        "ev": r["ev"],
                        "ea": r["ea"],
                        "sum_ev": r.get("sum_view", {}).get("ev"),
                        "sum_ea": r.get("sum_view", {}).get("ea"),
                        "dist": abs(top["valence"] - 5) + abs(top["arousal"] - 5),
                    }
                )
        items.sort(key=lambda x: (-x["dist"], -x["top"]["p"]))
        # 1 つのモデルに偏らないよう、(family, alignment, protocol) ごとに順番に 1 件ずつ取る。
        # 同じ文・同じモデル・同じ系統は 1 件まで
        groups: dict[tuple, list] = {}
        seen = set()
        for it in items:
            sig = (it["text"], it["family"], it["alignment"], it["protocol"])
            if sig in seen:
                continue
            seen.add(sig)
            groups.setdefault((it["family"], it["alignment"], it["protocol"]), []).append(it)
        out: list[dict[str, Any]] = []
        while len(out) < limit and any(groups.values()):
            for key in sorted(groups):
                if groups[key] and len(out) < limit:
                    out.append(groups[key].pop(0))
        return out

    # ------------------------------------------------------------ steering
    def _require_steering(self, family: str) -> dict[str, Any]:
        if family not in self.steering:
            raise RequestError(
                f"{family} のステアリング用キャッシュがありません。"
                f"demo/scripts/build_steering_cache.py --family {family} を先に実行してください。"
            )
        return self.steering[family]

    def steering_meta(self, family: str | None = None) -> dict[str, Any] | None:
        family = family or self.default_family
        st = self.steering.get(family)
        return None if st is None else st["meta"]

    def _steer_uncached(
        self, text: str, axis: str, control: str, alpha: float, family: str
    ) -> dict[str, Any]:
        st = self.steering[family]
        layer = st["meta"]["layer"]
        d = st["directions"][axis][control]
        out = self.engine.steer(text, d, alpha, st["hidden_std"][axis], layer, family)
        return {"ev": out["ev"], "ea": out["ea"], "probs": out["probs"], "top": out["top"]}

    def _projection_uncached(self, text: str, axis: str, family: str) -> float:
        st = self.steering[family]
        h = self.engine.hidden_state(text, st["meta"]["layer"], "self", family)
        d = st["directions"][axis]["affect"]
        return float((h - st["center"]) @ d / st["hidden_std"][axis])

    def steer(self, text: Any, axis: Any, alpha: Any, family: Any = None) -> dict[str, Any]:
        family = self._family(family)
        st = self._require_steering(family)
        text, axis, alpha = self._text(text), self._axis(axis), self._alpha(alpha)
        key = cache_key("steer", text=text, axis=axis, alpha=alpha, family=family)
        if not self.live:
            return self._from_cache(key)
        clean = self._steer_cached(text, axis, "affect", 0.0, family)
        return {
            "text": text,
            "family": family,
            "axis": axis,
            "alpha": alpha,
            "protocol": self.is_protocol_alpha(alpha),
            "layer": st["meta"]["layer"],
            "relative_depth": st["meta"]["relative_depth"],
            "hidden_std": st["hidden_std"][axis],
            "projection_z": self._projection_cached(text, axis, family),
            "clean": clean,
            "steered": {c: self._steer_cached(text, axis, c, alpha, family) for c in CONTROLS},
        }

    def sweep(
        self, text: Any, axis: Any, grid: str = "protocol", family: Any = None
    ) -> dict[str, Any]:
        """α を振ったときの E[軸] の変位（patched − clean）を 3 種の方向で返す。"""
        family = self._family(family)
        self._require_steering(family)
        text, axis = self._text(text), self._axis(axis)
        if grid not in ("protocol", "demo"):
            raise RequestError("grid は 'protocol' か 'demo' です。")
        key = cache_key("sweep", text=text, axis=axis, grid=grid, family=family)
        if not self.live:
            return self._from_cache(key)
        alphas = [
            float(a)
            for a in self.cfg["steering"][
                "protocol_alpha_grid" if grid == "protocol" else "demo_sweep_grid"
            ]
        ]
        field = "ev" if axis == "v" else "ea"
        clean = self._steer_cached(text, axis, "affect", 0.0, family)[field]
        shifts = {
            c: [self._steer_cached(text, axis, c, a, family)[field] - clean for a in alphas]
            for c in CONTROLS
        }
        return {
            "text": text,
            "family": family,
            "axis": axis,
            "grid": grid,
            "alphas": alphas,
            "clean": clean,
            "shift": shifts,
        }
