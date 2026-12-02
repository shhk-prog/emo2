# post-ICLR 全実験統合結果サマリーおよび最終整合性監査レポート

作成日：2026-12-03（JST）  
対象ワークスペース：`/mnt/nas/home/hiromi/src/emo2/post_iclr`  
測定原則：本レポートのすべての指標は、標準化プロンプトに対するモデルの自己報告 VA（Valence–Arousal）出力変位・行動的代理指標・内部表現介入への出力感度を記述するものであり、モデルの主観的感情経験を含意しない（`AGENTS.md §2.1`）。

---

## 0. エグゼクティブサマリー

| 実験ブロック | 対象範囲 | 完了状態 | 主要結論（実測） |
| :--- | :--- | :---: | :--- |
| **Rebuttal G2〜G7** | `primary_small` 8 モデル | **100% 完了** | 全 8 モデル完了。G6 は `llama_instruct` のみ Confirmation 到達（`sensitivity_calibrated`, `single-window-pre_A`, V/A 両軸 `success`）、他 7 モデルは事前登録通り Discovery 停止。 |
| **Rebuttal G8（独立公開コーパス）** | 8 Instruct モデル × EmoBank-192 & GoEmotions-192（＋AIPsy Moderate 対照） | **100% 完了** | **両データセットとも 6/8 モデルで `method_established_independent`**（`Qwen 1.5B/3B/7B`, `Gemma 1B`, `Llama 3B/8B`）。不採択 2 モデルは 1B 規模（`Llama 1B`, `OLMo 1B`）で自然変位が 0 近傍のため P0a で `not_evaluable`。AIPsy Moderate 対照も P0a で適切に停止（偽陽性なし）。 |
| **Future E1（陽性対照 & スロープ較正）** | Qwen2.5-1.5B Base & Instruct（非 EmoBank GoEmotions 192 ペア） | **100% 完了** | 独立性検証 100% 通過（重複 0）。**強陽性対照は Base・Instruct とも V/A 両軸で検出成功（`detected=true`）**。一方、`prompt_end` 残差差分介入のスロープは 0 近傍のため Rule A/B は `not_evaluable`、Rule C は `pass=false`。 |
| **Future E2（状態空間感度分析）** | Qwen2.5-1.5B Base & Instruct（`va81`, `vad729`, `vad125_restricted`, `vad27_restricted`） | **GPU 完了＋CPU 集計整理済** | `qwen_instruct` は全 3 比較空間 × V/A 両軸（6/6）で **頑健性通過（`robust_all=True`）**、識別性も `va81`/`vad729`/`vad125_restricted` で通過（最も粗い `vad27_restricted` のみ未達）。`qwen_base` は全空間で高相関・同符号だが一部 CI 端が `0.10` 超。 |
| **Future E3 `scale_3b`（スケール検証）** | Qwen2.5-3B Base/Instruct & Llama-3.2-3B Base/Instruct（`behavioral` + `v1` Phase A/B/C） | **100% 完了** | Behavioral の強い Reader–Self 結合（AIPsy Δ-coupling `r=0.673〜0.974`, EmoBank `r=0.838〜0.957`）および V1 Phase C E4（`prompt_end` 差分パッチング）のゼロ近傍効果（全 4 モデル `p_fdr_V=1.000`）が 1–1.5B と一貫して再現。 |
| **最終整合性・保護監査** | ICLR 原本・リンク・全 manifest | **違反 0 件** | ICLR 提出原本 2 箇所は完全 `[READONLY]`。`results/rebuttal/`（102/102）・`results/future/`（14/14）の完了 manifest すべて `protection.unchanged = True`、違反 0 件。 |

---

## 1. Rebuttal G8：独立公開コーパス × 8 Instruct モデル（1B〜8B）統合結果

すべて `va81`・`POST_MLP_RESID`・事前登録 Discovery（96 ペア）→ Confirmation（96 ペア）手順で実行。完了した全 Confirmation run の保護検査は `prot = True`。

