# Unit Test Instructions: U4 G5 E4 再設計

すべて CPU・合成エンジンで動き、GPU もモデルも読まない。

## この Unit のテストの実行

```bash
source .venv/bin/activate
python -m pytest -q tests/test_g5_e4_redesign.py
```

期待: 43 passed。

## 回帰確認

```bash
python -m pytest -q
python -m ruff check scripts/rebuttal/g5_e4_redesign.py tests/test_g5_e4_redesign.py
python -m ruff format --check scripts/rebuttal/g5_e4_redesign.py tests/test_g5_e4_redesign.py
```

期待: 628 passed、3 deselected。ruff は合格。

## カバレッジ

```bash
python -m pytest -q tests/test_g5_e4_redesign.py --cov=scripts/rebuttal/g5_e4_redesign --cov-report=term
```

期待: 80% 以上（測定値 94%）。基準を下げて合格にしない。

## CLI の通し確認（cpu_test）

```bash
python scripts/rebuttal/g5_e4_redesign.py --run-kind cpu_test --run-id <新しい run_id> --output-root scratch/rebuttal_cpu_test
```

期待: `manifest.json` を出して終了コード 0。
