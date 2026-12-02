"""U0 共通基盤(多モデル拡張): Base モデルの plain プロンプトおよび境界正準化対応。

既存の ``u0_model.py``・``u0_synthetic.py`` は E1/E2 が SHA-256 で固定しているため変更せず、
``HFEngine`` の薄いサブクラス ``FormatAwareHFEngine`` として Base モデル(``format_type="plain"``)と
Instruct モデル(``format_type="chat"``)の双方を統一的に扱う。

- ``format_type == "chat"``(Instruct モデル): 親クラス ``HFEngine.prepare`` を無改変で呼ぶ。
- ``format_type == "plain"``(Base モデル): ``build_prompt(..., format_type="plain")`` は末尾に
  半角スペース(``"Response: "``)を持つため、``canonicalize_prompt_candidate_boundary``
  と同じ規則で境界を正準化した上で ``prompt_end`` / ``pre_V`` / ``pre_A`` の位置を決定する。
"""

from __future__ import annotations

from typing import Any

import u0_model as um

PROMPT_FORMATS = ("chat", "plain")


def load_pinned_model_from_set(
    model_id: str,
    device: str,
    *,
    models_config: str | None = None,
    model_set: str = "primary_small",
) -> um.ModelBundle:
    """指定 ``model_set``(``primary_small`` / ``scale_3b`` 等)から pinned revision でモデルを読む。

    ``u0_model.load_pinned_model`` は既定の ``primary_small`` のみを検索するため、
    ``scale_3b`` 等(G8 Stage 2 の Llama-3.2-3B-Instruct など)は本関数を使用する。
    """
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.registry import get_registry

    registry = (
        get_registry(models_config, model_set)
        if models_config
        else get_registry(model_set=model_set)
    )
    fam_cfg = registry.get_family_by_model_id(model_id)
    revision = None
    if fam_cfg:
        for role in ("instruct", "base"):
            spec = fam_cfg.get_model_spec(role)
            if spec.model_id == model_id:
                revision = spec.revision
                break
    if not revision:
        raise ValueError(
            f"{model_id} の pinned revision が model_set={model_set!r} にない(本番は revision 必須)"
        )
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    is_cuda = device != "cpu" and torch.cuda.is_available()
    dtype = (
        torch.bfloat16
        if is_cuda and torch.cuda.is_bf16_supported()
        else (torch.float16 if is_cuda else torch.float32)
    )
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        revision=revision,
        dtype=dtype,
        device_map=device if is_cuda else None,
        trust_remote_code=True,
    )
    model.eval()
    return um.ModelBundle(
        tokenizer=tokenizer,
        model=model,
        adapter=get_model_adapter(model, fam_cfg),
        device=device,
        dtype=dtype,
        model_id=model_id,
        revision=revision,
    )


def resolve_prompt_format(spec: dict[str, Any]) -> str:
    """``spec.model`` からプロンプト形式(``chat`` または ``plain``)を決定する。"""
    model_cfg = spec.get("model") or {}
    explicit = model_cfg.get("prompt_format")
    if explicit is not None:
        fmt = str(explicit)
        if fmt not in PROMPT_FORMATS:
            raise ValueError(f"prompt_format が不正: {fmt!r}(許可: {PROMPT_FORMATS})")
        return fmt
    variant = str(model_cfg.get("variant", "instruct")).lower()
    if variant == "base":
        return "plain"
    return "chat"


def validate_stage_index_invariance_canonical(
    tokenizer: Any,
    prompt: str,
    candidates: list[Any],
    stage_names: list[str],
) -> dict[str, int]:
    """境界正準化を適用した上で、全候補の生成ステージ絶対位置が不変であることを検証する。"""
    from affective_empathy_eval.likelihood import (
        canonicalize_prompt_candidate_boundary,
        prepare_joint_sequence_with_boundary,
        resolve_joint_stage_index,
    )
    from affective_empathy_eval.prompts import get_generation_stage_tokens

    if not candidates:
        raise ValueError("Candidates list cannot be empty for stage index validation.")

    def _cand_str(c: Any) -> str:
        return c["json_str"] if isinstance(c, dict) and "json_str" in c else str(c)

    ref_indices: dict[str, int] | None = None
    ref_cand = _cand_str(candidates[0])
    for cand in candidates:
        cand_str = _cand_str(cand)
        scoring_prompt, scoring_c = canonicalize_prompt_candidate_boundary(prompt, cand_str)
        if scoring_prompt + scoring_c != prompt + cand_str:
            raise AssertionError("境界の正準化が文字列の不変性を破った")
        full_ids, cand_start = prepare_joint_sequence_with_boundary(
            prompt=scoring_prompt, candidate=scoring_c, tokenizer=tokenizer
        )
        cand_tokens = tokenizer.encode(scoring_c, add_special_tokens=False)
        offsets = get_generation_stage_tokens(cand_tokens, tokenizer, candidate_str=scoring_c)
        cur = {
            stg: resolve_joint_stage_index(cand_start, stg, offsets, len(full_ids))
            for stg in stage_names
        }
        if ref_indices is None:
            ref_indices = cur
        else:
            for stg in stage_names:
                if cur[stg] != ref_indices[stg]:
                    raise AssertionError(
                        f"Stage index variance detected for stage '{stg}': "
                        f"candidate '{cand_str}' has index {cur[stg]}, "
                        f"while reference candidate '{ref_cand}' has index {ref_indices[stg]}."
                    )
    assert ref_indices is not None
    return ref_indices