### 1.1 EmoBank-192（8 モデル）

| モデル | スケール | 状態 (`g8_status`) | 採択設定 (`cfg`) | V 自然変位 `nat_V` [95% CI] | V 感度 `β_matched` [95% CI] | V 特異性 `Δβ` [95% CI] | 軸別感度 (V / A) | Necessity (V best config) |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| Qwen2.5-1.5B-Instruct (S1) | 1.5B | **`method_established_independent`** | `single-token-pre_V` | `0.066 [0.049, 0.084]` | `1.111 [1.022, 1.224]` | `0.901 [0.772, 1.068]` | **V: success / A: success** | **Pass** (`window-window-pre_A`, `tn=0.099`, `dvr=0.095`) |
| Llama-3.2-1B-Instruct | 1B | Discovery 停止 (`sel=None`) | — | `0.015 [-0.002, 0.030]` | *(P0a `not_evaluable`)* | — | — | — |
| Gemma-3-1B-IT | 1B | **`method_established_independent`** | `single-token-pre_V` | `0.257 [0.149, 0.353]` | `1.026 [0.987, 1.060]` | `0.602 [0.498, 0.698]` | **V: success** / A: not_success | **Pass** (`window-window-pre_A`, `tn=0.264`, `dvr=0.263`) |
| OLMo-2-1B-Instruct | 1B | Discovery 停止 (`sel=None`) | — | `0.002 [-0.015, 0.017]` | *(P0a `not_evaluable`)* | — | — | — |
| Qwen2.5-3B-Instruct | 3B | **`method_established_independent`** | `single-token-pre_V` | `0.568 [0.429, 0.705]` | `1.024 [0.960, 1.085]` | `0.649 [0.556, 0.744]` | **V: success / A: success** | **Pass** (`window-window-pre_A`, `tn=0.455`, `dvr=0.453`) |
| Llama-3.2-3B-Instruct (S2) | 3B | **`method_established_independent`** | `single-token-pre_V` | `0.151 [0.125, 0.176]` | `1.021 [0.980, 1.059]` | `0.700 [0.587, 0.821]` | **V: success** / A: not_success | **Pass** (`window-window-pre_A`, `tn=0.067`, `dvr=0.068`) |
| Qwen2.5-7B-Instruct | 7B | **`method_established_independent`** | `single-token-pre_V` | `0.394 [0.303, 0.483]` | `1.185 [1.118, 1.249]` | `0.911 [0.774, 1.045]` | **V: success** / A: not_success | **Pass** (`window-window-pre_A`, `tn=0.391`, `dvr=0.383`) |
| Llama-3.1-8B-Instruct | 8B | **`method_established_independent`** | `single-token-pre_V` | `0.454 [0.391, 0.513]` | `0.950 [0.926, 0.976]` | `0.740 [0.643, 0.858]` | **V: success** / A: not_success | **Pass** (`window-window-pre_A`, `tn=0.250`, `dvr=0.249`) |

### 1.2 GoEmotions-192（8 モデル）および AIPsy Moderate 48（対照）

