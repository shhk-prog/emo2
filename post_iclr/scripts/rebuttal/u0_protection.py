"""U0 共通基盤: 既存資産の保護(実行前後の 2 段階ダイジェストと比較)。

保護の対象(roots)は config の ``protection.roots``。実行の前後で、(1) 全ファイルの
(相対パス、サイズ、mtime_ns)の一覧のダイジェスト、(2) 小ファイルと宣言した入力の内容 SHA-256、
を取って比べる(契約 C5、BR5.1〜5.3、NFR3.1〜3.5)。

シンボリックリンクは追跡しない(P-1)。リンクの存在とリンク文字列を一覧に含め、リンク先が
保護対象のルートの内側に解決される場合だけ許す。外、dangling、循環、解決不能は拒否する。
書き込みは一切行わない。
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ProtectionError(RuntimeError):
    """保護の検査を安全に行えないとき(リンクの方針違反など)。"""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def _rel(base: Path, p: Path) -> str:
    return p.relative_to(base).as_posix()


def _is_excluded(rel: str, excluded: list[str]) -> bool:
    return any(rel == ex or rel.startswith(ex + "/") for ex in excluded)


def _resolve_link(p: Path, resolved_roots: list[Path]) -> None:
    """リンク先が保護ルートの内側に解決できることを確認する。できなければ拒否する。"""
    try:
        target = p.resolve(strict=True)
    except FileNotFoundError as e:
        raise ProtectionError("symlink_dangling", f"{p} のリンク先が存在しない") from e
    except (RuntimeError, OSError) as e:
        raise ProtectionError("symlink_unresolvable", f"{p} のリンクを解決できない: {e}") from e
    if not any(target == r or r in target.parents for r in resolved_roots):
        raise ProtectionError("symlink_outside_roots", f"{p} のリンク先 {target} は保護範囲の外")


def _scan(
    base: Path, roots: list[str], excluded: list[str]
) -> tuple[dict[str, list[int]], dict[str, str], list[str]]:
    entries: dict[str, list[int]] = {}
    links: dict[str, str] = {}
    missing: list[str] = []
    resolved_roots = [(base / r).resolve() for r in roots if (base / r).exists()]

    def walk(d: Path) -> None:
        with os.scandir(d) as it:
            items = sorted(it, key=lambda e: e.name)
        for e in items:
            if e.name == "__pycache__" or e.name == ".DS_Store" or e.name.startswith("._"):
                continue  # NAS 上の macOS 由来ファイルと pyc は保護の比較から外す
            p = Path(e.path)
            rel = _rel(base, p)
            if _is_excluded(rel, excluded):
                continue
            if e.is_symlink():
                _resolve_link(p, resolved_roots)
                links[rel] = os.readlink(p)
                continue
            if e.is_dir(follow_symlinks=False):
                walk(p)
            elif e.is_file(follow_symlinks=False):
                st = e.stat(follow_symlinks=False)
                entries[rel] = [st.st_size, st.st_mtime_ns]

    for r in roots:
        rp = base / r
        if not rp.exists() and not rp.is_symlink():
            missing.append(r)
            continue
        if rp.is_symlink():
            _resolve_link(rp, resolved_roots)
            links[r] = os.readlink(rp)
        elif rp.is_dir():
            walk(rp)
        else:
            st = rp.stat()
            entries[r] = [st.st_size, st.st_mtime_ns]
    return entries, links, missing


def take_digest(
    roots: list[str],
    *,
    base: str | Path = PROJECT_ROOT,
    excluded: list[str] | None = None,
    declared_inputs: list[str | Path] | None = None,
    small_file_suffixes: list[str] | None = None,
) -> dict[str, Any]:
    """保護対象の 2 段階ダイジェストを取る(読み取りのみ)。

    戻り値の ``entries`` と ``links`` は比較用で、manifest には ``public_digest`` を使って書く。
    """
    base_p = Path(base).resolve()
    ex = [e.rstrip("/") for e in (excluded or [])]
    suffixes = {s.lower() for s in (small_file_suffixes or [])}
    entries, links, missing = _scan(base_p, roots, ex)

    lines = [f"F\t{rel}\t{size}\t{mt}" for rel, (size, mt) in sorted(entries.items())]
    lines += [f"L\t{rel}\t{tgt}" for rel, tgt in sorted(links.items())]
    listing_digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()

    content: dict[str, str] = {}
    for rel in sorted(entries):
        if Path(rel).suffix.lower() in suffixes:
            content[rel] = sha256_file(base_p / rel)
    for inp in declared_inputs or []:
        p = Path(inp)
        p = p if p.is_absolute() else base_p / p
        try:
            key = _rel(base_p, p.resolve())
        except ValueError:
            key = str(p)
        content[key] = sha256_file(p)

    return {
        "listing_digest": listing_digest,
        "content_hashes": content,
        "roots": list(roots),
        "symlinks_followed": False,
        "n_files": len(entries),
        "n_links": len(links),
        "excluded": ex,
        "missing_roots": missing,
        "entries": entries,
        "links": links,
    }


def public_digest(digest: dict[str, Any]) -> dict[str, Any]:
    """manifest に書く形(比較用の entries と links を除く)。"""
    return {k: v for k, v in digest.items() if k not in ("entries", "links")}


def _run_dir_prefix(rel: str, append_only_roots: list[str]) -> str | None:
    """``<root>/<analysis>/<run_id>/...`` なら ``<root>/<analysis>/<run_id>`` を返す。"""
    for root in append_only_roots:
        prefix = root + "/"
        if rel.startswith(prefix):
            parts = rel[len(prefix) :].split("/")
            if len(parts) >= 3 and parts[0] and parts[1]:
                return f"{root}/{parts[0]}/{parts[1]}"
    return None


def _is_concurrent_run_path(
    rel: str,
    before_entries: dict[str, list[int]],
    append_only_roots: list[str],
) -> bool:
    """並列実行中の別 run による追記として許容できるパスか判定する。

    - ``append_only_roots`` の配下で ``<root>/<analysis>/<run_id>/<file>`` の構造を持つこと。
    - 実行開始時点でその run に ``manifest.json`` が存在しなかったこと（完了済み run は常に不変）。
    - 開始時点で別ファイルが存在していた場合、U0 の進行中 run（``manifest.start.json`` があるか
      ``run.log`` のみの確保直後状態）であること。
    """
    run_dir = _run_dir_prefix(rel, append_only_roots)
    if run_dir is None:
        return False
    if f"{run_dir}/manifest.json" in before_entries:
        return False  # 完了済み run への変更・追記は厳格に拒否する
    dir_prefix = run_dir + "/"
    before_in_dir = [k for k in before_entries if k.startswith(dir_prefix)]
    if not before_in_dir:
        return True  # 実行中に新規作成された別 run のディレクトリ
    return f"{run_dir}/manifest.start.json" in before_entries or set(before_in_dir) == {
        f"{run_dir}/run.log"
    }


def compare_digests(
    before: dict[str, Any],
    after: dict[str, Any],
    *,
    append_only_roots: list[str] | None = None,
) -> dict[str, Any]:
    """実行前後の比較(ProtectionCheck)。メタデータのみの変化と内容の不一致を区別する。

    - ``content_mismatches``: 追加・削除されたファイル、内容ハッシュが変わったファイル、
      リンク文字列が変わったもの
    - ``metadata_only_changes``: サイズ・mtime が変わったが、内容ハッシュが同じと確認できたもの
    - ``unverified_changes``: サイズ・mtime が変わり、内容ハッシュを持たず確認できないもの
    - ``concurrent_run_changes``: ``append_only_roots`` 配下の未完了・新規 run における
      並列実行中の追記・更新（削除は含めない。完了済み run の変更は ``content_mismatches``）
    ``unchanged`` は、内容の不一致も未確認の変化もないときだけ true。
    """
    mismatches: set[str] = set()
    metadata_only: set[str] = set()
    unverified: set[str] = set()
    concurrent: set[str] = set()
    ao_roots = [r.rstrip("/") for r in (append_only_roots or []) if str(r).strip()]

    if "entries" in before and "entries" in after:
        b, a = before["entries"], after["entries"]
        bh, ah = before["content_hashes"], after["content_hashes"]
        for rel in set(b) | set(a):
            if rel not in b:
                if ao_roots and _is_concurrent_run_path(rel, b, ao_roots):
                    concurrent.add(rel)
                else:
                    mismatches.add(rel)
            elif rel not in a:
                # 既存ファイルの削除は不可(並列進行中 run の原子的書き込み .*.tmp のみ除外)
                name = rel.rsplit("/", 1)[-1]
                if (
                    ao_roots
                    and name.startswith(".")
                    and name.endswith(".tmp")
                    and _is_concurrent_run_path(rel, b, ao_roots)
                ):
                    concurrent.add(rel)
                else:
                    mismatches.add(rel)
            elif b[rel] != a[rel]:
                if ao_roots and _is_concurrent_run_path(rel, b, ao_roots):
                    concurrent.add(rel)
                elif rel in bh and rel in ah:
                    (metadata_only if bh[rel] == ah[rel] else mismatches).add(rel)
                else:
                    unverified.add(rel)
        for rel in set(bh) | set(ah):
            if rel in concurrent:
                continue
            if bh.get(rel) != ah.get(rel):
                mismatches.add(rel)
                metadata_only.discard(rel)
        bl, al = before.get("links", {}), after.get("links", {})
        for rel in set(bl) | set(al):
            if bl.get(rel) != al.get(rel):
                mismatches.add(rel)
    else:
        if before["listing_digest"] != after["listing_digest"]:
            mismatches.add("<listing_digest>")
        if before["content_hashes"] != after["content_hashes"]:
            mismatches.add("<content_hashes>")

    out: dict[str, Any] = {
        "before": public_digest(before),
        "after": public_digest(after),
        "unchanged": not mismatches and not unverified,
        "metadata_only_changes": sorted(metadata_only),
        "content_mismatches": sorted(mismatches),
        "unverified_changes": sorted(unverified),
        "excluded": sorted(set(before.get("excluded", [])) | set(after.get("excluded", []))),
    }
    if ao_roots:
        out["append_only_roots"] = ao_roots
        out["concurrent_run_changes"] = sorted(concurrent)
    return out


def compare_digests_from_config(
    cfg_u0: dict[str, Any], before: dict[str, Any], after: dict[str, Any]
) -> dict[str, Any]:
    """config(rebuttal_u0.yaml)の append_only_roots を使って実行前後を比較する。"""
    p = cfg_u0.get("protection") or {}
    return compare_digests(
        before, after, append_only_roots=list(p.get("append_only_roots", [])) or None
    )


def protection_from_config(
    cfg_u0: dict[str, Any],
    *,
    run_output_dir: str | None = None,
    declared_inputs: list[str | Path] | None = None,
    base: str | Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """config(rebuttal_u0.yaml)の protection セクションからダイジェストを取る。"""
    p = cfg_u0["protection"]
    excluded = list(p.get("excluded", []))
    if run_output_dir:
        excluded.append(run_output_dir)
    return take_digest(
        list(p["roots"]),
        base=base,
        excluded=excluded,
        declared_inputs=declared_inputs,
        small_file_suffixes=list(p.get("small_file_suffixes", [])),
    )
