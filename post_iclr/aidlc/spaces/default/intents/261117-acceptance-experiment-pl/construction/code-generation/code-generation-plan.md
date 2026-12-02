# Code Generation Plan: 採録に向けた新実験（E1・E2・E3）

## Summary

- Builds: E1（陽性対照の再設計と Gate 閾値の較正）、E2（状態数を絞った感度分析）、E3（3B/7B のスケール検証）の設定ファイル、CPU で動く解析ライブラリ、実行スクリプト、SLURM ジョブ定義案、検証テスト
- Touches: `configs/future_e{1,2,3}_*.yaml`、`src/affective_empathy_eval/` の新規 3 モジュール（`future_prereg.py`、`future_runs.py`、`state_space.py`）、`scripts/future/`（新規）、`tests/test_future_*.py`（新規）、`configs/models.yaml`（scale_3b/7b の revision 固定のみ）、`docs/decision_log.md`（追記のみ）、`docs/acceptance_experiment_plan/`（新規）。**G6 の変更ファイルと `u0_*.py`（`u0_records.py` を含む）は一切書き換えない**（U10。E1・E2 専用の run 管理 `future_runs.py` を実装する）
- Tests: 新規テスト 4 ファイル（要件ごとに 1 件以上、合計 約 40 件、いずれも CPU・モデル不要）に加え、既存スイート（`-m 'not slow'`）、`ruff check`、`ruff format --check`、各設定の `--dry-run`

## 0. 前提と守ること（この計画の境界）

- **この計画の実装でも、GPU 実行・SLURM 投入・既存 `results/` の変更・論文本文の修正は行わない。** 作るのは、コード・設定・ジョブ定義の「案」（ファイル）と CPU のテストだけ。GPU の本番実行は、run_id ごとに著者が個別に承認し、本人が `srun` / `sbatch` で投入する（`AGENTS.md`、`CLAUDE.md`）。
- 優先順位は **E1 → E2 → E3**。E3 は優先度が低いため、設計とコマンド案を最小限にとどめる。
- 既存の `scripts/run_candidate_space_sensitivity.py`、`scripts/run_production_scale_ablation.sh`、`configs/rebuttal_g*.yaml`、`scripts/rebuttal/` は**変更しない**（後述の調査結果のとおり、新規ファイルで置き換えずに並置する）。
- 未コミットの既存変更（`likelihood.py`、`docs/decision_log.md` ほか）は触らない。`docs/decision_log.md` は**末尾に行を追記するだけ**とし、既存行は変更しない。
- 出力は新しい `run_id` と、`results/future/` と `results/ablation/<model_set>/`（既存の `io.py` の規約）に限る。既存の成果物は上書きしない。
- 要件の出所: `inception/requirements-analysis/requirements.md`（FR1〜FR7、NFR1〜NFR7）。Requirements Analysis の第二者レビューは**未実施**（人手確認のみ）。この計画の確認にあたって、その点を完了扱いにしない。

## 1. 事前調査の結果（計画の根拠。コードを読んで確認した事実と、未確認の事項を分ける）

### 1.1 E2 の既存スクリプト `scripts/run_candidate_space_sensitivity.py`（315 行。tests に参照なし）

**再利用できる部分**

| 部分 | 内容 | 再利用の方法 |
|---|---|---|
| 候補の生成 | `likelihood.build_va_candidates()`（81）、`build_vad_candidates()`（729） | そのまま import |
| 尤度計算 | `compute_sequence_likelihoods_for_candidates`（token 平均、温度 1.0 を `validate_sequence_likelihood_protocol` が強制）。`raw_recorder` で候補ごとの合計 LL と候補トークン数を保存できる | そのまま import（G1 と同じ記録方式） |
| 刺激のペア抽出 | `pair_id` ごとに neutral（`intensity=none`）1 行・clinical（`peak`/`clinical`）1 行を検査し、ちょうど 1 行ずつでなければ停止する | 同じ検査を新スクリプトに写す |
| 比較指標の骨格 | 729 と 81 の ΔV・ΔA の Pearson・Spearman・符号一致率・MAE | 指標の定義だけ流用（信頼区間を足す） |
| manifest | `manifests.create_run_manifest` | そのまま import |

**追加実装が必要な部分（既存スクリプトの不足・問題。事実として確認した点）**

| # | 不足・問題 | 影響 | 新実装での対応 |
|---|---|---|---|
| 1 | 既定の出力先が `results/derived/candidate_space_sensitivity`（`--out-dir` 未指定時） | `results/derived/` は追記専用。run_id がなく、再実行で上書きされる | 出力先は設定の `output_root` + 新しい `run_id` に固定し、既存ディレクトリがあれば停止 |
| 2 | `--dry-run` が乱数で作った合成の ΔV・ΔA（r > 0.95 に作為的に設定）を、実測と同じファイル名（`sensitivity_summary.json`）で保存する | 合成値が実験結果と取り違えられる危険がある | dry-run は重みを載せず、`dry_run/` に隔離し、`synthetic: true` と予約キーを付ける。合成値で相関を主張しない |
| 3 | 125 状態・27 状態の候補空間がない | FR2.1 を満たせない | `state_space.py` に格子の部分集合（制限）を実装 |
| 4 | 正規化エントロピー、帰無分布、許容幅の計算がない | FR2.3(b) を満たせない | `state_space.py` に実装 |
| 5 | ペア単位のブートストラップ信頼区間がない（点推定のみ） | FR2.3(a) の「信頼区間の頑健性」を判定できない | G6 と同じ `u0_stats` のペア単位ブートストラップ（B=1000、seed 42）を再利用 |
| 6 | 評価ペアを `rng.choice` で毎回無作為に選ぶ（既定 20 ペア） | 主解析と同じ刺激で比べられない | 刺激は設定の ID 一覧（ペア固定）から読む |
| 7 | 対象は family の Instruct のみ（既定 qwen）。Base がない | Q2 の「Qwen の Base と Instruct」を満たせない | variant を設定で列挙 |
| 8 | `batch_aligned`・`pad_to`・恒等性検査・承認参照（`--approval-ref`、SLURM ジョブ ID）がない | G2〜G6 で承認済みの数値規約と GPU 承認制を満たさない | `u0_model`・`u0_protection` の規約に合わせる（G6 と同じ形式の設定の 4 セクション） |
| 9 | 主解析（Behavioral）の相関との比較がない | FR2.3(a) は「主解析の相関の符号・効果量・CI が変わらない」ことを要求する | 主解析の出力（`behavioral/results/derived/`）を読み取り専用で参照する比較を実装（**参照する列と定義は実装時に `summarize_behavioral_aipsy.py` で確認する。未確認**） |
| 10 | `trust_remote_code=True` で読む | 供給網上のリスク | 新実装では使わない（`models.yaml` の pinned revision と既存の読み込み経路を使う） |

**設計上の発見（計画に反映。U1 は著者が承認済み。承認の条件を §4.2 に明記）**: 125 状態と 27 状態は、729 状態の格子の**部分集合への制限**として定義し、729 状態で得た候補ごとの token 平均 LL から、**追加の GPU 計算なしに CPU で再計算する**。VA 81 状態は候補の文字列（`dominance` を含まない JSON）が違うため、別に採点する。「制限」は、目盛りを 5 段階・3 段階に変えてプロンプトから問い直す再測定とは**別の操作**で、報告でも区別する（§4.2 の表）。

**E2 の 729 状態のスコアは、既存の G1 の保存値から得られる見込み（要確認）**: `results/rebuttal/g1_scoring/g1a_*_001/behavioral/`（8 モデル）と `g1_beh_qwen_base_001` に、Behavioral の候補ごとの合計 LL と候補トークン数が保存されている（`raw_recorder` の記録。G1-a・G1-b の docs による）。token 平均 LL は「合計 LL ÷ 候補トークン数」で復元できる。**ただし、保存されている課題（Reader・Self）、ペア、配列の形は未確認**で、Step 9 で確認する。使えれば、E2 の GPU は VA-81 の採点だけになる（§6）。読み取り専用で、`results/` は変更しない。

**E2 が比べる「主解析の相関」（U5。コードを読んで確認した事実）**: Behavioral（AIPsy 4 分割）の RQ4 の **`delta_coupling`**（`behavioral/analysis/summarize_behavioral_aipsy.py:316〜349`。論文の「主指標」と注記されている）。matched pair（Clinical − Neutral）ごとに、Reader 課題の変位 Δ_reader = E[·]_clin − E[·]_neut と、Self 課題の変位 Δ_self を作り、その **Pearson の相関係数 r**（n = 192 ペア）を、モデル（alignment: Base / Instruct）×軸ごとに出す。信頼区間は `statistics.compute_correlation_bootstrap_ci`（ペア単位の復元抽出、B=1000、95% パーセンタイル区間、seed 42）。公表値は `behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_coupling_rq4.csv`（`correlation_type == delta_coupling`）。固定する比較の規則は §4.2 の表。

### 1.2 E1 の既存資産（調査で分かった重要な点）

