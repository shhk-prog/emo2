# GPU 追加検証の計画書（**計画のみ。実行していない**、2026-11-15、Intent 261114-jp-paper-revision）

Written for: 論文の著者と、GPU 実行を承認する人。

**この文書は計画であり、モデルの推論・介入・GPU ジョブは一切実行していない。** 実行には、項目ごとの承認が必要（`CLAUDE.md`: GPU を使うスクリプトは勝手に実行しない）。コマンドは §7 に提示するだけで、実行しない。論文の状態は『暫定改訂版完成・最終検証未了』のまま。

## 1. 目的と原則

- 目的: `final_report_2026-11-15.md` §4.2 の『一次未検証（水準 C・D・E）』の数値を、**実行時の版のコードで**生出力から再計算し、原稿・査読回答の数値が再現するかを確かめる。
- 原則: ①既存の `results/` は**上書き・削除・手修正しない**（追記専用）。②再実行は**新しい `run_id`** と**別の出力先**。③実験仕様（刺激・モデル・プロンプト・推論パラメータ・指標・統計モデル）は変えない。変える場合は `docs/decision_log.md` に記録し、感度分析として扱う。④原稿・査読回答の数値は、**著者の承認なしに自動で書き換えない**。
- 『モデルが感情を感じる』ではなく、自己報告・出力変位として記述する（`AGENTS.md`）。

## 2. 再検証する数値と優先順位

| 優先 | 項目（数値） | 現状の水準 | 何を確かめるか | GPU |
|---|---|---|---|---|
| **P0** | V1 の個別スクリプトの候補長（『全候補の長さが等しい』）。S3 の前提 | 未確認 | `run_phase_a/b/c.py` の `format_prompt` と候補で、全プロンプトの候補長が一様か | **不要**（トークナイザのみ） |
| **P0** | 0.0055 の介入刺激 16 件の ID と、マップの 15 件との関係 | D（コード上の固定値） | 16 件の刺激 ID をログ・JSON に保存し、15 件と別の集合か確認 | 要（Qwen2.5-1.5B-Instruct） |
| **P1** | Gate の CI・S・AR・TVD、γ の点推定の再現 | C（標本ごとの値が未保存）/B | RQ1（58 テストペア）を標本ごとの shift を保存して再実行し、ブートストラップ CI を再計算 | 要（同上） |
| **P1** | H1〜H4（25 件の介入標本）の判定・係数 | C | 確認的再現（3 ファミリー）を、層別プロファイルと標本ごとの shift を保存して再実行 | 要（Qwen）＋再現 2 ファミリー |
| **P1** | 実行時の版での再計算（`likelihood.py` の版差） | D | 実行時 commit の版で P1 の数値が再現するか（コードは固定。HEAD との差を排除） | 上と同じ実行で兼ねる |
| **P2** | 代替スコア（12 方式）の標本ごとの値、Writer 統制後 0.09–0.47 | C | G1 の再採点（`scripts/rebuttal/g1_rescore_*.py`、`raw_recorder`）で刺激ごとの出力を保存 | 要（4 モデル・Behavioral） |
| **P2** | 平均エントロピー 6.590 nat（Qwen Base の 729 空間） | C | 候補分布（729）を保存して再計算。一様分布 6.592 nat との差 | 要（Qwen Base、サブセット可） |
| **P3** | E1・E2 の R²（−52.9→−4.7、−9.6→−2.8 など） | C（V1 の隠れ状態が未保存） | V1 の抽出を隠れ状態（または層別予測値）を保存して再実行 | 要（8 モデル。最大） |

優先の根拠: 査読回答（56jh W5、Vt8r W2 ほか）と原稿の主張に直接かかわる順。P0 は計算が軽い（またはゼロ）ので先に行う。P3 は最も重く、P0〜P2 の結果を見て要否を判断する。

## 3. 実行時 commit と必要なモデル

