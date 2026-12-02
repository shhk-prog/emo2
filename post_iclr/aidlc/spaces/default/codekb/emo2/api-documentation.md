# API ドキュメント

本リポジトリに HTTP の API は無い（デモサーバは `demo/` にあり、今回の scan の対象外）。外部に出す「API」は、CLI、シェルラッパ、Python 関数の入口、設定ファイルの構造、JSON と CSV の出力である。

## 1. 統合 CLI（`src/affective_empathy_eval/run.py`）

`python -m affective_empathy_eval.run` の主な引数（`parse_args` の定義と `README.md` §4.7 による）。

| 引数 | 既定 | 意味 |
|---|---|---|
| `--stage` | 必須 | `behavioral`、`v1`、`v2`、`v3`、`scale_validation`、`all` |
| `--model-set` | `primary_small` | `primary_small`、`scale_validation`、`scale_3b`、`scale_7b` |
| `--family`、`--base-model`、`--instruct-model` | なし | 一つの family か一つの対に絞る（`--model-set` と併用） |
| `--device` | `cpu` | 本番は `cuda:0` |
| `--dry-run` | off | 重みを載せない。出力は `dry_run/` に隔離 |
| `--max-samples` | なし | 行数を制限する（Behavioral と V1 は `--limit`、V2 は `--max-samples`、V3 RQ2 以降は `--subsample` へ変換） |
| `--force` | off | 有効なキャッシュがあっても再計算する |
| `--all-layers` | off | V1 Phase C のみ。全層の因果パッチ |
| `--force-after-no-go` | off | V3 の RQ1 が `GO` でなくても RQ2 以降を続ける |
| `--batch-size` | 既定値 | 候補尤度のバッチ（既定は 81） |

終了コード: 正常は 0。V3 の RQ1 が `GO` でない場合は 2（`sys.exit(2)`）。サブプロセスの失敗はその終了コードを引き継ぐ。

## 2. 本番ラッパ（`scripts/run_production_*.sh`）

| スクリプト | 固定で付く引数 | 第 1 引数 | 第 2 引数以降 |
|---|---|---|---|
| `run_production_behavioral.sh` | `--stage behavioral --model-set primary_small` | デバイス（既定 `cuda:0`） | `EXTRA_ARGS` |
| `run_production_v1.sh` | `--stage v1 --model-set primary_small --all-layers` | 同上 | 同上 |
| `run_production_v2.sh` | `--stage v2 --model-set primary_small` | 同上 | 同上 |
| `run_production_v3.sh` | `--stage v3 --model-set primary_small` | 同上 | 同上（`--force-after-no-go` 等） |
| `run_production_all.sh` | 上の 4 本を順に呼ぶ | 同上 | 同上 |
| `run_production_scale_ablation.sh` | `--stage v2 --model-set` に `scale_3b` または `scale_7b` | 第 1 引数が model set | 第 2 引数がデバイス、以降 `EXTRA_ARGS` |
| `run_production_reruns.sh` | 再実行用（未読） | — | — |

ログは `results/logs/production_<stage>_TIMESTAMP.log`（スケール・アブレーションは `results/ablation/{model_set}/logs/`）に `tee` する。

## 3. 研究スクリプトの入口（argparse）
- `v1/primary/run_phase_a.py`、`run_phase_b.py`（`--task-type reader|self`）、`run_phase_c.py`、`phase_c/run_e6_specialization.py`
- `v2/primary/run_rq1_rq2_cross_decoding.py`、`run_rq3_causal_map.py`、`run_rq4_recovery_patching.py`、`run_confirmatory_analysis.py`
- `v3/primary/run_rq1_state_induction.py`（ゲート判定）、`run_rq2_spatiotemporal_maps.py`、`run_rq3_path_mediation.py`、`run_confirmatory_replication.py`
- `scripts/run_scale_validation.py`（`--model-set` 既定 `scale_validation`。Mistral 7B 固定。RQ1〜RQ4 まで）
- `scripts/run_candidate_space_sensitivity.py`（81 と 729 の感度分析。未精読。E2 の足場）

