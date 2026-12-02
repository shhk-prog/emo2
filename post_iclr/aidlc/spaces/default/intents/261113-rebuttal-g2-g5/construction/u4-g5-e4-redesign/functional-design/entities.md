# Entities: U4 G5 E4 再設計

技術に依存しない設計です（コードは書きません。U4 は仕様のみで、実装は後続の個別承認）。出典は `requirements`（FR4.1〜FR4.3、FR5.6、FR5.8）、`contract-summary`（C9）、`functional-design-questions.md`（Q1〜Q8、要約確認済み）です。

```yaml
entities:
  - name: G5Spec
    description: 実行前に固定する G5 の仕様（このファイル群と SHA-256 を manifest の spec_ref に記録）
    attributes:
      - {name: model, type: string, required: true, default: "qwen_instruct (Qwen2.5-1.5B-Instruct)"}
      - {name: layer, type: integer, required: true, default: 1, note: "既存 E4 の Primary 層。Discovery での再選択なし"}
      - {name: position, type: string, required: true, default: prompt_end}
      - {name: measurement_space, type: string, required: true, default: "VAD-729（V1）", note: "VA-81 とは直接比較しない"}
      - {name: split, type: string, required: true, default: "V1 既存の discovery 96 / confirmation 96（既存 E4 と同じ）"}
      - {name: conditions, type: list, required: true, default: "[R, O, P, OP]"}
      - {name: fit_data, type: string, required: true, default: "Discovery の Neutral 入力のみ（Reader と Self の対応する Neutral）"}
      - {name: fit_config, type: map, required: true, default: null, note: "未決 U4-O3。PCA の有無・次元 k、中心化、スケール推定、正則化。実行前に固定"}
      - {name: p_exploratory, type: map, required: true, default: null, note: "探索的な並べ替え p 値の設計。未決 U4-O2（B_perm、seed、ラベルの単位）。確定するまで計算法を確定済みとして扱わない"}
      - {name: positive_control_definition, type: map, required: true, default: "{statuses: [detected, reverse_direction_observed, not_detected, not_evaluable], reference: 0, sign_convention: n_own_sign, expected_direction: {table: AIPSY_EXPECTED_DIRECTION, version: 1.0.0, hash: af53da940c835a9b, role: secondary}}", note: "記述的な感度診断の定義（成功基準ではない。数値の閾値なし）。結果を見る前に固定。U4-O4 で確認。θ は撤廃（U4-O1 解決済み）"}
      - {name: random_donor_spec, type: map, required: true, default: null, note: "未決 U4-O5。random donor の本数・選び方・seed"}
      - {name: comparison_set_8, type: list, required: true, default: "[R,O,P,OP] × [V,A] = 8 比較", note: "結果整理用（確認的 family ではない）。事前固定。陽性対照の結果で件数を減らさない"}
      - {name: holm_display, type: string, required: true, default: "表示用（水準の参考: 0.025/8、…、0.025）。FWER を主張しない"}
      - {name: bootstrap, type: map, required: true, default: "{unit: pair_id, B: 1000, seed: 42, level: 0.95}"}
  - name: FitSet
    description: 変換の学習に使う Discovery の Neutral の隠れ状態（層 1、prompt_end）
    attributes:
      - {name: pair_ids, type: list_of_string, required: true, note: "Discovery 96 ペア"}
      - {name: X_R, type: matrix, required: true, note: "Reader 課題の Neutral の隠れ状態"}
      - {name: X_S, type: matrix, required: true, note: "Self 課題の Neutral の隠れ状態"}
      - {name: source, type: string, required: true, note: "V1 キャッシュ（読み取り専用、SHA-256 を記録）または新規取得"}
  - name: Transform
    description: Discovery のみで学習し、Confirmation では固定する変換
    attributes:
      - {name: kind, type: enum, required: true, allowed: [offset, procrustes, offset_procrustes]}
      - {name: mu_R, type: vector, required: false}
      - {name: mu_S, type: vector, required: false}
      - {name: rotation, type: matrix, required: false}
      - {name: scale, type: float, required: false}
      - {name: fit_pair_ids_sha256, type: string, required: true}
      - {name: transform_sha256, type: string, required: true, note: "Confirmation で再推定しないことの記録（FR4.2、C9）"}
      - {name: fit_diagnostics, type: map, required: true, note: "学習データでの残差、有効ランク。n < d の過学習の診断"}
  - name: ReplacementCondition
    description: 1 ペア × 条件 × 軸の置換の結果
    attributes:
      - {name: pair_id, type: string, required: true}
      - {name: condition, type: enum, required: true, allowed: [R, O, P, OP]}
      - {name: donor_kind, type: enum, required: true, allowed: [matched, random_donor]}
      - {name: recipient_task, type: enum, required: true, allowed: [self]}
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: effect, type: float, required: true, note: "s_i = E_condition − E_neutral（同じ run の基準）"}
  - name: PositiveControl
    description: 同じタスク内の絶対状態置換
    attributes:
      - {name: kind, type: enum, required: true, allowed: [self_to_self_primary, reader_to_reader_auxiliary]}
      - {name: donor, type: string, required: true, note: "同じペアの同じタスクの Clinical の隠れ状態"}
      - {name: sham, type: list, required: true, default: "[random_donor, identity]"}
      - {name: axis, type: enum, required: true}
      - {name: signal_status, type: enum, required: true, allowed: [detected, reverse_direction_observed, not_detected, not_evaluable], note: "記述的な感度診断。成功基準・確認的な効果判定ではない。Δβ_pc の区間（n_i 自身の符号）で付ける"}
      - {name: observed_direction, type: string, required: true, note: "観測された方向と区間。reverse_direction_observed を not_detected に埋もれさせない"}
      - {name: expected_direction_agreement, type: "boolean | null", required: true, note: "観測された方向が期待方向（AIPSY_EXPECTED_DIRECTION、副次）と一致するか。別に記録"}
  - name: ConditionStatistics
    attributes:
      - {name: condition, type: string, required: true}
      - {name: axis, type: enum, required: true}
      - {name: beta, type: float, required: true, note: "Σ s_i n_i / Σ n_i²（n_i は Self の Clinical − Neutral の自然な差）"}
      - {name: beta_minus_random, type: float, required: true}
      - {name: e4_ratio, type: float, required: false, note: "既存 E4 の平均効果 ÷ 平均自然差。記述的副次"}
      - {name: delta_beta, type: float, required: true, note: "matched 対 random donor の差（beta_minus_random と同じ。主たる比較量。成功基準ではない）"}
      - {name: p_exploratory, type: "float | null", required: false, note: "p_type: exploratory。U4-O2 の確定前は出力しない。旧 p_value を置換"}
      - {name: intervals, type: map, required: true}
  - name: ConditionVerdict
    attributes:
      - {name: condition, type: string, required: true}
      - {name: axis, type: enum, required: true}
      - {name: verdict, type: enum, required: true, allowed: [inconclusive, exploratory_only], note: "established、not_established は予約（使用しない。BR6.4、BR6.5）"}
      - {name: gates, type: map, required: true, note: "L1（split、恒等置換、U0 の検証、変換の安定性、欠落）と L2（陽性対照の記述的な状態、自然な差。基準なし）を別に保持。L3 は not_adopted。L1 の不合格を効果不存在と解釈しない"}
      - {name: verdict_reasons, type: list_of_string, required: true, note: "method_unvalidated（常に）、quality_gate_failed:<ID>"}
      - {name: interpretation_flag, type: "enum | null", required: false, allowed: [sensitivity_limited], note: "陽性対照が detected でない軸の Reader → Self に付ける"}
  - name: G5Result
    attributes:
      - {name: statistics, type: list, required: true}
      - {name: verdicts, type: list, required: true}
      - {name: scientific_verdict, type: enum, required: true, allowed: [inconclusive, not_applicable], note: "established、not_established は予約"}
      - {name: verdict_reasons, type: list_of_string, required: true}
      - {name: gates, type: map, required: true}
      - {name: positive_control_status, type: map, required: true, note: "Self → Self（主）、Reader → Reader（補助）の軸別の signal_status、観測された方向、期待方向との一致。記述的"}
      - {name: data_usage_record, type: map, required: true, note: "過去の層選択とデータ使用履歴"}
      - {name: interpretation_constraints, type: list_of_string, required: true}
      - {name: execution_status, type: enum, required: true, allowed: [success, failed]}
```
