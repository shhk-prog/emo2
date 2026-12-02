# タスクリスト：心理的ガードレール特許の簡易実験（patent_simple）

作成日：2026-12-02  
作業範囲：`tokkyo/` 配下のみ（リポジトリ内の他コードは変更しない）

## 段階1：基盤・設定・コアロジック・テスト・dry-run（CPU・承認不要）
- [x] 既存コード・設定・データ構造の調査
- [x] `tokkyo/docs/patent_guardrail_simple/` の3文書および `tokkyo/docs/decision_log.md` の作成
- [x] `tokkyo/configs/patent_simple.yaml` および `tokkyo/configs/patent_simple_judge_rubric_v1.md` の作成
- [x] `tokkyo/src/affective_empathy_eval/guardrail.py` の実装（純粋関数群）
- [x] `tokkyo/scripts/patent_simple/`（`e0`〜`e7` + 共通ヘルパー）の実装
- [x] `tokkyo/tests/test_guardrail.py` の実装
- [x] `pytest`・`ruff check`・`ruff format --check` の実行
- [x] `e0`〜`e7` の `--dry-run` 通し実行の確認
- [x] `walkthrough.md` への記録

## 段階2：E0 評価用入力セットの作成（CPU・外部データDL承認後）
- [x] 外部データ（EmpatheticDialogues, Dolly）ダウンロードの承認取得
- [x] `e0_build_inputs.py` の本番実行・ハッシュ記録・README作成

## 段階3：E1 方向・部分空間の作成（GPU・要承認）
- [x] 実行コマンド・見込み時間・出力先の提示と承認取得
- [x] `e1_extract_directions.py` の実行・AIPsy健全性チェック記録

## 段階4：E2 パイロット生成（GPU・要承認）
- [ ] 30件パイロット実行の承認取得・実行
- [ ] SAE出現率の確認と `system_prompt` 確定

## 段階5：E2 本番生成・E3 外部VAD推定器（GPU・要承認）
- [ ] `e2_generate.py` 本番実行
- [ ] `e3_train_vad.py` 実行

## 段階6：E4 ラベル付け（判定用LLM・人手確認）
- [ ] 判定用LLM（backend / model）の決定・設定反映
- [ ] `e4_label.py` 実行・人手確認用CSV（100件）の提出と一致度 κ 算出

## 段階7：E5 閾値の決定と凍結（CPU・凍結前確認）
- [ ] 探索用データでの層・閾値算出結果の報告と承認
- [ ] `calibration.frozen: true` とハッシュ記録

## 段階8〜10：E6 制御適用・E7 確証用データ解析（CPU、ablateのみGPU要承認）
- [ ] `e6_control.py`（C-none / C-filter / C-rerank、任意で C-ablate）実行
- [ ] `e7_analyze.py` 実行（表A・表B・2×2表・入出力例・summary.md）
- [ ] 最終チェックリスト確認・`walkthrough.md` 更新
