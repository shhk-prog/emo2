# V3 RQ3 再実行のコマンド集（H100 版。**Claude Code は GPU・SLURM の操作を一切実行しない。あなたが手動で実行する**）

Written for: H100 で GPU 検証を手動実行する著者。作成: 2026-11-15、Intent 261114-jp-paper-revision。

## 方針と前提

- 実行は **H100 パーティション**（`--partition=h100`）。Claude Code は H100 の状態（ノード・GPU の健全性・ドライバ・割り当て）を**確認できておらず、推測もしない**。下の手順 1・2 の出力で、あなたが確認する。
- **本実験は 1 回だけ**。2 回目の再実行は許可されていない（`20_run_rq3.sh` は、`RUNROOT/raw` に結果があると中止する）。
- 実行時 commit `6ce8318`、pinned revision `Qwen/Qwen2.5-1.5B-Instruct@989aa7980e4cf806f80c7fef2b1adb7bc71aa306`（bf16）、seed 42、入力データ SHA-256 `192b57bbb0dc27e55ac2263cbf6c1f902be59e692e278a98c2153d22a6e4f6ce` は、スクリプトが固定・検査する（不一致なら中止）。
- 出力は `RUNROOT` のみ。既存の `v3/results/` などには書き込まない。`--force` は使わない。物理 GPU の番号は決め打ちしない（`--gres=gpu:1` の割り当て分を診断が確認する）。
- **H100 による環境差は記録される**（元の実行の GPU・ノードは不明）: 診断の GPU 名・compute capability・ドライバ・UUID、`run_meta_*.txt`（torch・transformers・numpy・pandas の版、CPU、カーネル、`scontrol` のジョブ情報）。`30_compare.py` の A2 に、元の実行（不明）との差として出る。
- 注意: torch は `2.14.0+cu130`（CUDA 13.0 ビルド）。H100 ノードのドライバが CUDA 13.0 に対応していないと、診断の `torch.cuda.is_available()` が失敗する。その場合は FAIL として報告されるので、ログを共有してください（ドライバの更新・別ノードの選択は私は行わない）。
- fairshare の目安: h100 は係数 30、CPU 2 で約 32 pt/秒。診断は数分、本実験は約 10 分で、合計 2 万 pt 未満（目安）。

```
RUNROOT=/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115
```

## 0. 準備（CPU のみ。ログインノードで実行してよい。GPU・SLURM は使わない）

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
bash $SCR/00_prepare_cpu.sh        # 6ce8318 を RUNROOT/code に展開、出力先を隔離した設定、基準ハッシュ
bash $SCR/01_dryrun_cpu.sh         # 重みを読まない dry-run。書き込みが RUNROOT 内だけであることを確認
bash $SCR/02_derive_ids_cpu.sh     # 16 件の ID の導出し直し（導出済みの結果と一致するはず）
```

## 1. H100 の SLURM 設定と GPU 割り当ての確認（GPU の計算はしない）

まず、ログインノードから、設定を読むだけ:

```bash
sinfo -p h100 -o '%P %l %D %t %N %G'
scontrol show partition h100 | grep -E 'PartitionName|MaxTime|State|Nodes'
squeue -u $USER
```

次に、h100 で 1 枚確保して、割り当てと環境を確認（表示のみ。約 1 分）:

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
srun --partition=h100 --gres=gpu:1 --cpus-per-task=2 --mem=32G --time=00:10:00 --job-name=jp_rq3_env \
  bash $SCR/05_slurm_env_check.sh
```

出力（`RUNROOT/diag/env_check_*.txt`）で確認すること: `SLURM_JOB_GPUS` が 1 つ、`CUDA_VISIBLE_DEVICES` が 1 つ、`nvidia-smi -L` が H100 を 1 枚、**『なし』の行がない**（リポジトリ・venv・HF キャッシュ・データがノードから見える）、`git cat-file -t 6ce8318` が `commit`。

## 2. CUDA・PyTorch の動作診断（別コマンド）

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
srun --partition=h100 --gres=gpu:1 --cpus-per-task=2 --mem=32G --time=00:20:00 --job-name=jp_rq3_diag \
  bash $SCR/10_gpu_diag.sh
echo "diag exit code: $?"
```

結果: `RUNROOT/diag/DIAG_RESULT.json`、`RUNROOT/diag/diag_*.log`。**`PASS` なら手順 3 へ。`FAIL` なら手順 3 は実行せず、`diag_*.log` と `DIAG_RESULT.json` を共有してください。** `PASS_WITH_WARN` は、警告（温度・電力が取れない等）の内容を確認し、受け入れる場合のみ手順 3 に `ACCEPT_WARN=1` を付ける。

## 3. V3 RQ3 を 1 回実行（診断が PASS のときだけ。別コマンド）

```bash
cd /mnt/nas/home/hiromi/src/emo2
SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
srun --partition=h100 --gres=gpu:1 --cpus-per-task=2 --mem=32G --time=01:00:00 --job-name=jp_rq3_run \
  bash $SCR/20_run_rq3.sh
