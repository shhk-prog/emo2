"""部分空間単位の介入フック（subspace_interchange / subspace_ablate / full_replace）。

仕様（実装計画書 §2・§7）:
- subspace_interchange(Q, src_state, mode):
    Q は (d, k) の正規直交行列（k=0 も許容）。
    - mode="diff": h' = h + Q Q^T (c - n)
    - mode="abs" : h' = h - Q Q^T h + Q Q^T A(c) = h + Q Q^T (A(c) - h)
- subspace_ablate(Q, mu, alpha=1.0):
    h' = h - alpha * Q Q^T (h - mu)（G7 の行ごと射影と同式、pre_V・pre_A 両対応）
- full_replace(src_state):
    h' = src_state（G8 と同じ全状態置換、上限参照用）

恒等性保証:
- 介入量 0（差分 0、ランク 0、自分自身をドナー、alpha=0）では元テンソルを
  そのまま返し、浮動小数点丸めを含めフックなしとビット一致させる。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Self

import numpy as np
import torch


def validate_orthonormal_basis(
    Q: np.ndarray | torch.Tensor, *, tol: float = 1e-4
) -> np.ndarray:
    """Q (d, k) の形状と正規直交性 ||Q^T Q - I_k||_F <= tol を検証して float32 ndarray を返す。"""
    arr = (
        Q.detach().cpu().float().numpy()
        if isinstance(Q, torch.Tensor)
        else np.asarray(Q, dtype=np.float32)
    )
    if arr.ndim != 2:
        raise ValueError(f"Q は 2 次元 (d, k) である必要がある: shape={arr.shape}")
    _, k = arr.shape
    if k == 0:
        return arr
    gram = arr.T @ arr
    err = float(np.linalg.norm(gram - np.eye(k, dtype=np.float32), ord="fro"))
    if err > tol:
        raise ValueError(
            f"Q の正規直交性誤差が許容を超過: ||Q^T Q - I||_F = {err:.3e} > {tol:.3e}"
        )
    return arr


@dataclass(frozen=True)
class LinearMap:
    """mode='abs' 用の線形座標写像 A(c) = (c - src_mean) @ R + dst_mean（Procrustes 等）。"""

    weight: np.ndarray  # (d, d)
    src_mean: np.ndarray  # (d,)
    dst_mean: np.ndarray  # (d,)

    def apply(self, state: torch.Tensor) -> torch.Tensor:
        w = torch.as_tensor(self.weight, device=state.device, dtype=torch.float32)
        sm = torch.as_tensor(self.src_mean, device=state.device, dtype=torch.float32)
        dm = torch.as_tensor(self.dst_mean, device=state.device, dtype=torch.float32)
        return (state.float() - sm) @ w + dm


@dataclass(frozen=True)
class InterventionOp:
    """単一または複数トークン位置に適用する決定論的な状態変換関数を保持する。"""

    kind: str
    fn: Callable[[torch.Tensor], torch.Tensor]
    meta: dict[str, Any]

    def __call__(self, h: torch.Tensor) -> torch.Tensor:
        return self.fn(h)


def subspace_interchange(
    Q: np.ndarray | torch.Tensor,
    src_state: np.ndarray
    | torch.Tensor
    | tuple[np.ndarray | torch.Tensor, np.ndarray | torch.Tensor],
    mode: str = "diff",
    *,
    linear_map: LinearMap | None = None,
    alpha: float = 1.0,
    orthonorm_tol: float = 1e-4,
) -> InterventionOp:
    """状態 h の部分空間 Q 成分だけを入れ替える介入オペレータを返す。

    Args:
        Q: (d, k) の正規直交基底行列（k=0 なら恒等写像）。
        src_state:
            - mode="diff": 差分ベクトル (c - n) または (c, n) のタプル。
            - mode="abs": ドナー状態 c（linear_map があれば A(c) を使用）。
        mode: "diff" または "abs"。
        linear_map: mode="abs" で適用する線形写像 A（未指定なら恒等）。
        alpha: 介入強度（既定 1.0。0.0 なら恒等写像）。
    """
    if mode not in ("diff", "abs"):
        raise ValueError(f"mode が不正: {mode!r} ('diff' または 'abs')")
    q_np = validate_orthonormal_basis(Q, tol=orthonorm_tol)
    d, k = q_np.shape
    scale = float(alpha)

    if mode == "diff":
        if isinstance(src_state, tuple):
            c_arr = (
                src_state[0].detach().cpu().float().numpy()
                if isinstance(src_state[0], torch.Tensor)
                else np.asarray(src_state[0], dtype=np.float32)
            )
            n_arr = (
                src_state[1].detach().cpu().float().numpy()
                if isinstance(src_state[1], torch.Tensor)
                else np.asarray(src_state[1], dtype=np.float32)
            )
            delta_np = (c_arr - n_arr).astype(np.float32)
        else:
            delta_np = (
                src_state.detach().cpu().float().numpy()
                if isinstance(src_state, torch.Tensor)
                else np.asarray(src_state, dtype=np.float32)
            )
        if delta_np.shape[-1] != d:
            raise ValueError(
                f"src_state の次元 {delta_np.shape[-1]} が Q の次元 {d} と不一致"
            )

        def _apply_diff(h: torch.Tensor) -> torch.Tensor:
            if k == 0 or scale == 0.0:
                return h
            delta = torch.as_tensor(delta_np, device=h.device, dtype=torch.float32)
            if bool(torch.all(delta == 0)):
                return h
            q = torch.as_tensor(q_np, device=h.device, dtype=torch.float32)
            proj = (delta @ q) @ q.T
            return (h.float() + scale * proj).to(h.dtype)

        return InterventionOp(
            kind="subspace_interchange_diff",
            fn=_apply_diff,
            meta={"mode": "diff", "d": d, "k": k, "alpha": scale},
        )

    # mode == "abs": h - Q Q^T h + Q Q^T A(c) == h + Q Q^T (A(c) - h)
    if isinstance(src_state, tuple):
        raise TypeError("mode='abs' では src_state に単一のドナー状態 c を渡すこと")
    c_np = (
        src_state.detach().cpu().float().numpy()
        if isinstance(src_state, torch.Tensor)
        else np.asarray(src_state, dtype=np.float32)
    )
    if c_np.shape[-1] != d:
        raise ValueError(f"src_state の次元 {c_np.shape[-1]} が Q の次元 {d} と不一致")

    def _apply_abs(h: torch.Tensor) -> torch.Tensor:
        if k == 0 or scale == 0.0:
            return h
        c_t = torch.as_tensor(c_np, device=h.device, dtype=torch.float32)
        target = linear_map.apply(c_t) if linear_map is not None else c_t
        diff = target - h.float()
        if bool(torch.all(diff == 0)):
            return h
        q = torch.as_tensor(q_np, device=h.device, dtype=torch.float32)
        proj = (diff @ q) @ q.T
        return (h.float() + scale * proj).to(h.dtype)

    return InterventionOp(
        kind="subspace_interchange_abs",
        fn=_apply_abs,
        meta={
            "mode": "abs",
            "d": d,
            "k": k,
            "alpha": scale,
            "has_linear_map": linear_map is not None,
        },
    )


def subspace_ablate(
    Q: np.ndarray | torch.Tensor,
    mu: np.ndarray | torch.Tensor | None = None,
    *,
    alpha: float = 1.0,
    orthonorm_tol: float = 1e-4,
) -> InterventionOp:
    """h' = h - alpha * Q Q^T (h - mu)（G7 の行ごと射影除去と同式、pre_V / pre_A 両対応）。"""
    q_np = validate_orthonormal_basis(Q, tol=orthonorm_tol)
    d, k = q_np.shape
    scale = float(alpha)
    mu_np = (
        np.zeros(d, dtype=np.float32)
        if mu is None
        else (
            mu.detach().cpu().float().numpy()
            if isinstance(mu, torch.Tensor)
            else np.asarray(mu, dtype=np.float32)
        )
    )
    if mu_np.shape[-1] != d:
        raise ValueError(f"mu の次元 {mu_np.shape[-1]} が Q の次元 {d} と不一致")

    def _apply_ablate(h: torch.Tensor) -> torch.Tensor:
        if k == 0 or scale == 0.0:
            return h
        mu_t = torch.as_tensor(mu_np, device=h.device, dtype=torch.float32)
        centered = h.float() - mu_t
        if bool(torch.all(centered == 0)):
            return h
        q = torch.as_tensor(q_np, device=h.device, dtype=torch.float32)
        proj = (centered @ q) @ q.T
        return (h.float() - scale * proj).to(h.dtype)

    return InterventionOp(
        kind="subspace_ablate",
        fn=_apply_ablate,
        meta={"d": d, "k": k, "alpha": scale},
    )


