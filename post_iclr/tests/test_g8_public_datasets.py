"""G8 既存公開データセット 3 種(emobank, goemotions, aipsy_moderate)と評価設定 6 本のテスト。"""

from __future__ import annotations

import json
from pathlib import Path

import g8_independent_eval as g8eval
import pandas as pd
import pytest
import u0_config as cfgmod
import u0_fixtures as fx  # noqa: F401

from affective_empathy_eval.controls import is_lexical_emotion

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASETS = (
    ("emobank", "g8/data/emobank_192", 192, 96, 96),
    ("goemotions", "g8/data/goemotions_192", 192, 96, 96),
    ("aipsy_moderate", "g8/data/aipsy_moderate_48", 48, 24, 24),
)


@pytest.mark.parametrize("name,rel_dir,n_total,n_disc,n_conf", DATASETS)
def test_frozen_public_dataset_passes_integrity_and_quality_checks(
    name, rel_dir, n_total, n_disc, n_conf
):
    """3 データセットすべてが verify_frozen_g8_data・分割・禁止語 0 件・重複 0 件を満たす。"""
    cfg_path = PROJECT_ROOT / f"g8/configs/g8_{name}_stage1.yaml"
    assert cfg_path.is_file()
    cfg, _ = cfgmod.load_config(cfg_path)
    loaded = g8eval.verify_frozen_g8_data(cfg["spec"], base=PROJECT_ROOT)
    df = loaded["df"]
    assert len(df) == n_total
    assert int((df["eval_split"] == "discovery").sum()) == n_disc
    assert int((df["eval_split"] == "confirmation").sum()) == n_conf
    assert not df["text_neu"].astype(str).apply(is_lexical_emotion).any()

    qdoc = json.loads(
        (PROJECT_ROOT / rel_dir / "g8_quality_report.json").read_text(encoding="utf-8")
    )
    assert qdoc["exact_duplicates_count"] == 0
    assert qdoc["neutral_emotion_lexicon_count"] == 0


def test_emobank_192_has_zero_overlap_with_prior_stimuli():
    """emobank_192 が既存の stimuli*.csv (1,296 件)と ID・テキスト重複 0 件であること。"""
    df = pd.read_csv(PROJECT_ROOT / "g8/data/emobank_192/g8_pairs.csv")
    used_ids: set[str] = set()
    used_texts: set[str] = set()
    for rel in (
        "v1/data/processed/stimuli.csv",
        "v1/data/processed/stimuli_vad_3way.csv",
        "v1/data/processed/stimuli_vad_3way_test.csv",
        "v1/data/processed/stimuli_vad_3way_test1k.csv",
    ):
        d = pd.read_csv(PROJECT_ROOT / rel)
        if "id" in d.columns:
            used_ids |= set(d["id"].astype(str))
        if "text" in d.columns:
            used_texts |= set(d["text"].astype(str).str.strip())
    assert not (set(df["source_id_aff"].astype(str)) & used_ids)
    assert not (set(df["source_id_neu"].astype(str)) & used_ids)
    assert not (set(df["text_aff"].astype(str).str.strip()) & used_texts)
    assert not (set(df["text_neu"].astype(str).str.strip()) & used_texts)


@pytest.mark.parametrize("name,_rel,_nt,_nd,_nc", DATASETS)
def test_stage1_and_stage2_configs_preflight(name, _rel, _nt, _nd, _nc):
    env = {"SLURM_JOB_ID": "999999"}
    probe = lambda _dev: {"host": "iag-03", "gpu_name": "NVIDIA H100 NVL"}  # noqa: E731

    # Stage 1: 即座に本番 preflight ready=True
    cfg1, _ = cfgmod.load_config(PROJECT_ROOT / f"g8/configs/g8_{name}_stage1.yaml")
    cfg1 = cfgmod.with_runtime(
        cfg1,
        {
            "device": "cuda:0",
            "batch_size": 81,
            "run_kind": "production",
            "approval_ref": "test-ref",
            "phase": "discovery",
        },
    )
    rep1 = g8eval.preflight_report(
        cfg1, "production", "test-ref", phase="discovery", environ=env, env_probe=probe
    )
    assert rep1["frozen_data"]["ok"] is True
    assert rep1["ready"] is True, rep1["problems"]

    # Stage 2: データは OK、Stage 1 未指定ゲートだけが pending として正しく機能すること
    cfg2, _ = cfgmod.load_config(PROJECT_ROOT / f"g8/configs/g8_{name}_stage2.yaml")
    cfg2 = cfgmod.with_runtime(
        cfg2,
        {
            "device": "cuda:0",
            "batch_size": 81,
            "run_kind": "production",
            "approval_ref": "test-ref",
            "phase": "discovery",
        },
    )
    rep2 = g8eval.preflight_report(
        cfg2, "production", "test-ref", phase="discovery", environ=env, env_probe=probe
    )
    assert rep2["frozen_data"]["ok"] is True
    assert rep2["ready"] is False
    assert rep2["pending"] == ["upstream.stage1_confirmation_run"]
