# 著者の並行作業の記録（G2–G5、Code Generation 段階 B の Step 9〜12 時点）

研究上の状態: **暫定改訂版完成・最終検証未了**（維持）
記録日時: 2026-11-17 04:10 JST 頃。読み取りのみで作成した（`results/`、`configs/`、`docs/rebuttal_g2_g5_implementation/` を変更していない）。

## 1. ファイル数と集計の差（読み取りのみで再数えた値）

| 木 | Step 1 の記録（`protection_manifest_before.md`、03:26 JST 頃） | 現在（本記録の時点） | 差 |
|---|---|---|---|
| `results/`（`results/rebuttal/` を含む、`._*` を除く） | 576 件 | 583 件 | +7 件 |
| `results/rebuttal/` | 397 件 | 404 件 | +7 件 |
| `results/rebuttal/` 以外（`results/` のうち） | 179 件 | 179 件 | 0 件 |

注: `protection_manifest_before.md` の注記では、03:47 JST の再計算で 583 件だった。本記録は、その後も 583 件のままであることを確認した。`results/` の集計ハッシュは、Step 1 時点のものと一致しない（この作業の変更ではない）。

## 2. 増えた側の内容（分類）

### (a) 新しく見えるファイル（`results/rebuttal/g2_positive_control/g2_qwen_prod_001/`、12 件）

ファイルの更新時刻（ローカル時刻、JST）と、著者の作業ログ（`run.log`）の記録は次のとおり。

| ファイル | 更新時刻（JST） | サイズ（バイト） |
|---|---|---|
| `manifest.start.json` | 2026-11-17 02:42:43 | 263,562 |
| `numerics.json` | 02:43:43 | 102 |
| `donors.json` | 02:43:43 | 9,293 |
| `directions.npz` | 02:45:53 | 25,332 |
| `results_table.csv` | 03:20:02 | 11,897 |
| `summary.json` | 03:20:02 | 23,502 |
| `records.csv` | 03:20:02 | 458,557 |
| `raw_va.npz` | 03:20:02 | 1,714,946 |
| `engine_info.json` | 03:20:02 | 474 |
| `manifest.json` | 03:20:07 | 523,917 |
| `run.log` | 03:20:07 | 451 |
| `g2_verdict.json` | 03:20:07 | 7,177 |

`run.log` の記録（UTC）: 2026-11-16T18:01:14Z に `allocate`（`run_kind=production`、`experiment_id=g2`）、18:38:43Z に `finish`（`status=completed`、`error=None`）。JST に直すと 2026-11-17 03:01〜03:38。

### (b) 既存のファイルの変更

確認できない。Step 1 の時点でファイル一覧と個別のハッシュを保存していなかったため、既存ファイルが変更されたかどうかを、この記録では判定できない（`protection_manifest_before.md` の注記と同じ）。

### (c) 行為者が不明の増分

- 増分は 7 件だが、`g2_qwen_prod_001/` の 12 件はすべて更新時刻が 02:42〜03:20 で、Step 1 の記録（03:26 頃）より前にある。したがって、「増えた 7 件」がどの 7 件かは、更新時刻からは特定できない。
- Step 1 の記録の時点で、これら 12 件のうち何件が存在していたかは、個別の一覧が無いため確かめられない。
- 行為者は、この作業（Claude）ではない。この作業は `results/` に書き込んでいない（操作は読み取りと、`iclr2027/`・`scratch/` への書き込みだけ）。ただし、「著者が作成した」と断定はしない（著者の指示は、この 12 件を「著者による並行の実験実装の出力」として扱うこと）。
- 著者に確認する事項: (1) `g2_qwen_prod_001` の 12 件の由来（著者の実行であることの確認）、(2) Step 1 の 576 件の記録と現在の 583 件の差の原因。

この作業は、これらのファイルを削除・上書き・ハッシュ修正していない。`protection_manifest_before.md` は変更していない。

