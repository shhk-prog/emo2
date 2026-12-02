# Integration Test Instructions: G2〜G5

統合の境界は、各実験の CLI(`main()`)と U0 の共通モジュール、および既存ライブラリ(読み取り・呼び出しのみ)の間。すべて CPU・合成エンジンで検証し、GPU は使わない。

## 実行

```bash
source .venv/bin/activate
python -m pytest -q tests/test_u0_*.py tests/test_g2_positive_control.py tests/test_g3_independent_gate.py tests/test_g4_free_generation.py tests/test_g5_e4_redesign.py
python -m pytest -q          # 全体(回帰)
```

期待: 新規 288 件合格、全体 629 passed、3 deselected。

## 境界のテスト(各実験の cpu_test の CLI、`tests/test_g*.py`)

- CLI の通し実行: `manifest.start.json` → `manifest.json`、`run_state`、保護の前後比較(変化なし)。
- 拒否の経路: 未確定の必須設定、`--approval-ref` なし、srun の外 → 終了コード 3、出力先は作られない。
- G3 production の confirmation: `g2_verdict.json` の検証と `g2_additional_approval` の照合が通るまで拒否。
- 保護: 既存の結果ディレクトリ、V1 キャッシュ、demo/cache が変化しない。

## 実機(未実施)

実機のモデルの経路(`u0_model.HFEngine`)は、このリポジトリのどのテストでも実行していない。最初の dry-run(承認と srun が必要)が初の検証になる。CPU テストの合格を、実機の検証としては扱わない。