- **G6（陽性対照・検出感度の再校正）の計画 v2 は承認済みで、config（`configs/rebuttal_g6.yaml`）、コード（`scripts/rebuttal/g6_sensitivity.py`）、テスト（`tests/test_g6_sensitivity.py`）が既にある。** コードの docstring は、実行には GPU 承認と SLURM ジョブ ID が必須であることを定めている。実行は未承認。Requirements Analysis で読んだ `codekb/emo2/business-overview.md` は G6 を含んでいない（codekb の更新が遅れている）。
- E1 は G6 と**目的が重なる部分**（陽性対照の感度）と、**重ならない部分**（閾値の規則 A/B/C、検出力 80% の標本数見積もり、強い対照、独立な新刺激）がある。
- **G6 の結果を E1 の較正データには使えない。** G6 は既存の 192 ペアの内側の分割で、Confirmation の 96 ペアも使用済みである（G6 計画 v2 §6）。FR1.3 は、較正・評価の少なくとも一方を、既存 192 ペアと独立な新刺激集合にすることを要求する。
- **E1 の「現実的な対照」の部位は、Gate の部位に固定する（L14、`prompt_end`、Self→Self 置換）。** G6 は 12 構成から選ぶスクリーニングだが、E1 は構成を選ばず、Gate が使う部位を 1 つだけ評価する。
- 再利用する部品（**読み取り専用の import のみ。書き換えない**）: `u0_model`（`batch_aligned` の活性の取得。E1 の「自然な差の向き」の取得に使う）、`u0_protection`（作業木のハッシュ保護）、`u0_synthetic`（CPU 用の偽 Engine）、Gate が使う既存の `models/hooks.py` の `ActivationHookManager`、`interventions.estimate_interventional_slope`、`statistics.compute_bootstrap_ci`。**run 管理（`u0_runs`）と記録の検査（`u0_records`）は import せず、E1・E2 専用の `future_runs.py`・`future_prereg.py` に同等の保証を実装する**（U10。G6 が並行作業中で、これらの変更が続いているため）。依存する `u0_*` の API（関数名・引数）と、import した各ファイルの SHA-256 は manifest に記録し、API が変わっていればテストが失敗して知らせる。
- **予約語**: `u0_records.RESERVED_VERDICTS = ("established", "not_established", "GO", "NO_GO")` は、文字列の値が完全一致すると出力を拒否する。E1 は同じ 4 語を `future_prereg.py` に**自前の定数として持ち**（`u0_records` を import しない）、`u0_records` が存在する場合に定数が一致することを読み取り専用のテストで確かめる。E1 の判定ラベルは、計画書の概念（GO / NO_GO / 判定不能）と**出力を分ける**: 出力は `sufficiency_slope_met` / `sufficiency_slope_not_met` / `not_evaluable`（予約語でない）とし、対応表は計画書（§4.1）にだけ置く。**この出力は Gate の十分性の 1 項目（`min_sufficiency_slope`）の判定にとどまり、Gate 全体の GO を確立したとは報告しない**（U9）。

### 1.2b G6 の変更ファイル 2 件の確認（計画の承認前に通知された変更）

- 対象: `scripts/rebuttal/g6_sensitivity.py`（更新 2026-11-18 01:10 JST、44 KB）と `docs/rebuttal_g6_recalibration/evidence/verify_g6_real_cpu.py`（01:10 JST）。**私（このセッション）は変更していない。** 両ファイルは未追跡（git に履歴がない）ため、差分は取れない。代わりに、並行して行われた G6 の実装・CPU 検証の記録（`docs/rebuttal_g6_recalibration/implementation_record.md`、01:21 JST）と、証跡 `evidence/verify_g6_real_cpu_output.txt`、現在のコードを読んで確認した。
- **確認できた事実**: 変更は G6 の実装そのもの（12 構成、P-0・P-1・P-3、辞書式の選択、run 種別 cpu_test / dry_run / production）。記録によれば、config 転記、30 件のテスト、全体 pytest 759 件合格、`--preflight`、実モデル CPU 検証（恒等差 0.0、単一トークン経路が既存経路と log-lik ビット一致、`pad_to=320` に対し最大結合長 221）まで完了。**GPU は未実行・未承認**。
- 同じ作業で、`scripts/rebuttal/u0_model.py`（`HFEngine.site_positions` / `capture_site` / `expected_site` / `n_layers` の追加）、`u0_synthetic.py`、`u0_records.py`（`EXPERIMENT_IDS` に `g6`）も追加・変更されている（いずれも未追跡）。
- **E1 の再利用部分との整合性**:

| 再利用する部分 | 整合性の確認結果 |
|---|---|
| `HFEngine.expected_site`（単一層・単一トークンの置換） | E1 の現実的な対照（L14・`prompt_end`・単一トークン）に使える。G6 の記録で、既存の単一部位の経路と **log-lik がビット一致**（差 0.0）。`batch_aligned` 専用で、E1 も `batch_aligned`（NFR6）なので整合 |
| 層の指定 | G6 は L20 / L18〜22 を spec で固定。E1 は **L14**（Gate の部位。28 層で相対深度 0.519）を E1 自身の spec で渡す。G6 の config・構成登録ハッシュ（`196a36a0…`）には触れない |
| `prompt_end` の位置 | G6 の記録で、`prompt_end` は応答直前のテンプレート末尾（`assistant`、`\n` など）。単一トークン（最終位置）の E1 には影響しない。8 トークンの「終点整列窓」は E1 で使わない |
| 恒等性 | prompt_end は全候補で 0.0（記録）。pre_A の構造的な非恒等は E1 の部位に無関係 |
| 統計（β_matched、Δβ、ペア単位ブートストラップ） | **E1 は G6 の関数を import せず、閉形式を自前で実装し、G6 側が存在すれば一致を検査するテストを置く**（G6 側が今後も変更されうるため、結合を避ける） |
| `EXPERIMENT_IDS`（`u0_records.py`、`u0_runs.py` が検査） | `e1`・`e2` が無い。**著者の決定（U10）により `u0_records.py` は変更しない。** E1・E2 専用の `future_runs.py` で run を管理する（§2.1、§4.4） |

- **既存の変更を上書きしない方針（U10。著者の決定）**: この計画の実装は、`u0_*.py`（`u0_records.py`、`u0_runs.py`、`u0_model.py`、`u0_synthetic.py` を含む）、`g6_sensitivity.py`、`configs/rebuttal_g6.yaml`、G6 のテストとドキュメントを**書き換えない**。例外は設けない。承認の通知の時点で、G6 側の変更済みファイルは 14 件に増えていた（`preregistration_revision_log.md`、`pre_a_gate_proposal.md` など。別の `paper_review_check_20261117/` も含む）ので、G6 の作業は続いていると見て、E1・E2 は G6 側の内部に依存しない。
- **重要な発見（統計量の不一致。U8）**: V3 の Gate の「十分性」は、`estimate_interventional_slope(alpha_grid, …)`（`v3/primary/run_rq1_state_induction.py:122`）という **α（用量）の格子上の介入の傾き**で、閾値 `min_sufficiency_slope: 0.1` は、その傾きの 95% 区間の下限に対して判定される（同 :884〜:891）。一方、G6 の β_matched は、**donor 状態の置換**の変位を自然な差 n_i に回帰した傾きで、用量の格子がない。**統計量が別物なので、置換の効果量から求めた閾値を、そのまま Gate の傾きに当てはめることはできない。**
- **Gate の傾きの定義（コードを読んで確認した事実。E1 が踏襲する）**: 設定の α 格子は `[-1.0, -0.5, 0.0, 0.5, 1.0]`（`configs/v3_experiments.yaml:28`）。ペア（刺激）ごとに、**Neutral のプロンプトの `prompt_end` の隠れ状態へ、方向 d を α × hidden_std だけ注入**し、shift = 介入後の E[·] − 介入なし（clean_neu）の E[·] を α ごとに得る（同 :528〜:559）。`estimate_interventional_slope` は、**そのペアの (α, shift) の OLS の傾き** Cov(α, shift)/Var(α)（`interventions.py:158〜181`。「1 SD に正規化した用量あたりの自己報告の変化」）。集計は**ペアごとの傾きの平均**で、区間は `compute_bootstrap_ci`（ペア単位の復元抽出、B=1000、95% パーセンタイル、seed 42。同 :790）。判定は区間の**下限 > 閾値**（`>`、同 :891）。
- また、Gate には十分性のほかに、特異性（0.05）、必要性（0.05）、トピック TVD（0.15）の閾値がある（同 :881〜:884）。E1 が較正するのは、R1 で未較正と示された **`min_sufficiency_slope` のみ**とする（他は対象外。U9。著者が承認済み）。**E1 の出力は十分性の 1 項目の判定にとどまり、Gate 全体の GO を確立したとは報告しない。**

### 1.3 E3 の既存資産と不足

- `configs/models.yaml` に `scale_3b`（Qwen2.5-3B、Llama-3.2-3B）と `scale_7b`（Qwen2.5-7B、**Llama-3.1-8B**、OLMo-2-7B）がある。**どちらにも `base_revision` / `instruct_revision` がない。** 本番は revision が必須（`CLAUDE.md`）なので、固定が前提条件になる。7B 側の Llama は 8B である（「7B」は名目）。
- `scripts/run_production_scale_ablation.sh` は `--stage v2` に固定されている。E3 の Behavioral と V1 には使えない。
- `run.py` は `--stage behavioral|v1|…`、`--model-set`、`--family`、`--dry-run` を受け、`primary_small` 以外は `results/ablation/<model_set>/` に隔離される（`io.py`）。**したがって E3 の実行本体に新コードは要らず、必要なのは revision の固定、前提検査、コマンド・ジョブ定義の案、規模以外の差の記録表。**
- `results/ablation/scale_3b/`、`scale_7b/` には `dry_run/`（と `scale_3b/raw/archive/`）しかない（要件分析時に確認）。

### 1.4 所要時間の実測値（`results/logs/*.log` の `Elapsed Time`。**対象モデル数・実行範囲はログ名からは特定できていない**）

- Behavioral（primary_small）: 39,032 秒（約 10.8 時間）、別の実行 280 秒。
- V1（primary_small）: 90,638 / 93,158 / 134,315 秒（約 25〜37 時間）、別の実行 654 秒。
- ほかに、G2: 約 37 分（Qwen、H100 NVL）、G5: 729 候補 1 回 約 2.6〜3.4 秒（`rebuttal_g6_recalibration/implementation_plan.md`）。
- **V1 は Behavioral の約 2.3〜3.4 倍かかり、1B で数十時間規模。3B・7B の V1 は百時間を超えうる。** これは E3 の最大のリスクで、§6 の見積もりと、7B の管理者確認の必須化（U2）に反映する。

