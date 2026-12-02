# G2〜G5 一括実装計画(U0〜U4)

作成: 2026-11-16。対象 Intent: `261113-rebuttal-g2-g5`。承認の根拠: 2026-11-16 の指示 0486d7e8(一括実装の許可、GPU 実行は不許可)。
承認済みの科学的仕様は変更しない。承認されていない値は確定しない。原資料の確認結果は `approval_evidence.md` にある。

## 1. 目的と完了基準

G2〜G5 のコード、config、共通基盤、CPU テストを実装し、ユーザーが `srun` 内で手動実行できる状態にする。GPU は実行しない。

完了基準(指示 0486d7e8 の §5):
1. G2〜G5 の実装完了。
2. config による条件変更。
3. 新規・既存テストの合格。
4. `ruff check`、`ruff format --check`、カバレッジ(新規コードの行カバレッジ 80% 以上)の検証。
5. manifest と run_id の検証。
6. 各実験の実行前チェック(`--preflight`)。
7. GPU 実行コマンドの提示。
8. 未確定設定と、必要な GPU 承認の一覧。

完了していない項目は完了と報告しない。実行できなかった検証は、理由とともに報告する。

## 2. 前提と変更しないもの

- 既存の `ReanalysisRun`、`likelihood.py`(未コミットの `raw_recorder` を含む)、`run_rq1_state_induction.py`、`g1_common.py` は変更しない。呼び出しのみ。
- 新規コードは `scripts/rebuttal/` と `tests/`、設定は `configs/`。`pyproject.toml` と `uv.lock` は変更しない(`pytest-cov` は承認済みで導入済み)。
- 結果は `results/rebuttal/<analysis>/<run_id>/` の新規 run のみ。既存結果、`v1/results/cache`、`demo/cache` は読み取り専用。
- 未コミット変更、`docs/jp_paper_revision/`、`iclr2027/` は触れない。Git コミットはしない。
- 確認的な成立判定(established、GO)、θ は復活させない。

## 3. 実装上の依存と実行時の依存

実装上の依存は、U0 → U1〜U4 の共通部品と、C7 のスキーマ(G2 が定義し G3 が読む)だけである。G2 の結果値は、どの実装にも不要。

| 実行時の依存(config の upstream で管理) | 確定の時期 |
|---|---|
| G2 `s2_tolerance`(τ) | G2 の GPU dry-run の実測後、本番の前。ユーザーが固定 |
| G2 `gn2_criteria`(U1-O1) | 結果を見る前。ユーザーが固定 |
| G3 `split_seed`、`control_seed`、ridge の候補・交差検証・前処理・同点規則 | Discovery の dry-run の前。ユーザーが固定 |
| G3 `g2_verdict` の参照と追加承認の参照 | G3 Confirmation の本番の前 |
| G3・G5 の探索的 p の設計(U2-O4、U4-O2) | 実装後、p 値を出力する前。未確定の間は p 値を出力しない |
| G4 の欠測代入シナリオ、argmax の同点規則、pair の対応規則(U3-O1〜O3) | G4 の dry-run の前 |
| G5 の `fit_config`(PCA の k など)、random donor の本数と seed、恒等置換の許容誤差、`not_evaluable` の条件(U4-O3〜O5 ほか) | G5 の学習・評価の前 |

## 4. Config 設計

`configs/rebuttal_u0.yaml`(共通)と `configs/rebuttal_g{2,3,4,5}.yaml`。各実験 config は 4 つのセクションに分ける。

| セクション | 内容 | 規則 |
|---|---|---|
| `spec` | 承認済みの科学的仕様(層、位置、条件、指標の定義、判定の列挙値、閾値、B=1000、seed 42、B_perm 下限) | このセクションのハッシュを `spec_ref` として manifest に記録する |
| `experiment` | モデル(`configs/models.yaml` を参照)、データのパス、K、α 格子、出力先 | 変更は manifest に残る |
| `upstream` | 前段の結果や、ユーザーの決定に依存する値 | 未確定は `null`(または文字列 `pending`)。仮値を置かない |
| `runtime` | device、batch size、`--approval-ref`、run_id | コマンドラインまたは実行時に与える |

別に `required` セクションを置き、`dry_run` と `production` が必須とするキーを列挙する。

- `u0_config.py` が読込と検査を行う。`pending` が `required[run_kind]` に残っていれば、モデルを読む前に拒否する(終了コード 3)。
- `run_kind=cpu_test` は、`pending` があっても実行できる(合成データのみ)。
- 各入口スクリプトは `--preflight` を持つ。モデルを読まず、必須値の充足、承認参照、SLURM、GPU の有無を一覧で表示する。