def full_replace(src_state: np.ndarray | torch.Tensor) -> InterventionOp:
    """G8 と同じ全状態置換（上限参照用）。"""
    src_np = (
        src_state.detach().cpu().float().numpy()
        if isinstance(src_state, torch.Tensor)
        else np.asarray(src_state, dtype=np.float32)
    )

    def _apply_replace(h: torch.Tensor) -> torch.Tensor:
        target = torch.as_tensor(src_np, device=h.device, dtype=h.dtype)
        if target.shape != h.shape:
            target = torch.broadcast_to(target, h.shape)
        if torch.equal(target, h):
            return h
        return target.clone()

    return InterventionOp(
        kind="full_replace",
        fn=_apply_replace,
        meta={"d": int(src_np.shape[-1])},
    )


class FollowupHookContext:
    """PyTorch モデル（POST_MLP_RESID）へ複数の (layer_idx, positions, op) を登録するコンテキスト。

    adapter（post_iclr の ModelAdapter）または .model.layers / .transformer.h を持つモデルで動作する。

    安全機構:
    - 既定（``allow_out_of_range=False``）では、指定位置が系列長を超えると ``IndexError`` で即停止する。
    - 各登録フックが有効な位置に作用した回数（``applied_counts``）を計測し、既定
      （``require_applied=True``）では正常終了時に 1 つでも作用回数 0 のフックがあれば
      ``RuntimeError`` を送出する（介入が空振りして clean 結果が誤記録されるのを防ぐ）。
    """

    def __init__(
        self,
        model: Any,
        specs: list[tuple[int, list[int] | int | str, InterventionOp]],
        *,
        adapter: Any | None = None,
        allow_out_of_range: bool = False,
        require_applied: bool = True,
    ):
        self.model = model
        self.specs = specs
        self.adapter = adapter
        self.allow_out_of_range = bool(allow_out_of_range)
        self.require_applied = bool(require_applied)
        self._handles: list[Any] = []
        self.applied_counts: list[int] = [0] * len(specs)
        self.modified_counts: list[int] = [0] * len(specs)

    @property
    def total_applied_count(self) -> int:
        return int(sum(self.applied_counts))

    @property
    def total_modified_count(self) -> int:
        return int(sum(self.modified_counts))

    def _resolve_layer_module(self, layer_idx: int) -> torch.nn.Module:
        if self.adapter is not None and hasattr(self.adapter, "get_layer_module"):
            return self.adapter.get_layer_module(int(layer_idx))
        if hasattr(self.model, "model") and hasattr(self.model.model, "layers"):
            return self.model.model.layers[int(layer_idx)]
        if hasattr(self.model, "transformer") and hasattr(self.model.transformer, "h"):
            return self.model.transformer.h[int(layer_idx)]
        if hasattr(self.model, "layers"):
            return self.model.layers[int(layer_idx)]
        raise AttributeError(
            "モデルの層モジュールを解決できません（adapter または layers 属性が必要）"
        )

    def __enter__(self) -> Self:
        self.applied_counts = [0] * len(self.specs)
        self.modified_counts = [0] * len(self.specs)
        for spec_idx, (layer_idx, positions, op) in enumerate(self.specs):
            mod = self._resolve_layer_module(layer_idx)

            def _make_hook(
                si: int,
                li: int,
                pos_spec: list[int] | int | str,
                op_fn: InterventionOp,
                allow_oor: bool,
            ):
                def _hook(_module, _inputs, output):
                    is_tuple = isinstance(output, tuple)
                    hidden = output[0] if is_tuple else output
                    seq_len = hidden.shape[1]
                    if pos_spec == "last":
                        idx_list = [seq_len - 1]
                    elif isinstance(pos_spec, int):
                        idx_list = [pos_spec]
                    else:
                        idx_list = [int(p) for p in pos_spec]
                    out_of_range = [p for p in idx_list if not (0 <= p < seq_len)]
                    if out_of_range:
                        if not allow_oor:
                            raise IndexError(
                                f"フック位置 {out_of_range} が系列長 {seq_len} の範囲外 (layer={li})。"
                                "KV キャッシュ生成で意図的にスキップする場合のみ "
                                "allow_out_of_range=True を明示指定すること。"
                            )
                        valid = [p for p in idx_list if 0 <= p < seq_len]
                        if not valid:
                            return output
                    else:
                        valid = idx_list
                    self.applied_counts[si] += 1
                    slice_h = hidden[:, valid, :]
                    new_slice = op_fn(slice_h)
                    if new_slice is slice_h or torch.equal(new_slice, slice_h):
                        return output
                    self.modified_counts[si] += 1
                    patched = hidden.clone()
                    patched[:, valid, :] = new_slice
                    return (patched,) + output[1:] if is_tuple else patched

                return _hook

            self._handles.append(
                mod.register_forward_hook(
                    _make_hook(
                        spec_idx,
                        int(layer_idx),
                        positions,
                        op,
                        self.allow_out_of_range,
                    )
                )
            )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        for h in self._handles:
            h.remove()
        self._handles.clear()
        if exc_type is None and self.require_applied and self.specs:
            unapplied = [
                (i, self.specs[i][0], self.specs[i][1])
                for i, c in enumerate(self.applied_counts)
                if c == 0
            ]
            if unapplied:
                raise RuntimeError(
                    f"登録フックのうち {len(unapplied)} 件が 1 回も作用しませんでした: "
                    f"{unapplied}（位置指定が入力系列に含まれているか確認すること）"
                )