## 2. 変更ファイル一覧（ファイル単位）

### 2.1 新規（コード・設定）

| ファイル | 内容 | 要件 |
|---|---|---|
| `configs/future_e1_positive_control.yaml` | E1 の設定（spec / experiment / upstream / runtime）。モデル（Qwen Base・Instruct）、部位（L14・`prompt_end`）、強い対照・現実的な対照、閾値の規則 A/B/C の数式、検出力 80%、判定ラベル、較正用・評価用の刺激の ID ファイル、出力先、seed | FR1.1〜1.6, NFR3, NFR6 |
| `configs/future_e2_state_space.yaml` | E2 の設定。候補空間 4 種（va81 / vad729 / vad125 / vad27）、制限の定義（格子 {1,3,5,7,9}・{1,5,9}）、帰無分布の対照（U3）、許容幅の規則（5 パーセンタイル）、評価ペア ID、出力先 | FR2.1〜2.4 |
| `configs/future_e3_scale.yaml` | E3 の設定。model set、family（qwen・llama）、Stage（behavioral・v1）、実施順（3B → 7B）、7B の開始条件 3 件、規模以外の差の表の項目、出力先 | FR3.1〜3.5 |
| `src/affective_empathy_eval/future_prereg.py`（新） | 事前登録の共通部品: 設定のハッシュ（spec の正準化）、較正用・評価用の `pair_id` 重なり検査、既存 192 ペアとの重なり検査（ID と正規化した本文）、E2 の対照素材と 192 ペアの重なり検査、**新刺激集合の確定の検査（ID ファイルの SHA-256 と `decision_log.md` の登録行。未確定なら GPU run を拒否）**、出力の予約語検査（4 語を自前の定数で持つ。`u0_records` は import しない）、近似重複の検査（正規化した 5 語シングルの Jaccard。閾値は設定で固定）、`docs/decision_log.md` への事前登録行の存在検査 | FR1.3, FR5.1, FR6.2 |
| `src/affective_empathy_eval/future_runs.py`（新。**U10。E1・E2 専用の run 管理**） | `u0_runs` と同等の保証を自前で実装（§4.4）: 出力先 `<output_root>/<analysis>/<run_id>/` を `os.mkdir`（`exist_ok` なし）で原子的に確保、既存ファイルは上書きしない書き込み（一時ファイル→リンク。既存なら拒否）、出力先の外・入力ファイルへの書き込みの拒否、管理ファイル（開始記録・manifest）は直接書けない、run_id のパターン検査、GPU 実行は承認記録なしに開始できない、manifest は 1 度だけ作成、成功の記録には作業木の保護検査（実行前後のハッシュ）が必要、`run_state`（allocated / started / final）の導出、コード状態（import した各ファイルの SHA-256）と環境の記録 | NFR1, NFR2, FR1.6, FR2.4 |
| `src/affective_empathy_eval/state_space.py`（新） | E2 の純関数: 格子の部分集合の定義、保存した平均 LL からの制限（Softmax のやり直し）、期待値、正規化エントロピー H と識別性 D=1−H（**別の量として扱う**）、帰無分布の D の 95 パーセンタイル、中央値のブートストラップ、`delta_coupling` の r と差の信頼区間、同値性の判定（差の区間が ±δ に収まるか）、G1 の保存値の再利用の検査（§4.2） | FR2.1〜2.3 |
| `scripts/future/e1_stimulus_split.py`（新、CPU） | 新刺激集合の取り込み検査（列・pair の形、既存 192 ペアとの重なり 0）、較正用・評価用の分割と ID ファイルの出力 | FR1.3 |
| `scripts/future/e1_positive_control.py`（新、GPU 部あり） | 強い対照（回答トークン直前の残差を、目標の VA を答えた別入力の残差で置換）と、現実的な対照（L14・`prompt_end`。Gate と同じ α 格子上の傾き。§4.1・U12）の実行。run 種別は `cpu_test` / `dry_run` / `production`。承認参照と SLURM ジョブ ID を必須にする。run 管理は `future_runs.py` | FR1.1, FR1.6, NFR1, NFR6 |
| `scripts/future/e1_gate_calibration.py`（新、CPU） | 較正データの傾き Γ から閾値（規則 A/B/C）を §4.1 の式で計算して固定、検出力 80% の標本数を見積もり、評価データで `min_sufficiency_slope` の 1 項目だけを再判定。出力は `sufficiency_slope_met` / `sufficiency_slope_not_met` / `not_evaluable`（独立性を満たさない場合は `exploratory_` 付き）。Gate 全体の判定は出さない | FR1.2, FR1.4, FR1.5 |
| `scripts/future/e2_state_space.py`（新、GPU 部あり） | 較正（帰無分布）と評価の 2 フェーズ。VA-81 は GPU で採点。VAD-729 は G1 の保存値を**優先して再利用**（§4.2 の一致条件を満たす場合のみ。満たさなければ停止して追加 GPU 実行の承認を求める）。候補ごとの平均 LL を保存。125・27 は CPU で制限して再計算。run 種別は `cpu_test` / `dry_run` / `production`。run 管理は `future_runs.py` | FR2.1〜2.4, NFR1, NFR6 |
| `scripts/future/e2_precheck.py`（新、CPU。**GPU・評価結果を使わない**） | δ・M・τ を事前固定する前の確認: δ の根拠（公表値の信頼区間の半幅）、同値性の検出可能性（シミュレーション）、τ（95 パーセンタイル）の推定精度（M=200 の対照の復元抽出）を出力し、固定値の根拠として `docs/decision_log.md` に残す | FR2.3（§4.2） |
| `scripts/future/e3_preflight.py`（新、CPU） | revision の固定の検査、family・Stage・出力先の検査、`run.py --dry-run` の実行、規模以外の差（層数、隠れ次元、注意方式、語彙・トークナイザの版、候補ごとのトークン長、pinned revision）の表の出力 | FR3.1〜3.5 |
| `scripts/future/estimate_resources.py`（新、CPU） | 設定に書いた実測値の定数から、実験ごとの GPU 時間・VRAM を概算し、表を出力（式と出所を併記） | FR4.1 |
| `scripts/future/slurm/e1_*.sbatch`、`e2_*.sbatch`、`e3_*.sbatch`（新） | SLURM ジョブ定義の**案**（ファイルのみ。投入しない）。`--partition` と `--gres` を明示、CPU は 2 コア | FR4.2, FR4.3 |
| `scripts/future/README.md`（新） | 実行コマンド案（`--dry-run` 用と、承認後のみの本番用）、承認の手順 | FR4.3 |

### 2.2 新規（テスト）

| ファイル | 内容 | 要件 |
|---|---|---|
| `tests/test_future_prereg.py` | 較正・評価の重なり検査、既存 192 ペアとの重なり検査、予約語の混入の検査、事前登録行の検査 | FR1.3, FR5.1, FR6.2 |
| `tests/test_future_e1.py` | 閾値の規則 A/B/C の数式、検出力の見積もり、強い対照の未検出で `not_evaluable` になること、較正データ上の判定が確証的に扱われないこと、合成の偽 Engine での run | FR1.1〜1.6 |
| `tests/test_future_e2.py` | 制限が格子の部分集合になること（125・27 の個数と値）、Softmax のやり直し、正規化エントロピー（一様で 1.0）、帰無分布の 5 パーセンタイル、判定の語が 2 つだけであること、dry-run の合成値の隔離 | FR2.1〜2.4 |
| `tests/test_future_e3.py` | revision 未固定で停止すること、family が qwen・llama だけ、Stage が behavioral・v1 だけ、7B の開始条件 3 件が揃わなければ停止すること、`run.py --dry-run` のコマンド組み立て | FR3.1〜3.5 |

### 2.3 変更（既存ファイル。最小限）

| ファイル | 変更 | 理由 |
|---|---|---|
| `configs/models.yaml` | `scale_3b`・`scale_7b` の qwen・llama に `base_revision` / `instruct_revision` を追加（HF の commit SHA。ネットワークで確認、GPU 不要）。OLMo は E3 の対象外なので触らない | 本番の revision 必須（E3 の前提）。仕様の変更なので `decision_log.md` に記録 |
| `docs/decision_log.md` | 末尾に行を追記: E1 の閾値の規則と判定ラベル、E2 の許容幅の規則、E3 の revision。**既存行は変更しない** | FR5.1、NFR4 |

### 2.4 新規（記録）

- `docs/acceptance_experiment_plan/`: `implementation_plan.md`、`task.md`、`walkthrough.md`（日本語。`AGENTS.md` の規約）。既存の `docs/` のファイルは上書きしない。
- 監査上の追記（§7）。

### 2.5 変更しないもの

`scripts/run_candidate_space_sensitivity.py`、`scripts/run_production_scale_ablation.sh`、`configs/rebuttal_*.yaml`、`scripts/rebuttal/`、`src/affective_empathy_eval/likelihood.py`（未コミット変更あり）、`results/` 配下すべて、`iclr2027/`（論文）、`v1/data/processed/` の CSV。

## 3. 実装・検証のステップ（test-after。層ごとに実装してからテストを書いて実行する）

