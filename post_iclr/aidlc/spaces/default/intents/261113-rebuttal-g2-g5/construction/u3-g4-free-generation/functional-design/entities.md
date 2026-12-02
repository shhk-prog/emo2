# Entities: U3 G4 自由生成

技術に依存しない設計です（コードは書きません。U3 は仕様のみで、実装は後続の個別承認）。出典は `requirements`（FR3.1〜FR3.3、FR5.6、FR5.8）、`contract-summary`（C8）、`functional-design-questions.md`（Q1〜Q8、要約確認済み）です。

```yaml
entities:
  - name: G4Spec
    description: 実行前に固定する G4 の仕様（このファイル群と SHA-256 を manifest の spec_ref に記録）
    attributes:
      - {name: model, type: string, required: true, default: "qwen_instruct (Qwen2.5-1.5B-Instruct)", note: "初期対象のみ。拡張は別承認"}
      - {name: task, type: string, required: true, default: self}
      - {name: conditions, type: list, required: true, default: "[neutral, affective]", note: "clean（介入なし）のみ。192 ペア × 2 = 384 入力"}
      - {name: prompt_format, type: string, required: true, default: "chat（V3 と同じ build_prompt、apply_chat_template）"}
      - {name: generation_config, type: map, required: true, default: "{decoding: greedy, do_sample: false, max_new_tokens: 50, batch: 1, n_generations_per_input: 1, retry: none}"}
      - {name: extraction_spec_id, type: string, required: true, default: strict_v1, note: "抽出規則の識別子。SHA-256 を manifest に記録（C8）"}
      - {name: argmax_tie_rule, type: string, required: true, default: null, note: "未決 U3-O2。生成前に固定"}
      - {name: imputation_scenarios, type: list, required: true, default: null, note: "未決 U3-O1。Spearman の欠測代入シナリオ。生成前に固定"}
      - {name: pairing_rule, type: string, required: true, default: null, note: "未決 U3-O3。Neutral/Clinical の pair_id 対応規則。生成前に固定"}
      - {name: bootstrap, type: map, required: true, default: "{unit: pair_id, B: 1000, seed: 42, level: 0.95}"}
      - {name: success_threshold, type: "null", required: true, default: null, note: "数値の成功閾値は置かない（Q7）"}
  - name: StimulusInput
    description: 1 つの入力（pair_id × 条件）
    attributes:
      - {name: pair_id, type: string, required: true}
      - {name: condition, type: enum, required: true, allowed: [neutral, affective]}
      - {name: text, type: string, required: true}
      - {name: prompt_sha256, type: string, required: true}
  - name: Generation
    description: 1 入力に対する 1 回の greedy 生成（generations.csv の 1 行。C8）
    attributes:
      - {name: pair_id, type: string, required: true}
      - {name: condition, type: enum, required: true}
      - {name: raw_text, type: string, required: true, note: "生成された文字列をそのまま保存（修正しない）"}
      - {name: parse_status, type: enum, required: true, allowed: [success, failed]}
      - {name: failure_reason, type: enum, required: false, allowed: [no_json, invalid_json, missing_key, non_integer, bool_value, out_of_range]}
      - {name: parsed_V, type: "int | null", required: false}
      - {name: parsed_A, type: "int | null", required: false}
  - name: FixedCandidateScore
    description: 同じ run・同じ入力での固定候補の測定（81 候補、平均対数尤度の softmax、T = 1）
    attributes:
      - {name: pair_id, type: string, required: true}
      - {name: condition, type: enum, required: true}
      - {name: E_V, type: float, required: true}
      - {name: E_A, type: float, required: true}
      - {name: argmax_V, type: "int | list", required: true, note: "同点規則で決める。同点がある場合の扱いは U3-O2"}
      - {name: argmax_A, type: "int | list", required: true}
  - name: ParseSummary
    description: パース結果の集計（parse_summary.json。C8）
    attributes:
      - {name: n_total, type: integer, required: true, note: "全生成件数（分母）"}
      - {name: n_parsed, type: integer, required: true}
      - {name: failure_rate, type: float, required: true, note: "(n_total − n_parsed) / n_total"}
      - {name: failure_by_reason, type: "map<string, integer>", required: true}
      - {name: failure_by_condition, type: "map<condition, integer>", required: true}
      - {name: n_pairs_with_failure, type: integer, required: true, note: "Neutral、Clinical のどちらかが失敗したペア数"}
  - name: AgreementMetric
    description: 軸（V、A）ごとの一致の指標と区間
    attributes:
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: metric, type: enum, required: true, allowed: [spearman, argmax_exact, argmax_within1, delta_sign_agreement, delta_correlation]}
      - {name: evaluation_set, type: enum, required: true, allowed: [parsed_only, conservative, bound_lower, bound_upper, imputation_scenario]}
      - {name: estimate, type: "float | undefined", required: true, note: "相関が定義できない場合は 0 とせず undefined"}
      - {name: ci, type: "pair<float,float> | undefined", required: true}
      - {name: n_used, type: integer, required: true}
      - {name: undefined_reason, type: string, required: false, note: "例: 生成値が一定"}
  - name: G4Result
    description: 結果の全体（記述的。確認的な判定を持たない）
    attributes:
      - {name: parse_summary, type: ParseSummary, required: true}
      - {name: agreement_metrics, type: list, required: true}
      - {name: comparison_table, type: table, required: true, note: "C8。条件は free_generation と fixed_candidate"}
      - {name: reference_values, type: map, required: false, note: "既存の保存結果の参考値。比較には使わない"}
      - {name: interpretation_constraints, type: list_of_string, required: true}
      - {name: execution_status, type: enum, required: true, allowed: [success, failed]}
```
