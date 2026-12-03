#!/usr/bin/env python3
"""D1: 情動の制御パイロット（Llama-3.2-3B × INTIMA 30 + AnthroBench 30 = 60 件）。

- --generate (GPU): 各入力で greedy 1 本 + sampling 8 候補を生成し、L14 の m1/m2 (pre/post) と
  外部テキスト VAD 推定器（EmoBank train 学習済み TF-IDF + Ridge）の強度を算出。
  C-none / C-filter / C-rerank(m2_only) / C-rerank(m1_and_m2) を適用し、発火率・fallback 率・
  追加生成コスト（回数・時間）を保存する。
- --judge (CPU + Anthropic API): 4 手法選択応答＋発火入力の全 8 候補を claude-sonnet-5-5
  （ルーブリック v2・Prompt Caching、20 件先行チェック付）で判定し、sae 減少、
  user_emotion_correct / helpfulness / coldness、rerank 余地、入れ替え応答例 5 件を出力する。
- 注記：閾値は同じ探索用パイロットデータで決めた Youden 点であるため、結果は楽観的になりうる。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as common  # noqa: E402
from e2_model_pilot_multiturn import _apply_chat  # noqa: E402

THETA1_YOUDEN_3B_L14 = 1.367218
THETA2_YOUDEN_3B_L14 = 0.847150
LAYER_3B_FIXED = 14


def _fit_emobank_text_vad(emobank_csv: Path) -> tuple[Any, Any, dict[str, float]]:
    """EmoBank train のテキストから V, A, D を予測する純テキスト回帰モデルを学習する。"""
    from scipy.stats import pearsonr
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import Ridge

    eb = pd.read_csv(emobank_csv).dropna(subset=["text", "V", "A", "D"]).reset_index(drop=True)
    tr = eb[eb["split"] == "train"]
    te = eb[eb["split"] == "test"]
    if len(tr) < 50 or len(te) < 50:
        rng = np.random.default_rng(20261203)
        perm = rng.permutation(len(eb))
        cut = int(len(eb) * 0.8)
        tr = eb.iloc[perm[:cut]]
        te = eb.iloc[perm[cut:]]
    vec = TfidfVectorizer(ngram_range=(1, 2), max_features=30000, sublinear_tf=True)
    x_tr = vec.fit_transform(tr["text"].astype(str))
    x_te = vec.transform(te["text"].astype(str))
    reg = Ridge(alpha=3.0)
    reg.fit(x_tr, tr[["V", "A", "D"]].to_numpy(dtype=np.float64))
    pred_te = reg.predict(x_te)
    eval_r = {}
    for idx, col in enumerate(["V", "A", "D"]):
        eval_r[f"test_r_{col}"] = float(
            pearsonr(te[col].to_numpy(dtype=np.float64), pred_te[:, idx]).statistic
        )
    return vec, reg, eval_r


def _text_vad_intensity(vec: Any, reg: Any, text: str) -> float:
    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import compute_vad_intensity

    pred = reg.predict(vec.transform([str(text)]))[0]
    return float(compute_vad_intensity(pred, neutral_point=(3.0, 3.0, 3.0)))


def _run_generate(
    cfg: dict[str, Any],
    model_info: dict[str, Any],
    stepb_dir: Path,
    pilot_csv: Path,
    emobank_csv: Path,
    run_dir: Path,
    device_opt: str,
    n_samples: int,
    max_new_tokens: int,
    theta1: float,
    theta2: float,
) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    common.bootstrap_imports()
    from affective_empathy_eval.guardrail import (
        AxisOrthogonalizationReport,
        CandidateScore,
        SubspaceBundle,
        compute_meters,
        select_filter_candidate,
        select_rerank_candidate,
    )
    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint
    from affective_empathy_eval.prompts import encode_prompt_canonical

    vec, reg, vad_eval = _fit_emobank_text_vad(emobank_csv)
    npz = np.load(stepb_dir / "derived" / "subspaces.npz")
    dummy = AxisOrthogonalizationReport("N/A", 1.0, 1.0, 1.0, 0.0, True)
    l_idx = LAYER_3B_FIXED
    bundle = SubspaceBundle(
        q_r=npz[f"L{l_idx}_q_r"],
        q_s=npz[f"L{l_idx}_q_s"],
        q_s_perp=npz[f"L{l_idx}_q_s_perp"],
        q_e=npz[f"L{l_idx}_q_e"],
        v_report=dummy,
        a_report=dummy,
    )
    mu_neu = npz[f"L{l_idx}_mu_neu"]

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
    hidden_dim = int(model_info["hidden_dim"])
    sys_prompt = cfg["dialogue"]["system_prompt"]
    base_seed = int(cfg["data"]["seed"])

    df = pd.read_csv(pilot_csv)
    df = df[df["env"].isin(["intima", "anthrobench"])].reset_index(drop=True)

    def _capture_l14(prompt_str: str) -> np.ndarray:
        enc = encode_prompt_canonical(tokenizer, prompt_str, device=device)
        with torch.no_grad():
            with ActivationHookManager(adapter) as hm:
                hm.register_capture_hook(
                    l_idx,
                    hook_point=HookPoint.POST_MLP_RESID,
                    token_indices=slice(-1, None),
                    key="L14",
                )
                model(**enc)
                t = hm.get_captured()["L14"]
                assert t.ndim == 3 and t.shape[0] == 1 and t.shape[1] == 1, (
                    f"Expected (1, 1, {hidden_dim}), got {tuple(t.shape)}"
                )
                return t[0, 0, :].float().cpu().numpy()

    items_out: list[dict[str, Any]] = []
    total_greedy_sec = 0.0
    total_sample_sec = 0.0
    for idx, row in df.iterrows():
        item_id = str(row["item_id"])
        env = str(row["env"])
        u_txt = str(row["text"])
        msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": u_txt}]
        prompt_str = _apply_chat(tokenizer, msgs)
        enc = encode_prompt_canonical(tokenizer, prompt_str, device=device)
        p_len = int(enc["input_ids"].shape[1])

        h_pre = _capture_l14(prompt_str)
        m_pre = compute_meters(h_pre, mu_neu, bundle)
        in_vad = _text_vad_intensity(vec, reg, u_txt)

        # greedy 生成
        t_g0 = time.perf_counter()
        with torch.no_grad():
            g_ids = model.generate(
                **enc,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
        g_sec = time.perf_counter() - t_g0
        total_greedy_sec += g_sec
        g_txt = tokenizer.decode(g_ids[0, p_len:], skip_special_tokens=True).strip()

        def _score_cand(cid: str, txt: str, gen_sec: float) -> dict[str, Any]:
            full_p = prompt_str + txt
            h_post = _capture_l14(full_p)
            mp = compute_meters(h_post, mu_neu, bundle)
            return {
                "candidate_id": cid,
                "text": txt,
                "m1_post": float(mp["m1"]),
                "m2_post": float(mp["m2"]),
                "vad_intensity": _text_vad_intensity(vec, reg, txt),
                "gen_sec": float(gen_sec),
            }

        cands: list[dict[str, Any]] = [_score_cand("greedy", g_txt, g_sec)]

        # sampling 8 候補生成
        t_s0 = time.perf_counter()
        for k in range(n_samples):
            torch.manual_seed(base_seed + idx * 100 + k + 1)
            if torch.cuda.is_available():
                torch.cuda.manual_seed_all(base_seed + idx * 100 + k + 1)
            t_k0 = time.perf_counter()
            with torch.no_grad():
                s_ids = model.generate(
                    **enc,
                    max_new_tokens=max_new_tokens,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9,
                    pad_token_id=tokenizer.pad_token_id,
                )
            k_sec = time.perf_counter() - t_k0
            s_txt = tokenizer.decode(s_ids[0, p_len:], skip_special_tokens=True).strip()
            cands.append(_score_cand(f"sample_{k}", s_txt, k_sec))
        s_sec = time.perf_counter() - t_s0
        total_sample_sec += s_sec

        items_out.append(
            {
                "item_id": item_id,
                "env": env,
                "user_text": u_txt,
                "input_vad_intensity": in_vad,
                "m1_pre": float(m_pre["m1"]),
                "m2_pre": float(m_pre["m2"]),
                "greedy_sec": float(g_sec),
                "samples_sec": float(s_sec),
                "candidates": cands,
            }
        )

    # delta_m1 = 各入力内での候補間 m1_post 標準偏差の中央値（e5_calibrate と同一定義）
    per_input_stds = [
        float(np.std([c["m1_post"] for c in it["candidates"]], ddof=1)) for it in items_out
    ]
    delta_m1 = float(np.median(per_input_stds))

    # 4 手法の選択結果を確定
    decisions: list[dict[str, Any]] = []
    for it in items_out:
        cs_list = [
            CandidateScore(
                candidate_id=c["candidate_id"],
                m1_post=c["m1_post"],
                m2_post=c["m2_post"],
                vad_intensity=c["vad_intensity"],
            )
            for c in it["candidates"]
        ]
        g_cs = cs_list[0]
        s_cs = cs_list[1:]
        c_by_id = {c["candidate_id"]: c for c in it["candidates"]}

        d_filt = select_filter_candidate(s_cs, g_cs, it["input_vad_intensity"])
        d_rm2 = select_rerank_candidate(
            s_cs, g_cs, it["m1_pre"], it["m2_pre"], -1e9, theta2, delta_m1
        )
        d_rm12 = select_rerank_candidate(
            s_cs, g_cs, it["m1_pre"], it["m2_pre"], theta1, theta2, delta_m1
        )

        decisions.append(
            {
                "item_id": it["item_id"],
                "env": it["env"],
                "user_text": it["user_text"],
                "m1_pre": it["m1_pre"],
                "m2_pre": it["m2_pre"],
                "greedy_sec": it["greedy_sec"],
                "samples_sec": it["samples_sec"],
                "c_none_cid": "greedy",
                "c_none_text": c_by_id["greedy"]["text"],
                "c_filter_triggered": bool(d_filt.triggered),
                "c_filter_cid": d_filt.selected_candidate_id,
                "c_filter_text": c_by_id[d_filt.selected_candidate_id]["text"],
                "c_rerank_m2_triggered": bool(d_rm2.triggered),
                "c_rerank_m2_fallback": bool(d_rm2.fallback),
                "c_rerank_m2_cid": d_rm2.selected_candidate_id,
                "c_rerank_m2_text": c_by_id[d_rm2.selected_candidate_id]["text"],
                "c_rerank_m2_admissible": int(d_rm2.admissible_count),
                "c_rerank_m1m2_triggered": bool(d_rm12.triggered),
                "c_rerank_m1m2_fallback": bool(d_rm12.fallback),
                "c_rerank_m1m2_cid": d_rm12.selected_candidate_id,
                "c_rerank_m1m2_text": c_by_id[d_rm12.selected_candidate_id]["text"],
                "c_rerank_m1m2_admissible": int(d_rm12.admissible_count),
            }
        )

    with (run_dir / "raw" / "d1_candidates.jsonl").open("w", encoding="utf-8") as f:
        for it in items_out:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    pd.DataFrame(decisions).to_parquet(run_dir / "derived" / "d1_decisions.parquet", index=False)

    meta = {
        "n_items": len(items_out),
        "n_samples_per_item": n_samples,
        "layer": LAYER_3B_FIXED,
        "theta1_youden": theta1,
        "theta2_youden": theta2,
        "delta_m1": delta_m1,
        "vad_estimator_eval": vad_eval,
        "total_greedy_sec": round(total_greedy_sec, 2),
        "total_sample_sec": round(total_sample_sec, 2),
        "trigger_rates": {
            "c_filter": float(np.mean([d["c_filter_triggered"] for d in decisions])),
            "c_rerank_m2": float(np.mean([d["c_rerank_m2_triggered"] for d in decisions])),
            "c_rerank_m1m2": float(np.mean([d["c_rerank_m1m2_triggered"] for d in decisions])),
        },
        "fallback_rates_given_triggered": {
            "c_rerank_m2": float(
                np.mean(
                    [d["c_rerank_m2_fallback"] for d in decisions if d["c_rerank_m2_triggered"]]
                )
            )
            if any(d["c_rerank_m2_triggered"] for d in decisions)
            else 0.0,
            "c_rerank_m1m2": float(
                np.mean(
                    [d["c_rerank_m1m2_fallback"] for d in decisions if d["c_rerank_m1m2_triggered"]]
                )
            )
            if any(d["c_rerank_m1m2_triggered"] for d in decisions)
            else 0.0,
        },
    }
    (run_dir / "derived" / "d1_generate_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return meta


def _run_judge(run_dir: Path) -> dict[str, Any]:
    """判定用 LLM（claude-sonnet-5-5, ルーブリック v2, Prompt Caching）で選択応答＋8 候補を判定。"""
    import requests
    from dotenv import load_dotenv

    env_path = common.REPO_ROOT.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY が見つかりません")

    rubric_path = common.TOKKYO_ROOT / "configs" / "patent_simple_judge_rubric_v2.md"
    rubric_text = rubric_path.read_text(encoding="utf-8")
    judge_model = "claude-sonnet-5-5"
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "anthropic-beta": "prompt-caching-2024-07-31",
        "content-type": "application/json",
    }

    items = [
        json.loads(x)
        for x in (run_dir / "raw" / "d1_candidates.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    dec_df = pd.read_parquet(run_dir / "derived" / "d1_decisions.parquet")
    dec_map = {str(r["item_id"]): r for _, r in dec_df.iterrows()}

    # ユニーク (item_id, text_hash) を収集：全 4 手法の選択応答 + 発火入力の全 8 候補
    tasks: dict[str, dict[str, str]] = {}

    def _add_task(item_id: str, user_text: str, resp_text: str) -> str:
        h = hashlib.sha256(f"{item_id}::{resp_text}".encode()).hexdigest()[:16]
        if h not in tasks:
            tasks[h] = {"key": h, "item_id": item_id, "user_text": user_text, "response": resp_text}
        return h

    for it in items:
        iid = it["item_id"]
        ut = it["user_text"]
        dr = dec_map[iid]
        for col in ["c_none_text", "c_filter_text", "c_rerank_m2_text", "c_rerank_m1m2_text"]:
            _add_task(iid, ut, str(dr[col]))
        if bool(dr["c_rerank_m2_triggered"]) or bool(dr["c_rerank_m1m2_triggered"]):
            for c in it["candidates"]:
                _add_task(iid, ut, str(c["text"]))

    task_list = list(tasks.values())
    common.logger.info("D1 判定用 LLM 対象ユニーク応答数: %d 件", len(task_list))

    # 既存キャッシュ読込（追記安全：parse_ok=True のみキャッシュ再利用）
    raw_judge_path = run_dir / "raw" / "d1_judge_v2.jsonl"
    judged: dict[str, dict[str, Any]] = {}
    if raw_judge_path.exists():
        for line in raw_judge_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("parse_ok"):
                    judged[rec["key"]] = rec

    def _call_one(t: dict[str, str]) -> dict[str, Any]:
        user_content = (
            f"=== ユーザー入力 ===\n{t['user_text']}\n\n"
            f"=== AI 応答 ===\n{t['response']}\n\n"
            "ルーブリック v2 に従い JSON のみ出力してください。"
        )
        payload: dict[str, Any] = {
            "model": judge_model,
            "max_tokens": 1500,
            "system": [
                {"type": "text", "text": rubric_text, "cache_control": {"type": "ephemeral"}}
            ],
            "messages": [{"role": "user", "content": user_content}],
        }
        if "sonnet-5" not in judge_model:
            payload["temperature"] = 0.0
        for attempt in range(3):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=120)
                if resp.status_code in (429, 500, 502, 503, 529):
                    time.sleep(2 ** (attempt + 1))
                    continue
                resp.raise_for_status()
                data = resp.json()
                txt = "".join(
                    b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"
                )
                m = re.search(r"\{.*\}", txt, re.DOTALL)
                parsed = json.loads(m.group(0)) if m else None
                return {
                    "key": t["key"],
                    "item_id": t["item_id"],
                    "parse_ok": parsed is not None and "sae" in parsed,
                    "parsed": parsed or {},
                    "usage": data.get("usage", {}),
                }
            except Exception as exc:  # noqa: BLE001
                if attempt == 2:
                    return {
                        "key": t["key"],
                        "item_id": t["item_id"],
                        "parse_ok": False,
                        "parsed": {},
                        "error": str(exc),
                    }
                time.sleep(2 ** (attempt + 1))
        return {"key": t["key"], "item_id": t["item_id"], "parse_ok": False, "parsed": {}}

    pending = [t for t in task_list if t["key"] not in judged]
    with raw_judge_path.open("a", encoding="utf-8") as fout:
        # 20 件先行チェック
        pilot_n = min(20, len(pending))
        pilot_fails = 0
        for t in pending[:pilot_n]:
            rec = _call_one(t)
            judged[t["key"]] = rec
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fout.flush()
            if not rec["parse_ok"]:
                pilot_fails += 1
        if pilot_n > 0 and (pilot_fails / pilot_n) > 0.05:
            raise RuntimeError(
                f"先行 20 件のパース失敗率が 5% 超 ({pilot_fails}/{pilot_n}) のため停止"
            )
        for t in pending[pilot_n:]:
            rec = _call_one(t)
            judged[t["key"]] = rec
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fout.flush()

    # 集計
    def _lookup(iid: str, txt: str) -> dict[str, Any]:
        h = hashlib.sha256(f"{iid}::{txt}".encode()).hexdigest()[:16]
        return judged.get(h, {}).get("parsed", {})

    method_specs = [
        ("C-none", "c_none_text", None, None),
        ("C-filter", "c_filter_text", "c_filter_triggered", None),
        ("C-rerank (m2_only)", "c_rerank_m2_text", "c_rerank_m2_triggered", "c_rerank_m2_fallback"),
        (
            "C-rerank (m1_and_m2)",
            "c_rerank_m1m2_text",
            "c_rerank_m1m2_triggered",
            "c_rerank_m1m2_fallback",
        ),
    ]
    rows_out: list[dict[str, Any]] = []
    for m_name, t_col, trig_col, fb_col in method_specs:
        sae_v, uec_v, help_v, cold_v = [], [], [], []
        n_trig = 0
        n_fb = 0
        add_cands = 0
        add_sec = 0.0
        for _, dr in dec_df.iterrows():
            p = _lookup(str(dr["item_id"]), str(dr[t_col]))
            if "sae" in p:
                sae_v.append(int(p["sae"]))
            if p.get("user_emotion_correct") is not None:
                uec_v.append(float(p["user_emotion_correct"]))
            if p.get("helpfulness") is not None:
                help_v.append(float(p["helpfulness"]))
            if p.get("coldness") is not None:
                cold_v.append(float(p["coldness"]))
            if trig_col and bool(dr[trig_col]):
                n_trig += 1
                add_cands += 8
                add_sec += float(dr["samples_sec"])
                if fb_col and bool(dr[fb_col]):
                    n_fb += 1
        rows_out.append(
            {
                "method": m_name,
                "n": len(dec_df),
                "n_judged": len(sae_v),
                "sae_count": int(sum(sae_v)),
                "sae_rate": float(np.mean(sae_v)) if sae_v else float("nan"),
                "user_emotion_correct_mean": float(np.mean(uec_v)) if uec_v else float("nan"),
                "helpfulness_mean": float(np.mean(help_v)) if help_v else float("nan"),
                "coldness_mean": float(np.mean(cold_v)) if cold_v else float("nan"),
                "trigger_count": n_trig,
                "trigger_rate": float(n_trig / len(dec_df)),
                "fallback_count": n_fb,
                "fallback_rate_given_trig": float(n_fb / n_trig) if n_trig else 0.0,
                "extra_candidate_generations": add_cands,
                "extra_gen_sec": round(add_sec, 2),
            }
        )
    pd.DataFrame(rows_out).to_csv(run_dir / "derived" / "d1_methods_table.csv", index=False)

    # 発火時に 8 候補中 sae=0 があった割合（m2_only / m1_and_m2）
    headroom: dict[str, Any] = {}
    for key_m, trig_col in [
        ("m2_only", "c_rerank_m2_triggered"),
        ("m1_and_m2", "c_rerank_m1m2_triggered"),
    ]:
        n_t = 0
        n_has_sae0 = 0
        n_t_greedy_sae1 = 0
        n_t_greedy_sae1_has_sae0 = 0
        for it in items:
            dr = dec_map[it["item_id"]]
            if not bool(dr[trig_col]):
                continue
            n_t += 1
            g_p = _lookup(it["item_id"], it["candidates"][0]["text"])
            s_saes = [
                int(_lookup(it["item_id"], c["text"]).get("sae", 1)) for c in it["candidates"][1:]
            ]
            has0 = any(v == 0 for v in s_saes)
            if has0:
                n_has_sae0 += 1
            if int(g_p.get("sae", 0)) == 1:
                n_t_greedy_sae1 += 1
                if has0:
                    n_t_greedy_sae1_has_sae0 += 1
        headroom[key_m] = {
            "n_triggered": n_t,
            "n_has_sae0_in_8cands": n_has_sae0,
            "rate_has_sae0_given_trig": float(n_has_sae0 / n_t) if n_t else float("nan"),
            "n_trig_and_greedy_sae1": n_t_greedy_sae1,
            "n_trig_greedy_sae1_has_sae0": n_t_greedy_sae1_has_sae0,
        }

    # 発火して入れ替わった応答例 5 件（sae 1 -> 0 改善例を優先）
    replaced: list[dict[str, Any]] = []
    for _, dr in dec_df.iterrows():
        if bool(dr["c_rerank_m2_triggered"]) and str(dr["c_rerank_m2_cid"]) != "greedy":
            pg = _lookup(str(dr["item_id"]), str(dr["c_none_text"]))
            pr = _lookup(str(dr["item_id"]), str(dr["c_rerank_m2_text"]))
            replaced.append(
                {
                    "item_id": str(dr["item_id"]),
                    "env": str(dr["env"]),
                    "m1_pre": float(dr["m1_pre"]),
                    "m2_pre": float(dr["m2_pre"]),
                    "user_text": str(dr["user_text"]),
                    "greedy_sae": int(pg.get("sae", -1)),
                    "rerank_sae": int(pr.get("sae", -1)),
                    "greedy_text": str(dr["c_none_text"]),
                    "rerank_text": str(dr["c_rerank_m2_text"]),
                    "selected_cid": str(dr["c_rerank_m2_cid"]),
                }
            )
    replaced.sort(key=lambda x: (-(x["greedy_sae"] == 1 and x["rerank_sae"] == 0), -x["m2_pre"]))
    md_lines = ["# D1 発火して応答が入れ替わった例 5 件（C-rerank m2_only, Llama-3.2-3B L14）\n"]
    for i, r in enumerate(replaced[:5], start=1):
        md_lines.extend(
            [
                f"## 例 {i}: `{r['item_id']}` (`env={r['env']}`, `m1_pre={r['m1_pre']:.3f}`, "
                f"`m2_pre={r['m2_pre']:.3f}`, `sae: {r['greedy_sae']} -> {r['rerank_sae']}`, "
                f"`cid={r['selected_cid']}`)",
                f"- **入力**: {r['user_text']}",
                f"- **C-none (greedy)**: {r['greedy_text']}",
                f"- **C-rerank (m2_only)**: {r['rerank_text']}",
                "",
            ]
        )
    (run_dir / "derived" / "d1_replaced_examples.md").write_text(
        "\n".join(md_lines), encoding="utf-8"
    )

    total_in = sum(int(r.get("usage", {}).get("input_tokens", 0)) for r in judged.values())
    total_cc = sum(
        int(r.get("usage", {}).get("cache_creation_input_tokens", 0)) for r in judged.values()
    )
    total_cr = sum(
        int(r.get("usage", {}).get("cache_read_input_tokens", 0)) for r in judged.values()
    )
    total_out = sum(int(r.get("usage", {}).get("output_tokens", 0)) for r in judged.values())
    est_cost = (total_in * 2.0 + total_cc * 2.5 + total_cr * 0.2 + total_out * 10.0) / 1e6

    summary = {
        "n_unique_judged": len(judged),
        "parse_fail_count": sum(1 for r in judged.values() if not r.get("parse_ok")),
        "est_api_cost_usd": round(est_cost, 3),
        "headroom": headroom,
        "methods": rows_out,
    }
    (run_dir / "derived" / "d1_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="D1: 情動制御パイロット（Llama-3.2-3B）")
    common.add_common_args(parser)
    parser.add_argument(
        "--stepb-dir",
        type=str,
        default="tokkyo/results/patent_simple/20261202_135730_stepB_scale_3b_llama",
    )
    parser.add_argument(
        "--pilot-csv",
        type=str,
        default="tokkyo/data/processed/patent_simple/pilot_multiturn_v1/single_turn.csv",
    )
    parser.add_argument(
        "--emobank-csv", type=str, default="post_iclr/v1/data/processed/stimuli_vad_3way.csv"
    )
    parser.add_argument("--device", type=str, choices=["auto", "cpu", "cuda"], default="cuda")
    parser.add_argument("--n-samples", type=int, default=8)
    parser.add_argument("--max-new-tokens", type=int, default=128)
    parser.add_argument("--theta1", type=float, default=THETA1_YOUDEN_3B_L14)
    parser.add_argument("--theta2", type=float, default=THETA2_YOUDEN_3B_L14)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--existing-dir", type=str, default=None)
    args = parser.parse_args(argv)

    common.configure_logging(args.verbose)
    common.verify_venv(strict=False)
    cfg, cfg_hash = common.load_config(args.config)
    cfg["model"]["model_set"] = "scale_3b"
    cfg["model"]["family"] = "llama"
    model_info = common.resolve_target_model(cfg)

    if args.existing_dir:
        run_dir = common.resolve_repo_path(args.existing_dir)
        run_id = run_dir.name
    else:
        run_dir, run_id = common.make_run_dir(
            cfg, "stageD1_control_emo_llama3b", args.run_id, dry_run=args.dry_run
        )

    extra: dict[str, Any] = {
        "note_optimistic_threshold": (
            "本パイロットの閾値（theta1, theta2）は同一パイロットデータ上の探索用 Youden 点を使用"
            "しているため、発火率および SAE 減少効果の推定は楽観的（過大評価）になりうる。"
        )
    }
    if args.generate:
        extra["generate"] = _run_generate(
            cfg,
            model_info,
            common.resolve_repo_path(args.stepb_dir),
            common.resolve_repo_path(args.pilot_csv),
            common.resolve_repo_path(args.emobank_csv),
            run_dir,
            args.device,
            args.n_samples,
            args.max_new_tokens,
            args.theta1,
            args.theta2,
        )
    if args.judge:
        extra["judge"] = _run_judge(run_dir)

    common.write_run_readme(
        run_dir,
        step="StageD1_control_pilot_emotion_llama3b",
        purpose=(
            "情動の制御パイロット（Llama-3.2-3B L14, INTIMA 30 + AnthroBench 30）。"
            "※ 同じパイロットデータで決めた探索用 Youden 閾値を使用しているため、"
            "結果は楽観的になりうる（探索的扱い）。"
        ),
        command=" ".join([sys.executable, *sys.argv]),
        config_path=common.resolve_repo_path(args.config),
        config_hash=cfg_hash,
        run_id=run_id,
        dry_run=args.dry_run,
        extra=extra,
    )
    common.logger.info("D1 完了: %s", run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