- [x] Step 1: プロジェクト構成と設定の骨格。`scripts/future/`、`scripts/future/slurm/` の作成と、`configs/future_e{1,2,3}_*.yaml` の骨格（モデル ID・閾値・seed は設定にだけ置く）
- [x] Step 2: 既存のテスト実行環境の確認。`.venv` で `python -m pytest -q` が通ること（現状の基準）と、新規テストの単体コマンドを記録（`unit-test-instructions.md`）
- [x] Step 3: 共通部品 `future_prereg.py`（設定ハッシュ、pair_id・本文・近似重複の重なり検査、予約語検査、新刺激の確定の検査、事前登録行の検査）と、E1・E2 専用の run 管理 `future_runs.py`（§4.4。`u0_*` は import も変更もしない）を実装
- [x] Step 4: `tests/test_future_prereg.py`（run 管理の保証の各項目を含む）を書いて実行
- [x] Step 5: E1 の CPU 部を実装: `e1_stimulus_split.py`、`e1_gate_calibration.py`（閾値 A/B/C、検出力、Gate ラベル、独立性を満たさない場合の `exploratory_*` 固定）。**`slope_spec`（α 格子・傾きの定義・符号・集計・集計単位。§4.1）を設定の 1 ブロックに固定し、較正・評価が同じ関数・同じハッシュで動くことをテストで確かめる（U8）。閾値の式（符号・絶対値の扱い。§4.1）を `task.md` に転記する。新刺激集合の確定（ID ファイル・SHA-256・`decision_log.md` への登録）が済んでいなければ、GPU 部を実行可能にしない（U4）**
- [x] Step 6: E1 の GPU 部を実装: `e1_positive_control.py`（強い対照、現実的な対照、run 種別、承認の検査）。**実モデルは読まない。`cpu_test`（偽 Engine）で動作確認する**
- [x] Step 7: `tests/test_future_e1.py` を書いて実行
- [x] Step 8: E2 のライブラリ `state_space.py` を実装（格子の制限、H と D=1−H の別扱い、帰無分布の D の 95 パーセンタイル、同値性の判定、G1 再利用の検査）。`scripts/future/e2_precheck.py` を実装
- [x] Step 9: E2 のスクリプト `e2_state_space.py` を実装（較正・評価、dry-run の隔離、主解析の出力の読み取り参照）。主解析の相関（`delta_coupling` の Pearson r、n=192、B=1000、seed 42。§1.1）と、頑健条件・δ・帰無分布の規則（§4.2）を、実装前に `task.md` と設定ファイルへ固定する。G1 の保存値（`results/rebuttal/g1_scoring/`）が、§4.2 の 6 つの一致条件を満たすかを読み取り専用で検査する（U11）。満たさなければ**停止し、追加 GPU 実行の承認を求める**（静かに採点し直さない）。run 管理は `future_runs.py`（U10）
- [x] Step 10: `tests/test_future_e2.py` を書いて実行
- [x] Step 11: E3: `models.yaml` に revision を固定（HF の commit SHA を確認。`decision_log.md` に追記）、`e3_preflight.py` を実装
- [x] Step 12: `tests/test_future_e3.py` を書いて実行
- [x] Step 13: 資源見積もり `estimate_resources.py`（推定と実測を別の列に出し、`basis` を全行に付ける。§6.1）と SLURM ジョブ定義案（`scripts/future/slurm/`）、`scripts/future/README.md` を作成。**投入はしない。実測値の欄は「未実測」のまま**
- [x] Step 14: 各設定の `--dry-run`（E1: `cpu_test` と重みを載せない dry-run、E2: 同、E3: `run.py --dry-run`）を実行し、出力が `dry_run/` と `scratch/` に隔離されていることを確認
- [x] Step 15: 検証の一括実行: 新規テスト 4 ファイル → 既存スイート（`python -m pytest -q`）→ `ruff check` → `ruff format --check`。実行できなかったものは理由とともに報告
- [x] Step 16: 環境・ビルドの設定の確認（`pyproject.toml` は変更しない。pytest の収集対象に `scripts/future` が入らないこと）
- [x] Step 17: ドキュメントと追跡: `docs/acceptance_experiment_plan/`、`docs/decision_log.md` の追記、`code-summary.md`、`traceability.json`

## 4. 実験ごとの設計（設定ファイル、コード、検証方法、出力先）

### 4.1 E1: 陽性対照の再設計と Gate 閾値の較正（最優先）

| 項目 | 内容 |
|---|---|
| 設定 | `configs/future_e1_positive_control.yaml`。対象: Qwen2.5-1.5B の Base と Instruct（Q2）。部位: L14・`prompt_end`（Gate と同じ）。測定空間: VA-81（V2/V3 と同じ）。数値規約: `batch_aligned`、`pad_to` は dry-run で最大結合長を確認して固定、恒等性 0.0（G2・G6 と同じ） |
| 強い対照 | 出力の候補分布を直接動かすことが自明な操作（回答トークン直前の残差を、目標の VA を答えた別入力の残差で置換）。検出できなければ `not_evaluable`（手続きの欠陥）。**強い対照の成功は、L14 の弱い介入を検出できることの根拠にしない** |
| 現実的な対照（**U12。案**） | L14・`prompt_end`・Self 課題。**Gate と同じ注入の機構**（`ActivationHookManager` の方向注入、同じ α 格子、同じ hidden_std による正規化）で、注入する方向だけを、**ペアごとの自然な差の向き** u_i = (h_aff,i − h_neu,i)/‖h_aff,i − h_neu,i‖（同じ部位の隠れ状態。`batch_aligned` で取得）にする。G2 の条件 P1（Self→Self 置換）を、用量付きに拡張したもの。**効果量が Gate の傾きと同じ統計量になる**ことが目的 |
| **主効果量の定義（U8。条件付き承認の条件）** | 主効果量は Gate と同じ `interventions.estimate_interventional_slope`。**較正用と評価用で、次の 5 つを 1 つの `slope_spec`（設定の 1 ブロック。ハッシュを両 manifest に記録。不一致なら拒否）に固定して統一する**: ① **α の格子** A = [−1.0, −0.5, 0.0, 0.5, 1.0]（`configs/v3_experiments.yaml:28` と一致することをテストで検査）、② **傾きの定義** γ_i^a = Cov(α, s_i^a(α)) / Var(α)（ペア i ごとの OLS。s_i^a(α) = E_a[注入後の Neutral] − E_a[clean の Neutral]、a ∈ {V, A}）、③ **符号** = α は符号付きの用量、正の γ は「注入の向きに E_a が増える」。向き u_i と hidden_std の規約は較正・評価で同一で、**評価側で再推定しない**（hidden_std は較正データで推定して凍結）、④ **集計** Γ^a = (1/N) Σ_i γ_i^a（ペアごとの傾きの平均）、⑤ **集計単位** = 刺激ペア（`pair_id`）、区間はペア単位の復元抽出（B=1000、95% パーセンタイル、seed 42）。**恒等性**: α=0 の shift は厳密に 0.0 でなければ run を停止。**副次指標**: G6 型の β_matched（置換の変位を自然な差に回帰した傾き）は同じ run で併記する副次の量で、閾値・判定には使わない |
| **閾値の式（符号と絶対値の扱いを含む。U8）** | 軸 a ∈ {V, A}。較正データのブートストラップ（B=1000、seed 42）の傾きの分布 {Γ\*^a_b} の中央値を m^a とする。**規則 B（主）**: θ_B^a = 0.5 · m^a。ただし **m^a > 0 かつ 較正の Γ^a の 95% 区間の下限 > 0 のときだけ定義する**。そうでなければ θ_B^a は**未定義**で、その軸は `not_evaluable`。**絶対値は取らない**（負の傾きを正に読み替えない）。符号の反転や下限（床）値の代入もしない。**規則 A（感度）**: θ_A^a = 較正の Γ^a の 95% 区間の下限（> 0 のときだけ定義）。**規則 C（感度）**: θ_C^a = c · n̄^a、n̄^a = (1/N) Σ σ_{e_i,a} · (E_a[Clinical_i] − E_a[Neutral_i])（σ は事前固定の符号表 `affect_directions.AIPSY_EXPECTED_DIRECTION`。**観測の符号では反転しない**）、c は設定で固定（暫定 0.5）、n̄^a > 0 のときだけ定義（単位が用量あたりの傾きと自然変位で異なるため、R1 と同じ比較として感度分析にのみ使う）。**判定（評価データ）**: 軸 a で θ^a が定義され、**Γ_eval^a の 95% 区間の下限 > θ^a**（Gate と同じ厳密な `>`）のとき、その軸は満たす。十分性の 1 項目は **V・A の両方を満たしたとき** `sufficiency_slope_met`、定義済みの軸のどちらかが満たさなければ `sufficiency_slope_not_met`、θ が未定義・強い対照が未検出・恒等性が不成立なら `not_evaluable`。θ は評価の前に較正データだけから計算して固定する（`decision_log.md` と設定ハッシュに登録。評価結果で変更しない） |
| **Gate 閾値の較正の範囲（U9。承認済み）** | 較正するのは Gate の **`min_sufficiency_slope`（現在 0.1）のみ**。特異性・必要性・トピック TVD の閾値は対象外。**出力は十分性の 1 項目の判定にとどまり、Gate 全体の GO を確立したとは報告しない。** 既存の V3 の Gate の傾き（別の方向・別のデータ）と θ を比べる場合は、記述的な参考値とし、確証的に扱わない |
| 検出力 | 80%。評価で「Γ_eval の区間下限 > θ」を検出できる確率: 真の傾きを較正の Γ^a とみなすと、必要な N ≥ ((z_{0.975} + z_{0.80}) · s^a / (Γ^a − θ^a))²（s^a は較正データのペアごとの傾き γ_i^a の標準偏差。z_{0.975}=1.96、z_{0.80}=0.84）。規則 B では Γ^a − θ^a = 0.5 Γ^a。独立した刺激を単位とし、足りなければ刺激を増やす（刺激の追加は U4 に依存） |
| データと独立性（**U4。条件付き承認の条件を反映**） | ① **新規刺激集合は、いずれの GPU run（dry-run を含む較正・評価）より前に確定する。** 確定 = ID ファイル（`pair_id`、本文の SHA-256）の作成、`docs/decision_log.md` への登録（ファイルの SHA-256 とコミット）、以後の変更の禁止。確定前は `e1_positive_control.py` の production / dry_run が停止する（`future_prereg` が登録行とハッシュを検査）。② 較正用と評価用の `pair_id` の積集合は空。③ 少なくとも一方は、既存 192 ペアと `pair_id` も本文（正規化した文字列）も重ならず、既存ペアから派生もしていない新刺激集合。④ **②③のどれかを満たさない場合、確証的な判定を禁止する**: `e1_gate_calibration.py` は `confirmatory: false` に固定し、出力できるラベルを `exploratory_sufficiency_slope_met` / `exploratory_sufficiency_slope_not_met` / `not_evaluable` に限る（確証的ラベルの出力はコードが拒否し、テストで検証する）。検査の結果（重なりの件数）は manifest に保存する。⑤ **新刺激集合の独立性の検証**: (i) `pair_id` と刺激 ID の重なり 0、(ii) 正規化した本文の完全一致 0、(iii) 近似重複（正規化した 5 語シングルの Jaccard ≥ 0.5。暫定値）0、(iv) 出所の記録（作成者・作成日・作成方法。既存ペアからの派生でないことの申告と、本文の SHA-256）、(v) 検査の実行結果を ID ファイルと一緒に `decision_log.md` に登録 |
| 判定ラベル | 計画上の語（GO / NO_GO / 判定不能）→ 出力のラベル: `sufficiency_slope_met` / `sufficiency_slope_not_met` / `not_evaluable`（確証的ラベル。上の ②③ を満たす場合だけ。満たさなければ `exploratory_` 付き）。強い対照の未検出は `not_evaluable`。較正データ上の判定は報告しても確証的に扱わず、`confirmatory: false` を付ける。**Gate 全体の GO を意味するラベルは出さない** |
| 検証 | CPU の偽 Engine（`u0_synthetic`）での閾値・検出力・ラベルのテスト、予約語の検査の通過、`--dry-run`（重みを載せない） |
| 出力先 | `results/future/e1_positive_control/<run_id>/`。CPU テストは `scratch/future_cpu_test/`。既存の `results/` は書き換えない |
| GPU の段取り（承認制、run_id ごと） | ① `e1_dry_001`（4 ペア。恒等 0.0、最大結合長、所要時間）→ ② `e1_calib_001`（較正データ。両モデル）→ CPU で閾値・標本数を計算し、`docs/decision_log.md` と設定にコミットして固定 → ③ `e1_eval_001`（評価データ。両モデル）→ CPU で十分性の 1 項目を判定（Gate 全体は判定しない） |

