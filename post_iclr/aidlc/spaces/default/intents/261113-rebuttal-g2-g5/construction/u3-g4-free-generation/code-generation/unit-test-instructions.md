# Unit Test Instructions: U3 G4 自由生成

すべて CPU・合成エンジンで動き、GPU もモデルも読まない。

## この Unit のテストの実行

```bash
source .venv/bin/activate
python -m pytest -q tests/test_g4_free_generation.py
```

期待: 41 passed。

## 回帰確認

```bash
python -m pytest -q
python -m ruff check scripts/rebuttal/g4_free_generation.py tests/test_g4_free_generation.py
python -m ruff format --check scripts/rebuttal/g4_free_generation.py tests/test_g4_free_generation.py
```

期待: 628 passed、3 deselected。ruff は合格。

## カバレッジ

```bash
python -m pytest -q tests/test_g4_free_generation.py --cov=scripts/rebuttal/g4_free_generation --cov-report=term
```

期待: 80% 以上（測定値 95%）。基準を下げて合格にしない。

## CLI の通し確認（cpu_test）

```bash
python scripts/rebuttal/g4_free_generation.py --run-kind cpu_test --run-id <新しい run_id> --output-root scratch/rebuttal_cpu_test
```

期待: `manifest.json` を出して終了コード 0。
