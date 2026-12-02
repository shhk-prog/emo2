# ウォークスルー: ICLR 2027 提出版と提出後（Rebuttal / Future）の物理分離・整理

作成日: 2026-11-24

---

## 1. 実施した作業（案 A + 案 B の併用）

### 1) 11/24 混入 3B ファイルの安全な救出・移設
- `behavioral/results/raw/` に 11/24 の旧 `run.py` 実行で書き込まれた 3B 由来 14 ファイル（`qwen_base` 完了分 + `qwen_instruct` EmoBank チェックポイント 965/1000）を `results/ablation/scale_3b/raw/` へ移設（GPU 計算結果を保全）。
- `archive/20261124T*_summary.json` から ICLR `qwen_base` の `summary.json` を復元し、[ICLR_RESTORE_NOTE.md](file:///mnt/nas/home/hiromi/src/emo2/behavioral/results/raw/ICLR_RESTORE_NOTE.md) に経緯を記録。

### 2) 案 A: 物理避難・完全凍結（`/mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/`、1.9 GB）
- `git archive bb1560c` により ICLR 2027 提出時点のクリーンなコード・設定のみを抽出（提出後の `scripts/rebuttal`, `scripts/future`, `results/rebuttal`, `results/future`, `g8`, `future`, 日本語訳は一切含まない）。
- 論文 PDF/TeX（`iclr2027/ICLR_2027.pdf`, `ICLR_2027.pdf`, `iclr2027/ICLR_2027/`, `iclr2027/tables/` 等）、本編結果（`behavioral/results`, `v1/results`, `v2/results`, `v3/results`, `results/derived/paper_summary`, `results/submission/supplementary_code.zip`）、および `v1/data/{raw,processed}` をコピー。
- [FROZEN_MANIFEST.json](file:///mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/FROZEN_MANIFEST.json) と [README_ICLR2027_FROZEN.md](file:///mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/README_ICLR2027_FROZEN.md) を生成し、`chmod -R a-w` で読み取り専用凍結。

### 3) 案 B: `emo2/` 内の整理・読み取り専用ロック・解除ユーティリティ
- ロック切替スクリプト [toggle_iclr_readonly.sh](file:///mnt/nas/home/hiromi/src/emo2/scripts/toggle_iclr_readonly.sh)（`lock` / `unlock` / `lock-frozen` / `unlock-frozen` / `status`）を作成し、`emo2/` 内の ICLR 本編対象 8 箇所（`behavioral/results`, `v1/results`, `v2/results`, `v3/results`, `results/derived/paper_summary`, `results/submission`, `iclr2027/ICLR_2027.pdf`, `ICLR_2027.pdf`）を読み取り専用ロック。
- 全体構成マップ [REPO_STRUCTURE_ICLR_VS_POST.md](file:///mnt/nas/home/hiromi/src/emo2/REPO_STRUCTURE_ICLR_VS_POST.md) および提出後整理ハブ [post_iclr/README.md](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/README.md)（番号付きシンボリックリンク 9 本: `01_rebuttal_scripts`〜`09_jp_translation`）を作成。

---

## 2. 検証結果

- **読み取り専用ロックの物理検証**: `behavioral/results/raw/aipsy_4split/`・`v1/results/`・`../emo2_iclr2027_frozen/` への書き込み試行がすべて `PermissionError` で拒否されることを確認。
- **ロック下でのテスト検証**: 読み取り専用ロックを有効化した状態のまま、`pytest`（`test_u0_protection.py`, `test_future_*`, `test_g8_*`, `test_multimodel_configs_and_base.py`）が **205 passed in 54.27s** で全件合格。
- **ロック解除手順**: 所有者（`hiromi`）であればいつでも `bash scripts/toggle_iclr_readonly.sh unlock`（または `unlock-frozen`）で即座に解除可能。

---

## 3. 追記（2026-11-24）: `emo2/` 直下の完全 2 フォルダ分離（`iclr2027_submitted/` + `post_iclr/`）

ユーザー指示（「`src` 直下に ICLR 提出時のフォルダをコピーし、`emo2` 直下は ICLR 提出時のコードが入ったフォルダとこれからのフォルダが分かれるように」）に基づき、以下を実施した:
- `/mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/`（1.9 GB、READ-ONLY）を `src/` 直下の独立バックアップとして維持。
- `/mnt/nas/home/hiromi/src/emo2/` 直下を以下の 2 フォルダへ物理分割:
  - `emo2/iclr2027_submitted/`（`emo2_iclr2027_frozen` と同一の ICLR 2027 提出版一式、`chmod -R a-w` ロック）
  - `emo2/post_iclr/`（これからの全作業フォルダ。`.venv -> ../.venv` を接続し、`.venv` の editable `.pth` を `/mnt/nas/home/hiromi/src/emo2/post_iclr/src` へ安全に更新。内部の ICLR 本編結果 8 箇所も `chmod -R a-w` ロック）
- [toggle_iclr_readonly.sh](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/scripts/toggle_iclr_readonly.sh) を 3 対象（`post_iclr/` 内の本編結果・`emo2/iclr2027_submitted/`・`../emo2_iclr2027_frozen/`）対応に更新。
- 検証:
  - 3 対象すべてで書き込み試行が `PermissionError` で拒否されることを確認。
  - `emo2/post_iclr/` から全 11 テストファイルを実行し **234 passed in 95.12s** で全件合格（`u0_model.py` / `u0_synthetic.py` の SHA-256 も完全維持）。

---

## 4. 追記（2026-11-24）: `post_iclr/` 内部の提出前重複除去・提出後実験専用化

`post_iclr/` 内部から提出前の重複・残骸を除去し、論文提出後の実験（Rebuttal R1〜R8・G1〜G8、Future E1〜E3、提出後日本語原稿）のみのクリーンな作業空間に整理した:
- 除去した提出前項目（すべて `emo2/iclr2027_submitted/` および `src/emo2_iclr2027_frozen/` に保全済み）:
  - `ICLR_2027.pdf`、英語提出版 `iclr2027/`（提出後の日本語訳原稿のみ `post_iclr/jp_paper/` へ移動）
  - `v2/`（798 MB）、`archive/`（478 MB）、`results/submission/`（335 MB）、`results/logs/`、`demo/`、`tools/`、`results/ablation/{scale_7b,scale_validation}`
  - 提出前スクリプト 26 本、提出前 docs 86 フォルダ、提出前テスト 30 ファイル
- 読み取り専用シンボリックリンク化（重複排除 & 誤上書き防止）:
  - `behavioral/results`, `v1/data`, `v1/results`, `v3/results`, `results/derived` → `../../iclr2027_submitted/...`（すべて `[READONLY]`）
- スリム化結果: `post_iclr/` 容量は約 3.0 GB → **811 MB**。
- 検証:
  - `u0_protection.take_digest`（`configs/rebuttal_u0.yaml`）: 合格（`entries=1571, links=4`）
  - `future_runs.take_digest`（`future/configs/e1_positive_control_prod.yaml`）: 合格（`files=103`）
  - `pytest -q -m "not slow"`（`post_iclr/tests/` 全件）: **808 passed, 2 skipped, 3 deselected**（失敗 0 件）