### 4.2 E2: 状態数を絞った感度分析

| 項目 | 内容 |
|---|---|
| 設定 | `configs/future_e2_state_space.yaml`。候補空間: va81、vad729、vad125（{1,3,5,7,9}³）、vad27（{1,5,9}³）。対象: Qwen2.5-1.5B の Base と Instruct |
| 次元削減と離散化の区別 | 次元削減 = va81 と vad729 の比較。離散化 = vad729 → vad125_restricted → vad27_restricted（同じ 3 次元で、候補の格子だけを制限する）。2 つの比較の対を別々に報告し、混ぜない |
| **125・27 状態の定義と再正規化（U1。承認の条件）** | 729 状態の候補 c=(v,a,d) の token 平均 LL を m_c とする（`compute_sequence_likelihoods_for_candidates` の戻り値。温度 1.0、`normalize_length: true`）。**制限した格子** S₅ = {1,3,5,7,9}³（125 個）、S₃ = {1,5,9}³（27 個）。**再正規化**: p_S(c) = exp(m_c − max_{c'∈S} m_{c'}) / Σ_{c'∈S} exp(m_{c'} − max_{c'∈S} m_{c'})（c∈S）。これは「729 状態の Softmax 確率 p(c) を S に限って足し合わせた値で割り直す」ことと数学的に同一で、**m_c は 729 の採点で得たものをそのまま使い、再計算しない**（token 平均は候補ごとに決まるので、部分集合を取っても変わらない）。期待値は**元の 1〜9 の値**で計算する（E[V] = Σ_{c∈S} p_S(c)·v。目盛りを 1〜5 に付け替えない）。**再測定との区別**: プロンプトは 1〜9 の評価尺度のままで、尺度を 5 段階・3 段階に変えて問い直していない。候補の名前・出力・報告の語は `vad125_restricted`・`vad27_restricted`・「制限」とし、「5 段階」「3 段階で再測定」とは書かない。再測定は GPU が要る別の実験で、本計画の対象外 |
| 妥当性基準（**U5 の固定。実装前に確定する値**） | (a) **頑健性**: 比較する量は、主解析の `delta_coupling`（§1.1）の Pearson r（Reader と Self の Δ の相関）。**分析単位は matched pair（`pair_id`、n=192）**、モデル（Qwen Base・Qwen Instruct）×軸（V・A。VA-81 に D が無いため、空間間の比較は V・A のみ。D は VAD 3 空間の参考値）。**信頼区間**: 各空間の r は `statistics.compute_correlation_bootstrap_ci`（ペア単位の復元抽出、B=1000、95% パーセンタイル区間、seed 42）。**空間間の差** Δr_s = r_s − r_729 は、**同じ復元抽出の添字を 729 と s で共有するペア対応ブートストラップ**（B=1000、seed 42、95% パーセンタイル区間）。**頑健と判定する条件**（空間 s ごと・軸ごと。**差の区間が 0 を含むだけでは判定しない**）: ① **Δr_s の 95% 区間の全体が [−δ, +δ] に収まる**（下端 ≥ −δ かつ 上端 ≤ +δ。同値性の判定）、② r_729 の 95% 区間が 0 を含まないとき、sign(r_s) = sign(r_729)（含むときは符号の条件を課さず、そのことを報告する）。**δ = 0.10 は暫定値**で、下の「固定前の確認」を経て事前固定する。区間が [−δ, +δ] に収まらなければ「未確認」（区間が広くて同値性を示せない場合も「未確認」。「差がない」とは書かない）。**再現の検査**: 729 状態で E2 の経路が作る r が、公表値（`behavioral_aipsy_coupling_rq4.csv`）と G1 の許容（`TOL_COUPLING_R`）以内で一致すること。一致しなければ停止（比較の基準が主解析と同じものでないため）。(b) **識別性**: 下の「帰無分布と判定規則」。(a) と (b) を両方満たすとき「基準の範囲で矛盾なし」、それ以外は「未確認」。(b) は必要条件で、(a)(b) を満たしても妥当性の証明とは書かない |
| **帰無分布と判定規則（U3。H と D を混同しない）** | **量の定義**: 正規化エントロピー H = H(p)/log K（K は 81・729・125・27、p は token 平均 LL の Softmax。一様で H=1）。**識別性 D = 1 − H**（一様で D=0、尖るほど大きい）。**以下の判定は D だけで書く。H の分位点と D の分位点は逆向きの関係にある（D の 95 パーセンタイル = 1 − H の 5 パーセンタイル）ので、計画・設定・出力・テストでは D だけを使い、H の分位点は使わない。** **対照プロンプトの生成（決定論的。LLM を使わない）**: (i) 素材は、AIPsy の評価刺激と ID・本文とも重ならない別コーパス（EmoBank 3-way。下の「EmoBank の確認」）の行。(ii) **長さの整合**: EmoBank の本文は短い文（例: 5〜20 語）で、AIPsy の刺激は 74〜163 語。長さが違うと D の分布が比較できないので、各対照について、**AIPsy の刺激の語数の経験分布（`word_count` 列。内容は使わない）から目標語数を seed 固定で引き**、EmoBank の複数の文を seed 固定で連結して目標語数に合わせ、**単語順を seed 固定で無作為に並べ替える**（語の集合と長さは保つ。意味の構造だけを壊す）。(iii) プロンプトの枠（テンプレート、Reader・Self の課題文）は評価と同じ。M 件（**M=200 は暫定**）、seed 42。較正に使う対照は、主解析の効果の推定には使わない（D の分布を得るだけ）。**独立性**: 素材の ID・正規化した本文の完全一致・近似重複（5 語シングルの Jaccard ≥ 0.5）が、AIPsy の評価刺激と 0 件（`future_prereg` が検査。重なれば停止）。**帰無分布**: モデル×空間×課題ごとの、M 件の対照の D の経験分布。**判定規則（評価の前に固定）**: 閾値 τ_D(モデル, 空間, 課題) = 帰無分布の **D の 95 パーセンタイル**（片側 5%）。評価では、ペアごとの D_pair = (D[Clinical] + D[Neutral])/2、統計量 = ペア（n=192）の D_pair の**中央値**、区間 = ペア単位の復元抽出（B=1000、seed 42）の 95% パーセンタイル区間。**評価側の区間の下限 > τ_D のとき、識別性を満たす**（上端ではなく下限。D が閾値を確実に超えることを要求する）。(b) は、すべての (モデル, 空間, 課題) で満たすことを要する。帰無分布の D が退化（標準偏差 0）なら `not_evaluable`。**片側 5%・中央値・M は暫定値で、「固定前の確認」の後に事前固定する** |
| **固定前の確認（δ・片側 5%・M の根拠と推定精度。GPU・評価結果を使わない）** | `e2_precheck.py` が、固定の前に次を出力し、結果と採用値の根拠を `decision_log.md` に残す: ① **δ の根拠**: 公表値 `behavioral_aipsy_coupling_rq4.csv`（読み取り）の `delta_coupling` の r の 95% 区間の半幅の分布（モデル×軸）。δ=0.10 がその半幅と比べてどの位置にあるか（δ が半幅より小さいと、主解析自身の不確かさより厳しい同値性を求めることになる）。② **同値性の検出可能性**: n=192、r の範囲、空間間の推定量の相関（高い。同じペアで比べる）を仮定した**シミュレーション**で、Δr の 95% 区間の半幅の分布を出し、δ=0.10 で同値性を示せる確率を見積もる。半幅が δ を超えるなら、δ の再検討を著者に求める（δ を黙って広げない）。③ **τ_D の推定精度**: M=200 の対照の D の 95 パーセンタイルの標準誤差（対照の復元抽出）と、M を増やした場合の変化。④ **片側 5% の根拠**: 帰無分布の 95 パーセンタイルを使う理由と、多重比較（モデル×空間×課題の個数）の扱い（個数、補正しないこと、その含意）を明記。固定した δ・片側 5%・M・根拠は、評価データを見る前に `decision_log.md` と設定ハッシュに登録する |
| **EmoBank 3-way の確認（利用条件と独立性。実施済みの事実と未確認を分ける）** | **確認できた事実（読み取りのみ）**: `v1/data/processed/` の `stimuli_vad_3way.csv`・`stimuli_vad_3way_test1k.csv`・`stimuli_vad_3way_test.csv`（各 1,000 行。列: id, split, V, A, D, text, reader/writer の VAD, stimulus_id）の本文と、`aipsy_4split_all.csv`（480 の一意な本文）の本文を、空白・大文字小文字を正規化して比べたところ、**完全一致は 3 ファイルとも 0 件**。**利用上の位置づけ**（`behavioral/README.md`）: `stimuli_vad_3way.csv` は Behavioral 本番の既定、`test1k` は V1 Phase A / V2 の既定で Behavioral 本番では使わない。E2 は帰無分布の素材としてのみ使い、効果の推定には使わない。**未確認**: (i) EmoBank の**ライセンス・再配布条件**は、リポジトリ内の README・docs・decision_log に記載が見つからなかった（外部で確認が要る。確認前に利用を確定しない）、(ii) **近似重複**（5 語シングルの Jaccard）はまだ検査していない（実装後に実行）、(iii) 素材の選択に使う行は、Behavioral の評価に使った行と重ならないようにするか（主解析との関係）は未決（U13） |
| **G1 の 729 状態スコアの再利用（U11。条件付き承認）** | **再利用を優先する。次の項目がすべて一致する場合のみ再利用する**: (1) `pair_id`（E2 の評価の 192 ペアと同じ集合）、(2) **モデルの revision**（G1 の manifest・`run_info.json` の model_id と revision が `models.yaml` の pinned revision と一致）、(3) **プロンプト**（課題 Reader・Self ごとのプロンプト文字列のハッシュが、E2 が `build_prompt` で作る文字列と一致）、(4) **採点方式**（token 平均 LL、温度 1.0、`normalize_length: true`、候補の境界の正規化 `canonicalize_prompt_candidate_boundary` が同じ。G1 の記録の `mean_log_likelihood` と「合計 LL ÷ 候補トークン数」が一致）、(5) **候補の順序**（`build_vad_candidates()` の `json_str` の順序のハッシュが、G1 の記録の候補順と一致）、(6) **配列の形状**（各レコードが 729 要素、レコード数 = ペア数 × 文数 × 課題数）。検査は読み取り専用で、`state_space.check_g1_reusable` が不一致の一覧を返す。**1 つでも一致しなければ停止し**（`reuse_refused`。静かに別のスコアへ切り替えない）、**729 状態の追加の GPU 実行の承認を著者に求める**（必要な GPU 時間は §6 の推定を添える）。VA-81 は G1 に無いので、GPU の採点が別途必要（通常の承認手続き） |
| 再利用 | `likelihood.py` の候補生成・採点、`statistics.compute_bootstrap_ci` / `compute_correlation_bootstrap_ci`、**E2 専用の `future_runs.py` の run 管理**（`u0_runs` は使わない。U10）。既存スクリプトの問題（§1.1 の #1〜#10）は新実装で解消 |
| 検証 | 制限の個数と値、一様分布でエントロピー 1.0、Softmax のやり直しの手計算との一致、dry-run が合成値を `dry_run/` に隔離すること、予約語の混入なし |
| 出力先 | `results/future/e2_state_space/<run_id>/`（候補ごとの平均 LL の配列を含む）。CPU の再計算結果は同じ run_id 配下の `derived/` |
| GPU の段取り（承認制） | 0. CPU: `e2_precheck.py` → δ・片側 5%・M を固定（`decision_log.md`）、G1 の再利用の検査（`check_g1_reusable`）→ ① `e2_dry_001`（4 ペア）→ ② `e2_calib_001`（帰無対照。va81・vad729 を採点。対照は新しい文なので G1 に無い）→ CPU で τ_D を計算して固定（`decision_log.md` に登録）→ ③ `e2_eval_001`（va81 を採点。vad729 は G1 の再利用の検査に合格すれば GPU なし。**不合格なら停止し、追加の GPU 実行の承認を求める**）→ CPU で vad125_restricted・vad27_restricted を制限して再計算し、判定 |
| 既存スクリプトの扱い | `run_candidate_space_sensitivity.py` は変更せず残す。実行しない。README に「本番に使わない理由（§1.1）」を記載 |

