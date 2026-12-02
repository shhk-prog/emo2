# ビジネス概要

## 目的
本リポジトリは、LLM の情動関連内部表現と VA（Valence-Arousal）自己報告の関係を、4 段の証拠階層（Behavioral → V1 → V2 → V3）で測定する研究コードである。ICLR 2027 投稿論文の再現と、査読対応（rebuttal の G1〜G5、R1〜R8）、採録に向けた追加実験（intent `acceptance-experiment-pl`）を支える。

## 中心の問い
LLM の情動関連内部表現は自己報告とどのように結びつき、その関係はタスク、事後学習（post-training）、計算段階によってどう変わるか（`README.md` §1）。

## 主要な機能
- **主測定（尤度ベース）**: 自由生成ではなく、候補 JSON（VA 81 通り、VAD 729 通り）の条件付き対数尤度から Softmax 期待値 E[V], E[A] を求める（`likelihood.py`）。温度 1.0 と token 平均は固定のプロトコルである（`validate_sequence_likelihood_protocol` が強制）。
- **モデル対**: Qwen 2.5、Llama 3.2、Gemma 3、OLMo 2 の Base と Instruct（`primary_small`）。補助に Mistral 7B（`scale_validation`）、スケール検証に 3B と 7B。
- **介入**: 活性化の取得、方向注入、中心化射影と部分空間の除去（`interventions.py`、`models/hooks.py`）。
- **ゲートと陽性対照**: V3 RQ1 の Go/No-Go ゲート、G2 陽性対照、G3 独立ゲート、G4 自由生成、G5 E4 再設計（`scripts/rebuttal/`）。
- **再採点と再解析**: 保存済みの候補ごとの summed LL から代替スコアを CPU で再計算する G1（`scoring_variants.py`）、R1〜R8 の再解析（`reanalysis.py`）。
- **論文用集計**: 19 列スキーマへの集約と、表・図の生成（`paper_summary/`、`scripts/build_all_paper_summaries.py`）。

## 採録に向けた現在の範囲（intent: acceptance-experiment-pl、scope: poc）
- **E1**: 陽性対照の再設計と Gate 閾値の較正。既存の足場は G2・G3（下記）。事前登録の原則は `docs/future_experiment_plan/implementation_plan.md`。
- **E2**: 状態数を絞った感度分析。既存の足場は R3 の平坦化診断、G1 の温度スイープ（`configs/rebuttal_g1_scoring.yaml`）、`scripts/run_candidate_space_sensitivity.py`（未精読）。
- **E3**: 3B と 7B のスケール検証（`scale_3b`、`scale_7b`。本実行の結果は無い）。
- 提出期限: 2026-11-18（`aidlc-state.md` の Project 欄）