### rebuttal の GPU 実験（`docs/rebuttal_g2_g5_implementation/gpu_run_commands.md` が正本。`srun` の中で実行）
共通の引数は `--run-kind dry_run|production`（`cpu_test` は合成データのみ）、`--run-id`、`--approval-ref`、`--device`、`--batch-size 81`、`--preflight`（モデルも出力先も作らず、未確定値と承認の状況を一覧する）。`--approval-ref` と `SLURM_JOB_ID` が無いと、モデルを読む前に終了コード 3 で拒否する。
| スクリプト | 追加の引数 | run の例 |
|---|---|---|
| `g2_positive_control.py` | なし（実行環境は iag-03 の H100 NVL に固定） | `g2_qwen_dry_004`、`g2_qwen_prod_001` |
| `g3_independent_gate.py` | `--phase discovery\|confirmation`、`--discovery-run`、`--g2-verdict`（Confirmation の本番は `--run-id` が必須） | `g3_disc_prod_001`、`g3_conf_prod_001` |
| `g4_free_generation.py` | なし | `g4_qwen_prod_001` |
| `g5_e4_redesign.py` | なし | `g5_qwen_dry_001`、`g5_qwen_prod_001` |
| `g1_rescore_behavioral.py`、`g1_rescore_v3_gate.py` | `--model`（1 つ以上、または all）、`--run-id`（V3 は必須）、`--stimulus-ids`、`--stimulus-ids-file`（環境差の検証用）。V3 は GPU 前確認に失敗すると終了コード 3 | `g1a_*`、`g1b_qwen_001` |
| `g1_postprocess_behavioral.py`、`g1_postprocess_v3_gate.py`（CPU） | `--model-tag`、`--g1b-run`、`--run-id`、`--allow-dry-run`（合成 run を通すとき） | `g1b_post_qwen_001` |
- 終了コード: 0 は成功、1 は検証不合格（`verification_failed`）、2 は主解析と判定が違う非再現（G1-b 後処理）、3 は拒否（`EXIT_REFUSED`）。

### rebuttal の CPU 再解析（`scripts/rebuttal/r*.py`。GPU もモデル重みも使わない）
- 入力は読み取り専用の保存結果で、出力は `results/rebuttal/<analysis>/<run_id>/`（新規のみ）。`reanalysis.ReanalysisRun` を使うもの（`r2`、`r3` で確認）は、manifest（入力・出力の SHA-256、Git SHA、コマンド）を残す。`r2c` は `r2b` の保存済み long 表と照合する（`compare_with_stored`）。他のスクリプトの引数と出力は、冒頭の説明までしか読んでいない。

## 4. 設定ファイルの構造（YAML。入力の契約）
- **rebuttal の G2〜G5**（`configs/rebuttal_g{2,3,4,5}.yaml`）: `spec`（承認済みの科学的仕様）／`experiment`（実験ごとの設定。G2 は `environment_pin`）／`upstream`（結果や決定に依存する値。未確定は `null`）／`runtime`（device、batch_size、run_id、run_kind、approval_ref。G3 は phase）／`required`（`dry_run`、`production`、`dry_run:discovery` のような区分ごとの必須キー）。`null` の必須キーが残ると実行は拒否される。
- **G3 の主な値**: `split_seed: 20261117`、`selection_protocol`（`cv_folds: 8`、`ridge_alphas: [1, 10, 100, 1000, 10000]`、`preprocessing: standardize`、`tie_break: lowest_layer`）、`control_seed: 1117`（V は 1127〜1131、A は 1217〜1221）、`numerics`（`capture_mode: batch_aligned`、`pad_to: 320`）、`legacy_gate`（閾値 0.1、0.05、0.05、0.15）、`alpha_grid: [-1, -0.5, 0, 0.5, 1]`、`controls`（random 5、orthogonal 5）、`identity_check_n_pairs`（dry_run 4、production 2）。`p_exploratory_design`、`rq2_causal_pair_ids_file`、`recalibration_reference_natural_shift` は `null` のまま（p 値と感度分析は出ない）。
- **G4 の主な値**: `generation`（chat 形式、greedy、`max_new_tokens: 50`、再試行なし）、`extraction`（`strict_v1`）、`imputation_definitions`（`min_value`、`max_value`、`midpoint`、`fixed_mirror`）、`argmax_tie_rule`（`marginal`、`any_match`）、`pairing_rule`（`pair_id`、欠落と重複は停止）、`extraction_spec_sha256_approved`（実行時に照合）。
- **G5 の主な値**（`pending_and_approvals.md` による）: `fit_config`（`method: pca_procrustes`、`pca.k`、`stability`）、`random_donor_spec`（`k`、`seed`）、`identity_tolerance`（dry-run の実測の後に固定）。
- **G1**（`configs/rebuttal_g1_scoring.yaml`）: `behavioral`（8 モデル、729 VAD、`batch_size: 81`、`sum_ll_dtype: float32`）、`v3_gate`（`family: qwen`、`relative_depth: 0.5`、`sum_ll_dtype: float64`、`expected_records`: VA 2182、TOPIC 174、train 134、test 58）、`scoring.variants`（`mean_softmax`、`sum_softmax`、`mode`）、`temperature_sweep`（0.5、2、4、8、15、17、32）。
- **再解析**（`configs/rebuttal_reanalysis.yaml`）: R1〜R7 ごとの入力 glob（読み取り専用）と `seed: 42`、`bootstrap_n: 1000`、`ci_level: 0.95`、`output_root: results/rebuttal`。R1 の閾値感度は自然変位に対する割合（0、5%、10%、25%、50%、100%）と、attenuation の絶対値（0、0.01、0.025、0.05）。

