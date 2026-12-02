# Unit Test Instructions: U1 G2 陽性対照

すべて CPU・合成エンジンで動き、GPU もモデルも読まない。

## この Unit のテストの実行

```bash
source .venv/bin/activate
python -m pytest -q tests/test_g2_positive_control.py
```

期待: 19 passed。

## 回帰確認

```bash
python -m pytest -q
python -m ruff check scripts/rebuttal/g2_positive_control.py tests/test_g2_positive_control.py
python -m ruff format --check scripts/rebuttal/g2_positive_control.py tests/test_g2_positive_control.py
```

期待: 628 passed、3 deselected。ruff は合格。

## カバレッジ

```bash
python -m pytest -q tests/test_g2_positive_control.py --cov=scripts/rebuttal/g2_positive_control --cov-report=term
```

期待: 80% 以上（測定値 90%）。基準を下げて合格にしない。

## CLI の通し確認（cpu_test）

```bash
python scripts/rebuttal/g2_positive_control.py --run-kind cpu_test --run-id <新しい run_id> --output-root scratch/rebuttal_cpu_test
python scripts/rebuttal/g2_positive_control.py --run-kind dry_run --device cuda:0 --preflight
```

期待: cpu_test は `manifest.json` を出して終了コード 0。preflight は dry_run の必須が `runtime.device` のみで、τ を要求しない。
