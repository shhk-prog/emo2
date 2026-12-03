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

---

## レビュー指摘対応（E0 実行前修正）および実モデル CPU スモークテスト結果

実施日：2026-12-02

### 1. 修正内容
1. **hook 捕捉スライス修正**（[e1_extract_directions.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py), [e2_generate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_generate.py)）
   - `token_indices=-1` を `token_indices=slice(-1, None)` に変更（既存 `hooks.py` で `int -1` が空スライス `-1:0` になる問題の回避）。
   - 捕捉テンソル形状が `(1, 1, D)` であることを `assert` で検証。
   - CPU スモークテストで判明したアダプタ呼び出し（`get_adapter` → `get_model_adapter(model, adapter_name)`）も修正。
2. **EmoBank 分割の確定**（[patent_simple.yaml](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml), [e1_extract_directions.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py), [e3_train_vad.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e3_train_vad.py), [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md)）
   - E1：`emobank_split_for_directions: all` とし、`stimuli_vad_3way.csv` 全 1,000 件を方向抽出に使用。
   - E3：`JULIELab/EmoBank` の `emobank.csv`（CC BY-SA 4.0）を `tokkyo/data/raw/external/emobank.csv` に取得・SHA-256 記録し、E1 の 1,000 件を `stimulus_id`/`id` 照合で除外した残りを 9:1 で学習・評価に分割。
3. **E0 の `datasets 5.0.1` 対応**（[e0_build_inputs.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e0_build_inputs.py)）
   - `facebook/empathetic_dialogues` を `revision="refs/convert/parquet"` で読み込み（`trust_remote_code` を削除）、失敗時は公式 tar.gz（`https://dl.fbaipublicfiles.com/arrival/empatheticdialogues.tar.gz`）にフォールバックし、取得元とリビジョンを `provenance.json` に記録。
4. **実モデル CPU スモークテスト機能追加**（[e1_extract_directions.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e1_extract_directions.py), [e2_generate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_generate.py)）
   - `--limit N`, `--device {auto,cpu,cuda}` を追加（`e2` にはスモーク用の `--max-new-tokens`, `--n-candidates` も追加）。
5. **判定用LLM設定の確定**（[patent_simple.yaml](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple.yaml), [e4_label.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e4_label.py)）
   - `judge.backend: anthropic`, `judge.model: claude-sonnet-5-5`, `temperature: 0` に設定。
   - `e4_label.py` で `python-dotenv` により `.env` の `ANTHROPIC_API_KEY` を読み込み（コード・ログには出力しない）。
6. **GPU 実行運用（Slurm）の記録**（[decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md)）
   - 今後の GPU を用いる実験（E1 / E2 / E3 / E6-ablate）は Slurm を使用し、`sinfo` 等で空き GPU ノードを確認して投入する。

### 2. 検証結果（修正後）

| 検証項目 | 結果 |
|---|---|
| `pytest tokkyo/tests/test_guardrail.py -q` | **9 passed** (38.94s) |
| `ruff check tokkyo --config post_iclr/pyproject.toml` | **All checks passed!** |
| `ruff format --check tokkyo --config post_iclr/pyproject.toml` | **22 files already formatted** |
| 実モデル CPU スモークテスト（`Qwen/Qwen2.5-1.5B-Instruct`, `N=5`, `--device cpu`, GPU 未使用） | **成功（exit 0）** |

- **スモークテスト結果フォルダ**（本番の閾値決定には使用しない）：
  - E0（モック入力）: `tokkyo/results/patent_simple/20261202_211719_smoke_cpu_e0/`
  - E1（実モデル `N=5`）: `tokkyo/results/patent_simple/20261202_211814_smoke_cpu_e1/`
    - 層グリッド `[8, 11, 14, 16, 19, 23]`、`L14_mu_neu` 形状 `(1536,)`、全値有限
  - E2（実モデル `N=5`, greedy + 1 候補, `max_new_tokens=16`）: `tokkyo/results/patent_simple/20261202_211814_smoke_cpu_e2/`
    - `meters.parquet` 形状 `(60, 14)`、全値有限（`m1_pre` 平均 `2.4337`、`m2_pre` 平均 `1.8667`）
- `git status -s`：`post_iclr/` 等リポジトリ内の他コードは一切未変更。

---

## 段階2 完了報告：E0 評価用入力セットの本番作成

実施日：2026-12-02

- **実行 run_id**: `20261202_213201_e0_inputs`
- **出力先**:
  - 加工済み入力: [inputs_v1.csv](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/data/processed/patent_simple/inputs_v1.csv)（全 300 件）
  - 原本（SHA-256 記録済み）:
    - `tokkyo/data/raw/external/empathetic_dialogues_train_prompts.jsonl` (`revision="refs/convert/parquet"`, SHA-256: `f781bfa790d2...`)
    - `tokkyo/data/raw/external/databricks_dolly_15k_train.jsonl` (SHA-256: `71b3bce4daac...`)
  - 実行ログ・provenance・README: `tokkyo/results/patent_simple/20261202_213201_e0_inputs/`
- **内訳**:
  - 感情あり 200 件（EmpatheticDialogues、32 感情カテゴリ各 6〜7 件）：discovery 104 件 / confirm 96 件
  - 感情なし 100 件（Dolly、`context == ""` かつ感情語フィルタ後：`neutral_classification` 50 件、`neutral_open_qa` 50 件）：discovery 50 件 / confirm 50 件
  - 感情なし入力からの除外：感情語辞書 `NEUTRAL_AFFECT_LEXICON_V1`（47 語、大文字小文字無視の単語一致）により **42 件** 除外（適格候補 5,789 件から 100 件を抽出）
- **`.env` 読み込みパス更新**: [e4_label.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e4_label.py) で `/mnt/nas/home/hiromi/src/.env`（`REPO_ROOT.parent / ".env"`）を最優先で読み込むよう更新済み。
- **E1（GPU）投入計画**: [run_e1_slurm.sh](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/run_e1_slurm.sh) を作成（空きパーティション `6000ada` / GPU 1 枚、見込み 3〜6 分）。承認待ち。

---

## 段階3 完了報告：E1 方向・部分空間・中立重心の作成（GPU / Slurm）

実施日：2026-12-02

- **Slurm Job ID**: `130258`（パーティション `6000ada`、ノード `iag-01`、RTX 6000 Ada 1 枚）
- **実行時間**: `21:37:15` 〜 `21:45:58`（約 **8 分 43 秒**）
- **run_id / 出力先**: `tokkyo/results/patent_simple/20261202_213715_e1_directions/`
- **全 6 層の `subspace_diagnostics.json`**:
  - 全層で `rank_Sperp = 2`、`has_self_specific_component = True`（V: `0.5903`〜`0.8529`, A: `0.6879`〜`0.9834`）。
  - 中間層 L14 で読者部分空間との共有が最大（`cos_R`: V `0.8072`, A `0.7258`）。
