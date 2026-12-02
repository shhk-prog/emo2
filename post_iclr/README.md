# `post_iclr/` — ICLR 2027 提出後の実験・リバッタル作業フォルダ

このディレクトリ（`/mnt/nas/home/hiromi/src/emo2/post_iclr/`）は、**ICLR 2027 提出後（2026-11-12 以降）の実験（Rebuttal R1〜R8・G1〜G8 および Future E1〜E3）のみ**を管理する作業フォルダです。

- **ICLR 2027 提出版（原本・READ-ONLY）**:
  - `../iclr2027_submitted/`（`emo2/` 直下）
  - `../../emo2_iclr2027_frozen/`（`src/` 直下の物理避難バックアップ）

## ディレクトリ構成

| パス | 役割 |
|---|---|
| `scripts/rebuttal/` | Rebuttal R1〜R8・G1〜G8・U0 共通基盤 |
| `scripts/future/` | 採録強化実験 Future E1〜E3 |
| `scripts/run_h100_single_gpu_all.sh` | H100 1 枚自動連続実行スクリプト |
| `scripts/toggle_iclr_readonly.sh` | ICLR 提出版ロックの切替（`status` / `lock-all` / `unlock-all`） |
| `configs/` | `rebuttal_*.yaml`, `rebuttal_multimodel/` (42 YAML), `future_*.yaml`, `models.yaml` |
| `g8/` | G8 独立公開データセット（EmoBank-192, GoEmotions-192, AIPsy-mod-48）＋ 拡張設定 18 YAML |
| `future/` | Future E1/E2 本番凍結入力・本番設定 |
| `results/rebuttal/` | R1〜R7・G1〜G8 全結果（追記専用） |
| `results/future/` | Future E1・E2 全結果（追記専用） |
| `results/ablation/scale_3b/` | Future E3（3B スケール検証）隔離結果 |
| `src/` | 共通パッケージ（`affective_empathy_eval`、`future_*`、`state_space.py`、隔離対応 `run.py`） |
| `behavioral/`, `v1/`, `v3/` | E3/E2/G1-b が参照する最小限の実行コード。`results/` と `v1/data/` はすべて `../iclr2027_submitted/` への **READ-ONLY シンボリックリンク** |
| `tests/` | 提出後実験テストのみ（37 ファイル） |
| `docs/` | 提出後ドキュメント（21 フォルダ + `decision_log.md`） |
| `jp_paper/` | 提出後の日本語版論文・改訂原稿 |
| `logs/`, `scratch/` | 提出後の実行ログ・dry-run 出力 |

## 実行前の基本コマンド

```bash
cd /mnt/nas/home/hiromi/src/emo2/post_iclr && source .venv/bin/activate
```
