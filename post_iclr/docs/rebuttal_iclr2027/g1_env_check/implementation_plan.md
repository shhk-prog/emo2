# implementation_plan: G1 環境差検証

## 変更
- `scripts/rebuttal/g1_common.py`: `parse_stimulus_ids`（重複はエラー）、`select_stimuli`（元データの順序・内容のまま、欠損・元データ重複はエラー）、`collect_runtime_environment`（ホスト・torch/CUDA/cuDNN・GPU UUID/PCI バス・ドライバ。GPU 計算なし）。
- `scripts/rebuttal/g1_rescore_behavioral.py`: `--stimulus-ids` / `--stimulus-ids-file`（`--limit` と併用不可）。部分集合は run の出力ディレクトリに `stimuli_subset.csv` として書き、読み戻して一致を確認してから `evaluate_aipsy_stimuli` に渡す。`dataset_hash` は元データ全体のまま。`model_info.json` に `stimulus_subset`・`runtime_environment`・`attn_implementation` を追加。
- `scripts/rebuttal/g1_select_env_check_ids.py`、`configs/rebuttal_g1_env_check_ids.txt`（40 刺激、sha256 固定）、`scripts/rebuttal/g1_env_compare.py`。
- `tests/test_rebuttal_g1.py`: 追記のみ。

## 実行コマンド（承認済みの内容。実行先の GPU は未確定）
```bash
CUDA_VISIBLE_DEVICES=<物理 GPU> .venv/bin/python scripts/rebuttal/g1_rescore_behavioral.py \
  --model qwen_base --device cuda:0 \
  --stimulus-ids-file configs/rebuttal_g1_env_check_ids.txt \
  --run-id g1_env_qwen_base_<host>_001
.venv/bin/python scripts/rebuttal/g1_env_compare.py \
  --check-run results/rebuttal/g1_scoring/g1_env_qwen_base_<host>_001 --run-id g1_env_compare_001
```