- **実行時の commit**（manifest 99 件から特定。`scoring_definition_verification.md`）: Behavioral `8326758`、V1 `cc8e76b`／`36521b3`／`6ce8318`／`8326758`、V2 `8326758` ほか、**V3 `6ce8318`**。全件 `sequence_likelihood_normalization = token_mean`。
- **採点関数の同一性**: `8326758`・`cc8e76b`・`36521b3`・`9b9ec2b`・`f9b5139`・HEAD で完全に同一。V3 の `6ce8318` との差は `canonicalize_prompt_candidate_boundary` のみで、V3 の chat プロンプトでは恒等。
- **作業ツリー**: 未コミットの変更がある（`likelihood.py` +30 行＝戻り値を変えない `raw_recorder`、`v3/primary/run_rq1_state_induction.py` +116/−17 ほか）。**実行時の版の再現には、作業ツリーではなく固定 commit を使う**（§5）。
- **モデル**（`configs/models.yaml` の `primary_small`、pinned revision、bfloat16）:

| 項目 | モデル | 使う項目 |
|---|---|---|
| Qwen | `Qwen/Qwen2.5-1.5B`（`8faed761…`）、`-Instruct`（`989aa798…`） | P0〜P3 すべて（主） |
| Llama / Gemma / OLMo | `meta-llama/Llama-3.2-1B(-Instruct)`、`google/gemma-3-1b-pt/-it`、`allenai/OLMo-2-0425-1B(-Instruct)`（各 pinned revision は yaml） | P1（H の再現 2 ファミリー）、P2（Behavioral 4 モデル）、P3（8 モデル） |

## 4. データ・コード・GPU・推定計算量

- **データ**: `v1/data/processed/aipsy_4split_all.csv`（192 ペア）、`stimuli_vad_3way_test1k.csv`（EmoBank 1000）ほか `v1/data/processed/`（読み取りのみ）。
- **コード**: 既存の `run.py` 経由、または各 `*/primary/*.py`、`scripts/rebuttal/g1_rescore_*.py`。新規コードは、標本 ID・標本ごとの shift を**追加で保存する**最小のログ（戻り値を変えない）に限り、別ファイル・別ブランチで用意する。
- **GPU**: H200 NVL（共有、SLURM / fairshare）。**この環境の `nvidia-smi` は GPU 0 でハンドル取得エラー、GPU 1 は正常**（2026-11-15 確認）。実行前に使う GPU を確認し、`--device cuda:<n>` を明示する。1.5B 級のモデルなのでメモリは 1 枚で足りる。
- **推定計算量**（既存の実行ログからの目安。**確定値ではなく、1 モデルの先行実行で実測してから見直す**）:

| 項目 | 目安 | 根拠 |
|---|---|---|
| P0（V1 候補長） | CPU・数分 | トークナイザのみ（Behavioral 側の同種検査は 106,560 プロンプトを実施済み） |
| P0/P1 RQ1（Gate、Qwen Instruct） | 約 9 分 | `production_v3_20260921_124547.log`: 12:46:17〜12:54:55 |
| P0/P1 RQ3（Discovery、16 件・15 件） | 約 8 分 | 同ログ: 15:21〜15:29 |
| P1 RQ2（4 マップ）／確認的再現 | RQ2 は約 2 時間 25 分（同ログ 12:55〜15:20）。**再現に必須でなければ省く** | 同ログ |
| P2 Behavioral（4 モデル、再採点） | 数時間（Behavioral 全 8 モデルの本番は 39,032 秒＝約 10.8 時間） | `production_behavioral_20260921_123333.log` |
| P2 6.590 nat（Qwen Base、サブセット） | 1 時間未満（要実測） | 729 候補×刺激数 |
| P3 V1 抽出（8 モデル） | 数時間〜十数時間（要実測。V1 の本番ログは途中失敗を含み、総時間が確定できない） | `production_v1_*.log` |

## 5. 現在の成果物を上書きしない方法

