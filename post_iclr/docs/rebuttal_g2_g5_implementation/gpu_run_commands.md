# GPU 実行コマンド(run_id ごとに、あなたが `srun` の中で実行する)

**このファイルは提示だけで、Claude Code は GPU を実行していません。** 各 run は、`--approval-ref`(あなたの承認の参照)と SLURM のジョブ ID(`srun` の中)が必須です。どちらかが欠ければ、モデルを読む前に終了コード 3 で拒否します。dry-run と本番は別の `run_id` です。

## 共通の手順

```bash
cd /mnt/nas/home/hiromi/src/emo2
source .venv/bin/activate

# 1. 実行前チェック(モデルを読まず、出力先も作らない。未確定の必須設定と、承認の状況を一覧する)
python scripts/rebuttal/<script>.py --run-kind <dry_run|production> [--phase <...>] --preflight

# 2. srun の中で実行する(<PARTITION>、--gres、--time は環境に合わせて指定する)
srun -p <PARTITION> --gres=gpu:1 --time=<HH:MM:SS> --pty bash -lc \
  'cd /mnt/nas/home/hiromi/src/emo2 && source .venv/bin/activate && python scripts/rebuttal/<script>.py ...'
```

- `--approval-ref` には、その run の承認の記録(メッセージ ID など、後で照合できる文字列)を入れる。参照の存在だけでは承認の証明にならず、承認の有効性は機械的には保証されない。承認の内容(コマンド、GPU、VRAM、想定時間、dry-run の結果)と実行コマンドの一致は、あなたが確認する。
- 時間は暫定の見積り(下の「見積り」)。`--time` は想定の 2 倍を初期案とする。dry-run の実測で更新する。
- 未確定の値の設定は `pending_and_approvals.md` を参照。config を書き換えるか、コマンドラインの引数で与える。
- 結果は `results/rebuttal/<analysis>/<run_id>/` に新規作成される(既存の run、既存の結果、`v1/results/cache`、`demo/cache` は変更されない。実行の前後でダイジェストを比較し、manifest に記録する)。

## G2(陽性対照): `scripts/rebuttal/g2_positive_control.py`

**実行環境は iag-03(NVIDIA H100 NVL)のみ**(2026-11-17 の決定、`experiment.environment_pin`)。ホスト名と GPU 型番が一致しなければ、出力先を作る前に終了コード 3 で拒否する。`g2_qwen_dry_003`(iag-02)と `_005`(H200)は中止。旧実装(`_001`、`_002`)と別 GPU の結果は、直接プールしない。数値規約は `spec.numerics`(`batch_aligned`、`pad_to: 320`。`docs/rebuttal_g2_batch_aligned_capture/`)。

| 順 | run_id | 内容 | 状態・前提 |
|---|---|---|---|
| 1 | `g2_qwen_dry_004` | dry-run(S2 と clean の再計算) | **完了**(S2−clean = 0、τ 実測 = 0)。基準の dry-run |
| 2 | `g2_qwen_dry_006` | 追加 dry-run。別ジョブでの再現性(S2 = 0、clean が `_004` と一致するか) | 推奨。個別承認が要る |
| 3 | `g2_qwen_prod_001` | 本番。P1/S1/S2/P2/S3(約 6,360 回の尤度計算 + 約 250 回の capture) | **未承認。** τ(`upstream.s2_tolerance`)と G-N2 の基準(`upstream.gn2_criteria`)を固定してから。個別承認が要る |

```bash
# 追加 dry-run(個別承認の後、iag-03 の srun の中で)
python scripts/rebuttal/g2_positive_control.py --run-kind dry_run --run-id g2_qwen_dry_006 \
  --approval-ref '<承認の参照>' --device cuda:0 --batch-size 81
# --preflight を付けると、環境の固定(ホスト名・GPU 型番)の検査も確認できる。

# 本番(承認・τ・G-N2 の基準が揃った後)
python scripts/rebuttal/g2_positive_control.py --run-kind production --run-id g2_qwen_prod_001 \
  --approval-ref '<承認の参照>' --device cuda:0 --batch-size 81
```

実測の所要時間(`_004`): 尤度計算 174 回 + capture 58 回で約 80 秒(モデル読み込みを除く)。1 回あたり約 0.35 秒。production は約 6,600 回で約 40 分の見込み(`--time=01:30:00` を初期案)。

## G3(独立評価): `scripts/rebuttal/g3_independent_gate.py`

| 順 | run_id の例 | 内容 | 前提 |
|---|---|---|---|
| 1 | `g3_disc_dry_001` | Discovery の dry-run(4 ペアの隠れ状態と分割だけ) | `split_seed`、`selection_protocol`、`control_seed` |
| 2 | `g3_disc_prod_001` | Discovery の本番(隠れ状態、層選択、方向、対照。`selected_config.json`) | 同上 |
| 3 | `g3_conf_dry_001` | Confirmation の dry-run(4 ペアの評価) | Discovery の本番の run |
| 4 | `g3_conf_prod_001` | Confirmation の本番(約 18,000 回の尤度計算) | **G2 の本番の `g2_verdict.json`、`g2_additional_approval`(`g3_run_id` がこの run_id と一致)** |