## rebuttal 実験の到達点（保存済みの判定ファイル、要約、docs を読んで確認。生データは G1・G3・G5 の一部を読み取りで確認）
| 実験 | run_id | 状態 | 判定・要点 |
|---|---|---|---|
| G2 陽性対照 | `g2_qwen_prod_001` | 完了 | `inconclusive`（`method_unvalidated`）。Δβ は V −0.0059 [−0.0317, 0.0259]、A 0.0005 [−0.0071, 0.0072]。回復率は V 0.0119 [−0.0139, 0.0404]、A 0.0065 [−0.0025, 0.0151]。sham は通過。実行品質のゲート E-1〜E-4、G-N1、G-N2 は通過し、G-N3（記録のみ）の符号一致率は V 0.603、A 0.293。iag-03（NVIDIA H100 NVL）、約 37 分、records 6,358 件 |
| G3 独立ゲート | `g3_disc_prod_001`、`g3_conf_prod_001` | 完了 | Confirmation は `inconclusive`。旧 Gate は記述的で判定に使わない。192 ペアはすべて過去の分析で使用済みで、独立性は「新しい部位選択の手続き」に限る。Confirmation の records は 17,952 件 |
| G4 自由生成 | `g4_qwen_prod_001` | 完了 | `inconclusive`（`method_unvalidated`）。384 入力のうち 379 件を抽出、失敗 5 件（`no_json`、失敗率 1.3%）。V の Spearman は 0.207 [0.089, 0.310]（成功例のみ） |
| G5 E4 再設計 | `g5_qwen_prod_001` | **完了の記録なし（`started`）** | `manifest.json`、`summary.json` が無く、`run_state` は `started`（未完了。成功結果として使わない）。`run.log` は恒等性検査（`within_tolerance=True`、最大差 0.0、最大結合長 318、`pad_to` 320）で終わる。dry-run `g5_qwen_dry_001` は manifest まで完了 |
| G1 再採点（保存済み生スコア） | `g1a_*_001`、`g1_beh_qwen_base_001` ほか | 完了（8 モデル） | 候補 729 の token 平均 Softmax は全モデル・全課題でほぼ一様（正規化エントロピー 0.985〜1.000、最大確率 約0.002〈一様は 0.00137〉）。合計 LL の Softmax は Gemma Instruct で 0.38〜0.42、Gemma Base 0.64〜0.66、OLMo Instruct 0.67〜0.71、Llama と Qwen は 0.82〜0.94 で、平坦さはモデルで違う。`identity_check` は全モデルで通る。符号逆転・有意性の消失は `mode` と `sum_softmax` 系に集中し、Qwen Instruct は逆転なし |
| R1 V3 Gate の感度 | `20261112T082041Z_bb1560c_b9bc01dc_6004e733` | 完了 | 旧 Gate は本番と再実行の両方で NO_GO（保存値と再計算が一致）。事前指定の Sufficiency 閾値 0.10 は、Clinical–Neutral の自然な Self 変位（V 0.0722、A 0.0851）の 1.39 倍と 1.18 倍で、自然な変位そのものより大きい。点推定は自然変位の 1.8%（V）と 0.2%（A）。閾値を自然変位の割合に置き換えた 96 設定のうち GO は 0 |
| R6 補正（Table 22、H1） | `20261112T081900Z_bb1560c_b9bc01dc_2c48c6a0` | 完了 | 投稿版 Table 22 の行は、8 モデルすべてで Primary 行（`is_confirmatory`）ではなかった。Primary 行の最小 q_FDR は 0.353（q<0.05 は無し）、Self→Self の最大絶対値 0.0027。V3 H1 は、論文の字句どおりの基準で 0/6、符号整列（事後的）で 2/6 で、後者の 2 件は因果ピークが層 0 |
| R3 平坦化診断 | `20261112T083337Z_…` | 完了 | 候補は全モデルで同長（VAD 729 は Qwen・Llama・OLMo が 17、Gemma が 15。VA 81 は 12 と 10）。`mean(p555)/一様` は 0.94〜1.49、E の刺激間 SD は最大 0.145（V）、0.167（A）。Llama Base は最頻値が全刺激で (1,1,1) の定数 |

### G2 の経緯（`docs/rebuttal_g2_batch_aligned_capture/`）
- 初回の dry-run で S2（恒等置換）と clean の差が非ゼロ（τ 実測 0.0166、0.0138）になり、原因は bf16 で前向き計算の形（バッチ形状）によって丸めの経路が変わること。位置・hook・dtype の不整合ではなかった。
- 対策として、置換用の活性を尤度計算と同じ形（81 候補のバッチ、固定長 `pad_to`）の中で取る `batch_aligned` を導入した（`spec.numerics`。`spec_ref` のハッシュが変わる）。実行環境は iag-03 の H100 NVL に固定し、旧実装・別 GPU の結果は直接プールしない。
- G-N2（分母の安定性）の基準は、P1 の結果を見る前に候補 A（`min_n_eff` 12、`max_leverage` 0.20、`min_denominator_ratio_q025` 0.50）で固定した。τ = 0.0 は同一実行内の S2 の恒等性判定にだけ使う。dry-run `_006` と `_007` は全 record がビット一致した（別ジョブ、同型番の別カード）。

## 業務上の制約
- GPU を使う推論と介入は承認制（`AGENTS.md` 1.7、`CLAUDE.md`）。G2〜G5 の本番も `--approval-ref` と SLURM ジョブ ID を要求する（`u0_gates.py`）。run_id ごとに個別承認で、dry-run と本番は別。
- `results/raw/` と `results/derived/` は追記専用。再実行は別 `run_id` で保存する（`AGENTS.md` 1.3）。
- 実験仕様（刺激、モデル、プロンプト、指標、統計）の変更は `docs/decision_log.md` に記録し、主解析は置き換えず感度分析として扱う（`AGENTS.md` 1.5）。
- 主観的感情の有無は仮説にしない。結果は「自己報告の変化」「出力変位」と表現する（`AGENTS.md` 2.1）。
- 確認的な成立を表す値（`established`、`GO` など）と θ（回復の数値基準）は rebuttal 実験では出さない（承認済みの方針。`approval_evidence.md`。コードでは `u0_records.assert_no_reserved` が予約語を拒否する）。

## 利用者
研究者（論文の著者）。提出用コードは `scripts/package_submission_code.py` で作る（`README.md` §8）。

## 関連
- 構成と依存: [architecture.md](architecture.md)、[component-inventory.md](component-inventory.md)
- 運用上の制約の出所: `AGENTS.md`、`CLAUDE.md`（リポジトリ直下）