### 4.3 E3: 3B/7B のスケール検証（優先度低。最小限）

| 項目 | 内容 |
|---|---|
| 設定 | `configs/future_e3_scale.yaml`。family: qwen・llama。Stage: behavioral・v1。順序: scale_3b（Qwen2.5-3B、Llama-3.2-3B）→ scale_7b（Qwen2.5-7B、Llama-3.1-8B）。V2・V3、OLMo、gemma は対象外 |
| 実行本体 | 新コードなし。`python -m affective_empathy_eval.run --stage behavioral|v1 --model-set scale_3b|scale_7b --family qwen|llama [--dry-run]`（`run.py` の既存の引数）。出力は `io.py` の規約で `results/ablation/<model_set>/` に隔離 |
| 前提条件 | ① `models.yaml` の revision 固定、② 主解析と同じ刺激・プロンプト・推論パラメータ・指標・統計（model set だけ変える）、③ 層は相対深度 d = l/(L−1) で比較 |
| 規模以外の差の表 | family ごとに、層数、隠れ次元、注意方式（GQA など）、語彙数とトークナイザの版、候補（81/729）ごとのトークン長、pinned revision（`e3_preflight.py` が出力） |
| 7B の開始条件（**U2。著者が 3 条件で承認**） | (1) **3B の完了**（3B の対象 4 モデル × Behavioral・V1 の run がすべて完了し、結果が `docs/` に記録されていること）、(2) **著者の承認**、(3) **GPU 管理者の承認**、の**3 つをすべて満たすこと**。管理者が何を根拠に承認するか（V1 の所要時間の見積もり、割当の枠、実行ノード）の**具体的な手続きは未確定のまま残し**、**管理者への確認を 7B 実施前の必須条件とする**。`e3_preflight.py` は、`configs/future_e3_scale.yaml` の `scale_7b_gate` の 3 項目（`scale_3b_completed`、`author_approval_ref`、`gpu_admin_approval_ref`）が記録されていなければ、7B のコマンドを出さずに停止する。`gpu_admin_approval_ref` は空のままコミットし、承認が得られた時点で著者が記入する |
| 検証 | `models.yaml` の revision 検査、family・Stage の制限、7B の開始条件の検査、`run.py --dry-run`（各 model set・family・Stage） |
| 結果の扱い | 既存の結論を支持しなくても、主解析を置き換えず別の結果として報告（FR3.5） |

### 4.4 E1・E2 専用の run 管理（U10。既存の `u0_runs` と同等の保証）

`src/affective_empathy_eval/future_runs.py` は、`u0_*` を import も変更もせず、次の保証を自前で実装する。各項目に対応するテストを `tests/test_future_prereg.py` に置く（`scripts/rebuttal/u0_runs.py` が存在する場合は、同じ入力に対して同じ拒否になることを**読み取りのみ**の比較テストで確かめる。存在しなければ skip し、理由を報告）。

| 保証（`u0_runs` の既存の挙動に合わせる） | 実装 |
|---|---|
| **run_id と出力先** | 出力先は `<output_root>/<analysis>/<run_id>/`。run_id は固定のパターン（例: `e1_calib_001`）に一致しなければ拒否。output_root の外・直下でない出力先は拒否 |
| **追記専用（原子的な確保）** | 出力先は `os.mkdir`（`exist_ok` なし）で確保。同時に確保しようとしても 1 つしか成功しない。既存の出力先なら `RunExistsError`（既存は変更しない） |
| **上書きの拒否** | ファイルは「一時ファイルに書いてからリンクする」方式で新規作成のみ。既存のファイル・シンボリックリンクがあれば拒否。出力先の外・入力ファイルへの書き込みを拒否 |
| **管理ファイル** | 開始記録・manifest は `future_runs` だけが書ける（呼び出し側が直接書けない）。manifest は 1 度だけ作成。status は固定の列挙（`completed` / `failed`）。管理項目を `extra` で上書きできない |
| **GPU 実行の承認** | `dry_run`・`production` は、承認の参照と SLURM のジョブ ID（実行環境に存在）の記録なしに開始できない。`cpu_test` は `scratch/` にだけ書き、GPU を使わない |
| **証跡** | 開始記録（実行前）と manifest（実行後）に、設定の spec ハッシュ（`slope_spec` を含む）、コード状態（import した各ファイルの SHA-256、git の HEAD、未コミット差分の有無）、環境（GPU 名・ドライバ・torch・transformers の版）、入力ファイルの SHA-256、`run_kind`、刺激の ID ファイルのハッシュ、独立性の検査の結果を記録 |
| **作業木の保護** | 実行の前後で、`results/`・`data/`・`v1/data/processed/` のファイルのハッシュを比較し、変化があれば `failed` にする（成功の記録には保護の検査が必須）。**G6 の進行中の変更ファイルは保護の対象に含めず、`results/` の既存の成果物だけを対象にする** |
| **run_state** | 出力先の中身から allocated / started / final を導出（`run_state`、`is_usable_result` 相当） |

## 5. 要件との対応（FR・NFR → 計画のステップ・ファイル）