## 3. G2–G5 の状態表

区分: 未実施 / 実装中 / 実行済み / 検証済み。ファイルが存在することは完了の根拠にしない（manifest、承認の記録、`docs/rebuttal_g2_g5_implementation/*` で判定）。

| 実験 | 状態 | 根拠（確認したファイル） | 本文への反映 |
|---|---|---|---|
| G2（陽性対照） | **実行済み**（検証済みではない） | `results/rebuttal/g2_positive_control/g2_qwen_prod_001/run.log`（`finish status=completed`）、`g2_verdict.json`（`verdict: inconclusive`）。`g2_qwen_dry_001`〜`007` は dry-run の出力 | しない（著者が採否を確認していない） |
| G3（独立 Gate の確認的実行） | **実装中**（dry-run のみ実行済み。本番は未実施） | `configs/rebuttal_g3.yaml`（更新 2026-11-17 03:32）。`results/rebuttal/g3_independent_gate/g3_disc_dry_001/`（`run_kind=dry_run`、`n_pairs=4`、`finish status=completed`、2026-11-16T19:07Z ≒ 2026-11-17 04:07 JST）。本番の Confirmation は、G2 の結果確認と `g2_additional_approval` が前提で、未実施 | しない |
| G4（自由生成の評価） | **実装中** | `configs/rebuttal_g4.yaml`（2026-11-16 00:32）。`results/rebuttal/` に G4 の実行記録なし | しない |
| G5（E4 の再設計） | **実装中** | `configs/rebuttal_g5.yaml`（2026-11-16 00:49）。`results/rebuttal/` に G5 の実行記録なし。`configs/rebuttal_g2.yaml`（01:36）も同様に設定のみ | しない |

補足:
- `docs/rebuttal_g2_g5_implementation/pending_and_approvals.md` は、各 GPU 実行に必要な著者の個別承認（run ごと）を定めている。G2 の `g2_verdict.json` は inconclusive であり、その採否は著者が判断する。
- 同文書には、実機のモデルでの経路が未実行であり、最初の確認は dry-run になる旨の記述がある。G2–G5 の科学的結論は、この記録の時点では存在しない。
- G2 の値（`effect_size` V −0.0059、A 0.0005 など）は、この作業の本文・付録に入れていない。`rerun_judgement.md` にも入れていない（著者の確認まで保留）。

## 3a. 作業の途中で増えたファイル（記録の後の再数）

- 本作業の途中（2026-11-17 04:0x〜04:2x JST）に、`results/` は 583 件から **589 件** に増えた（`results/rebuttal/` は 410 件。Step 1 の記録 397 件との差は +13 件）。
- 増えた 6 件: `results/rebuttal/g3_independent_gate/g3_disc_dry_001/`（`manifest.start.json`、`split.json`、`prior_usage.json`、`dry_run_check.json`、`manifest.json`、`run.log`）。更新時刻は NAS 時計で 03:48:32〜03:49:03（JST 換算で約 04:08〜04:09。NAS と本記録の時計は約 20 分ずれている）。
- 行為者: 確認できていない。G3 の実験の一部として作られたように見えるが（`run.log` の `run_kind=dry_run`）、誰が実行したかは、この記録からは断定しない（著者の確認事項）。この作業（Claude）は `results/` に書き込んでいない。
- 注意: `results/rebuttal/` の増分（+13）のうち、Step 1 からの +7 は未特定（§2 の (c)）。今回の +6 は、G3 の dry-run として記録が特定できる。

## 4. 本作業への影響

- 本文の数値、結論、Gate の判定は、G2–G5 の結果を含まない（凍結版と同じ根拠に基づく）。
- G2–G5 の結果は、著者が採用を確認するまで、本文・付録・`pending_numbers.md` の採用欄のいずれにも入れない。

## 5. 576 → 589 の差の調査（段階 B 第 2 回、2026-11-17 05:45 JST、読み取りのみ）