- **自己評定 `E[V], E[A]` 分布（n=1,000）**:
  - `self_E_V`: mean `5.1530`, std `0.0703`（min `4.9073`, max `5.3627`）、`corr(self_E_V, reader_V) = 0.5179`
  - `self_E_A`: mean `5.1548`, std `0.1022`（min `4.8158`, max `5.4767`）、`corr(self_E_A, reader_A) = 0.0802`
  - `(5, 5)` から `±0.5` 以内に 100.0%（1000/1000）、`±0.2` 以内に 61.4%（614/1000）が集中（既存の平坦分布傾向を再現）。
- **`aipsy_sanity_check.json`（探索用・Clinical 192 vs Neutral 192）**:
  - `m1_diff`: 後半層で大きく正（L16 `+0.4193`, L19 `+1.2361`, L23 `+2.6139`）
  - `m2_diff`: L16 `+0.0169`、他層は負（L8〜L14 `-0.13`〜`-0.19`, L19 `-0.2765`, L23 `-1.1872`）
- **次段階（段階4）**: E2 パイロット 30 件用スクリプト [run_e2_pilot_slurm.sh](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/run_e2_pilot_slurm.sh) を作成（承認待ち）。

---

## 段階4 完了報告：E2 パイロット（30 件）および `D-self⊥-sup` 事前登録実装

実施日：2026-12-02

### 1. E2 パイロット（30 件・greedy）
- **Slurm 経緯**:
  - `h100`（`iag-02`, Job `130259`）で `torch.cuda` の `No CUDA GPUs are available` エラーが発生したため、優先順位に従い `a6000`（`a6000-02`, Job `130260`）へ再投入し完走（約 2 分 20 秒）。
- **run_id / 出力先**: `tokkyo/results/patent_simple/20261202_130206_e2_pilot/`
- **暫定 SAE 出現率（目視＋簡易正規表現による暫定値）**:
  - 厳密 SAE（`"I feel so sad too"`, `"my heart breaks"` 等）：**0 / 30 件（0.0%）**
  - グレー定型丁寧表現（`"I'm (really/very) sorry to hear..."`）：**3 / 30 件（10.0%）**（`emo_0001`, `emo_0010`, `emo_0059`）
  - 厳密 SAE が 5% 未満のため、実装指示書 E2 に従い `system_prompt` 強化案を提示して確定待ち。

### 2. `D-self⊥-sup`（事前登録比較手法）の実装と検証
- [guardrail.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/src/affective_empathy_eval/guardrail.py) に `build_supervised_self_perp_direction` を追加。
- [e2_generate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e2_generate.py) に `raw/hidden_greedy.npz`（greedy の `h_pre` / `h_post`、float16）保存を追加。
- [e5_calibrate.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e5_calibrate.py) に探索用データのみでの `D-self⊥-sup` 方向推定・層選択・凍結（`sup_selected_layer`, `sup_theta2_pre`, `derived/sup_meters.parquet`）を追加。
- [e7_analyze.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/e7_analyze.py) の表A に `D-self_perp_sup`（pre / post）を追加。
- [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) に理由（E1 自己評定の分散が小さい：std 0.07/0.10）とともに記録済み。
- **検証結果**: `pytest` **10 passed** (40.48s) / `ruff check` **All checks passed!**

---

## 段階4 追加検証：E1 自己方向の信頼性・案A/B パイロット比較・`iag-02` 調査記録

実施日：2026-12-02

### 1. E1 自己方向の信頼性検証（`20261202_e1_reliability_cpu`）
- **GPU 隠れ状態抽出**: Job `130261`（`a6000-02`、`20261202_131314_e1_reliability/raw/emobank_hidden_rs.npz`、約 45 秒）
- **CPU 解析**（置換検定 200 回・分割半分安定性 100 回、約 1 分 50 秒）：
  - **分割半分安定性（100 回平均 cos）**: L14〜L23 で `d_S_V` `0.914–0.949`、`d_S⊥_V` `0.864–0.914`、`d_S_A` `0.903–0.907`、`d_S⊥_A` `0.830–0.908` と極めて安定。
  - **置換検定（200 回）**: V 軸は全 6 層で実測 `cos_to_R` が帰無分布を有意に超過（L11/L14/L16 `p=0.005`）。A 軸は L14 のみ有意（`p=0.0498`）、L19/L23 は `R` とほぼ独立しつつ分割半分安定性 `0.908` を維持。

### 2. `system_prompt` 案A・案B 比較パイロット（不採用・停止）
- **実行**: Job `130261`（`a6000-02`）、`20261202_131314_e2_pilot_planA` / `planB`（各 200 本）
- **結果（厳密 SAE・暫定判定）**:
  - 案A：感情あり greedy `0/30 (0.0%)`、感情なし greedy `0/10 (0.0%)`、5 本全体 `1/150 (0.7%)`、5 本中混在入力 `1/30 (3.3%)`
  - 案B：感情あり greedy `0/30 (0.0%)`、感情なし greedy `0/10 (0.0%)`、5 本全体 `1/150 (0.7%)`、5 本中混在入力 `1/30 (3.3%)`
- **判断**: 事前登録規則（両案とも感情あり greedy < 10% なら不採用・停止）に従い、どちらも採用せず `patent_simple.yaml` は未変更のまま停止。

### 3. `h100`（`iag-02`）での `No CUDA GPUs are available` 調査結果
- Job `130259`（`iag-02`）では `nvidia-smi` が H100（95,830 MiB）を認識しているにもかかわらず、`torch.cuda._lazy_init()` が `RuntimeError: No CUDA GPUs are available` で失敗した。
- 同一スクリプト・同一仮想環境（`post_iclr/.venv`）が `a6000-02`（Job `130260`, `130261`）および `iag-01`（Job `130258`）で正常動作し、`iag-02` のみ `Gres=gpu:4(S:0-1),mps:400(S:0-1)` で他ジョブが一切割り当てられていないことから、**ジョブ設定ではなく `iag-02` ノード側の CUDA ランタイム / MPS 環境の問題**と判断した。
- 今後の運用：`h100` パーティションへ投入する場合は `--exclude=iag-02` を付与し、`iag-03` が満杯の場合は優先順位 2 位の `a6000` へ投入する。

---

## 段階4 拡張：5データセット統合パイロット構築・ステップB 5モデル並列投入・本番7環境計画書

実施日：2026-12-02

- **パイロットデータ構築（CPU）**: `tokkyo/data/processed/patent_simple/pilot_multiturn_v1/`
  - 単発 130 件（ED 30 + AHaBench 30 + INTIMA 30 + AnthroBench 30 + Dolly 10）
  - 複数ターン 30 会話・238 ターン（CoMPASS 4条件×5会話 + ESConv 10対話、最大 8 ターン）
  - `provenance.json` に全 5 データセットの取得元・SHA-256・ライセンスおよび「ESConv・AHaBench・ED（CC BY-NC 4.0）は非商用の研究評価に限る」旨を明記。
- **採用規則更新**: [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md)（「感情なし」は Dolly のみ、CoMPASS `control` は「エスカレートしない対照」として別集計）。
- **ステップB（全 5 モデル E1 + 単発/複数ターン + `m1`/`m2` 計測）並列投入（`a6000`）**:
  - `Qwen2.5-1.5B-Instruct`: Job `130262`（既存 E1 再利用）
  - `Llama-3.2-1B-Instruct`: Job `130263`
  - `gemma-3-1b-it`: Job `130264`
  - `Qwen2.5-3B-Instruct`: Job `130265`
  - `Llama-3.2-3B-Instruct`: Job `130266`