echo "run exit code: $?"
```

（警告を受け入れる場合のみ: `ACCEPT_WARN=1 srun … bash $SCR/20_run_rq3.sh`）

**同じ GPU で診断と本実験を続けたい場合**（別々の `srun` だと別の GPU になり、UUID 不一致で本実験が中止される）:

```bash
salloc --partition=h100 --gres=gpu:1 --cpus-per-task=2 --mem=32G --time=01:30:00 --job-name=jp_rq3
# salloc のシェルの中で、1 本ずつ:
cd /mnt/nas/home/hiromi/src/emo2; SCR=docs/jp_paper_revision/gpu_verification_runs/scripts
srun bash $SCR/05_slurm_env_check.sh
srun bash $SCR/10_gpu_diag.sh            # PASS を確認
srun bash $SCR/20_run_rq3.sh             # PASS のときだけ
exit
```

（h100 の対話セッションを既にお持ちの場合は、その中で `bash $SCR/10_gpu_diag.sh`、続けて `bash $SCR/20_run_rq3.sh` を直接実行してもよい。`SLURM_JOB_ID` が設定されていることを、スクリプトが確認する。）

`20_run_rq3.sh` の拒否条件: 診断結果なし／PASS 以外／12 時間より古い／ホスト違い／GPU の UUID 違い／SLURM の外／`RUNROOT/raw/manifest_rq3_qwen.json` が既にある／展開コードを import していない。実行: `PYTHONPATH=RUNROOT/code/src`、`HF_HUB_OFFLINE=1`、`git` の commit 表示を 6ce8318 に固定する shim、`--config RUNROOT/config/v3_experiments_jp.yaml`、`--device cuda`、`--force` なし。実行の前後で既存成果物の状態（`v3/results`・`configs`・`v1/data/processed` の SHA-256、`results` 等のサイズ・更新時刻）を比較し、変化があれば終了コード 3。

## 4. 結果とログの保存（実行は自動で `RUNROOT` に保存される。確認用）

```bash
cd /mnt/nas/home/hiromi/src/emo2
RUNROOT=/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115
ls -la $RUNROOT/raw $RUNROOT/derived $RUNROOT/logs $RUNROOT/diag
grep '\[VERIFY\]' $RUNROOT/logs/rq3_*.log | cut -c1-400      # 選ばれた 16 件の ID
git status --short v3 results configs | head                 # 既存成果物に変更がないこと
diff -q $RUNROOT/baseline/protected_before_run_*.txt $RUNROOT/baseline/protected_after_run_*.txt && echo "既存成果物は変化なし"
```

## 5. 結果と既存結果の比較（CPU のみ・読み取りのみ）

```bash
cd /mnt/nas/home/hiromi/src/emo2
python3 docs/jp_paper_revision/gpu_verification_runs/scripts/30_compare.py \
  --runroot /mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/gpu_verification_runs/rq3_6ce8318_20261115
# 結果: RUNROOT/compare/compare_report.md
```

A 実験条件（A2 に実行環境の差異）、B 入力・分割・刺激 ID（導出／既存ログ／再実行ログ）、C 数値差、D 集計方法（0.0055 = `max |c_joint_profile|`）、E 実行間変動（**2 回目は未許可のため評価しない**）に分けて出る。暫定基準の範囲内でも再現成功とは判定しない。

## 6. Claude Code に渡すもの

`RUNROOT/diag/*`（env_check・DIAG_RESULT.json・diag ログ）、`RUNROOT/logs/*`（rq3 ログ・run_meta）、`RUNROOT/compare/compare_report.md`、`RUNROOT/raw/*`（結果）。パスを伝えてもらえれば、解析して研究記録に反映します。

## 検証の状況（Claude Code 側）

- 実行・検証済み（CPU のみ）: 00・01・02（隔離した試験領域）、`30_compare.py`（合成データ）、`20_run_rq3.sh` の拒否ロジック、`gpu_diag.py` の判定ロジック（CUDA なしのスタブ）、`05_slurm_env_check.sh` と `10_gpu_diag.sh`・`20_run_rq3.sh` の構文。
- **未実行・未確認**: `srun`／`salloc`／`sbatch`、CUDA を使う診断本体、本実験、`05_slurm_env_check.sh` の実行。H100 ノードの状態は未確認。初回の実行で不具合が出る可能性があります。
