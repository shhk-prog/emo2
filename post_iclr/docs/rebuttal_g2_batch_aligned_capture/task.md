# タスク一覧: G2 の capture 経路の整合(案 C)

- [x] 原因の切り分け(GPU 保存結果の解析、CPU 診断)→ `evidence/`
- [x] 設計の前提の CPU 試作 → `evidence/aligned_proto.*`
- [x] 実装計画の作成と承認(C-2、`spec.numerics`、再 dry-run の範囲)→ `implementation_plan.md`
- [x] パディング長の診断(mask、position_ids、padding の位置と内容、dtype)→ `evidence/pad_diag.*`
- [x] 実装(`u0_model.py`、`u0_synthetic.py`、`g2_positive_control.py`、config、テスト)
- [x] CPU 検証(全体 642 passed、ruff、カバレッジ、実モデル CPU bf16)→ `evidence/verify_aligned_real_cpu.*`
- [x] 旧実装との比較(CPU の 4 ペア)→ `walkthrough.md`
- [x] 再 dry-run: **iag-03(H100 NVL)に固定**(2026-11-17 のあなたの決定)。`g2_qwen_dry_004` 成功。S2−clean = 0.0 / 0.0、clean 再計算 0.0 / 0.0、τ 実測 0.0。iag-02(`_003`)と H200(`_005`)は実施しない
- [x] 環境差の評価: iag-03 固定のため、環境間の比較は行わない(実行環境を iag-03 の H100 NVL に限定して報告する)
- [x] 実行環境の固定(`experiment.environment_pin`: iag-03 / NVIDIA H100 NVL)の実装と CPU テスト(全体 649 passed)
- [x] 追加 dry-run(別ジョブでの再現性): `_006`(ジョブ 125991)と `_007`(ジョブ 125992)で、全 record がビット一致 → `evidence/reproducibility_006_007.md`
- [x] G-N2 の基準の固定: 候補 A(12 / 0.20 / 0.50)。P1 の GPU 結果を見る前(2026-11-17 承認)
- [x] τ=0.0 の固定(S2 恒等性の数値検証にだけ使う。2026-11-17 承認)
- [x] G2 production `g2_qwen_prod_001`(iag-03、約 37 分)。完了・整合性を確認し、記録を保存 → `g2_production_record.md`。科学的判定は `inconclusive`

GPU 実行、τ の固定、G2 production、Git コミットは対象外。G3・G5 は変更していない。