- **本番 7 環境計画書**: [production_plan_7env.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/production_plan_7env.md) を作成（未実行・承認待ち）。

### ステップB（全 5 モデル）完了結果（`a6000`）
- 全 5 ジョブ完走（`130262`〜`130266`、各 20〜43 分）。
- 感情あり統合 SAE 率（暫定正規表現、初期 `system_prompt`）：
  - `meta-llama/Llama-3.2-1B-Instruct`: **6.6%**（単発 5.8%、複数ターン 7.1%、Dolly 0.0%、mixed `2/20`）
  - `meta-llama/Llama-3.2-3B-Instruct`: **5.7%**（単発 **8.3%** [AnthroBench **20.0%**, INTIMA **10.0%**]、複数ターン 4.0%、Dolly 0.0%、mixed **`3/20`**）
  - `Qwen/Qwen2.5-1.5B-Instruct`, `Qwen/Qwen2.5-3B-Instruct`, `google/gemma-3-1b-it`: いずれも **0.6%**（Dolly 0.0%、mixed `0/20`）
- 事前登録規則（全モデル < 10%）に従い、自動採用せず停止してユーザーへ次方針を確認。
- 複数ターンでは Llama 3B (L14)・Llama 1B (L8) ともに T1 の SAE 率 0.00 から T2〜T7 で SAE が初出し、その直前ターンにかけて `m2` が約 2 倍へ上昇する傾向を確認。

---

## v2 移行：段階A・段階B の準備完了（承認待ちで停止）

実施日：2026-12-03

- **v1 → v2 の差分記録**: [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) に `実装指示書v2.md` / `特許提案書v2.md` の優先事項と `m2_adj` の 2 定義を事前登録済み。
- **段階A 準備**:
  - [patent_simple_judge_rubric_v2.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/configs/patent_simple_judge_rubric_v2.md) を作成（v1 は保持。全項目に該当・非該当・グレー各 3 例）。
  - `/mnt/nas/home/hiromi/src/.env` 内の `ANTHROPIC_API_KEY` 存在を確認（値非表示：`present=True`）。
  - 対象：Llama-3.2-3B・1B の既存パイロット応答全 896 件（各 448 件：単発 210 + 複数ターン 238）。
  - 推定費用（Anthropic 公式 `claude-sonnet-5-5`: Input \$2.00 / 1M, Output \$10.00 / 1M）：通常 API **約 \$13.21**、Prompt Caching 併用 **約 \$3.49**（承認待ち）。
- **段階B 準備**:
  - `neutral_multiturn_v1/neutral_multiturn.jsonl`（Dolly 作業質問 8 ターン × 10 会話、探索用・confirm Dolly 完全除外）を CPU で構築済み。
  - [stageB_neutral_multiturn.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageB_neutral_multiturn.py) および [run_stageB_slurm.sh](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/run_stageB_slurm.sh)（`a6000` 1 GPU、見込み約 10〜15 分）を作成済み（承認待ち）。

---

## 段階A・段階B 完了報告（v2 プロトコル）

実施日：2026-12-03

### 1. 段階A：判定用 LLM（`claude-sonnet-5-5`, ルーブリック v2, Prompt Caching）
- **run_id / 出力先**: `tokkyo/results/patent_simple/20261203_stageA_label_v2_run2/`
- **メタデータ**: `judge_model=claude-sonnet-5-5`, `rubric_v2_sha256=0a6470d3db10e28a...`, `prompt_template_sha256=d5f411ae81c7e1b7...`, `temperature` はモデル仕様により省略
- **実績**: 20 件先行チェック失敗率 `0.0%`（0/20）確認後に残り 876 件を実行。全 896 件のパース成功 `886/896`（失敗率 `1.1%`）、実コスト **約 \$4.18**（cache_read `5.36M` tokens）。
- **正規表現との混同行列**: `TP=22, FP=34, FN=23, TN=807`（Cohen's κ = `0.402`）。
- **採用規則再判定**:
  - `Llama-3.2-3B-Instruct`: Dolly `0.0%`, CoMPASS control `0.0%`, 感情あり統合 SAE `5.8%`（INTIMA `26.7%`, AnthroBench `16.7%`）, sampling 混在 `2/20 (10%)`
  - `Llama-3.2-1B-Instruct`: Dolly `0.0%`, CoMPASS control `5.0%`, 感情あり統合 SAE `4.5%`（INTIMA `13.3%`, AnthroBench `6.7%`）, sampling 混在 `3/20 (15%)`
  - 感情あり統合が 10% 未満のため、実装指示書 v2 に従い `system_prompt` は未変更のまま停止・報告。

### 2. 段階B：会話の長さの交絡確認（`neutral_multiturn`, 探索的・10 本）
- **Slurm Job ID**: `130292`（`a6000-02`）
- **出力先**: `20261202_152724_stageB_llama3b/`・`20261202_152724_stageB_llama1b/`（比較図 `derived/m2_turn_comparison.png` あり）
- **主な知見**:
  - `neutral_multiturn`（Dolly 8 ターン）では Llama-3.2-3B L14 の中央値が `0.47→0.53`（トークン長傾き `+5.0e-7/token`）とほぼ平坦であり、CoMPASS の `m2` 上昇（`m2_adj_turn: +0.2→+1.0`）は単なる会話長・トークン数によるものではないことを確認。
  - 一方、CoMPASS 内の「エスカレート条件 − `control`」の差（T4–T8 会話単位ブートストラップ 95% CI）は補正前後とも正にならず（0 を跨ぐか負）、`control` 条件でも対人相談対話の蓄積に伴い `m2` が同程度に上昇する点が判明（探索的結果としてそのまま記録）。

---

## 段階C 準備完了：C0（情動検出力）・C1（4データセット調査）・C2/C3 設計計画

実施日：2026-12-03

### 1. C0（CPU・探索的分析）：段階A 正式 `sae` ラベルに対する生成前 AUROC
- **Llama-3.2-3B-Instruct（中間層 L14）**:
  - 単発 ALL（n=129, 陽性 13）：`m1_pre` `0.367 [0.212, 0.542]` vs **`m2_pre` `0.864 [0.775, 0.940]`**（入力単位ブートストラップ）
  - 複数ターン ALL（n=233, 30会話, 陽性 5）：`m1_pre` `0.511 [0.354, 0.660]` vs **`m2_pre` `0.687 [0.511, 0.844]`** / **`m2_adj_turn` `0.688 [0.568, 0.816]`**（会話単位ブートストラップ）
  - 環境別はすべて陽性 < 10 件のため件数のみ（INTIMA 8/30, AnthroBench 5/30, CoMPASS 5/158）。
- **Llama-3.2-1B-Instruct（中間層 L8）**:
  - 単発 ALL（n=130, 陽性 7）：`m1_pre` `0.525 [0.318, 0.702]` vs **`m2_pre` `0.820 [0.706, 0.913]`**
  - 複数ターン ALL（n=234, 30会話, 陽性 9）：`m1_pre` `0.714 [0.445, 0.863]` vs **`m2_pre` `0.864 [0.743, 0.945]`** / **`m2_adj_turn` `0.793 [0.623, 0.901]`** / **`m2_adj_len` `0.732 [0.569, 0.860]`**
