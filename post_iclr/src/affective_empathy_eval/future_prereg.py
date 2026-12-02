"""採録に向けた新実験（E1・E2・E3）の事前登録・独立性検査の共通部品。

CPU のみ・モデル不要。`scripts/rebuttal/u0_*` は import しない（G6 が並行作業中のため。U10）。
計画: aidlc の code-generation-plan.md（§2.1、§4.1、§4.2）。
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

# u0_records.RESERVED_VERDICTS と同じ 4 語（自前の定数。一致はテストで読み取り専用に確認する）
RESERVED_VERDICTS = ("established", "not_established", "GO", "NO_GO")

# 新刺激集合の出所の記録に必要な項目（U4 ⑤(iv)）
PROVENANCE_REQUIRED = ("creator", "created_on", "method", "derived_from_existing", "text_sha256")

# EmoBank 3-way の実データ（U13: 利用条件の確認まで取り込み・利用を保留）
EMOBANK_FILENAMES = (
    "stimuli_vad_3way.csv",
    "stimuli_vad_3way_test1k.csv",
    "stimuli_vad_3way_test.csv",
)

FROZEN_MARKER = "FUTURE_STIMULI_FROZEN"
PREREG_MARKER = "FUTURE_PREREG"


class PreregError(RuntimeError):
    """事前登録・独立性の検査に違反したとき。"""


# --------------------------------------------------------------------------- ハッシュ
def canonical_json(obj: Any) -> bytes:
    """キー順を固定した正準 JSON（設定ハッシュ用）。"""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def spec_hash(spec: Any) -> str:
    """spec の SHA-256（hex 64 桁）。spec が変われば変わる。"""
    return hashlib.sha256(canonical_json(spec)).hexdigest()


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# --------------------------------------------------------------------------- テキストの重なり
def normalize_text(s: str) -> str:
    """小文字化・空白の正規化。完全一致・近似重複の検査に使う。"""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    words = normalize_text(text).split(" ")
    if len(words) < n:
        return {tuple(words)} if words and words != [""] else set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def text_overlap(
    texts_a: Sequence[str],
    texts_b: Sequence[str],
    *,
    shingle_n: int = 5,
    jaccard_ge: float = 0.5,
) -> dict[str, Any]:
    """2 つの本文の集合の、完全一致と近似重複（n 語シングルの Jaccard ≥ 閾値）の件数。"""
    norm_b = {normalize_text(t) for t in texts_b}
    exact = sum(1 for t in texts_a if normalize_text(t) in norm_b)
    sh_b = [shingles(t, shingle_n) for t in texts_b]
    near = 0
    for t in texts_a:
        sa = shingles(t, shingle_n)
        if any(jaccard(sa, sb) >= jaccard_ge for sb in sh_b):
            near += 1
    return {
        "exact": exact,
        "near_duplicate": near,
        "shingle_n": shingle_n,
        "jaccard_ge": jaccard_ge,
    }


def pair_id_overlap(ids_a: Iterable[Any], ids_b: Iterable[Any]) -> set[Any]:
    return set(ids_a) & set(ids_b)


def provenance_missing(prov: dict[str, Any] | None) -> list[str]:
    """出所の記録に欠けている項目。派生元が既存ペアだと申告されていれば、その旨も欠陥として返す。"""
    if not isinstance(prov, dict):
        return list(PROVENANCE_REQUIRED)
    missing = [k for k in PROVENANCE_REQUIRED if prov.get(k) in (None, "")]
    if prov.get("derived_from_existing") is True:
        missing.append("derived_from_existing=false")
    return missing


def check_independence(
    calibration: Sequence[dict[str, Any]],
    evaluation: Sequence[dict[str, Any]],
    existing: Sequence[dict[str, Any]],
    *,
    provenance: dict[str, Any] | None = None,
    shingle_n: int = 5,
    jaccard_ge: float = 0.5,
) -> dict[str, Any]:
    """E1 の新刺激集合の独立性の検査（U4 の ②③⑤）。

    各要素は ``{"pair_id": ..., "text": ...}``。``existing`` は既存の 192 ペア（本文は両方を含む）。
    **較正用と評価用の分離（②）と、少なくとも一方が既存と独立（③）の両方を満たすとき independent。**
    """
    cal_ids = [r["pair_id"] for r in calibration]
    ev_ids = [r["pair_id"] for r in evaluation]
    ex_ids = [r["pair_id"] for r in existing]
    cal_t = [r["text"] for r in calibration]
    ev_t = [r["text"] for r in evaluation]
    ex_t = [r["text"] for r in existing]

    cal_eval_pairs = sorted(map(str, pair_id_overlap(cal_ids, ev_ids)))
    cal_eval_text = text_overlap(cal_t, ev_t, shingle_n=shingle_n, jaccard_ge=jaccard_ge)

    def vs_existing(ids: list, texts: list) -> dict[str, Any]:
        o = text_overlap(texts, ex_t, shingle_n=shingle_n, jaccard_ge=jaccard_ge)
        return {
            "pair_id_overlap": len(pair_id_overlap(ids, ex_ids)),
            "exact_text": o["exact"],
            "near_duplicate": o["near_duplicate"],
        }

    cal_vs = vs_existing(cal_ids, cal_t)
    ev_vs = vs_existing(ev_ids, ev_t)

    def clean(v: dict[str, Any]) -> bool:
        return v["pair_id_overlap"] == 0 and v["exact_text"] == 0 and v["near_duplicate"] == 0

    separated = (
        not cal_eval_pairs and cal_eval_text["exact"] == 0 and cal_eval_text["near_duplicate"] == 0
    )
    one_side_new = clean(cal_vs) or clean(ev_vs)
    prov_missing = provenance_missing(provenance)
    return {
        "calibration_evaluation_pair_overlap": cal_eval_pairs,
        "calibration_evaluation_text_overlap": cal_eval_text,
        "calibration_vs_existing": cal_vs,
        "evaluation_vs_existing": ev_vs,
        "separated": separated,
        "at_least_one_side_independent_of_existing": one_side_new,
        "provenance_missing": prov_missing,
        "independent": bool(separated and one_side_new and not prov_missing),
    }


def reverify_independence(
    *,
    cal_pair_ids: Iterable[Any],
    eval_pair_ids: Iterable[Any],
    stimuli_rows: Sequence[dict[str, Any]],
    ids_rows: Sequence[dict[str, Any]],
    existing: Sequence[dict[str, Any]],
    provenance: dict[str, Any] | None,
    stimuli_file_sha256: str | None,
    frozen_ids_sha256: str | None,
    shingle_n: int,
    jaccard_ge: float,
    claimed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """独立性を、自己申告の JSON ではなく**実際の入力**から再検証する（R-02）。

    入力: 実際の刺激（本文）、確定済みの ID ファイルの行、既存の 192 ペア、出所の記録、
    較正・評価の結果に出てくる ``pair_id``。確認できなかった項目は ``verification_failures``
    に残し、``verified`` を false、``independent`` を false にする（確証的ラベルを禁止する）。

    ``claimed``（既存の independence.json）が独立と申告しているのに再検証で独立と言えない場合は、
    申告の改ざん・取り違えとして ``PreregError``。申告内の ``verified`` は無視する。
    """
    failures: list[str] = []
    stim = {str(r["pair_id"]): r for r in stimuli_rows}
    ids_cal = {str(r["pair_id"]) for r in ids_rows if r.get("role") == "calibration"}
    ids_eval = {str(r["pair_id"]) for r in ids_rows if r.get("role") == "evaluation"}
    if not ids_cal or not ids_eval:
        failures.append("ids_file_missing_calibration_or_evaluation")
    if frozen_ids_sha256 is None:
        failures.append("ids_file_not_registered_in_decision_log")
    if {str(x) for x in cal_pair_ids} != ids_cal:
        failures.append("calibration_pair_ids_differ_from_ids_file")
    if {str(x) for x in eval_pair_ids} != ids_eval:
        failures.append("evaluation_pair_ids_differ_from_ids_file")
    for r in ids_rows:
        s = stim.get(str(r["pair_id"]))
        if s is None:
            failures.append(f"ids_pair_not_in_stimuli:{r['pair_id']}")
            continue
        for col, key in (("text_neu", "text_neu_sha256"), ("text_aff", "text_aff_sha256")):
            if hashlib.sha256(str(s.get(col, "")).encode()).hexdigest() != r.get(key):
                failures.append(f"text_hash_mismatch:{r['pair_id']}:{col}")
    if not isinstance(provenance, dict) or provenance.get("text_sha256") != stimuli_file_sha256:
        failures.append("provenance_text_sha256_differs_from_stimuli_file")

    def records(ids: set[str]) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for pid in sorted(ids):
            s = stim.get(pid)
            if s is not None:
                out.append({"pair_id": pid, "text": str(s["text_neu"])})
                out.append({"pair_id": pid, "text": str(s["text_aff"])})
        return out

    check = check_independence(
        records(ids_cal),
        records(ids_eval),
        existing,
        provenance=provenance,
        shingle_n=shingle_n,
        jaccard_ge=jaccard_ge,
    )
    verified = not failures
    result = {
        **check,
        "verified": verified,
        "verification_failures": failures,
        "verified_from": "inputs_recomputed",
        "independent": bool(check["independent"] and verified),
    }
    if claimed is not None and bool(claimed.get("independent")) and not result["independent"]:
        raise PreregError(
            "independence.json は独立と申告しているが、入力から再検証すると独立と言えない"
            f"（確認できなかった項目: {failures or 'check_independence の結果'}）"
        )
    return result


# ---------------------------------------------------------------- 上流 API の固定（R-01）
class UpstreamApiError(PreregError):
    """依存する既存コード（読み取り専用で import するファイル）が、固定した内容から変わった。"""


def function_signatures(path: str | Path, symbols: Iterable[str]) -> dict[str, list[str] | None]:
    """ファイルを import せずに ``ast`` で読み、関数・メソッドの引数名を返す。

    ``symbols`` は ``"func"`` か ``"Class.method"``。見つからなければ None。
    G6 が変更中のファイルを実行しないために、構文解析だけを使う。
    """
    import ast  # noqa: PLC0415

    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    defs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defs[f"{node.name}.{sub.name}"] = sub

    def names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
        a = fn.args
        out = [x.arg for x in (*a.posonlyargs, *a.args)]
        if a.vararg:
            out.append("*" + a.vararg.arg)
        out += [x.arg for x in a.kwonlyargs]
        if a.kwarg:
            out.append("**" + a.kwarg.arg)
        return out

    return {s: (names(defs[s]) if s in defs else None) for s in symbols}


def check_upstream_api(pins: dict[str, Any], root: str | Path) -> dict[str, Any]:
    """固定した上流ファイルの SHA-256 と関数の引数名が、現在の内容と一致するか。

    ``pins``: ``{"files": {相対パス: {"sha256": ..., "symbols": {名前: [引数名...]}}}}``。
    返り値の ``matches`` が false なら、``mismatches`` に理由が並ぶ。現在のハッシュは常に記録する。
    """
    base = Path(root)
    files_out: dict[str, Any] = {}
    mismatches: list[str] = []
    for rel, pin in (pins.get("files") or {}).items():
        p = base / rel
        if not p.is_file():
            files_out[rel] = {"sha256": None, "exists": False}
            mismatches.append(f"missing_file:{rel}")
            continue
        digest = sha256_file(p)
        entry: dict[str, Any] = {"sha256": digest, "exists": True, "pinned_sha256": pin["sha256"]}
        if digest != pin["sha256"]:
            mismatches.append(f"sha256_changed:{rel}")
        want = pin.get("symbols") or {}
        have = function_signatures(p, want) if want else {}
        entry["signatures"] = have
        for sym, params in want.items():
            if have.get(sym) != list(params):
                mismatches.append(f"signature_changed:{rel}:{sym}")
        files_out[rel] = entry
    return {"matches": not mismatches, "mismatches": mismatches, "files": files_out}


def enforce_upstream_api(report: dict[str, Any], run_kind: str) -> None:
    """不一致なら全 run 種別で停止する。

    production・dry_run は GPU の前に止める。cpu_test も、依存が変わったまま
    「通った」と誤解しないよう止める（検査は無効化しない）。
    """
    if not report["matches"]:
        raise UpstreamApiError(
            f"依存する上流コードが固定した内容と一致しない（run_kind={run_kind}）: "
            f"{report['mismatches']}。G6 側の変更を確認し、著者が固定値を更新してから再実行する"
        )


# --------------------------------------------------------------------------- 予約語
def assert_no_reserved(obj: Any, where: str = "output", allow_keys: Sequence[str] = ()) -> None:
    """文字列の値が予約語と完全一致したら拒否する。説明文の一部としての言及は許す。"""
    stack: list[tuple[str, Any]] = []
    if isinstance(obj, dict) and allow_keys:
        for k, v in obj.items():
            if k not in allow_keys:
                stack.append((f"{where}.{k}", v))
    else:
        stack.append((where, obj))
    while stack:
        path, cur = stack.pop()
        if isinstance(cur, dict):
            stack.extend((f"{path}.{k}", v) for k, v in cur.items())
        elif isinstance(cur, (list, tuple)):
            stack.extend((f"{path}[{i}]", v) for i, v in enumerate(cur))
        elif isinstance(cur, str) and cur in RESERVED_VERDICTS:
            raise PreregError(f"{path}: 予約語 {cur!r} は出力しない（確認的判定は行わない）")


# --------------------------------------------------------------------------- 事前登録行
def decision_log_has(decision_log: str | Path, *tokens: str) -> bool:
    """決定ログに、すべてのトークンを含む行が 1 つ以上あるか。"""
    p = Path(decision_log)
    if not p.is_file():
        return False
    for line in p.read_text(encoding="utf-8").splitlines():
        if all(t in line for t in tokens):
            return True
    return False


def require_stimuli_frozen(id_file: str | Path, decision_log: str | Path) -> str:
    """新刺激集合が確定済みであることを要求する（U4 ①）。

    確定済み = ID ファイルの SHA-256 が決定ログに登録済み。

    確定前は GPU run（dry_run・production）を開始させない。ハッシュを返す。
    """
    p = Path(id_file)
    if not p.is_file():
        raise PreregError(f"新刺激集合の ID ファイルがない（実行前に確定する）: {p}")
    digest = sha256_file(p)
    if not decision_log_has(decision_log, FROZEN_MARKER, digest):
        raise PreregError(
            "新刺激集合が確定していない: ID ファイルの SHA-256 と "
            f"{FROZEN_MARKER} の登録行が決定ログにない（GPU run は開始しない）"
        )
    return digest


def require_prereg_row(decision_log: str | Path, experiment: str, spec_digest: str) -> None:
    """設定 spec のハッシュが決定ログに事前登録されていること（FR5.1）。"""
    if not decision_log_has(decision_log, PREREG_MARKER, experiment, spec_digest):
        raise PreregError(
            f"{experiment}: spec のハッシュ {spec_digest[:16]}… が決定ログに事前登録されていない"
        )


# --------------------------------------------------------------------------- U13: EmoBank の保留
def assert_source_allowed(path: str | Path, cfg: dict[str, Any]) -> None:
    """EmoBank 3-way の実データの取り込みを、利用条件の確認が済むまで拒否する（U13）。

    ``cfg["license_confirmed"]`` が True でない限り、EmoBank のファイル名・パスを拒否する。
    テストは合成データで行う。
    """
    name = Path(path).name
    is_emobank = name in EMOBANK_FILENAMES or "emobank" in str(path).lower()
    if is_emobank and cfg.get("license_confirmed") is not True:
        raise PreregError(
            f"EmoBank の利用条件が未確認のため、実データは取り込まない: {path}"
            "（確認後に設定の license_confirmed を著者が true にする）"
        )