1. **別の出力先**: `results/rebuttal/verification_20261115/<項目>/<run_id>/`（新規）。`results/raw`・`results/derived`・`v3/results/*`・`results/rebuttal/r1〜r8` へは書かない。`run.py` の `--dry-run` は末尾に `dry_run/` が付いて隔離される。本番は未使用の `run_id` を明示（`g1_*` は `--run-id` 必須）。`--force` は既存の完了済み結果を再計算させるので**使わない**。
2. **固定 commit のコード**: `git worktree add --detach scratch/verify_worktrees/<commit> <commit>` で、実行時の commit（V3 は `6ce8318`）を別ディレクトリに展開して実行する（作業ツリー・`.git` の ref を変えない。worktree の作成は承認を得る）。ログ用の最小パッチは worktree 側にだけ当てる。
3. **実行前後の SHA-256**: `results/`、`v3/results/`、`v1/results/`、`behavioral/results/`、`configs/` の全ファイルのハッシュを実行前に保存し、実行後に比較する（`baseline_20261115/` と同じ方式）。差分が出たら即中止して報告。
4. **完了判定のスキップ**: `io.py` の manifest 一致判定が、既存結果を『完了』として流用しないよう、出力先を分ける（上の 1）ので衝突しない。
5. **記録**: 各実行の `run_id`・commit・モデル revision・コマンド・開始終了時刻・GPU を、`docs/jp_paper_revision/` の記録と、出力先の manifest に残す。実験仕様を変える場合は `docs/decision_log.md` に記録。

## 6. 既存結果と一致しなかった場合の対処

1. **許容範囲の事前定義**（著者の承認が必要。案）: bfloat16・バッチ構成・GPU 世代による非決定性があるため、ビット一致は求めない。原稿に書かれた有効桁（例: 0.328 は第 3 位、5.4×10⁻⁴ は 2 桁）の丸めの範囲に収まれば『再現』。10⁻⁴ 台の微小効果は、符号・桁・Qwen Base が 10⁻⁴ 以下であることの再現を基準にする。
2. **不一致の切り分け**（順に）: ①入力（刺激・分割・seed・`run_id`）の違い → ②コードの版（固定 commit か、作業ツリーの差か）→ ③モデル revision・tokenizer revision → ④ dtype・バッチ・デバイス → ⑤既存結果側の問題（保存配列の取り違えなど）。各段階で、どこまでが一致したかを記録する。
3. **既存の結果は書き換えない**。不一致は『再計算値』として別に残し、原稿・査読回答の数値は、著者が判断するまで**変更しない**。判断後に変更する場合は、赤字・修正前コメント・日時・Reviewer を付けて行い、`decision_log.md` に記録する。
4. **結論に影響し得る不一致**（符号の反転、Gate の GO/NO_GO、H1〜H4 の判定の変化、桁が変わる）は、直ちに著者へ報告し、査読回答への反映（G2 側との調整を含む）を止める。
5. 一致した場合も、水準を『E→A/B』に更新するだけで、論文の状態（『暫定改訂版完成・最終検証未了』）は、**全項目の検証が完了し、著者が判断するまで変えない**。

## 7. 承認を得るためのコマンド案（**実行しない。確認用の `--dry-run` のみ、承認後に実行**）

```bash
# 0) 固定 commit の展開（承認後）
git worktree add --detach scratch/verify_worktrees/6ce8318 6ce8318

# 1) 確認（重みを載せない）
python -m affective_empathy_eval.run --stage v3 --model-set primary_small --family qwen --dry-run

# 2) P0/P1: V3 RQ1・RQ3 を別出力先・新しい run_id で（GPU。承認後。出力先の指定方法は、
#    各スクリプトの引数を確認のうえ、本番の results/ に書かないことを dry-run で確かめてから確定する）
# 3) P2: g1 の再採点（--run-id 必須、--dry-run あり）
python scripts/rebuttal/g1_rescore_v3_gate.py --dry-run --run-id verify_dry_20261115
```

**未確定事項（承認時に決める）**: ①各 `primary/*.py` の出力先を `results/rebuttal/verification_20261115/` へ向ける具体的な引数（`io.py` の `resolve_output_dirs` の仕様確認が必要）。②使う GPU とキュー。③P3 を行うか。④許容範囲（§6-1）。