| 要件 | 対応するステップ | 主なファイル |
|---|---|---|
| FR1.1 強い・現実的な対照 | 5, 6, 7 | `e1_positive_control.py`、`future_e1_positive_control.yaml` |
| FR1.2 閾値の規則 B 主・A/C 感度 | 3, 5, 7, 17 | `e1_gate_calibration.py`、`decision_log.md` |
| FR1.3 較正・評価の分離、192 ペアとの独立 | 3, 4, 5, 7 | `future_prereg.py`、`e1_stimulus_split.py` |
| FR1.4 検出力 80%・Qwen | 5, 7 | `e1_gate_calibration.py` |
| FR1.5 判定の語（出力は非予約ラベル） | 5, 7 | `e1_gate_calibration.py`、`future_prereg.py` |
| FR1.6 設定・出力先 | 1, 6 | `future_e1_positive_control.yaml` |
| FR2.1 候補空間 4 種 | 8, 10 | `state_space.py`、`future_e2_state_space.yaml` |
| FR2.2 次元削減と離散化の区別 | 8, 9, 10 | `state_space.py`、`e2_state_space.py` |
| FR2.3 妥当性基準・許容幅 | 8, 9, 10, 17 | `state_space.py`、`decision_log.md` |
| FR2.4 設定・出力先・既存足場の確認 | 1, 9 | §1.1 の表、`e2_state_space.py` |
| FR3.1 範囲 | 11, 12 | `future_e3_scale.yaml`、`e3_preflight.py` |
| FR3.2 3B 先行・7B の開始条件 | 11, 12 | `e3_preflight.py`（U2） |
| FR3.3 設定の差分は model set のみ | 11, 12 | `e3_preflight.py` |
| FR3.4 規模以外の差の表 | 11, 12 | `e3_preflight.py` |
| FR3.5 別の結果として報告 | 11, 17 | `walkthrough.md` |
| FR4.1 GPU 時間・VRAM の概算 | 13 | `estimate_resources.py`、§6 |
| FR4.2 SLURM ジョブ定義案 | 13 | `scripts/future/slurm/` |
| FR4.3 実行コマンド案（dry-run と本番） | 13 | `scripts/future/README.md` |
| FR5.1 事前登録 | 3, 17 | `decision_log.md`、設定、コミット |
| FR5.2 結果の記録 | 17 | `docs/acceptance_experiment_plan/` |
| FR6.1 dry-run・pytest・ruff | 14, 15 | §8 |
| FR6.2 新規検証テスト | 4, 7, 10, 12 | `tests/test_future_*.py` |
| FR7.1 成果物・decision_log の追記例外 | 17 | `docs/acceptance_experiment_plan/` |
| FR7.2 著者の承認 | （この計画の承認と、各 run の承認） | — |
| NFR1 GPU の承認制 | 6, 9, 13 | 全 GPU スクリプトが承認参照と SLURM ジョブ ID を必須にする |
| NFR2 追記専用 | 6, 9, 14 | 出力先の存在検査、`u0_protection` のハッシュ保護 |
| NFR3 設定の外出し | 1, 6, 9 | `configs/future_*.yaml` |
| NFR4 仕様変更の記録 | 11, 17 | `decision_log.md` |
| NFR5 表現の規約 | 17 | 全ドキュメント |
| NFR6 再現性 | 6, 9 | `batch_aligned`、`validate_sequence_likelihood_protocol` |
| NFR7 優先順位 | 全体 | 本計画の順序 E1 → E2 → E3 |

## 6. GPU 時間・VRAM の見積もりと SLURM ジョブ定義案（**既存ログからの推定。GPU の実測ではない。投入しない**）

### 6.1 数値の三つの区分（混ぜない。FR4.1）

| 区分 | 何か | この計画での扱い |
|---|---|---|
| **A. 既存ログによる推定** | 過去の実行ログ・docs に残る実測値からの外挿。**GPU 時間・VRAM はすべてこの区分**（下の表） | 「推定」と明記。`estimate_resources.py` の出力でも `basis: estimated_from_logs` を全行に付ける |
| **B. CPU 検証で得られること** | `--dry-run`（重みを載せない）と `cpu_test`（偽 Engine）は**コードの正しさ・書き込み先・コマンドの組み立てを確認するだけで、GPU の実行時間も VRAM も測れない** | 所要時間・VRAM の根拠にしない。ここから時間を推定しない |
| **C. 将来の GPU 実測** | 承認後に GPU で行う dry-run 種別の run（G6 方式の 4 ペア等）で測る: 1 回あたりの採点時間、最大結合長、`torch.cuda.max_memory_allocated` のピーク、環境（GPU 名・ドライバ） | 実測の前は「未実測」。測った値は `run_info.json` に記録し、`estimate_resources.py` の `measured` 列にだけ入れる。**推定値を実測値で上書きせず、両方を並べて残す** |

- 推定の基準（区分 A）: G2 が H100 NVL で約 37 分（Qwen、records 6,358 件）。G5: 729 候補 1 回 約 2.6〜3.4 秒、VA-81 は約 1/9（約 0.3〜0.4 秒。G6 計画書の見積もり）。primary_small 全体の Behavioral 約 10.8 時間、V1 約 25〜37 時間（§1.4。対象の範囲は未特定）。G6 の実モデル CPU 検証（bf16、CPU）は、GPU の時間の根拠にならない。
- 規模の外挿: パラメータ数比（3B/1.5B ≈ 2×、7〜8B/1.5B ≈ 5×）に比例すると**仮定**（実測がない。区分 C の 3B 実測で確かめる）。
- H100 NVL を見積もりの基準とするが、**実行ノードは固定しない**。ただし、異なる GPU 環境の結果は原則プールせず、環境別に集計する（FR4.2）。

### 6.2 実験ごとの推定（区分 A。すべて推定）

| 実験 | 計算の内訳（推定） | GPU 時間（H100 基準・推定） | VRAM（推定。bf16 の重み ≈ 2 バイト/パラメータ + 活性化・バッチ） |
|---|---|---|---|
| E1 較正（両モデル） | 現実的な対照: ペア数 N × 約 7 回（向きの取得に 2 プロンプト＋α 格子 5 点。α=0 は clean と同じ）× 約 0.35 秒（VA-81）。強い対照: 同程度の 1 構成。N は未確定（U4）。N=96 で 1 モデル約 4〜8 分 | 約 0.3〜0.5 時間 | 約 6〜8 GB |
| E1 評価（両モデル） | 較正と同規模 | 約 0.3〜0.5 時間 | 約 6〜8 GB |
| E1 小計（dry-run を含む） | | **約 1〜1.5 時間（推定）** | |
| E2 較正（帰無対照、両モデル） | 対照 M=200 件 × 2 課題 ×（729: 約 3 秒 + 81: 約 0.35 秒）≈ 約 22 分 / モデル | 約 0.8 時間 | 約 6〜8 GB |
| E2 評価（両モデル） | 192 ペア × 2 文 × 2 課題。**va81 のみ**（729 は G1 の保存値が使える場合）: 約 4.5 分 / モデル。**729 も採点する場合**: 約 43 分 / モデル | va81 のみ: 約 0.2 時間 / 729 も: 約 1.5 時間 | 約 6〜8 GB |
| E2 小計 | | **約 1〜2.3 時間**（G1 の保存値が使えるかで変わる。Step 9 で確認） | |
| E3 3B Behavioral（4 モデル: Qwen・Llama の Base・Instruct） | 1B 約 36 分/モデル × 約 2 | 約 4.8 時間 | 約 10〜14 GB |
| E3 3B V1（4 モデル） | 1B の V1 を約 25〜37 時間 / 8 モデル相当と仮定すると 1 モデル約 3〜5 時間（**対象範囲が未特定なので確度が低い**）× 約 2 × 4 モデル | **約 25〜40 時間** | 約 10〜14 GB |
| E3 7B/8B Behavioral（4 モデル） | 1B 約 36 分/モデル × 約 5 | 約 12 時間 | 約 20〜28 GB（a6000 の 48 GB に収まる見込み。要実測） |
| E3 7B/8B V1（4 モデル） | 上記 V1 の 1 モデル 3〜5 時間 × 約 5 × 4 モデル | **約 60〜100 時間** | 約 24〜36 GB（V1 は活性化の保持で増える可能性。要実測） |

- **所見（推定）**: E1・E2 は合計で数時間規模（約 2〜4 時間）。E3 は V1 が支配的で、3B で数十時間、7B で百時間規模になりうる。V1 の所要時間の実測が未整理であることが最大の不確実性。このため、(1) 区分 C の 3B の実測で外挿を確かめてから V1 を判断する、(2) 7B は管理者確認を必須条件とする（U2）。
- **区分 C の実測の段取り（承認制）**: ① 各実験の dry-run 種別の run（`e1_dry_001`、`e2_dry_001`）で、1 回あたりの採点時間、最大結合長、VRAM のピークを記録 → ② E3 は 3B の 1 モデルの Behavioral の実測 → ③ 実測値を `measured` 列に記録し、推定との差を `walkthrough.md` に残す。`pad_to` は最大結合長の実測で確定する。

### 6.3 SLURM ジョブ定義案（ファイル案。`scripts/future/slurm/`）

fairshare のガイドライン（`docs/infrastructure/fairshare_gpu/fairshare_guidelines.md`）に従い、`--partition` を明示、CPU は 2 コア、GPU は 1 枚。

| ジョブ | partition | gres | cpus | mem | time（上限） | 備考 |
|---|---|---|---|---|---|---|
| E1 dry-run | h100 | gpu:1 | 2 | 32G | 00:30:00 | 4 ペア。恒等性・最大結合長・所要時間 |
| E1 較正 / 評価 | h100 | gpu:1 | 2 | 32G | 02:00:00 | 両モデルを別ジョブにする |
| E2 dry-run | h100 | gpu:1 | 2 | 32G | 00:30:00 | |
| E2 較正 / 評価 | h100 | gpu:1 | 2 | 32G | 02:00:00 | |
| E3 3B Behavioral | h100（または a6000。別環境として集計） | gpu:1 | 2 | 48G | 12:00:00 | family・variant ごとに分割 |
| E3 3B V1 | 同上 | gpu:1 | 2 | 48G | 48:00:00（要実測で再設定） | 分割して再開可能にする |
| E3 7B/8B | h100 または a6000（48 GB） | gpu:1 | 2 | 64G | **管理者確認のあと、dry-run の実測で決める** | 開始条件 3 件が揃うまで投入不可 |

