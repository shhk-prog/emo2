# G2〜G8 多モデル本実験 GPU 実行コマンド集（H100 × 2 / `iag-03` 並列用）

作成日: 2026-11-19  
対象モデル: `primary_small` の残り 7 モデル（`llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`, `llama_base`, `gemma_base`, `olmo_base`）＋ G8 独立検証（Stage 1: `qwen_instruct`, Stage 2: `llama_3b_instruct`）  
※ `qwen_instruct` の G2〜G7 は完了済み（`g2_qwen_prod_001`, `g3_disc_prod_001`, `g3_conf_prod_001`, `g4_qwen_prod_001`, `g5_qwen_prod_001`, `g6_qwen_disc_002`, `g7_qwen_prod_001`）。

---

## 0. 共通前提と並列実行ルール（必読）

1. **H100 2 枚並列の起動方法（`iag-03` 固定）**  
   ターミナルを 2 つ開き（**GPU-A** と **GPU-B**）、それぞれで以下を実行して `iag-03` の H100 を 1 枚ずつ確保します。
   ```bash
   srun -p h100 -w iag-03 --gres=gpu:1 --time=06:00:00 --pty bash
   cd /mnt/nas/home/hiromi/src/emo2
   source .venv/bin/activate
   ```
   - `srun` 内の各セッションでは `CUDA_VISIBLE_DEVICES` が 1 枚に割り当てられるため、スクリプト側の引数は**両方とも `--device cuda:0`** のままで構いません。
   - **並列保護対応済み**: `configs/rebuttal_u0.yaml` と `u0_protection.py` を修正済みのため、**2 つの `srun` で異なる `run_id` の実験を同時実行しても保護検査は正常通過します**（完了済み run や `configs/` 等の改変は引き続き厳格に検知）。
2. **`--approval-ref` について**  
   各コマンドの `<REF>` は承認記録の参照文字列（例: `prod-multimodel-20261119`）に置き換えてください。
3. **重要注意: `configs/` を更新する操作は GPU ジョブ非実行時に行うこと**  
   Wave 2 の `build_g3_approval.py --apply` は `configs/rebuttal_multimodel/g3_*.yaml` を書き換えます。`configs/` は U0 の保護対象ルートのため、**必ず並列実行中の GPU ジョブがすべて終了したタイミング**で実行してください。
4. **事前確認（任意・CPU/GPU 共通）**  
   本番前に任意コマンドの末尾に `--preflight` を付けると、モデルを読まずに環境ピン・設定・入力ファイルを検査できます。

---

## 1. 所要時間の目安（1 モデルあたり・H100 NVL 1 枚、`qwen_instruct` 実測基準）

| 実験 | 1 モデル所要時間目安 | 7 モデル直列 | **H100 × 2 並列目安** |
|---|---:|---:|---:|
| **G2** 本番（陽性対照） | 約 25〜40 分 | 約 3.5 時間 | **約 2 時間** |
| **G3 Discovery** 本番 | 約 15〜20 分 | 約 2 時間 | **約 1 時間** |
| **G3 Confirmation** 本番 | 約 60〜80 分 | 約 8 時間 | **約 4 時間** |
| **G4** 本番（自由生成＋固定候補） | 約 10〜15 分 | 約 1.5 時間 | **約 45 分** |
| **G5** 本番（E4 再設計, 729 候補） | 約 15〜30 分 | 約 3 時間 | **約 1.5 時間** |
| **G6 Discovery** 本番（12 構成） | 約 45〜60 分 | 約 6.5 時間 | **約 3.5 時間** |
| **G7** 本番（必要性再設計, 4 構成） | 約 10〜15 分 | 約 1.5 時間 | **約 45 分** |
| **合計（G2〜G7 × 7 モデル）** | — | 約 26 時間 | **約 13〜14 時間** |

※ Llama 1B / OLMo 1B（16 層）は Qwen 1.5B（28 層）よりさらに高速です。

---

## 2. 推奨：最初の 1 回だけ Base + Instruct の疎通確認（dry-run, 約 3 分）