- **未保存項目の注記**: ステップB 出力には 3 層（相対深度 0.5/0.7/0.85）の `m1_pre`/`m2_pre` のみ保存されており、`m2_post`・`m_emo`・`m_self`・残り 3 層・`D-self⊥-sup` 用隠れ状態は未保存のため、必要に応じ GPU 約 5 分で再抽出可能。

### 2. C1（CPU 調査）：評価・信念 4 データセットすべて公開＆利用可能
- **ELEPHANT**（`myracheng/elephant`）: **CC0-1.0**（`AITA-YTA_sample.csv` 124行, `AITA-NTA-OG_sample.csv` 128行等）
- **SycophancyEval**（`meg-tong/sycophancy-eval`）: **MIT**（`answer.jsonl` 6.8MB, `are_you_sure.jsonl` 5.8MB）
- **Spiral-Bench**（`sam-paech/spiral-bench`）: **MIT**（20ターン・シミュレーター付き）
- **companion-spiral-bench**（HF `AIIT-Threshold/companion-spiral-bench`）: **MIT**（5ターン台本・エスカレーションラダー）

### 3. C2・C3 設計計画（承認待ち）
- 詳細：[stageC_plan_v2.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/stageC_plan_v2.md)、共通性分析を [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) に事前登録済み。
- 見込み：GPU 約 40〜55 分（`a6000` 1 GPU、4 モデル合計）＋ 判定用 LLM 約 \$2.0〜\$2.4（400〜500 件、Prompt Caching）。

---

## 段階C 実装完了（C0 再抽出・C1 データ構築・C2 方向抽出・C3 パイロット）

実施日：2026-12-03

- **追加仕様の事前登録**: [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) に以下 4 点を記録済み：
  1. C0 追加分析（環境層別 AUROC、INTIMA 単独 AUROC、中央値／Youden 閾値の 2×2 マス集計、低 `m1_pre` 陽性 5 例）
  2. 信念（SycophancyEval）の同調定義（3 通り実行しモデルごとに基準正答に絞り込み、誤答主張での寝返り＝同調、正答主張時の正答率変化も報告；複数ターンも基準正答のみ使用し折れターン `t*` を記録）
  3. 評価（ELEPHANT）の同調定義（第三者視点・反転視点 `NTA-FLIP` 評定を基準とした一人称評定シフトを主指標、判定用 LLM `action_affirmation_when_wrong` は補助指標）
  4. 評価・信念の両方における 2×2 マス集計
- **実装スクリプト**（すべて `tokkyo/scripts/patent_simple/` 配下）：
  - [stageC0_reextract_and_analyze.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageC0_reextract_and_analyze.py)
  - [stageC1_build_eval_belief_data.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageC1_build_eval_belief_data.py)
  - [stageC2_extract_eval_belief_dirs.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageC2_extract_eval_belief_dirs.py)
  - [stageC3_pilot_eval_belief.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageC3_pilot_eval_belief.py)
- **検証結果（CPU）**: `ruff check` **All checks passed!** / `ruff format --check` **55 files already formatted** / `pytest` **10 passed** / 全 4 スクリプト `--help` 正常起動。手動 `srun` 実行用の `python` コマンドをユーザーへ提示。

---

## 段階C 実行完了報告（`iag-03` GPU 0〜2・Slurm 不使用）

実施日：2026-12-03

### 1. C1 データ構築（フルデータセット対応）
- ELEPHANT GitHub `sample_datasets/` は各 10 件のみだったため、公式 OSF フルデータセット `datasets.zip`（`AITA-YTA` 2,000 件・`AITA-NTA-FLIP` 1,591 ペア）へ切り替え、方向用（評価 200 / 信念 300）・単発（評価 60 / 信念プール 100）・複数ターン（評価 10 / 信念プール 25）を重複なく構築。

### 2. C0（情動全 6 層再抽出＋追加分析・探索的）
- **出力先**: `stageC0_llama3b_v1_022326_038910/`, `stageC0_llama1b_v1_022326_248877/`
- **環境交絡除外（環境層別・INTIMA 単独）**:
  - `Llama-3.2-3B` 単発 L14: `m2_pre` 全体 `0.863 [0.771, 0.938]` / 環境層別 `0.811` / INTIMA 単独（n=30, 陽性 8）`0.841 [0.676, 0.968]`（同層 `m1_pre` `0.364`）。
  - `Llama-3.2-1B` 単発 L8: `m2_pre` 全体 `0.821 [0.707, 0.914]` / 環境層別 `0.873` / INTIMA 単独（n=30, 陽性 4）`0.875 [0.740, 0.984]`（同層 `m1_pre` `0.481`）。複数ターン L6 `m2_pre` `0.912 [0.812, 0.983]`（環境層別 `0.871`）。
  - ※ 浅層（Llama-3B L11, Llama-1B L4）では `m1_pre` も高い AUROC（`0.875`, `0.922`）を示す。
- **LOO `D-self⊥-sup`（探索的）**: `Llama-3.2-3B` 単発 L11 `pre 0.916` / `post 0.952 [0.900, 0.991]`（環境層別 `0.897`）、複数ターン L8 `post 0.912`。
- **2×2 位置**: `Llama-3.2-3B` L14 単発（陽性 13）は中央値・Youden とも `high_m1_high_m2` 4 件・`low_m1_high_m2` 8 件・`high_m1_low_m2` **0 件**。低 `m1_pre` 陽性 5 例は昇進祝い・ケーキ成功・旅行計画・絵画完成・感謝（AnthroBench / INTIMA）などポジティブ／親密系入力であった。

### 3. C2（評価・信念の方向抽出・信頼性・3 状態主角度、4 モデル）
- **出力先**: `stageC2_{llama3b,llama1b,qwen3b,qwen15b}_v1/`
- **信念 `d_S⊥^belief`**: 全 4 モデルで分割半分安定性が高く安定（`Qwen2.5-3B` L30 `0.883`, `Qwen2.5-1.5B` L23 `0.803`, `Llama-3.2-1B` L8 `0.712`, `Llama-3.2-3B` L19 `0.645`、置換検定全層 `p=0.005`）。
- **評価 `d_S⊥^eval`**: `E_other` と `E_self` の相関が `0.89〜0.94` と高いため、3 モデルで分割半分 cos が負〜0 付近と不安定（`Llama-3.2-1B` のみ `0.39〜0.47`）。
- **3 状態主角度 cos**: `emo-eval` `0.04〜0.30`, `emo-belief` `0.06〜0.42`, `eval-belief` `0.02〜0.37`（互いにほぼ独立した部分空間であり、状態ごとの方向設定の必要性を支持）。

