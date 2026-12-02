# G3 Confirmation production `g3_conf_prod_001` の実行前審査(2026-11-17)

**提示のみ。GPU は実行していない。production と Git コミットは未承認。** 方針は選択肢 B(estimand・数値規約・基準を変えない。pre_A × A の必要性は `unverified_structural_confound`)。

## 1. 承認対象の条件

| 項目 | 内容 |
|---|---|
| run_id | `g3_conf_prod_001`(未使用。`g3_independent_gate/` には `g3_disc_dry_001`、`g3_disc_prod_001`、`g3_conf_dry_001` のみ) |
| 承認参照案 | `g3-confirmation-g3_conf_prod_001-20261117` |
| 環境 | **iag-03 / NVIDIA H100 NVL / GPU 1 枚に限定**(`environment_pin`。不一致は出力先を作る前に拒否) |
| SLURM 時間上限 | `03:00:00` |
| 見込み所要時間 | 約 1.8 時間(dry-run の実測 約 0.36 秒/回。96 ペア × 約 187 回 ≈ 17,950 回の尤度計算 + 約 400 回の capture + 恒等性の検査 約 30 秒) |
| 対象 | Confirmation の 96 ペア × 4 セル(prompt_end×V、prompt_end×A、pre_V×V、pre_A×A) |
| 数値規約 | `batch_aligned`、`pad_to=320`(全 96 ペア × {self, topic} の最大結合長 311 で足りる)。Discovery は `legacy_single`(混在を記録) |

## 2. `--preflight` と事前検査

- **`--preflight`**: ログインノードでは `ready: false`(`slurm_job_missing` のみ)、`pending: []`。新しい割当の srun の中で、`ready: true`、`problems: []`、`pending: []` を確認する(下のコマンドが確認する)。
- **事前検査(`precheck_confirmation`)を、実ファイルで読み取り専用に実行し、合格した**(出力先は作られていない):

| 検査 | 結果 |
|---|---|
| Discovery(`g3_disc_prod_001`): 完了、`selected_config.json` と `selected_arrays.npz` のハッシュ、split の一致 | 合格 |
| Discovery の内容 | split seed 20261117、control seed 1117、8-fold、6 セル。Confirmation 96 ペアは Discovery と交差 0 |
| G2 の `g2_verdict.json`(契約 C7) | 合格。判定は `inconclusive`、SHA-256 `d71c99fa…` |
| `g2_additional_approval` の照合(g3_run_id、参照元 G2 run、`g2_verdict_sha256`、`g2_verdict`) | 合格(`g3_conf_prod_001` 専用。別の run_id では拒否される) |

**production の manifest に記録される参照(`upstream_runs`。事前検査の出力で確認)**:

| relation | run_id | manifest の SHA-256 |
|---|---|---|
| `discovery_run` | `g3_disc_prod_001` | `a35f00cbb02f3777…`(現在のファイルと一致) |
| `g2_verdict_source` | `g2_qwen_prod_001` | `71798bf3a860b8ff…`(`g2_verdict.json` の `source_manifest_sha256` と一致) |

併せて `g2_verdict_sha256` と `g2_additional_approval` が manifest に記録される(CPU テストで、production の manifest にこれらが入ることを確認済み)。dry-run の manifest で `upstream_runs` が空だったのは、dry-run の経路が記録しないためで、production では記録される(既知の記録上の欠落として dry-run に残す)。

## 3. 保護と不変の確認

- 実行の前後で、既存の結果・キャッシュ・Discovery・G2 の保存物の変化を検査し、manifest に記録する(dry-run と同じ機構。変更があれば run は失敗とされる)。
- Discovery の選択結果・分割・seed・層・alpha・方向・対照は変更しない(Confirmation は読み取りのみ。CPU テストで、実行前後のハッシュ不変を確認済み)。
- 追跡ファイルの変更は、開始時と同じ 11 件。

## 4. 実行コマンド(新しい SLURM 割当で)

