#!/usr/bin/env python3
"""研究デモの Web サーバ（標準ライブラリの http.server のみ。追加依存なし）。

起動例:
    .venv/bin/python demo/app/server.py --device cuda:0     # その場で計算（GPU）
    # 画面からフル実験も起動する
    .venv/bin/python demo/app/server.py --device cuda:0 --enable-experiments
    .venv/bin/python demo/app/server.py --no-model          # キャッシュと論文結果だけで動かす
ブラウザで http://127.0.0.1:8765/ を開く。
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import traceback
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml

DEMO_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = DEMO_DIR.parent
sys.path.insert(0, str(DEMO_DIR))
sys.path.insert(0, str(REPO_ROOT / "src"))

from app import experiments as exps  # noqa: E402
from app.service import DemoService, RequestError  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("demo")


def check_virtualenv() -> None:
    """AGENTS.md 4.2: プロジェクトの .venv 以外で起動されたら警告する。"""
    expected = (REPO_ROOT / ".venv").resolve()
    if Path(sys.prefix).resolve() != expected:
        logger.warning("プロジェクトの .venv 外で起動しています: sys.prefix=%s", sys.prefix)


def load_json(path: Path) -> Any:
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class DemoHandler(SimpleHTTPRequestHandler):
    service: DemoService
    experiments: exps.ExperimentManager
    replay_path: Path
    status_extra: dict[str, Any]
    models: list[dict[str, Any]]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(DEMO_DIR / "web"), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        logger.info("%s %s", self.address_string(), format % args)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file_json(self, path: Path) -> None:
        if not path.exists():
            self._json(
                {"error": f"{path.name} がありません。README の手順で生成してください。"},
                HTTPStatus.NOT_FOUND,
            )
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _query(self) -> dict[str, str]:
        from urllib.parse import parse_qs, urlsplit

        return {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        q = self._query()
        try:
            if path == "/api/status":
                self._json(self.status())
            elif path == "/api/replay":
                self._file_json(self.replay_path)
            elif path == "/api/steering_meta":
                meta = self.service.steering_meta(q.get("family"))
                self._json(meta if meta is not None else {"error": "steering cache がありません。"})
            elif path == "/api/gallery":
                self._json({"items": self.service.gallery()})
            elif path == "/api/experiments":
                self._json(self.experiments.status())
            elif path == "/api/experiments/result":
                self._json(
                    exps.result(
                        self.experiments,
                        q.get("experiment", ""),
                        q.get("tag", ""),
                        self.service.cfg,
                        q.get("run_id"),
                    )
                )
            else:
                super().do_GET()
        except (RequestError, exps.ExperimentError) as e:
            self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        except Exception as e:  # 失敗は握りつぶさずログに残し、画面にも返す
            logger.error("API error: %s\n%s", e, traceback.format_exc())
            self._json({"error": f"サーバ内部エラー: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 100_000:
                raise RequestError("リクエストが大きすぎます。")
            req = json.loads(self.rfile.read(length) or b"{}")
            if path == "/api/measure":
                out = self.service.measure(
                    req.get("text"),
                    req.get("alignment", "instruct"),
                    req.get("format", "chat"),
                    req.get("family"),
                    req.get("protocol", "va81"),
                )
            elif path == "/api/steer":
                out = self.service.steer(
                    req.get("text"), req.get("axis", "v"), req.get("alpha", 0.0), req.get("family")
                )
            elif path == "/api/sweep":
                out = self.service.sweep(
                    req.get("text"),
                    req.get("axis", "v"),
                    req.get("grid", "protocol"),
                    req.get("family"),
                )
            elif path == "/api/experiments/run":
                job = self.experiments.submit(
                    str(req.get("experiment")), str(req.get("family")), str(req.get("alignment"))
                )
                out = job.status()
            elif path == "/api/experiments/cancel":
                self.experiments.cancel(str(req.get("job_id")))
                out = {"ok": True}
            else:
                self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
                return
            self._json(out)
        except (RequestError, exps.ExperimentError, json.JSONDecodeError) as e:
            self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        except Exception as e:  # 失敗は握りつぶさずログに残し、画面にも返す
            logger.error("API error: %s\n%s", e, traceback.format_exc())
            self._json({"error": f"サーバ内部エラー: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def status(self) -> dict[str, Any]:
        svc = self.service
        steering = {
            fam: {k: v for k, v in st["meta"].items() if k != "projections"}
            for fam, st in svc.steering.items()
        }
        return {
            "mode": "live" if svc.live else "cache",
            "engine": svc.engine.status() if svc.live else None,
            "cache_entries": len(svc.cache),
            "models": self.models,
            "default_family": svc.default_family,
            # 互換: 既定 family のステアリング情報
            "steering": steering.get(svc.default_family),
            "steering_by_family": steering,
            "experiments_enabled": self.experiments.enabled,
            "config": {
                "featured_sentences": svc.cfg["featured_sentences"],
                "featured_pairs": svc.cfg["featured_pairs"],
                "protocol_alpha_grid": svc.cfg["steering"]["protocol_alpha_grid"],
                "demo_alpha_max": svc.cfg["steering"]["demo_alpha_max"],
                "demo_sweep_grid": svc.cfg["steering"]["demo_sweep_grid"],
                "max_text_chars": svc.cfg["max_text_chars"],
            },
            **self.status_extra,
        }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", default=str(DEMO_DIR / "configs/demo.yaml"))
    parser.add_argument("--device", default="cpu", help="cpu / cuda:0 など（GPU は事前承認が必要）")
    parser.add_argument(
        "--no-model", action="store_true", help="モデルを読まずキャッシュだけで動かす"
    )
    parser.add_argument(
        "--preload", action="store_true", help="起動時に Base / Instruct を読み込む"
    )
    parser.add_argument(
        "--enable-experiments",
        action="store_true",
        help="画面からフル実験を起動できるようにする（出力は demo/cache/experiments/）",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    check_virtualenv()
    with open(args.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    out = cfg["outputs"]
    cache = load_json(REPO_ROOT / out["examples_cache"]) or {}
    families = list(cfg["families"])
    steering = {
        fam: (
            REPO_ROOT / out["steering_cache"].format(family=fam),
            load_json(REPO_ROOT / out["steering_meta"].format(family=fam)),
        )
        for fam in families
    }

    from affective_empathy_eval.models.registry import get_registry

    registry = get_registry(model_set=cfg["model_set"])
    models = []
    for fam in families:
        fcfg = registry.get_family(fam)
        for ali in ("base", "instruct"):
            spec = fcfg.get_model_spec(ali)
            models.append(
                {
                    "family": fam,
                    "alignment": ali,
                    "family_name": getattr(fcfg, "family_name", fam),
                    "model_id": spec.model_id,
                    "revision": spec.revision,
                }
            )

    engine = None
    if not args.no_model:
        from app.engine import DemoEngine

        engine = DemoEngine(cfg, device=args.device)
        if args.preload:
            for fam in families:
                for alignment in ("instruct", "base"):
                    lm = engine.load(fam, alignment)
                    logger.info(
                        "loaded %s@%s (%s) on %s", lm.model_id, lm.revision, lm.dtype, args.device
                    )

    if args.enable_experiments and (args.no_model or not args.device.startswith("cuda")):
        parser.error(
            "--enable-experiments には --device cuda:N が必要です"
            "（論文スクリプトを GPU で動かす）。"
        )

    DemoHandler.service = DemoService(cfg, engine, steering, cache=cache.get("entries", {}))
    DemoHandler.experiments = exps.ExperimentManager(
        registry,
        device=args.device,
        enabled=args.enable_experiments,
        max_parallel=int(cfg.get("experiments", {}).get("max_parallel_live", 1)),
        root=REPO_ROOT / cfg.get("experiments", {}).get("root", "demo/cache/experiments"),
    )
    DemoHandler.models = models
    DemoHandler.replay_path = REPO_ROOT / out["replay_json"]
    DemoHandler.status_extra = {"examples_cache_meta": cache.get("meta")}

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    mode = "cache" if engine is None else f"live ({args.device})"
    logger.info("demo server: http://%s:%d/  mode=%s", args.host, args.port, mode)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