## 5. U1 NFR4.12 の循環依存の解消案(要承認)

**循環:** NFR4.12 は「H2、H3、U1-O1 が解決するまで、3.5 の計画承認の対象外」とする。しかし H3(τ)は、GPU dry-run の実測後でないと決まらない。dry-run のコードは、3.5 の実装で作る。

**案:** NFR4.12 の対象を「実装」から「GPU 実行(dry-run と本番)」に移す。差分は次のとおり。

| | 現行 | 改訂案 |
|---|---|---|
| NFR4.12 | H2、H3、U1-O1 が解決するまで、実装(3.5)の計画承認の対象外 | コード計画の承認、実装、CPU 検証は、H2、H3、U1-O1 の解決を待たない。これらは config の `upstream` で `pending` として管理する。H3(τ)は GPU dry-run の実測後、U1-O1 は結果を見る前に固定し、`pending` が残る間は GPU 本番を拒否する |
| dry-run の必須条件 | 未定義 | 承認参照、SLURM、`spec_ref`。`s2_tolerance` は不要(dry-run が測定する) |
| production の必須条件 | 未定義 | dry-run の記録、`s2_tolerance` 確定、`gn2_criteria` 確定、承認参照、SLURM |
| 受入の検証 | — | `pending` が残るとき、dry-run と production の起動が拒否されることを、CPU テストで示す |

- H2(A 軸の期待方向)は、β の数式と `AIPSY_EXPECTED_DIRECTION` v1.0.0 を変更しない前提で実装する。解釈の最終確認は、G2 本番の前に残す。
- 影響範囲: U1 の NFR 文書の 1 項目と、承認の運用。科学的仕様は変わらない。

## 6. 矛盾の扱い(正本の選択)

| 食い違い | 正本とする文書 |
|---|---|
| CPU テストの項目数(U2、U4) | 各 Unit の `functional-spec.md` のテスト節。質問ファイルの回答は参考 |
| U0・U1 の質問ファイルに残る旧回答(θ、Holm 0.05 の分け合い、時間見積り) | `functional-spec.md`、`rules.md`、`entities.md` |
| U3 の列挙値 `bound_lower`/`bound_upper` と Spearman の規則 | 規則(Spearman には数学的上下限を使わず、代入シナリオ)。列挙値は比率の指標だけに使う |
| U4 の `positive_control_status` の値域 | 4 値(契約 C6 と U4 の仕様) |
| manifest の pair_id 一覧(FR5.2)とハッシュのみ(C2) | C2。一覧は `split.json` に置く |
| C9 の `sensitivity_limited` | `summary.json` の追加項目として U4 が出力する(契約 C6 の任意項目の追加)。**契約の追加なので要承認** |
| G2 の FR1.3 と C7 の値域 | C7(承認済みの第 2 段階)。FR1.3 の (a)(b) は記述的な基礎情報として `basis` に記録する |
| U3 の `srun --time` | U2 と同じ規則(見積りの 2 倍を初期提案) |

## 7. 新規ファイル

| 区分 | ファイル | 役割 |
|---|---|---|
| config | `configs/rebuttal_u0.yaml`、`rebuttal_g2.yaml`〜`rebuttal_g5.yaml` | §4 |
| 共通 | `scripts/rebuttal/u0_records.py` | manifest v2、start 記録、検証 |
| 共通 | `u0_runs.py` | run_id の検証、原子的な確保、書き込み規則、`manifest.start.json`/`manifest.json`、`run.log` |
| 共通 | `u0_protection.py` | 2 段階ダイジェスト、前後の比較 |
| 共通 | `u0_split.py` | pair_id 単位の分割、互いに素の検証、`split.json` |
| 共通 | `u0_gates.py` | GPU 実行前の検査(承認参照、SLURM、run_kind)、`g2_verdict.json` の検証(C7)、追加承認の照合 |
| 共通 | `u0_stats.py` | β、Δβ、中心化 β、ペア単位 bootstrap、探索的 p、Holm の表示、予約語の拒否 |
| 共通(追加) | `u0_config.py` | config の読込、`pending` の検査、`spec` ハッシュ |
| 共通(追加) | `u0_model.py` | 固定 revision のモデル読込、RQ1 と同じ pair 分割、活性の捕捉と置換の薄いラッパー、候補尤度の記録 |
| 実験 | `g2_positive_control.py` | G2(P1/S1/S2/P2/S3、dry-run は S2 と clean の再計算のみ) |
| 実験 | `g3_independent_gate.py` | G3(分割、層選択、方向推定、対照、Gate 評価、C7 の検証) |
| 実験 | `g4_free_generation.py` | G4(生成、strict_v1 抽出器、固定候補、指標、評価集合) |
| 実験 | `g5_e4_redesign.py` | G5(変換学習、R/O/P/OP、陽性対照、sham) |
| テスト | `tests/test_u0_{records,runs,protection,split,gates,stats,config,model}.py`、`tests/test_g{2,3,4,5}_*.py` | CPU とモック |
| 文書 | `docs/rebuttal_g2_g5_implementation/{task,implementation_plan,walkthrough}.md`、`gpu_run_commands.md`、`pending_and_approvals.md` | 作業記録、実行コマンド、未確定設定と承認の一覧 |