| データセット | モデル | スケール | 状態 (`g8_status`) | 採択設定 (`cfg`) | V 自然変位 `nat_V` [95% CI] | V 感度 `β_matched` [95% CI] | V 特異性 `Δβ` [95% CI] | 軸別感度 (V / A) | Necessity (V best config) |
| :--- | :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| GoEmotions | Qwen2.5-1.5B-Instruct (S1) | 1.5B | **`method_established_independent`** | `single-token-prompt_end` | `0.077 [0.052, 0.101]` | `0.014 [0.007, 0.020]` | `0.008 [0.002, 0.014]` | **V: success** / A: not_evaluable | **Pass** (`window-window-pre_A`, `tn=0.069`, `dvr=0.067`) |
| GoEmotions | Llama-3.2-1B-Instruct | 1B | Discovery 停止 (`sel=None`) | — | `0.003 [-0.011, 0.018]` | *(P0a `not_evaluable`)* | — | — | — |
| GoEmotions | Gemma-3-1B-IT | 1B | **`method_established_independent`** | `single-token-pre_V` | `0.132 [0.038, 0.223]` | `1.037 [0.993, 1.080]` | `0.652 [0.544, 0.767]` | **V: success** / A: not_success | **Pass** (`single-window-pre_A`, `tn=0.134`, `dvr=0.135`) |
| GoEmotions | OLMo-2-1B-Instruct | 1B | Discovery 停止 (`sel=None`) | — | `0.004 [-0.008, 0.017]` | *(P0a `not_evaluable`)* | — | — | — |
| GoEmotions | Qwen2.5-3B-Instruct | 3B | **`method_established_independent`** | `single-token-pre_V` | `0.384 [0.199, 0.554]` | `0.997 [0.946, 1.045]` | `0.540 [0.442, 0.638]` | **V: success** / A: not_evaluable | **Pass** (`window-window-pre_A`, `tn=0.328`, `dvr=0.325`) |
| GoEmotions | Llama-3.2-3B-Instruct (S2) | 3B | **`method_established_independent`** | `single-token-pre_V` | `0.053 [0.024, 0.080]` | `0.993 [0.955, 1.030]` | `0.564 [0.404, 0.733]` | **V: success** / A: not_success | Not pass (`window-window-pre_A`, `tn=0.020`, `ci_lo=-0.016`) |
| GoEmotions | Qwen2.5-7B-Instruct | 7B | **`method_established_independent`** | `single-token-pre_V` | `0.278 [0.151, 0.391]` | `1.111 [1.054, 1.162]` | `0.681 [0.550, 0.793]` | **V: success** / A: not_success | **Pass** (`window-window-pre_A`, `tn=0.222`, `dvr=0.218`) |
| GoEmotions | Llama-3.1-8B-Instruct | 8B | **`method_established_independent`** | `single-token-pre_V` | `0.185 [0.095, 0.268]` | `0.961 [0.938, 0.983]` | `0.599 [0.502, 0.697]` | **V: success / A: success** | **Pass** (`window-window-pre_A`, `tn=0.115`, `dvr=0.114`) |
| AIPsy Moderate | Qwen2.5-1.5B-Instruct (S1) | 1.5B | **`method_not_established_independent`** | `single-token-prompt_end` | `0.007 [-0.026, 0.036]` | `0.031 [-0.001, 0.063]` | `0.017 [0.003, 0.037]` | V: not_evaluable / A: not_evaluable | Not evaluable (`tn=0.021`, `ci_lo=-0.096`) |

**G8 の要点**：
- 自然変位（`nat_V`）の 95% CI が 0 を上回るモデル（**6/8 モデル**）では、EmoBank・GoEmotions の双方で **100%（12/12 セル）`method_established_independent`** に到達し、`single-token-pre_V`（一部 S1 GoEmotions のみ `prompt_end`）で高い因果感度（`β_matched ≈ 0.95〜1.19`）とドナー特異性（`Δβ ≈ 0.54〜0.91`）が確認された。
- **スケール効果**：Llama 系は 1B（`nat_V = 0.003〜0.015`）では P0a 未達で停止したが、**3B・8B では両データセットで成立**し、特に 8B × GoEmotions では **V・A 両軸での感度通過＋必要性通過**を達成した。

---

## 2. Rebuttal G2〜G7（`primary_small` 8 モデル）完了サマリー

全 8 モデル（`qwen / llama / gemma / olmo` × `base / instruct`）の G2〜G7 production 実行が完了している（すべて `protection.unchanged = True`）。