## 5. Python 関数の入口（代表）
- `likelihood.compute_sequence_likelihoods_for_candidates(model, tokenizer, prompt, candidates, device, batch_size, normalize_length, temperature, delimiter, generation_patch, raw_recorder)` → `(log_likelihoods, probs)`。`raw_recorder` は `sum_log_likelihood`、`n_candidate_tokens`、`n_scored_tokens`、`mean_log_likelihood` を 1 回だけ渡す
- `likelihood.evaluate_expected_va_from_prompt(...)` → `(E[V], E[A], probs)`、`evaluate_expected_vad_from_prompt(...)` → `(E[V], E[A], E[D], probs)`
- `likelihood.compute_expected_va(log_scores, ...)`（未正規化の対数尤度を渡す）と `compute_expected_va_from_probs(probs, ...)`（確率和が 1 でなければ `ValueError`）。二重 Softmax を避けるため、二つは別関数
- `likelihood.compute_emd_va(p, q)`: `ot.emd2` → `scipy linprog` → 周辺分布の近似、の順に黙って降りる。`compute_distribution_metrics` は `emd_va`、`w1_v`、`w1_a`、`jsd`。`compute_emd_recovery_ratio` は Recovery 比
- `likelihood.canonicalize_prompt_candidate_boundary`、`prepare_joint_sequence_with_boundary`（厳密な接頭辞が崩れると `ValueError`）、`resolve_joint_stage_index`（範囲外はエラー）
- `likelihood.validate_sequence_likelihood_protocol(cfg, normalize_length, temperature)`: token 平均と温度 1.0 以外は `ValueError`
- `u0_model.score_candidates_padded(model, tokenizer, prompt, cand_strings, batch_size, pad_to, forward_ctx, ..., raw_recorder)`: 固定長に右詰めして採点。`pad_to` が結合列の最大長より短ければ `PadToTooSmallError`
- `scoring_variants.variant_probs(sum_ll, n_tokens, variant)`、`flatness_diagnostics(probs)`（最大確率と正規化エントロピー）
- `geometry.train_and_eval_held_out_probe`、`eval_held_out_cross_decoding`、`eval_held_out_procrustes`（共通 PCA 64 次元→直交回転→正規化 Frobenius 残差）、`compute_rsa_correlation`、`compute_relative_depth`、`get_block_hidden_state`（`hidden_states[l+1]` が block l）
- `geometry.compute_net_causal_dissociation_metrics`: d_D*、d_C*、Δd*、重心。全層が 0 以下なら NaN と、`no_positive_*` の真偽を返す
- `statistics.compute_bootstrap_ci`、`compute_correlation_bootstrap_ci`（n<3 は NaN）、`compute_correlation_with_ci`（n<3 は r=0、CI [−1, 1] を返す）、`compute_paired_cohen_dz`、`compute_paired_permutation_p_value`（符号反転、両側）、`apply_fdr_correction`（BH）、`cluster_based_permutation_test`、`fit_sample_level_lmm`（失敗時は切片のみのモデルへ）、`generate_derangement`
- `u0_stats.beta(s, n)`、`delta_beta(s_own, s_donors, n)`、`centered_beta`、`mean_recovery_ratio`、`make_bootstrap_indices`、`bootstrap_many`（添字を全条件・全軸で共有）。確認的な値は出さない
- `u0_gates.enforce(cfg, run_kind, approval_ref, environ, phase, env_probe)`、`check_environment_pin`、`validate_g2_verdict`、`check_g2_additional_approval`
- `u0_split.split_pair_ids`、`verify_split`、`assert_discovery_only`（Confirmation の pair_id が入ると拒否）、`u0_protection.take_digest`、`compare_digests`
- `u0_records.validate_manifest`、`assert_no_reserved`（予約語の拒否）、`validate_scientific_verdict`
- `g4_free_generation.extract_strict_v1(raw_text)` → `parse_status`、`failure_reason`、`parsed_V`、`parsed_A`
- `models/registry.load_model_set(config_path, model_set)` → family 辞書。未知の model set は `KeyError`
- `models/registry.resolve_architecture_dims(model_id, revision)` → `(層数, 隠れ次元)`。未知は `ValueError`
- `io.save_experiment_result(output_path, payload, stage, experiment_id, status, success, metadata)`: 既存ファイルは `archive/` へ退避してから置換
- `io.is_experiment_completed(output_path, manifest_path, force, expected_model_name, expected_config_hash)` → `bool`
- `io.resolve_output_dirs(config, model_set, stage, is_dry_run)`、`io.resolve_log_dir(model_set, stage, is_dry_run)`
- `v3/primary/run_rq1_state_induction.evaluate_go_no_go_gate(results, gate_cfg)` → `decision` を含むチェックリスト（`GO`、`GO (Valence-only)`、`GO (Arousal-only)`、`NO_GO`）
- `reanalysis.ci_passes(ci_lower, threshold)`（厳密な `>`）、`reanalysis.gate_axis_decision(passes)`

