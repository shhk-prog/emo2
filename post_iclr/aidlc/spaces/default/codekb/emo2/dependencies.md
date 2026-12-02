# 依存関係

## 外部依存（`pyproject.toml` の下限指定と、`uv.lock` の作業ツリーの版）
| パッケージ | 指定（pyproject） | ロック版 | 備考 |
|---|---|---|---|
| pandas | >=2.0.0 | 3.0.6 | 主要版が大きく動いた |
| pydantic | >=2.0.0 | 2.13.5 | |
| pyyaml | >=6.0 | 6.0.3 | |
| python-dotenv | >=1.0.0 | — | `requirements.txt` には入る |
| openai | >=1.0.0 | 3.16.0 | 使用箇所は未確認 |
| requests | >=2.31.0 | — | |
| scipy | >=1.12.0 | 1.18.1 | |
| scikit-learn | >=1.4.0 | 1.9.1 | |
| statsmodels | >=0.14.0 | 0.15.0 | `requirements.txt` に無い |
| torch | >=2.2.0 | 2.14.0 | |
| transformers | >=4.50.3 | 5.17.0 | |
| accelerate | >=0.29.0 | 1.15.0 | |
| datasets | >=2.0.0 | 5.0.1 | |
| pyarrow | >=14.0.0 | 25.0.1 | |
| matplotlib | >=3.8.0 | 3.11.2 | |
| seaborn | >=0.13.0 | 0.13.2 | |
| POT | >=0.9.0 | 0.9.7.post1 | |
| tqdm | >=4.66.0 | 4.70.1 | `requirements.txt` に無い |
| pytest（dev） | >=8.0.0 | 9.1.1 | |
| pytest-cov（dev） | 追加済み（G2〜G5 の実装時に承認） | — | `docs/rebuttal_g2_g5_implementation/approval_evidence.md` |
| ruff（dev） | >=0.1.0 | 0.16.8 | |

リスク: 全て下限指定で、AGENTS.md 4.1 の「上限・ロック」の要求を完全には満たさない。`requirements.txt` と `pyproject.toml` が二重管理で、ずれている（二つの欠落）。

## 内部の依存（パッケージと Stage）
- Stage スクリプト（`v1`、`v2`、`v3`、`behavioral`）→ `affective_empathy_eval`（`PYTHONPATH` 経由。統合 CLI が注入）
- `scripts/` → `affective_empathy_eval`（集計、スケール検証）
- `scripts/rebuttal/` → `affective_empathy_eval`（`likelihood.py`、`reanalysis.py`、`statistics.py`、`scoring_variants.py`、`interventions.py`、`affect_directions.py` など）と、同じフォルダ内の共通部
  - G2〜G5 → `u0_*.py`（U0 共通基盤。設定、ゲート、run、記録、保護、分割、統計、モデル）
  - G1 の `g1_*.py` → `g1_common.py`（構造検査、環境の記録、GPU 前確認）。`g1_rescore_*` は主解析の採点関数を呼び、`raw_recorder` だけを足す。後処理（`g1_postprocess_*`、`g1_env_compare`）は CPU で記録済みの出力を読む
  - R1〜R8 → `reanalysis.py`、`statistics.py`、`configs/rebuttal_reanalysis.yaml`。`r2b`、`r2c` は `r2_behavioral_coupling.py` の補助関数に依存（`stable_rng`、`eta_squared` は r2/r3、r2/r2b で重複）。`r4` は論文の Table 21 を解析して比較し、`r5` は V2 から PCA-Procrustes を複製している
- `affective_empathy_eval.run` → 各 Stage スクリプト（サブプロセス）
- `geometry.py` と `statistics.py` は、パッケージ内の他モジュールに依存しない（読んだ範囲）
- 詳しい呼び出し関係は [code-structure.md](code-structure.md) を参照

## データと結果の依存（ファイル単位）
- 入力データ: `v1/data/processed/aipsy_4split_all.csv`（G1〜G4 の刺激。192 ペアと 4 split）、`stimuli_vad_3way*.csv`、`v1_e5_semantic_controls.csv`
- V1 キャッシュ（読み取り専用）: `v1/results/cache/qwen_instruct/`（G5 が使う）、`v1/results/cache/{model}/baselines_n192.npz`、`hidden_states_n192.npz`（R4、R5 が使う）
- 結果の参照（読み取り専用）: `behavioral/results/raw/aipsy_4split/behavioral_aipsy_{model}_4split.csv`（R2、R3、G1 が読む）、`v3/results/raw/v3_rq1_results.json`、`v3/results/raw/v3_path_mediation_qwen.json`（R1）、`results/rebuttal/g1_scoring/g1b_qwen_001/v3_gate/qwen/records.csv`（G2 の `reference_records`）
- G3 の Confirmation の入力: `results/rebuttal/g3_independent_gate/g3_disc_prod_001`（Discovery。`selected_config.json`、`selected_arrays.npz`、`split.json` など）、`results/rebuttal/g2_positive_control/g2_qwen_prod_001/g2_verdict.json`（SHA-256 `d71c99fa…` を `g2_additional_approval` に記録）
- 判定ファイル: `v3/results/derived/v3_gate_decision.json`（統合 CLI が読む）
- 欠落: `data/processed/stimuli_matched_clean.csv`（`configs/scale_validation.yaml` が指すが、ファイルが無く、どのコードからも参照されない）
- 論文の入出力:
  - `iclr2027/tables/*.tex`（43 ファイル。論文集計の出力。2026-09-25 の生成）と、日本語版の複製 `iclr2027/ICLR_2027/tables/`（45 ファイル）。後者は、`\input` で読まれる 7 つの表すべてで元の表と内容が違い（日本語版の改訂のコメントと赤字、`\resizebox`）、英語版の本体 `ICLR_2027/iclr2027_conference.tex` もこちらを読む。ほかに、`behavioral_aipsy_coupling_controls.tex`、`v1_e2_standardized_supplement.tex` が追加されている（`scripts/rebuttal/r8_appendix_supplement_tables.py` が生成）。別名のファイルが同じ `\label` を共有するものがあり、同時に `\input` すると参照が曖昧になる。
  - `results/derived/paper_summary/figure_data/*.csv`（R7 の図の入力）、`ICLR_2027/figures/*.pdf`（15 点）

## モデル（外部。Hugging Face）
- primary_small: Qwen2.5-1.5B、Llama-3.2-1B、gemma-3-1b、OLMo-2-0425-1B（Base と Instruct）。revision は `configs/models.yaml` にある。G1〜G5 は revision 必須で解決する（`g1_common.resolve_model_tag`）。G2 は Qwen/Qwen2.5-1.5B-Instruct（revision `989aa798…`、bf16、sdpa）
- scale_validation: Mistral-7B-v0.3（Base と Instruct）。revision あり
- scale_3b、scale_7b: revision が無い（`models.yaml` の `None`）。本番の pinned 規則と緊張する（E3 の前提）
