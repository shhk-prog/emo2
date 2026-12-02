"""U0 共通基盤(追加): 固定 revision のモデル読込、RQ1 と同じ pair 分割、活性の捕捉と置換。

G2・G3・G5 の GPU 経路が共有する薄いラッパー。既存の ``hooks.py``、``likelihood.py``、
``prompts.py``、
``models/registry.py`` を呼ぶだけで、RQ1 本体は変更しない。実験の中身(どの置換を、どの順で行うか)は
各実験のスクリプトが持つ。実験側は ``Engine`` の窓口(``prepare`` / ``capture`` / ``expected`` など)
だけに
依存するので、CPU テストでは ``Engine`` を線形の偽物に差し替えて、実験の論理を検証できる。

位置(stage):
- ``prompt_end``: プロンプトの最後のトークン(G2・G3 の主たる位置)。
- ``pre_V`` / ``pre_A``: 生成段階の位置。RQ2 と同じく、正準の中立候補 {"valence":5,"arousal":5} を
  teacher-forced にした joint sequence 上の絶対トークン位置(``generation_patch`` で介入する)。

このモジュールの GPU 関数(``load_pinned_model``)は、テストからは呼ばない。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
import pandas as pd

TASKS = ("self", "reader", "topic")
STAGES = ("prompt_end", "pre_V", "pre_A")
TEMPLATE_CANDIDATE_INDEX = 40  # build_va_candidates()[40] == {"valence": 5, "arousal": 5}


class Engine(Protocol):
    """実験が使うモデルの窓口。HFEngine(実機)と、テスト用の偽物が実装する。"""

    layer: int

    def prepare(self, text: str, task: str, stage: str = "prompt_end") -> Any: ...

    def capture(self, prep: Any, layer: int | None = None) -> np.ndarray: ...

    def capture_for_patch(self, prep: Any, layer: int | None = None) -> np.ndarray: ...

    def validate_numerics(self, items: list[tuple[str, str]]) -> dict[str, Any]: ...

    def capture_all_layers(self, prep: Any) -> np.ndarray: ...

    def expected(
        self,
        prep: Any,
        *,
        layer: int | None = None,
        patch: np.ndarray | None = None,
        inject: dict[str, Any] | None = None,
        tag: dict[str, Any] | None = None,
    ) -> ExpectedResult: ...

    def topic_probs(
        self, prep: Any, *, layer: int | None = None, inject: dict[str, Any] | None = None
    ) -> np.ndarray: ...


@dataclass
class ExpectedResult:
    """1 回の尤度計算の結果。log_lik は候補ごとの(トークン平均の)対数尤度。"""

    ev: float
    ea: float
    log_lik: np.ndarray


@dataclass
class Prepared:
    text: str
    task: str
    prompt: str
    enc: Any
    pos: int
    stage: str = "prompt_end"
    joint: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelBundle:
    tokenizer: Any
    model: Any
    adapter: Any
    device: str
    dtype: Any
    model_id: str
    revision: str


CAPTURE_MODES = ("legacy_single", "batch_aligned")


@dataclass(frozen=True)
class Numerics:
    """数値計算の規約(``spec.numerics``)。科学的な estimand は変えない。

    - ``legacy_single``: 置換用の活性を、プロンプトだけの前向き計算(1, T)で取る(従来の実装)。
    - ``batch_aligned``: 置換用の活性を、尤度計算と同じ形(候補のバッチ、固定長 ``pad_to``)の前向き
      計算の中で取る。bf16 では、同じ位置の活性の丸めが前向き計算の形で変わるため、置換する活性と
      置換される側の前向き計算の形を揃える。尤度計算もすべて ``pad_to`` に揃える。
    """

    capture_mode: str = "legacy_single"
    pad_to: int | None = None

    def __post_init__(self) -> None:
        if self.capture_mode not in CAPTURE_MODES:
            raise ValueError(f"capture_mode が不正: {self.capture_mode!r}(許可: {CAPTURE_MODES})")
        if self.capture_mode == "batch_aligned":
            if not isinstance(self.pad_to, int) or isinstance(self.pad_to, bool) or self.pad_to < 1:
                raise ValueError("batch_aligned には正の整数の pad_to が必要")
        elif self.pad_to is not None:
            raise ValueError("legacy_single では pad_to を指定しない")

    @classmethod
    def from_spec(cls, spec: dict[str, Any]) -> Numerics:
        """``spec`` の ``numerics`` 節から作る。節がなければ従来の実装(legacy_single)。"""
        sec = spec.get("numerics")
        if sec is None:
            return cls()
        unknown = set(sec) - {"capture_mode", "pad_to"}
        if unknown:
            raise ValueError(f"numerics に未知の項目: {sorted(unknown)}")
        return cls(capture_mode=sec.get("capture_mode", "legacy_single"), pad_to=sec.get("pad_to"))

    def as_dict(self) -> dict[str, Any]:
        return {"capture_mode": self.capture_mode, "pad_to": self.pad_to}


class PadToTooSmallError(ValueError):
    """固定長 pad_to が、結合列の最大長より短い。"""


def build_joint_batch(
    tokenizer: Any, prompt: str, cand_strings: list[str], pad_to: int | None = None
) -> tuple[list[list[int]], list[int], int, int]:
    """候補ごとの結合列と、バッチの長さ。``likelihood.py`` の手順(境界の正準化、strict prefix)。

    戻り値: (結合列の一覧, 候補の開始位置の一覧, パディング後の長さ, pad_token_id)。
    ``pad_to`` が None なら、バッチ内の最大長(従来と同じ)。
    """
    from affective_empathy_eval.likelihood import (
        canonicalize_prompt_candidate_boundary,
        prepare_joint_sequence_with_boundary,
    )

    seqs: list[list[int]] = []
    starts: list[int] = []
    for c in cand_strings:
        scoring_prompt, scoring_c = canonicalize_prompt_candidate_boundary(prompt, c)
        if scoring_prompt + scoring_c != prompt + c:
            raise AssertionError("境界の正準化が文字列の不変性を破った")
        ids, start = prepare_joint_sequence_with_boundary(
            prompt=scoring_prompt,
            candidate=scoring_c,
            tokenizer=tokenizer,
            delimiter="",
            require_strict_prefix=True,
        )
        seqs.append(ids)
        starts.append(start)
    longest = max(len(x) for x in seqs)
    if pad_to is None:
        length = longest
    else:
        if int(pad_to) < longest:
            raise PadToTooSmallError(f"pad_to={pad_to} が結合列の最大長 {longest} より短い")
        length = int(pad_to)
    pad_id = (
        tokenizer.pad_token_id
        if tokenizer.pad_token_id is not None
        else (tokenizer.eos_token_id or 0)
    )
    return seqs, starts, length, int(pad_id)


def _pad_tensors(seqs, length, pad_id, device):
    import torch

    inp = torch.tensor([x + [pad_id] * (length - len(x)) for x in seqs], dtype=torch.long)
    att = torch.tensor([[1] * len(x) + [0] * (length - len(x)) for x in seqs], dtype=torch.long)
    return inp.to(device), att.to(device)


def score_candidates_padded(
    model: Any,
    tokenizer: Any,
    prompt: str,
    cand_strings: list[str],
    *,
    batch_size: int = 81,
    pad_to: int | None = None,
    forward_ctx: Any = None,
    normalize_length: bool = True,
    temperature: float = 1.0,
    raw_recorder: Any = None,
) -> tuple[np.ndarray, np.ndarray]:
    """``compute_sequence_likelihoods_for_candidates``(prompt_end の置換・注入の経路)と同じ計算を、
    固定長 ``pad_to`` に右詰めして行う。``pad_to=None`` では従来の結果と一致する(テストで検証)。

    ``forward_ctx``: 引数なしで呼ぶと、前向き計算の周りで使う context manager(フックの登録)を返す。
    ``generation_patch``(生成段階の位置)はこの関数の対象外。
    """
    import torch
    import torch.nn.functional as functional

    from affective_empathy_eval.likelihood import validate_sequence_likelihood_protocol

    validate_sequence_likelihood_protocol(
        normalize_length=normalize_length, temperature=temperature
    )
    n = len(cand_strings)
    seqs_all, starts_all, _, _ = build_joint_batch(tokenizer, prompt, cand_strings, pad_to)
    pad_id = (
        tokenizer.pad_token_id
        if tokenizer.pad_token_id is not None
        else (tokenizer.eos_token_id or 0)
    )
    device = next(model.parameters()).device
    log_ll = np.zeros(n, dtype=np.float64)
    raw_sum = np.zeros(n, dtype=np.float64)
    raw_len = np.zeros(n, dtype=np.int64)
    raw_scored = np.zeros(n, dtype=np.int64)
    for b0 in range(0, n, batch_size):
        b1 = min(b0 + batch_size, n)
        seqs, starts = seqs_all[b0:b1], starts_all[b0:b1]
        length = int(pad_to) if pad_to is not None else max(len(x) for x in seqs)
        inp, att = _pad_tensors(seqs, length, pad_id, device)
        with torch.no_grad():
            if forward_ctx is not None:
                with forward_ctx():
                    outputs = model(input_ids=inp, attention_mask=att)
            else:
                outputs = model(input_ids=inp, attention_mask=att)
            logits = outputs.logits
            min_step = max(0, min(starts) - 1)
            if min_step < logits.shape[1] - 1:
                log_probs = functional.log_softmax(logits[:, min_step:-1, :].float(), dim=-1)
            else:
                log_probs = None
        for i, (ids, c_start) in enumerate(zip(seqs, starts)):
            cand_tokens = ids[c_start:]
            c_len = len(cand_tokens)
            vals = []
            for j, tid in enumerate(cand_tokens):
                rel = (c_start - 1 + j) - min_step
                if log_probs is not None and 0 <= rel < log_probs.shape[1]:
                    vals.append(log_probs[i, rel, tid].item())
            seq_ll = sum(vals) if vals else -100.0
            raw_sum[b0 + i], raw_len[b0 + i], raw_scored[b0 + i] = seq_ll, c_len, len(vals)
            if normalize_length and c_len > 0:
                seq_ll /= c_len
            log_ll[b0 + i] = seq_ll
        del outputs, logits, log_probs
    l_max = np.max(log_ll)
    e = np.exp((log_ll - l_max) / max(float(temperature), 1e-6))
    probs = e / np.sum(e)
    if raw_recorder is not None:
        raw_recorder(
            {
                "sum_log_likelihood": raw_sum,
                "n_candidate_tokens": raw_len,
                "n_scored_tokens": raw_scored,
                "mean_log_likelihood": log_ll.copy(),
            }
        )
    return log_ll, probs


def split_pairs_rq1(
    df: pd.DataFrame, train_ratio: float, seed: int, pair_col: str = "pair_id"
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """RQ1 と同じ pair_id 単位の分割(``run_rq1_state_induction`` のインライン処理と同じ手順)。

    RandomState(seed) で pair_id の一覧(出現順)をシャッフルし、先頭 round(N × train_ratio) を
    train とする。RQ1 の train 134 / test 58 を再現するために、手順を変えてはならない。
    """
    if pair_col not in df.columns or df[pair_col].nunique() <= 1:
        raise ValueError("pair_id が 2 つ以上必要(本番の分割)")
    rng = np.random.RandomState(int(seed))
    unique_pairs = list(df[pair_col].unique())
    rng.shuffle(unique_pairs)
    n_train = max(1, int(round(len(unique_pairs) * float(train_ratio))))
    train_pairs = set(unique_pairs[:n_train])
    mask = df[pair_col].isin(train_pairs)
    return df[mask].copy().reset_index(drop=True), df[~mask].copy().reset_index(drop=True)


def load_pinned_model(
    model_id: str, device: str, *, models_config: str | None = None
) -> ModelBundle:
    """``configs/models.yaml`` の pinned revision でモデルを読む(GPU。テストでは呼ばない)。

    revision がレジストリにない場合は拒否する(本番は revision 必須)。
    """
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from affective_empathy_eval.models.adapters import get_model_adapter
    from affective_empathy_eval.models.registry import get_registry

    registry = get_registry(models_config) if models_config else get_registry()
    fam_cfg = registry.get_family_by_model_id(model_id)
    revision = None
    if fam_cfg:
        for role in ("instruct", "base"):
            spec = fam_cfg.get_model_spec(role)
            if spec.model_id == model_id:
                revision = spec.revision
                break
    if not revision:
        raise ValueError(f"{model_id} の pinned revision がレジストリにない(本番は revision 必須)")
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
        torch_dtype=dtype,
        device_map=device if is_cuda else None,
        trust_remote_code=True,
    )
    model.eval()
    return ModelBundle(
        tokenizer=tokenizer,
        model=model,
        adapter=get_model_adapter(model, fam_cfg),
        device=device,
        dtype=dtype,
        model_id=model_id,
        revision=revision,
    )


class HFEngine:
    """実機の Engine。フック点は POST_MLP_RESID に固定する。層は呼び出しごとに指定できる。"""

    def __init__(
        self,
        bundle: ModelBundle,
        layer: int,
        *,
        space: str = "va81",
        batch_size: int = 81,
        recorder: Any = None,
        numerics: Numerics | None = None,
    ):
        from affective_empathy_eval.likelihood import build_va_candidates, build_vad_candidates
        from affective_empathy_eval.models.hooks import HookPoint
        from affective_empathy_eval.prompts import TOPIC_OPTIONS

        self.bundle = bundle
        self.layer = int(layer)
        self.hook_point = HookPoint.POST_MLP_RESID
        self.batch_size = int(batch_size)
        self.recorder = recorder
        self.numerics = numerics or Numerics()
        self.numerics_stats: dict[str, Any] = {"max_capture_row_spread": 0.0, "n_batch_captures": 0}
        if space not in ("va81", "vad729"):
            raise ValueError(f"space が不正: {space}")
        self.space = space
        self.candidates = build_va_candidates() if space == "va81" else build_vad_candidates()
        self.topic_candidates = [f'{{"topic": "{opt}"}}' for opt in TOPIC_OPTIONS]
        self._stage_checked = False

    @property
    def n_layers(self) -> int:
        return int(self.bundle.adapter.get_num_layers())

    # ------------------------------------------------------------------ 準備
    def prepare(self, text: str, task: str, stage: str = "prompt_end") -> Prepared:
        import torch

        from affective_empathy_eval.likelihood import (
            build_va_candidates,
            prepare_joint_sequence_with_boundary,
            resolve_joint_stage_index,
        )
        from affective_empathy_eval.prompts import (
            TaskType,
            build_prompt,
            encode_prompt_canonical,
            find_semantic_anchors,
            get_generation_stage_tokens,
            validate_stage_index_invariance,
        )

        mapping = {
            "self": TaskType.SELF,
            "reader": TaskType.READER,
            "topic": TaskType.CONTROL_TOPIC,
        }
        if task not in mapping:
            raise ValueError(f"task が不正: {task}")
        if stage not in STAGES:
            raise ValueError(f"stage が不正: {stage}")
        tok = self.bundle.tokenizer
        prompt = build_prompt(text, task=mapping[task], format_type="chat", tokenizer=tok)
        if stage == "prompt_end":
            enc = encode_prompt_canonical(tok, prompt, device=self.bundle.device)
            anchors = find_semantic_anchors(enc["input_ids"][0].tolist(), tok, text)
            return Prepared(
                text=text, task=task, prompt=prompt, enc=enc, pos=int(anchors["prompt_end"])
            )
        if task != "self":
            raise ValueError("生成段階の位置(pre_V、pre_A)は self 課題だけを扱う")
        template = build_va_candidates()[TEMPLATE_CANDIDATE_INDEX]["json_str"]
        if (
            not self._stage_checked
        ):  # 81 候補すべてで位置が不変であることを 1 度だけ検証する(RQ2 と同じ)
            validate_stage_index_invariance(tok, prompt, build_va_candidates(), list(STAGES[1:]))
            self._stage_checked = True
        full_ids, cand_start = prepare_joint_sequence_with_boundary(
            prompt=prompt, candidate=template, tokenizer=tok
        )
        cand_tokens = tok.encode(template, add_special_tokens=False)
        offsets = get_generation_stage_tokens(cand_tokens, tok, candidate_str=template)
        t_idx = resolve_joint_stage_index(cand_start, stage, offsets, len(full_ids))
        ids = torch.tensor([full_ids], dtype=torch.long, device=self.bundle.device)
        enc = {"input_ids": ids, "attention_mask": torch.ones_like(ids)}
        return Prepared(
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

    # ------------------------------------------------------------------ 数値規約
    def validate_numerics(self, items: list[tuple[str, str]]) -> dict[str, Any]:
        """(文, 課題)の一覧について、結合列の最大長を調べ、``pad_to`` が足りるか検証する。

        モデルは使わない(tokenizer のみ)。足りなければ ``PadToTooSmallError``(暗黙に切り詰めない)。
        計算の前に呼ぶ。課題ごとに使う候補集合で調べる(self・reader は 81 候補、topic は 4 候補)。
        生成段階(pre_V、pre_A)も、同じプロンプトと 81 候補を使うので、この検査で足りる。
        """
        report: dict[str, Any] = dict(self.numerics.as_dict())
        if self.numerics.capture_mode != "batch_aligned":
            return report
        va_strings = [c["json_str"] for c in self.candidates]
        longest, n = 0, 0
        by_task: dict[str, int] = {}
        for text, task in items:
            prep = self.prepare(text, task)
            cand_strings = self.topic_candidates if task == "topic" else va_strings
            _, _, length, _ = build_joint_batch(
                self.bundle.tokenizer, prep.prompt, cand_strings, pad_to=None
            )
            longest, n = max(longest, length), n + 1
            by_task[task] = max(by_task.get(task, 0), length)
        if longest > int(self.numerics.pad_to):
            raise PadToTooSmallError(
                f"pad_to={self.numerics.pad_to} が、全テキストの結合列の最大長 {longest} より短い"
            )
        report.update(
            {"max_joint_length": longest, "n_checked": n, "max_joint_length_by_task": by_task}
        )
        return report

    def capture_for_patch(self, prep: Prepared, layer: int | None = None) -> np.ndarray:
        """置換・方向推定に使う活性。``numerics`` に従い、従来の単独 capture かバッチ内 capture。"""
        if self.numerics.capture_mode == "batch_aligned":
            return self.capture_in_batch(prep, layer)
        return self.capture(prep, layer)

    def capture_in_batch(self, prep: Prepared, layer: int | None = None) -> np.ndarray:
        """尤度計算と同じ形(候補のバッチ、固定長 ``pad_to``)の前向き計算の中で、活性を取る。

        81 行は同じ prompt なので、``prompt_end`` の活性は行によらず同じ(行間の差を記録する)。
        生成段階(pre_V、pre_A)は、``prep.pos``(結合列の絶対位置。全候補で共通)の活性で、
        中立テンプレートの候補の行(``TEMPLATE_CANDIDATE_INDEX``)を返す。pre_V は V の値の前なので
        行間で同じ。pre_A は V の値の後ろなので、候補ごとに異なる(設計の性質)。
        """
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager

        layer_idx = self.layer if layer is None else int(layer)
        cand_strings = [c["json_str"] for c in self.candidates][: self.batch_size]
        seqs, _starts, length, pad_id = build_joint_batch(
            self.bundle.tokenizer, prep.prompt, cand_strings, self.numerics.pad_to
        )
        device = next(self.bundle.model.parameters()).device
        inp, att = _pad_tensors(seqs, length, pad_id, device)
        with torch.no_grad(), ActivationHookManager(self.bundle.adapter) as hm:
            hm.register_capture_hook(
                layer_idx=layer_idx,
                hook_point=self.hook_point,
                token_indices=prep.pos,
                key="h",
            )
            _ = self.bundle.model(input_ids=inp, attention_mask=att)
            rows = hm.captured_activations["h"].cpu().float().numpy()
        rows = rows.reshape(len(seqs), -1)
        st = self.numerics_stats
        st["n_batch_captures"] = int(st["n_batch_captures"]) + 1
        if prep.stage == "prompt_end":
            row = 0  # 全候補が同じ prompt なので、行によらず同じ
        else:
            # 生成段階: 従来の capture は、中立テンプレート({"valence":5,"arousal":5})の結合列を
            # 単独で前向き計算した活性。バッチ内でも、テンプレートの候補の行を使う(estimand 維持)。
            row = TEMPLATE_CANDIDATE_INDEX
            if len(seqs) <= row:
                raise ValueError(
                    f"バッチ内 capture に、テンプレートの候補(index {row})が含まれない"
                    f"(batch_size={self.batch_size})"
                )
        spread = float(np.abs(rows - rows[row]).max())
        if prep.stage == "pre_A":
            # pre_A は V の値の後ろの位置で、候補(V の値)ごとに活性が異なるのは設計の性質。
            # 行間の差は異常ではないので、別に記録する(max_capture_row_spread には入れない)
            st["pre_A_row_spread"] = max(float(st.get("pre_A_row_spread", 0.0)), spread)
        else:
            st["max_capture_row_spread"] = max(float(st["max_capture_row_spread"]), spread)
        return rows[row]

    # ------------------------------------------------------------------ 部位(複数層・複数トークン)
    def site_positions(self, prep: Prepared, span_len: int) -> list[int]:
        """置換するトークン位置。``span_len=1`` は ``prep.pos`` の 1 トークン(従来と同じ)。

        ``span_len>1`` は、位置を終点とする直前 ``span_len`` トークン(終点整列窓)。刺激文の長さが
        ペアごとに違うので、先頭からではなく終点をそろえる。生成段階(pre_V、pre_A)では、候補の
        開始位置(``candidate_start``)より前(プロンプト側)には広げない。
        """
        n = int(span_len)
        if n < 1:
            raise ValueError("span_len は 1 以上")
        lo = max(0, prep.pos - n + 1)
        if prep.stage != "prompt_end":
            lo = max(lo, int(prep.joint["cand_start"]))
        return list(range(lo, prep.pos + 1))

    def _capture_site_raw(self, prep: Prepared, layers: list[int], positions: list[int]):
        """バッチ内 capture の生の配列 (n_layers, B, n_tokens, D)。行間の差も記録する。"""
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager

        if self.numerics.capture_mode != "batch_aligned":
            raise RuntimeError("capture_site は batch_aligned だけ(置換と同じ前向き計算の形が必要)")
        cand_strings = [c["json_str"] for c in self.candidates][: self.batch_size]
        seqs, _starts, length, pad_id = build_joint_batch(
            self.bundle.tokenizer, prep.prompt, cand_strings, self.numerics.pad_to
        )
        device = next(self.bundle.model.parameters()).device
        inp, att = _pad_tensors(seqs, length, pad_id, device)
        with torch.no_grad(), ActivationHookManager(self.bundle.adapter) as hm:
            for li in layers:
                hm.register_capture_hook(
                    layer_idx=int(li),
                    hook_point=self.hook_point,
                    token_indices=list(positions),
                    key=f"L{int(li)}",
                )
            _ = self.bundle.model(input_ids=inp, attention_mask=att)
            per_layer = [
                hm.captured_activations[f"L{int(li)}"].cpu().float().numpy() for li in layers
            ]
        arr = np.stack(per_layer)  # (n_layers, B, n_tok, D)
        row = 0 if prep.stage == "prompt_end" else TEMPLATE_CANDIDATE_INDEX
        if arr.shape[1] <= row:
            raise ValueError(
                f"バッチ内 capture に行 {row} が含まれない(batch_size={self.batch_size})"
            )
        spread = float(np.abs(arr - arr[:, row : row + 1]).max())
        st = self.numerics_stats
        st["n_batch_captures"] = int(st["n_batch_captures"]) + 1
        if prep.stage == "pre_A":
            st["pre_A_row_spread"] = max(float(st.get("pre_A_row_spread", 0.0)), spread)
        else:
            st["max_capture_row_spread"] = max(float(st["max_capture_row_spread"]), spread)
        return arr, row

    def capture_site(self, prep: Prepared, layers: list[int], positions: list[int]) -> np.ndarray:
        """複数層・複数トークンの活性 (n_layers, n_tokens, D)。batch_aligned の前向き計算で取る。

        ``capture_in_batch`` と同じ規約: prompt_end は行によらず同じ(行 0)。生成段階は、中立
        テンプレートの候補の行(``TEMPLATE_CANDIDATE_INDEX``)を返す。
        """
        arr, row = self._capture_site_raw(prep, layers, positions)
        return np.asarray(arr[:, row], dtype=np.float32)

    def capture_site_rows(
        self, prep: Prepared, layers: list[int], positions: list[int]
    ) -> np.ndarray:
        """候補の行ごとの活性 (B, n_layers, n_tokens, D)(B は候補数)。pre_A の row-wise 置換用。

        pre_A は V の値の後ろの位置で、活性が候補ごとに異なる。行ごとに保存すれば、候補 r の行に
        同じ候補 r の状態を置換できる(自己活性の置換が全候補で clean と一致する)。
        """
        arr, _row = self._capture_site_raw(prep, layers, positions)
        return np.ascontiguousarray(arr.transpose(1, 0, 2, 3), dtype=np.float32)

    def expected_site(
        self,
        prep: Prepared,
        *,
        layers: list[int],
        positions: list[int],
        patch: np.ndarray | None = None,
        tag: dict[str, Any] | None = None,
    ) -> ExpectedResult:
        """複数層・複数トークンの置換(patch は (n_layers, n_tokens, D))。patch=None は clean。

        ``batch_aligned`` の ``expected`` と同じ固定長・同じフック(``register_patch_hook``)。
        """
        import torch

        from affective_empathy_eval.likelihood import compute_expected_va
        from affective_empathy_eval.models.hooks import ActivationHookManager

        if self.numerics.capture_mode != "batch_aligned":
            raise RuntimeError("expected_site は batch_aligned だけ")
        row_wise = False
        if patch is not None:
            patch = np.asarray(patch, dtype=np.float32)
            if patch.ndim == 4:
                # 候補の行ごとの置換 (B, 層数, トークン数, D)。B は候補数(1 バッチに収まること)
                row_wise = True
                if patch.shape[0] != len(self.candidates) or len(self.candidates) > self.batch_size:
                    raise ValueError(
                        f"行ごとの patch の行数 {patch.shape[0]} が候補数 {len(self.candidates)}"
                        f"(batch_size={self.batch_size})と一致しない"
                    )
                shape_lt = patch.shape[1:3]
            else:
                shape_lt = patch.shape[:2]
            if shape_lt != (len(layers), len(positions)):
                raise ValueError(
                    f"patch の形 {shape_lt} が (層数, トークン数)="
                    f"({len(layers)}, {len(positions)}) と一致しない"
                )

        def forward_ctx():
            hm = ActivationHookManager(self.bundle.adapter)
            for i, li in enumerate(layers):
                hm.register_patch_hook(
                    layer_idx=int(li),
                    patch_tensor=torch.tensor(
                        patch[:, i] if row_wise else patch[i], device=self.bundle.device
                    ),
                    token_indices=list(positions),
                    hook_point=self.hook_point,
                )
            return hm

        cand_strings = [c["json_str"] for c in self.candidates]
        if patch is not None and prep.stage != "prompt_end":
            seqs, _, _, _ = build_joint_batch(
                self.bundle.tokenizer, prep.prompt, cand_strings, self.numerics.pad_to
            )
            for seq in seqs:
                if max(positions) >= len(seq):
                    raise ValueError(
                        f"Generation-stage patch index {max(positions)} exceeds joint length "
                        f"{len(seq)}."
                    )
        recorder = None
        if self.recorder is not None:
            tag_ = dict(tag or {})
            recorder = lambda raw: self.recorder({**tag_, **raw})  # noqa: E731
        log_ll, _probs = score_candidates_padded(
            self.bundle.model,
            self.bundle.tokenizer,
            prep.prompt,
            cand_strings,
            batch_size=self.batch_size,
            pad_to=self.numerics.pad_to,
            forward_ctx=forward_ctx if patch is not None else None,
            raw_recorder=recorder,
        )
        ev, ea = compute_expected_va(log_ll, self.candidates)
        return ExpectedResult(
            ev=float(ev), ea=float(ea), log_lik=np.asarray(log_ll, dtype=np.float64)
        )

    # ------------------------------------------------------------------ 捕捉
    def capture(self, prep: Prepared, layer: int | None = None) -> np.ndarray:
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager

        layer_idx = self.layer if layer is None else int(layer)
        with torch.no_grad(), ActivationHookManager(self.bundle.adapter) as hm:
            hm.register_capture_hook(
                layer_idx=layer_idx, hook_point=self.hook_point, token_indices=prep.pos, key="h"
            )
            _ = self.bundle.model(**prep.enc)
            return hm.captured_activations["h"].cpu().float().numpy().ravel()

    def capture_all_layers(self, prep: Prepared) -> np.ndarray:
        """全層の活性(L, D)を 1 回の前向き計算で取得する。"""
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager

        n_layers = self.bundle.adapter.get_num_layers()
        with torch.no_grad(), ActivationHookManager(self.bundle.adapter) as hm:
            for layer_idx in range(n_layers):
                hm.register_capture_hook(
                    layer_idx=layer_idx,
                    hook_point=self.hook_point,
                    token_indices=prep.pos,
                    key=f"L{layer_idx}",
                )
            _ = self.bundle.model(**prep.enc)
            rows = [
                hm.captured_activations[f"L{i}"].cpu().float().numpy().ravel()
                for i in range(n_layers)
            ]
        return np.stack(rows)

    # ------------------------------------------------------------------ 尤度
    def _generation_patch(self, prep, layer_idx, patch, inject):
        import torch

        gp: dict[str, Any] = {
            "adapter": self.bundle.adapter,
            "layer_idx": layer_idx,
            "token_index": prep.pos,
            "hook_point": self.hook_point,
        }
        if inject is not None:
            gp.update(
                direction=np.asarray(inject["direction"], dtype=np.float32),
                alpha=float(inject["alpha"]),
                hidden_std=float(inject["hidden_std"]),
                mode="inject",
            )
        else:
            gp.update(
                patch_tensor=torch.tensor(
                    np.asarray(patch, dtype=np.float32), device=self.bundle.device
                ),
                mode="replace",
            )
        return gp

    def _run(self, prep, candidates, *, layer, patch, inject, recorder):
        import torch

        from affective_empathy_eval.likelihood import compute_sequence_likelihoods_for_candidates
        from affective_empathy_eval.models.hooks import ActivationHookManager

        if patch is not None and inject is not None:
            raise ValueError("patch と inject は同時に指定できない")
        layer_idx = self.layer if layer is None else int(layer)
        if self.numerics.capture_mode == "batch_aligned":
            return self._run_aligned(prep, candidates, layer_idx, patch, inject, recorder)
        common = dict(
            model=self.bundle.model,
            tokenizer=self.bundle.tokenizer,
            prompt=prep.prompt,
            candidates=candidates,
            device=self.bundle.device,
            batch_size=self.batch_size,
            raw_recorder=recorder,
        )
        if prep.stage != "prompt_end":
            gp = None
            if patch is not None or inject is not None:
                gp = self._generation_patch(prep, layer_idx, patch, inject)
            return compute_sequence_likelihoods_for_candidates(generation_patch=gp, **common)
        with torch.no_grad(), ActivationHookManager(self.bundle.adapter) as hm:
            if patch is not None:
                hm.register_patch_hook(
                    layer_idx=layer_idx,
                    patch_tensor=torch.tensor(
                        np.asarray(patch, dtype=np.float32), device=self.bundle.device
                    ),
                    token_indices=prep.pos,
                    hook_point=self.hook_point,
                )
            elif inject is not None:
                hm.register_direction_intervention_hook(
                    layer_idx=layer_idx,
                    direction=np.asarray(inject["direction"], dtype=np.float32),
                    alpha=float(inject["alpha"]),
                    hidden_std=float(inject["hidden_std"]),
                    token_indices=prep.pos,
                    hook_point=self.hook_point,
                    mode="inject",
                )
            return compute_sequence_likelihoods_for_candidates(**common)

    def _run_aligned(self, prep, candidates, layer_idx, patch, inject, recorder):
        """batch_aligned: 固定長 ``pad_to`` で、同じ置換・注入のフックを使って尤度を計算する。

        prompt_end も生成段階(pre_V、pre_A)も、フックは ``prep.pos`` の 1 トークン(従来の
        ``generation_patch`` と同じ位置・対象)。マスクは右詰めのパディング(従来と同じ)。
        """
        import torch

        from affective_empathy_eval.models.hooks import ActivationHookManager

        def forward_ctx():
            hm = ActivationHookManager(self.bundle.adapter)
            if patch is not None:
                hm.register_patch_hook(
                    layer_idx=layer_idx,
                    patch_tensor=torch.tensor(
                        np.asarray(patch, dtype=np.float32), device=self.bundle.device
                    ),
                    token_indices=prep.pos,
                    hook_point=self.hook_point,
                )
            elif inject is not None:
                hm.register_direction_intervention_hook(
                    layer_idx=layer_idx,
                    direction=np.asarray(inject["direction"], dtype=np.float32),
                    alpha=float(inject["alpha"]),
                    hidden_std=float(inject["hidden_std"]),
                    token_indices=prep.pos,
                    hook_point=self.hook_point,
                    mode="inject",
                )
            return hm

        cand_strings = [c["json_str"] if isinstance(c, dict) else str(c) for c in candidates]
        if (patch is not None or inject is not None) and prep.stage != "prompt_end":
            seqs, _, _, _ = build_joint_batch(
                self.bundle.tokenizer, prep.prompt, cand_strings, self.numerics.pad_to
            )
            for seq in seqs:  # 従来の generation_patch と同じ検査
                if prep.pos >= len(seq):
                    raise ValueError(
                        f"Generation-stage patch index {prep.pos} exceeds joint length {len(seq)}."
                    )
        return score_candidates_padded(
            self.bundle.model,
            self.bundle.tokenizer,
            prep.prompt,
            cand_strings,
            batch_size=self.batch_size,
            pad_to=self.numerics.pad_to,
            forward_ctx=forward_ctx if (patch is not None or inject is not None) else None,
            raw_recorder=recorder,
        )

    def expected(
        self,
        prep: Prepared,
        *,
        layer: int | None = None,
        patch: np.ndarray | None = None,
        inject: dict[str, Any] | None = None,
        tag: dict[str, Any] | None = None,
    ) -> ExpectedResult:
        from affective_empathy_eval.likelihood import compute_expected_va

        recorder = None
        if self.recorder is not None:
            tag_ = dict(tag or {})
            recorder = lambda raw: self.recorder({**tag_, **raw})  # noqa: E731
        log_ll, _probs = self._run(
            prep, self.candidates, layer=layer, patch=patch, inject=inject, recorder=recorder
        )
        ev, ea = compute_expected_va(log_ll, self.candidates)
        return ExpectedResult(
            ev=float(ev), ea=float(ea), log_lik=np.asarray(log_ll, dtype=np.float64)
        )

    def generate_greedy(self, prep: Prepared, max_new_tokens: int = 50) -> str:
        """greedy(do_sample=False)の自由生成。生成された部分だけを復号し、加工せずに返す(raw_text)。

        既存の ``evaluate_generative`` と同じ設定(pad_token_id=eos)。ただし、strip はしない。
        """
        import torch

        tok = self.bundle.tokenizer
        with torch.no_grad():
            out = self.bundle.model.generate(
                **prep.enc,
                max_new_tokens=int(max_new_tokens),
                do_sample=False,
                pad_token_id=tok.eos_token_id,
            )
        new_ids = out[0][prep.enc["input_ids"].shape[1] :]
        return tok.decode(new_ids, skip_special_tokens=True)

    def model_info(self) -> dict[str, Any]:
        """モデル(ID、revision)、tokenizer、チャットテンプレートの識別(manifest に記録する)。"""
        import hashlib

        tok = self.bundle.tokenizer
        template = getattr(tok, "chat_template", None) or ""
        return {
            "model_id": self.bundle.model_id,
            "revision": self.bundle.revision,
            "dtype": str(self.bundle.dtype),
            "tokenizer_class": type(tok).__name__,
            "tokenizer_vocab_size": int(len(tok)) if hasattr(tok, "__len__") else None,
            "chat_template_sha256": hashlib.sha256(str(template).encode("utf-8")).hexdigest(),
            "attn_implementation": getattr(
                getattr(self.bundle.model, "config", None), "_attn_implementation", None
            ),
            "numerics": {**self.numerics.as_dict(), **self.numerics_stats},
        }

    def topic_probs(
        self, prep: Prepared, *, layer: int | None = None, inject: dict[str, Any] | None = None
    ) -> np.ndarray:
        """TOPIC 候補(4 つ)の確率分布(prompt_end の位置だけ。話題統制の TVD に使う)。"""
        if prep.stage != "prompt_end":
            raise ValueError("話題統制は prompt_end だけで定義される")
        _ll, probs = self._run(
            prep, self.topic_candidates, layer=layer, patch=None, inject=inject, recorder=None
        )
        return np.asarray(probs, dtype=np.float64)


def pair_texts(row: pd.Series, source_df: pd.DataFrame) -> tuple[str, str]:
    """(Clinical 側の文、同じ pair の Neutral の文)。人工の中立文は使わない。"""
    from affective_empathy_eval.data import resolve_matched_neutral_text

    aff = str(row["text"])
    neu = resolve_matched_neutral_text(row, source_df)
    if not neu or not str(neu).strip():
        raise ValueError(f"Neutral の文がない: pair_id={row.get('pair_id', 'unknown')}")
    return aff, str(neu)