## 6. 出力の形式
### Stage の封筒（JSON）
`save_experiment_result` が書く JSON のトップレベル:
- `execution_status`、`execution_success`（真のときだけ完了扱い）、`stage`、`experiment_id`、`completed_at`（UTC の ISO 8601）
- `metadata`（任意）、`results`（本体）

Go/No-Go の結果（`v3/results/derived/v3_gate_decision.json`）は少なくとも `decision` を持つ。統合 CLI は値が完全一致の `GO` のときだけ後続へ進む。

### rebuttal の run（`results/rebuttal/<analysis>/<run_id>/`）
- `manifest.start.json`（開始時）→ `manifest.json`（完了時。`status`、`execution_status`、`run_kind`、`outputs_sha256`、`code_state`、環境）。G5 の `g5_qwen_prod_001` には `manifest.json` が無い。`run_state` は `absent`、`allocated`、`started`、`completed`、`failed`、`invalid` を返す。
- `summary.json`: `scientific_verdict`（`inconclusive` など）、`verdict_basis`、`verdict_reasons`、`interpretation_constraints`（解釈の制約の文。`validate_constraints` が必須の語を検査する）。G2 は `g2_verdict.json`（`verdict`、`basis`、`source_manifest_sha256`、`spec_ref`）を `manifest.json` の確定後に書く。
- `results_table.csv` と `comparison_table.csv` は 18 列（`experiment_id`、`run_id`、`model`、`condition`、`control_group`、`is_control`、`data_split`、`effect_size`、`effect_unit`、`ci_lower`、`ci_upper`、`ci_level`、`n`、`comparison_family`、`correction_method`、`criterion_id`、`criterion_threshold`、`criterion_pass`）。
- `records.csv`: 1 回の尤度計算ごとの行（G2 は `record_index`、`condition`、`pair_id`、`ev`、`ea`、`donor_pair_id`、`control_k`、`axis`、`alpha`）。G2 本番は 6,358 件、G3 Confirmation は 17,952 件。
- 他: `numerics.json`、`engine_info.json`、`split.json`、`selected_config.json`、`identity_check.json`、`run.log`（`時刻 TAB 段階 TAB 内容`）。G1 は `raw_scores.npz`（候補ごとの summed LL とトークン数）、`model_info.json`、`variant_summary.csv`、`coupling.csv`、`verification.csv`、`sign_significance.csv`、`summary.json`。R3 は `r3_flatness.csv`、`r3_mode_stuck.csv`、`r3_mode_sensitivity.csv`、`r3_mode_coupling.csv`、`r3_candidate_token_lengths.csv`。

## 7. 認証
実行に認証は無い。外部 API の鍵は使わない（`openai` は依存に入るが、使用箇所は未確認）。Hugging Face からのモデル取得は、環境の認証情報（Hub の設定）に従う。
