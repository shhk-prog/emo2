"""G8 作成・評価スタジオ(scripts/rebuttal/g8_authoring_ui.py)の機能・セキュリティテスト。"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import g8_authoring_ui as ui
import pandas as pd
import pytest
import u0_fixtures as fx  # noqa: F401

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _copy_sheets(tmp_path: Path):
    pairs = tmp_path / "authoring_sheet.csv"
    reviews = tmp_path / "review_sheet.csv"
    report = tmp_path / "check_report.json"
    pairs.write_text(
        (PROJECT_ROOT / "g8/data/authoring_sheet.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    reviews.write_text(
        (PROJECT_ROOT / "g8/data/review_sheet.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return pairs, reviews, report


@pytest.fixture
def running_server(tmp_path):
    pairs, reviews, report = _copy_sheets(tmp_path)
    srv, token = ui.create_server(
        pairs_path=pairs, reviews_path=reviews, report_path=report, host="127.0.0.1", port=0
    )
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        yield f"http://127.0.0.1:{port}", token, pairs, reviews, report
    finally:
        srv.shutdown()
        srv.server_close()


def _req(url: str, *, method: str = "GET", data: dict | None = None, headers: dict | None = None):
    raw = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = dict(headers or {})
    if raw is not None:
        hdrs.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(url, data=raw, headers=hdrs, method=method)
    return urllib.request.urlopen(r, timeout=5)


def test_refuses_non_localhost_binding(tmp_path):
    pairs, reviews, report = _copy_sheets(tmp_path)
    with pytest.raises(ValueError):
        ui.create_server(
            pairs_path=pairs, reviews_path=reviews, report_path=report, host="0.0.0.0", port=0
        )


def test_html_security_headers_and_no_unsafe_dom(running_server):
    base, token, *_ = running_server
    with _req(base + "/") as resp:
        assert resp.status == 200
        csp = resp.headers.get("Content-Security-Policy", "")
        assert "default-src 'self'" in csp
        assert "nonce-" in csp
        assert "unsafe-inline" not in csp
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("Cache-Control") == "no-store"
        body = resp.read().decode("utf-8")
        assert token in body
        for forbidden in (
            "innerHTML",
            "outerHTML",
            "insertAdjacentHTML",
            "document.write",
            "alert(",
        ):
            assert forbidden not in body


def test_csrf_and_method_allowlist(running_server):
    base, _token, *_ = running_server
    with pytest.raises(urllib.error.HTTPError) as exc:
        _req(base + "/api/authoring", method="POST", data={"pair_id": "G8_admiration-d1-v1"})
    assert exc.value.code == 403

    with pytest.raises(urllib.error.HTTPError) as exc2:
        _req(base + "/api/state", method="DELETE")
    assert exc2.value.code == 405


def test_authoring_review_and_fast_check_roundtrip(running_server):
    base, token, pairs, reviews, _report = running_server
    hdrs = {"X-CSRF-Token": token}

    with _req(base + "/api/state") as resp:
        state = json.loads(resp.read().decode("utf-8"))
    assert len(state["items"]) == 192
    assert "original_example" in state["rubric"]
    assert len(state["emotion_guides"]) == 8

    # 基準に沿った 90 語テキストで保存
    aff = " ".join(["word"] * 90)
    neu = " ".join(["table"] * 88)
    with _req(
        base + "/api/authoring",
        method="POST",
        headers=hdrs,
        data={
            "pair_id": "G8_admiration-d1-v1",
            "creator": "Author A",
            "text_aff": aff,
            "text_neu": neu,
            "apply_creator_all": True,
        },
    ) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    assert res["ok"] is True
    assert res["quality"]["quality_pass"] is True

    # CSV に正しく保存され、llm_* 列が空のまま維持されていること
    df_p = pd.read_csv(pairs, dtype=str, keep_default_na=False)
    row0 = df_p.loc[df_p["pair_id"] == "G8_admiration-d1-v1"].iloc[0]
    assert row0["creator"] == "Author A"
    assert row0["text_aff"] == aff
    assert row0["llm_assist"] == ""

    # 禁止語検出の検証
    bad_neu = " ".join(["table"] * 87 + ["happy"])
    q_bad = ui.evaluate_pair_quality(aff, bad_neu, ui.g8d.load_cfg())
    assert q_bad["neutral_lexicon_ok"] is False
    assert q_bad["forbidden_words"] == ["happy"]
    assert q_bad["quality_pass"] is False

    # 同一人物レビューの警告検証
    with _req(
        base + "/api/review",
        method="POST",
        headers=hdrs,
        data={
            "pair_id": "G8_admiration-d1-v1",
            "reviewer": "Author A",
            "clinical_reads_as_intended": True,
            "neutral_not_emotional": True,
            "similarity_decision": "",
            "similarity_notes": "",
            "notes": "",
        },
    ) as resp:
        r_same = json.loads(resp.read().decode("utf-8"))
    assert r_same["same_person_warning"] is True

    # 独立評価者(別人物)で保存
    with _req(
        base + "/api/review",
        method="POST",
        headers=hdrs,
        data={
            "pair_id": "G8_admiration-d1-v1",
            "reviewer": "Reviewer B",
            "clinical_reads_as_intended": True,
            "neutral_not_emotional": True,
            "similarity_decision": "distinct",
            "similarity_notes": "different event",
            "notes": "ok",
        },
    ) as resp:
        r_ok = json.loads(resp.read().decode("utf-8"))
    assert r_ok["same_person_warning"] is False
    df_r = pd.read_csv(reviews, dtype=str, keep_default_na=False)
    r0 = df_r.loc[df_r["pair_id"] == "G8_admiration-d1-v1"].iloc[0]
    assert r0["reviewer"] == "Reviewer B"
    assert r0["clinical_reads_as_intended"] == "true"
    assert r0["similarity_decision"] == "distinct"

    # 高速一括検査
    with _req(base + "/api/check_fast", method="POST", headers=hdrs, data={}) as resp:
        chk = json.loads(resp.read().decode("utf-8"))
    assert chk["n_pairs"] == 192
    assert chk["n_filled"] == 1
    assert chk["n_quality_pass"] == 1
