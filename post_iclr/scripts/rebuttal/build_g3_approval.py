"""G3 Confirmation 本番向けの upstream 設定生成・検証補助。

完了済みのモデル別 G2 本番の ``g2_verdict.json`` と G3 Discovery 本番を検証し、
契約 C2・C7 に沿った ``upstream`` 設定を生成する。
既定では標準出力に表示するだけでファイルは書き換えない。
``--apply`` を付けた場合のみ、対象 G3 多モデル設定
(``configs/rebuttal_multimodel/g3_*.yaml``) の ``upstream`` 節を更新する
(基準設定 ``configs/rebuttal_g3.yaml`` の書き換えは拒否する)。

**注意**: ``configs/`` は U0 保護対象のため、GPU ジョブ非実行時に実行すること。
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_independent_gate as g3  # noqa: E402
import u0_gates as gates  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROTECTED_BASE_CONFIG = (PROJECT_ROOT / "configs/rebuttal_g3.yaml").resolve()


def build_approval_block(
    *,
    discovery_run: str | Path,
    g2_verdict_path: str | Path,
    g3_run_id: str,
    approval_ref: str,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """G2 verdict と G3 Discovery を検証し、upstream 更新用の辞書を返す。"""
    ddir = Path(discovery_run)
    ddir_abs = ddir if ddir.is_absolute() else PROJECT_ROOT / ddir
    g3.load_discovery(ddir_abs)

    vp = Path(g2_verdict_path)
    vp_abs = vp if vp.is_absolute() else PROJECT_ROOT / vp
    loaded = gates.validate_g2_verdict(vp_abs)
    verdict_doc = loaded["verdict"]
    verdict_sha = loaded["sha256"]

    rel_disc = (
        ddir_abs.resolve().relative_to(PROJECT_ROOT).as_posix()
        if PROJECT_ROOT in ddir_abs.resolve().parents
        else str(ddir)
    )
    rel_vp = (
        vp_abs.resolve().relative_to(PROJECT_ROOT).as_posix()
        if PROJECT_ROOT in vp_abs.resolve().parents
        else str(vp)
    )

    approval = {
        "ref": str(approval_ref),
        "g3_run_id": str(g3_run_id),
        "source_g2_run_id": str(verdict_doc["source_run_id"]),
        "g2_verdict_sha256": str(verdict_sha),
        "g2_verdict": str(verdict_doc["verdict"]),
        "constraints_acknowledged": True,
        "recorded_at": recorded_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": "exploratory_continuation",
        "acknowledged_constraints": [
            f"G2 ({verdict_doc['source_run_id']}) の判定は {verdict_doc['verdict']}。"
            "G2・G3 の結果を確認的な効果存在/不存在の証拠にしない。",
            "192 ペアは既存データの再利用であり、独立性は新しい部位選択の手続きに限る。",
            "Discovery(legacy_single)と Confirmation(batch_aligned)の数値規約の混在を記録する。",
        ],
    }
    # U0 の検証関数で事前に完全照合する
    gates.check_g2_additional_approval(
        approval,
        g3_run_id=str(g3_run_id),
        verdict_doc=verdict_doc,
        verdict_sha256=verdict_sha,
    )
    return {
        "discovery_run": rel_disc,
        "g2_verdict_path": rel_vp,
        "g2_additional_approval": approval,
    }


def apply_to_config(config_path: Path, block: dict[str, Any]) -> None:
    """多モデル用 G3 YAML の upstream 節にブロックを反映する(spec 節は変更しない)。"""
    resolved = config_path.resolve()
    if resolved == PROTECTED_BASE_CONFIG:
        raise ValueError("基準設定 configs/rebuttal_g3.yaml は上書き禁止")
    cfg = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    if cfg.get("experiment_id") != "g3":
        raise ValueError(f"G3 の設定ファイルではない: {config_path}")
    cfg.setdefault("upstream", {}).update(block)
    resolved.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")


def parse_args(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True, help="対象 G3 多モデル YAML のパス")
    ap.add_argument("--discovery-run", required=True, help="完了済み G3 Discovery run ディレクトリ")
    ap.add_argument("--g2-verdict", required=True, help="完了済み G2 本番の g2_verdict.json パス")
    ap.add_argument("--g3-run-id", required=True, help="これから実行する G3 Confirmation の run_id")
    ap.add_argument("--approval-ref", required=True, help="追加承認の参照 ID")
    ap.add_argument("--apply", action="store_true", help="対象 YAML の upstream 節へ書き込む")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    block = build_approval_block(
        discovery_run=args.discovery_run,
        g2_verdict_path=args.g2_verdict,
        g3_run_id=args.g3_run_id,
        approval_ref=args.approval_ref,
    )
    if args.apply:
        cfg_path = Path(args.config)
        cfg_path = cfg_path if cfg_path.is_absolute() else PROJECT_ROOT / cfg_path
        apply_to_config(cfg_path, block)
        print(f"[UPDATED] {cfg_path}")
    else:
        print(yaml.safe_dump({"upstream": block}, sort_keys=False, allow_unicode=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