再利用(呼び出しのみ): `ActivationHookManager`(`register_capture_hook`、`register_patch_hook`)、`generate_control_directions`、`extract_conditional_directions`、`compute_sequence_likelihoods_for_candidates`、`compute_expected_va`、`build_va_candidates`、`build_vad_candidates`、`build_prompt`、`g1_common` の環境・コード記録、`models.yaml` のレジストリ。

## 8. 実装順序

1. `u0_config.py`、`rebuttal_u0.yaml`、`u0_records.py`、`u0_runs.py`、`u0_protection.py` とテスト。
2. `u0_split.py`、`u0_gates.py`(`pending` 拒否を含む)、`u0_stats.py` とテスト。
3. `u0_model.py` とテスト(RQ1 の分割との一致、モックモデルで置換が効くこと、`raw_recorder=None` の回帰)。
4. G2: `g2_positive_control.py`。純粋関数(効果量、統計、判定の導出、C6/C7 の出力)を先に作り、次に GPU 経路、`--preflight`、dry-run 範囲(S2 と clean)。
5. G3: `g3_independent_gate.py`。分割、層選択(ridge CV)、方向推定、対照、Gate 評価、C7 の検証(モックの `g2_verdict.json`)。
6. G4: `g4_free_generation.py`。strict_v1 抽出器、固定候補、指標、評価集合。
7. G5: `g5_e4_redesign.py`。V1 キャッシュ(`r_aff`/`r_neu`/`s_aff`/`s_neu` が全 28 層に存在することを確認済み)から CPU で変換を学習し、条件と陽性対照、sham を実装。
8. 全体の回帰(既存テスト 341 件ほか)、`ruff`、カバレッジ、manifest と run_id の検証、既存結果の不変性の確認。
9. 文書: `gpu_run_commands.md`、`pending_and_approvals.md`、`walkthrough.md`。

CPU テストの失敗は、その場で修正して再検証する。承認不要の範囲では、途中報告のために停止しない。

## 9. テスト方針

- すべて CPU とモック。テストデータは `tmp_path` 内の合成データ。モデルの重み、既存結果は使わない。
- 各規則(BR)に対応するテスト。確認的な値(established、not_established、GO、NO_GO)が出力されないことの検査。`pending` が残るとき、dry-run と production が拒否されることの検査。
- 数値: 全列挙との一致(並べ替え p)、既知入力での β と Δβ、statsmodels との Holm の一致。
- 回帰: `tests/test_rebuttal_g1.py`、`tests/test_rebuttal_g1b_prep.py`、`tests/test_likelihood.py`、`tests/test_v3_interventions_sanity.py` を変更せずに実行する。
- カバレッジ: `scripts/rebuttal/u0_*` と `g[2-5]_*` の行カバレッジ 80% 以上。カバレッジのデータは `scratch/g2g5_cov/` に置き、既存コードの測定と区別する。

## 10. GPU 実行の扱い

- GPU は実行しない。実行コマンドは `gpu_run_commands.md` に、`srun` の形で提示する(run_id ごとに、dry-run と本番を分ける)。
- 各 run は `--approval-ref` と SLURM のジョブ ID を必須とする(契約 C4)。
- 想定: G2 dry-run は S2 と clean の再計算のみ。G2 本番は約 30 分(`srun --time` 60 分案)。G3 は Discovery と Confirmation を別 run。G4・G5 は、dry-run の実測で見積りを更新する。

## 11. 正式な承認が必要なもの

1. この計画(U0〜U4 のコード計画として。U1〜U4 の個別 Plan Approval を、この承認でまとめて記録する)。
2. NFR4.12 の改訂(§5)。
3. 契約 C6 への `sensitivity_limited` の追加(§6)。
4. サブエージェントの使用範囲。
5. エンジンの通知: 「承認済みの U0 計画は、承認後に text が変わった(§9 の追記)。承認済みの版に戻すか」。§9 の追記(pytest-cov)は 2026-11-14 12:55Z と 12:59Z に承認済みなので、現在の版で進める想定。

GPU の dry-run と本番は、この承認に含まれない。run_id ごとの個別承認を別に取る。
