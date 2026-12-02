# 元の実験 A（2026-09-21、V3 RQ3）の実行 GPU の調査と、管理者への問い合わせ文案（2026-11-16、Intent 261114-jp-paper-revision）

Written for: 論文の著者と、A の GPU の確認を管理者へ依頼する人。人の指示 5ec86633 による。**調査は読み取り専用。GPU・SLURM のジョブ投入は行っていない。GPU 型番は推測で確定していない。**

対象の範囲: **2026-09-21 の V3 パイプライン `results/logs/production_v3_20260921_124547.log`**（RQ3 の窓: 15:20:53〜15:29:19 JST ＝ 06:20:53〜06:29:19 UTC）。他の実験（V1・V2・Behavioral・G1・デモ・11 月の実行）のログとは区別する。同じ日の別の V3 ログ `production_v3_20260921_123336.log` は、RQ1 の NO_GO で 12:42 に停止した別の試行（`--force-after-no-go` なし）で、RQ3 を含まない。

## 1. 再現用の検索コマンド（読み取り専用）

```bash
cd /mnt/nas/home/hiromi/src/emo2
bash docs/jp_paper_revision/gpu_verification_runs/scripts/90_search_original_gpu_evidence.sh
```
内容: ①ログのヘッダ ②各段の開始時刻 ③manifest の時刻・commit ④OOM 警告 ⑤RQ3 の窓の OOM の有無（全 Sept ログ）⑥SLURM・GPU の識別子の有無 ⑦当時のラッパーの記録項目 ⑧`sacct`（DB に接続できなければ終了。同じ確認を繰り返さない）⑨現在のノード構成（参考）⑩mtime の信頼性。

## 2. 調査結果（区分別）

### ログで直接確認できたこと
| 項目 | 結果 |
|---|---|
| RQ3 の窓（15:20:53〜15:29:19、ログの 109〜133 行）に、GPU 型番・総メモリ・UUID・PCI バス ID・ノード名・SLURM のジョブ ID の記録があるか | **なし** |
| RQ3 の窓の CUDA OOM 警告 | **0 件**（全 Sept ログの OOM 警告 16 件のうち、窓内は 0。既存の調査結果を確認） |
| パイプラインログのヘッダ | `Device: cuda:0`、Python 3.12.3、Git SHA `6ce8318b…`、uv.lock `5c6343d8…`（6ce8318 の `uv.lock` と一致）、Extra Args `--force --force-after-no-go`。**GPU 型番・ホスト名の記載なし** |
| `SLURM_JOB_ID`・`SLURM_STEP_GPUS`・`CUDA_VISIBLE_DEVICES`・`NVIDIA`・`H100`・`H200`・`UUID` | パイプラインログに **0 行**。当時のラッパー `scripts/run_production_v3.sh` は、ホスト名・SLURM 変数・`nvidia-smi` を記録しない |
| manifest（RQ1〜RQ3・確認的 3 件） | commit `6ce8318`、時刻（UTC）: RQ1 03:54:55、RQ2 06:20:52、RQ3 06:29:18、Llama 06:36:36、Gemma 06:46:35、OLMo 06:54:22。**GPU・ホストの項目なし** |
| 各段の時刻（JST、ログ） | RQ1 12:45:54〜12:54:56、RQ2 12:54:56〜15:20:53、**RQ3 15:20:53〜15:29:19**、確認的解析 15:29:19〜15:54:22（manifest の UTC と整合） |
| ファイルの更新時刻（mtime） | **信頼できない**（ログ内の時刻と最大 約 14 分ずれ、`123336` は開始前の時刻）。GPU・時刻の根拠に使わない |

### 間接証拠
| 項目 | 内容 | 限界 |
|---|---|---|
| OOM 警告の GPU 総メモリ | 全 Sept ログの OOM 警告 **16 件**（8 本）は、すべて `device 0`、**`total: 99,949,674,496` バイト**。他の値はない | RQ3 自身の警告ではない（下の §3） |
| この値の意味 | iag-02『NVIDIA H100』と iag-03『NVIDIA H100 NVL』の PyTorch 報告の総メモリ（nvidia-smi 95,830 MiB）と**同じ**。h200-01 の nvidia-smi（143,771 MiB、約 150×10⁹ バイト相当）とは**異なる** | 同じ総メモリの GPU は他にもありうる。**型番を確定する証拠ではない**。H200 の PyTorch 報告値は今回測っていない |
| RQ3 の前後の子プロセス | 同じパイプライン（同じラッパー・同じ `--device cuda:0`・逐次実行）で、RQ1（12:46:38）、RQ2（12:55:45）、確認的解析（15:30:14〜15:37:19）が OOM 警告を出した。RQ2 の終了 15:20:52 → RQ3 の開始 15:20:53、RQ3 の終了 15:29:19 → 確認的解析の開始 15:29:19、**最初の警告は RQ3 の終了の 55 秒後**。同じパイプラインの前後の段なので、RQ3 も同じ GPU で動いた**可能性が高い** | 『ラッパーの内で CUDA_VISIBLE_DEVICES が変わらない』という仮定に基づく。ジョブ ID の記録がない |
| GPU の共有 | RQ1・RQ2 の警告時の空きメモリは 0.55〜0.70 GB（総 93 GiB）。モデルは約 3 GB で 6.8 GB を確保できず、**他のプロセスが GPU をほぼ使い切っていた**。同日 12:33 に、Behavioral（123333）、V1（123341/43/45）、V2（123347）、V3（123336）が同時に起動している | 当日の並行実行は GPU を共有していた**可能性**。RQ3 の窓の並行状況は不明（窓内の警告なし） |

### 著者申告
- 研究全体では主に H200 を使用し、一部に iag-02・iag-03 の H100 系 GPU も使用した。A の GPU は未確認。