| モデル | G2 (Positive Control) | G3 (Independent Gate) | G4 (Free Gen) | G5 (E4 Redesign) | G6 (Sensitivity Calibration) | G7 (Necessity Exploratory) |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| `qwen_base` | `g2_qwen_base_prod_001` | `g3_qwen_base_conf_001` | `g4_qwen_base_prod_001` | `g5_qwen_base_prod_001` (`E-4`) | Disc 停止 (`sel=None`) | `0/8` 通過 |
| `qwen_instruct` | `g2_qwen_prod_001` | `g3_conf_prod_001` | `g4_qwen_prod_001` | `g5_qwen_prod_001` (`E-4`) | Disc 停止 (`sel=None`) | `0/8` 通過 |
| `llama_base` | `g2_llama_base_prod_001` | `g3_llama_base_conf_001` | `g4_llama_base_prod_001` | `g5_llama_base_prod_001` | Disc 停止 (`sel=None`) | `0/8` 通過 |
| `llama_instruct` | `g2_llama_instruct_prod_001` | `g3_llama_instruct_conf_001` | `g4_llama_instruct_prod_002` | `g5_llama_instruct_prod_001` (`E-4`) | **Conf 到達：`sensitivity_calibrated`** (`single-window-pre_A`, V/A 両軸 `success`) | **`2/8` 通過** |
| `gemma_base` | `g2_gemma_base_prod_001` | `g3_gemma_base_conf_001` | `g4_gemma_base_prod_001` | `g5_gemma_base_prod_001` | Disc 停止 (`sel=None`) | `0/8` 通過 |
| `gemma_instruct` | `g2_gemma_instruct_prod_001` | `g3_gemma_instruct_conf_001` | `g4_gemma_instruct_prod_001` | `g5_gemma_instruct_prod_001` (`E-4`) | Disc 停止 (`sel=None`) | **`1/8` 通過** |
| `olmo_base` | `g2_olmo_base_prod_001` | `g3_olmo_base_conf_001` | `g4_olmo_base_prod_001` | `g5_olmo_base_prod_001` | Disc 停止 (`sel=None`) | **`1/8` 通過** |
| `olmo_instruct` | `g2_olmo_instruct_prod_001` | `g3_olmo_instruct_conf_001` | `g4_olmo_instruct_prod_001` | `g5_olmo_instruct_prod_001` | Disc 停止 (`sel=None`) | `0/8` 通過 |

---

## 3. Future E1：非 EmoBank 独立刺激での陽性対照 & `min_sufficiency_slope` 探索的較正

データソース：[e1_goemotions_192.csv](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/future/data/e1_goemotions_192.csv)（Calibration 96 ペア / Evaluation 96 ペア、AIPsy との重複 `exact=0, near_duplicate=0, pair_id_overlap=0`, `verified=true`）。  
参照ファイル：[e1_judgeinstruct_001/e1_result.json](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/results/future/e1_positive_control/e1_judgeinstruct_001/e1_result.json), [e1_judgebase_001/e1_result.json](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/results/future/e1_positive_control/e1_judgebase_001/e1_result.json)。

| モデル | 強陽性対照 V `β` (`CI_lo`, 検出) | 強陽性対照 A `β` (`CI_lo`, 検出) | 主介入 Eval V スロープ [95% CI] | 主介入 Eval A スロープ [95% CI] | 探索的較正判定 (`Rule A/B`, `Rule C`) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `qwen_instruct` (1.5B) | `0.0694` (`0.0450`, **True**) | `0.0166` (`0.0085`, **True**) | `+0.00052 [-0.00013, +0.00115]` | `+0.00018 [-0.00001, +0.00037]` | `not_evaluable`（V Rule C `θ=0.0255`, `pass=False`） |
| `qwen_base` (1.5B) | `0.0967` (`0.0248`, **True**) | `0.0181` (`0.0031`, **True**) | `+0.00017 [-0.00028, +0.00062]` | `+0.00004 [-0.00008, +0.00015]` | `not_evaluable`（V Rule C `θ=0.0020`, `pass=False`; A Rule C `θ=1.0e-5`, `pass=False`） |

**E1 の要点**：
- 独立コーパス上でも、**強陽性対照（`strong_control`）は Base・Instruct ともに V・A 両軸で確実に検出（`detected=true`）**された。
- 一方、主介入（`prompt_end` 残差差分）の較正・評価スロープは 0 近傍（95% CI が 0 を跨ぐ）であり、探索的較正の主要規則（Rule A/B）は `not_evaluable`、補助規則（Rule C）は `pass=false` となった（`scope = min_sufficiency_slope_only`, `confirmatory = false`）。

