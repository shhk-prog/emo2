# G6 実装・CPU 検証の記録(2026-11-18。**GPU は未実行。config 転記・コード・CPU 検証まで**)

事前登録基準は `implementation_plan_v2.md`(承認済み)から `configs/rebuttal_g6.yaml` の `spec` へ転記し、変更していない。

## 実装
| ファイル | 内容 |
|---|---|
| `configs/rebuttal_g6.yaml` | 事前登録基準(L20、L18〜L22、8 トークン、優先順位、P-0・P-1・P-3、符号表、B=1000/seed 42、k=5/seed 42、identity 0.0、環境固定)。`spec` は変更しない |
| `scripts/rebuttal/g6_sensitivity.py` | 12 構成の実行・統計・判定。run_kind: cpu_test / dry_run / production(`--phase discovery|confirmation`) |
| `scripts/rebuttal/u0_model.py`(追加のみ) | `HFEngine.site_positions` / `capture_site` / `expected_site` / `n_layers`(複数層・複数トークンの置換。batch_aligned だけ。既存の経路は変更なし) |
| `scripts/rebuttal/u0_synthetic.py`、`u0_records.py`(追加のみ) | 合成 Engine の部位の経路。`EXPERIMENT_IDS` に `g6` |
| `tests/test_g6_sensitivity.py` | 30 件 |

## 検証(CPU)
- 全体 pytest: **759 passed**、1 skipped(JP 側)、3 deselected。ruff check / format: 合格(新規・変更ファイル)。
- `--preflight`(dry_run、production の discovery・confirmation): ログインノードで `slurm_job_missing` のみ。confirmation は設計どおり `upstream.discovery_run` が pending。V1 の分割 96/96 を確認。構成登録ハッシュ `196a36a0…`。
- 実モデル CPU(bf16、Qwen2.5-1.5B-Instruct、先頭 Discovery の 1 ペア。`evidence/verify_g6_real_cpu_output.txt`):
  - 12 構成すべてで恒等差 **0.0**(P-0b。pre_A の 3 構成はテンプレート行、他は全候補)。
  - 単一トークンの部位の経路は、既存の単一部位の経路と log-lik が**ビット一致**(差 0.0)。
  - `pad_to=320` は最大結合長 221 に対して十分。capture の行間の差(prompt_end・pre_V)は 0.0。
  - Neutral と Clinical のスパンの長さは全位置で一致(境界の不整合なし)。

## 実装時の必須条件(承認条件)への対応
1. 事前登録基準の固定 → config と `test_preregistered_values_are_fixed_in_the_config`、`test_twelve_configs_in_lexicographic_priority_order`、`test_registry_mismatch_is_refused`、`test_identity_tolerance_cannot_be_relaxed`。
2. 恒等性 → `test_all_twelve_configs_have_zero_identity_difference`、`test_hf_site_identity_is_exact_…`、実モデル CPU。
3. 統計 → `test_beta_and_delta_beta_match_the_closed_form…`(β・Δβ・B=1000・seed 42、独立再計算)、`test_random_donors_exclude_self_and_use_five_with_seed_42`、`test_axis_requires_both_p1_and_p3_and_p0b`。
4. 漏洩防止 → `test_confirmation_never_uses_discovery_pairs…`、`test_leak_guards_refuse_overlapping_pairs`、`test_p0a_uses_the_fixed_sign_not_the_observed_sign`、`test_discovery_selects_the_first_config…`、`test_confirmation_evaluates_only_the_selected_config…`、`test_selection_file_tamper_is_detected`。
5. 停止 → `test_identity_violation_stops_the_run`(run は failed)、`test_span_boundary_mismatch_stops`、`test_non_finite_expected_value_stops`、`test_numerics_mismatch_is_refused`、`test_confirmation_is_refused_when_no_config_was_selected…`(P-5)。

## 実装で見つかった、事前登録に関わる 3 点(判断が要る。基準は変更していない)
1. **prompt_end の「終点整列窓(8 トークン)」は、刺激文のトークンを含まない。** 位置を終点とする直前 8 トークンは、チャットテンプレートの末尾(`-`, `9`, `>}`, `<|im_end|>`, `\n`, `<|im_start|>`, `assistant`, `\n`)。刺激は、それより前にある。したがって prompt_end の span 条件は「刺激全体」ではなく、「応答直前のテンプレート末尾 8 トークン」への置換になる(計画書は「刺激全体ではない」と明記済みだが、中身が書式のトークンであることは未記載だった)。
2. **pre_V の span 条件は 4 トークン**(`{"`, `val`, `ence`, `":`)。candidate_start より前に広げない規則のため、8 にならない。長さは Neutral と Clinical で一致する。
3. **pre_A の span・単一トークンは、V の値のトークン(`5`)を含む/直後の位置**で、構造的に全候補の恒等性が成立しない(実モデルで確認: 全候補の恒等差 ≠ 0、capture の行間の差 76.5)。恒等性はテンプレート行で判定する(G3 と同じ。P-0b の pre_A の基準として計画書 v2 に既載)。ただし、pre_A の置換は 81 行の全候補にテンプレートの活性を入れる設計で、他の候補の V の値の文脈を壊すので、P-1・P-3 の解釈にはこの構造を含める。
