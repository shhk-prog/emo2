# Build Instructions: G2〜G5(U0〜U4)

コンパイルや bundle はない(Python の実験スクリプト)。ビルドは「環境が整い、新規コードが import でき、静的検査に通る」ことの確認とする。

## 入力となる成果物

各 Unit の `code-generation-plan`(`construction/<unit>/code-generation/code-generation-plan.md`)、`unit-test-instructions`、`code-summary`(`construction/<unit>/code-generation/code-summary.md`)に従う。対象の Unit は u0-common-foundation、u1-g2-positive-control、u2-g3-independent-evaluation、u3-g4-free-generation、u4-g5-e4-redesign。

## 環境

```bash
cd /mnt/nas/home/hiromi/src/emo2
source .venv/bin/activate        # uv 管理、Python 3.12。グローバル環境に入れない
```

- 新規の依存は追加していない。`pytest-cov` は 2026-11-14 の承認で導入済み(`pyproject.toml`、`uv.lock`)。
- 秘密情報は使わない。`.env` は読まない。

## ビルドの確認

```bash
python -c "import sys; sys.path.insert(0,'scripts/rebuttal'); import u0_runs, u0_gates, u0_config, u0_model, g2_positive_control, g3_independent_gate, g4_free_generation, g5_e4_redesign"
ruff check scripts/rebuttal/u0_*.py scripts/rebuttal/g[2-5]_*.py tests/test_u0_*.py tests/test_g[2-5]_*.py tests/u0_fixtures.py tests/conftest.py
ruff format --check scripts/rebuttal/u0_*.py scripts/rebuttal/g[2-5]_*.py tests/test_u0_*.py tests/test_g[2-5]_*.py tests/u0_fixtures.py tests/conftest.py
```

## 実行前チェック(モデルを読まず、出力先も作らない)

```bash
python scripts/rebuttal/g2_positive_control.py --run-kind dry_run --device cuda:0 --preflight
python scripts/rebuttal/g3_independent_gate.py --phase discovery --run-kind dry_run --device cuda:0 --preflight
python scripts/rebuttal/g4_free_generation.py --run-kind dry_run --device cuda:0 --preflight
python scripts/rebuttal/g5_e4_redesign.py --run-kind dry_run --device cuda:0 --preflight
```

## トラブルシューティング

- `ModuleNotFoundError: u0_*`: `tests/conftest.py` が `scripts/rebuttal` を `sys.path` に入れる。スクリプトを直接動かすときはリポジトリのルートから実行する。
- 終了コード 3: 未確定の必須設定、承認参照なし、srun の外、または `runtime_capability_missing`(`likelihood.py` の `raw_recorder` / `generation_patch` がない)。`--preflight` で原因を確認する。
- 全体の `ruff check scripts/rebuttal` は、既存の別作業のファイル `r8_appendix_supplement_tables.py` の E501 13 件で不合格になる(今回の変更とは無関係)。