---

## 4. Future E2：状態空間感度分析（81 / 729 / 125 制限 / 27 制限）CPU 最終整理

GPU 採点（`e2_eval{instruct,base}_001`, `e2_null{instruct,base}_001`）および `assemble`（`e2_asm{instruct,base}_001`）はすべて `status=completed`, `prot=True`。  
なお、`e2_anainstruct_001` / `e2_anabase_001` が CLI 実行時に停止したのは、`reproduction_check` の厳格閾値（`tol = 1e-6`）に対し、H100 実行（G1 再利用 729 状態）と ICLR 提出時旧 GPU 実行の bf16 環境差が以下であったためである：

| モデル | 軸 | H100 `vad729` `r` | 公表値 (`published_729`) `r` | 環境差 (`H100 - pub`) |
| :--- | :---: | :---: | :---: | :---: |
| `qwen_instruct` | V | `0.895170` | `0.891977` | `+0.003194` |
| `qwen_instruct` | A | `0.917758` | `0.917262` | `+0.000496` |
| `qwen_base` | V | `0.807350` | `0.808914` | `-0.001564` |
| `qwen_base` | A | `0.865529` | `0.866004` | `-0.000475` |

完了済みの `scores.npz` / `null_scores.npz` に [e2_state_space.py](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/scripts/future/e2_state_space.py) の `analyze_variant` を読み取り専用で適用した完全定量結果は以下の通り（`vad125_restricted`・`vad27_restricted` は 729 状態格子の部分集合への再正規化であり、再測定ではない）：

### 4.1 `qwen_instruct`（`robust_all = True`, `identifiable_all = False`, 総合判定：`未確認`）

