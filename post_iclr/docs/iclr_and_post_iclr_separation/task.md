# タスクリスト: ICLR 2027 提出版と提出後（Rebuttal / Future）の物理分離・整理

作成日: 2026-11-24

## 1. 事前監査・計画
- [x] `behavioral/results/raw/` の 11/24 変更ファイル（3B 由来 14 ファイル）を特定
- [x] ICLR 2027 提出境界（コミット `bb1560c`、`iclr2027/ICLR_2027.pdf`、`results/submission/supplementary_code.zip`）と容量（約 1.55 GB）を確認
- [x] 案 A（`/mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/` への物理避難・読み取り専用凍結）＋ 案 B（`emo2/` 内の整理・ロック・`post_iclr/` ハブ整備）の併用方針でユーザー承認を取得

## 2. 3B ファイルの退避と ICLR 本編ディレクトリの保全
- [x] `behavioral/results/raw/` に混入した 11/24 の 3B ファイル 14 件（`qwen_base` 完了分 + `qwen_instruct` チェックポイント）を `results/ablation/scale_3b/raw/` へ移設
- [x] `archive/20261124T*_summary.json` から ICLR `qwen_base` の `summary.json` を復元し、`behavioral/results/raw/ICLR_RESTORE_NOTE.md` に経緯と SHA-256 を記録

## 3. 案 A: `/mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/` の構築と凍結
- [x] `git archive bb1560c` で ICLR 提出時点のクリーンなコード・設定のみを抽出（Rebuttal / Future コードを一切含まない）
- [x] ICLR 本編結果（`behavioral/results`, `v1/results`, `v2/results`, `v3/results`, `results/derived/paper_summary`, `results/submission`, `v1/data/{raw,processed}`）と論文 PDF/TeX（`iclr2027/ICLR_2027.pdf`, `ICLR_2027.pdf`, `iclr2027/ICLR_2027/`, `iclr2027/tables/` 等、日本語訳除く）をコピー
- [x] `FROZEN_MANIFEST.json` と `README_ICLR2027_FROZEN.md` を生成し、`chmod -R a-w` で読み取り専用凍結

## 4. 案 B: `emo2/` 内の整理・ロック・解除ツール整備
- [x] `scripts/toggle_iclr_readonly.sh`（`lock` / `unlock` / `status`）を作成
- [x] `emo2/` 内の ICLR 本編ディレクトリ（`behavioral/results`, `v1/results`, `v2/results`, `v3/results`, `results/derived/paper_summary`, `results/submission`, `iclr2027/ICLR_2027.pdf`, `ICLR_2027.pdf`）を読み取り専用ロック
- [x] `post_iclr/` 整理ハブ（`README.md` + 番号付きシンボリックリンク集）とトップレベル `REPO_STRUCTURE_ICLR_VS_POST.md` を作成

## 5. 検証・記録
- [x] 読み取り専用ロック状態のまま書き込み拒否（`PermissionError`）とロック解除→再ロックの動作を確認
- [x] 既存テスト（`test_future_*`, `test_g8_*`, `test_multimodel_configs_and_base.py`, `test_u0_protection.py`）が読み取り専用ロック下でも全件合格することを確認
- [x] `docs/decision_log.md` および `docs/iclr_and_post_iclr_separation/walkthrough.md` に記録