class FormatAwareHFEngine(um.HFEngine):
    """``format_type``(``chat`` / ``plain``)に対応した ``HFEngine``。"""

    def __init__(
        self,
        bundle: um.ModelBundle,
        layer: int,
        *,
        space: str = "va81",
        batch_size: int = 81,
        recorder: Any = None,
        numerics: um.Numerics | None = None,
        format_type: str = "chat",
    ):
        if format_type not in PROMPT_FORMATS:
            raise ValueError(f"format_type が不正: {format_type!r}(許可: {PROMPT_FORMATS})")
        super().__init__(
            bundle,
            layer,
            space=space,
            batch_size=batch_size,
            recorder=recorder,
            numerics=numerics,
        )
        self.format_type = format_type

    def prepare(self, text: str, task: str, stage: str = "prompt_end") -> um.Prepared:
        if self.format_type == "chat":
            return super().prepare(text, task, stage)

        import torch

        from affective_empathy_eval.likelihood import (
            build_va_candidates,
            canonicalize_prompt_candidate_boundary,
            prepare_joint_sequence_with_boundary,
            resolve_joint_stage_index,
        )
        from affective_empathy_eval.prompts import (
            TaskType,
            build_prompt,
            encode_prompt_canonical,
            get_generation_stage_tokens,
        )

        mapping = {
            "self": TaskType.SELF,
            "reader": TaskType.READER,
            "topic": TaskType.CONTROL_TOPIC,
        }
        if task not in mapping:
            raise ValueError(f"task が不正: {task}")
        if stage not in um.STAGES:
            raise ValueError(f"stage が不正: {stage}")
        tok = self.bundle.tokenizer
        prompt = build_prompt(text, task=mapping[task], format_type="plain", tokenizer=tok)
        template = build_va_candidates()[um.TEMPLATE_CANDIDATE_INDEX]["json_str"]
        scoring_prompt, scoring_template = canonicalize_prompt_candidate_boundary(prompt, template)
        if stage == "prompt_end":
            enc = encode_prompt_canonical(tok, scoring_prompt, device=self.bundle.device)
            pos = int(enc["input_ids"].shape[1] - 1)
            return um.Prepared(text=text, task=task, prompt=prompt, enc=enc, pos=pos)
        if task != "self":
            raise ValueError("生成段階の位置(pre_V、pre_A)は self 課題だけを扱う")
        if not self._stage_checked:
            validate_stage_index_invariance_canonical(
                tok, prompt, build_va_candidates(), list(um.STAGES[1:])
            )
            self._stage_checked = True
        full_ids, cand_start = prepare_joint_sequence_with_boundary(
            prompt=scoring_prompt, candidate=scoring_template, tokenizer=tok
        )
        cand_tokens = tok.encode(scoring_template, add_special_tokens=False)
        offsets = get_generation_stage_tokens(cand_tokens, tok, candidate_str=scoring_template)
        t_idx = resolve_joint_stage_index(cand_start, stage, offsets, len(full_ids))
        ids = torch.tensor([full_ids], dtype=torch.long, device=self.bundle.device)
        enc = {"input_ids": ids, "attention_mask": torch.ones_like(ids)}
        return um.Prepared(
            text=text,
            task=task,
            prompt=prompt,
            enc=enc,
            pos=int(t_idx),
            stage=stage,
            joint={
                "cand_start": int(cand_start),
                "seq_len": len(full_ids),
                "stage_offsets": offsets,
            },
        )

    def generate_greedy(self, prep: um.Prepared, max_new_tokens: int = 50) -> str:
        """決定論的な greedy 生成(do_sample=False)。

        H100(Hopper) + bf16 の SDPA(FlashAttention/cuDNN) や cuBLAS の非決定的カーネルによる
        1 ULP 揺らぎで argmax が 2 回目で変わる現象(G4 の repro_check 失敗)を防ぐため、
        生成中のみ決定論的な Math SDPA カーネルと deterministic algorithms を有効化し、
        終了後に必ず元の設定へ復元する。
        """
        import torch
        from torch.nn.attention import SDPBackend, sdpa_kernel

        tok = self.bundle.tokenizer
        prev_det = torch.are_deterministic_algorithms_enabled()
        prev_warn = torch.is_deterministic_algorithms_warn_only_enabled()
        try:
            torch.use_deterministic_algorithms(True, warn_only=True)
            with torch.no_grad(), sdpa_kernel(SDPBackend.MATH):
                out = self.bundle.model.generate(
                    **prep.enc,
                    max_new_tokens=int(max_new_tokens),
                    do_sample=False,
                    pad_token_id=tok.eos_token_id,
                )
        finally:
            torch.use_deterministic_algorithms(prev_det, warn_only=prev_warn)
        new_ids = out[0][prep.enc["input_ids"].shape[1] :]
        return tok.decode(new_ids, skip_special_tokens=True)

    def model_info(self) -> dict[str, Any]:
        info = super().model_info()
        info["prompt_format"] = self.format_type
        info["greedy_sdpa_backend"] = "MATH"
        return info
