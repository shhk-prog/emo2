# Business Overview — emo2（Affective Empathy Evaluation）

## 目的と研究ドメイン

emo2 は、人間評定済みの感情刺激（EmoBank VAD、AIPsy 4-split）に対する大規模言語モデル（LLM）の **操作的な認識出力（Reader）** と **操作的な自己報告出力（Self）** を測定し、その出力と内部表現・介入応答の関係を 4 段の証拠階層で検証する研究用実験基盤である（`README.md` §1–§2）。ICLR 2027 投稿論文の実験・集計コードを兼ねる（`README.md` §7.4、`ICLR_2027.pdf`、`iclr2027/`）。

本基盤は、モデルが主観的な感情を経験するかどうかを検証対象にしない（`README.md` L5、`AGENTS.md` §2.1）。本ナレッジベースでも、測定対象は「自己報告・出力の変位」「内部活性化の変位」として記述する。

- **中心 RQ**: LLM の情動関連内部表現は自己報告とどう結びつき、その関係はタスク・事後学習・計算段階でどう変わるか（`README.md` L11–13）
- **中心的主張（論文側の仮説）**: 自己報告と内部表現の関係は部分的かつタスク依存で、Base↔Instruct 間で再編が観測され、因果的影響は特定の層・計算段階に集中する（`README.md` L15–21）

## 4 Stage の証拠階層

| Stage | 役割 | 主な問い | 実装場所 | 論文節 |
|---|---|---|---|---|
| Behavioral | Covariation | Reader と Self は刺激変化に対して共変動するか | `behavioral/primary/` | §4 |
| V1 | Representation & Overlap | 同一モデル内で Reader と Self は表現・因果構造をどこまで共有するか | `v1/primary/` | §5 |
| V2 | Reorganization | Base↔Instruct 間で計算はどう再編されるか | `v2/primary/` | §6 |
| V3 | Causal Leverage | 情動関連情報は、どの層・生成段階で自己報告に測定可能な因果的影響を持つか | `v3/primary/` | §7 |

出典: `README.md` §2 の表。

## 主要機能（ユーザーから見た機能）

1. **候補尤度による VA 測定**: 自由生成ではなく、候補 JSON（Behavioral/V1 は 9³=729 VAD、V2/V3 は 9²=81 VA）の条件付き対数尤度を Softmax して期待値 E[V], E[A] を得る（`src/affective_empathy_eval/likelihood.py`、`README.md` §4.2）
2. **活性化の記録・パッチ・方向注入・部分空間除去**（`src/affective_empathy_eval/models/hooks.py`, `interventions.py`, `intervention.py`）
3. **4 Stage の実験実行**: 統合 CLI `python -m affective_empathy_eval.run` と本番 bash ラッパ（`scripts/run_production_*.sh`）
4. **V3 Go/No-Go ゲート**: RQ1 の判定が完全一致 `GO` でなければ後続を止める（`run.py` L162–227）
5. **論文集計**: 各 Stage の derived を共通 19 列スキーマに揃え、LaTeX 表を生成（`paper_summary/schema.py`, `scripts/build_all_paper_summaries.py`, `scripts/generate_paper_results_tables.py`）
6. **結果の不変性管理**: 原子的保存・既存結果の archive 退避・manifest ハッシュ照合による再開判定（`io.py`, `manifests.py`）
7. **研究デモ**: ブラウザで論文値の閲覧・ライブ測定・ステアリングを行うデモ（`demo/`）

## 利用者（アクター）

- **研究者（主著者）**: GPU サーバで本番実験を実行し、論文集計を行う（`scripts/README.md`）
- **AI エージェント**: `AGENTS.md`・`CLAUDE.md` の運用規約下でコード修正・ドキュメント作成を行う
- **査読者・外部聴衆**: 匿名化パッケージ（`scripts/package_submission_code.py`）やデモ（`demo/README.md`）を通じて結果を確認する

## 対象モデルとデータ

- **Primary コホート `primary_small`**: Qwen2.5-1.5B / Llama-3.2-1B / Gemma-3-1B / OLMo-2-0425-1B の Base–Instruct 4 対（`configs/models.yaml`、全 variant に pinned revision SHA）
- **補助**: `scale_validation`（Mistral 7B v0.3）、`scale_3b`、`scale_7b`（revision 未固定）
- **データ**: `v1/data/processed/` の CSV を全 Stage が参照（`stimuli_vad_3way.csv`, `stimuli_vad_3way_test1k.csv`, `aipsy_4split_all.csv`, `v1_e5_semantic_controls.csv`）

## 実装状況の要約

詳細は `component-inventory.md` の「実装状況（実装済み / 未実装・未完了）」節を正本とする。要点のみ:

- 4 Stage すべてに primary スクリプト・論文集計スクリプトがあり、各 Stage の `results/derived/` に成果物がある（件数: Behavioral 8, V1 478, V2 20, V3 8 ファイル、2026-11-12 時点の作業ツリー）
- V3 RQ1 ゲートの本番判定は `NO_GO`（`v3/results/derived/v3_gate_decision.json`）。RQ2 以降は `--force-after-no-go` による「ゲート不合格後の探索的分析」として位置づけられている（`docs/decision_log.md` 2026-09-21 行）

## 用語集

| 用語 | 意味（本リポジトリでの操作的定義） |
|---|---|
| Reader | 平均的読者の VA を推定する認識課題 |
| Self | 刺激提示後の自己報告 / 反応性課題 |
| Writer | 書き手状態の推定（Behavioral 補助） |
| VA / VAD | Valence–Arousal（–Dominance）。Dominance は Behavioral/V1 の補助次元 |
| 相対深度 d | `d = l/(L-1)`。層比較は層番号ではなく d で行う |
| prompt-end | V1/V2 の標準介入位置（`len(prompt_ids)-1`） |
| `candidate_start` | V3 の実行時段階キー。YAML の `response_start` から正規化される |
| Base / Instruct | 同一ファミリーの事前学習モデルと指示調整モデル |
| derived / raw | 実験結果の集計済み / 生データ。どちらも追記専用 |

出典: `README.md` §3–§4、`CLAUDE.md`。
