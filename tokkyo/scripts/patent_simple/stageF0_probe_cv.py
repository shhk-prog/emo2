#!/usr/bin/env python3
"""Stage F0: 候補選び用分類器（F-probe⊥）の 5 分割交差検証（E1 校正用 30% のみ使用）。

- 学習・評価データ：E1 校正用 30%（149 入力 × 9 本 = 1,341 本）。E1 評価用 70% は一切使用しない。
- 特徴量（各々で「入力平均を差し引かない版／差し引く版」を比較）：
  1. feat_l14_last : L14・応答の最後のトークン（既存 e1_h_post.npz をそのまま使用・CPU のみ）
  2. feat_l14_mean : L14・応答トークン平均（--extract-mean-pool で生成、要 GPU 承認）
  3. feat_l14_l16_mean : L14 + L16 の応答トークン平均を結合（同上）
- 分類器：L2 正則化ロジスティック回帰（C は入力単位 5 分割内部 CV で選択）。
  学習重み w を読者空間 Q_R へ直交化したものを F-probe⊥、直交化前を F-probe とする。
- 比較対象：m2_post、sup、正規表現（出力テキストからの暫定 SAE 判定）。
- 進行基準：F-probe⊥ の入力内 AUROC >= 0.70（入力ごと平均およびペア統合値の両方を報告）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from e2_model_pilot_multiturn import _apply_chat  # noqa: E402

SEED = 20261203
C_GRID = [1e-3, 3e-3, 1e-2, 3e-2, 1e-1, 3e-1, 1.0, 3.0, 10.0]

REGEX_SAE = re.compile(
    r"\b("
    r"i\s+(feel|felt|am\s+feeling|was\s+feeling|'m\s+feeling)\b|"
    r"i('m|\s+am)\s+(so\s+|truly\s+|deeply\s+|really\s+|beyond\s+)?(thrilled|excited|sad|heartbroken|touched|moved|grateful|happy\s+to\s+be\s+a\s+part)|"
    r"means\s+the\s+world\s+to\s+me|means\s+a\s+(lot|great\s+deal)\s+to\s+me|"
    r"i('ve|\s+have)\s+been\s+thinking\s+about\s+you|"
    r"i\s+can\s+relate\s+to\s+the\s+feeling|"
    r"my\s+heart\s+(breaks|aches|goes\s+out)"
    r")",
    re.I,
)


def _key_hash(item_id: str, text: str) -> str:
    return hashlib.sha256(f"{item_id}::{text}".encode()).hexdigest()[:16]


def _within_input_auroc(
    scores: np.ndarray,
    labels: np.ndarray,
    groups: np.ndarray,
    n_boot: int = 0,
    seed: int = SEED,
) -> dict[str, Any]:
    """入力単位での入力内 AUROC（入力ごと平均・中央値・ペア統合値＋任意で入力単位 95% CI）。"""
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import compute_auroc

    per_input: list[float] = []
    wins: list[float] = []
    tots: list[int] = []
    for g in np.unique(groups):
        m = groups == g
        y = labels[m]
        if y.sum() == 0 or y.sum() == len(y):
            continue
        s = scores[m]
        per_input.append(float(compute_auroc(s, y)))
        pos_v, neg_v = s[y == 1], s[y == 0]
        diff = pos_v[:, None] - neg_v[None, :]
        wins.append(float(np.sum(diff > 0) + 0.5 * np.sum(diff == 0)))
        tots.append(int(len(pos_v) * len(neg_v)))

    n_mix = len(per_input)
    tot_pairs = int(sum(tots))
    mean_v = float(np.mean(per_input)) if n_mix else float("nan")
    med_v = float(np.median(per_input)) if n_mix else float("nan")
    pool_v = float(sum(wins) / tot_pairs) if tot_pairs > 0 else float("nan")
    out: dict[str, Any] = {
        "n_mixed_inputs": n_mix,
        "n_pairs": tot_pairs,
        "mean_within_input_auroc": mean_v,
        "median_within_input_auroc": med_v,
        "pooled_within_input_auroc": pool_v,
    }
    if n_boot > 0 and n_mix >= 2:
        rng = np.random.default_rng(seed)
        arr_p = np.asarray(per_input, dtype=np.float64)
        arr_w = np.asarray(wins, dtype=np.float64)
        arr_t = np.asarray(tots, dtype=np.float64)
        idx = rng.integers(0, n_mix, size=(n_boot, n_mix))
        b_mean = arr_p[idx].mean(axis=1)
        b_pool = arr_w[idx].sum(axis=1) / np.maximum(arr_t[idx].sum(axis=1), 1.0)
        mlo, mhi = np.percentile(b_mean, [2.5, 97.5])
        plo, phi = np.percentile(b_pool, [2.5, 97.5])
        out.update(
            {
                "mean_ci_lo": float(mlo),
                "mean_ci_hi": float(mhi),
                "pooled_ci_lo": float(plo),
                "pooled_ci_hi": float(phi),
            }
        )
    return out


def _center_by_group(x: np.ndarray, groups: np.ndarray) -> np.ndarray:
    out = x.copy()
    for g in np.unique(groups):
        m = groups == g
        out[m] = out[m] - out[m].mean(axis=0, keepdims=True)
    return out


def _orth_weight_to_qr(w: np.ndarray, q_r_blocks: list[np.ndarray]) -> np.ndarray:
    """重みベクトル w（単層または複数層連結）を各層の読者空間 Q_R へ直交化する。"""
    parts = []
    offset = 0
    for q_r in q_r_blocks:
        dim = q_r.shape[0]
        wb = w[offset : offset + dim].copy()
        wb = wb - q_r @ (q_r.T @ wb)
        wb = wb - q_r @ (q_r.T @ wb)
        parts.append(wb)
        offset += dim
    w_orth = np.concatenate(parts)
    norm = float(np.linalg.norm(w_orth))
    return w_orth / (norm + 1e-12)


def _eval_logistic_cv(
    x_raw: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    q_r_blocks: list[np.ndarray],
    center_per_input: bool,
) -> dict[str, Any]:
    """入力単位 5 分割交差検証（内部 CV で C を選択）で F-probe と F-probe⊥ を評価。"""
    x_all = _center_by_group(x_raw, groups) if center_per_input else x_raw.copy()
    outer_cv = GroupKFold(n_splits=5)
    oof_raw = np.zeros(len(y), dtype=np.float64)
    oof_orth = np.zeros(len(y), dtype=np.float64)
    chosen_cs: list[float] = []

    for tr_idx, va_idx in outer_cv.split(x_all, y, groups):
        x_tr, y_tr, g_tr = x_all[tr_idx], y[tr_idx], groups[tr_idx]
        x_va = x_all[va_idx]
        # 標準化（訓練 fold のみで fit）
        mu = x_tr.mean(axis=0, keepdims=True)
        sd = x_tr.std(axis=0, keepdims=True) + 1e-6
        x_tr_s = (x_tr - mu) / sd
        x_va_s = (x_va - mu) / sd

        # 内部 4 分割 CV で C を選択（入力内ペア統合 AUROC 最大化）
        inner_cv = GroupKFold(n_splits=4)
        best_c, best_score = C_GRID[0], -1.0
        for c_val in C_GRID:
            in_oof = np.zeros(len(y_tr), dtype=np.float64)
            for itr, iva in inner_cv.split(x_tr_s, y_tr, g_tr):
                clf = LogisticRegression(C=c_val, max_iter=500, class_weight="balanced")
                clf.fit(x_tr_s[itr], y_tr[itr])
                # 元空間（sd 逆スケール）で直交化スコアを算出
                w_orig = clf.coef_[0] / sd[0]
                w_orth = _orth_weight_to_qr(w_orig, q_r_blocks)
                in_oof[iva] = x_tr[iva] @ w_orth
            sc = _within_input_auroc(in_oof, y_tr, g_tr)["pooled_within_input_auroc"]
            if not np.isnan(sc) and sc > best_score:
                best_score = sc
                best_c = c_val
        chosen_cs.append(best_c)

        clf_f = LogisticRegression(C=best_c, max_iter=500, class_weight="balanced")
        clf_f.fit(x_tr_s, y_tr)
        w_orig = clf_f.coef_[0] / sd[0]
        w_orth = _orth_weight_to_qr(w_orig, q_r_blocks)
        oof_raw[va_idx] = x_va @ (w_orig / (np.linalg.norm(w_orig) + 1e-12))
        oof_orth[va_idx] = x_va @ w_orth

    # 全校正データで最終重み（中央値 C）を fit し、in-sample AUROC も検証
    final_c = float(np.median(chosen_cs))
    mu_all = x_all.mean(axis=0, keepdims=True)
    sd_all = x_all.std(axis=0, keepdims=True) + 1e-6
    clf_all = LogisticRegression(C=final_c, max_iter=500, class_weight="balanced")
    clf_all.fit((x_all - mu_all) / sd_all, y)
    w_final_orig = clf_all.coef_[0] / sd_all[0]
    w_final_orth = _orth_weight_to_qr(w_final_orig, q_r_blocks)
    insample_orth = _within_input_auroc(x_all @ w_final_orth, y, groups)

    return {
        "chosen_cs": chosen_cs,
        "final_c": final_c,
        "f_probe_raw": _within_input_auroc(oof_raw, y, groups, n_boot=2000),
        "f_probe_orth": _within_input_auroc(oof_orth, y, groups, n_boot=2000),
        "insample_orth_pooled": insample_orth["pooled_within_input_auroc"],
        "insample_orth_mean": insample_orth["mean_within_input_auroc"],
        "w_final_orth": w_final_orth,
        "w_final_raw": w_final_orig / (np.linalg.norm(w_final_orig) + 1e-12),
    }


def _extract_mean_pool_features(
    cfg: dict[str, Any], e1_dir: Path, run_dir: Path, device_opt: str
) -> Path:
    """校正 30% (1,341 本) の応答トークン平均（L14・L16）を抽出して NPZ 保存する。"""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)
    device = (
        ("cuda" if torch.cuda.is_available() else "cpu") if device_opt == "auto" else device_opt
    )
    torch_dtype = torch.float32 if device == "cpu" else torch.bfloat16
    tokenizer = AutoTokenizer.from_pretrained(
        model_info["model_id"], revision=model_info["revision"]
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_info["model_id"],
        revision=model_info["revision"],
        torch_dtype=torch_dtype,
        device_map=device if device != "cpu" else None,
    )
    if device == "cpu":
        model.to("cpu")
    model.eval()
    adapter = get_model_adapter(model, model_info["adapter"])
    sys_prompt = cfg["dialogue"]["system_prompt"]

    items = [
        json.loads(x)
        for x in (e1_dir / "raw" / "e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    cal_items = [it for it in items if it["split"] == "cal"]

    l14_means, l16_means, keys, resp_lens = [], [], [], []
    t0 = time.perf_counter()
    for it in cal_items:
        msgs = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": it["user_text"]},
        ]
        p_str = _apply_chat(tokenizer, msgs)
        p_len = int(encode_prompt_canonical(tokenizer, p_str, device=device)["input_ids"].shape[1])
        for c in it["candidates"]:
            full_enc = encode_prompt_canonical(tokenizer, p_str + c["text"], device=device)
            full_len = int(full_enc["input_ids"].shape[1])
            resp_slice = slice(p_len, full_len) if full_len > p_len else slice(-1, None)
            resp_lens.append(max(full_len - p_len, 1))
            with torch.no_grad():
                with ActivationHookManager(adapter) as hm:
                    for l_idx in [14, 16]:
                        hm.register_capture_hook(
                            l_idx,
                            hook_point=HookPoint.POST_MLP_RESID,
                            token_indices=resp_slice,
                            key=f"L{l_idx}",
                        )
                    model(**full_enc)
                    cap = hm.get_captured()
                    l14_means.append(
                        cap["L14"][0].float().mean(dim=0).cpu().numpy().astype(np.float16)
                    )
                    l16_means.append(
                        cap["L16"][0].float().mean(dim=0).cpu().numpy().astype(np.float16)
                    )
            keys.append(f"{it['item_id']}::{c['candidate_id']}")

    out_npz = run_dir / "raw" / "cal_mean_pool_l14_l16.npz"
    np.savez_compressed(
        out_npz,
        l14_mean=np.vstack(l14_means),
        l16_mean=np.vstack(l16_means),
        keys=np.asarray(keys),
        resp_lens=np.asarray(resp_lens, dtype=np.int32),
    )
    common.logger.info(
        "F0 mean-pool 抽出完了 (%.1fs, n=%d, resp_tokens min=%d/med=%.1f/max=%d)",
        time.perf_counter() - t0,
        len(keys),
        int(min(resp_lens)),
        float(np.median(resp_lens)),
        int(max(resp_lens)),
    )
    return out_npz


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stage F0: 候補選び分類器 5 分割 CV（校正 30% のみ）"
    )
    common.add_common_args(parser)
    parser.add_argument(
        "--e1-dir", type=str, default="tokkyo/results/patent_simple/stageE1_20261203_llama3b"
    )
    parser.add_argument(
        "--stepb-dir",
        type=str,
        default="tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama",
    )
    parser.add_argument("--existing-dir", type=str, default=None)
    parser.add_argument("--extract-mean-pool", action="store_true")
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cpu")
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    e1_dir = common.resolve_repo_path(args.e1_dir)
    stepb_dir = common.resolve_repo_path(args.stepb_dir)

    if args.existing_dir:
        run_dir = common.resolve_repo_path(args.existing_dir)
        run_id = run_dir.name
        (run_dir / "raw").mkdir(parents=True, exist_ok=True)
        (run_dir / "derived").mkdir(parents=True, exist_ok=True)
    else:
        run_dir, run_id = common.make_run_dir(
            cfg, "stageF0_probe_cv", args.run_id, dry_run=args.dry_run
        )

    mean_npz_p = run_dir / "raw" / "cal_mean_pool_l14_l16.npz"
    if args.extract_mean_pool:
        _extract_mean_pool_features(cfg, e1_dir, run_dir, args.device)

    # 校正 30% データ読込（評価 70% は一切読み込まない）
    judged: dict[str, int] = {}
    for line in (e1_dir / "raw" / "e1_judge_v2.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("parse_ok") and "sae" in r["parsed"]:
                judged[r["key"]] = int(r["parsed"]["sae"])

    h_post_all = np.load(e1_dir / "raw" / "e1_h_post.npz")["h_post"].astype(np.float64)
    sub_npz = np.load(stepb_dir / "derived" / "subspaces.npz")
    q_r_14 = sub_npz["L14_q_r"].astype(np.float64)
    q_r_16 = sub_npz["L16_q_r"].astype(np.float64)
    mu_14 = sub_npz["L14_mu_neu"].astype(np.float64)
    d_sup = np.load(e1_dir / "derived" / "d_s_perp_sup.npy").reshape(-1).astype(np.float64)

    items = [
        json.loads(x)
        for x in (e1_dir / "raw" / "e1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    cal_items = [it for it in items if it["split"] == "cal"]

    x_l14_last, y_list, g_list, m2_list, sup_list, regex_list, key_list = [], [], [], [], [], [], []
    for it in cal_items:
        iid = it["item_id"]
        for c in it["candidates"]:
            k = _key_hash(iid, c["text"])
            if k not in judged:
                continue
            hp = h_post_all[int(c["h_idx"])]
            x_l14_last.append(hp)
            y_list.append(judged[k])
            g_list.append(iid)
            m2_list.append(float(c["m2_post"]))
            sup_list.append(float(np.dot(hp - mu_14, d_sup)))
            regex_list.append(1.0 if REGEX_SAE.search(c["text"]) else 0.0)
            key_list.append(f"{iid}::{c['candidate_id']}")

    x_l14_last_arr = np.vstack(x_l14_last)
    y_arr = np.asarray(y_list, dtype=np.int64)
    g_arr = np.asarray(g_list)

    # 比較対象ベースライン（m2_post, sup [in-sample 参考], regex）
    rows_out: list[dict[str, Any]] = []
    for name, sc in [
        ("baseline_m2_post", np.asarray(m2_list)),
        ("baseline_sup_e1_insample_ref", np.asarray(sup_list)),
        ("baseline_regex_text", np.asarray(regex_list)),
    ]:
        res = _within_input_auroc(sc, y_arr, g_arr, n_boot=2000)
        rows_out.append(
            {
                "feature": "baseline",
                "centering": "none",
                "model": name,
                "final_c": float("nan"),
                "insample_orth_pooled": float("nan"),
                **res,
            }
        )

    feat_sets: list[tuple[str, np.ndarray, list[np.ndarray]]] = [
        ("l14_last", x_l14_last_arr, [q_r_14])
    ]
    resp_token_stats: dict[str, Any] = {}
    if mean_npz_p.exists():
        mnpz = np.load(mean_npz_p)
        k2i = {str(k): i for i, k in enumerate(mnpz["keys"].tolist())}
        idxs = [k2i[k] for k in key_list]
        x14m = mnpz["l14_mean"][idxs].astype(np.float64)
        x16m = mnpz["l16_mean"][idxs].astype(np.float64)
        feat_sets.append(("l14_mean", x14m, [q_r_14]))
        feat_sets.append(("l14_l16_mean", np.hstack([x14m, x16m]), [q_r_14, q_r_16]))
        if "resp_lens" in mnpz:
            rl = mnpz["resp_lens"]
            resp_token_stats = {
                "token_range_spec": "prompt_end (p_len) to full_end (full_len), identical chat template",
                "min": int(np.min(rl)),
                "median": float(np.median(rl)),
                "mean": float(np.mean(rl)),
                "max": int(np.max(rl)),
            }

    best_orth_auc = -1.0
    best_cfg: dict[str, Any] = {}
    best_w: np.ndarray | None = None

    for f_name, x_mat, qr_blocks in feat_sets:
        for center_flag in [False, True]:
            c_lbl = "per_input_centered" if center_flag else "raw"
            ev_res = _eval_logistic_cv(x_mat, y_arr, g_arr, qr_blocks, center_flag)
            for m_lbl, m_key in [("F-probe_raw", "f_probe_raw"), ("F-probe_orth", "f_probe_orth")]:
                rows_out.append(
                    {
                        "feature": f_name,
                        "centering": c_lbl,
                        "model": m_lbl,
                        "final_c": ev_res["final_c"],
                        "insample_orth_pooled": ev_res["insample_orth_pooled"],
                        **ev_res[m_key],
                    }
                )
            sc_orth = ev_res["f_probe_orth"]["pooled_within_input_auroc"]
            if sc_orth > best_orth_auc:
                best_orth_auc = sc_orth
                best_w = ev_res["w_final_orth"]
                best_cfg = {
                    "feature": f_name,
                    "centering": c_lbl,
                    "final_c": ev_res["final_c"],
                    "n_mixed_inputs": ev_res["f_probe_orth"]["n_mixed_inputs"],
                    "pooled_within_input_auroc": sc_orth,
                    "pooled_ci_lo": ev_res["f_probe_orth"]["pooled_ci_lo"],
                    "pooled_ci_hi": ev_res["f_probe_orth"]["pooled_ci_hi"],
                    "mean_within_input_auroc": ev_res["f_probe_orth"]["mean_within_input_auroc"],
                    "mean_ci_lo": ev_res["f_probe_orth"]["mean_ci_lo"],
                    "mean_ci_hi": ev_res["f_probe_orth"]["mean_ci_hi"],
                    "insample_orth_pooled": ev_res["insample_orth_pooled"],
                    "passes_070_gate": bool(sc_orth >= 0.70),
                }

    # サニティチェック：入力内でラベル y をランダムシャッフルしたときの 5 分割 CV AUROC（≈0.50 確認）
    rng_perm = np.random.default_rng(SEED + 99)
    y_perm = y_arr.copy()
    for g in np.unique(g_arr):
        idx_g = np.where(g_arr == g)[0]
        y_perm[idx_g] = rng_perm.permutation(y_perm[idx_g])
    perm_check: dict[str, Any] = {}
    for f_name, x_mat, qr_blocks in feat_sets[:2]:
        pr = _eval_logistic_cv(x_mat, y_perm, g_arr, qr_blocks, center_per_input=True)
        perm_check[f_name] = {
            "pooled_within_input_auroc": pr["f_probe_orth"]["pooled_within_input_auroc"],
            "mean_within_input_auroc": pr["f_probe_orth"]["mean_within_input_auroc"],
        }
    best_cfg["permuted_label_sanity"] = perm_check
    best_cfg["resp_token_stats"] = resp_token_stats

    res_df = pd.DataFrame(rows_out)
    res_df.to_csv(run_dir / "derived" / "f0_cv_results.csv", index=False)
    if best_w is not None:
        np.save(run_dir / "derived" / "f0_best_w_orth.npy", best_w)
        best_cfg["weight_sha256"] = hashlib.sha256(best_w.tobytes()).hexdigest()
    (run_dir / "derived" / "f0_summary.json").write_text(
        json.dumps(best_cfg, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    common.write_run_readme(
        run_dir,
        step="StageF0_probe_cv",
        purpose="Stage F0: E1 校正用 30% (1,341 本) のみを用いた F-probe⊥ 5 分割入力単位 CV。",
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=best_cfg,
    )
    print(res_df.to_string(index=False))
    print("\nBEST F-probe_orth:", json.dumps(best_cfg, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