**目的**: 増えたファイルを (a) 新しいファイル、(b) 既存ファイルの変更、(c) 二重計上、に分け、行為者を記録から言えるものだけ書く。

**方法と限界**:
- `protection_manifest_before.md` には、Step 1 の時点の集計値（件数と集計ハッシュ）しか無く、個別のファイルのハッシュは無い。したがって、既存ファイルの変更を、ハッシュで確かめることはできない。
- 代わりに、Step 1 のマニフェストのファイル（`protection_manifest_before.md`、更新時刻 2026-11-17 03:28:57、NAS の時計）より後に更新されたファイルを `find -newer` で列挙した。時刻は NAS の時計で、作業の記録の時刻（JST）とずれる可能性がある。
- 更新時刻は、コピーの際に保存されることがあるため、作成時刻の証拠としては確実ではない。

**数**:
- Step 1 の記録: 576 件（`results/`）、397 件（`results/rebuttal/`）。
- 現在: 589 件、410 件。差は +13 と +13。
- 作業の 03:47 の再計算（記録どおり）: 583 件、ハッシュ `0672c28c…`（Step 1 の `9dfbfe35…` と不一致）。

**(a) 新しいファイル（Step 1 より後の更新時刻）**:
- `results/rebuttal/g3_independent_gate/g3_disc_dry_001/` の 6 件（`manifest.start.json` 265,235 B、`split.json`、`prior_usage.json`、`dry_run_check.json`、`manifest.json`、`run.log`）。更新時刻 03:48:32〜03:49:03（NAS）。`run.log` は `run_kind=dry_run`、`finish status=completed`。
- 行為者: 記録の上では G3 の dry-run。この作業（Claude）は `results/` に書き込んでいない。**誰が実行したかは記録から断定できない**（著者の確認事項）。

**(b) 既存ファイルの変更**:
- 更新時刻が Step 1 より後のものは、上の 6 件（すべて新しいファイル）以外に無い。
- ただし、個別のハッシュが無いため、更新時刻が保存されている場合の変更は見分けられない。**帰属未確定**（変更の有無を確かめられない）。

**(c) 残りの +7 件（帰属未確定）**:
- 差 13 から (a) の 6 件を引いた 7 件は、更新時刻から特定できない。
- 候補は `results/rebuttal/g2_positive_control/g2_qwen_prod_001/`（12 件、更新時刻 02:42:43〜03:20:07、NAS）。ただし、これらはすべて Step 1 のマニフェストの更新時刻より前にあり、時刻からは「Step 1 以後に増えた 7 件」とは言えない。
- `g2_qwen_prod_001/run.log` の記録（UTC 2026-11-16T18:01:14Z の allocate、18:38:43Z の finish、JST 換算で 03:01〜03:38）と、ファイルの更新時刻（02:42〜03:20）は一致しない。NAS の時計と作業の記録の時計がずれている可能性がある。
- よって、前の記録の「G2 7 件」は、記録から裏づけられない。**行為者: 帰属未確定**。著者の確認事項: `g2_qwen_prod_001/` の 12 件の作成時刻と由来、および Step 1 の時点の一覧（個別のハッシュを持つもの）があるかどうか。

**二重計上の確認**:
- 「G2 7 + G3 6 = 13」は、差の数（13）と時刻の証拠（G3 の 6 件）を結びつけただけで、G2 の 7 件には時刻の証拠が無い。よって、13 = 6（G3、時刻で確認）+ 7（帰属未確定）と書き直す。二重計上は確認されなかった（G3 の 6 件は 03:47 の再計算の後に作られ、その時点の 583 件には含まれない）。

**行わなかったこと**: 削除、上書き、ハッシュの修正、`protection_manifest_before.md` の変更、`results/` への書き込み。`protection_manifest_after.md` は Step 13 で作る（未作成）。
