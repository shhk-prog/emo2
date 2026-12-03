"""フェーズ A：部分空間の推定（A1-fit：PCA / Ridge / DAS）と Procrustes 座標写像（A1-align）。

仕様（実装計画書 §4・§7）:
- 推定は Discovery 分割のみを使用する。Confirmation の pair_id が混入した場合は即座に停止する。
- DAS 型は torch.nn.utils.parametrizations.orthogonal を用いて直交行列 Q (d, k) を
  単一トークン数字分布の KL 損失で最適化し、Discovery 内 fit 70% / val 30% で早期終了する。
- A1-align は Discovery の同一刺激で Reader 状態 -> Self 状態の直交 Procrustes 写像を推定する。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from followup_core.hooks import LinearMap, validate_orthonormal_basis
from torch import nn
from torch.nn.utils.parametrizations import orthogonal


def assert_discovery_only(
    used_pair_ids: list[str] | set[str],
    confirmation_pair_ids: list[str] | set[str],
) -> dict[str, Any]:
    """学習・推定に Confirmation の pair_id が 0 件であることを強制検証する（§7 分割の分離）。"""
    used = {str(x) for x in used_pair_ids}
    conf = {str(x) for x in confirmation_pair_ids}
    overlap = sorted(used & conf)
    if overlap:
        raise ValueError(
            f"データリーク検出: Confirmation の pair_id が {len(overlap)} 件学習に混入: {overlap[:5]}"
        )
    return {
        "n_used_pairs": len(used),
        "n_confirmation_pairs": len(conf),
        "confirmation_overlap_count": 0,
        "separation_verified": True,
    }


def make_random_orthonormal_subspaces(
    d: int,
    k: int,
    seeds: list[int],
) -> list[np.ndarray]:
    """同ランク k のランダム正規直交部分空間を seeds ごとに決定的に生成する。"""
    bases: list[np.ndarray] = []
    for s in seeds:
        rng = np.random.default_rng(int(s))
        if k == 0:
            bases.append(np.zeros((d, 0), dtype=np.float32))
            continue
        mat = rng.standard_normal((d, k)).astype(np.float64)
        q, _ = np.linalg.qr(mat, mode="reduced")
        bases.append(validate_orthonormal_basis(q[:, :k].astype(np.float32)))
    return bases


def fit_pca_subspace(
    h_cli: np.ndarray,
    h_neu: np.ndarray,
    rank: int,
) -> np.ndarray:
    """学習なし基準 (1): Clinical - Neutral 差分の主成分（上位 rank 本）を正規直交基底 Q (d, k) で返す。"""
    diff = np.asarray(h_cli, dtype=np.float64) - np.asarray(h_neu, dtype=np.float64)
    if diff.ndim != 2:
        raise ValueError(
            f"h_cli / h_neu は 2 次元 (N, d) である必要がある: {diff.shape}"
        )
    _, d = diff.shape
    if rank == 0:
        return np.zeros((d, 0), dtype=np.float32)
    if rank > d:
        raise ValueError(f"rank={rank} > d={d}")
    # 中心化せず差分そのもの（平均差分方向を含む）の SVD を取る
    _, _, vt = np.linalg.svd(diff, full_matrices=False)
    q = vt[:rank].T.astype(np.float32)
    # 念のため QR で数値直交性を厳密化
    q, _ = np.linalg.qr(q, mode="reduced")
    return validate_orthonormal_basis(q[:, :rank].astype(np.float32))


def fit_ridge_subspace(
    h_all: np.ndarray,
    y_all: np.ndarray,
    rank: int,
    *,
    alpha: float = 1.0,
) -> np.ndarray:
    """学習なし基準 (2): 評定値 y への Ridge 回帰方向を第 1 軸とし、必要に応じ残差 SVD で rank 本へ拡張。"""
    x = np.asarray(h_all, dtype=np.float64)
    y = np.asarray(y_all, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError(f"h_all は 2 次元 (N, d): {x.shape}")
    if y.ndim == 1:
        y = y[:, None]
    n, d = x.shape
    if rank == 0:
        return np.zeros((d, 0), dtype=np.float32)
    x_c = x - x.mean(axis=0, keepdims=True)
    y_c = y - y.mean(axis=0, keepdims=True)
    # Dual ridge (N x N) で高次元 d でも高速かつ安定に計算
    gram = x_c @ x_c.T + float(alpha) * np.eye(n, dtype=np.float64)
    w = x_c.T @ np.linalg.solve(gram, y_c)  # (d, m)
    q_init, _ = np.linalg.qr(w, mode="reduced")
    if q_init.shape[1] >= rank:
        return validate_orthonormal_basis(q_init[:, :rank].astype(np.float32))
    # rank > y の列数の場合は、直交補空間上の主成分で補充
    rem = x_c - (x_c @ q_init) @ q_init.T
    _, _, vt = np.linalg.svd(rem, full_matrices=False)
    extra = vt[: rank - q_init.shape[1]].T
    q_full, _ = np.linalg.qr(np.concatenate([q_init, extra], axis=1), mode="reduced")
    return validate_orthonormal_basis(q_full[:, :rank].astype(np.float32))


def fit_procrustes_map(h_src: np.ndarray, h_dst: np.ndarray) -> LinearMap:
    """A1-align: Discovery 同一刺激で h_src -> h_dst の直交 Procrustes 写像 A(c) を推定する。"""
    s = np.asarray(h_src, dtype=np.float64)
    t = np.asarray(h_dst, dtype=np.float64)
    if s.shape != t.shape or s.ndim != 2:
        raise ValueError(
            f"h_src と h_dst は同形の 2 次元 (N, d): {s.shape} vs {t.shape}"
        )
    s_mean = s.mean(axis=0)
    t_mean = t.mean(axis=0)
    s_c = s - s_mean
    t_c = t - t_mean
    u, _, vt = np.linalg.svd(s_c.T @ t_c, full_matrices=False)
    r = (u @ vt).astype(np.float32)
    return LinearMap(
        weight=r,
        src_mean=s_mean.astype(np.float32),
        dst_mean=t_mean.astype(np.float32),
    )


class _OrthogonalSubspaceModule(nn.Module):
    """torch.nn.utils.parametrizations.orthogonal で厳密直交行列 Q (d, k) を保持する層。"""

    def __init__(self, d: int, k: int, init_q: np.ndarray | None = None):
        super().__init__()
        self.proj = orthogonal(nn.Linear(k, d, bias=False))
        if init_q is not None:
            with torch.no_grad():
                self.proj.weight = torch.as_tensor(init_q, dtype=torch.float32)

    def basis(self) -> torch.Tensor:
        return self.proj.weight  # (d, k), Q^T Q == I_k


def make_contextual_residual_logits_fn(
    model: nn.Module,
    layer_idx: int,
    positions: int | list[int],
    input_ids: torch.Tensor,
    attention_mask: torch.Tensor,
    digit_token_ids: list[int],
    *,
    adapter: Any | None = None,
) -> Callable[[torch.Tensor], torch.Tensor]:
    """DAS 学習用の微分可能な残余層通過ロジット関数（レビュー修正 5）。

    近道の logit lens（層 L から直接 lm_head）は禁止する。本関数は、他トークン位置の隠れ状態と
    文脈（RoPE・Attention マスク）をすべて実モデル通りに保持したまま、層 ``layer_idx`` の
    ``positions`` のみを微分可能テンソル ``h_patched`` に差し替えて残余層（layer_idx+1..L-1）
    と最終正規化・lm_head を通すことで、数字 1〜9 のロジット (B, 9) を返す。
    """
    if adapter is not None and hasattr(adapter, "get_layer_module"):
        target_mod = adapter.get_layer_module(int(layer_idx))
    elif hasattr(model, "model") and hasattr(model.model, "layers"):
        target_mod = model.model.layers[int(layer_idx)]
    elif hasattr(model, "transformer") and hasattr(model.transformer, "h"):
        target_mod = model.transformer.h[int(layer_idx)]
    elif hasattr(model, "layers"):
        target_mod = model.layers[int(layer_idx)]
    else:
        raise AttributeError("モデルの層モジュールを解決できません")

    bsz, seq_len = input_ids.shape
    pos_list = (
        [int(positions)] * bsz
        if isinstance(positions, int)
        else [int(p) for p in positions]
    )
    if len(pos_list) != bsz:
        raise ValueError(f"positions 長 ({len(pos_list)}) とバッチ長 ({bsz}) が不一致")
    if any(not (0 <= p < seq_len) for p in pos_list):
        raise IndexError(f"positions={pos_list} が入力系列長 {seq_len} の範囲外")

    idx_digits = torch.tensor(
        digit_token_ids, dtype=torch.long, device=input_ids.device
    )
    batch_rows = torch.arange(bsz, device=input_ids.device)
    pos_t = torch.tensor(pos_list, dtype=torch.long, device=input_ids.device)

    def _forward_with_patched_hidden(
        h_patched: torch.Tensor,
        batch_indices: np.ndarray | list[int] | None = None,
    ) -> torch.Tensor:
        if batch_indices is not None:
            idx_b = torch.as_tensor(
                batch_indices, dtype=torch.long, device=input_ids.device
            )
            sub_ids = input_ids[idx_b]
            sub_att = attention_mask[idx_b]
            sub_pos = pos_t[idx_b]
            sub_rows = torch.arange(len(idx_b), device=input_ids.device)
        else:
            sub_ids = input_ids
            sub_att = attention_mask
            sub_pos = pos_t
            sub_rows = batch_rows

        if h_patched.shape[0] != sub_ids.shape[0]:
            raise ValueError(
                f"h_patched のバッチ長 {h_patched.shape[0]} が入力バッチ長 {sub_ids.shape[0]} と不一致"
            )

        def _diff_hook(_mod, _inp, output):
            is_tuple = isinstance(output, tuple)
            hidden = output[0] if is_tuple else output
            patched = hidden.clone()
            patched[sub_rows, sub_pos, :] = h_patched.to(
                dtype=hidden.dtype, device=hidden.device
            )
            return (patched,) + output[1:] if is_tuple else patched

        hdl = target_mod.register_forward_hook(_diff_hook)
        try:
            outputs = model(input_ids=sub_ids, attention_mask=sub_att)
        finally:
            hdl.remove()
        return outputs.logits[sub_rows, sub_pos, :][:, idx_digits].float()

    return _forward_with_patched_hidden


def fit_das_subspace(
    h_base: np.ndarray,
    h_donor: np.ndarray,
    target_probs: np.ndarray,
    logits_from_hidden: Callable[[torch.Tensor], torch.Tensor],
    rank: int,
    *,
    pair_ids: list[str] | None = None,
    confirmation_pair_ids: list[str] | set[str] | None = None,
    val_ratio: float = 0.3,
    seed: int = 42,
    lr: float = 1e-2,
    max_epochs: int = 200,
    patience: int = 20,
    device: str = "cpu",
) -> dict[str, Any]:
    """DAS 型部分空間学習（KL 損失・Discovery fit 70% / val 30%・早期終了）。

    重要（レビュー修正 5）:
        ``logits_from_hidden`` には、層 L の状態に最終層 lm_head を直接かける近道（logit lens）を
        渡してはならない。実モデルの DAS 学習では必ず ``make_contextual_residual_logits_fn`` 等を用い、
        他トークン位置の文脈を固定したまま残余層（L+1..最終層）を通して数字 1〜9 ロジットを得ること。

    Args:
        h_base: (N, d) ベース状態（例: Neutral 活性）。
        h_donor: (N, d) ドナー状態（例: Clinical 活性）。
        target_probs: (N, 9) 目標とする単一トークン数字 1〜9 確率分布。
        logits_from_hidden: (B, d) -> (B, 9) の微分可能な残余層通過ロジット関数
            （fit/val のバッチ添字を引数で受ける場合は ``batch_indices`` 対応、または
            ``(h_batch, batch_indices)`` の 2 引数関数も許容）。
        rank: 学習する部分空間ランク k。
    """
    sep_log = None
    if pair_ids is not None and confirmation_pair_ids is not None:
        sep_log = assert_discovery_only(pair_ids, confirmation_pair_ids)

    hb = np.asarray(h_base, dtype=np.float32)
    hd = np.asarray(h_donor, dtype=np.float32)
    tp = np.asarray(target_probs, dtype=np.float32)
    n, d = hb.shape
    if rank == 0:
        return {
            "Q": np.zeros((d, 0), dtype=np.float32),
            "best_val_kl": float("nan"),
            "epochs_run": 0,
            "separation": sep_log,
        }

    # Discovery を fit 70% / val 30% へ決定的に分割
    rng = np.random.default_rng(int(seed))
    perm = rng.permutation(n)
    n_val = max(1, round(n * float(val_ratio)))
    n_fit = max(1, n - n_val)
    fit_idx = perm[:n_fit]
    val_idx = perm[n_fit:] if n_fit < n else perm[:1]

    init_q = fit_pca_subspace(hd[fit_idx], hb[fit_idx], rank)
    torch.manual_seed(int(seed))
    mod = _OrthogonalSubspaceModule(d, rank, init_q=init_q).to(device)
    opt = torch.optim.Adam(mod.parameters(), lr=float(lr))

    hb_fit = torch.as_tensor(hb[fit_idx], device=device)
    hd_fit = torch.as_tensor(hd[fit_idx], device=device)
    tp_fit = torch.as_tensor(tp[fit_idx], device=device)

    hb_val = torch.as_tensor(hb[val_idx], device=device)
    hd_val = torch.as_tensor(hd[val_idx], device=device)
    tp_val = torch.as_tensor(tp[val_idx], device=device)

    best_val = float("inf")
    best_q = init_q.copy()
    stale = 0
    epochs_run = 0

    import inspect

    sig = inspect.signature(logits_from_hidden)
    takes_indices = len(sig.parameters) >= 2

    def _eval_logits(h_batch: torch.Tensor, idx_arr: np.ndarray) -> torch.Tensor:
        if takes_indices:
            return logits_from_hidden(h_batch, idx_arr)
        return logits_from_hidden(h_batch)

    for epoch in range(1, int(max_epochs) + 1):
        epochs_run = epoch
        mod.train()
        opt.zero_grad()
        q = mod.basis()
        delta = hd_fit - hb_fit
        h_patched = hb_fit + (delta @ q) @ q.T
        log_p = F.log_softmax(_eval_logits(h_patched, fit_idx), dim=-1)
        loss = F.kl_div(log_p, tp_fit, reduction="batchmean")
        loss.backward()
        opt.step()

        mod.eval()
        with torch.no_grad():
            q_v = mod.basis()
            h_val_p = hb_val + ((hd_val - hb_val) @ q_v) @ q_v.T
            val_log_p = F.log_softmax(_eval_logits(h_val_p, val_idx), dim=-1)
            val_kl = float(F.kl_div(val_log_p, tp_val, reduction="batchmean").item())

        if val_kl < best_val - 1e-6:
            best_val = val_kl
            best_q = mod.basis().detach().cpu().float().numpy().copy()
            stale = 0
        else:
            stale += 1
            if stale >= int(patience):
                break

    q_final = validate_orthonormal_basis(best_q, tol=1e-4)
    return {
        "Q": q_final,
        "best_val_kl": float(best_val),
        "epochs_run": int(epochs_run),
        "n_fit": len(fit_idx),
        "n_val": len(val_idx),
        "separation": sep_log,
    }


def extract_self_specific_subspace(
    q_self: np.ndarray,
    q_reader: np.ndarray,
    *,
    sv_tol: float = 1e-4,
) -> dict[str, Any]:
    """フェーズ C (C1) 共通部品：Q_Self' = orth(Q_Self - Q_Reader Q_Reader^T Q_Self) を構成する。

    残りの有効ランクが 0 の場合は `established=False` と明示する。
    """
    qs = validate_orthonormal_basis(q_self)
    qr = validate_orthonormal_basis(q_reader)
    d = qs.shape[0]
    if qs.shape[1] == 0:
        return {
            "Q_self_specific": np.zeros((d, 0), dtype=np.float32),
            "rank": 0,
            "established": False,
        }
    residual = qs - qr @ (qr.T @ qs) if qr.shape[1] > 0 else qs
    u, s, _ = np.linalg.svd(residual.astype(np.float64), full_matrices=False)
    keep = int(np.sum(s > sv_tol))
    if keep == 0:
        return {
            "Q_self_specific": np.zeros((d, 0), dtype=np.float32),
            "rank": 0,
            "singular_values": [float(x) for x in s],
            "established": False,
        }
    q_sp = validate_orthonormal_basis(u[:, :keep].astype(np.float32))
    return {
        "Q_self_specific": q_sp,
        "rank": keep,
        "singular_values": [float(x) for x in s],
        "established": True,
    }