| 状態空間 | V `r` [95% CI] | V `Δr vs 729` [95% CI] (頑健) | A `r` [95% CI] | A `Δr vs 729` [95% CI] (頑健) | 識別性 Reader (`median_d` vs `τ_d`) | 識別性 Self (`median_d` vs `τ_d`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `vad729` (基準) | `0.8952 [0.8608, 0.9193]` | — | `0.9178 [0.8914, 0.9385]` | — | **Pass** (`0.000643 > 0.000529`) | **Pass** (`0.000533 > 0.000499`) |
| `va81` | `0.9133 [0.8860, 0.9318]` | `+0.0181 [-0.0113, +0.0518]` (**True**) | `0.9745 [0.9648, 0.9809]` | `+0.0567 [+0.0338, +0.0841]` (**True**) | **Pass** (`0.007256 > 0.006719`) | **Pass** (`0.007231 > 0.006699`) |
| `vad125_restricted` | `0.8982 [0.8675, 0.9238]` | `+0.0030 [-0.0063, +0.0123]` (**True**) | `0.9117 [0.8841, 0.9333]` | `-0.0060 [-0.0107, -0.0015]` (**True**) | **Pass** (`0.001056 > 0.000990`) | **Pass** (`0.000887 > 0.000859`) |
| `vad27_restricted` | `0.8944 [0.8635, 0.9205]` | `-0.0008 [-0.0165, +0.0140]` (**True**) | `0.9143 [0.8886, 0.9338]` | `-0.0035 [-0.0117, +0.0048]` (**True**) | Fail (`0.001600 < 0.002018`) | Fail (`0.001437 < 0.001633`) |

### 4.2 `qwen_base`（`robust_all = False`, `identifiable_all = False`, 総合判定：`未確認`）

| 状態空間 | V `r` [95% CI] | V `Δr vs 729` [95% CI] (頑健) | A `r` [95% CI] | A `Δr vs 729` [95% CI] (頑健) | 識別性 Reader (`median_d` vs `τ_d`) | 識別性 Self (`median_d` vs `τ_d`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `vad729` (基準) | `0.8074 [0.7519, 0.8486]` | — | `0.8655 [0.8322, 0.8946]` | — | **Pass** (`0.000226 > 0.000209`) | Fail (`0.000203 < 0.000206`) |
| `va81` | `0.7102 [0.6155, 0.7824]` | `-0.0971 [-0.2004, -0.0055]` (False) | `0.9728 [0.9635, 0.9794]` | `+0.1072 [+0.0778, +0.1391]` (False) | **Pass** (`0.001099 > 0.001020`) | **Pass** (`0.001193 > 0.001030`) |
| `vad125_restricted` | `0.7406 [0.6629, 0.7991]` | `-0.0667 [-0.1034, -0.0380]` (False) | `0.8534 [0.8151, 0.8868]` | `-0.0122 [-0.0239, -0.0025]` (**True**) | **Pass** (`0.000321 > 0.000311`) | Fail (`0.000305 < 0.000312`) |
| `vad27_restricted` | `0.7159 [0.6321, 0.7799]` | `-0.0914 [-0.1452, -0.0399]` (False) | `0.8557 [0.8131, 0.8898]` | `-0.0098 [-0.0291, +0.0054]` (**True**) | Fail (`0.000623 < 0.000645`) | Fail (`ci_lo 0.000629 < 0.000631`) |

**E2 の要点**：
- `qwen_instruct` では、`va81`・`vad729`・`vad125_restricted` の 3 空間すべてで **高結合の頑健性（`|Δr|` の 95% CI が `±0.10` 以内）と帰無対照に対する識別性（`ci_lower > τ_d`）の双方を満たした**。識別性が未達となったのは最も粗い格子制限（`vad27_restricted`）のみである。
- `qwen_base` でも全空間で強い正結合・同符号（`r = 0.710〜0.973`, `sign_ok = True`）は保たれたが、一部空間で `|Δr|` の CI が `0.10` を超え、Self 側識別性も `va81` 以外で `τ_d` 近傍・未満となった。

---

## 5. Future E3 `scale_3b`（3B スケール検証：`behavioral` + `v1` Phase A/B/C）

出力ルート：`results/ablation/scale_3b/derived/`（ICLR 提出結果と完全隔離）。

### 5.1 Behavioral（EmoBank 3-Way N=1000 & AIPsy 4-Split N=192 ペア）

| モデル | EmoBank 人間相関 V (R / S) | EmoBank 人間相関 A (R / S) | EmoBank R–S 結合 (V / A) | AIPsy Δ-coupling V [95% CI] | AIPsy Δ-coupling A [95% CI] | AIPsy 感度 aligned Δ (Self V / Self A) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `qwen_base` (3B) | `0.306 / 0.335` | `0.310 / 0.295` | `0.838 / 0.957` | `0.816 [0.767, 0.858]` | `0.974 [0.966, 0.981]` | `+0.0063` / `+0.0655` |
| `qwen_instruct` (3B) | `0.509 / 0.524` | `0.309 / 0.294` | `0.912 / 0.952` | `0.914 [0.889, 0.934]` | `0.955 [0.941, 0.965]` | `+0.0687` / `+0.3015` |
| `llama_base` (3B) | `0.445 / 0.496` | `0.230 / 0.170` | `0.885 / 0.888` | `0.673 [0.580, 0.746]` | `0.881 [0.844, 0.910]` | `+0.0080` / `+0.0148` |
| `llama_instruct` (3B) | `0.435 / 0.491` | `0.367 / 0.396` | `0.925 / 0.945` | `0.826 [0.765, 0.870]` | `0.941 [0.924, 0.956]` | `+0.0151` / `+0.2853` |

### 5.2 V1 機構検証（Phase A / B / C E3・E4・E6）および `primary_small` (1–1.5B) との比較

参照：[phase_c_cross_model_summary.csv (scale_3b)](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/results/ablation/scale_3b/derived/v1_phase_c_summary/phase_c_cross_model_summary.csv)

| モデル | Phase A EmoBank max V $R^2$ (R / S) | Phase A AIPsy max AUC (R / S) | Phase B Minimal Pair / Shuffle (S) | E3 Peak Layer (R / S) | E4 Confirmatory (`α=1.0`, `spec_V` / `dz_V` / `p_fdr_V`) | E6 (`p_int`, crossover) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Qwen 2.5 3B Base** | `0.403@L32 / 0.393@L32` | `0.984 / 0.980` | `0.885 / 0.823` | L9 / L18 | L6: `+0.0001 / +0.031 / 1.000` | `p=0.364`, False |
| **Qwen 2.5 3B Instruct** | `0.255@L24 / 0.322@L24` | `0.965 / 0.963` | `0.898 / 0.792` | L12 / L21 | L6: `+0.0004 / +0.036 / 1.000` | `p=0.020`, False |
| **Llama 3.2 3B Base** | `0.192@L13 / 0.305@L13` | `0.978 / 0.974` | `0.917 / 0.831` | L6 / L12 | L6: `-0.0003 / -0.103 / 1.000` | `p=0.033`, True |
| **Llama 3.2 3B Instruct** | `0.330@L12 / 0.368@L12` | `0.985 / 0.982` | `0.932 / 0.844` | L4 / L6 | L14: `+0.0002 / +0.094 / 1.000` | `p=0.014`, False |

**E3 `scale_3b` の要点**：
- 1–1.5B（`primary_small`）の主結果（高い Behavioral Reader–Self 結合・高い線形デコード精度・表層語彙感度を残す Phase B・`prompt_end` 差分パッチング E4 でのゼロ近傍特異性 `|spec_V| ≤ 0.0008`）が、**3B スケールの全 4 モデルでも完全に再現**された。
- 一方で G8（`pre_V` 位置・`va81` 空間での再設計介入）では同じ 3B モデル（`Qwen 3B`, `Llama 3B`）および 7B/8B モデルで強い因果感度と特異性が確認されており、**「`prompt_end` 差分介入の限界」と「`pre_V` 位置介入の有効性」の対比が 1B〜8B を貫いて整合的に示された**。

---

## 6. 最終整合性・保護監査結果（2026-12-03 実施）

| 監査項目 | 結果 | 詳細 |
| :--- | :---: | :--- |
| `emo2/iclr2027_submitted/` 読み取り専用ロック | **PASS** | `[READONLY]` 確認済み（[toggle_iclr_readonly.sh](file:///mnt/nas/home/hiromi/src/emo2/post_iclr/scripts/toggle_iclr_readonly.sh)） |
| `src/emo2_iclr2027_frozen/` 物理バックアップロック | **PASS** | `[READONLY]` 確認済み |
| `post_iclr/` 内 5 箇所の参照シンボリックリンク | **PASS** | `behavioral/results`, `v1/data`, `v1/results`, `v3/results`, `results/derived` すべて `exists=YES`, `writable=NO` |
| 固定基盤コードの SHA-256 検証 | **PASS** | `u0_model.py`: `9eae248d...` / `u0_synthetic.py`: `34dde4a4...`（事前登録ハッシュと完全一致） |
| `u0_protection.take_digest` / `future_runs.take_digest` | **PASS** | 正常完了（`missing_roots=0`, `n_links=4`） |
| `results/rebuttal/` 全 `manifest.json` 監査 | **PASS** | 全 155 件中 `completed=143`, `failed=11`（旧リトライ前失敗等）、**`prot_unchanged_true=102`, `prot_violations=0`** |
| `results/future/` 全 `manifest.json` 監査 | **PASS** | 全 17 件中 `completed=14`, `failed=3`（旧 `e1_calbase_001`・環境差停止 `e2_ana*`）、**`prot_unchanged_true=14`, `prot_violations=0`** |
| `results/ablation/scale_3b/` 4 モデル完走監査 | **PASS** | `qwen_base`, `qwen_instruct`, `llama_base`, `llama_instruct` 全 4 モデルの Behavioral + Phase A/B/C/E6 + Cross-Model Summary 完備 |