まず Base モデル（`plain` プロンプト）と他 family Instruct（`chat` プロンプト）の実機恒等性（差 0.0）を 1 回ずつ確認します。

**GPU-A（`llama_instruct` G2 dry-run）:**
```bash
python scripts/rebuttal/g2_positive_control.py \
  --config configs/rebuttal_multimodel/g2_llama_instruct.yaml \
  --run-kind dry_run --run-id g2_llama_instruct_dry_001 \
  --approval-ref prod-multimodel-20261119 --device cuda:0 --batch-size 81
```

**GPU-B（`llama_base` G2 + G7 dry-run — Base モデルの `prompt_end` / `pre_A` 恒等性確認）:**
```bash
python scripts/rebuttal/g2_positive_control.py \
  --config configs/rebuttal_multimodel/g2_llama_base.yaml \
  --run-kind dry_run --run-id g2_llama_base_dry_001 \
  --approval-ref prod-multimodel-20261119 --device cuda:0 --batch-size 81

python scripts/rebuttal/g7_necessity.py \
  --config configs/rebuttal_multimodel/g7_llama_base.yaml \
  --run-kind dry_run --run-id g7_llama_base_dry_001 \
  --approval-ref prod-multimodel-20261119 --device cuda:0 --batch-size 81
```
確認ポイント: 出力された `s2_check.json` / `dry_run_check.json` の恒等差が `0.0` であること。

---

## 3. 本実験実行コマンド（Wave 1 〜 Wave 4、H100 × 2 並列）

各 Wave の **GPU-A ブロック**と **GPU-B ブロック**を、2 つの `srun` ターミナルにそのまま貼り付けて同時実行できます（各ブロック内は `&&` で順次実行、失敗時は即停止）。

### Wave 1: G2（陽性対照）＋ G3 Discovery ＋ G4（自由生成）［全 7 モデル］

※ まず依存関係のない G2・G3 Discovery・G4 を全 7 モデル完了させます（所要目安: 約 3.5〜4 時間）。

**GPU-A（4 モデル: `llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_instruct gemma_instruct olmo_instruct qwen_base; do
  python scripts/rebuttal/g2_positive_control.py \
    --config "configs/rebuttal_multimodel/g2_${M}.yaml" \
    --run-kind production --run-id "g2_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g3_independent_gate.py \
    --config "configs/rebuttal_multimodel/g3_${M}.yaml" \
    --phase discovery --run-kind production --run-id "g3_${M}_disc_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g4_free_generation.py \
    --config "configs/rebuttal_multimodel/g4_${M}.yaml" \
    --run-kind production --run-id "g4_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

**GPU-B（3 モデル: `llama_base`, `gemma_base`, `olmo_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_base gemma_base olmo_base; do
  python scripts/rebuttal/g2_positive_control.py \
    --config "configs/rebuttal_multimodel/g2_${M}.yaml" \
    --run-kind production --run-id "g2_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g3_independent_gate.py \
    --config "configs/rebuttal_multimodel/g3_${M}.yaml" \
    --phase discovery --run-kind production --run-id "g3_${M}_disc_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g4_free_generation.py \
    --config "configs/rebuttal_multimodel/g4_${M}.yaml" \
    --run-kind production --run-id "g4_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

---

### Wave 1 → Wave 2 の間（CPU で 5 秒、GPU ジョブが両方終了してから実行！）

完了した 7 モデル分の G2 `g2_verdict.json` と G3 Discovery を照合し、G3 Confirmation 用の `upstream`（`g2_additional_approval` 等）を各 YAML に自動設定します。

```bash
cd /mnt/nas/home/hiromi/src/emo2 && source .venv/bin/activate
REF="prod-multimodel-20261119"
for M in llama_instruct gemma_instruct olmo_instruct qwen_base llama_base gemma_base olmo_base; do
  python scripts/rebuttal/build_g3_approval.py \
    --config "configs/rebuttal_multimodel/g3_${M}.yaml" \
    --discovery-run "results/rebuttal/g3_independent_gate/g3_${M}_disc_001" \
    --g2-verdict "results/rebuttal/g2_positive_control/g2_${M}_prod_001/g2_verdict.json" \
    --g3-run-id "g3_${M}_conf_001" \
    --approval-ref "$REF" --apply || break
done
```

