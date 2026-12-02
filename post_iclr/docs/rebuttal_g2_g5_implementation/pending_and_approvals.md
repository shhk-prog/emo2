# 未確定設定と、必要な GPU 承認の一覧

作成: 2026-11-16。実装は完了しているが、次の値が `null`(未確定)のため、該当する GPU run(dry-run または本番)は起動時に拒否される。**仮値は置いていない。** 値の決定は、すべてあなたが行う(科学的判断を含むため)。`--preflight` が、いつでも現在の充足状況を表示する。

## 1. 未確定の設定(config の `upstream`)

### G2 `configs/rebuttal_g2.yaml`

| キー | 内容 | いつまでに | 備考 |
|---|---|---|---|
| `upstream.s2_tolerance`(τ) | S2(恒等置換)の許容誤差。数値の再現性・恒等置換の検証にだけ使う | G2 本番の前 | **G2 の dry-run を実行し、`s2_check.json` の `tau_measured` を見てから、効果量を見る前に固定する**。dry-run は τ を要求しない |
| `upstream.gn2_criteria`(U1-O1) | G-N2(分母の安定性)の基準。使えるキー: `min_n_eff`、`max_leverage`、`min_denominator_ratio_q025` | G2 本番の前(結果を見る前) | 結果に合わせて基準を選ばない。null の間、本番は拒否される |
| 実行時 | `runtime.device`、承認参照 | 各 run | コマンドラインの引数 |

あわせて残る確認: H2(A 軸の期待方向の解釈)の最終確認は G2 本番の前。β の数式と期待方向表 v1.0.0 は変えていない。

### G3 `configs/rebuttal_g3.yaml`

| キー | 内容 | いつまでに |
|---|---|---|
| `upstream.split_seed`(O1) | 新しい分割の seed | Discovery の dry-run の前(結果を見る前) |
| `upstream.selection_protocol`(O3) | 部位選択の手続き: `cv_folds`、`ridge_alphas`、`preprocessing`(none か standardize)、`tie_break`(lowest_layer か highest_layer) | 同上 |
| `upstream.control_seed`(O3) | 対照方向の seed | 同上 |
| `upstream.discovery_run` | Confirmation が使う Discovery の本番の run(出力先) | Confirmation の前 |
| `upstream.g2_verdict_path`、`upstream.g2_additional_approval` | G2 の `g2_verdict.json` と、追加承認の記録(`g3_run_id`、`source_g2_run_id`、`g2_verdict_sha256`、`g2_verdict`、`constraints_acknowledged: true`、`recorded_at`、`ref`) | Confirmation の本番の前。G2 は常に inconclusive のため、常に必要 |
| `upstream.p_exploratory_design`(U2-O4、任意) | 探索的な並べ替え p 値の設計: `label_unit`、`controls`、`b_perm`(10⁵ 以上)、`seed` | null の間、p 値は出力されない(区間のみ) |
| `upstream.rq2_causal_pair_ids_file`(O2、任意) | RQ2 の因果評価 15 件の pair_id(1 行 1 件) | null の間、感度分析は実施されない |
| `upstream.recalibration_reference_natural_shift`(任意) | G1-b の recalibration と同じ規則の副次判定の基準 | null の間、「未評価」と記録 |

### G4 `configs/rebuttal_g4.yaml`

| キー | 内容 | いつまでに |
|---|---|---|
| `upstream.imputation_scenarios`(U3-O1) | Spearman の欠測の代入シナリオ。規則は `min_value`、`max_value`、`midpoint`、`fixed_mirror` から選ぶ | dry-run の前 |
| `upstream.argmax_tie_rule`(U3-O2) | `definition`(marginal か joint)と `ties`(first、last、any_match) | 同上 |
| `upstream.pairing_rule`(U3-O3) | `key`、`on_missing`(drop か fail)、`on_duplicate`(first か fail) | 同上 |
| `upstream.extraction_spec_sha256_approved` | 承認した抽出規則の SHA-256。`--preflight` が実際のハッシュを表示する | 同上 |

### G5 `configs/rebuttal_g5.yaml`

| キー | 内容 | いつまでに |
|---|---|---|
| `upstream.fit_config`(U4-O3) | 変換の学習: `method: pca_procrustes`、`pca.k`(< 96)、`pca.basis_from`、`outside_subspace`、`stability`(`n_splits`、`seed`、`max_rotation_angle_deg`、`max_scale_relative_range`、`max_heldout_residual`) | dry-run の前 |
| `upstream.random_donor_spec`(U4-O5) | random donor の `k` と `seed` | 同上 |
| `upstream.identity_tolerance` | 恒等置換の許容誤差(数値再現性にだけ使う) | **G5 dry-run の実測(`dry_run_check.json`)の後、本番の前** |
| `upstream.p_exploratory_design`(U4-O2、任意) | `b_perm`(10⁵ 以上)、`seed` | null の間、p 値と Holm は出力されない |

### 全体で継続管理する項目(実装とは独立)

NFR-O2(再計算の許容誤差の実測。G2 と G5 の dry-run)、NFR-O4(モデルとデータのライセンスの確認)、NFR-O5(期限 2026-11-18 の正式な時刻とタイムゾーン)、NFR-O6(決定性設定の適用可否。`manifest.determinism` に記録だけしている)、NFR-O1b(将来の確認的検定。着手は別承認。**確認的な判定は復活させていない**)。

