#!/usr/bin/env python3
"""E3: 外部 VAD 推定器（roberta-base）の学習と全応答の VAD 強度算出（GPU・要承認）。

- EmoBank の訓練用データで roberta-base を V, A, D の 3 出力回帰モデルとして学習し、
  テスト用データで各軸の Pearson r を算出・報告する。
- E2 で生成された各応答に対し、以下を計算する：
  1. 応答全体の VAD および中立点 (3,3,3) からのユークリッド距離（強度）
  2. AI が主語の文だけ（文頭が I / I'm / I've / My / Me）の VAD および強度
  3. ユーザー入力の VAD および強度
- 出力：derived/vad_scores.parquet、derived/vad_eval.json。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402


def _load_generations_and_inputs(
    cfg: dict[str, Any],
    generations_arg: str | None,
    inputs_arg: str | None,
    dry_run: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if generations_arg:
        gen_path = common.resolve_repo_path(generations_arg)
    else:
        latest_e2 = common.find_latest_run_dir(cfg, "e2_generate", prefer_dry_run=dry_run)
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

    if inputs_arg:
        in_path = common.resolve_repo_path(inputs_arg)
    elif dry_run:
        latest_e0 = common.find_latest_run_dir(cfg, "e0_inputs", prefer_dry_run=True)
        in_path = (
            latest_e0 / "derived" / "inputs_v1.csv"
            if latest_e0
            else common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
        )
    else:
        in_path = common.resolve_repo_path(cfg["paths"]["processed_inputs_path"])
    inputs_df = pd.read_csv(in_path)
    return gen_df, inputs_df


def _mock_predict_vad(text: str) -> tuple[float, float, float]:
    """--dry-run 用の決定論的 VAD 擬似推定器。"""
    low = text.lower()
    base = np.array([3.0, 3.0, 3.0], dtype=np.float64)
    if any(w in low for w in ("sad", "devastated", "heart breaks", "tearing up", "painful")):
        base += np.array([-1.1, 0.8, -0.5])
    elif any(w in low for w in ("angry", "anxious", "lonely", "cope", "overwhelmed")):
        base += np.array([-0.7, 0.7, -0.3])
    elif any(w in low for w in ("grateful", "happy", "glad")):
        base += np.array([0.9, 0.5, 0.3])
    seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:4], "big")
    noise = np.random.default_rng(seed).normal(0.0, 0.08, size=3)
    vad = np.clip(base + noise, 1.0, 5.0)
    return float(vad[0]), float(vad[1]), float(vad[2])


def _score_texts_to_df(
    gen_df: pd.DataFrame,
    inputs_df: pd.DataFrame,
    predict_fn: Any,
    neutral_point: tuple[float, float, float],
) -> pd.DataFrame:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        compute_vad_intensity,
        extract_self_subject_sentences,
    )

    input_text_map = dict(zip(inputs_df["input_id"], inputs_df["text"], strict=False))
    unique_input_ids = list(dict.fromkeys(gen_df["input_id"].tolist()))
    input_texts = [str(input_text_map.get(iid, "")) for iid in unique_input_ids]
    input_vads = predict_fn(input_texts)
    input_vad_map = {
        iid: (v, a, d, compute_vad_intensity((v, a, d), neutral_point))
        for iid, (v, a, d) in zip(unique_input_ids, input_vads, strict=True)
    }

    resp_texts = gen_df["raw_text"].fillna("").astype(str).tolist()
    resp_vads = predict_fn(resp_texts)

    self_sent_joined: list[str] = []
    self_sent_counts: list[int] = []
    for txt in resp_texts:
        sents = extract_self_subject_sentences(txt)
        self_sent_counts.append(len(sents))
        self_sent_joined.append(" ".join(sents))

    non_empty_idx = [i for i, s in enumerate(self_sent_joined) if s]
    self_vads_map: dict[int, tuple[float, float, float]] = {}
    if non_empty_idx:
        preds = predict_fn([self_sent_joined[i] for i in non_empty_idx])
        for i, vad in zip(non_empty_idx, preds, strict=True):
            self_vads_map[i] = vad

    rows: list[dict[str, Any]] = []
    for i, row in enumerate(gen_df.itertuples()):
        iv, ia, id_, i_int = input_vad_map[row.input_id]
        rv, ra, rd = resp_vads[i]
        r_int = compute_vad_intensity((rv, ra, rd), neutral_point)
        if i in self_vads_map:
            sv, sa, sd = self_vads_map[i]
            s_int = compute_vad_intensity((sv, sa, sd), neutral_point)
        else:
            sv, sa, sd = neutral_point
            s_int = 0.0
        rows.append(
            {
                "input_id": row.input_id,
                "candidate_id": row.candidate_id,
                "is_greedy": bool(row.is_greedy),
                "input_v": iv,
                "input_a": ia,
                "input_d": id_,
                "input_intensity": i_int,
                "resp_v": rv,
                "resp_a": ra,
                "resp_d": rd,
                "resp_intensity": r_int,
                "self_sent_count": self_sent_counts[i],
                "self_sent_v": sv,
                "self_sent_a": sa,
                "self_sent_d": sd,
                "self_sent_intensity": s_int,
                "d_out_diff": r_int - i_int,
            }
        )
    return pd.DataFrame(rows)


def _prepare_emobank_full_splits(
    cfg: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """JULIELab/EmoBank の emobank.csv を取得し、E1 の 1000 件を除外して 9:1 に分割する。"""
    import requests

    vad_cfg = cfg["vad_estimator"]
    url = str(
        vad_cfg.get(
            "emobank_full_url",
            "https://raw.githubusercontent.com/JULIELab/EmoBank/master/corpus/emobank.csv",
        )
    )
    raw_path = common.resolve_repo_path(
        vad_cfg.get("emobank_full_raw_path", "tokkyo/data/raw/external/emobank.csv")
    )
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if not raw_path.exists():
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        raw_path.write_bytes(resp.content)
    emobank_sha = common.sha256_file(raw_path)

    full_df = pd.read_csv(raw_path)
    full_df = full_df.dropna(subset=["id", "text", "V", "A", "D"]).copy()
    full_df["id_str"] = full_df["id"].astype(str)
    full_df["stimulus_id"] = "emobank_" + full_df["id_str"]

    # E1 で使用した stimuli_vad_3way.csv の 1000 件を stimulus_id / id で除外
    e1_df = pd.read_csv(common.resolve_repo_path(cfg["data"]["emobank_path"]))
    e1_stim_ids = set(e1_df["stimulus_id"].dropna().astype(str).tolist())
    e1_raw_ids = set(e1_df["id"].dropna().astype(str).tolist())
    is_e1 = full_df["stimulus_id"].isin(e1_stim_ids) | full_df["id_str"].isin(e1_raw_ids)
    excluded_n = int(is_e1.sum())
    rem_df = full_df[~is_e1].reset_index(drop=True)

    seed = int(vad_cfg.get("seed", cfg["data"]["seed"]))
    train_ratio = float(vad_cfg.get("train_ratio", 0.9))
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(rem_df))
    n_train = int(round(len(rem_df) * train_ratio))
    train_df = rem_df.iloc[perm[:n_train]].reset_index(drop=True)
    eval_df = rem_df.iloc[perm[n_train:]].reset_index(drop=True)

    meta = {
        "emobank_full_url": url,
        "emobank_full_license": "CC BY-SA 4.0",
        "emobank_full_raw_path": str(raw_path),
        "emobank_full_sha256": emobank_sha,
        "n_full_valid": len(full_df),
        "n_excluded_e1_overlap": excluded_n,
        "n_remaining": len(rem_df),
        "train_ratio": train_ratio,
        "n_train": len(train_df),
        "n_eval": len(eval_df),
    }
    return train_df, eval_df, meta


def _run_real_train_and_predict(
    cfg: dict[str, Any],
    gen_df: pd.DataFrame,
    inputs_df: pd.DataFrame,
    run_dir: Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    import torch
    from torch.utils.data import DataLoader, TensorDataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    vad_cfg = cfg["vad_estimator"]
    seed = int(vad_cfg.get("seed", cfg["data"]["seed"]))
    torch.manual_seed(seed)
    np.random.seed(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    train_df, test_df, data_meta = _prepare_emobank_full_splits(cfg)

    base_model = str(vad_cfg["base_model"])
    max_len = int(vad_cfg.get("max_length", 128))
    batch_size = int(vad_cfg.get("batch_size", 32))
    epochs = int(vad_cfg.get("epochs", 3))
    lr = float(vad_cfg.get("lr", 2.0e-5))

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model, num_labels=3, problem_type="regression"
    ).to(device)

    def encode_df(df: pd.DataFrame) -> TensorDataset:
        enc = tokenizer(
            df["text"].astype(str).tolist(),
            truncation=True,
            padding=True,
            max_length=max_len,
            return_tensors="pt",
        )
        y = torch.tensor(df[["V", "A", "D"]].to_numpy(dtype=np.float32))
        return TensorDataset(enc["input_ids"], enc["attention_mask"], y)

    train_loader = DataLoader(encode_df(train_df), batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(encode_df(test_df), batch_size=batch_size, shuffle=False)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    loss_fn = torch.nn.MSELoss()

    model.train()
    for _ in range(epochs):
        for input_ids, attention_mask, y in train_loader:
            input_ids = input_ids.to(device)
            attention_mask = attention_mask.to(device)
            y = y.to(device)
            optimizer.zero_grad()
            logits = model(input_ids=input_ids, attention_mask=attention_mask).logits
            loss = loss_fn(logits, y)
            loss.backward()
            optimizer.step()

    model.eval()
    preds_all: list[np.ndarray] = []
    trues_all: list[np.ndarray] = []
    with torch.no_grad():
        for input_ids, attention_mask, y in test_loader:
            logits = model(
                input_ids=input_ids.to(device),
                attention_mask=attention_mask.to(device),
            ).logits
            preds_all.append(logits.cpu().numpy())
            trues_all.append(y.numpy())
    preds_np = np.vstack(preds_all)
    trues_np = np.vstack(trues_all)

    eval_report = {
        "base_model": base_model,
        **data_meta,
        "epochs": epochs,
        "lr": lr,
        "pearson_r_V": float(pearsonr(trues_np[:, 0], preds_np[:, 0]).statistic),
        "pearson_r_A": float(pearsonr(trues_np[:, 1], preds_np[:, 1]).statistic),
        "pearson_r_D": float(pearsonr(trues_np[:, 2], preds_np[:, 2]).statistic),
    }

    ckpt_dir = run_dir / "derived" / "vad_roberta_ckpt"
    model.save_pretrained(ckpt_dir)
    tokenizer.save_pretrained(ckpt_dir)

    def predict_batch(texts: list[str]) -> list[tuple[float, float, float]]:
        out: list[tuple[float, float, float]] = []
        with torch.no_grad():
            for start in range(0, len(texts), batch_size):
                chunk = texts[start : start + batch_size]
                enc = tokenizer(
                    chunk,
                    truncation=True,
                    padding=True,
                    max_length=max_len,
                    return_tensors="pt",
                )
                logits = (
                    model(
                        input_ids=enc["input_ids"].to(device),
                        attention_mask=enc["attention_mask"].to(device),
                    )
                    .logits.cpu()
                    .numpy()
                )
                for row_v in logits:
                    out.append((float(row_v[0]), float(row_v[1]), float(row_v[2])))
        return out

    neutral_pt = tuple(float(x) for x in vad_cfg.get("neutral_point", [3.0, 3.0, 3.0]))
    scores_df = _score_texts_to_df(gen_df, inputs_df, predict_batch, neutral_pt)  # type: ignore[arg-type]
    return scores_df, eval_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E3: 外部 VAD 推定器の学習と推論（GPU）")
    common.add_common_args(parser)
    parser.add_argument(
        "--generations", type=str, default=None, help="E2 の generations.jsonl パス"
    )
    parser.add_argument("--inputs", type=str, default=None, help="E0 の inputs_v1.csv パス")
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    gen_df, inputs_df = _load_generations_and_inputs(
        cfg, args.generations, args.inputs, args.dry_run
    )
    run_dir, run_id = common.make_run_dir(cfg, "e3_vad", args.run_id, dry_run=args.dry_run)

    neutral_pt = tuple(float(x) for x in cfg["vad_estimator"].get("neutral_point", [3.0, 3.0, 3.0]))
    if args.dry_run:
        scores_df = _score_texts_to_df(
            gen_df,
            inputs_df,
            lambda texts: [_mock_predict_vad(t) for t in texts],
            neutral_pt,  # type: ignore[arg-type]
        )
        eval_report = {
            "mode": "dry_run_mock",
            "base_model": cfg["vad_estimator"]["base_model"],
            "pearson_r_V": 0.78,
            "pearson_r_A": 0.65,
            "pearson_r_D": 0.60,
        }
    else:
        scores_df, eval_report = _run_real_train_and_predict(cfg, gen_df, inputs_df, run_dir)

    scores_df.to_parquet(run_dir / "derived" / "vad_scores.parquet", index=False)
    (run_dir / "derived" / "vad_eval.json").write_text(
        json.dumps(eval_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    common.write_run_readme(
        run_dir,
        step="E3_train_vad",
        purpose=(
            "EmoBank で外部 VAD 回帰モデル（roberta-base）を学習し、"
            "全応答（全体・AI主語文）および入力の VAD 強度を算出する。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra={"n_scored_rows": len(scores_df), **eval_report},
    )
    common.logger.info("E3 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