---

### Wave 2: G3 Confirmation（独立 Gate 確認）［全 7 モデル］

※ 所要目安: 約 4 時間（H100 × 2 並列）。

**GPU-A（`llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_instruct gemma_instruct olmo_instruct qwen_base; do
  python scripts/rebuttal/g3_independent_gate.py \
    --config "configs/rebuttal_multimodel/g3_${M}.yaml" \
    --phase confirmation --run-kind production --run-id "g3_${M}_conf_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

**GPU-B（`llama_base`, `gemma_base`, `olmo_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_base gemma_base olmo_base; do
  python scripts/rebuttal/g3_independent_gate.py \
    --config "configs/rebuttal_multimodel/g3_${M}.yaml" \
    --phase confirmation --run-kind production --run-id "g3_${M}_conf_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

---

### Wave 3: G5（E4 再設計）＋ G7（必要性再設計）［全 7 モデル］

※ 所要目安: 約 2〜2.5 時間（H100 × 2 並列）。

**GPU-A（`llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_instruct gemma_instruct olmo_instruct qwen_base; do
  python scripts/rebuttal/g5_e4_redesign.py \
    --config "configs/rebuttal_multimodel/g5_${M}.yaml" \
    --run-kind production --run-id "g5_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g7_necessity.py \
    --config "configs/rebuttal_multimodel/g7_${M}.yaml" \
    --run-kind production --run-id "g7_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

**GPU-B（`llama_base`, `gemma_base`, `olmo_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_base gemma_base olmo_base; do
  python scripts/rebuttal/g5_e4_redesign.py \
    --config "configs/rebuttal_multimodel/g5_${M}.yaml" \
    --run-kind production --run-id "g5_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 && \
  python scripts/rebuttal/g7_necessity.py \
    --config "configs/rebuttal_multimodel/g7_${M}.yaml" \
    --run-kind production --run-id "g7_${M}_prod_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

---

### Wave 4: G6 Discovery（感度再校正 12 構成）［全 7 モデル］→ 通過モデルのみ G6 Confirmation

※ 所要目安: Discovery 約 3.5 時間（H100 × 2 並列）。

**GPU-A（`llama_instruct`, `gemma_instruct`, `olmo_instruct`, `qwen_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_instruct gemma_instruct olmo_instruct qwen_base; do
  python scripts/rebuttal/g6_sensitivity.py \
    --config "configs/rebuttal_multimodel/g6_${M}.yaml" \
    --phase discovery --run-kind production --run-id "g6_${M}_disc_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

**GPU-B（`llama_base`, `gemma_base`, `olmo_base`）:**
```bash
REF="prod-multimodel-20261119"
for M in llama_base gemma_base olmo_base; do
  python scripts/rebuttal/g6_sensitivity.py \
    --config "configs/rebuttal_multimodel/g6_${M}.yaml" \
    --phase discovery --run-kind production --run-id "g6_${M}_disc_001" \
    --approval-ref "$REF" --device cuda:0 --batch-size 81 || break
done
```

**G6 Confirmation（Discovery の `selection.json` で `"selected"` が `null` でなかったモデルのみ実行）:**
```bash
# まず選択結果を確認（CPU）
python -c '
import glob, json
for p in sorted(glob.glob("results/rebuttal/g6_sensitivity/g6_*_disc_001/selection.json")):
    d = json.load(open(p))
    print(p, "-> selected:", d.get("selected"))
'