## 2. 必要な GPU 承認(run_id ごと、あなたが個別に行う)

| run | 承認の前に確認すること |
|---|---|
| G2 dry-run | コマンド、GPU、想定時間、`--preflight` の結果 |
| G2 本番 | G2 dry-run の結果、τ と G-N2 の基準の固定 |
| G3 Discovery の dry-run、本番 | `split_seed`、`selection_protocol`、`control_seed` の固定 |
| G3 Confirmation の dry-run | Discovery の本番の run |
| G3 Confirmation の本番 | G2 の結果確認、`g2_additional_approval`(追加承認。G3 の run_id と照合される) |
| G4 dry-run、本番 | 未確定値の固定、G2・G3 の結果と残り時間の確認(仕様で必須) |
| G5 dry-run、本番 | 未確定値の固定、G2・G3 の結果と残り時間の確認(仕様で必須)。本番は `identity_tolerance` |

dry-run と本番は別の run_id。同時の GPU ジョブは原則 1 件。実行コマンドは `gpu_run_commands.md`。

## 3. 実装で決めた点(仕様に細部がなく、実装時の案としたもの)

承認済みの科学的仕様は変えていない。次は、仕様に書かれていなかった細部の実装上の選択で、変更が必要なら教えてほしい(config か小さな修正で変えられる)。

1. **G3 の pre_V / pre_A**: topic TVD は prompt_end でだけ定義されるため評価しない(旧 Gate の判定は `not_evaluable`)。必要性は、正準の中立候補の teacher-forced 軌跡上の生成段階の位置で、中心化した部分空間除去の置換(replace)で評価する(確認事項 C3 の実装方式)。
2. **G3 の特異性の対比**: matched の傾きと、random と直交の各 5 本の傾き(α の格子で回帰)の平均との差。α = 0 のシフトは定義により 0 とし、計算しない。
3. **G3 の層選択**: 交差検証は並び順どおりの KFold(shuffle なし。pair_id のソート順)。層と ridge の α は Discovery の内側で、(層、α)の組で R² が最大のものを選ぶ。
4. **G3 の recalibration の副次判定**: G1-b の規則は、スコア方式ごとの自然変位比で閾値を拡縮するもので、1 つの方式だけの G3 では基準が定まらない。参照値が決まるまで「未評価」と記録する。
5. **G4**: argmax の定義(marginal か joint)を、同点規則とあわせて config で選ぶ。差どうしの相関は Pearson と Spearman の両方を報告する。生成の `raw_text` は strip しない。固定候補は 1 入力につき 81 候補をまとめた 1 回の計算。
6. **G5**: PCA の基底は、全 Discovery で固定し、安定性は Procrustes の回転・スケール・held-out 残差で見る(Q と Q_c の「主角度」は、相対回転 Q^T Q_c の回転角で記録する)。恒等置換と donor は、この run の環境で捕捉し直す(キャッシュとの差を記録する)。`not_evaluable` は、自然差の二乗和が 0 か、NaN を含むとき。
7. **G2**: `g2_verdict.json` は、`manifest.json` の確定後に書く(`source_manifest_sha256` に manifest のハッシュが必要なため)。そのため manifest の `outputs_sha256` には含まれない。`basis.detection` の値は軸ごとの dict。G1-b の方向との余弦は記録していない(G1-b は方向を保存していない)。尤度は候補ごとの平均対数尤度を保存し、合計(summed LL)は保存していない。
8. **契約 C6 の `sensitivity_limited`**(承認済みの追加): G5 の `summary.json` の `condition_verdicts[].interpretation_flag` に置く。
9. **cpu_test の出力先**: 既定は `scratch/rebuttal_cpu_test/`(`results/rebuttal/` には書かない)。

## 4. 検証できていないこと、残る制約

- **実機のモデルでは未実行**: 実機の経路(`load_pinned_model`、`build_engine`、実機での `generate_greedy`、`model_info`)は、テストされていない。置換・注入・生成段階の位置の機構は、小さな実 torch モデル(`generation_patch` と `validate_stage_index_invariance` を含む)で検証した。実機での最初の確認は dry-run になる。
- **カバレッジの測定範囲**: 新規コードの行カバレッジは 93%(各モジュール 82% 以上)。測定していないのは、実機のモデル読み込みと GPU の経路、ファイルシステムの失敗の分岐など。
- **承認済みの検証コマンドの `ruff check`**: `scripts/rebuttal/r8_appendix_supplement_tables.py`(JP 側の作業のファイル。私は触れていない)に 13 件の E501 がある。今回追加した 27 ファイルは `ruff check` と `ruff format --check` に通る。
- **G4 の見積り**: 仕様の「31,104 回 × 0.25 秒」は、候補ごとの回数で数えた値。実装は 1 入力 1 回(81 候補をまとめて計算)なので、実測は短くなる見込み。dry-run で更新する。
- **G5 の見積り**: 729 候補で 1 回あたりが重い。dry-run は恒等置換と clean の再計算だけを測るため、全体の所要時間は本番の前に確定できない。
