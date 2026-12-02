# リポジトリ構成マップ: ICLR 2027 提出版 vs 提出後（Rebuttal / Future）

最終更新: 2026-11-24

## フォルダ構造（2 段階の物理分離）

```text
/mnt/nas/home/hiromi/src/
├── emo2_iclr2027_frozen/        ← 【物理避難】src 直下の ICLR 2027 提出版バックアップ（1.9 GB・READ-ONLY）
└── emo2/
    ├── iclr2027_submitted/      ← 【提出版】ICLR 2027 提出時のコード・論文・本編結果のみ（1.9 GB・READ-ONLY）
    ├── post_iclr/               ← 【これから】提出後実験（Rebuttal G1〜G8 & Future E1〜E3）のみ（約 810 MB）
    ├── .venv/                   ← 共通仮想環境（post_iclr/.venv から参照、editable は post_iclr/src）
    ├── .git/
    ├── AGENTS.md
    └── REPO_STRUCTURE_ICLR_VS_POST.md
```

- `post_iclr/` からは提出前の残骸・重複（`v2/`, `archive/`, `demo/`, `tools/`, `ICLR_2027.pdf`, 英語提出版 `iclr2027/`, `results/submission/`, 提出前スクリプト 26 本・提出前テスト 30 本・提出前 docs 86 フォルダ）をすべて除去済みです。
- `post_iclr/` のスクリプトが読み取り参照する ICLR 本編データ・結果（`behavioral/results`, `v1/data`, `v1/results`, `v3/results`, `results/derived`）は `../iclr2027_submitted/` への **読み取り専用シンボリックリンク** として接続されており、重複コピーも誤上書きも起きません。

## 読み取り専用ロックの確認・解除・再ロック（いつでも 1 コマンド）

```bash
cd /mnt/nas/home/hiromi/src/emo2/post_iclr
bash scripts/toggle_iclr_readonly.sh status      # ロック状態確認
bash scripts/toggle_iclr_readonly.sh unlock      # emo2/iclr2027_submitted のロックを解除
bash scripts/toggle_iclr_readonly.sh lock        # emo2/iclr2027_submitted を再ロック
bash scripts/toggle_iclr_readonly.sh unlock-all  # src/emo2_iclr2027_frozen も含めて全解除
bash scripts/toggle_iclr_readonly.sh lock-all    # すべて再ロック
```
