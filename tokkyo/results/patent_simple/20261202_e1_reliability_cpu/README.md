# E1_reliability (`20261202_e1_reliability_cpu`)

- **実行日時 (UTC)**: 2026-12-02T13:17:19.541513+00:00
- **目的（なぜ）**: EmoBank 1000件の H_R/H_S 保存および自己方向 d_S・d_S⊥ の置換検定（200回）・分割半分安定性（100回）を検証する。
- **種別**: 本番実行
- **Git SHA**: `4ef1787`
- **設定ファイル**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml` (SHA-256: `f2f9ef9f04e9...`)
- **Python**: `3.12.3` (`/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python`)

## 実行コマンド

```bash
/mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python /mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_reliability.py --config /mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml --e1-dir /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_213715_e1_directions --hidden-npz /mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_131314_e1_reliability/raw/emobank_hidden_rs.npz --run-id 20261202_e1_reliability_cpu --analyze-only --n-perm 200 --n-splits 100
```

## 実行サマリ

- **e1_dir**: `/mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/20261202_213715_e1_directions`
- **n_perm**: `200`
- **n_splits**: `100`
