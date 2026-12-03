# 実装計画 (Implementation Plan)：1203 次期研究（B→A→C）共通基盤およびフェーズ B・A 実装

## 1. 方針

- [研究計画.md](file:///mnt/nas/home/hiromi/src/emo2/1203/docs/研究計画.md) および [実装計画書.md](file:///mnt/nas/home/hiromi/src/emo2/1203/docs/実装計画書.md) に従い、新規実装をすべて `/mnt/nas/home/hiromi/src/emo2/1203/` 配下に配置する。
- `iclr2027_submitted/` および `post_iclr/` は完全に読み取り専用の参照元とし、`u0_model.py`, `u0_stats.py`, `u0_protection.py`, `prompts.py` 等はコピーせず `import` で再利用する。
- `AGENTS.md §1.7` に従い、GPU は勝手に使用せず、CPU で完結する共通基盤・フェーズ B 再集計（B1, B4, B5, B6, B7）・フェーズ A コア実装・§7 の CPU テスト一式を完遂し、GPU 実験（B2・B3）は dry-run / 本番実行コマンドを提示する。

## 2. 構成

- `1203/src/followup_core/`：`paths.py`, `readout.py`, `freegen.py`, `hooks.py`, `sites.py`, `stats.py`, `sign.py`, `runner.py`
- `1203/b_measurement/`：
  - CPU 完結＆実行済み：B1（平坦化定量化・図 1）、B4（位置×層感度地図・図 2）、B5（閾値較正事例・図 4）、B6（推奨チェックリスト表 1）、B7（要約メモ訂正版）
  - GPU 実行準備済み：B2（単一トークン vs 81 候補同時尤度 G8 再評価）、B3（後方経路検証・図 3）、設定 `configs/b2_b3_models.yaml`
- `1203/a_shared_subspace/`：`scripts/fit_subspace.py`（A1-fit PCA/Ridge/DAS・A1-align Procrustes・C1 Self 固有成分・Discovery 専用分離強制）、`scripts/run_transfer.py`（事前登録 SHA-256 照合・仮説判定・主角）、`scripts/build_emobank_192b.py`（独立性監査）、`prompts_variants.py`（1〜7 尺度・言葉回答）、`prereg/a_prereg_template.yaml`
- `1203/c_selective/`・`1203/data/emobank_192b/`：配置ディレクトリ整備
- `1203/tests/test_followup_core.py`：実装計画書 §7 の全 CPU 検査項目
