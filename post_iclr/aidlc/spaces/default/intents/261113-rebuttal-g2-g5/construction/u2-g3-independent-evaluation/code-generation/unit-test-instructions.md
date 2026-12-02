# Unit Test Instructions: U2 G3 独立 Gate 再評価

すべて CPU・合成エンジンで動き、GPU もモデルも読まない。

## この Unit のテストの実行

```bash
source .venv/bin/activate
python -m pytest -q tests/test_g3_independent_gate.py
```

期待: 39 passed。

## 回帰確認

```bash
python -m pytest -q
python -m ruff check scripts/rebuttal/g3_independent_gate.py tests/test_g3_independent_gate.py
python -m ruff format --check scripts/rebuttal/g3_independent_gate.py tests/test_g3_independent_gate.py
```

期待: 628 passed、3 deselected。ruff は合格。

## カバレッジ

```bash
python -m pytest -q tests/test_g3_independent_gate.py --cov=scripts/rebuttal/g3_independent_gate --cov-report=term
```

期待: 80% 以上（測定値 94%）。基準を下げて合格にしない。

## CLI の通し確認（cpu_test）

```bash
python scripts/rebuttal/g3_independent_gate.py --run-kind cpu_test --run-id <新しい run_id> --output-root scratch/rebuttal_cpu_test
```

（G3 は `--phase discovery` / `--phase confirmation` を付ける。）期待: `manifest.json` を出して終了コード 0。
