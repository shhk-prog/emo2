# 同一 GPU 環境での V3 RQ3 再実行のコマンド集（iag-03、H100 NVL、ジョブ 125992）

Written for: GPU 処理を手動で実行する著者。作成: 2026-11-16、Intent 261114-jp-paper-revision、人の指示 5ec86633。**Claude Code は GPU 診断・SLURM ジョブ投入・GPU 実験を実行しない。あなたが手動で実行する。**

## 目的と前提

- 目的: **異なる GPU 間の差ではなく、同一 GPU 環境での実行間変動**を確認する。C（正式な追加検証）を事後に採用した事実は変更せず、新しい結果も含めて再現性を評価する。
- 対象の環境（C の環境）: ノード `iag-03`、GPU `NVIDIA H100 NVL`、UUID `GPU-5a40f41e-0873-bec4-40ed-63fc92dc70e7`、PCI `00000000:3C:00.0`、ドライバ `580.159.04`、元のジョブ 125992、commit `6ce8318`、seed 42、モデル revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`。
- **読み取りで確認できたこと（2026-11-16 16:31 ごろ）**: ジョブ 125992 は **RUNNING**（開始 15:14:47、実行 1 時間 17 分、`gres/gpu:1`、`NodeList=iag-03`、`GRES=gpu:1(IDX:1)`、`Command=bash`）。C を実行した割り当てが生きているので、**その中で実行すれば同じ GPU になる**。同じノードに別のジョブ 125991（`emos1-experiment`、別の GPU）がある。
- **安全装置**: 診断と本実験のスクリプトは、環境変数 `REQUIRE_GPU_UUID`・`REQUIRE_NODE`・`REQUIRE_DRIVER` が設定されていると、**GPU の UUID・ノード・ドライバが一致しない場合に FAIL／中止**する。同じ GPU を確保できない場合は、**別環境での実験を『同一環境再実行』として扱わず、中止して状況を報告**する。
- 新しい RUNROOT: `.../gpu_verification_runs/rq3_6ce8318_iag03_samegpu_run3`（未使用）。A・B・C の成果物（`v3/results/`、`rq3_6ce8318_20261115/`、`rq3_6ce8318_iag03_run2/`）には**書き込まない**。`--force` は使わない。**この再実行は 1 回だけ**（それ以上は未承認）。
- 診断が FAIL なら、本実験は実行しない（スクリプトも拒否する）。

## 手順 0: 準備（CPU のみ。ログインノードで可。GPU・SLURM は使わない）

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
export RUNROOT=/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_iag03_samegpu_run3
C=/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_iag03_run2
test ! -e "$RUNROOT" && echo "RUNROOT は未使用: OK" || { echo "RUNROOT が既に存在します。中止"; false; }
bash $SCR/00_prepare_cpu.sh        # 6ce8318 を RUNROOT/code に展開、出力先を隔離した設定、基準ハッシュ
bash $SCR/01_dryrun_cpu.sh         # 重みを読まない dry-run。書き込みが RUNROOT の中だけであることを確認
bash $SCR/02_derive_ids_cpu.sh     # 16 件の ID の導出し直し
# C と同じコード・設定であることの確認（__pycache__ は除く）
diff -rq -x __pycache__ "$RUNROOT/code" "$C/code" && echo "コード: C と同一"
diff "$RUNROOT/config/code_diff_vs_6ce8318.diff" "$C/config/code_diff_vs_6ce8318.diff" && echo "6ce8318 との差分（ログ 1 行）: C と同一"
# 参考（変更されていないことの目安。C 時点の完全な pip freeze は未保存のため、主要ライブラリの版は本実験の run_meta で比較する）
stat -c '%y  %n' uv.lock pyproject.toml .venv/pyvenv.cfg
```
（`config/config_diff` の出力先パスは RUNROOT ごとに違うため、差が出るのは正常。）

## 手順 1: 割り当ての確認（読み取りのみ）

```bash
scontrol show job -d 125992 | grep -E 'JobId|JobState|RunTime|NodeList|GRES'
#  期待: JobState=RUNNING、NodeList=iag-03、GRES=gpu:1(IDX:1)。RUNNING でなければ、手順 2 以降を実行せず、状況を報告してください。
```

## 手順 2: ジョブ 125992 の中に入る

**方法 A（推奨）**: C を実行した、ジョブ 125992 の対話シェルに戻って、そこで手順 3 以降を実行する。次で同じ GPU であることを確認する:
```bash
echo "SLURM_JOB_ID=$SLURM_JOB_ID  host=$(hostname)"          # 125992 / iag-03
nvidia-smi -L                                                 # GPU 0: NVIDIA H100 NVL (UUID: GPU-5a40f41e-0873-bec4-40ed-63fc92dc70e7)
```
**方法 B**: 別の端末から、既存の割り当ての中に入る（新しいジョブは投入しない）:
```bash
srun --jobid=125992 --overlap --pty bash
#  入ったら上の 3 行と同じ確認をする。UUID が違えば、手順 3 以降は実行しない。
```
**ジョブ 125992 が終了している場合**: 新しい割り当てを自動で作らない。状況（`scontrol show job 125992` の結果）を共有してください。新しい割り当てで同じ GPU（UUID 一致）が得られた場合のみ、同一環境として扱う。得られない場合は、別環境として報告する（『同一環境再実行』にしない）。

