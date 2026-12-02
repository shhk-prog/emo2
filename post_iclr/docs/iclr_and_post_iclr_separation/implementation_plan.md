# 実装計画: ICLR 2027 提出版と提出後（Rebuttal / Future）の物理分離・整理

作成日: 2026-11-24

## 方針（案 A + 案 B の併用）
1. **案 A（物理避難・完全凍結）**: `/mnt/nas/home/hiromi/src/emo2_iclr2027_frozen/` を新設し、ICLR 2027 提出時点（コミット `bb1560c`・`ICLR_2027.pdf`）のコード・論文・本編結果だけを抽出して `chmod -R a-w` で読み取り専用凍結する。提出後の Rebuttal / Future コードや結果は一切含めない。
2. **案 B（`emo2/` 内の整理と物理ロック）**:
   - 現行 `emo2/` 内の ICLR 本編結果ディレクトリ（`behavioral/results`, `v1/results`, `v2/results`, `v3/results`, `results/derived/paper_summary`, `results/submission`, `ICLR_2027.pdf`）にも `chmod -R a-w` を適用し、どのスクリプトを実行しても二度と誤上書きされない状態にする。
   - いつでも 1 コマンドでロック解除・再ロックできる `scripts/toggle_iclr_readonly.sh`（`lock` / `unlock` / `status`）を用意する。
   - 既存スクリプト・テスト約 200 件・`u0_model.py` SHA-256 固定・完了済み `manifest.json` の相対パスを一切壊さないよう、実ディレクトリは既存パスを維持しつつ、ルート直下に `REPO_STRUCTURE_ICLR_VS_POST.md` と `post_iclr/`（用途別インデックス＋番号付きシンボリックリンク）を整備して「何が ICLR 提出物で、何が提出後か」を一目で判別できる構成にする。

## 事前処置（11/24 混入分の安全な救出）
- `behavioral/results/raw/` に 11/24 に書き込まれた 3B ファイル 14 件（`qwen_base` 完了分 + `qwen_instruct` EmoBank チェックポイント 965/1000）を `results/ablation/scale_3b/raw/` へ移設する（3B の GPU 計算結果を無駄にしない）。
- `archive/20261124T*_summary.json` から ICLR `qwen_base` の `summary.json` を復元し、`behavioral/results/raw/ICLR_RESTORE_NOTE.md` に経緯を明記する。

## ロック解除可能性
- `chmod -R a-w` はファイル所有者（`hiromi`）であればいつでも `chmod -R u+w <対象>`（または `bash scripts/toggle_iclr_readonly.sh unlock`）で即座に解除可能。