```bash
srun -p <PARTITION> --gres=gpu:1 --time=03:00:00 --pty bash -lc 'bash'
# srun の中で:
cd /mnt/nas/home/hiromi/src/emo2 && source .venv/bin/activate
RUN_ID=g3_conf_prod_001
APPROVAL_REF="g3-confirmation-${RUN_ID}-20261117"
test -n "${SLURM_JOB_ID:-}" || { echo "ERROR: SLURM 割当なし"; exit 1; }
test "$(hostname -s)" = "iag-03" || { echo "ERROR: ホスト不一致"; exit 1; }
test ! -e "results/rebuttal/g3_independent_gate/$RUN_ID" || { echo "ERROR: 出力先が既に存在"; exit 1; }

# (1) 事前確認。ready: true、problems: []、pending: [] を確認します
python scripts/rebuttal/g3_independent_gate.py --phase confirmation --run-kind production \
  --run-id "$RUN_ID" --approval-ref "$APPROVAL_REF" --device cuda:0 --batch-size 81 --preflight
# (2) 上記を満たすときだけ実行します
python scripts/rebuttal/g3_independent_gate.py --phase confirmation --run-kind production \
  --run-id "$RUN_ID" --approval-ref "$APPROVAL_REF" --device cuda:0 --batch-size 81
```

`--run-id` は production では必須(追加承認を run_id と照合するため)。

## 5. 異常時の停止条件(いずれも、評価に入る前、または失敗として記録して停止する。自動再実行しない)

| 条件 | 動作 |
|---|---|
| `--preflight` が `ready: true` でない、SLURM の外、承認参照なし | 出力先を作る前に拒否(終了コード 3) |
| ホスト・GPU が iag-03 / NVIDIA H100 NVL でない(`environment_pin_mismatch`) | 出力先を作る前に拒否 |
| run_id が既に存在 | 確保を拒否(既存を変更しない) |
| Discovery のハッシュ・split の不一致、G2 の C7 の検証失敗、`g2_additional_approval` の不一致 | 出力先を作る前に拒否 |
| エンジンの数値規約が `spec.numerics` と不一致、`pad_to` 超過(`PadToTooSmallError`) | 評価の前に停止(切り詰めない) |
| **恒等性の検査(先頭 2 ペア × 3 位置)が 0 でない**(`IdentityCheckError`。prompt_end・pre_V は全候補、pre_A はテンプレート行で判定) | 評価に進まず停止。run は `failed`、成果物(`summary.json`、`results_table.csv`)は作られない |
| 例外・保護検査の失敗 | run は `failed` として記録される。結果として使わない |

異常終了した場合、その `g3_conf_prod_001` は使用済みになる。**自動で再実行しない。** 出力先の `run.log`、`manifest.start.json`(あれば `identity_check.json`)を共有すること。再実行には、別の run_id と別の承認が要る。

## 6. 出力(`results/rebuttal/g3_independent_gate/g3_conf_prod_001/`)

`manifest.json`、`manifest.start.json`、`run.log`、`numerics.json`(混在と `spec_ref` のハッシュ)、`identity_check.json`、`engine_info.json`、`records.csv`(全尤度計算)、`results_table.csv`、`summary.json`(旧 Gate の記述的な判定、特異性の対照、Holm の表示、`pre_A_self_patch_control`、`necessity_scientific_status`、解釈上の制約)。

## 7. 解釈の制約(結果の報告に必ず付ける)

- 科学的判定は `inconclusive`(`method_unvalidated`)。旧 Gate の GO / NO_GO は「記述的な旧 Gate 判定」で、G3 の結論にも実行許可にも使わない。
- **pre_A × A の必要性は、未検証(`unverified_structural_confound`)。Gate の成立・因果的必要性を主張しない。減衰量は記述値としてのみ。未検証を合格や効果不存在に変換しない。**
- テンプレート行での恒等性の合格を、全候補での恒等性の合格と解釈しない。
- 十分性・特異性は現行仕様で評価するが、探索的。G2 は `inconclusive`、G2 と G3 の NO_GO を効果不存在の証拠にしない。
- 192 ペアは全て過去の分析に使用済み(独立性は「新しい部位選択の手続き」に限る)。pre_V・pre_A は RQ2 が全ペアで選んだ位置。
- Discovery(legacy_single)と Confirmation(batch_aligned)の数値規約は異なる。p 値の設計、RQ2 の 15 件、recalibration の基準は null のため、該当する結果は「未評価」と記録する。事後的な基準の追加はしない。
- 旧実装・別 GPU・別の `pad_to` の結果は、直接プールしない。