```bash
python scripts/rebuttal/g3_independent_gate.py --phase discovery --run-kind dry_run \
  --run-id g3_disc_dry_001 --approval-ref '<承認の参照>' --device cuda:0
python scripts/rebuttal/g3_independent_gate.py --phase discovery --run-kind production \
  --run-id g3_disc_prod_001 --approval-ref '<承認の参照>' --device cuda:0
python scripts/rebuttal/g3_independent_gate.py --phase confirmation --run-kind dry_run \
  --run-id g3_conf_dry_001 --approval-ref '<承認の参照>' --device cuda:0 \
  --discovery-run results/rebuttal/g3_independent_gate/g3_disc_prod_001
# Confirmation の本番は --run-id が必須(追加承認を run_id と照合するため)
python scripts/rebuttal/g3_independent_gate.py --phase confirmation --run-kind production \
  --run-id g3_conf_prod_001 --approval-ref '<承認の参照>' --device cuda:0 \
  --discovery-run results/rebuttal/g3_independent_gate/g3_disc_prod_001 \
  --g2-verdict results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json
```

`upstream.g2_additional_approval` は config に書く(`ref`、`g3_run_id`、`source_g2_run_id`、`g2_verdict_sha256`、`g2_verdict`、`constraints_acknowledged: true`、`recorded_at`)。`g2_verdict_sha256` は `sha256sum` で求める。照合できなければ、出力先を作る前に拒否される。

## G4(自由生成): `scripts/rebuttal/g4_free_generation.py`

| 順 | run_id の例 | 内容 | 前提 |
|---|---|---|---|
| 1 | `g4_qwen_dry_001` | dry-run(8 入力を 2 回生成して raw_text の一致を確認) | 下の未確定値、承認された抽出規則のハッシュ |
| 2 | `g4_qwen_prod_001` | 本番(384 生成 + 固定候補) | 同上 |

```bash
python scripts/rebuttal/g4_free_generation.py --run-kind dry_run --run-id g4_qwen_dry_001 \
  --approval-ref '<承認の参照>' --device cuda:0
python scripts/rebuttal/g4_free_generation.py --run-kind production --run-id g4_qwen_prod_001 \
  --approval-ref '<承認の参照>' --device cuda:0
```

`--preflight` が、抽出規則の SHA-256(`extraction_spec_sha256`)を表示する。承認したハッシュを `upstream.extraction_spec_sha256_approved` に置く。

## G5(E4 の再設計): `scripts/rebuttal/g5_e4_redesign.py`

| 順 | run_id の例 | 内容 | 前提 |
|---|---|---|---|
| 1 | `g5_qwen_dry_001` | dry-run(変換の学習の診断、恒等置換と clean の再計算) | `fit_config`、`random_donor_spec` |
| 2 | `g5_qwen_prod_001` | 本番(学習、評価、陽性対照) | **恒等置換の許容誤差(`upstream.identity_tolerance`)を、dry-run の実測の後に固定** |

```bash
python scripts/rebuttal/g5_e4_redesign.py --run-kind dry_run --run-id g5_qwen_dry_001 \
  --approval-ref '<承認の参照>' --device cuda:0 --batch-size 81
python scripts/rebuttal/g5_e4_redesign.py --run-kind production --run-id g5_qwen_prod_001 \
  --approval-ref '<承認の参照>' --device cuda:0 --batch-size 81
```

## 見積り(暫定。GPU での検証の前に確定値としない)

| run | 尤度計算の回数(1 回 = 候補をまとめた 1 回の計算) | 初期案の `--time` |
|---|---|---|
| G2 dry-run | 174(58 × 3) | 00:30:00 |
| G2 本番 | 約 6,360(train 268 + test 58 × 105) | 01:00:00(G1-b の実績 約 0.25 秒 / 回で約 26 分) |
| G3 Discovery | 隠れ状態の取得約 600 回の前向き計算 + Reader 予測 96 回 | 00:30:00 |
| G3 Confirmation | 約 18,000(96 ペア × 約 190) | 03:00:00(約 76 分) |
| G4 | 生成 384 回 + 固定候補 384 回(各 1 回で 81 候補をまとめて計算) | 01:00:00(仕様の 31,104 回 × 0.25 秒は、候補ごとの回数で数えた見積り。実装は 1 入力 1 回なので短くなる見込み。dry-run の実測で更新) |
| G5 | 約 4,000(96 × (12 + 6 × K)。K = 5 のとき 42)。729 候補で 1 回あたりが重い | dry-run の実測の後に決める |

## 承認の対応

- GPU の承認は、上の run_id ごとに、あなたが個別に行う(dry-run と本番は別)。今回の一括実装の承認には含まれない。
- 同時の GPU ジョブは原則 1 件。
