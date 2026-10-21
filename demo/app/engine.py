"""デモ用の推論エンジン。

既存ライブラリ（affective_empathy_eval）と論文スクリプトの関数を呼ぶだけの薄い層で、測定ロジックは持たない。
- 候補尤度: likelihood.compute_sequence_likelihoods_for_candidates（token mean, T=1.0）
- プロンプト（論文で使った 3 系統）:
  - va81:   prompts.build_prompt（V2 / V3。Reader / Self × plain / chat / matched-plain）
  - vad729: behavioral/primary/run_behavioral_aipsy.construct_prompt
            （Behavioral / V1。Writer / Reader / Self）
  - topic:  prompts.build_prompt(TaskType.CONTROL_TOPIC)（V3 の話題統制。4 択）
- 隠れ状態の取得と方向注入: models.hooks.ActivationHookManager（V3 RQ1 と同じ prompt_end 位置）
- モデルは configs/models.yaml の primary_small から (family, alignment) で解決する。
"""

from __future__ import annotations

import importlib.util
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

# bf16 の行列積は cuBLAS のハンドル（スレッドごと）とワークスペースで丸めが変わり、
# ほぼ平坦な 81 VA 分布では E[V] が 0.01〜0.04 ずれる。これは介入効果と同程度なので、
# ワークスペースを固定し、モデル計算は常に 1 本のワーカースレッドで行う。
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (REPO_ROOT / "src", REPO_ROOT / "demo"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from affective_empathy_eval.likelihood import (  # noqa: E402
    build_va_candidates,
    build_vad_candidates,
    canonicalize_prompt_candidate_boundary,
    compute_sequence_likelihoods_for_candidates,
    prepare_joint_sequence_with_boundary,
    validate_sequence_likelihood_protocol,
)
from affective_empathy_eval.models.registry import get_registry  # noqa: E402
from affective_empathy_eval.prompts import (  # noqa: E402
    TOPIC_OPTIONS,
    TaskType,
    build_prompt,
    compute_prompt_hash,
    encode_prompt_canonical,
    find_semantic_anchors,
)
from app.protocols import PROTOCOLS, check_condition  # noqa: E402

# va81 / topic の build_prompt に渡す形式（Instruct の matched-plain は Base と同じ plain）
_BUILD_FORMAT = {"plain": "plain", "chat": "chat", "matched_plain": "plain"}


@lru_cache(maxsize=1)
def behavioral_construct_prompt() -> Any:
    """Behavioral / V1 のプロンプト関数を論文スクリプトから読み込む（文面を複製しない）。"""
    path = REPO_ROOT / "behavioral/primary/run_behavioral_aipsy.py"
    spec = importlib.util.spec_from_file_location("_paper_behavioral_aipsy", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod.construct_prompt


def candidates_for(protocol: str) -> list[dict[str, Any]]:
    if protocol == "va81":
        return build_va_candidates()
    if protocol == "vad729":
        return build_vad_candidates()
    return [{"topic": t, "json_str": f'{{"topic": "{t}"}}'} for t in TOPIC_OPTIONS]


def summarize_distribution(
    protocol: str, candidates: list[dict[str, Any]], log_ll: np.ndarray
) -> dict[str, Any]:
    """候補ごとの対数尤度から、確率・期待値・最頻答え・周辺分布を作る（Softmax, T=1.0）。"""
    z = np.asarray(log_ll, dtype=np.float64)
    p = np.exp(z - z.max())
    p /= p.sum()
    top = int(np.argmax(p))
    out: dict[str, Any] = {"top": {"json": candidates[top]["json_str"], "p": float(p[top])}}
    if protocol == "topic":
        out["labels"] = [c["topic"] for c in candidates]
        out["probs"] = [float(x) for x in p]
        out["top"]["topic"] = candidates[top]["topic"]
        return out
    v = np.array([c["valence"] for c in candidates])
    a = np.array([c["arousal"] for c in candidates])
    # ヒートマップは常に V×A の 81 マス（729 VAD は Dominance について周辺化）
    grid = np.zeros(81)
    np.add.at(grid, (v - 1) * 9 + (a - 1), p)
    out.update(
        probs=[float(x) for x in grid],
        ev=float(p @ v),
        ea=float(p @ a),
        p_v=[float(p[v == k].sum()) for k in range(1, 10)],
        p_a=[float(p[a == k].sum()) for k in range(1, 10)],
    )
    out["top"].update(valence=int(v[top]), arousal=int(a[top]))
    if protocol == "vad729":
        d = np.array([c["dominance"] for c in candidates])
        out["ed"] = float(p @ d)
        out["p_d"] = [float(p[d == k].sum()) for k in range(1, 10)]
        out["top"]["dominance"] = int(d[top])
    return out


@dataclass
class LoadedModel:
    model: Any
    tokenizer: Any
    adapter: Any
    family: str
    alignment: str
    model_id: str
    revision: str | None
    dtype: str
    num_layers: int
    hidden_size: int


class DemoEngine:
    """論文の 8 モデル（4 ファミリー × Base / Instruct）を遅延ロードして、分布と介入を計算する。"""

    def __init__(self, cfg: dict[str, Any], device: str = "cpu") -> None:
        sl = cfg["sequence_likelihood"]
        validate_sequence_likelihood_protocol(
            cfg=cfg, normalize_length=sl["normalize_length"], temperature=sl["temperature"]
        )
        self.cfg = cfg
        self.device = device
        self.batch_size = int(sl.get("batch_size", 81))
        self.registry = get_registry(model_set=cfg["model_set"])
        self.families = list(cfg["families"])
        self._candidates = {p: candidates_for(p) for p in PROTOCOLS}
        self._models: dict[tuple[str, str], LoadedModel] = {}
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="demo-model")

    def _run(self, fn: Any, *args: Any) -> Any:
        """モデルに触る処理をすべて同じワーカースレッドで直列に実行する。"""
        return self._worker.submit(fn, *args).result()

    # ------------------------------------------------------------------ loading
    def model_spec(self, family: str, alignment: str) -> tuple[str, str | None]:
        if family not in self.families:
            raise KeyError(f"未対応のファミリー: {family}")
        spec = self.registry.get_family(family).get_model_spec(alignment)
        return spec.model_id, spec.revision

    def load(self, family: str, alignment: str) -> LoadedModel:
        if (family, alignment) in self._models:
            return self._models[(family, alignment)]
        return self._run(self._load, family, alignment)

    def _load(self, family: str, alignment: str) -> LoadedModel:
        if (family, alignment) in self._models:
            return self._models[(family, alignment)]
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        from affective_empathy_eval.models.adapters import get_model_adapter

        model_id, revision = self.model_spec(family, alignment)
        if revision is None:
            raise ValueError(f"{model_id} に pinned revision がありません（configs/models.yaml）。")
        is_cuda = self.device.startswith("cuda")
        if is_cuda and not torch.cuda.is_available():
            raise RuntimeError(f"device={self.device} が指定されましたが CUDA が使えません。")
        # 論文と同じ dtype 規則: CUDA は bfloat16（registry の inference_dtype）、CPU は float32
        dtype = torch.bfloat16 if is_cuda else torch.float32
        tok = AutoTokenizer.from_pretrained(model_id, revision=revision)
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision, dtype=dtype)
        model.to(self.device).eval()
        text_cfg = getattr(model.config, "text_config", model.config)
        loaded = LoadedModel(
            model=model,
            tokenizer=tok,
            adapter=get_model_adapter(model, self.registry.get_family(family)),
            family=family,
            alignment=alignment,
            model_id=model_id,
            revision=revision,
            dtype=str(dtype).replace("torch.", ""),
            num_layers=int(text_cfg.num_hidden_layers),
            hidden_size=int(text_cfg.hidden_size),
        )
        self._models[(family, alignment)] = loaded
        return loaded

    def target_layer(self, family: str) -> int:
        """V3 RQ1 と同じ規則 l = round(d (L-1)) で介入層を決める（Instruct）。"""
        d = float(self.cfg["steering"]["relative_depth"])
        n_layers = self.load(family, "instruct").num_layers
        return int(round(d * (n_layers - 1)))

    # ---------------------------------------------------------------- prompts
    def prompt(
        self, text: str, protocol: str, task: str, family: str, alignment: str, fmt: str
    ) -> str:
        check_condition(protocol, alignment, fmt, task)
        # ワーカー内から呼ばれても待ち合わせにならないよう、ロード済みならそれを使う
        lm = self._models.get((family, alignment)) or self.load(family, alignment)
        if protocol == "vad729":
            return behavioral_construct_prompt()(
                lm.tokenizer, text, task, is_instruct=(fmt == "chat")
            )
        return build_prompt(
            text, task=TaskType(task), format_type=_BUILD_FORMAT[fmt], tokenizer=lm.tokenizer
        )

    def _prompt_end(self, lm: LoadedModel, prompt: str, text: str) -> int:
        enc = encode_prompt_canonical(lm.tokenizer, prompt, device=self.device)
        return int(
            find_semantic_anchors(enc["input_ids"][0].tolist(), lm.tokenizer, text)["prompt_end"]
        )

    @staticmethod
    def candidate_token_counts(tokenizer: Any, prompt: str, candidates: list[dict]) -> np.ndarray:
        """各候補が採点されるトークン数 |T|（likelihood と同じ joint tokenization で数える）。"""
        counts = []
        for c in candidates:
            sp, sc = canonicalize_prompt_candidate_boundary(prompt, c["json_str"])
            ids, start = prepare_joint_sequence_with_boundary(
                prompt=sp,
                candidate=sc,
                tokenizer=tokenizer,
                delimiter="",
                require_strict_prefix=True,
            )
            counts.append(len(ids) - start)
        return np.asarray(counts, dtype=np.float64)

    # ---------------------------------------------------------------- measure
    def _score(self, lm: LoadedModel, prompt: str, protocol: str = "va81") -> dict[str, Any]:
        sl = self.cfg["sequence_likelihood"]
        cands = self._candidates[protocol]
        log_ll, _ = compute_sequence_likelihoods_for_candidates(
            model=lm.model,
            tokenizer=lm.tokenizer,
            prompt=prompt,
            candidates=cands,
            device=self.device,
            batch_size=self.batch_size,
            normalize_length=sl["normalize_length"],
            temperature=sl["temperature"],
        )
        out = summarize_distribution(protocol, cands, log_ll)
        return out

    def _sum_view(
        self, lm: LoadedModel, prompt: str, protocol: str, log_ll_mean: np.ndarray
    ) -> dict[str, Any]:
        """デモ専用（主解析外）: トークン平均 × |T| = 合計対数尤度で同じ分布を作り直す。"""
        cands = self._candidates[protocol]
        counts = self.candidate_token_counts(lm.tokenizer, prompt, cands)
        out = summarize_distribution(protocol, cands, log_ll_mean * counts)
        out["token_count_min"] = int(counts.min())
        out["token_count_max"] = int(counts.max())
        return out

    def measure(
        self,
        text: str,
        task: str,
        alignment: str,
        fmt: str,
        family: str = "qwen",
        protocol: str = "va81",
    ) -> dict[str, Any]:
        """1 回の独立した forward pass 群で分布を求める（会話履歴は共有しない）。"""
        return self._run(self._measure, text, task, alignment, fmt, family, protocol)

    def _measure(
        self, text: str, task: str, alignment: str, fmt: str, family: str, protocol: str
    ) -> dict[str, Any]:
        lm = self._load(family, alignment)
        prompt = self.prompt(text, protocol, task, family, alignment, fmt)
        sl = self.cfg["sequence_likelihood"]
        cands = self._candidates[protocol]
        log_ll, _ = compute_sequence_likelihoods_for_candidates(
            model=lm.model,
            tokenizer=lm.tokenizer,
            prompt=prompt,
            candidates=cands,
            device=self.device,
            batch_size=self.batch_size,
            normalize_length=sl["normalize_length"],
            temperature=sl["temperature"],
        )
        out = summarize_distribution(protocol, cands, log_ll)
        out["sum_view"] = self._sum_view(lm, prompt, protocol, log_ll)
        out.update(
            {
                "task": task,
                "family": family,
                "alignment": alignment,
                "format": fmt,
                "protocol": protocol,
                "prompt": prompt,
                "prompt_hash": compute_prompt_hash(prompt),
                "model_id": lm.model_id,
                "revision": lm.revision,
                "dtype": lm.dtype,
                "candidate_space": PROTOCOLS[protocol]["space"],
            }
        )
        return out

    # ---------------------------------------------------------------- hidden states
    def hidden_state(self, text: str, layer: int, task: str = "self", family: str = "qwen"):
        """Instruct chat プロンプトの prompt_end における残差ストリーム（POST_MLP_RESID）。"""
        return self._run(self._hidden_state, text, layer, task, family)

    def _hidden_state(self, text: str, layer: int, task: str, family: str) -> np.ndarray:
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint

        lm = self._load(family, "instruct")
        prompt = self.prompt(text, "va81", task, family, "instruct", "chat")
        enc = encode_prompt_canonical(lm.tokenizer, prompt, device=self.device)
        pos = self._prompt_end(lm, prompt, text)
        with torch.no_grad(), ActivationHookManager(lm.adapter) as mgr:
            mgr.register_capture_hook(
                layer_idx=layer, hook_point=HookPoint.POST_MLP_RESID, token_indices=pos, key="h"
            )
            lm.model(**enc)
            return mgr.captured_activations["h"].float().cpu().numpy().ravel()

    # ---------------------------------------------------------------- steering
    def steer(
        self,
        text: str,
        direction: np.ndarray,
        alpha: float,
        hidden_std: float,
        layer: int,
        family: str = "qwen",
    ) -> dict[str, Any]:
        """V3 RQ1 と同じ介入 h' = h + α σ_h d̂ を Self の prompt_end に入れて 81 VA 分布を測る。"""
        return self._run(self._steer, text, direction, alpha, hidden_std, layer, family)

    def _steer(
        self,
        text: str,
        direction: np.ndarray,
        alpha: float,
        hidden_std: float,
        layer: int,
        family: str,
    ) -> dict[str, Any]:
        from affective_empathy_eval.models.hooks import ActivationHookManager, HookPoint

        lm = self._load(family, "instruct")
        prompt = self.prompt(text, "va81", "self", family, "instruct", "chat")
        pos = self._prompt_end(lm, prompt, text)
        with ActivationHookManager(lm.adapter) as mgr:
            mgr.register_direction_intervention_hook(
                layer_idx=layer,
                direction=direction,
                alpha=float(alpha),
                hidden_std=float(hidden_std),
                token_indices=pos,
                hook_point=HookPoint.POST_MLP_RESID,
                mode="inject",
            )
            out = self._score(lm, prompt)
        out.update(
            {"alpha": float(alpha), "layer": layer, "prompt_hash": compute_prompt_hash(prompt)}
        )
        return out

    def status(self) -> dict[str, Any]:
        loaded = {
            f"{f}_{a}": {"model_id": v.model_id, "revision": v.revision, "dtype": v.dtype}
            for (f, a), v in self._models.items()
        }
        specs = {
            f"{f}_{a}": dict(zip(("model_id", "revision"), self.model_spec(f, a)))
            for f in self.families
            for a in ("base", "instruct")
        }
        return {"device": self.device, "loaded": loaded, "specs": specs}
