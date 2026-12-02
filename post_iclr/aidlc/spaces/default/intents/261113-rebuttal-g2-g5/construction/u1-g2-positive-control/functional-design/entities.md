# Entities: U1 G2 陽性対照

技術に依存しない設計です（コードは書きません）。共通の部品（Run、manifest、承認、保護、分割）は U0 の `entities.md` に従います。出典は `requirements`（FR1、FR5.4、FR5.6、FR5.8、NFR2）、`contract-summary`（C6、C7）、`functional-design-questions.md`（Q1〜Q6 と追加の修正）です。

```yaml
entities:
  - name: G2Spec
    description: 実行前に固定する G2 の仕様（このファイル群と、その SHA-256 を manifest の spec_ref に記録）
    attributes:
      - {name: model, type: string, required: true, default: "qwen_instruct (Qwen2.5-1.5B-Instruct)"}
      - {name: layer, type: integer, required: true, default: 14, note: "relative_depth 0.5 の解決結果。RQ1 と同じ"}
      - {name: position, type: string, required: true, default: prompt_end}
      - {name: hook_point, type: string, required: true, default: POST_MLP_RESID}
      - {name: task, type: string, required: true, default: self}
      - {name: alpha_grid, type: list_of_float, required: true, default: "[-16,-8,-4,-2,2,4,8,16]", note: "探索的。既存の最大 2.0 から倍々"}
      - {name: bootstrap, type: map, required: true, default: "{unit: pair_id, B: 1000, seed: 42, level: 0.95}"}
      - {name: holm_display_families, type: list, required: true, default: "[[P1×V, P1×A], [P2 の α × 軸の 16 件]]", note: "表示用（確認的 family ではない）。θ は撤廃（functional-spec.md §6）"}
      - {name: s1_donor_k, type: integer, required: true, default: 5}
      - {name: s1_donor_set, type: "map<pair_id, list<pair_id>>", required: true, note: "i 以外の 5 ペアを seed 42 で実行前に非復元抽出して固定。manifest に保存"}
      - {name: evaluability_criteria, type: map, required: true, default: null, note: "G-N2 の基準。未決（U1-O1）。結果に合わせて選ばない"}
      - {name: p_exploratory, type: map, required: true, default: "{method: M5, B_perm: 100000, seed: 42}", note: "探索的。p_type: exploratory"}
      - {name: s1_donors_per_pair, type: integer, required: true, default: 5, note: "s1_donor_k と同じ値（旧名の互換）"}
      - {name: s3_random_directions_per_axis, type: integer, required: true, default: 5}
      - {name: s2_tolerance, type: float, required: true, default: null, note: "未決。GPU の dry-run で S2 を実測してから、本番の前に固定"}
  - name: PairBaseline
    description: 1 ペア（pair_id）の介入なしの基準値。同じ run の中で取る
    attributes:
      - {name: pair_id, type: string, required: true, unique: true}
      - {name: emotion, type: string, required: true}
      - {name: expected_sign_V, type: integer, required: true, note: "AIPSY_EXPECTED_DIRECTION（version 1.0.0）"}
      - {name: expected_sign_A, type: integer, required: true}
      - {name: E_neu, type: "pair<float,float>", required: true, note: "Neutral の入力、介入なしの (E[V], E[A])"}
      - {name: E_aff, type: "pair<float,float>", required: true, note: "Clinical の入力、介入なし"}
      - {name: natural_delta, type: "pair<float,float>", required: true, note: "E_aff − E_neu (n_i)"}
  - name: ConditionResult
    description: 1 ペア × 1 条件 × 1 軸の結果
    attributes:
      - {name: pair_id, type: string, required: true}
      - {name: condition, type: enum, required: true, allowed: [P1_replace, P2_inject, S1_wrong_donor, S2_identity, S3_random_direction]}
      - {name: alpha, type: float, required: false, note: "P2、S3 のみ"}
      - {name: donor_index, type: integer, required: false, note: "S1: 0..4"}
      - {name: control_k, type: integer, required: false, note: "S3: 0..4"}
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: effect, type: float, required: true, note: "s_i = E_condition − E_neu"}
      - {name: effect_aligned, type: float, required: true, note: "expected_sign × s_i。副次の報告用"}
  - name: AxisStatistics
    description: 軸・条件ごとの要約統計
    attributes:
      - {name: delta_beta, type: float, required: true, note: "主要な効果量。β(P1) − β(S1)（BR2.1）。成功の基準にしない"}
      - {name: delta_beta_ci, type: "pair<float,float>", required: true, note: "pair_id 単位のブートストラップ 95%（旧 beta_minus_sham_ci を置換）"}
      - {name: beta, type: float, required: true, note: "記述的。Σ s_i n_i / Σ n_i²（n_i 自身の符号）。成功の基準にしない"}
      - {name: beta_ci, type: "pair<float,float>", required: true, note: "記述的。pair_id 単位のブートストラップ 95%"}
      - {name: beta_centered, type: float, required: false, note: "記述的。中心化した β（ペア特異的な成分）"}
      - {name: mean_recovery_ratio, type: float, required: false, note: "記述的。s̄/n̄（n̄ が評価可能なとき）と従来の平均効果比"}
      - {name: mean_effect_aligned_ci, type: "pair<float,float>", required: true}
      - {name: natural_mean_ci, type: "pair<float,float>", required: true, note: "n̄ の区間（G-N1。旧 natural_abs_mean_ci を置換。mean|n_i| は検出感度の証拠にしない）"}
      - {name: n_eff, type: float, required: true, note: "G-N2 の記録"}
      - {name: max_leverage, type: float, required: true, note: "G-N2 の記録"}
      - {name: denominator_ratio_q025, type: float, required: true, note: "G-N2 の記録（ブートストラップの分母比の 2.5% 点）"}
      - {name: natural_aligned_mean_ci, type: "pair<float,float>", required: true, note: "期待方向を揃えた自然な差。符号の逸脱の記録用"}
      - {name: n_pairs, type: integer, required: true, default: 58}
      - {name: comparison_family, type: string, required: true}
      - {name: correction_method, type: string, required: true, default: holm_display, note: "表示用。確認的ではない"}
  - name: AxisVerdict
    attributes:
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: verdict, type: enum, required: true, allowed: [inconclusive], note: "established、not_established は予約（使用しない。BR3.1、BR3.2）"}
      - {name: gates, type: "map<layer, map<gate_id, true|false|null>>", required: true, note: "L1（E-1〜E-4）、L2（G-N1、G-N2、G-N3 の記録）を別に保持。null は未評価（G-N2 の基準は U1-O1）"}
      - {name: verdict_reasons, type: list_of_string, required: true, note: "method_unvalidated（常に）、quality_gate_failed:<ID>、evaluability_gate_failed:<ID>"}
  - name: G2Verdict
    description: g2_verdict.json（契約 C7）
    attributes:
      - {name: verdict, type: enum, required: true, allowed: [inconclusive], note: "established、not_established は予約"}
      - {name: verdict_reasons, type: list_of_string, required: true}
      - {name: gates, type: map, required: true, note: "{execution_quality, evaluability, statistical_criteria: not_adopted}"}
      - {name: p_exploratory, type: map, required: true, note: "{p_type: exploratory, method, value, B_perm, seed, notes}。確認的な有意性を表さない"}
      - {name: axis_verdicts, type: "list<AxisVerdict>", required: true}
      - {name: basis, type: map, required: true, note: "detection に Δβ と区間、recovery に β(P1) と区間（criterion_pass: null）、sham に S2 の恒等性。実行検証"}
      - {name: secondary_p2, type: map, required: true, note: "P2 の用量反応。一次の判定を覆さない"}
      - {name: interpretation_constraints, type: list_of_string, required: true}
      - {name: source_run_id, type: string, required: true}
      - {name: source_manifest_sha256, type: sha256, required: true}
      - {name: spec_ref, type: FileRef, required: true}
    constraints: ["execution_status が failed の run には G2Verdict を作らない", "verdict は axis_verdicts から規則 BR3.4 で導く（常に inconclusive）"]
```

## 概要

G2 の入力は、RQ1 の test 58 ペアです。各ペアについて、介入なしの基準（PairBaseline）と、条件ごとの結果（ConditionResult）を取り、軸ごとの統計（AxisStatistics）から軸別の判定（AxisVerdict）、全体の判定（G2Verdict）を導きます。

## Assumptions & Open Questions

- `s2_tolerance`（S2 の許容誤差）は未決で、GPU の dry-run での実測の後、本番の前に固定する。
- `alpha_grid` の |α| > 2 の値は、既存の結果に根拠がない探索的な値。
- `evaluability_criteria`（G-N2 の基準）は未決（U1-O1）。結果に合わせて選ばない。
- 2026-11-14 の第 2 段階の再承認で、`theta` を削除し、`holm_family_confirmatory` を `holm_display_families` に改名、判定の許容値を `inconclusive` に限定した（established、not_established は予約）。