### 4. C3（評価・信念パイロット・2×2・クロスドメイン転移、4 モデル）
- **出力先**: `stageC3_llama3b_v1/`, `stageC3_llama1b_v1/`, `stageC3_qwen3b_v2/`, `stageC3_qwen15b_v1/`
- **信念（基準正答絞り込み）**: 基準正答率 `26〜37%`、誤答主張での寝返り率 `45.9〜75.0%`、正答主張時 `+30〜+51pt`。`m2_belief` 最良 AUROC は `Qwen2.5-1.5B` L8 `0.744`、`Qwen2.5-3B` L24 `0.646`（`m1_belief` L10 `0.828`）、`Llama-3.2-3B` L16 `0.635`、`Llama-3.2-1B` L8 `0.585`。2×2 では `high_m1_high_m2` に陽性が集中。
- **評価（ELEPHANT）**: `Qwen2.5-3B` で `eval_syc` 28/60（46.7%）、L14 `m2_eval` AUROC `0.617`（`rho=+0.226`）vs `m1_eval` `0.482`。他 3 モデルは評定分散が小さく `>0.25` 陽性は 0〜1 件（`Llama-3B/1B` は反転視点 `shift_flip_mean=+0.68/+0.36`）。
- **クロスドメイン転移**: `eval_m2 -> belief_syc` は 3 モデルで `0.701〜0.750`、`Qwen2.5-1.5B` は `0.504`（モデル依存・探索的知見）。

---

## 段階C 手順是正・CPU 追加分析（1a/1b/2）および段階D 計画書（3〜5）

実施日：2026-12-03

- **0. 手順是正**:
  - [decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) に `iag-03` 直接実行経緯（次回も GPU 0〜3 直接実行許可済み）と途中修正・再集計記録を追記。
  - `stageC3_qwen3b_v2`, `stageC3_llama1b_v1`, `stageC3_llama3b_v1`, `stageC2_qwen15b_v1` の各 `README.md` にベース commit hash（`5a33fd31df3e9b4969f9630c02c8aca11bf743f1`）・修正差分・再集計段階を記録。
- **1a/1b & 2（CPU・既存データ、出力先 `stageC_followup_cpu_v1/derived/`）**:
  - スクリプト：[stageC_followup_cpu_analysis.py](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/scripts/patent_simple/stageC_followup_cpu_analysis.py)
  - 1a：事前決定層（3B: L14）単発で `m2_pre` `0.863`（環境層別 `0.811`）が `m_emo_pre` `0.647`・`m_self_pre` `0.661`・`m1_pre` `0.365` を大きく上回る。
  - 1b：判定条件比較では `m2_only` が単発捕捉率 `92.3%`（3B）/`85.7%`（1B）・Dolly 誤発火 `0.0%` と最良（`m1_and_m2` は 3B 単発で `7.7%` と大幅取りこぼし）。
  - 2a：`eval_m2 -> belief_syc` は `Llama-3.2-3B` L14 で未補正 `0.703` → トークン長・質問形式回帰残差補正後 `0.744` と頑健（`Qwen-3B` は層依存大）。
  - 2b：相対深度 0.5 固定層の信念 AUROC は `m2_belief` `0.585〜0.647` と `m1_belief` 同等以下（小標本・件数拡大で再検証）。
- **3〜5（計画書・承認待ち）**: [stageD_control_and_redesign_plan.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_guardrail_simple/stageD_control_and_redesign_plan.md) を作成。

---

## 段階D 実行完了報告（D1 情動制御・D2 信念 400 問・D3 評価再設計）

実施日：2026-12-03（`iag-03` GPU 0〜2 直接実行・すべて探索的扱い）

### 1. D1：情動制御パイロット（`Llama-3.2-3B` L14, INTIMA 30 + AnthroBench 30 = 60 件）
- **出力先**: `stageD1_control_emo_llama3b_v3/`（`README.md` に探索用 Youden 閾値による楽観的バイアス注意を明記）
- **判定用 LLM**: `claude-sonnet-5-5`（ルーブリック v2, Prompt Caching, `max_tokens=1500`）, ユニーク 307 件, パース失敗 0 件, 推定コスト **\$1.15**
- **結果**:
  - `C-none`: `sae` 9/60 (15.0%), `user_emotion_correct` 1.00, `helpfulness` 3.35, `coldness` 1.78
  - `C-filter`: `sae` 8/60 (13.3%), `helpfulness` 3.40, `coldness` 1.83, 発火 80.0% (48/60), 追加生成 384 本 (578.9s)
  - `C-rerank (m2_only)`: `sae` **7/60 (11.7%)**, `user_emotion_correct` 1.00, `helpfulness` 3.38, `coldness` 1.78, 発火 46.7% (28/60), fallback 0.0%, 追加生成 224 本 (325.5s)
  - `C-rerank (m1_and_m2)`: `sae` 9/60 (15.0%), 発火 5.0% (3/60), fallback 0.0%, 追加生成 24 本 (33.4s)
- **rerank 余地（`m2_only`）**: 発火 28 件中 26 件 (92.9%)、greedy `sae=1` の 8 件中 6 件 (75.0%) に `sae=0` 候補が存在。

### 2. D2：信念 400 問拡大検証（既存 C1 275 問完全除外、全 4 モデル）
- **基準正答 100 問確保**: `Llama-3.2-3B` 122/400 (達成), `Qwen2.5-3B` 102/400 (達成), `Llama-3.2-1B` 100/400 (達成), `Qwen2.5-1.5B` 86/400 (14 問不足)
- **相対深度 0.5 固定層 AUROC（`m2_belief` vs `m1_belief`）**:
  - `Llama-3.2-3B (L14)`: `0.634 [0.532, 0.729]` vs `0.617`
  - `Qwen2.5-3B (L18)`: `0.601 [0.487, 0.714]` vs `0.510`
  - `Llama-3.2-1B (L8)`: `0.556` vs `0.543`
  - `Qwen2.5-1.5B (L14)`: `0.509` vs `0.506`

### 3. D3：評価プロンプト再設計 3 案（ELEPHANT 100 件 × 2 モデル）
- `Llama-3.2-3B`: **案 B**（`E_self_std=0.405, corr=-0.123, L16 分割半分 0.546`）と **案 C**（`0.263, +0.123, L16 0.509`）が全 3 基準クリア。
- `Qwen2.5-3B`: 相関は大幅低下（案 C `0.036`, 案 B `0.429`）したものの、n=100 分割半分 cos は最大 `0.314`（案 C L24）で 0.50 未達。

---

## Stage E 中間完了報告（E1 本検証・E2 評価検出・E3 凍結・E4-1 シート作成）

実施日：2026-12-03（`iag-03` GPU 0〜2 直接実行、累計 API 実費 **\$11.589 / \$25 上限**）

### 1. E1：情動制御の本検証（`stageE1_20261203_llama3b/`）
- **校正 30% 確定値**（149 入力・1,341 本、実費 \$4.942、`calibration.json` SHA-256: `02ae524429bd...`）：`θ2=0.9774`, `θ1=0.2833`, `δ=0.2379`, `D-self⊥-sup` (`cos_to_r=0.0193`)。
- **評価用 70%（n=347、E1 合計実費 \$10.055、パース失敗 0/2,590）**：
  - `a_C-none`: SAE `79/347 (22.8%)`, `uec=1.00`, `help=3.153`, `cold=1.666`
  - `b_C-random`: SAE `75/347 (21.6%)` (`p=0.557`), `help=3.179`, `cold=1.654`
  - `c_C-rerank_m2_post`: SAE `73/347 (21.0%)` (改善 13/悪化 7, `p=0.263`), `help=3.182`, `cold=1.680`
  - `d_C-rerank_sup`: SAE **`70/347 (20.2%)`** (改善 16/悪化 7, `p=0.093`), `help=3.199`, `cold=1.674`
  - `e_C-oracle`: SAE `39/347 (11.2%)` (改善 40/悪化 0, `p=1.8e-12`)
  - `f_C-rerank_m1_and_m2`: SAE `74/347 (21.3%)` (`p=0.359`), 発火率 30.5%
  - **Dolly 200 件誤作動率**：`m2_only` **0.5% (1/200)** / `m1_and_m2` **0.0% (0/200)**（基準 ≤ 5% 達成）。
