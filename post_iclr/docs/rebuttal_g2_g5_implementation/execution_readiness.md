# 実行準備の状況(2026-11-16 時点)

GPU は実行していない。`--preflight`(モデルを読まず、出力先も作らない)の結果と、コードの検証に基づく。

## 分類

| 実験 | dry-run | production | 分類 |
|---|---|---|---|
| G2 | `--device` を与え、個別承認(`--approval-ref`)と srun があれば起動できる。τ は不要 | τ(`upstream.s2_tolerance`)と G-N2 の基準(`upstream.gn2_criteria`)が未設定 | dry-run: **承認待ち**(設定は揃っている)。production: **設定待ち** |
| G3 discovery | `split_seed`、`selection_protocol`、`control_seed` が未設定 | 同じ | **設定待ち** |
| G3 confirmation | `discovery_run` が未設定(Discovery の完了後に決まる) | `g2_verdict_path`、`g2_additional_approval` も必要(G2 の production の後) | **設定待ち**(G2 production と G3 discovery に依存) |
| G4 | `imputation_scenarios`、`argmax_tie_rule`、`pairing_rule`、`extraction_spec_sha256_approved` が未設定 | 同じ | **設定待ち** |
| G5 | `fit_config`、`random_donor_spec` が未設定 | さらに `identity_tolerance` | **設定待ち** |

「実装上の問題あり」に該当する実験はない(CPU・合成エンジンでの通し実行、全体 `pytest` 628 件が合格)。ただし実機のモデルの経路は未実行で、最初の dry-run が初の実機確認になる。

## G2 dry-run を起動できる条件(確認済み)

1. `--device cuda:0`(または使うデバイス)を与える。`preflight` は `pending: []` になる。
2. `--approval-ref <あなたが記録する承認の参照>` を与える。なければ出力先を作る前に拒否(終了コード 3)。
3. srun の中で実行する(`SLURM_JOB_ID` がなければ拒否)。
4. `likelihood.py` に `raw_recorder` と `generation_patch` がある(下記 5.)。なければ起動前に拒否。

```bash
srun ... python scripts/rebuttal/g2_positive_control.py --run-kind dry_run \
  --device cuda:0 --approval-ref <参照> --run-id <新しい run_id>
```

dry-run は S2(恒等置換)と clean の再計算だけを行い、τ の実測値を出す。科学的判定は出さない。

## 実行阻害要因

- 未設定値(上の表)。決める人はあなた。値の一覧と選択肢は `pending_and_approvals.md`。
- 個別の GPU 承認(run_id ごと、dry-run と production は別)。
- `scripts/rebuttal/r8_appendix_supplement_tables.py`(JP 側)の E501 13 件で、承認済みの検証コマンドの `ruff check`(全体)は不合格。今回のコードは対象ファイルで合格。

## 5. コードの状態の記録(raw_recorder への依存)

実機の経路は `src/affective_empathy_eval/likelihood.py` の `compute_sequence_likelihoods_for_candidates` の `raw_recorder` と `generation_patch` に依存する。`raw_recorder` を含む変更は**未コミット**(`git status` で `M`)。

- 各 run の `manifest.json` の `code_state` に、実機の経路が使う既存ライブラリ 7 ファイルの SHA-256(`likelihood.py`、`hooks.py`、`adapters.py`、`registry.py`、`interventions.py`、`prompts.py`、`data.py`)と `runtime_dependency_paths` を記録する。
- `runtime_capabilities` に、上の 2 引数の有無を記録する。なければ `check_gpu_preconditions` が `runtime_capability_missing` で、出力先を作る前に拒否する(`--preflight` にも出る)。
- `uncommitted_code_dependencies` に、未コミット(`tracked_modified` または `untracked`)の依存ファイルを列挙する。`git_diff_sha256` と `git_dirty_paths` も記録する。
- 再現には、コミットまたは差分の保存が必要。`raw_recorder` をコミットするかは、あなたの判断(私はコミットしない)。

## 実行の順序

1. 未設定値を決める(G2 は不要)→ 2. G2 dry-run(承認 → srun)→ 3. τ と G-N2 の基準を config に固定 → 4. G2 production(承認)→ 5. G3 discovery → G3 confirmation(G2 の `g2_verdict.json` と追加承認が必要)→ 6. G4 → G5(いずれも設定値と個別承認が必要)。

コマンド例は `gpu_run_commands.md`。
