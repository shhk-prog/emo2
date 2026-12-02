# G7・G8 ウォークスルー(2026-11-19 時点)

## 実施したこと
1. **G6 のクローズと P-5 からの逸脱の記録**(`docs/rebuttal_g6_recalibration/preregistration_revision_log.md`、`docs/decision_log.md`)。G7・G8 は別実験で、G6 の判定を置き換えない。
2. **G7 の仕様確定**: `g7_spec.md`(必要性専用の基準 N-0a〜N-3、fit/eval 分離、符号表は G6 と同じ)。`configs/rebuttal_g7.yaml`(spec ハッシュ `2216143cb11e0490c95bb1f478b3ca3fe2fe55761cfd0b34aa58b73d72fd961d` を tests で固定)。
3. **G7 の実装**: `scripts/rebuttal/g7_necessity.py`(行ごとの射影除去のフック `register_row_removal_hook`、`AblationHFEngine`、`AblationSyntheticEngine`、fit/eval 分割、部分空間の推定、評価、統計、run 管理)。共有コード(`u0_model.py`・`u0_synthetic.py`)は変更していない(E1・E2 が SHA-256 を固定しているため)。共有コードの変更は `u0_records.py` の `EXPERIMENT_IDS` への `g7` の追加 1 行のみ。
4. **G7 のテスト**: `tests/test_g7_necessity.py`(設定の固定、分割、λ=0 の恒等性、フックの式、統計・判定ロジック、符号表の不変、Confirmation 非使用、共有ファイルの不変)。
5. **G7 の実モデル CPU 検証**: `evidence/verify_g7_real_cpu.py` と出力 `evidence/verify_g7_real_cpu_output.txt`。
6. **G8 の仕様書と新規データ作成計画**: `g8_spec.md`(評価・GPU 実行は未承認)。

## 実モデル CPU 検証の結果(Qwen2.5-1.5B-Instruct、bf16、CPU。Discovery の先頭 5 ペア。効果量は表示・使用しない)
| 項目 | 結果 |
|---|---|
| (1) λ=0 の恒等性(全 81 候補) | 4 構成すべてで log-lik 差 0.0(ビット一致) |
| (4) 部分空間の階数、ランダム対照の次元 | 全層で階数 2、ランダム対照と同次元 |
| (3) λ=1 が出力を動かす(非退化) | 4 構成すべてで動く |
| (2) フック除去と、numpy で計算した行ごとの置換の差 | single-token 7.9e-3、single-window 0.0、window-token 0.105、window-window 0.408 |

(2) の解釈(**未検証の説明**): 単一層の 2 構成は、差が 0.0〜7.9e-3 で、bf16 の丸めの境界の差とみられる。複数層(窓)の 2 構成は、フックが「上流の除去後の活性」に次の層の除去を適用する(逐次)のに対し、numpy の置換は clean の活性から各層の値を作って置換する(非逐次)ため、差が出るとみられる。G7 の仕様は逐次(フック)で、numpy の置換を基準にはしない。この説明は、追加の実験では確認していない。

## 検証
- 全体の pytest: 944 件合格、1 件スキップ、3 件は既定で除外(slow)。`tests/test_g7_necessity.py` は 20 件合格。`ruff check`・`ruff format --check` は、変更した G7 のコードとテスト、`u0_records.py` で合格。`evidence/verify_g7_real_cpu.py` は、G6 の既存の evidence スクリプトと同じく、パス設定のため E402 が出る(収集対象外)。
- 共有ファイルの SHA-256(E1・E2 の固定値)は不変。

## 未実施・未承認
GPU の dry-run・本番(G7)、G8 の新規データの作成・評価・GPU 実行、Confirmation、Git コミット。
