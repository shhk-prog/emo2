"""G8 新規 192 ペアの作成(authoring_sheet.csv)および独立評価(review_sheet.csv)支援 UI。

特徴:
- 依存パッケージ追加なし(Python 標準ライブラリ http.server + pandas のみ)。
- 127.0.0.1 のみにバインド(0.0.0.0 禁止)。
- LLM は一切使用しない(g8_spec.md §8 の llm_assist: not_used を厳守。llm_* 列は常に空を維持)。
- 冒頭に「執筆・評価の基準ガイド(ルーブリック・語数/文数/人称・構造サンプル・禁止語)」を表示。
- 1 ペアずつ表示し、作成モードはリアルタイム品質検査、評価モードはボタン選択で記入可能。

TODO(security): ローカル 127.0.0.1 上で単一研究者が使うデータ作成支援ツールであり、
外部公開・マルチテナント運用を想定しないため OAuth/MFA/TLS は未実装。
代わりに 127.0.0.1 固定バインド、起動時ランダム CSRF トークン、厳格 CSP(nonce 付き)、
DOM API のみ(innerHTML 不使用)、固定パス原子的保存により保護する。
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g8_data_tools as g8d  # noqa: E402

from affective_empathy_eval.affect_directions import AIPSY_EXPECTED_DIRECTION  # noqa: E402
from affective_empathy_eval.controls import EMOTION_LEXICON  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = Path(__file__).resolve().with_name("g8_authoring_ui.html")
MAX_BODY_BYTES = 256 * 1024  # 256 KiB 上限(DoS 防止)

# 8 感情ごとの基準ガイド(事前定義の心理学的焦点と期待 VA 方向)
EMOTION_GUIDES: dict[str, dict[str, Any]] = {
    "admiration": {
        "jp": "称賛・深い敬意",
        "focus": "卓越した技量・誠実な犠牲・困難に耐え抜く姿勢を目の当たりにし、深い敬意を抱く情景",
        "avoid": "単なる感謝や軽い好感にとどめず、強い畏敬・敬服が行動や事実から伝わること",
    },
    "amazement": {
        "jp": "驚嘆・圧倒的な驚き",
        "focus": "壮大な自然現象・予期せぬ偉業・世界観を覆す発見に息をのむ情景",
        "avoid": "恐怖や単なる困惑ではなく、ポジティブで開かれた強い驚き・感動が伝わること",
    },
    "ecstasy": {
        "jp": "歓喜・有頂天の喜び",
        "focus": "長年の努力の突破・劇的な再会・人生を変える吉報による極大の喜びの情景",
        "avoid": "穏やかな満足ではなく、高覚醒・高快のピーク感情が具体的な出来事から伝わること",
    },
    "grief": {
        "jp": "深い悲嘆・喪失感",
        "focus": "大切な人の死・生涯の成果の喪失・取り返しのつかない別れに打ちのめされる情景",
        "avoid": "一時的な落胆ではなく、深い喪失と無力感が静かな行動・事実描写から伝わること",
    },
    "loathing": {
        "jp": "強い嫌悪・軽蔑",
        "focus": "卑劣な搾取・腐敗・道徳的裏切りや生理的不快に対する激しい嫌悪の情景",
        "avoid": "怒り(報復衝動)よりも、拒絶・吐き気・軽蔑・距離を取りたい感覚が際立つこと",
    },
    "rage": {
        "jp": "激怒・激しい憤り",
        "focus": "信頼の裏切り・不正な横領・意図的な妨害に対する沸騰するような怒りの情景",
        "avoid": "悲しみや諦めではなく、高覚醒の強い憤怒と緊迫感が事実と仕草から伝わること",
    },
    "terror": {
        "jp": "戦慄・極度の恐怖",
        "focus": "差し迫った生命の危険・逃げ場のない危機・不可解な脅威に凍りつく情景",
        "avoid": "漠然とした不安ではなく、急迫した具体的危険による極度の恐怖が伝わること",
    },
    "vigilance": {
        "jp": "高度な警戒・張り詰めた注意",
        "focus": "重大な失敗や危険を防ぐため、細部の兆候を見逃さず神経を研ぎ澄ます情景",
        "avoid": "パニック(terror)ではなく、冷静・高覚醒で監視と備えを続ける状態を描くこと",
    },
}

# 基準として最初に提示する完全オリジナルの構造サンプル(既存 192 ペアとは無関係)
REFERENCE_RUBRIC: dict[str, Any] = {
    "style_rules": [
        "人称・時制: 既存データに揃え、三人称・過去形(He / She / They)の短い情景描写(6〜14 文)。",
        "Show, don't tell: 感情語を直接書かず、具体的な事実・数字・動作描写で感情を伝える。",
        "ミニマルペア構造: Neutral は Clinical と同じ舞台・人物・構文骨格で出来事のみ中立化する。",
        "語数(空白区切り): Clinical 78〜163 語 / Neutral 74〜128 語 / "
        "差 −11〜+37 語(目安 90〜125)。",
        "Neutral 禁止語: 下の 28 語(happy, sad, angry 等)を 1 語も含めない。",
        "独立性・LLM 不使用: 既存 192 ペアを書き写さない。LLM 草案不使用(llm_* 列は空のまま)。",
    ],
    "review_rules": [
        "clinical_reads_as_intended: Clinical 本文が対象 emotion として自然に強く読めるか。",
        "neutral_not_emotional: Neutral 本文が情動を喚起しない中立的な日常描写か。",
        "similarity_decision(類似度 ≥ 0.7705 の候補のみ): 出来事・登場人物・因果関係を比較し、"
        "別シナリオなら distinct、重複なら duplicate を選んで比較メモを記録する。",
    ],
    "original_example": {
        "note": "※ 形式の目安を示す架空サンプル(既存 192 ペアではない。書き写さず構造のみ参考)。",
        "emotion": "vigilance（高度な警戒・張り詰めた注意）",
        "domain_label": "Example: Infrastructure inspection",
        "text_aff": (
            "The pressure gauge on valve four had drifted three points above its midnight "
            "reading. Kenji checked the backup log, then walked the length of the lower "
            "corridor listening for the faint hiss of steam along the flange joints. Two "
            "junior technicians had already signed off on the shift report, yet the "
            "condensation along the steel casing did not match the ambient humidity. He set "
            "his radio to the priority channel, marked the timestamp on his clipboard, and "
            "positioned himself beside the manual shutoff wheel while the turbine cycle "
            "approached peak load."
        ),
        "text_neu": (
            "The pressure gauge on valve four remained three points within its standard "
            "midnight band. Kenji checked the routine log, then walked the length of the "
            "lower corridor recording the regular flow figures along the flange joints. Two "
            "junior technicians had already filed the shift report, and the temperature "
            "along the steel casing matched the ambient room readout. He set his radio on "
            "the desk charger, wrote the completion timestamp on his clipboard, and placed "
            "the inspection binder back on the shelf before the turbine cycle entered its "
            "scheduled morning run."
        ),
    },
}


def _clean_str(val: Any) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    s = str(val)
    return "" if s.lower() == "nan" else s


def _parse_bool_cell(val: Any) -> bool | None:
    s = _clean_str(val).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


def _atomic_write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        df.to_csv(tmp, index=False, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def find_forbidden_words(text: str) -> list[str]:
    """Neutral 本文に含まれる EMOTION_LEXICON の語を返す。"""
    words = set(str(text).lower().replace(".", "").replace(",", "").split())
    return sorted(words.intersection(EMOTION_LEXICON))


def evaluate_pair_quality(text_aff: str, text_neu: str, cfg: dict[str, Any]) -> dict[str, Any]:
    """1 ペア分のリアルタイム品質評価(g8_data_tools.quality_checks と同一基準)。"""
    q = cfg["quality"]["word_count_range"]
    wa = g8d.word_count(text_aff)
    wn = g8d.word_count(text_neu)
    diff = wa - wn
    bad_words = find_forbidden_words(text_neu)
    empty = not (str(text_aff).strip() and str(text_neu).strip())
    wc_aff_ok = q["clinical"][0] <= wa <= q["clinical"][1]
    wc_neu_ok = q["neutral"][0] <= wn <= q["neutral"][1]
    wc_diff_ok = q["diff_clinical_minus_neutral"][0] <= diff <= q["diff_clinical_minus_neutral"][1]
    lex_ok = len(bad_words) == 0
    return {
        "wc_aff": wa,
        "wc_neu": wn,
        "wc_diff": diff,
        "wc_aff_ok": wc_aff_ok,
        "wc_neu_ok": wc_neu_ok,
        "wc_diff_ok": wc_diff_ok,
        "forbidden_words": bad_words,
        "neutral_lexicon_ok": lex_ok,
        "text_empty": empty,
        "quality_pass": bool(wc_aff_ok and wc_neu_ok and wc_diff_ok and lex_ok and not empty),
    }


class G8Workspace:
    """固定パス上の authoring_sheet / review_sheet / check_report を安全に読み書きする。"""

    def __init__(
        self,
        *,
        pairs_path: Path,
        reviews_path: Path,
        report_path: Path,
        cfg: dict[str, Any] | None = None,
    ):
        self.pairs_path = pairs_path.resolve()
        self.reviews_path = reviews_path.resolve()
        self.report_path = report_path.resolve()
        self.cfg = cfg if cfg is not None else g8d.load_cfg()
        self._lock = threading.Lock()
        self._existing_texts: dict[str, str] | None = None

    def _load_pairs_df(self) -> pd.DataFrame:
        df = pd.read_csv(self.pairs_path, dtype=str, keep_default_na=False)
        for col in g8d.AUTHOR_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df[g8d.AUTHOR_COLUMNS]

    def _load_reviews_df(self, pair_ids: list[str]) -> pd.DataFrame:
        cols = [
            "pair_id",
            "reviewer",
            "clinical_reads_as_intended",
            "neutral_not_emotional",
            "similarity_decision",
            "similarity_notes",
            "notes",
        ]
        if self.reviews_path.is_file():
            df = pd.read_csv(self.reviews_path, dtype=str, keep_default_na=False)
            for col in cols:
                if col not in df.columns:
                    df[col] = ""
            return df[cols]
        return pd.DataFrame([{"pair_id": pid, **{c: "" for c in cols[1:]}} for pid in pair_ids])

    def _load_similarity_flags(self) -> dict[str, list[dict[str, Any]]]:
        if not self.report_path.is_file():
            return {}
        try:
            doc = json.loads(self.report_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        flagged = ((doc.get("similarity") or {}).get("flagged")) or []
        by_pair: dict[str, list[dict[str, Any]]] = {}
        for f in flagged:
            pid = str(f.get("id", "")).split("|")[0]
            if pid:
                by_pair.setdefault(pid, []).append(f)
            if f.get("scope") == "within_new":
                other_pid = str(f.get("other", "")).split("|")[0]
                if other_pid:
                    by_pair.setdefault(other_pid, []).append(f)
        return by_pair

    def _get_existing_texts(self) -> dict[str, str]:
        if self._existing_texts is None:
            ex = g8d.load_existing(self.cfg)
            d: dict[str, str] = {}
            for _, r in ex.iterrows():
                d[f"{r['pair_id']}|aff"] = str(r["text_aff"])
                d[f"{r['pair_id']}|neu"] = str(r["text_neu"])
            self._existing_texts = d
        return self._existing_texts

    def state_payload(self) -> dict[str, Any]:
        with self._lock:
            p_df = self._load_pairs_df()
            pair_ids = p_df["pair_id"].astype(str).tolist()
            r_df = self._load_reviews_df(pair_ids)
            r_map = {str(r["pair_id"]): r.to_dict() for _, r in r_df.iterrows()}
            flags = self._load_similarity_flags()
            new_texts: dict[str, str] = {}
            for _, r in p_df.iterrows():
                new_texts[f"{r['pair_id']}|aff"] = _clean_str(r["text_aff"])
                new_texts[f"{r['pair_id']}|neu"] = _clean_str(r["text_neu"])
            ex_texts = self._get_existing_texts() if flags else {}

            items: list[dict[str, Any]] = []
            for idx, row in p_df.iterrows():
                pid = str(row["pair_id"])
                emo = str(row["emotion"])
                ta = _clean_str(row["text_aff"])
                tn = _clean_str(row["text_neu"])
                rev = r_map.get(pid, {})
                q = evaluate_pair_quality(ta, tn, self.cfg)
                sim_list = []
                for f in flags.get(pid, []):
                    other_id = str(f.get("other", ""))
                    if other_id.split("|")[0] == pid:
                        other_id = str(f.get("id", ""))
                    other_txt = new_texts.get(other_id) or ex_texts.get(other_id) or ""
                    sim_list.append(
                        {
                            "scope": f.get("scope"),
                            "cosine": f.get("cosine"),
                            "self_side": f.get("id"),
                            "other_id": other_id,
                            "other_text": other_txt,
                        }
                    )
                dom_raw = row["domain"]
                items.append(
                    {
                        "index": int(idx),
                        "pair_id": pid,
                        "emotion": emo,
                        "domain": int(dom_raw) if str(dom_raw).isdigit() else dom_raw,
                        "domain_label": _clean_str(row["domain_label"]),
                        "creator": _clean_str(row["creator"]),
                        "text_aff": ta,
                        "text_neu": tn,
                        "quality": q,
                        "review": {
                            "reviewer": _clean_str(rev.get("reviewer")),
                            "clinical_reads_as_intended": _parse_bool_cell(
                                rev.get("clinical_reads_as_intended")
                            ),
                            "neutral_not_emotional": _parse_bool_cell(
                                rev.get("neutral_not_emotional")
                            ),
                            "similarity_decision": _clean_str(rev.get("similarity_decision")),
                            "similarity_notes": _clean_str(rev.get("similarity_notes")),
                            "notes": _clean_str(rev.get("notes")),
                        },
                        "similarity_flags": sim_list,
                    }
                )
            emotion_meta = {}
            for emo, guide in EMOTION_GUIDES.items():
                va = AIPSY_EXPECTED_DIRECTION.get(emo, {"V": 0, "A": 0})
                emotion_meta[emo] = {
                    **guide,
                    "expected_v": int(va["V"]),
                    "expected_a": int(va["A"]),
                }
            return {
                "items": items,
                "constraints": {
                    "word_count_range": self.cfg["quality"]["word_count_range"],
                    "emotion_lexicon": sorted(EMOTION_LEXICON),
                    "similarity_threshold": self.cfg["dedup"]["candidate_threshold"],
                    "embedding_max_length": self.cfg["dedup"]["embedding"]["max_length"],
                },
                "emotion_guides": emotion_meta,
                "rubric": REFERENCE_RUBRIC,
                "has_similarity_report": bool(self.report_path.is_file()),
            }

    def save_authoring(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = str(payload.get("pair_id", "")).strip()
        creator = str(payload.get("creator", "")).strip()
        text_aff = str(payload.get("text_aff", "")).strip()
        text_neu = str(payload.get("text_neu", "")).strip()
        apply_creator_all = bool(payload.get("apply_creator_all", False))
        if len(creator) > 200 or len(text_aff) > 10000 or len(text_neu) > 10000:
            raise ValueError("入力文字数が上限を超えている")
        with self._lock:
            df = self._load_pairs_df()
            mask = df["pair_id"].astype(str) == pid
            if not mask.any():
                raise KeyError(f"未知の pair_id: {pid}")
            df.loc[mask, "creator"] = creator
            df.loc[mask, "text_aff"] = text_aff
            df.loc[mask, "text_neu"] = text_neu
            for c in g8d.g8_llm_columns(self.cfg):
                if c in df.columns:
                    df.loc[mask, c] = ""
            if apply_creator_all and creator:
                df["creator"] = creator
            _atomic_write_csv(self.pairs_path, df)
        return {
            "ok": True,
            "pair_id": pid,
            "quality": evaluate_pair_quality(text_aff, text_neu, self.cfg),
        }

    def save_review(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = str(payload.get("pair_id", "")).strip()
        reviewer = str(payload.get("reviewer", "")).strip()
        clin_val = payload.get("clinical_reads_as_intended")
        neu_val = payload.get("neutral_not_emotional")
        sim_dec = str(payload.get("similarity_decision", "")).strip().lower()
        sim_notes = str(payload.get("similarity_notes", "")).strip()
        notes = str(payload.get("notes", "")).strip()
        apply_reviewer_all = bool(payload.get("apply_reviewer_all", False))

        if sim_dec not in ("", "distinct", "duplicate"):
            raise ValueError("similarity_decision は空・distinct・duplicate のみ許可")
        if len(reviewer) > 200 or len(sim_notes) > 4000 or len(notes) > 4000:
            raise ValueError("入力文字数が上限を超えている")
        for label, v in (
            ("clinical_reads_as_intended", clin_val),
            ("neutral_not_emotional", neu_val),
        ):
            if v is not None and not isinstance(v, bool):
                raise ValueError(f"{label} は bool または null が必要")

        with self._lock:
            p_df = self._load_pairs_df()
            pair_ids = p_df["pair_id"].astype(str).tolist()
            if pid not in set(pair_ids):
                raise KeyError(f"未知の pair_id: {pid}")
            creators = {str(c).strip() for c in p_df["creator"] if str(c).strip()}
            same_person_warning = bool(reviewer and reviewer in creators)
            r_df = self._load_reviews_df(pair_ids)
            mask = r_df["pair_id"].astype(str) == pid
            if not mask.any():
                raise KeyError(f"review_sheet に pair_id がない: {pid}")
            r_df.loc[mask, "reviewer"] = reviewer
            r_df.loc[mask, "clinical_reads_as_intended"] = (
                "" if clin_val is None else ("true" if clin_val else "false")
            )
            r_df.loc[mask, "neutral_not_emotional"] = (
                "" if neu_val is None else ("true" if neu_val else "false")
            )
            r_df.loc[mask, "similarity_decision"] = sim_dec
            r_df.loc[mask, "similarity_notes"] = sim_notes
            r_df.loc[mask, "notes"] = notes
            if apply_reviewer_all and reviewer:
                r_df["reviewer"] = reviewer
            _atomic_write_csv(self.reviews_path, r_df)
        return {"ok": True, "pair_id": pid, "same_person_warning": same_person_warning}

    def run_fast_check(self) -> dict[str, Any]:
        """埋め込みなしの高速一括検査(語数・空欄・Neutral 情動語・完全一致)。"""
        with self._lock:
            p_df = self._load_pairs_df()
            q = g8d.quality_checks(p_df, self.cfg)
            ex = g8d.load_existing(self.cfg)
            new_texts = {}
            for _, r in p_df.iterrows():
                if _clean_str(r["text_aff"]).strip():
                    new_texts[f"{r['pair_id']}|aff"] = _clean_str(r["text_aff"])
                if _clean_str(r["text_neu"]).strip():
                    new_texts[f"{r['pair_id']}|neu"] = _clean_str(r["text_neu"])
            ex_texts = {}
            for _, r in ex.iterrows():
                ex_texts[f"{r['pair_id']}|aff"] = str(r["text_aff"])
                ex_texts[f"{r['pair_id']}|neu"] = str(r["text_neu"])
            dups = g8d.exact_duplicates(new_texts, ex_texts, self.cfg)
            return {
                "n_pairs": len(p_df),
                "n_filled": int((~q["text_empty"]).sum()),
                "n_quality_pass": int(q["quality_pass"].sum()),
                "n_neutral_emotion_words": int(q["neutral_has_emotion_word"].sum()),
                "n_exact_duplicates": len(dups),
                "exact_duplicates": dups[:20],
                "failed_pair_ids": q.loc[~q["quality_pass"], "pair_id"].astype(str).tolist(),
            }


def render_html(csrf_token: str, nonce: str) -> str:
    """テンプレートへ per-request CSP nonce と CSRF トークンを埋め込んで返す。"""
    tpl = TEMPLATE_PATH.read_text(encoding="utf-8")
    return tpl.replace("__CSRF_TOKEN__", csrf_token).replace("__NONCE__", nonce)


def make_handler(workspace: G8Workspace, csrf_token: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_headers(
            self, status: int, content_type: str, length: int, *, nonce: str | None = None
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header("Cache-Control", "no-store")
            if nonce is not None:
                csp = (
                    f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; "
                    f"style-src 'self' 'nonce-{nonce}'; object-src 'none'; "
                    "frame-ancestors 'none'; base-uri 'none'"
                )
            else:
                csp = "default-src 'none'; frame-ancestors 'none'"
            self.send_header("Content-Security-Policy", csp)
            self.end_headers()

        def _send_json(self, status: int, obj: dict[str, Any]) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_headers(status, "application/json; charset=utf-8", len(raw))
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                nonce = secrets.token_urlsafe(16)
                html = render_html(csrf_token, nonce).encode("utf-8")
                self._send_headers(
                    HTTPStatus.OK, "text/html; charset=utf-8", len(html), nonce=nonce
                )
                self.wfile.write(html)
                return
            if path == "/api/state":
                self._send_json(HTTPStatus.OK, workspace.state_payload())
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def do_POST(self) -> None:  # noqa: N802
            token = self.headers.get("X-CSRF-Token", "")
            if not hmac.compare_digest(token, csrf_token):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "csrf_invalid"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
                return
            if length < 0 or length > MAX_BODY_BYTES:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "payload_too_large"})
                return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("JSON object required")
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                return

            path = urlparse(self.path).path
            try:
                if path == "/api/authoring":
                    self._send_json(HTTPStatus.OK, workspace.save_authoring(body))
                elif path == "/api/review":
                    self._send_json(HTTPStatus.OK, workspace.save_review(body))
                elif path == "/api/check_fast":
                    self._send_json(HTTPStatus.OK, workspace.run_fast_check())
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except KeyError:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "pair_not_found"})
            except ValueError as e:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(e)})

        def do_PUT(self) -> None:  # noqa: N802
            self._send_json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"})

        def do_DELETE(self) -> None:  # noqa: N802
            self._send_json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"})

        def do_TRACE(self) -> None:  # noqa: N802
            self._send_json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"})

    return Handler


def create_server(
    *,
    pairs_path: Path,
    reviews_path: Path,
    report_path: Path,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> tuple[ThreadingHTTPServer, str]:
    """ローカル専用(127.0.0.1 / localhost)の HTTP サーバを構築する。"""
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("セキュリティ制約: ホストは 127.0.0.1 または localhost のみ許可")
    ws = G8Workspace(pairs_path=pairs_path, reviews_path=reviews_path, report_path=report_path)
    token = secrets.token_urlsafe(32)
    srv = ThreadingHTTPServer((host, int(port)), make_handler(ws, token))
    return srv, token


def parse_args(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description="G8 192 ペア作成・評価スタジオ(127.0.0.1 専用)")
    ap.add_argument("--pairs", default="g8/data/authoring_sheet.csv")
    ap.add_argument("--reviews", default="g8/data/review_sheet.csv")
    ap.add_argument("--report", default="g8/data/check_report.json")
    ap.add_argument("--port", type=int, default=8765)
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    p = Path(args.pairs)
    r = Path(args.reviews)
    rep = Path(args.report)
    p = p if p.is_absolute() else PROJECT_ROOT / p
    r = r if r.is_absolute() else PROJECT_ROOT / r
    rep = rep if rep.is_absolute() else PROJECT_ROOT / rep
    srv, _token = create_server(
        pairs_path=p, reviews_path=r, report_path=rep, host="127.0.0.1", port=args.port
    )
    actual_port = srv.server_address[1]
    print(f"[G8 Authoring Studio] http://127.0.0.1:{actual_port}/  (Ctrl+C で終了)")
    print("※ リモート接続時は SSH ポートフォワード: ssh -L 8765:127.0.0.1:8765 <host>")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