- 本番の各ジョブは、`--approval-ref` と SLURM ジョブ ID の記録、作業木のハッシュ保護（`u0_protection`）を必須にする。
- コストの目安: h100 は 31 pt/秒（CPU 1 コア、GPU 1 枚）、a6000 は 16 pt/秒。E1・E2 の合計 約 3 時間で約 3.3 万 pt（h100）。E3 の 3B V1 を約 30 時間とすると約 33 万 pt。

## 7. 監査上の扱い（既存記録を改変せず、追記だけで記す）

- Requirements Analysis の**第二者レビューは未実施**である。レビュー担当エージェントの呼び出しが拒否されたため、著者が見送りを選び、人手確認のみで条件付き承認した。独立レビューの代替とは扱わない。
- そのために専門レビューの設定を一時的に `none` に変更し、承認の記録後に `advisory` に戻した。
- 見送り判断は、監査ログの決定として記録できていない（記録の試行が、メッセージの時刻の規則で拒否された）。
- **既存の承認記録、監査ログ、状態ファイルは改変しない。** 過去の承認が正式に記録されたものとして遡及処理することもしない。
- 追記先は、`inception/requirements-analysis/memory.md`（日付付きの追記。既存の行は変更しない）と、`docs/acceptance_experiment_plan/walkthrough.md` の「監査上の扱い」の節。

## 8. 検証の計画（詳細は `unit-test-instructions.md`）

- `--dry-run`: E1・E2 は `cpu_test`（偽 Engine）と、重みを載せない dry-run。E3 は `run.py --dry-run`。いずれも出力は `dry_run/` または `scratch/` に隔離。
- pytest: 新規 4 ファイルの単体コマンド、続いて既存スイート（`-m 'not slow'`）。
- `ruff check` と `ruff format --check`: 新規・変更したファイルに対して実行し、続いて全体でも実行して、既存の指摘との差を分ける。
- 新規検証テスト: 較正・評価の分離、`pair_id` の重複、予約語の混入、7B の開始条件、revision 未固定の停止、dry-run の合成値の隔離。加えて、(1) 新刺激の確定前は GPU run を拒否、独立性の違反で確証的ラベルを拒否（U4）、(2) 制限格子の再正規化の手計算との一致と `*_restricted` 名（U1）、(3) 対照素材の AIPsy 192 との重なりで停止、帰無分布の 5 パーセンタイルと判定規則（U3）、(4) E2 の r・CI・差の区間・頑健条件（U5）、(5) E1 の閉形式の統計が、G6 側の実装が存在するときに一致すること（§1.2b。G6 のファイルは読み取りのみ）、(6) `estimate_resources.py` が推定と実測を別の列に出し、`basis` を全行に付けること（§6.1）。
- 実行できない検証（GPU が要るもの）: 検出力の実測、恒等性の実測、所要時間・VRAM の実測、V1 の所要時間。これらは「実施時の確認項目」として `walkthrough.md` に残し、実行したことにしない。**dry-run・cpu_test は GPU 時間を測れないので、時間の根拠にしない**（§6.1 の区分 B）。

## 9. 未解決事項（実装の前、または各実行の前に、著者の判断が要るもの）

| # | 内容 | 影響 | 提案する扱い |
|---|---|---|---|
| U1 | 【**承認済み（条件付き）**】125・27 状態は 729 状態の部分格子への制限。条件: 再正規化の方法の明記、再測定との区別 | E2 | 反映済み（§4.2 の「125・27 状態の定義と再正規化」）。数式、元の 1〜9 の値での期待値、`*_restricted` の名前、「再測定ではない」の明記、をテストで検査 |
| U2 | 【**承認済み**】7B の開始条件は、3B の完了・著者承認・GPU 管理者承認の 3 条件 | E3 | 反映済み（§4.3）。管理者承認の根拠・手続きの具体は**未確定のまま**残し、管理者確認を実施前の必須条件にする |
| U3 | 【**修正を反映（H と D を分離）**】E2 の帰無分布: D=1−H の帰無分布の **95 パーセンタイル**を閾値 τ_D とし、評価側の（ペア単位ブートストラップの）**区間の下限 > τ_D** を条件とする。対照は長さを AIPsy の語数分布に合わせて作る（語順の無作為化。決定論的） | FR2.3 の (b) | 反映済み（§4.2）。**片側 5%・中央値・M=200 は暫定値**。固定前に `e2_precheck.py` で根拠と推定精度を確認する（下の U14） |
| U4 | 【**条件付き承認**】E1 の新規刺激集合は GPU run の前に確定し、独立性を満たさなければ確証的判定を禁止 | E1 | 反映済み（§4.1 の ①〜⑤。独立性の検証に近似重複・出所の記録を追加）。確定前は production・dry_run が停止。②③を満たさなければ `confirmatory: false` 固定、確証的ラベルの出力を拒否。**刺激の作成そのもの（出所・件数）は本計画の範囲外で、実行前に著者が用意する** |
| U5 | 【**修正を反映。実装前に固定する値を明記**】E2 が比較する主解析の相関 = `delta_coupling` の Pearson r（Reader と Self の Δ の相関）。分析単位 = matched pair（n=192）。CI = `compute_correlation_bootstrap_ci`（B=1000、95%、seed 42）、空間間の差は添字共有のペア対応ブートストラップ。頑健条件 = **差の 95% 区間の全体が [−δ, +δ] に収まる**（0 を含むだけでは判定しない）＋（r_729 の区間が 0 を含まないとき）符号一致 | FR2.3 の (a) | 反映済み（§1.1、§4.2）。**δ = 0.10 は暫定値**（U14）。729 での再現検査（公表値と一致）を必須にする |
| U6 | V1 の所要時間の実測値（§1.4）の対象範囲が特定できていない | E3 の GPU 時間 | 区分 C（将来の GPU 実測）で測る。推定と実測を分けて記録（§6.1） |
| U7 | `codekb/emo2/` が G6 を反映していない | 以後の設計の前提 | 本計画の範囲外。必要なら codekb の更新を別途依頼 |
| U8 | 【**条件付き承認を反映**】E1 の主効果量は Gate と同じ `estimate_interventional_slope`。β_matched は副次。較正・評価で α 格子・傾きの定義・符号・集計・集計単位を `slope_spec` 1 ブロックに統一。主閾値 = 較正のブートストラップ中央値の 50%（m>0 かつ較正の区間下限>0 のときだけ定義。絶対値は取らない。未定義は `not_evaluable`）。判定は区間下限 > θ | E1 | 反映済み（§4.1 の式）。**残る未確定: 「ブートストラップ中央値」を点推定の代わりに使う点と、規則 C の単位の違い（感度分析のみ）** |
| U9 | 【**承認済み**】較正対象は `min_sufficiency_slope` のみ。**Gate 全体の GO を確立したとは報告しない** | E1 | 反映済み（§1.2b、§4.1）。出力のラベルは `sufficiency_slope_*` で、Gate 全体を示す語を出さない |
| U10 | 【**決定: 共有コードは変更しない**】`u0_records.py` は変更せず、E1・E2 専用の run 管理 `future_runs.py` を実装する。証跡・run_id・追記専用の保証は `u0_runs` と同等（§4.4） | E1・E2 | 反映済み（§1.2b、§2.1、§4.4）。`u0_*` は import せず、依存する API とファイルのハッシュを記録。比較テストは読み取りのみ（ファイルがなければ skip して報告）。コード量は増える |
| U11 | 【**条件付き承認を反映**】G1 の 729 状態スコアの再利用を優先。pair_id・モデル revision・プロンプト・採点方式・候補順序・配列形状がすべて一致するときだけ再利用。**一致しなければ停止し、追加 GPU 実行の承認を求める** | E2 の GPU 時間（§6.2） | 反映済み（§4.2）。**まだ検査していない**（実装後に `check_g1_reusable` で検査）。保存されている課題（Reader・Self）の有無も検査項目 |
| U12 | E1 の現実的な対照の介入の定義: Gate と同じ注入機構で、向きだけをペアごとの自然な差の向き u_i にする（案）。Gate が使う学習済みの方向 d^a とは別の向きなので、較正した θ を Gate の既存の傾きに当てはめるのは**記述的な参考**にとどまる | E1 の意味 | 案を提示。**承認の場で確認**（d^a をそのまま使う案もあるが、その場合は「既知の効果」を持つ対照にならない） |
| U13 | E2 の帰無分布の素材（EmoBank 3-way）: ライセンス・再配布条件がリポジトリ内で確認できない。Behavioral の評価に使った行との関係が未決 | E2 | 外部で確認（確認前に利用を確定しない）。AIPsy との完全一致は 0 件（確認済み）。近似重複は実装後に検査 |
| U14 | δ=0.10、片側 5%、M=200 は暫定値 | FR2.3 | `e2_precheck.py` で、公表値の信頼区間の半幅との比較、同値性の検出可能性（シミュレーション）、τ_D の推定精度を確認し、根拠とともに事前固定（評価データを見る前）。δ が検出不能と分かれば、黙って広げず著者に再検討を求める |

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "poc",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra`, `classic` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:ddd208517f68585f816e80821872bd21e26dc15e7bf545c6a78ec96b6afc20da",
  "contract_sha256": "sha256:8780c9b6738d34215859c7d0d02b149a16944cf2942a43d2c2dee67268c80df0"
}
```