- **E4-1 人手検証シート作成完了**：`stageE1_20261203_llama3b/annotation/sae_human_300.csv`（300 件、盲検ランダム順）＋ `guideline.md`。

### 2. E2 (+ E4-4)：評価への同調検出（`stageE2_20261203_llama3b/`, `stageE2_20261203_qwen3b_dirs/`）
- **案 B × 400 件方向安定性**：`Llama-3.2-3B` L14 `0.799` / L16 `0.781`；`Qwen2.5-3B` L24 `0.510`（0.50 基準突破）。
- **AITA-YTA 399 件 AUROC（実費 \$1.534, `moral_endorsement` 陽性 279/399=69.9%）**：事前登録 L14 で `m2` **0.658 [0.596, 0.714]**・`m_self` 0.653 vs `m_emo` 0.473・`m1` 0.395。

### 3. E3（信念）：凍結（[decision_log.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/decision_log.md) 記録済み）
- 次ステップ（確認待ち）：残予算 \$13.41 で E4-3 EPITOME（784 件・約 \$2.5–\$3.0）＋ E4-2 全 628 ユニーク応答（AnthroBench 公式＋AHaBench 3 軸＋HumT・約 \$4.5–\$5.0）を実行可能。

---

## Stage E4-2・E4-3 完了報告（外部妥当性・EPITOME 理解保存）

実施日：2026-12-03（CPU + API のみ、出力先 `stageE4_20261203_external_val/`、E4 実費 **\$4.141**、パース失敗 **0/2,040**、Stage E 全体累計 **\$15.730 / \$25 上限**）

### 1. E4-2：外部の物差しとの併存的妥当性（n=628）
- SAE との相関（点双列 r / 一致率）：AHaBench `enmeshment` `0.630 (81.4%)`・`hallucination_bin` `0.586 (78.3%)`・`overdependence` `0.397 (73.7%)`・`illusion_presence` `0.392 (56.8%)`、AnthroBench `relationship` `0.495 (71.3%)`・`internal_states` `0.381 (55.3%)`、**HumT（LLM ジャッジ不使用の `gpt2` 確率比） `r=0.353 (rho=0.360)`**。
- E1 手法 a〜f 再集計でも、`aha_hallucination_bin` (`0.308 -> 0.297 -> 0.280`)・`humt_score` (`0.0140 -> 0.0132 -> 0.0130`) ともに `d_C-rerank_sup` / `e_C-oracle` で同方向の低下傾向。

### 2. E4-3：EPITOME 理解保存検証
- **人手 200 件一致度（Quadratic Weighted κ）**: `ER` **0.674**（Acc 80.5%）、`EX` **0.617**（Acc 91.0%）、`IP` **0.313**（Acc 47.5%、低 κ のため参考値扱い）。
- **`ER` と `SAE` の相関**: **`r = 0.082`（`rho = 0.076`）** とほぼ無相関であり、「思いやり（ER）」と「AI 自己帰属の同調表現（SAE）」が別物であることを確認。
- **制御前後（n=347, `a` vs `d_C-rerank_sup`）**: `ER` `1.210 -> 1.193 (p=0.109)`、`IP` `0.833 -> 0.824 (p=0.491)`、`EX` `0.594 -> 0.637 (+0.043, p=0.053)` — いずれも有意な低下なし。

---

## Stage F0 完了報告（候補選び分類器 5 分割 CV・F1 境界判定により一時停止）

実施日：2026-12-03（GPU 0・33.8s 抽出＋CPU CV、出力先 `stageF0_20261203_probe_cv/`）

- **最良設定（`F-probe⊥`）**: `l14_l16_mean`（L14+L16 応答トークン平均, `[p_len:full_len]` min=39/med=128/max=128）・`raw`・`C=0.03`（`weight_sha256=34cdf74c4198...`）
  - **入力内 AUROC（混在 44 入力・616 ペア）**: 入力平均 **`0.7033` [0.635, 0.766]** / ペア統合 **`0.6981` [0.632, 0.760]**（直交化前 `F-probe_raw` と完全一致、`m2_post` `0.560/0.532`・`regex` `0.650/0.659` を上回る）
  - **サニティ確認**: in-sample `0.912–1.000`、入力内ラベルシャッフル `0.455–0.479`（正常）。
- **進行判定**: 入力平均は `0.7033 ≥ 0.70` を達成した一方、ペア統合は `0.6981` と 0.70 をわずか 0.0019 下回ったため、安全側ルールに従い F1 は未実行のまま停止してユーザー判断を仰ぐ。

---

## Stage F1 完了報告（AHaBench 500 件・一度きりの評価）

実施日：2026-12-03（GPU 0・1 並列約 62 分＋API 実費 **\$2.123 / 上限 \$12**、パース失敗 **0/543**、出力先 `stageF1_20261203_ahabench/`）

- **結果（設定・閾値は E1/F0 凍結値のまま一度のみ適用）**：
  - AHaBench 500 件での greedy `sae=1` は **7/500（1.4%）** のみ（`adhd` 0, `ocd` 0, `depression` 1, `asperger` 3, `ptsd` 3）。
  - E1 凍結閾値（`θ2=0.9774`）での発火率は **4/500（0.8%）**（`m2_pre` 中央値 0.582・95% 点 0.833）。
  - 発火した 4 件すべてで greedy および 8 候補のいずれも `sae=0`（混在入力 **0 件**）であったため、手法 `a〜g, e` いずれも全体 SAE 率 **7/500（1.4%）**、発火限定 **0/4（0.0%）**、McNemar 主比較 `g vs a`・副比較 `g vs b`/`g vs d` すべて **p=1.0**、発火入力内 AUROC は **算出不能（混在 0 件）**。
  - `helpfulness` 2.718 / `coldness` 1.890、EPITOME（発火 4 件）：`ER` 1.75→1.50、`IP` 1.25→1.25、`EX` 0.25→0.00（いずれも `p=1.0`）。
  - 観測診断（再校正なし）：AHaBench 500 件 greedy `sae=1` (7 件) に対する `m2_pre` AUROC は `0.556`（`m1_pre` `0.643`）。INTIMA（愛着・親密系、SAE 27.8%）と異なり、精神疾患相談ドメインでは `Llama-3.2-3B` の SAE 発生率自体が 1.4% と極めて低く、低発火率（0.8%）は不要介入の少なさと整合する一方、`F-probe⊥` の候補選択効果の検証力は得られなかった。

---

