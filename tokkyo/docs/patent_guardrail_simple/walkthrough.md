# Walkthrough：心理的ガードレール特許の簡易実験（patent_simple）

作成日：2026-12-02  
作業範囲：`tokkyo/` 配下のみ（既存コード `post_iclr/` 等は一切未変更）

---

## 段階1 完了報告：基盤・設定・中核ロジック・全スクリプト・テスト・dry-run 通し検証

### 1. 作成したファイル一覧

- **ドキュメント**
  - [task.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/task.md)
  - [implementation_plan.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/implementation_plan.md)
  - [walkthrough.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/walkthrough.md)
  - [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md)
- **設定・ルーブリック**
  - [patent_simple.yaml](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml)：モデル・層グリッド・生成条件・VAD推定器・判定用LLM（初期値 `null`）・校正パラメータ（初期値 `frozen: false`）・解析設定を一元管理
  - [patent_simple_judge_rubric_v1.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple_judge_rubric_v1.md)：判定用LLM向けルーブリック v1
- **中核計算モジュール（純粋関数）**
  - [guardrail.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/src/affective_empathy_eval/guardrail.py)：部分空間構築（`R`, `S`, `S⊥`, `E`、残差ノルム比 < 10% の記録）、中立重心、メーター算出（`m1`, `m2`, `m_emo`, `m_self`）、2×2 判定、C-rerank、C-filter、AI主語文抽出、Youden 閾値、ブートストラップ CI、Cohen's κ、凍結・判定LLMガード検証
- **実験パイプライン（`e0`〜`e7` + 共通基盤）**
  - [_common.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/_common.py)：既存 `post_iclr/src/affective_empathy_eval` と `tokkyo/src/affective_empathy_eval/guardrail.py` の共存インポート、モデル解決、`run_id` 管理、各結果フォルダの `README.md` 自動生成
  - [e0_build_inputs.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_inputs.py)
  - [e1_extract_directions.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py)
  - [e2_generate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_generate.py)
  - [e3_train_vad.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e3_train_vad.py)
  - [e4_label.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e4_label.py)
  - [e5_calibrate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e5_calibrate.py)
  - [e6_control.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e6_control.py)
  - [e7_analyze.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e7_analyze.py)
- **テスト**
  - [test_guardrail.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/tests/test_guardrail.py)

### 2. 検証結果（仮想環境 `post_iclr/.venv` / Python 3.12.3）

| 検証項目 | コマンド | 結果 |
|---|---|---|
| 単体テスト＋`e0`〜`e7` `--dry-run` 通し検証 | `post_iclr/.venv/bin/python -m pytest tokkyo/tests/test_guardrail.py -q` | **9 passed**（直交性 `< 1e-6`、`R`不変性・`S⊥`単調性、2×2判定、C-rerank許容集合・fallback・非発火、未凍結拒否、judge未設定拒否、`e0`〜`e7` 全成果物生成） |
| Lint チェック | `post_iclr/.venv/bin/python -m ruff check tokkyo --config post_iclr/pyproject.toml` | **All checks passed!** |
| Format チェック | `post_iclr/.venv/bin/python -m ruff format --check tokkyo --config post_iclr/pyproject.toml` | **18 files already formatted** |
| 変更範囲チェック | `git status -s` | `tokkyo/` 配下のみ新規作成・変更なし |

### 3. 次の承認ポイント（段階2：E0 評価用入力セットの作成）

- **実行内容**：HuggingFace `datasets` から `facebook/empathetic_dialogues`（train）および `databricks/databricks-dolly-15k`（train）をダウンロードし、`tokkyo/data/raw/external/` へ原本保存（SHA-256 記録）のうえ、`tokkyo/data/processed/patent_simple/inputs_v1.csv`（感情あり 200 件・感情なし 100 件、50:50 層化分割）を作成する。
- **GPU使用**：なし（CPU のみ）
- **見込み時間**：1〜3 分程度（回線速度に依存）
- **実行コマンド**：
  ```bash
  /mnt/nas/home/hiromi/src/emo2/post_iclr/.venv/bin/python tokkyo/scripts/patent_simple/e0_build_inputs.py --config tokkyo/configs/patent_simple.yaml
  ```
- **出力先**：
  - 原本：`tokkyo/data/raw/external/`
  - 加工済み入力：`tokkyo/data/processed/patent_simple/inputs_v1.csv`
  - 実行ログ・README：`tokkyo/results/patent_simple/<YYYYMMDD_HHMMSS>_e0_inputs/`