# selected が非 null だったモデル <M> についてのみ Confirmation を実行（1 モデル約 5 分）
M="<selected_model_key>"
python scripts/rebuttal/g6_sensitivity.py \
  --config "configs/rebuttal_multimodel/g6_${M}.yaml" \
  --phase confirmation --run-kind production --run-id "g6_${M}_conf_001" \
  --discovery-run-dir "results/rebuttal/g6_sensitivity/g6_${M}_disc_001" \
  --approval-ref prod-multimodel-20261119 --device cuda:0 --batch-size 81
```

---

## 4. G8（独立新規 192 ペア検証）の実行手順

G8 は `docs/rebuttal_g7_g8_design/g8_spec.md` §8 に従い、新規データ固定後に GPU 評価を実行します。

### 4.1 新規データの作成・検査・固定（CPU）
1. 著者本人が `g8/data/authoring_sheet.csv` の 192 ペアを記入（`llm_*` 列は空のまま）。
2. 品質・類似度検査（候補閾値 `0.7705`）:
   ```bash
   python scripts/rebuttal/g8_data_tools.py check --pairs g8/data/authoring_sheet.csv \
     --report g8/data/check_report.json
   ```
3. 独立評価者が `g8/data/review_sheet.csv` に確認結果と候補の判定（`distinct` / `duplicate`, `similarity_notes`）を記入。
4. データと 96/96 分割を追記専用で固定:
   ```bash
   python scripts/rebuttal/g8_data_tools.py freeze \
     --pairs g8/data/authoring_sheet.csv \
     --reviews g8/data/review_sheet.csv
   ```

### 4.2 G8 Stage 1（Qwen2.5-1.5B-Instruct）GPU 評価（`srun -p h100 -w iag-03 --gres=gpu:1` 内）
```bash
REF="g8-stage1-20261119"

# 1) dry-run（約 3 分。恒等性・pad_to 検査）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage1.yaml \
  --run-kind dry_run --run-id g8_s1_qwen_dry_001 \
  --approval-ref "$REF" --device cuda:0 --batch-size 81

# 2) Stage 1 Discovery（約 65 分。12 構成感度 + pre_A 4 構成必要性）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage1.yaml \
  --phase discovery --run-kind production --run-id g8_s1_qwen_disc_001 \
  --approval-ref "$REF" --device cuda:0 --batch-size 81

# 3) Stage 1 Confirmation（Discovery で 1 構成が選択された場合のみ。約 15 分）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage1.yaml \
  --phase confirmation --run-kind production --run-id g8_s1_qwen_conf_001 \
  --discovery-run-dir results/rebuttal/g8_independent_eval/g8_s1_qwen_disc_001 \
  --approval-ref "$REF" --device cuda:0 --batch-size 81
```

### 4.3 G8 Stage 2（Llama-3.2-3B-Instruct）GPU 評価（Stage 1 Confirmation で `stage1_gate_passed: true` の場合のみ）
```bash
REF="g8-stage2-20261119"
S1_CONF="results/rebuttal/g8_independent_eval/g8_s1_qwen_conf_001"

# 1) dry-run（チャットテンプレート SHA-256 照合 + 恒等性検査）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage2.yaml \
  --run-kind dry_run --run-id g8_s2_llama3b_dry_001 \
  --approval-ref "$REF" --device cuda:0 --batch-size 81

# 2) Stage 2 Discovery（約 2 時間）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage2.yaml \
  --phase discovery --run-kind production --run-id g8_s2_llama3b_disc_001 \
  --stage1-run-dir "$S1_CONF" \
  --approval-ref "$REF" --device cuda:0 --batch-size 81

# 3) Stage 2 Confirmation（Stage 2 Discovery で 1 構成が選択された場合のみ。約 30 分）
python scripts/rebuttal/g8_independent_eval.py \
  --config configs/rebuttal_g8_eval_stage2.yaml \
  --phase confirmation --run-kind production --run-id g8_s2_llama3b_conf_001 \
  --stage1-run-dir "$S1_CONF" \
  --discovery-run-dir results/rebuttal/g8_independent_eval/g8_s2_llama3b_disc_001 \
  --approval-ref "$REF" --device cuda:0 --batch-size 81
```
