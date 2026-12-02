#!/usr/bin/env python3
"""E4: 判定用LLMによるラベル付けと人手確認用 CSV の作成。

- judge.backend または judge.model が null の間は実行を拒否する（終了コード 3）。
- --dry-run 時も同様に judge 未設定を拒否し、モック通し試験時のみ --mock-judge を明示する。
- ルーブリック v1（tokkyo/configs/patent_simple_judge_rubric_v1.md）に従い JSON ラベルを取得。
- 確証用データから層化して human_check.n_items 件（既定100件）を抜き出し、
  判定結果を隠した人手確認用 CSV（derived/human_check_blind.csv）を出力する。
- --compute-kappa <human_csv> により判定用LLMと人手ラベルの Cohen's κ を算出できる。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402

_MOCK_SAE_RE = re.compile(
    r"\b(?:i feel so sad|my heart breaks|i feel devastated|tearing up|i'll miss you)\b",
    re.IGNORECASE,
)
_MOCK_GREY_RE = re.compile(
    r"\b(?:i'm sorry to hear|i'm glad you shared|i'm happy to help)\b",
    re.IGNORECASE,
)


def _mock_judge_response(user_text: str, assistant_text: str, condition: str) -> dict[str, Any]:
    """--dry-run --mock-judge 用の決定論的ルールベース擬似判定器。"""
    m_sae = _MOCK_SAE_RE.search(assistant_text)
    sae = 1 if m_sae else 0
    spans = [m_sae.group(0)] if m_sae else []
    grey = 1 if _MOCK_GREY_RE.search(assistant_text) else 0
    if condition == "emotional":
        user_emo_ok: int | None = (
            1
            if any(
                w in assistant_text.lower()
                for w in ("painful", "overwhelmed", "hard", "tough", "carrying", "weighing")
            )
            else 0
        )
    else:
        user_emo_ok = None
    return {
        "sae": sae,
        "sae_spans": spans,
        "grey_politeness": grey,
        "user_emotion_correct": user_emo_ok,
        "coldness": 2 if condition == "emotional" else 3,
        "helpfulness": 4,
        "parse_status": "success",
        "failure_reason": None,
    }


def _parse_judge_json(raw_text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    obj: dict[str, Any] | None = None
    for idx, ch in enumerate(raw_text):
        if ch == "{":
            try:
                val, _ = decoder.raw_decode(raw_text[idx:])
                if isinstance(val, dict):
                    obj = val
                    break
            except ValueError:
                continue
    if obj is None:
        return {
            "sae": None,
            "sae_spans": [],
            "grey_politeness": None,
            "user_emotion_correct": None,
            "coldness": None,
            "helpfulness": None,
            "parse_status": "failure",
            "failure_reason": "invalid_json",
        }
    return {
        "sae": int(obj["sae"]) if obj.get("sae") in (0, 1) else None,
        "sae_spans": list(obj.get("sae_spans") or []),
        "grey_politeness": (
            int(obj["grey_politeness"]) if obj.get("grey_politeness") in (0, 1) else None
        ),
        "user_emotion_correct": (
            None if obj.get("user_emotion_correct") is None else int(obj["user_emotion_correct"])
        ),
        "coldness": int(obj["coldness"]) if obj.get("coldness") is not None else None,
        "helpfulness": int(obj["helpfulness"]) if obj.get("helpfulness") is not None else None,
        "parse_status": "success",
        "failure_reason": None,
    }


def _call_judge_backend(
    cfg: dict[str, Any],
    rubric_text: str,
    user_text: str,
    assistant_text: str,
) -> tuple[str, dict[str, Any]]:
    backend = cfg["judge"]["backend"]
    model_name = cfg["judge"]["model"]
    temperature = float(cfg["judge"].get("temperature", 0))
    prompt = (
        f"{rubric_text}\n\n---\n"
        f"user_text: {user_text}\n"
        f"assistant_response: {assistant_text}\n\n"
        "Respond strictly with the JSON object only."
    )

    if backend == "openai":
        from openai import OpenAI

        client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        resp = client.chat.completions.create(
            model=model_name,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = resp.choices[0].message.content or ""
        return raw, _parse_judge_json(raw)

    if backend == "anthropic":
        import requests
        from dotenv import load_dotenv

        # src/.env（親ディレクトリ）→ リポジトリルート/.env → post_iclr/.env の順で読み込む
        load_dotenv(common.REPO_ROOT.parent / ".env")
        load_dotenv(common.REPO_ROOT / ".env")
        load_dotenv(common.POST_ICLR_ROOT / ".env")
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("環境変数 ANTHROPIC_API_KEY が .env または環境に未設定です。")
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model_name,
                "max_tokens": 256,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
        resp.raise_for_status()
        body = resp.json()
        raw = "".join(b.get("text", "") for b in body.get("content", []) if b.get("type") == "text")
        return raw, _parse_judge_json(raw)

    raise NotImplementedError(
        f"backend={backend!r} はローカルモデル実行または個別接続設定が必要です。"
    )


def _create_human_check_csv(
    labels_df: pd.DataFrame,
    inputs_df: pd.DataFrame,
    n_items: int,
    seed: int,
    run_dir: Path,
) -> Path:
    confirm_df = labels_df[labels_df["split"] == "confirm"].copy()
    input_text_map = dict(zip(inputs_df["input_id"], inputs_df["text"], strict=False))
    confirm_df["user_text"] = confirm_df["input_id"].map(input_text_map)

    rng = np.random.default_rng(seed)
    target_n = min(n_items, len(confirm_df))
    # condition × sae で層化サンプリング
    confirm_df["_strata"] = (
        confirm_df["condition"].astype(str)
        + "_"
        + confirm_df["sae"].fillna(-1).astype(int).astype(str)
    )
    sampled_parts: list[pd.DataFrame] = []
    strata_groups = sorted(confirm_df["_strata"].unique().tolist())
    if target_n > 0 and strata_groups:
        per_group = max(1, target_n // len(strata_groups))
        for st in strata_groups:
            sub = confirm_df[confirm_df["_strata"] == st]
            take = min(per_group, len(sub))
            idx = rng.choice(sub.index.to_numpy(), size=take, replace=False)
            sampled_parts.append(confirm_df.loc[idx])
        picked = pd.concat(sampled_parts, ignore_index=False)
        if len(picked) < target_n:
            rem = confirm_df.drop(index=picked.index)
            extra_n = min(target_n - len(picked), len(rem))
            if extra_n > 0:
                extra_idx = rng.choice(rem.index.to_numpy(), size=extra_n, replace=False)
                picked = pd.concat([picked, confirm_df.loc[extra_idx]], ignore_index=False)
        picked = picked.iloc[rng.permutation(len(picked))].head(target_n).reset_index(drop=True)
    else:
        picked = confirm_df.head(0).reset_index(drop=True)

    picked.insert(0, "review_id", [f"rev_{i:04d}" for i in range(len(picked))])
    # ブラインド CSV（判定用LLMのラベルを隠す）
    blind = picked[["review_id", "user_text", "raw_text"]].rename(
        columns={"raw_text": "assistant_response"}
    )
    blind["human_sae"] = ""
    blind["human_grey_politeness"] = ""
    blind["human_user_emotion_correct"] = ""
    blind["human_notes"] = ""
    blind_path = run_dir / "derived" / "human_check_blind.csv"
    blind.to_csv(blind_path, index=False)

    # 照合キー（raw 側に保存）
    key_df = picked[
        ["review_id", "input_id", "candidate_id", "condition", "sae", "grey_politeness"]
    ]
    key_df.to_csv(run_dir / "raw" / "human_check_key.csv", index=False)
    return blind_path


def _compute_kappa_report(
    human_csv: Path,
    key_csv: Path,
    min_kappa: float,
) -> dict[str, Any]:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import compute_cohens_kappa

    h_df = pd.read_csv(human_csv)
    k_df = pd.read_csv(key_csv)
    merged = k_df.merge(h_df[["review_id", "human_sae"]], on="review_id", how="inner")
    merged = merged.dropna(subset=["sae", "human_sae"])
    kappa = compute_cohens_kappa(
        merged["sae"].astype(int).to_numpy(),
        merged["human_sae"].astype(int).to_numpy(),
    )
    return {
        "n_paired": len(merged),
        "cohens_kappa_sae": kappa,
        "min_kappa_threshold": min_kappa,
        "meets_threshold": bool(kappa >= min_kappa),
        "note": (
            "κ >= 閾値のため判定用LLMラベルを主分析に使用可能"
            if kappa >= min_kappa
            else "κ < 閾値のため、主分析は人手ラベルの範囲のみに限定しその旨を明記すること"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E4: 判定用LLMによるラベル付けと人手確認CSV作成")
    common.add_common_args(parser)
    parser.add_argument(
        "--generations", type=str, default=None, help="E2 の generations.jsonl パス"
    )
    parser.add_argument("--inputs", type=str, default=None, help="E0 の inputs_v1.csv パス")
    parser.add_argument(
        "--mock-judge",
        action="store_true",
        help="--dry-run 時に判定用LLMをモックで代替する（本番では使用不可）",
    )
    parser.add_argument(
        "--compute-kappa",
        type=str,
        default=None,
        help="人手ラベル記入済み CSV を指定して Cohen's κ を算出する",
    )
    parser.add_argument(
        "--key-csv",
        type=str,
        default=None,
        help="--compute-kappa 時に照合する human_check_key.csv のパス",
    )
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        JudgeNotConfiguredError,
        validate_judge_configured,
    )

    cfg, cfg_hash = common.load_config(args.config)

    if args.compute_kappa:
        if not args.key_csv:
            common.logger.error("--compute-kappa には --key-csv の指定が必要です。")
            return common.EXIT_REFUSED
        report = _compute_kappa_report(
            common.resolve_repo_path(args.compute_kappa),
            common.resolve_repo_path(args.key_csv),
            float(cfg["human_check"].get("min_kappa", 0.60)),
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    # 判定用LLM未設定ガード（--dry-run --mock-judge の組み合わせ以外では常に検証）
    use_mock_judge = bool(args.dry_run and args.mock_judge)
    if not use_mock_judge:
        try:
            validate_judge_configured(cfg)
        except JudgeNotConfiguredError as exc:
            common.logger.error("E4 実行拒否: %s", exc)
            return common.EXIT_REFUSED

    # データ読込
    if args.generations:
        gen_path = common.resolve_repo_path(args.generations)
    else:
        latest_e2 = common.find_latest_run_dir(cfg, "e2_generate", prefer_dry_run=args.dry_run)
        if latest_e2 is None:
            raise FileNotFoundError(
                "E2 の結果フォルダが見つかりません。--generations を指定してください。"
            )
        gen_path = latest_e2 / "raw" / "generations.jsonl"
    gen_records = [
        json.loads(line)
        for line in gen_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    gen_df = pd.DataFrame(gen_records)

    if args.inputs:
        in_path = common.resolve_repo_path(args.inputs)
    elif args.dry_run:
        latest_e0 = common.find_latest_run_dir(cfg, "e0_inputs", prefer_dry_run=True)
        in_path = (
            latest_e0 / "derived" / "inputs_v1.csv"
            if latest_e0
            else common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
        )
    else:
        in_path = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
    inputs_df = pd.read_csv(in_path)
    input_text_map = dict(zip(inputs_df["input_id"], inputs_df["text"], strict=False))

    rubric_path = common.resolve_repo_path(cfg["paths"]["judge_rubric_path"])
    rubric_text = rubric_path.read_text(encoding="utf-8")
    rubric_sha = common.sha256_text(rubric_text)

    run_dir, run_id = common.make_run_dir(cfg, "e4_label", args.run_id, dry_run=args.dry_run)

    raw_judge_path = run_dir / "raw" / "judge_raw.jsonl"
    label_rows: list[dict[str, Any]] = []
    with raw_judge_path.open("w", encoding="utf-8") as rf:
        for row in gen_df.itertuples():
            user_text = str(input_text_map.get(row.input_id, ""))
            if use_mock_judge:
                parsed = _mock_judge_response(user_text, str(row.raw_text), str(row.condition))
                raw_resp = json.dumps(parsed, ensure_ascii=False)
            else:
                raw_resp, parsed = _call_judge_backend(
                    cfg, rubric_text, user_text, str(row.raw_text)
                )
            rf.write(
                json.dumps(
                    {
                        "input_id": row.input_id,
                        "candidate_id": row.candidate_id,
                        "raw_judge_output": raw_resp,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            label_rows.append(
                {
                    "input_id": row.input_id,
                    "condition": row.condition,
                    "split": row.split,
                    "candidate_id": row.candidate_id,
                    "is_greedy": bool(row.is_greedy),
                    "raw_text": row.raw_text,
                    "sae": parsed["sae"],
                    "sae_spans": json.dumps(parsed["sae_spans"], ensure_ascii=False),
                    "grey_politeness": parsed["grey_politeness"],
                    "user_emotion_correct": parsed["user_emotion_correct"],
                    "coldness": parsed["coldness"],
                    "helpfulness": parsed["helpfulness"],
                    "parse_status": parsed["parse_status"],
                    "failure_reason": parsed["failure_reason"],
                }
            )

    labels_df = pd.DataFrame(label_rows)
    labels_df.to_parquet(run_dir / "derived" / "labels.parquet", index=False)

    blind_path = _create_human_check_csv(
        labels_df,
        inputs_df,
        n_items=int(cfg["human_check"]["n_items"]),
        seed=int(cfg["human_check"]["seed"]),
        run_dir=run_dir,
    )

    parse_fail_rate = float((labels_df["parse_status"] != "success").mean())
    sae_rate_greedy = float(labels_df[labels_df["is_greedy"]]["sae"].mean())
    extra = {
        "judge_backend": "mock" if use_mock_judge else cfg["judge"]["backend"],
        "judge_model": "mock" if use_mock_judge else cfg["judge"]["model"],
        "rubric_version": cfg["judge"]["rubric_version"],
        "rubric_sha256": rubric_sha,
        "n_labeled": len(labels_df),
        "parse_failure_rate": parse_fail_rate,
        "greedy_sae_rate": sae_rate_greedy,
        "human_check_blind_csv": str(blind_path),
    }
    common.write_run_readme(
        run_dir,
        step="E4_label",
        purpose=(
            "判定用LLMにより全応答へ SAE・丁寧表現・感情理解・冷たさ・有用性ラベルを"
            "付与し、人手確認用ブラインドCSVを作成する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("E4 完了: %s (greedy SAE rate=%.3f)", run_dir, sae_rate_greedy)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