## 手順 3: 確認・診断（GPU の計算は診断のみ。別コマンド）

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
export RUNROOT=/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_iag03_samegpu_run3
export REQUIRE_GPU_UUID=GPU-5a40f41e-0873-bec4-40ed-63fc92dc70e7
export REQUIRE_NODE=iag-03
export REQUIRE_DRIVER=580.159.04
bash $SCR/05_slurm_env_check.sh                   # 割り当て・環境の確認（表示のみ）
bash $SCR/10_gpu_diag.sh; echo "diag exit code: $?"
```
- **PASS なら手順 4 へ。FAIL なら手順 4 は実行せず、`$RUNROOT/diag/` のログを共有。** UUID・ノード・ドライバの不一致も FAIL（『【同一環境】…が要求と一致』の行）。
- 診断は、割り当て・可視デバイス・UUID・PCI の一致、`nvidia-smi` の状態、CUDA 初期化、行列積、メモリ試験、ECC を確認する（C と同じ）。『HW スローダウン』の誤警告は修正済みなので、PASS になる見込み。`PASS_WITH_WARN` の場合は、警告の内容を確認してから判断（受け入れる場合のみ手順 4 に `ACCEPT_WARN=1`）。

## 手順 4: V3 RQ3 を 1 回実行（診断が PASS のときだけ。別コマンド）

```bash
# 手順 3 と同じシェルで（REQUIRE_* と RUNROOT が設定されていること）
bash $SCR/20_run_rq3.sh; echo "run exit code: $?"
```
- 拒否条件: 診断結果なし／PASS 以外／12 時間より古い／ホスト違い／GPU の UUID が診断と違う／**`REQUIRE_GPU_UUID`・`REQUIRE_NODE` と違う**／SLURM の外／結果が既にある／展開コードを import していない。
- 実行内容: commit 6ce8318（展開コード＋ログ 1 行）、`HF_HUB_OFFLINE=1`、pinned revision `989aa798…`、seed 42、`--config $RUNROOT/config/v3_experiments_jp.yaml`、`--device cuda`、`--force` なし。出力は `$RUNROOT/{raw,derived,logs}` のみ。実行の前後で既存成果物のハッシュ等を比較し、変化があれば終了コード 3。
- 所要は約 10 分（C: 15:30:59〜15:40:34）。

## 手順 5: 比較（CPU のみ・読み取りのみ）

```bash
python3 $SCR/31_compare_same_env.py --runroot "$RUNROOT"
# 結果: $RUNROOT/compare/compare_same_env_report.md
grep '\[VERIFY\]' $RUNROOT/logs/rq3_*.log | cut -c1-300 | head -2     # 16 件の刺激 ID
git status --short v3 results configs | head                          # 既存成果物に変更がないこと
```
比較の内容: ①環境の同一性（ノード・GPU UUID・PCI・ドライバ・ライブラリ・CPU・カーネル）②実験条件（manifest 14 項目、16 件の刺激、コードのハッシュ）③最大効果・最大層・**28 層の c_joint**（ビット一致の層数、最大絶対差、相関）・刺激変位（d_stim プロファイルと自然な総変位）・Confirmation の媒介減衰 M・減衰比・信頼区間（A・B・C との並置）④実行間変動の記述。同一環境の条件が満たされない場合は、実行間変動の評価に使わない。

## 手順 6: Claude Code に渡すもの

`$RUNROOT/diag/*`、`$RUNROOT/logs/*`、`$RUNROOT/compare/compare_same_env_report.md`、`$RUNROOT/raw/*`。パスを伝えてもらえれば、解析して研究記録・原稿に反映します（C の事後採用は変更しません）。

## 検証の状況（Claude Code 側）
- 実行・検証済み（CPU のみ）: 比較スクリプト `31_compare_same_env.py`（C をコピーした合成の『同一』と『わずかに異なる』実行で、環境の同一性・ビット一致・実行間変動の記述を確認）、診断・実行スクリプトの構文、診断の `REQUIRE_*` 判定ロジック（CUDA なしのスタブ）。
- **未実行・未確認**: `srun`・`salloc`・GPU 診断・本実験、手順 0 の実行（この RUNROOT は未作成）、ジョブ 125992 内での `REQUIRE_*` の動作（GPU がないと検証できない）。初回の実行で不具合が出る可能性がある。出た場合はログを共有してください。