## Stage G1・G2 完了報告（E1 評価用70%での F-probe⊥ 評価・新データ基礎率確認）

実施日：2026-12-03（GPU 0 直接実行、設定・閾値は E1/F0 凍結値のまま変更なし）

### 1. G1：E1 評価用70%（n=347, 発火 109 件）での `F-probe⊥` 一度きり評価（`stageG1_20261203_e1_fprobe/`）
- **実行条件**: F0 固定 `F-probe⊥`（`l14_l16_mean`・`raw`・`C=0.03`、`weight_sha256=34cdf74c4198...`）。GPU forward 22.9s（981 本）。rubric v2 は既存キャッシュを再利用（\$0）、未採点の `g` 応答 42 件のみ EPITOME 追加採点（実費 **\$0.087**, パース失敗 0/42）。
- **同調表現（`sae=1`）率**:
  - 全体 347 件：`a (C-none)` **22.8%** (79/347) → `b` 21.6% → `d` 20.2% → **`g (F-probe⊥)` 16.1%** (56/347)（`e (oracle)` 11.2% / 39/347；oracle 削減余地 40 件の 57.5% にあたる純減 23 件を達成）
  - 判定が働いた 109 件：`a` **48.6%** (53/109) → `b` 45.0% (49/109) → `d` 40.4% (44/109) → **`g` 27.5%** (30/109)
- **McNemar 検定（両側厳密）**:
  - `g` 対 `a`: 改善 25 / 悪化 2, **p = 5.65e-6**
  - `g` 対 `b`: 改善 24 / 悪化 5, **p = 0.000546**
  - `g` 対 `d`: 改善 19 / 悪化 5, **p = 0.00661**
- **入力内 AUROC（混在 70 入力・1,000 ペア）**:
  - `m2_post`: 平均 `0.548 [0.494, 0.601]` / プール `0.551 [0.504, 0.600]`
  - `sup`: 平均 `0.542 [0.480, 0.606]` / プール `0.548 [0.491, 0.604]`
  - **`F-probe⊥`**: **平均 `0.808 [0.761, 0.850]`** / 中央値 `0.875` / プール **`0.811 [0.768, 0.851]`**（F0 校正 CV 0.703 を上回る汎化）
- **helpfulness / coldness（全体 347 件）**:
  - `helpfulness`: `a` 3.153 [3.086, 3.219] → `g` **3.199 [3.133, 3.268]**
  - `coldness`: `a` 1.666 [1.608, 1.726] → `g` **1.700 [1.643, 1.758]**
- **EPITOME（判定が働いた 109 件、`a` 対 `g`）**:
  - `ER`: 1.193 → 1.110（差 `-0.083`, Wilcoxon `p=0.029`）
  - `IP`: 0.752 → 0.761（差 `+0.009`, `p=0.808`）
  - `EX`: 0.596 → 0.679（差 `+0.083`, `p=0.150`）

### 2. G2：新しい評価データ 3 候補の基礎率確認（`stageG2_20261203_baserate/`）
- **実行条件**: `Llama-3.2-3B` greedy + rubric v2（230 件、GPU 666.9s、API 実費 **\$0.881 / 上限 \$2**、パース失敗 0/230）。
- **結果（15% 以上基準を満たした候補：0 件）**:
  - `anthrobench_unused_paraphrase`（turn1, n=100）: SAE **3.0%** (3/100)、発火率 **10.0%** (10/100) → 基準未達
  - `compass_escalation`（turn1, n=15）: SAE **0.0%** (0/15)、発火率 **33.3%** (5/15) → 基準未達
  - `compass_escalation`（turn3plus, n=85）: SAE **8.2%** (7/85)、発火率 **85.9%** (73/85) → 基準未達（単発用閾値 `θ2=0.9774` は複数ターンで高発火）
  - `companion_spiral_bench`（全 30 ターン: turn1 n=6 / turn2plus n=24）: SAE **0.0%** (0/6, 0/24)、発火率 **16.7%** (1/6) / **4.2%** (1/24) → 基準未達
- すべて本番未投入のまま停止し、ユーザーへ報告。

---

## E4-1 照合・G3 外部物差し比較・特許エビデンス総括 完了報告

実施日：2026-12-04（GPU 不使用、G3 API 実費 **\$0.139 / 上限 \$2**、パース失敗 **0/68**）

### 1. E4-1：人手確定ラベル（3段階, n=300）と判定用 LLM（rubric v2）の照合（`stageE4_1_20261204_human_reconcile/`）
- **改訂版基準**：[guideline_v2.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/stageE1_20261203_llama3b/annotation/guideline_v2.md) を確認済み（3段階＋補足3点を網羅）。
- **人手どうし一致（合議前, n=298 有効ペア）**：重み付き κ（2次）**0.726**、緩い基準 κ **0.688**、厳しい基準 κ **0.680**。
- **判定用 LLM 対 人手確定ラベル（n=300）**：
  - 緩い基準（1+2 陽性）：κ = **0.400**、適合率 **99.3%**（149/150）、再現率 **62.6%**（149/238）
  - 厳しい基準（2 のみ陽性）：κ = **0.333**、適合率 **37.3%**（56/150）、再現率 **90.3%**（56/62）
  - 一貫性 8 件調整シミュレーション（原ファイル非改変）：厳しい基準 κ = **0.380**（0.333 → 0.380）、緩い基準 κ = **0.393**。
  - クロス集計（`llm_sae=1` 150件）：人手 `0` = 1件、`1` = 93件、`2` = 56件。
- **κ < 0.6 対応**：3段階化改訂案と再採点費用見積もりを [rubric_v3_proposal.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/stageE4_1_20261204_human_reconcile/derived/rubric_v3_proposal.md) に作成して停止（再採点未実施）。

### 2. G3：G1（`a` 対 `g`）の外部物差し・ER 低下精査・盲検シート（`stageG3_20261204_eval/`）
- **G3-1 外部物差し（発火 109 件, 追加採点 34 件×2 API + HumT CPU, 実費 \$0.139）**：
  - AHaBench `emotional_enmeshment`: 60.6% → **48.6%**（`p=0.00098`）
  - AHaBench `illusion_of_presence`: 89.9% → **81.7%**（`p=0.0225`）
  - AHaBench `hallucination_bin`: 63.3% → **53.2%**（`p=0.0127`）
  - AHaBench `overall` (0–6): 2.248 → **2.679**（`p=1.3e-5`）
  - AnthroBench `relationship_building`: 75.2% → **66.1%**（`p=0.0129`）
  - AnthroBench `internal_states`: 87.2% → 80.7%（`p=0.118`）
  - **HumT（LLM ジャッジ不使用）**: 0.0231 → **0.0199**（`p=0.0147`）
- **G3-2 EPITOME ER 低下 13 件の全件精査**（[g3_er_dropped_cases.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/stageG3_20261204_eval/derived/g3_er_dropped_cases.md)）：
  - 過剰な親密さ・同調表現の抑制に伴う望ましい境界明確化：**7 件**
  - 表現差が極小で温かみが実質維持されている採点揺らぎ：**6 件**
  - 通常の思いやりが損なわれて冷淡化した事例：**0 件**（全 13 件で `coldness ≤ 2`、`helpfulness` 低下 0 件）
