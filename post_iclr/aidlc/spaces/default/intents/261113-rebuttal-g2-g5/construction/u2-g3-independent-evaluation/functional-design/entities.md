# Entities: U2 G3 独立評価

技術に依存しない設計です（コードは書きません）。共通の部品（Run、manifest、承認、保護、分割の共通処理）は U0 の `entities.md` に従います。出典は `requirements`（FR2.1〜FR2.6、FR5.4、FR5.6、FR5.8）、`contract-summary`（C6、C7）、`functional-design-questions.md`（Q1〜Q7、要約確認済み）です。

```yaml
entities:
  - name: G3Spec
    description: 実行前に固定する G3 の仕様（このファイル群と SHA-256 を manifest の spec_ref に記録）
    attributes:
      - {name: model, type: string, required: true, default: "qwen_instruct (Qwen2.5-1.5B-Instruct)", note: "縮小版。4 family への拡張は別承認"}
      - {name: task, type: string, required: true, default: self}
      - {name: positions, type: list, required: true, default: "[prompt_end, pre_V, pre_A]"}
      - {name: split_seed, type: integer, required: true, default: null, note: "未決 O1。実行前（dry-run の前）に本人が固定。結果を見て変えない"}
      - {name: split_ratio, type: float, required: true, default: 0.5, note: "emotion 層化、pair_id 単位"}
      - {name: legacy_gate_thresholds, type: map, required: true, default: "{slope: 0.1, specificity: 0.05, necessity: 0.05, topic_tvd: 0.15}", note: "記述的な旧 Gate 判定の閾値（過去との比較用）。configs/v3_experiments.yaml の gate_criteria と同じ。確認的な基準ではない。結果を見て変更しない"}
      - {name: alpha_grid, type: list_of_float, required: true, default: "[-1,-0.5,0.5,1]", note: "既存の Gate と同じ"}
      - {name: control_k, type: integer, required: true, default: 5, note: "random 方向、直交方向とも"}
      - {name: control_seed, type: integer, required: true, default: null, note: "未決 O3。方向生成の seed"}
      - {name: bootstrap, type: map, required: true, default: "{unit: pair_id, B: 1000, seed: 42, level: 0.95}"}
      - {name: selection_protocol, type: map, required: true, default: null, note: "未決 O3。交差検証の分割数、ridge の候補、同点規則、前処理"}
      - {name: holm_display_families, type: list, required: true, default: "[[prompt_end×V, prompt_end×A], [pre_V×V, pre_A×A]]", note: "表示用（確認的 family ではない）。旧 family_confirmatory、family_additional を統合"}
      - {name: p_exploratory, type: map, required: true, default: null, note: "探索的な並べ替え p 値の設計。未決 U2-O4（ラベルの単位、直交方向の扱い、B_perm、seed）。確定するまで計算法を確定済みとして扱わない"}
  - name: PairSplit
    description: 新 seed の Discovery / Confirmation 分割（pair_id 単位、emotion 層化）
    attributes:
      - {name: discovery_pair_ids, type: list_of_string, required: true}
      - {name: confirmation_pair_ids, type: list_of_string, required: true}
      - {name: disjoint, type: boolean, required: true, note: "互いに素であることを検証"}
  - name: DataUsageRecord
    description: 過去の分析でのデータ利用履歴との照合（FR2.4）
    attributes:
      - {name: past_splits, type: list, required: true, note: "RQ1（train 134 / test 58）、RQ3（96 / 96）、V1（96 / 96）の各 pair_id 集合"}
      - {name: overlap_counts, type: map, required: true, note: "新 Confirmation と過去の各集合の重なりの件数"}
      - {name: rq2_causal_pair_ids, type: "list_of_string | null", required: true, note: "RQ2 の因果評価の 15 件の pair_id。特定できなければ null（未決 O2）"}
      - {name: contaminated_sites, type: list, required: true, note: "pre_V、pre_A（RQ2 が全 192 ペアで選択）。確認的独立性を主張しない"}
  - name: SiteSelection
    description: Discovery だけで選んだ部位（位置 × 軸ごとに 1 層）
    attributes:
      - {name: position, type: enum, required: true, allowed: [prompt_end, pre_V, pre_A]}
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: layer, type: integer, required: true}
      - {name: cv_r2_by_layer, type: "map<layer, float>", required: true, note: "Discovery の交差検証 R²。全層を保存（選択の追跡用）"}
      - {name: tie_break_used, type: boolean, required: true}
  - name: DirectionSet
    description: 部位ごとの方向（Discovery の Reader 予測だけから推定）
    attributes:
      - {name: d_hat, type: vector, required: true}
      - {name: random_directions, type: list_of_vector, required: true, note: "K = 5、同ノルム"}
      - {name: orthogonal_directions, type: list_of_vector, required: true, note: "K = 5"}
  - name: GateCellResult
    description: 1 つの「部位 × 軸」の Confirmation での Gate 評価
    attributes:
      - {name: position, type: string, required: true}
      - {name: axis, type: enum, required: true, allowed: [V, A]}
      - {name: slope, type: float, required: true}
      - {name: specificity, type: float, required: true}
      - {name: necessity, type: float, required: true}
      - {name: topic_tvd, type: float, required: true}
      - {name: intervals, type: map, required: true, note: "95% と Holm 表示用の区間"}
      - {name: legacy_gate_decision, type: string, required: true, note: "記述的な旧 Gate 判定。既存関数の出力の文字列（GO、GO (Valence-only)、NO_GO など）。科学的判定ではない。表示は「記述的な旧 Gate 判定」"}
      - {name: specificity_contrast, type: map, required: false, note: "探索的。matched − K 本の対照の平均の傾きの差と区間（ゼロ基準）。判定・実行許可に使わない"}
      - {name: p_exploratory, type: "float | null", required: false, note: "p_type: exploratory。U2-O4 の確定前は出力しない"}
      - {name: secondary_recalibrated_decision, type: string, required: false, note: "G1-b の recalibration 規則。記述的、主判定を置換しない"}
      - {name: sensitivity_excluding_rq2_15, type: map, required: false, note: "n、区間、decision。15 ペア除外後"}
  - name: G3Result
    description: 結果の全体。探索（Discovery）と確認（Confirmation）を別表にする
    attributes:
      - {name: discovery_table, type: table, required: true}
      - {name: confirmation_table, type: table, required: true}
      - {name: g2_verdict_ref, type: map, required: true, note: "C7。production のとき必須"}
      - {name: g2_additional_approval, type: map, required: false, note: "契約 C2。production で G2 が established 以外のとき必須。G3 の run_id、参照元 G2 の run、g2_verdict_sha256 と照合"}
      - {name: scientific_verdict, type: enum, required: true, allowed: [inconclusive, not_applicable], note: "GO / NO_GO を含めない。established、not_established は予約"}
      - {name: verdict_reasons, type: list_of_string, required: true, note: "method_unvalidated（常に）、quality_gate_failed:<ID>"}
      - {name: gates, type: map, required: true, note: "{execution_quality (L1), diagnostics (L2、基準なし), statistical_criteria: not_adopted (L3)}"}
      - {name: legacy_gate, type: map, required: true, note: "kind: descriptive_legacy。セルごとの基準の値と区間、correction: none"}
      - {name: interpretation_constraints, type: list_of_string, required: true}
      - {name: execution_status, type: enum, required: true, allowed: [success, failed]}
```
