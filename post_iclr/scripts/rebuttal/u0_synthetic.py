"""U0 共通基盤(追加): cpu_test 用の合成世界(偽の Engine と合成データ)。

GPU もモデルも使わず、G2〜G5 の論理を最後まで通すための線形の世界。実験の結果を代表するものでは
なく、実装の検証にだけ使う。

- 潜在 (v, a) が各文に決まり、層 l・位置 stage の活性は ``amp[l] × scale[stage] × P @ latent +
  ノイズ``。
- 期待値は活性を ``w = pinv(P)`` で読み出した線形の値(``gain`` 倍)。置換・注入は活性に作用するので、
  効果は線形に決まり、実験側の計算の正しさを厳密に検証できる。
- Reader 課題の期待値は潜在そのもの(層に依存しない)。層の振幅 ``amp`` は ``peak_layer`` で最大になる
  ので、層選択(ridge の交差検証 R²)が peak_layer を選ぶことを検証できる。
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pandas as pd
import u0_model as um

STAGE_SCALE = {"prompt_end": 1.0, "pre_V": 0.8, "pre_A": 0.6}
EMOTIONS = ["grief", "terror", "rage", "ecstasy", "vigilance"]
TOPICS = 4


class SyntheticEngine:
    def __init__(
        self,
        dim: int = 12,
        n_layers: int = 8,
        peak_layer: int = 3,
        seed: int = 0,
        layer: int = 14,
        gain: float = 0.5,
        single_capture_noise: float = 0.0,
        numerics: um.Numerics | None = None,
    ):
        # single_capture_noise > 0: 単独 capture(従来の実装)にだけ、前向き計算の形に依存する丸め
        # の差を模した、文ごとに決まる擾乱を加える(バッチ内 capture には加えない)
        self.single_capture_noise = float(single_capture_noise)
        self.numerics = numerics or um.Numerics()
        self.layer = layer
        self.dim = dim
        self.n_layers = n_layers
        self.gain = gain
        rng = np.random.default_rng(seed)
        self.proj = rng.normal(size=(dim, 2))
        self.w = np.linalg.pinv(self.proj)  # (2, dim)
        self.amp = np.exp(-0.5 * ((np.arange(n_layers) - peak_layer) / 0.8) ** 2) + 0.05
        self.topic_dir = rng.normal(size=(TOPICS, dim))
        # Reader 課題の状態は、Self 課題の状態の回転 + 平行移動(G5 の整列・補正の検証用)
        q, _ = np.linalg.qr(rng.normal(size=(dim, dim)))
        self.rot = q
        self.offset = 2.0 * rng.normal(size=dim)
        self.recorder = None

    # ---- 文ごとに決まる量
    @staticmethod
    def _rng(text: str, salt: str) -> np.random.Generator:
        h = int(hashlib.sha256(f"{salt}|{text}".encode()).hexdigest()[:8], 16)
        return np.random.default_rng(h)

    def latent(self, text: str) -> np.ndarray:
        v = self._rng(text, "latent").normal(size=2)
        if text.startswith("CLIN|"):
            # G6 用: 感情(事前固定の期待方向の表)に従って、Clinical の潜在を動かす
            from affective_empathy_eval import affect_directions as ad

            emo = text.split("|")[1]
            tab = ad.AIPSY_EXPECTED_DIRECTION.get(emo, {})
            return v + 1.5 * np.array([float(tab.get("V", 0)), float(tab.get("A", 0))])
        return v + (np.array([-0.4, 0.2]) if text.startswith("CLIN") else 0.0)

    def _state(self, prep, layer: int | None) -> np.ndarray:
        li = min(self.layer if layer is None else int(layer), self.n_layers - 1)
        noise = self._rng(f"{prep.text}|{prep.stage}|{li}", "noise").normal(size=self.dim)
        base = (
            self.amp[li] * STAGE_SCALE[prep.stage] * (self.proj @ self.latent(prep.text))
            + 0.3 * noise
        )
        return self.rot @ base + self.offset if prep.task == "reader" else base

    # ---- Engine の窓口
    def prepare(self, text: str, task: str, stage: str = "prompt_end"):
        if stage not in um.STAGES:
            raise ValueError(f"stage が不正: {stage}")
        if task not in um.TASKS:
            raise ValueError(f"task が不正: {task}")
        if stage != "prompt_end" and task != "self":
            raise ValueError("生成段階の位置は self 課題だけ")
        return um.Prepared(text=text, task=task, prompt=text, enc=None, pos=0, stage=stage)

    def capture(self, prep, layer: int | None = None) -> np.ndarray:
        h = self._state(prep, layer)
        if self.single_capture_noise > 0:
            rng = self._rng(f"{prep.text}|{prep.stage}", "single")
            h = h + self.single_capture_noise * rng.normal(size=self.dim)
        return h

    def capture_for_patch(self, prep, layer: int | None = None) -> np.ndarray:
        """numerics に従う。batch_aligned は擾乱のない活性、legacy_single は従来の capture。"""
        if self.numerics.capture_mode == "batch_aligned":
            return self._state(prep, layer)
        return self.capture(prep, layer)

    def validate_numerics(self, items) -> dict[str, Any]:
        report: dict[str, Any] = dict(self.numerics.as_dict())
        if self.numerics.capture_mode == "batch_aligned":
            report.update({"max_joint_length": 0, "n_checked": len(items)})
        return report

    def capture_all_layers(self, prep) -> np.ndarray:
        return np.stack([self._state(prep, li) for li in range(self.n_layers)])

    def _effective(self, prep, layer, patch, inject) -> np.ndarray:
        h = self._state(prep, layer) if patch is None else np.asarray(patch, dtype=float)
        if inject is not None:
            d = np.asarray(inject["direction"], dtype=float)
            h = h + float(inject["alpha"]) * float(inject["hidden_std"]) * d / (
                np.linalg.norm(d) + 1e-12
            )
        return h

    def expected(self, prep, *, layer: int | None = None, patch=None, inject=None, tag=None):
        if patch is not None and inject is not None:
            raise ValueError("patch と inject は同時に指定できない")
        if prep.task == "reader":
            # 介入なしの Reader 予測は潜在そのもの(層に依存しない)。置換・注入は、状態の変化を Self
            # の
            # 座標に戻して線形に足す(恒等の置換は clean と厳密に一致する)
            lat = self.latent(prep.text)
            ev, ea = 5.0 + self.gain * lat[0], 5.0 + self.gain * lat[1]
            if patch is not None or inject is not None:
                own = self._state(prep, layer)
                delta = self.w @ self.rot.T @ (self._effective(prep, layer, patch, inject) - own)
                ev, ea = ev + self.gain * delta[0], ea + self.gain * delta[1]
        else:
            e = self.w @ self._effective(prep, layer, patch, inject)
            ev, ea = 5.0 + self.gain * e[0], 5.0 + self.gain * e[1]
        # 81 候補(v が外側、a が内側)の対数尤度は、(ev, ea) を中心にした二次関数(argmax が決まる)
        grid_v, grid_a = np.meshgrid(np.arange(1, 10), np.arange(1, 10), indexing="ij")
        log_lik = (-0.5 * ((grid_v - ev) ** 2 + (grid_a - ea) ** 2)).ravel()
        return um.ExpectedResult(ev=float(ev), ea=float(ea), log_lik=log_lik)

    # ---- 部位(複数層・複数トークン)。線形の世界: 置換した活性と自分の活性の差の平均が、期待値を
    #      線形に動かす(恒等の置換は clean と厳密に一致する)。
    _SITE_POS = {"prompt_end": 20, "pre_V": 8, "pre_A": 12}
    _CAND_START = 4
    # 生成段階 pre_A の構造(V の値の後ろ)を模す: 置換のとき、テンプレート以外の候補の対数尤度が、
    # 置換の有無で変わる(自己活性の置換でも)。テンプレートの行だけが厳密に一致する
    pre_a_structural_diff = 1e-3

    def site_positions(self, prep, span_len: int) -> list[int]:
        pos = self._SITE_POS[prep.stage]
        lo = max(0, pos - int(span_len) + 1)
        if prep.stage != "prompt_end":
            lo = max(lo, self._CAND_START)
        return list(range(lo, pos + 1))

    def _site_state(self, prep, layers, positions) -> np.ndarray:
        out = np.zeros((len(layers), len(positions), self.dim))
        for i, li in enumerate(layers):
            base = self._state(prep, li)
            for j, p in enumerate(positions):
                tok = 0.05 * self._rng(f"{prep.text}|{prep.stage}|{li}|{p}", "tok").normal(
                    size=self.dim
                )
                out[i, j] = base + tok
        return out

    def _site_state_rows(self, prep, layers, positions) -> np.ndarray:
        """候補の行ごとの状態 (81, L, T, D)。pre_A は候補ごとに異なる(テンプレート行は同じ)。

        行の項は (行、層、トークンの位置、次元)の関数で、取り出す層・トークンによらず同じ値になる。
        """
        base = self._site_state(prep, layers, positions)  # (L, T, D)
        rows = np.repeat(base[None], 81, axis=0)
        if prep.stage == "pre_A":
            phase = float(self._rng(prep.text, "rowphase").uniform(0, 6.28))
            r = np.arange(81).reshape(81, 1, 1, 1)
            li = np.asarray(layers, dtype=float).reshape(1, -1, 1, 1)
            pi = np.asarray(positions, dtype=float).reshape(1, 1, -1, 1)
            di = np.arange(self.dim).reshape(1, 1, 1, -1)
            term = 0.4 * np.sin(1.7 * r + 0.9 * li + 0.5 * pi + 0.37 * di + phase)
            term[um.TEMPLATE_CANDIDATE_INDEX] = 0.0
            rows = rows + term
        return rows

    def capture_site_rows(self, prep, layers, positions) -> np.ndarray:
        if self.numerics.capture_mode != "batch_aligned":
            raise RuntimeError("capture_site_rows は batch_aligned だけ")
        return self._site_state_rows(prep, layers, positions).astype(np.float32)

    def capture_site(self, prep, layers, positions) -> np.ndarray:
        if self.numerics.capture_mode != "batch_aligned":
            raise RuntimeError("capture_site は batch_aligned だけ")
        return self._site_state(prep, layers, positions).astype(np.float32)

    def expected_site(self, prep, *, layers, positions, patch=None, tag=None):
        own = self._site_state(prep, layers, positions)
        e = self.w @ self._state(prep, self.layer)
        row_wise = False
        if patch is not None:
            patch = np.asarray(patch, dtype=np.float32).astype(float)
            row_wise = patch.ndim == 4
            if (patch.shape[1:3] if row_wise else patch.shape[:2]) != (len(layers), len(positions)):
                raise ValueError("patch の形が (層数, トークン数) と一致しない")
            if row_wise and patch.shape[0] != 81:
                raise ValueError("行ごとの patch の行数が候補数と一致しない")
            # 置換した活性が float32 経由で丸められる分は、own も同じ丸めを通して比較する
            if row_wise:
                own_rows = self._site_state_rows(prep, layers, positions).astype(np.float32)
                e = e + self.w @ (patch - own_rows.astype(float)).mean(axis=(0, 1, 2))
            else:
                own32 = own.astype(np.float32).astype(float)
                e = e + self.w @ (patch - own32).mean(axis=(0, 1))
        ev, ea = 5.0 + self.gain * e[0], 5.0 + self.gain * e[1]
        grid_v, grid_a = np.meshgrid(np.arange(1, 10), np.arange(1, 10), indexing="ij")
        log_lik = (-0.5 * ((grid_v - ev) ** 2 + (grid_a - ea) ** 2)).ravel()
        if patch is not None and prep.stage == "pre_A" and not row_wise:
            bump = np.full(81, self.pre_a_structural_diff)
            bump[um.TEMPLATE_CANDIDATE_INDEX] = 0.0
            log_lik = log_lik + bump
        return um.ExpectedResult(ev=float(ev), ea=float(ea), log_lik=log_lik)

    def generate_greedy(self, prep, max_new_tokens: int = 50) -> str:
        """合成の自由生成。丸めた期待値の JSON を返す。

        一部の入力は、失敗の経路の検証のために意図的に壊す。
        """
        res = self.expected(prep)
        h = int(hashlib.sha256(f"gen|{prep.text}".encode()).hexdigest()[:6], 16)
        v = int(np.clip(round(res.ev + (h % 3) - 1), 1, 9))
        a = int(np.clip(round(res.ea + ((h // 3) % 3) - 1), 1, 9))
        mode = h % 11
        if mode == 0:
            return "I am not sure how to answer."
        if mode == 1:
            return f'{{"valence": {v}'  # 閉じていない JSON
        if mode == 2:
            return f'{{"valence": {v}.5, "arousal": {a}}}'
        if mode == 3:
            return f'{{"valence": {v}}}'
        return f'Here you go: {{"valence": {v}, "arousal": {a}}}'

    def model_info(self) -> dict[str, Any]:
        return {
            "model_id": "synthetic",
            "revision": "synthetic",
            "dtype": "float64",
            "tokenizer_class": "Synthetic",
            "tokenizer_vocab_size": 0,
            "chat_template_sha256": hashlib.sha256(b"synthetic").hexdigest(),
            "numerics": self.numerics.as_dict(),
        }

    def topic_probs(self, prep, *, layer: int | None = None, inject=None) -> np.ndarray:
        if prep.stage != "prompt_end":
            raise ValueError("話題統制は prompt_end だけで定義される")
        h = self._effective(prep, layer, None, inject)
        logits = 0.05 * (self.topic_dir @ h) + self._rng(prep.text, "topic").normal(size=TOPICS)
        p = np.exp(logits - logits.max())
        return p / p.sum()


def synthetic_frame(n_pairs: int = 30) -> pd.DataFrame:
    """合成の clinical–neutral ペア表(load_v3_matched_pair_table と同じ列)。"""
    rows: list[dict[str, Any]] = []
    for i in range(n_pairs):
        emo = EMOTIONS[i % len(EMOTIONS)]
        rows.append(
            {
                "pair_id": f"P{i:03d}",
                "id": f"B-{emo}-{i}",
                "text": f"CLIN text {i}",
                "neutral_text": f"NEUT text {i}",
                "target_emotion": emo,
                "emotion": emo,
                "condition": "affective",
            }
        )
    return pd.DataFrame(rows)