### 未確認
- A のジョブ ID、ノード名、パーティション、GPU 型番、GPU UUID、PCI バス ID、GRES の割り当て（index）、当時の `CUDA_VISIBLE_DEVICES`・`nvidia-smi`。
- 当時の SLURM 履歴: `sacct` は slurmdbd に接続できない（Connection refused）。slurmd のログは root のみ。slurm の出力ファイルなし。シェルの履歴なし。
- 当時の h200-01 の存在・稼働（現在の起動は 2026-11-09 だが、当時の存在は不明）。

## 3. OOM 警告の GPU メモリ量（99,949,674,496 バイト）は、A の実行中の情報か

- **A（RQ3 の子プロセス）自身が出した情報ではない。** 窓内の OOM 警告は 0 件で、RQ3 の実行中に GPU の総メモリを示す行はない。
- 出したのは、**同じパイプラインの別の子プロセス**（RQ1・RQ2・確認的解析）。**別の SLURM ジョブである証拠はない**（ジョブ ID の記録がない）が、**同じジョブ・同じ GPU だったとは確認できていない**。同じラッパー内で逐次実行され、前後の段が隣接しているので、同じ GPU であった可能性が高い（間接）。
- 他のパイプライン（V1・V2・V3 の別ログ）の警告も同じ値。これは、**9 月の本番実行の複数のプロセスが、同じ総メモリの GPU（device 0）で動いていた**ことを示すが、RQ3 と同じ物理 GPU とは限らない。
- 以上から、『A が H100 系の総メモリの GPU で動いた可能性』を検討する根拠にはなるが、『A は H100』とも『H200 ではない』とも**確定しない**。著者申告（主に H200、一部 H100 系）とも、**矛盾しているとは言えない**（研究全体と A 個別は別。A の個別確認が必要）。

## 4. 管理者への問い合わせ文案

### 日本語
```
件名: SLURM ジョブ履歴の確認のお願い（2026-09-21、ユーザー hiromi、GPU 型番・UUID の特定）

お世話になっております。hiromi（uid 10007、アカウント staff）です。
研究の再現性の確認のため、2026-09-21 に実行したジョブの GPU を特定したく、sacct が使えない（slurmdbd に接続できない: Connection refused）ため、下記の確認をお願いできますでしょうか。

【対象】
- ユーザー: hiromi（uid 10007）、アカウント: staff
- 日時: 2026-09-21 12:30〜16:00 JST（03:30〜07:00 UTC）。特に 15:20〜15:30 JST（06:20〜06:30 UTC）
- 実行内容: /mnt/nas/home/hiromi/src/emo2 で `bash scripts/run_production_v3.sh cuda:0 --force --force-after-no-go`（12:45:47 JST 開始、約 3 時間 8 分、15:54 JST 終了）。同日 12:33 JST ごろに、同じプロジェクトの他のパイプライン（Behavioral、V1、V2）も並行して起動
- ログ上の GPU: `device 0`、総メモリ 99,949,674,496 バイト

【確認したい項目】
1. 上記時間帯の私のジョブの一覧: ジョブ ID、ジョブ名、パーティション、実行ノード、AllocTRES・GRES（GPU の index）、開始・終了時刻、状態
   （例: sacct -u hiromi -S 2026-09-21T12:00:00 -E 2026-09-21T17:00:00 -X -o JobID,JobName,Partition,NodeList,AllocTRES%60,Start,End,State,ExitCode）
2. 該当ジョブが使用した GPU の型番、UUID、PCI バス ID（slurmd・slurmctld のログ、DCGM・監視システムの記録など、残っている範囲で）
3. 2026-09-21 から 2026-11-16 の間の、該当ノードの GPU の交換・ドライバ・OS の更新の有無（および 2026-09-21 時点のノード構成）
4. 同時刻に、同じ GPU を他のジョブ（他のユーザーを含む）が使用していたか（GPU の共有・並行負荷の有無）
5. 参考: 最近のジョブ 125543（iag-02）、125991・125992（iag-03、GPU index 1）の割り当て情報
6. slurmdbd の復旧の見込み（sacct を使えるようにしていただけると助かります）

個人情報・他のユーザーの情報は不要です（私のジョブに関する情報と、その GPU の型番・UUID のみで足ります）。
よろしくお願いいたします。
```

### English (short)
```
Subject: Request: SLURM job history for 2026-09-21 (user hiromi) — GPU model/UUID

Hello, I am hiromi (uid 10007, account staff). sacct is unavailable (slurmdbd refuses connections), so could you please check, for my jobs between 2026-09-21 12:30–16:00 JST (03:30–07:00 UTC; mainly 15:20–15:30 JST), the job IDs, partition, node, AllocTRES/GRES (GPU index), start/end, and — as far as logs allow — the GPU model, UUID and PCI bus ID? A run of `scripts/run_production_v3.sh cuda:0 --force --force-after-no-go` started at 12:45:47 JST; other pipelines from the same project were started concurrently at ~12:33 JST. The job logs show device 0 with 99,949,674,496 bytes of GPU memory. Also helpful: whether GPUs/drivers on that node changed between 2026-09-21 and 2026-11-16, whether other jobs shared the same GPU, and when sacct will be available again. Only my own jobs' information and the GPU model/UUID are needed. Thank you.
```

## 5. 確認後にすること
- 回答が得られたら、`rq3_rerun_analysis.md` の A の行（GPU）、原稿の『個別には確認できていない』（本文・限界）、査読回答の同様の表現（`review.md` 149・401、`rebuttal_draft.md` 324・551・1014・1194）を、確認された事実に合わせて改訂する（著者の承認を得て）。型番が確認できるまでは、現在の表現を維持する。