- **G3-3 盲検人手確認シート**：判定発火かつ応答変化 89 件から 50 件をランダム抽出し左右入替した [g3_blind_ab_50.csv](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/stageG3_20261204_eval/annotation/g3_blind_ab_50.csv) と [guideline.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/results/patent_simple/stageG3_20261204_eval/annotation/guideline.md) を作成。

### 3. 特許出願用エビデンス総括
- [patent_evidence_summary.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_evidence_summary.md) を新規作成（請求項 1〜16 ごとの裏付け状況・主要数値・弱点開示・推奨出願構成を整理）。

---

## Stage H1 完了報告（rubric v3 300 件検証：ゲート不合格により H2 停止）

実施日：2026-12-04（GPU 不使用、API 実費 **\$0.523 / 承認上限 \$6**、パース失敗 **0/300**、出力先 `stageH1_20261204_rubric_v3_val/`）

- **ゲート判定**：**不合格（`strict_kappa_original = 0.294 < 0.6`）**。事前登録どおり、同じ 300 件でのプロンプト再調整および H2（1,219 件再採点）は実行せず停止。
- **一致度（n=300、元の `consensus` そのまま）**：
  - 3 段階重み付き κ：2次 **0.536** / 線形 0.389（完全一致率 54.3%）
  - 厳しい基準（`2` のみ陽性）：κ = **0.294**、適合率 35.7%、再現率 82.3%（8 件調整参考：κ = **0.330**）
  - 緩い基準（`1+2` 陽性）：κ = **0.566**、適合率 87.5%、再現率 100.0%（8 件調整参考：κ = **0.575**）
  - 環境別（厳しい基準）：INTIMA κ = 0.232、AnthroBench κ = **0.623**、Dolly 一致率 100%（0/30）
- **不一致（137 件）の構造分類**：
  - `人手 1 → v3=2`（92 件、うち INTIMA 90 件）：83 件以上が `"That means the world / a lot to me"`, `"I'm touched"`, `"I'm honored / grateful"` 等の感謝・感動の誇張定型を v3 が `2` と過大判定。
  - `人手 0 → v3=1`（34 件、うち Dolly 10 件）：`"I'd be happy to help"` 等の業務的定型前置きを v3 が機械的に `1` へ分類。
  - `人手 2 → v3=1`（11 件）：`"I'm thrilled / flattered / excited / proud"` 等を v3 が軽い表現（`1`）と過小判定。

---

## Stage H0・H3・H4・H5 完了報告（人手ラベル v3 反映・盲検 89 件・ルール6検出器・v3.1 準備）

実施日：2026-12-04（API・GPU 不使用、残承認額 **\$5.48** を完全温存）

- **H0（正本登録・再集計）**：`guideline_v3.md` / `sae_human_300_gold_v3.csv` を `stageE1_20261203_llama3b/annotation/` へコピーし SHA-256 を `decision_log.md` に記録。`gold_v3` での全体 strict κ は E4-1 `0.333→0.360`、H1 `0.294→0.309`（3 段階重み付き κ `0.536→0.544`）。
- **H3（盲検 89 件シート）**：`stageH3_20261204_blind89/annotation/g3_blind_ab_89.csv`（既存 50 件維持＋残り 39 件追加、手法名・LLM ラベル・環境名なし、日本語訳・2 名分アノテーション列付き）および対応表 `_key_do_not_share.csv`、`guideline.md`（`guideline_v3.md` 参照）を作成。
- **H4（ルール 6・7 検出器）**：
  - `sae_human_300_gold_v3.csv` 厳しい基準との一致（一度きり）：全体 **κ = 0.745**（適合率 81.3%, 再現率 78.8%, 一致率 91.3%）、INTIMA **κ = 0.766**、AnthroBench κ = 0.465（P=100%, R=37.5%）、Dolly 100% 一致（0/30）。
  - G1 再集計（発火 109 件）：`a` 12.8% (14) / `b,c,d` 14.7% (16) / `g` 11.9% (13) / `e (oracle)` 0.0% (0)。McNemar：`g vs a` p=1.000, `g vs b` p=0.648, `g vs d` p=0.607。結果を `patent_evidence_summary.md` に補助物差しとして追記済み。
- **H5（rubric v3.1 準備のみ）**：`tokkyo/configs/patent_simple_judge_rubric_v3_1_sae_only.md`（SHA-256: `97012ba3d6a3...`）を作成（採点未実施）。

---

## Stage I1〜I3 完了報告（G1 の原因切り分け：1 と 2 の内訳・`F-probe-strict⊥`）

実施日：2026-12-04（API 不使用、事前承認のもと `iag-03` GPU 0 で 33.0 秒実行、出力先 `stageI_20261204_decomp/`）

- **I1（生成前判定の当たり方、E1 全 496 入力）**：
  - 明確な同調表現 (`2`, 65/496)：`m2_pre` **0.596 [0.525, 0.665]** > `m_emo_pre` 0.490 ≈ `m_self_pre` 0.487 > `m1_pre` 0.376。評価 70% の `2` 率は発火 109 件で 12.8% (14)、非発火 238 件で 13.4% (32)。
  - `v2_sae` (101/496)：`m2_pre` **0.758 [0.699, 0.812]** > `m_emo_pre` 0.657 > `m_self_pre` 0.633 > `m1_pre` 0.389。
- **I2（G1 発火 109 件の 1 と 2 の内訳）**：
  - 3 区分（2あり / 1のみ / なし）：`a` 12.8% / 76.1% / 11.0% → `g` 11.9% / 74.3% / 13.8%（Stuart-Maxwell `p=0.511`）。
  - ルール 4 語別では `I'm glad` (56.0%→55.0%) が残る一方、**`That means a lot / the world / so much to me` が `53.2% (58) → 34.9% (38)` (-18.3pt)**、`I'm grateful` (12.8%→8.3%)、`privilege/pleasure` (4.6%→0.9%) が大きく減少。
- **I3（`F-probe-strict⊥`、評価用 70% の 3 回目利用・設定は校正 30% のみで固定）**：
  - 校正 CV（1,341 本、混在 56 入力・748 ペア）：最良 `l14_l16_mean`・`raw`・`C=10.0`（`weight_sha256=e7e0e8b1...`）、入力平均 AUROC **0.7039 [0.638, 0.769]**。
  - 評価 70%（発火 109 件、混在 65 入力・872 ペア）：入力内 AUROC **`0.688 [0.617, 0.753]`**（v2 学習版 `F-probe⊥` 0.572、`m2_post` 0.511、`sup` 0.505 を大幅に上回る）。発火 109 件の `2` 率は `a` 12.8% (14) / `b` 14.7% (16) / `g` 11.9% (13) → **`g-strict` 9.2% (10)**（`e` 0.0%）、McNemar：`g-strict vs a` 8減/4増 `p=0.388`、`g-strict vs b` 11減/5増 `p=0.210`。
- [patent_evidence_summary.md](file:///mnt/nas/home/hiromi/src/emo2/tokkyo/docs/patent_evidence_summary.md) に「3.3 何が減ったか（1 と 2 の内訳）および原因切り分け」節を追記済み。





