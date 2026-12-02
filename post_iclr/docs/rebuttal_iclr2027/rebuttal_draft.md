# ICLR 2027 Rebuttal 準備資料（Reviewer 56jh / ncUV / Vt8r）

作成日: 2026-11-12。更新: 2026-11-14（G1-a の記述を、符号・有意性の集計を修正した後処理（`g1_post_qwen_base_004`、`g1a_post_qwen_instruct_003`、`g1a_post_gemma_base_002`、`g1a_post_olmo_instruct_002`）に合わせて訂正。検証済みの Behavioral G1-a は 8 モデル中 4 モデル（OLMo Instruct を追加）。Llama Instruct は参考解析のみで含めない。§0、§2 A-8・A-8b、§4.2、§6 を更新）。G1-b（V3 Gate の代替スコアリング、Qwen2.5-1.5B-Instruct）は `g1b_qwen_001`・`g1b_post_qwen_001`（§2 D-2b）で、G1-a とは別の検証。**対象: 投稿版 `ICLR_2027.pdf`（118 頁、2026-09-26 版）。

## 0. この資料の読み方と注意

- 本資料は**調査と草案**である。コード・論文・`results/` は一切変更していない。この資料の作成・更新のための GPU 実験は実行していない（G1 の採点実行は別途承認を得て行った既存の run で、本資料は保存結果を読むだけ）。
- 数値の扱い:
  - **[正式再計算]**: 正式スクリプト・新しい `run_id`・manifest（入力・出力 SHA-256）・検証つきで保存された値。現在は `results/rebuttal/g1_scoring/` の G1-a の後処理 `g1_post_qwen_base_004/`、`g1a_post_qwen_instruct_003/`、`g1a_post_gemma_base_002/`、`g1a_post_olmo_instruct_002/`（Behavioral、4 モデル）、`results/rebuttal/g1_scoring/g1b_qwen_001/` と `g1b_post_qwen_001/`（V3 Gate、Qwen2.5-1.5B-Instruct のみ）、`results/rebuttal/r2_behavioral_coupling/`、`results/rebuttal/r3_mode_flatness/`。いずれも**事後的な感度分析・追加解析で、事前登録された確認的分析ではなく、主解析を置き換えない**。
  - **[既存]**: 保存済みの `results/raw` / `results/derived` / 論文表の値。出典パスを付す。
  - **[暫定再計算]**: 今回、保存済みデータを CPU で読んで計算した値。スクリプトは未保存・未査読。**Rebuttal に引用する前に、正式スクリプト・別 `run_id` で再計算し `docs/decision_log.md` に記録する必要がある。** 2026-11-13 の整合性チェックで、R2・R3・R4・R5 の正式 run に対応するものは [正式再計算] に更新した。正式 run が無い項目は [暫定再計算] のまま残す（現時点で本文に残っているものは無い。語数共変量も R2b で正式化した）。
  - **範囲の区別**: **G1-a（Behavioral の代替スコアリング）は 8 モデル中 4 モデル（Qwen Base `g1_post_qwen_base_004`、Qwen Instruct `g1a_post_qwen_instruct_003`、Gemma Base `g1a_post_gemma_base_002`、OLMo Instruct `g1a_post_olmo_instruct_002`）のみ検証済み。残り 4 モデルは正式な比較が未完了（Llama Base、Gemma Instruct、OLMo Base は未実施。Llama Instruct は参考解析（`g1a_post_llama_instruct_002`）のみ実施済みで、主解析とのプロンプト同一性が未確認のため正式な比較に含めない）**（A-8b）。**G1-a の符号・有意性は、同一 run の mean-softmax との比較（スコア感度）と、主解析との同じ読み出し同士の比較（再現性）に分けて書き、混ぜない。****G1-a の Qwen Instruct（Behavioral）と G1-b の Qwen2.5-1.5B-Instruct（V3 Gate）は同じ重みの別の課題・別の解析で、結果を互いの根拠にしない。****R2・R3・R4・R5 は 8 モデルの解析**。両者を混ぜて「スコアへの頑健性が 8 モデルで確認された」とは書かない。V3 Gate の NO_GO は Qwen2.5-1.5B-Instruct（D-2）の結果で、G1（Behavioral）は V3 Gate の判定を変更しない。
  - **G1-b（`g1b_qwen_001` → `g1b_post_qwen_001`、2026-11-13）** は V3 Gate を **Qwen2.5-1.5B-Instruct の 1 モデルだけ**、**12 種類のスコア方式**で再評価した事後的な感度分析（D-2b）。**G1-b の 12 種類のスコア方式**（スコアを変える）と、**R1 の 96 条件の閾値感度**（スコアは主解析のまま、閾値だけを変える）は別の検証で、互いの代わりにならない。両者を足して「108 条件」などと数えない。R1 の 96 条件は「2 run × 2 軸 × 24 閾値の組」、G1-b は「1 run × 12 スコア方式（それぞれ V・A）」で、条件の単位が違う。G1-b は閾値を主解析の絶対閾値に固定し、R1 は主解析のスコアに固定している。
  - **[未実施]**: 追加実験として提案するもの。Rebuttal では「実施する／実施した」とは書かず、実施後に数値を入れる。
- 論文の位置は `paper.txt`（`pdftotext -layout ICLR_2027.pdf` の出力）の行番号で示す。PDF の印字行番号とは異なる。
- 分類: **A** 既存結果で回答可 / **B** 既存データの再解析で回答可 / **C** 追加実験が必要 / **D** 論文の説明・主張の修正で対応。

---

## 1. Step 1: 査読コメント対応表

### 1.1 コメント一覧

査読指摘は計 18 件（56jh 7 件、ncUV 5 件、Vt8r 6 件）。§5 には 18 件すべてに個別の回答があり、欠落・重複はない（2026-11-14 に見出しで確認）。

| ID | 要旨 | 共通テーマ | 分類 |
|---|---|---|---|
| 56jh-W1 | 図が1枚もない。4段階フレームワーク図などを入れるべき | T4 提示 | B+D |
| 56jh-W2 | 平均対数尤度→softmax は完全 JSON の条件付き確率ではない。効果が 0.001–0.03 と小さい。summed LL・温度・実生成と比較せよ。V3 の固定閾値に響く | T1 スコア | A+B+C+D |
| 56jh-W3 | 192 ペアの Reader–Self 結合は感情カテゴリーや刺激意味の共有で説明できる。カテゴリー内相関・偏相関を示せ | T6 行動結合 | B+D（+C） |
| 56jh-W4 | RSA 高・直接転移 R² 大幅負・Procrustes で改善。E4 は整列なしで差分を注入。Discovery で整列を学習してから転移を評価し、オフセットと変換を分けよ | T3 整列 | A+B+C+D |
| 56jh-W5 | Gate は d=0.5 固定、探索では 0.74–0.78 で最大。RQ1 と RQ2 で方向推定法が逆向き。独立データで選んだ位置・統一手法で評価せよ | T2 V3 | B+C+D |
| 56jh-W6 | Appendix Q に定量表がない（傾き・Specificity・AR・CI）。teacher-forced の V=A=5 JSON に時間効果が依存しうる。別候補系列・自由生成で評価せよ | T2 V3 | A+C+D |
| 56jh-W7 | 実用ガードレールとの関係は未検証（数値報告のみ、Reader を保った Self 抑制は未実証、1–1.5B のみ） | T5 位置づけ | D（+C） |
| ncUV-W1 | 本文に図表がなく結果は付録。用語（Causally Interchangeable Code、Erasure 等）が Methods で未定義 | T4 提示 | D |
| ncUV-W2 | データセット・タスクの種類が限定的で一般化に懸念 | T5 位置づけ | D（+C） |
| ncUV-W3 | Base–Instruct 比較の動機が不明。なぜ Erasure 等の仮説か、中心課題にどう寄与するか、違いを具体的に特徴づけたか | T5 位置づけ | B+D |
| ncUV-Q1 | 先行研究に対する新規性は何か | T5 位置づけ | D |
| ncUV-Q2 | Self-Report は擬人化を招く。通常の予測・ロールプレイ予測とどう違うか。Reader もロールプレイでは | T5 位置づけ | D（+C） |
| Vt8r-W1 | 全候補が同長 m なら mean→softmax は summed に温度 m の softmax と等価で平坦化。V1 効果 1e-3 vs V3 閾値 0.1/0.05。代替スコアと自然変化量で較正せよ | T1 スコア | A+B+C+D |
| Vt8r-W2 | 整列なし patching の失敗は座標系・オフセット・off-manifold で説明可能。「中間的メカニズム」まで推論するのは過剰。teacher forcing は自然対話の制御を示さない | T3 整列 | A+B+D（+C） |
| Vt8r-Q1 | summed LL・複数温度・自由生成でも結論は維持されるか。効果を Clinical–Neutral 自然変化量との相対値で報告せよ | T1 スコア | B+C |
| Vt8r-Q2 | Positive Control による較正と、Gate の全推定値・CI を示せ | T2 V3 | A+C+D |
| Vt8r-Q3 | train-only 整列やオフセット補正で因果転移は改善するか | T3 整列 | A+B+C |
| Vt8r-Q4 | H1 再現基準の符号の矛盾（P.49 は CI_low(差)>0、本文は負の差の再現を主張） | T7 H1 | A+D |

### 1.2 共通する指摘

| テーマ | 該当コメント | 重さ | 一言で |
|---|---|---|---|
| **T1 スコアリング** | 56jh-W2, Vt8r-W1, Vt8r-Q1 | **最重要**。3名中2名が独立に指摘し、Gate・E4・行動結合の全結論の前提になる | 指摘は数学的に正しい。説明の誤りを認め、代替スコアで頑健性を検証する |
| **T2 V3 Gate の検証可能性** | 56jh-W5, 56jh-W6, Vt8r-Q2 | 高 | 表の欠落は事実。数値は保存済みなので復元できる。閾値の較正不足も認める |
| **T3 整列と因果転移** | 56jh-W4, Vt8r-W2, Vt8r-Q3 | 高 | 直接転移の失敗は主にオフセット・スケールと probe の過学習。E4 は感度不足で判定不能として扱うべき |
| **T4 提示・用語** | 56jh-W1, ncUV-W1 | 中（ncUV の Rating 1 の主因） | 全面的に受け入れ、図と用語定義を本文に入れる |
| **T5 位置づけ・一般化** | 56jh-W7, ncUV-W2/W3/Q1/Q2 | 中 | 主張を弱め、新規性・用語・動機を明確化する |
| **T6 行動結合の解釈** | 56jh-W3 | 高（再解析で新たな弱点が判明） | カテゴリー統制では残るが、課題非特異的な共通変動で説明できる。主張を修正する |
| **T7 H1 の符号** | Vt8r-Q4 | 高（研究倫理上の開示を伴う） | 記述ミス。ただし方向基準は結果を見た後に導入されたので、それも開示する |

---

## 2. Step 2: 既存研究結果との照合（根拠）

### A. スコアリング方法（T1）

**A-1. 実装**
- 候補は空白なし JSON（`separators=(",",":")`、値は 1 桁）: `src/affective_empathy_eval/likelihood.py` L15–46。
- 候補トークンの log P を合計し（L593 `seq_ll = sum(eval_log_probs)`）、`normalize_length` のとき候補トークン数で割る（L594–595）。その後 `exp((ll-max)/T)` で正規化する（L603–606）。EOS は採点しない。
- `validate_sequence_likelihood_protocol`（L416–438）は `normalize_length=True` かつ `T=1.0` 以外を `ValueError` にする。設定は `configs/v1_experiments.yaml` L26–27、`configs/v2_experiments.yaml` L42–43、`configs/v3_experiments.yaml` L101–102。
- V1 と V3 は同じスコア変換を使う（V1: `v1/primary/run_phase_c.py` L270–280、V3: `v3/primary/run_rq1_state_induction.py` L563 以降）。空間だけが異なる（729 VAD / 81 VA）。

**A-2. 候補トークン長の実測 [既存 tokenizer で確認]**
- モデル内では全候補が同じ長さ。Qwen・Llama・OLMo は VA81 で m=12、VAD729 で m=17。Gemma は VA81 で m=10、VAD729 で m=15。
- 例外は V3 Topic control の候補で、6–8 トークンと長さが変わる。

**A-3. 数学的関係（Vt8r-W1 の主張は厳密に正しい）**
- ℓ_mean(c) = ℓ_sum(c)/m。m が全候補で同じなので softmax(ℓ_mean) = softmax(ℓ_sum/m)、すなわち P_mean(c) ∝ q(c)^{1/m}。ここで q(c) は候補集合に制限した完全 JSON の条件付き確率である。
- 最初の数字より前の共通接頭辞は sum では打ち消し合うが、m の分母には入る。そのため平坦化の係数は「数字に依存するトークン数」ではなく m 全体になる。
- argmax（最頻値）は mean と sum で一致する（単調変換のため）。
- m がファミリーで異なる（Gemma 10/15、他 12/17）ので、**実効温度がファミリー間でずれる**。
- 論文 C.8.1 の正規化の根拠説明（paper.txt 2127–2165 付近。トークナイザーごとの長さ差で長い候補が不利になるのを防ぐ、という趣旨）は、実装上は効いていない。softmax はモデル内で取るため、モデル間の長さ差は分布に影響しない。正規化の実質的な効果は温度を m 倍にすることだけである。→ **D（説明の誤り）**

**A-4. 平坦化の実態 [既存]**
- Behavioral の P(5,5,5) の平均は 0.00129–0.00204（`behavioral/results/raw/aipsy_4split/behavioral_aipsy_*_4split.csv` の列 `{w,r,s}_p555`）。一様分布なら 1/729 = 0.00137。
- V1 baseline の E[V] は 4.41–5.66 に収まる（`v1/results/cache/*/baselines_n192.npz`）。
- Table 11（paper.txt 3361 付近）の Δaligned は −0.023〜0.116。56jh の「0.001–0.03」は大半の行に当てはまるが、0.06–0.12 の行もある（最大は Gemma Instruct Reader A の 0.116 [0.092, 0.142]）。

**A-5. 再解析の可能性**
- 候補ごとの対数尤度は、**どの Stage の論文結果にも保存されていない**。Behavioral は期待値・argmax・p555、V1 は期待値、V3 は集約統計のみ。→ summed LL や温度スイープを主データで行うには再実行（GPU）が必要（**C**）。
- 例外として、最頻値（argmax）は mean と sum で同一なので、Behavioral の `{w,r,s}_{gv,ga,gd}` 列から完全 JSON 確率の最頻値を厳密に得られる（**B**）。
- [正式再計算: R3 `r3_mode_flatness/20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f/`] 最頻値で見ると Clinical−Neutral 差は整数単位で大きい（例: Qwen Instruct Self V の最頻値の生の平均差 −1.328、56.2% のペアで最頻値が変化。`r3_mode_sensitivity.csv`）。ただし**期待値と最頻値で、方向を揃えた平均変位の符号が食い違う条件がある**（Reader/Self の 32 検定中 6 件。`r3_mode_vs_expected_sign.csv`）。具体例: Qwen Base Self A（期待値 +0.0052、最頻値 −0.193）、Qwen Instruct Self A（期待値 +0.033、最頻値 −0.547、最頻値の符号検定 q=0.013 で逆向きに有意）、Gemma Base Reader V/A、Gemma Instruct Self A、OLMo Instruct Reader A。Llama Base は 480/480 刺激で最頻値が全課題・全軸で 1 に張り付く（`r3_mode_stuck.csv`）。→ **スコア方式を変えると結論が変わりうる**ので、「頑健である」とは現時点で言えない。（旧版にあった Llama Instruct Self V・OLMo Base Self V の符号食い違いの例は、方向を揃えた正式値では食い違っておらず、削除した。）
- demo キャッシュ（`demo/cache/examples.json`）には 81 候補の全確率があり、温度・sum への換算を CPU で確認できる。恒等式は数値でも成立した（最大誤差 8.1e-6）。ただし demo の入力文は論文の刺激ではないため、**論文の結果として引用しない**。

**A-6. 閾値と自然変化量（Vt8r-Q1 のキャリブレーション）**
- 閾値の定義は `configs/v3_experiments.yaml` L44–50（Sufficiency `CI_low(γ)>0.1`、Specificity `CI_low(S)>0.05`、Endogenous `CI_low(AR)>0.05`、Topic `CI_high(TVD)<0.15`）。判定は `v3/primary/run_rq1_state_induction.py` L790–870。
- 0.1 の根拠を記した文書は見つからなかった。導入は 2026-09-18（commit df3e297）で、本番 RQ1 実行（2026-09-21）の前に固定されている。
- Endogenous relevance の集計対象（自然変位 > 0.05 のペアのみ、同ファイル L648–658）にも、平坦化したスコア空間での絶対閾値が使われている。
- V3 での自然変化量 [既存]: Qwen の Clinical−Neutral の Self 自然変位は V 0.0722 [0.0629, 0.0823]、A 0.0851 [0.0733, 0.0971]（`v3/results/raw/v3_path_mediation_qwen.json` の `confirmation`、n=96）。
  - **Sufficiency の閾値 0.1（1 SD あたり）は、刺激が自然に引き起こす変位の全体より大きい**。閾値の較正不足は認めるべきである。
- V1 の相対値 [正式再計算: R4 `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/`、`e3_relative_to_natural.csv`、全 192 ペア]: 同じ 729 空間・同じプロンプトで、Table 21 のピーク層での介入の大きさ（ペアごとの比の中央値）÷ 自然 |C−N| は 0.039–0.328 だった（平均の大きさの比は 0.042–0.333）。Table 21 の再現は一致（`summary.json`）。

**A-7. 自由生成**: 主解析のどの Stage にも生成の経路もデータもない（`evaluation.py` L50–60 に未使用の関数があるだけ）。→ **C**

**A-8. G1 の正式結果（Qwen Base のみ）[正式再計算]**

根拠は `results/rebuttal/g1_scoring/g1_post_qwen_base_004/`（`manifest.json`、`summary.json`、`verification.csv`、`coupling.csv`、`variant_summary.csv`、`variant_expectations.csv`）。入力は G1 本番 `g1_beh_qwen_base_001`（iag-02、480 刺激×3 課題×729 候補）の `raw_scores.npz` と、同 run の CSV、主解析 raw CSV、公表結合表。後処理は CPU のみ（モデル重みなし）。符号・有意性の集計を修正した再実行で、`coupling.csv` は旧 run と完全に一致する。G1 本番に実行環境の記録がないため、環境記録の検証だけ `--allow-missing-environment` で緩和している。旧 run は引用しない。

- **等価性**: 全候補が 17 トークン（`n_scored`＝トークン数）。softmax(mean LL, T=1) = softmax(summed LL, T=17)。確率の最大差 8.7e-19（許容 1e-12）。sum T=17 の期待値と mean-softmax の期待値の最大差 3.6e-15。argmax は mean と sum で完全に一致（差 0 件）。（`verification.csv`）
- **平坦化**: 平均エントロピー（nat、一様 = ln729 = 6.592）は mean-softmax 6.590、sum-softmax(T=1) 6.222–6.237（課題別）、sum T=0.5 で 4.835–5.084。E_V の SD は mean 0.014–0.016、sum T=1 で 0.255–0.299。（`variant_summary.csv`）
- **最頻値の集中（argmax）**: (1,1,1) が Writer 89.4%、Reader 68.8%、Self 87.1%。課題ごとの異なる最頻値は 5–6 種のみ。（`variant_summary.csv`）
  - **argmax の結果の読み方**: 最頻値は 1–9 の整数の少数の値しか取らない粗い測定で、分布が一様に近い中の最大候補を選ぶ。そのため結合の大きさが下がる（0.44）ことを、結合の弱さと解釈しない。同点付近の不安定性（最大候補と次点の差の大きさ）は今回測定しておらず、**未確認**。ただし、同じ入力でも実行環境が違うだけで最頻値列が 1440 組中 22–24 組で変わった事実（`reproducibility_vs_primary.csv`）は、最頻値が数値の小さな差に敏感であることと整合する。また Qwen Base でも Self A の最頻値の平均変位は期待値と逆符号（R3: 期待値 +0.0052、最頻値 −0.193、最頻値側は FDR 非有意）で、最頻値を期待値の代替としてそのまま使えない。
- **Reader–Self Δ 結合 r(ΔR,ΔS)**（192 ペア、V / A / D、seed 42、bootstrap 1000 回、R2 と同じペア定義）:

  | スコア | V [95% CI] | A [95% CI] | D |
  |---|---|---|---|
  | 主解析 raw CSV（公表値と一致、差 5.6e-16） | 0.809 [0.755, 0.854] | 0.866 [0.832, 0.892] | 0.956 |
  | 再計算 mean-softmax（G1 の保存値と一致、差 1.1e-8） | 0.807 [0.754, 0.851] | 0.866 [0.833, 0.892] | 0.955 |
  | sum-softmax(T=1) | 0.880 [0.845, 0.908] | 0.911 [0.890, 0.930] | 0.958 |
  | sum T=0.5 | 0.912 [0.885, 0.933] | 0.922 [0.900, 0.941] | 0.937 |
  | argmax（最頻値） | 0.441 [0.303, 0.558] | 0.442 [0.304, 0.559] | 0.441 |

  温度 T=2, 4, 8, 15, 17, 32 の値も `coupling.csv` にある（T=17 は mean-softmax と同一）。符号は正で、CI が 0 を含まないのは全スコア変換で共通。
- **Writer 統制後（ΔW を切片込みで統制した R–S 偏相関、V / A / D）**:

  | スコア | V [95% CI] | A [95% CI] | D |
  |---|---|---|---|
  | 主解析 raw CSV | 0.420 [0.296, 0.536] | 0.327 [0.184, 0.450] | 0.232 |
  | 再計算 mean-softmax | 0.394 [0.268, 0.507] | 0.322 [0.179, 0.441] | 0.204 |
  | sum-softmax(T=1) | 0.355 [0.206, 0.481] | 0.233 [0.101, 0.354] | 0.164 |
  | sum T=0.5 | 0.262 [0.114, 0.397] | 0.135 [**−0.016**, 0.278] | 0.212 |
  | argmax | 0.244 [0.092, 0.394] | 0.247 [0.095, 0.395] | 0.244 |

  Writer との Δ 相関自体が高い（mean で r(ΔW,ΔR) = 0.843 / 0.892 / 0.974、r(ΔW,ΔS) = 0.810 / 0.899 / 0.968）。**Writer 統制後の偏相関は 0.14–0.42 に縮み、sum T=0.5 の A は CI が 0 を含む。どのスコアでも、結合の大部分は Writer と共有される変動であり、課題特異的な結合とは言えない。**
- **感情カテゴリー統制後の偏相関（V / A）**: 主解析 0.787 / 0.837、mean 0.784 / 0.836、sum T=1 0.857 / 0.889、argmax 0.374 / 0.375。
- **環境差とスコア方式の切り分け**（`summary.json` の `separation_environment_vs_scoring`）:
  - 環境差（G1 保存 CSV［iag-02］と主解析 raw CSV。同じ mean-softmax。主解析の実行環境の記録がなく、実行環境が違った可能性がある）: r(ΔR,ΔS) の差は最大 0.0016、CI 端の差は最大 0.0031、Writer 統制偏相関の差は最大 0.028。
  - スコア方式（同じ summed LL を別の変換にした差、再計算 mean に対して）: argmax を除いて最大 0.105（sum T=0.5 の V）、sum T=1 で V +0.073 / A +0.045 / D +0.004、argmax で −0.37〜−0.51。
  - 環境差は期待値・最頻値の個別の値には出る（Qwen Base の 40 刺激の環境差検証は decision_log 2026-11-13 の O2a。事後選定の探索的検証で、原因は未特定）が、**r(ΔR,ΔS) への影響（最大 0.0016）は、sum T=1 によるスコア方式の差（V で 0.073）の 1/40 以下**。ただし Writer 統制偏相関への環境差は最大 0.028 で、スコア方式の差（再計算 mean に対し sum T=1 で −0.04〜−0.09、T=0.5 で最大 −0.19）と同じ桁に近く、この量は環境差と切り離して強い主張に使わない。
  - 参考: 主解析データに対する R3 の argmax 結合は qwen_base V 0.441 [0.317, 0.558]、A 0.441（`r3_mode_flatness/…/r3_mode_coupling.csv`）で、G1 の argmax（V 0.441、A 0.442）とほぼ一致する。最頻値ベースの結合は、この環境差ではほとんど動かない。
- **一般化の範囲**: 以上は **Qwen Base 1 モデルのみ**（他モデルの G1-a は A-8b。検証済みは 4/8 モデルで、残りは未実施）。R3 では、32 の Reader/Self 検定のうち最頻値の平均変位が期待値と符号を異にするものが 6 件、最頻値がペアで変わる割合が 0–64.6% と、モデル・課題で大きく異なる（`r3_mode_flatness/…/summary.json`）。Qwen Base の結果から他モデルの頑健性を主張しない。
- **未検証**: 自由生成との比較、自然変化量（Clinical−Neutral）に対する相対値（G1 のスコア変換について）。V3 Gate の代替スコアリングは G1-b として別に実施した（D-2b。Qwen2.5-1.5B-Instruct のみ）。**V3 Gate の NO_GO（Qwen2.5-1.5B-Instruct、D-2）は G1（Behavioral）の結果では変更しない。G1 は Qwen Base の Behavioral のみを扱い、Gate の再評価は G1-b（D-2b）が担う。**

**A-8b. G1-a の 4 モデル比較（Behavioral の代替スコアリング。Qwen Base・Qwen Instruct・Gemma Base・OLMo Instruct）[正式再計算]**

根拠は `results/rebuttal/g1_scoring/` の次の 4 つの後処理 run。`g1_post_qwen_base_004/`、`g1a_post_qwen_instruct_003/`（GPU 本番 `g1a_qwen_instruct_001`）、`g1a_post_gemma_base_002/`（GPU 本番 `g1a_gemma_base_001`）、`g1a_post_olmo_instruct_002/`（GPU 本番 `g1a_olmo_instruct_001`）の `coupling.csv`、`sign_significance.csv`、`variant_summary.csv`、`verification.csv`、`summary.json`、`manifest.json`。これらは符号・有意性の集計を修正した後処理の再実行で、**旧 run と `coupling.csv` は完全に一致する**（数値・CI は同じ。旧 run は引用しない）。**検証済みは 8 モデル中 4 モデルのみ（Base 2 + Instruct 2）。残り 4 モデルは正式な比較が未完了（Llama Base、Gemma Instruct、OLMo Base は未実施、Llama Instruct は参考解析のみ）で含めず、4 モデルの結果から 8 モデルへの頑健性は主張しない。事後的な感度分析で、主解析を置き換えない。** **これは Behavioral の結果で、V3 Gate の NO_GO（G1-b、Qwen2.5-1.5B-Instruct のみ）とは別の検証であり、Gate の判定に何も加えない。**

**比較の 2 種類を区別する**（`sign_significance.csv` の `comparison_kind`。95% CI が 0 を含まないことを「有意」とする保存済み CI の読み取りで、新しい検定ではない。値や CI が NaN・無限の比較は評価不能（NA）とし、符号逆転・有意性の消失・出現に数えない）。
- **スコア感度（`score_sensitivity`）**: 同一 G1-a run の mean-softmax（期待値基準）と、同じ run の代替方式（sum-softmax の各温度、mode）の比較。スコア方式の効果だけを見る。mode は最頻値基準の結合を期待値基準の mean-softmax と比べる、読み出しが違う比較である。
- **主解析の再現性（`primary_reproducibility`）**: 同じ読み出し方式同士を run 間で比較。mean-softmax は主解析 raw CSV の期待値基準と、mode は主解析 raw CSV の最頻値列から作った最頻値基準（`coupling_primary_mode.csv`）と比べる。主解析に対応する読み出しがない sum-softmax は対象外。
- 件数（符号逆転 / 消失 / 出現、評価不能）: Qwen Base 感度 0/1/0、再現性 0/0/0。Qwen Instruct 感度 0/0/2、再現性 0/0/0。Gemma Base 感度 1/12/0、再現性 0/0/0。OLMo Instruct 感度 0/2/0（NA 3）、再現性 0/0/0（NA 3）。**感度の件数は温度・mode など互いに依存する変換の数で、独立な反証の数ではない。**

- **mean-softmax と sum-softmax（T=1）では、4 モデルの V・A・D すべてで Reader–Self Δ 結合 r(ΔR,ΔS) が正で、95% CI の下限も正**（192 ペア、seed 42、bootstrap 1000 回）。r の最小値は 0.590（Gemma Base の sum T=1 の V）、CI 下限の最小は 0.454（同）。mean-softmax の r は Qwen Base 0.807/0.866/0.955、Qwen Instruct 0.895/0.918/0.809、Gemma Base 0.813/0.782/0.938、OLMo Instruct 0.845/0.931/0.930（V/A/D）。温度スイープ（T=0.5〜32）を含む非 mode の 9 方式でも、r の CI 下限が 0 以下になったものは 4 モデルとも 0 件（OLMo Instruct の下限の最小は 0.638）。
- **4 モデル × 3 軸 × 2 方式（mean・sum T=1）の 24 比較は、独立した 24 件の検証ではない**。mean と sum は同じ summed LL の変換で、3 軸は同じ刺激と同じ ΔW を共有し、Qwen の Base と Instruct も同じ刺激セットを使う。「4 モデルで一貫して正」という記述にとどめ、24 件の確認とは書かない。
- **Writer 統制後は結合が大きく縮む**。mean/sum（T=1）の偏相関は 0.09〜0.47（Qwen Base 0.164〜0.394、Qwen Instruct 0.092〜0.255、Gemma Base 0.296〜0.382、OLMo Instruct 0.108〜0.474）で、生相関（0.59〜0.96）より大幅に小さい。**軸・温度によっては CI が 0 を含む**: Qwen Instruct の D は非 mode 9 方式中 8 方式（T=0.5 を除く）、OLMo Instruct の D は 9 方式すべて（mean [−0.051, 0.250]、sum T=1 [−0.007, 0.287]。主解析 [−0.046, 0.258] でも 0 を含む）。Qwen Base は sum T=0.5 の A、Gemma Base は sum T=0.5 の V（[−0.035, 0.482]）、sum T=4 の D（[−0.040, 0.466]）、sum T=8 の D（[−0.0006, 0.500]）。**OLMo Instruct の A 軸 Writer 統制は境界例で、sum T=1 が 0.145 [−0.013, 0.306]、sum T=2 が 0.162 [−0.006, 0.330] と CI が 0 をわずかに含む（同 run の mean-softmax は 0.195 [0.030, 0.372]、主解析は 0.185 [0.020, 0.362]）。点推定は同符号で、T=0.5 と T=4 以上は下限が正。T=1 と T=2 は隣り合う温度で、独立な 2 件ではない。**どのモデル・方式でも、結合の大部分は Writer と共有される変動であり、課題特異的な結合とは言えない**（A-8 と同じ解釈）。感情カテゴリー統制後の偏相関は mean/sum（T=1）で 0.72 以上の CI 下限（Qwen）、0.43 以上（Gemma Base）、0.65 以上（OLMo Instruct。非 mode の 9 方式）。
- **mode（最頻値）は同一 run の mean-softmax との感度比較で情報を失う。Gemma Base の mode では、同 run の mean-softmax で有意だった 9 比較（V/A/D × 生相関・Writer 統制・感情統制）すべてで CI が 0 を含み、有意性が消失した。さらに Writer 統制の V で符号が逆転した**（mean-softmax 0.382 → mode −0.028、CI [−0.354, 0.324]。0 に近く CI が広い。ノイズの範囲内）。mode の r(ΔR,ΔS) は 0.137/0.119/0.118（V/A/D、CI 下限 −0.21 前後）。これは感度比較であり、**主解析の mode との再現性比較では Gemma Base は 0 件**（mode の列は主解析とバイト単位で同一）。なお Gemma Base の mean-softmax は主解析と同値なので、主解析の期待値基準と比べても同じ件数になる。
- **OLMo Instruct の mode・V 軸は、Reader の Clinical–Neutral 差分 ΔR が全 192 ペアで定数（分散 0）のため、r(ΔR,ΔS) も Writer 統制・感情統制の偏相関も、CI を含めて定義できず NA である**。0 でも非有意でもない（符号逆転・消失・出現の件数にも入れていない。主解析の mode も同じ状態）。Writer・Self の ΔW・ΔS の差が出るペアも 2〜4 組のみで、V 軸の mode はほとんど動かない。他の軸は定義でき、mode の r は A 0.538 [0.417, 0.638]、D 0.475 [0.358, 0.577]（Writer 統制後 A 0.248 [0.084, 0.387]、D 0.127 [−0.007, 0.257]）。
- **mode の退化のしかたはモデルで異なる**。Gemma Base では (1,1,1) が最頻値の **89〜94%**（Writer 92.5%、Reader 88.8%、Self 93.8%）、(5,5,5) は 1% 未満で、異なる最頻値は 10〜13 種のみ。OLMo Instruct は (1,1,1) が 0% で、V 軸の最頻値が 5 に 98.5〜99.2% 集中し、(5,5,5) が 26.9〜42.1%（Writer 26.9%、Reader 42.1%、Self 30.2%）。mean-softmax の分布は一様に近く（Gemma Base の平均エントロピー 6.585、OLMo Instruct 6.577〜6.580、最大 6.592）、mode は分布の情報の大部分を捨てた読み出しである。Clinical と Neutral の最頻値が同じになる刺激が多いと考えられ、その場合 Δ にほとんど情報が残らない（Gemma Base ではペア単位の一致率は未測定で未確認）。**この結果から、潜在的な Reader–Self 結合の「不存在」も「存在」も断定しない。** 他モデルでの (1,1,1) の集中率は Qwen Base 69〜89%、Qwen Instruct 34〜53% で、**mode の退化が一般的かどうかは 4 モデルでは判断できない**（Qwen では mode の結合は CI が 0 を含まず保たれた: r 0.44（Base）、0.50〜0.60（Instruct））。
- **温度変更による有意性消失（Gemma Base の sum T=0.5 の V、T=4 の D、T=8 の D、いずれも Writer 統制。OLMo Instruct の sum T=1・T=2 の A、Writer 統制）は、CI が 0 付近の境界例で、独立した反証として数えない**。Gemma Base の点推定は 0.245〜0.275 で主解析（0.296〜0.382）と同符号、CI の下限は −0.035、−0.040、−0.0006。全方式は同じ summed LL の変換で、温度スイープは mean 側から argmax 側へ連続的に動かしたものなので、互いに依存する。Gemma Base の有意性消失 12 件（mode 9 + 温度 3）も、**独立した 12 件の証拠ではない**（実質的な区別は mean 系、sum の鋭さ、argmax の 3 つ程度）。
- **再現性と検証**: Gemma Base は m=15（VAD 729）で全候補同長、softmax(mean, T=1) と softmax(sum, T=15) の確率の最大差 1.3e-18、mode 不一致 0 件、全検証合格。OLMo Instruct は m=17、チャットテンプレートに実行日などの動的要素がなく、全検証合格（float32 同点の不一致 0 件）。Qwen Instruct は m=17、全検証合格。ただし Qwen Instruct では mode の 1 セル（`N-terror-d3-c4`・writer・D 軸）が、float32 保存値で上位 2 候補が厳密に同点（G1 本番は丸め前、再構成は先頭を選ぶ）で不一致になった。**検証ロジックは、この同点で説明できる不一致だけを許し（`explained_by_float32_tie`）、説明できない不一致が 1 件でもあれば不合格にする設計に変更した**（元の不一致数 1 は記録のまま。「丸めによる説明と整合的」という分類で、保存前の真の順位の証明ではない）。Qwen Base の `g1_post_qwen_base_004` は、この G1 本番に実行環境の記録がないため環境記録の検証だけ `--allow-missing-environment` で緩和している。
- **主解析との再現と環境差**（実行間の差で、上のスコア感度とは別）: Gemma Base の期待値の最大差は 8.9e-16、mode 不一致 0 件で、主解析の raw CSV とバイト単位で同一だった。OLMo Instruct は期待値の最大差 0.0099（Self・V）、mode 不一致 35/4320 件（0.8%）で、符号は系統的でない（数値ノイズ型）。Qwen Instruct は 0.0151、mode 64/4320 件、Qwen Base は 0.0141（mode 22–24/1440 組が軸により異なる）。**再現性に差が出る理由、および Qwen の環境差の原因（GPU・ドライバ・カーネル等）は不明**。主解析の manifest にはホスト・GPU・transformers の記録がなく、同一ハードウェアだったかも確認できない。
- **一般化の範囲**: 4 モデル（Qwen 2 + Gemma 1 + OLMo 1、Base 2 + Instruct 2）のみ。Llama Base・OLMo Base・Gemma Instruct は未実施、Llama Instruct は参考解析のみで、残り 4 モデルは正式な比較が未完了。**V3 Gate の NO_GO（G1-b）は 1 モデル（Qwen2.5-1.5B-Instruct）の結果で、Behavioral の G1-a とは対象も指標も異なる。G1-a の結果は Gate の判定を変更せず、Gate の頑健性の根拠にもならない。**
- **Llama Instruct（`g1a_llama_instruct_001` → `g1a_post_llama_instruct_002`）は参考解析のみで、上の 4 モデル比較に含めない**。内部検証（再構成・同点分類・T=m 等価性）は合格したが、主解析とのプロンプト同一性が未確認である。Llama-3.2 のチャットテンプレートは実行日（`Today Date: …`）をプロンプトに挿入し、G1-a は `13 Nov 2026`（保存済みプロンプトのハッシュで確認）、主解析は実行日が記録されておらず、日付差の可能性がある。**主解析との再現性の差（期待値最大差 0.118、最頻値不一致 2202/4320、再現性比較で有意性の消失 2・出現 2。split 別の mode 不一致率はどの split でも高く、clinical 47.3%、neutral 52.2%、moderate 50.7%、complex_neutral 61.1%、偏りがないとは言えない）は、日付差の可能性を含み、スコア方式の効果と区別できない**ため、主解析の再現性や代替スコアの感度の証拠として使わない。同一 run 内の感度比較（符号逆転 1 は mode の A 軸 Writer 統制：mean-softmax −0.159 → mode +0.312）のみ参考値とし、4 モデルの結論には入れない。

### B. 行動的相関（T6）

**B-1. 定義と論文値 [既存]**
- 定義は App. D.11（paper.txt 3074–3186）。ΔR_i = R(x^C_i) − R(x^N_i)、ΔS も同様に取り、r∆ = Pearson(ΔR, ΔS)。192 ペア、ペア単位ブートストラップ。
- 実装は `behavioral/analysis/summarize_behavioral_aipsy.py` L316–345。
- 結果は `behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_coupling_rq4.csv`（論文 Table 14）。範囲は 0.559 [0.444, 0.660]（OLMo Base V）〜0.931（OLMo Instruct A）。
- 192 ペアの構成は 8 感情 × 6 ドメイン × 4 バリアント。ドメイン 1–3 は感情ごとに固有、4–6 は 8 感情で共通。項目単位の値とラベルは raw に保存済み。

**B-2. カテゴリー統制 [正式再計算: R2（8 モデル × V/A）、語数は R2b]**
- 感情カテゴリーを統制した偏相関は r = 0.543–0.927、感情×ドメインの 48 セル統制でも 0.483–0.940（CI 下限はすべて > 0）。
- 感情別の相関（n=24 ずつ、V/A の 128 個）は、負が 0 個で、FDR q<0.05 が 123 個（V 63、A 60）。
- 感情カテゴリーが説明する Δ 分散（η²、Reader と Self、V/A）は 2.7–32.1%。
- 語数差（ΔWC）だけ、または ΔWC＋感情を調整しても、r(ΔR,ΔS) はほとんど変わらない（Δr = −0.04〜+0.05、R2b。本文から再計算した語数・文字数・文数でも 0.05 未満、R2c。B-7）。**ただし語数交絡が排除されたとは言えない**（B-7）。
- → 査読者の言う「同じ感情カテゴリーを認識しているだけ」という説明は退けられる。

**B-3. 課題非特異性（新たな弱点）[正式再計算: R2。下表と範囲は `r2_long.csv` の値]**

| model | dim | r∆（論文） | ペア入替 null の平均 r | r(ΔW, ΔR) | Neutral 文のみの r(R, S) | SD(ΔR) |
|---|---|---|---|---|---|---|
| qwen_base | V | 0.809 | 0.845 | 0.833 | 0.845 | 0.017 |
| qwen_base | A | 0.866 | 0.862 | 0.891 | 0.833 | 0.023 |
| olmo_base | V | 0.559 | 0.669 | 0.883 | 0.556 | 0.036 |
| llama_instruct | A | 0.754 | 0.814 | 0.817 | 0.773 | 0.060 |
| gemma_instruct | A | 0.780 | 0.838 | 0.807 | 0.839 | 0.172 |

- Writer 課題の変化量も Reader・Self と同程度以上に相関する。ΔW と感情を統制した R–S 偏相関は −0.169〜0.448 まで下がる（R2、V/A の 16 検定。B-6）。
- 感情を含まない Neutral 文だけで見ても、R と S の生スコアは相関する（V 0.524–0.901、A 0.626–0.933）。
- Clinical i と無作為に選んだ Neutral j で Δ を作っても、r は matched の場合とほぼ同じか、それより高い。
- → **matched-pair 設計は結合係数にほとんど寄与していない**。同じ本文・同じ候補形式を条件とすることで生じる、課題に依存しない共通変動が有力な対立仮説である。

**B-4. 人間評価との対応・用量反応・特異性 [既存]**
- EmoBank（`behavioral_emobank_metrics.csv`）: gemma_base と olmo_base は Reader・Self とも r≈0（−0.013〜0.053）。Qwen は Reader V で 0.47 / 0.59。
- RQ1 で期待方向に FDR 有意だったのは Reader 8/16、Self 8/16。逆方向の有意が 3 件。
- RQ2 の用量反応は 32 中 1 件だけ成功（Llama Instruct Reader A）。Self は 0/16。
- RQ3 の特異性は、Clinical > Complex Neutral が 8/32、逆が 11/32。

**B-5. 既存の統制の範囲**: V1 Phase B（意味統制）は内部表現のデコード可能性に対する統制で、Behavioral の結合には適用されていない。N も小さい（Paraphrase 8、Outcome Reversal 18）。Matched-Plain は V2 用である。→ 既存のどの統制も「共通の本文処理」と「共有された感情処理」を区別していない。

**B-6. R2 の正式 run の値と G1 での追試 [正式再計算]**（`results/rebuttal/r2_behavioral_coupling/20261112T083127Z_bb1560c_b9bc01dc_96110ab5/`、`r2_long.csv`・`summary.json`・`manifest.json`。公表値の再現は r 差 1.3e-15）
- 8 モデル × V/A（16 検定）: r∆ = 0.559–0.931（CI 下限はすべて > 0）、感情統制の偏相関 0.543–0.927（同）、感情×ドメイン 48 セル統制 0.483–0.940（同）。
- Writer（ΔW）統制後の R–S 偏相関は −0.153〜0.432、感情も統制すると −0.169〜0.448。CI 下限が 0 を超えるのは 16 検定中 14（感情も統制で 13）。負の点推定が 2 件（Llama Instruct A −0.153、OLMo Base V −0.116。いずれも CI は 0 を含む）。
- Qwen Base（V / A / D）: r∆ 0.809 / 0.866 / 0.956、Writer 統制後 0.420 [0.302, 0.527] / 0.327 [0.192, 0.447] / 0.232 [0.095, 0.356]、ペア入替 null の平均 r 0.845 / 0.862 / 0.955、Neutral のみの r(R,S) 0.845 / 0.833 / 0.942。
- G1 の Qwen Base 後処理（A-8）は、スコアを変えても上の「Writer 統制後に縮む」という構造が残ることを示す（Writer 統制後の偏相関 0.14–0.42）。**結合の存在は頑健だが、課題特異性は示せない**。これは Qwen Base の確認で、A-8b の 4 モデルでも同様だが、残りのモデルには一般化しない。

**B-7. 語数交絡の感度分析 [正式再計算: R2b `results/rebuttal/r2b_wordcount_control/r2b_wordcount_001/`、`r2b_long.csv`・`r2b_wide.csv`・`r2b_wordcount_descriptives.csv`・`verification.csv`・`summary.json`・`manifest.json`。解析仕様は実行前に `docs/decision_log.md`（2026-11-13）に記録。事後的な感度分析で、主解析を置き換えない]**
- 方法: R2 と同じ 192 組、ΔWC = word_count(clinical) − word_count(neutral)。r(ΔR,ΔS) を、C0 無調整、C1 ΔWC、C2 ΔWC＋感情、C3 ΔWC＋ΔW（Writer）、C4 ΔWC＋感情＋ΔW で比較。seed 42、ペア再標本 1000 回、95% CI、再標本ごとに調整を再推定。Δr = 無調整 − 調整後（同じ再標本から作る対応のある CI）。主解析は 8 モデル × V/A の 16 組、D は参考。検証 210 項目すべて合格（R2 の無調整 r の再現を含む）。
- **ΔWC のみ（C1）または ΔWC＋感情（C2）**: Δr = −0.036〜+0.019（C1）、−0.041〜+0.052（C2）。Δr ≥ 0.05（記述的目安）は C2 の olmo_base/A の 1 組のみ。無調整の r は 0.559〜0.931。
- **ΔWC＋Writer（C3）、ΔWC＋感情＋Writer（C4）**: 偏相関は C3 で −0.118〜0.436、C4 で −0.131〜0.460。Δr は 16 組すべてで正で（C3 0.228〜0.873、C4 0.201〜0.885）、Δr の CI も 0 を除く。CI 下限が 0 を超えるのは C3・C4 とも 14/16（BH-FDR の q<0.05 も 14/16）。llama_instruct/A（C4 −0.131 [−0.290, 0.023]）と olmo_base/V（C4 −0.124 [−0.272, 0.022]）は点推定が負で CI が 0 を含む。**Writer を調整すると結合は大きく弱まる**（B-6 の R2 の値と同じ傾向）。
- **低下は語数ではなく Writer の調整によるもの**: C3・C4 の値は R2 の保存値（`partial_dW`、`partial_dW_plus_emotion`）との差が C3 で −0.009〜+0.071、C4 で −0.015〜+0.046。これは 2 つの保存 CSV を読み比べた派生値で、R2b の出力ファイルにはない。
- ΔWC の分布（8 モデル共通。刺激が同じ）: 平均 5.2、SD 10.9、範囲 −11〜37、正が 67.7%、0 が 6 組、感情が説明する分散 η² = 0.156。ΔWC と ΔR・ΔS・ΔW の相関（V/A）は −0.444〜0.317、−0.208〜0.241、−0.482〜0.181 で、多くは小さい。例外は olmo_base/V（ΔR −0.444、ΔW −0.482）など（記述統計で、FDR の族に入れていない）。
- 探索的（q なし）: ΔWC の 2 乗を加えた E1 の偏相関は −0.123〜0.464、ln 語数比に置き換えた E2 は −0.130〜0.462。
- **限界**: 語数交絡が排除されたとは言えない。語数は文の長さの 1 つの指標で、文数・トークン数・内容の長さは調整していない。R2b は保存済み `word_count` 列をそのまま使った（この列は本文の空白区切りの語数と、4 split の 480 文で 48.3% しか一致しない参考値）。この点は R2c（下記）で、clinical・neutral の 384 文について本文から再計算した語数・文字数・文数でも確認した。Δr の 0.05 は記述的な目安で、同等性の基準ではない。CI は層別なしのペア再標本で、R2 の感情層別 CI とは取り方が異なる。Qwen Base を含む 8 モデルの解析で、G1（Qwen Base のみ）とは別。
- **R2c（本文から再計算した語数・文字数・文数。`results/rebuttal/r2c_wordcount_recomputed/r2c_wordcount_001/`。事後的な感度分析で、R2b の保存結果を置き換えない）**: 保存済み `word_count` と本文の空白区切りの語数の一致率は、clinical・neutral の **384 文で 60.2%**（Pearson 最小 0.846）。R2b の 48.3% は **4 split の 480 文**で、母集団が異なる別の値。語数（主）の Δr は C1（ΔWC のみ）−0.026〜+0.009、C2（＋感情）−0.033〜+0.033 で、16 組すべて 0.05 未満（R2b の保存値版で 0.05 以上だった C2 の olmo_base/A +0.052 も、再計算版では 0.05 未満）。C1・C2 とも 16/16 で CI 下限 > 0。文字数（C1 −0.009〜+0.014、C2 −0.017〜+0.027）・文数（C1 −0.015〜+0.019、C2 −0.033〜+0.042）でも Δr は 0.05 未満。Writer を加えた C3・C4 は、語数の定義によらず 16 組すべて Δr ≥ 0.19（最大 0.90）と大きく下がり、これは語数ではなく Writer の調整による（R2b から変わらない）。C4 で CI 下限 > 0 が残るのは語数 14/16・文字数 12/16・文数 14/16。**語数交絡が排除されたとは言えない**（語数・文字数・文数は文の長さの指標で、トークン数や内容の長さは調整していない。Δr 0.05 は記述的な目安で、同等性の基準ではない）。

### C. 表現整列と因果介入（T3）

**C-1. V1 E2 [既存＋正式再計算: R5 `r5_v1_alignment/20261112T083215Z_bb1560c_b9bc01dc_ebf71a3f/`、`e2_decomposition.csv`]**
- 実装は `v1/primary/run_phase_a.py` L423–581。Procrustes は **train fold のみで学習しており leakage はない**（L517–530）。
- Qwen Base V の L15 の行（`v1/results/derived/v1_phase_a/qwen_base/e2_emobank_geometry.csv`）は次のとおり。
  - 直接転移 R→S = −52.885、RSA = 0.900、整列後 = 0.162、gain = 0.590（Table 19 と一致）。
  - 同じ行の未報告の列: **タスク別標準化（オフセット・スケール補正のみ）= −4.709**、PCA-direct（回転なし）= −0.428、within-task R² = −0.988 / −0.971。
- → 大きな負の R² は、主に**タスク間のオフセット・スケールの不一致**と、**全次元 Ridge（n≈800 < D）の過学習**による。同じ関数内の within-task R² も負であり、Table 19 の Direct 列は同じタスク内でもデコードできない probe で測られている。
- **Table 19 の行は、各モデル×軸で gain が最大の層を事後選択している**（`scripts/summarize_v1_internal_sharing.py` L166）。→ gain が誇張されている（**D**）。
- [正式再計算: R5] E1 の Reader ピーク層（alignment gain を見ずに決めるが、同じ EmoBank で選んだ層）では、回転なしの PCA-direct の Valence R² は 8 モデル中 7 で正（例: Qwen Base 0.282、OLMo Base 0.351）。**Gemma Instruct は −0.162 で負**。Arousal は −0.097〜0.068 と小さい。回転による上乗せ（alignment gain）は Valence で 0.011–0.114、Gemma Instruct だけ 0.403。全層で見ると、gain が正の層の割合は 84.6–100%（`all_layers_summary` 行）。

**C-2. E4 [既存]**
- 実装は `v1/primary/run_phase_c.py`。注入は Δh_R = h_R,clin − h_R,neu を prompt-end 1 トークンに足す（`add`）方式で、整列・ノルム正規化はしていない。
- 全 8 モデル・全層・全 α で、方向を揃えた specificity は FDR 有意にならなかった。
- **Table 22 は Primary 層を報告していない**（重大な訂正事項）。`v1/scripts/build_paper_summary.py` L681 が `df_a1.iloc[0]`（α=1 の先頭行＝最小層）を採っている。
  - 例: Qwen Base の表の値は L11 のもので、Primary（`is_confirmatory=True`）は L12（本資料作成者が CSV で確認済み）。
  - 結論（非有意）は Primary 行でも変わらない。
- **陽性対照が機能していない**: Self→Self（α=1）の効果も小さく（|効果| の中央値 5.4×10⁻⁴、16 条件の範囲 6×10⁻⁵〜2.7×10⁻³）、Transfer Ratio は全行で計算不能（|E[S→S]|<0.05、paper.txt 4740–4745）。
- clean な Clinical−Neutral の Self 出力差自体が 10⁻² 程度で、移すべき信号の上限が小さい。
- → **E4 の null は、交換可能性の否定ではなく「判定不能」として扱うべき**である。

**C-3. オフセットと方向 [正式再計算: R5 `e4_injection_vector_diagnostics.csv`]**
- E4 は差分注入なので、タスクの平均オフセットは構成上相殺される。
- Primary 層での cos(Δh_R,i, Δh_S,i) の平均は、matched で 0.571–0.957（Gemma Instruct が最小）、random donor で 0.069–0.143。
- Discovery で学習した Procrustes を適用しても、注入ベクトルの相対誤差（matched、平均）はほぼ変わらない（生 0.287–0.866 → 整列後 0.283–0.843）。
- → 座標系の不一致は、E4 が null になった主因ではない可能性が高い（推論）。

**C-4. Off-manifold [正式再計算: R5 `e4_injection_mahalanobis.csv`、α=1]**
- Ledoit-Wolf による簡易な Mahalanobis 距離（Discovery の Self 状態で推定、閾値は実在 Self 状態の 95 分位）で見ると、matched の R→S 介入の平均距離は、実在の Self 状態の平均の 1.04–1.38 倍。閾値を超える割合は、8 モデル中 5 モデルで 6–10%、OLMo Instruct 24%、Qwen Base 34%、Gemma Instruct 67%（閾値は実在 Self 状態の 95 分位なので、実在 Self 状態の約 5% が定義上超える）。Procrustes 整列後は一部で低下（Qwen Base 34→20%、Gemma Instruct 67→49%）。**したがって「おおむね分布内」とは言えない**（モデルによる）。
- random donor（α=1）の超過率は 69–92%。→ matched と random の比較は、分布条件が揃っていないという別の問題がある。α=2 は今回の確認では未集計（旧版の記述を削除）。
- R5 の限界（`summary.json`）: hidden_dim（1152–2048）が推定点数 192 より大きく、Mahalanobis 距離は縮小推定に強く依存する目安にとどまる。
- 主解析に on-manifold の診断はない（`src/affective_empathy_eval/diagnostics.py` は legacy でのみ使用）。

**C-5. V2 の整列 patching [既存]**
- Procrustes で整列した patching の recovery AUC は −0.011〜+0.001 でほぼ 0（`v2/results/derived/v2_distribution_recovery_summary.json`）。
- ただし整列写像は Base 状態を Instruct 座標へ写すので、**純粋な回転仮説の下でも recovery≈0 になりうる**。paper.txt 7118–7119 の「cannot be reduced to a simple linear coordinate mismatch」は論理的に強すぎる（**D**）。

**C-6. 強すぎる推論の箇所（paper.txt）**: 28–30（Abstract）、297–301（§4.2）、413–417（Discussion）、462–463（Conclusion）、5331–5333（App. J）、7118–7119（V2）。適切に限定された文は 4766–4772（H.22）にあるので、これを本文へ移す。

### D. V3 State Induction Gate（T2）

**D-1. 定義**
- 層は `--relative-depth` 既定 0.5、`l = round(d·(L−1))`（`run_rq1_state_induction.py` L80–85, L913–919）。Qwen2.5-1.5B では layer 14（実際の d=0.5185）。位置は Self プロンプトの prompt_end。
  - 「prespecified」はコードの既定値として事前に固定したという意味で、外部登録ではない。RQ2 のマップより前に固定されていた。
- RQ1 の方向は [V_R, A_R] → H の多出力 Ridge（encoding 方向、α=1）（`src/affective_empathy_eval/interventions.py` L63–99）。
- RQ2 の方向は各 (l, t) で H → Reader スコアの単変量 Ridge（decoding 方向、α=10、3-fold）（`v3/primary/run_rq2_spatiotemporal_maps.py` L459–468）。
- 両者は回帰の向き・α・同時推定か単独推定か・位置（prompt_end / 候補上の 6 段階）・刺激・α 範囲・n（58 / 15）が異なる。**56jh-W5 の指摘は事実**。
- 方向ベクトルは保存されていないので、RQ1 と RQ2 の方向の cos は計算できない（**C**）。保存されているのは RQ1 内の Reader 方向と Self 方向の cos（V 0.846、A 0.949）だけ。

**D-2. Gate の全数値（Qwen2.5-1.5B-Instruct、L14、prompt_end、n_test=58）[既存]**
出典: `v3/results/raw/v3_rq1_results.json`。CI 下限は `v3/results/derived/v3_gate_decision.json` と照合済み。

| 指標 | V 点推定 [95% CI] | A 点推定 [95% CI] | 閾値 | 判定 |
|---|---|---|---|---|
| Sufficiency γ | 0.00129 [0.00043, 0.00212] | 0.00017 [−0.00005, 0.00039] | CI_low > 0.1 | ✗ / ✗ |
| Specificity S | −0.00147 [−0.00248, −0.00044] | −0.00011 [−0.00042, 0.00022] | CI_low > 0.05 | ✗ / ✗ |
| Endogenous AR | −0.0075 [−0.0366, 0.0216] | 0.0082 [0.0013, 0.0162] | CI_low > 0.05 | ✗ / ✗ |
| Topic TVD | 0.0036 [0.0031, 0.0043] | 0.0039 [0.0033, 0.0045] | CI_high < 0.15 | ✓ / ✓ |
| 判定 | NO_GO | NO_GO | | 全体 NO_GO |

- 平均の用量反応（α = −1…1）は単調でない（V: −0.0029, −0.0009, 0, −0.0002, −0.00006）。
- 同じ SHA・seed の別の本番 run（`v3/results/archive/20260921T035455Z_v3_rq1_gate_qwen.json`）も NO_GO。run 間の差は効果量と同じ桁で、bf16 の非決定性が原因と推測される。
- **閾値の感度**: Specificity の CI 下限は両軸とも負なので、**閾値を 0 にしても判定は NO_GO**。ただし Sufficiency 単独なら、V は閾値 0 で通る（CI 下限 0.00043 > 0）。
- **[正式再計算: R1 `results/rebuttal/r1_v3_gate/20261112T082041Z_bb1560c_b9bc01dc_6004e733/`（manifest status=completed。`gate_criteria_all_runs.csv`、`threshold_sensitivity.csv`、`summary.json`、`gate_table_appendix_q.tex`）。事後的な感度分析で、事前に指定した判定は変更しない]**
  - 保存済みの Gate 判定の再計算は、primary と replicate_1 の両 run で保存値と一致（V・A・全体とも NO_GO、`summary.json` の `decision_checks`）。
  - Specificity の CI 下限は、primary V −0.00248、A −0.00042、replicate_1 V −0.00179、A −0.00048 で、4 つすべて負。
  - 閾値の格子: Sufficiency・Specificity の閾値を自然変位（V 0.0722、A 0.0851）の 0、5、10、25、50、100% とし、Endogenous の閾値を 0、0.01、0.025、0.05 とした 96 設定（2 run × 2 軸 × 24）。**GO になった設定は 0 件**。Specificity が通った設定は 0/96（CI 下限の最大は −0.00042）。Sufficiency が通ったのは 12/96 で、すべて閾値 0（自然変位の 0%）の設定（primary V、replicate_1 の V と A）。Endogenous が通ったのは 6/96 で、primary の A、Endogenous 閾値 0 のときだけ。
  - 事前指定の Sufficiency 閾値 0.1 は自然変位の 1.39 倍（V）、1.18 倍（A）。Sufficiency の点推定は自然変位の 1.8%（V）、0.2%（A）。
  - **注意**: R1 は、主解析のスコアで得た推定値に対して閾値だけを変えた検証である。**スコアを変えて Gate を再評価する G1-b（次の D-2b）とは別の検証で、R1 の結果は G1-b の代わりにならず、G1-b の結果も R1 の代わりにならない。** 閾値感度で NO_GO が維持されることは、代替スコアで NO_GO が維持されることを意味しない（逆も同じ）。

**D-2b. G1-b: V3 Gate の代替スコアリング（Qwen2.5-1.5B-Instruct のみ）[正式再計算]**

根拠: `results/rebuttal/g1_scoring/g1b_qwen_001/`（GPU 本番。manifest status=completed、bfloat16、attention=sdpa、構造チェック合格）と `g1b_post_qwen_001/`（CPU 後処理。manifest status=completed、`summary.json`・`verification.csv`・`gate_decisions.csv`・`gate_quantities.csv`・`variant_effects.csv`・`recalibration_descriptive.csv`・`reconstruction_vs_rq1_results.csv`）。L14、prompt_end、n_test=58 は D-2 と同じ。**事後的な感度分析で、事前登録した確認的分析ではなく、主解析の Gate 判定（NO_GO）を置き換えない。**

- **何を変え、何を固定したか**: 変えたのは候補ごとの対数尤度からの**スコア方式**だけ。閾値は主解析の絶対閾値（Sufficiency 傾き ≥ 0.1、Specificity 差 ≥ 0.05、Necessity 減衰率 ≥ 0.05、Topic TVD ≤ 0.15。bootstrap 1000、95% CI）を全方式で維持した。**方向 d_V・d_A は主解析（mean-softmax の Reader 予測を目標とした ridge）で推定済みのものに固定し、h_std・mu_neu・train/test 分割・対照方向・介入位置・強度・層も固定した。** 各スコア方式で方向を推定し直した場合の結果は分からない。
- **12 種類のスコア方式の内訳（`summary.json` の `variants`）**: mean_softmax（主解析の再現）、sum_softmax（T=1）、mode（summed LL の argmax）、mode_mean（token 平均の argmax）、sum_softmax の温度 T = 0.5、2、4、8、15、17、32、および T=12（VA 候補長 m=12 のとき mean_softmax と同値であることの確認用）。**この 12 には重複がある**: VA 空間は全候補が同長なので、sum_softmax_T12 ≡ mean_softmax、mode ≡ mode_mean（検証値 1.0e-17 と 0。`verification.csv`）。したがって VA 空間で独立なスコア方式は 10 通りで、「12 通りの独立な検証」とは書かない。Topic 候補は 6〜7 トークンで長さが違い、mode と mode_mean は Topic の 1.1%（174 記録中 2 件相当）で argmax が異なる。
- **結果（事実）**:
  - 12 方式すべてで Gate 判定は NO_GO（V・A とも NO_GO）。主解析の mean_softmax の判定と一致。
  - Dose-response（Sufficiency）、Specificity、Endogenous relevance（Necessity）は、全方式で V・A とも不合格。Topic control は全方式で V・A とも合格。**判定基準の個別の合否が mean_softmax から変わった方式は 0 件**（`gate_decisions.csv` の `all_criteria_flags_match_mean_softmax` が全方式 True）。
  - 数値の例: Sufficiency の傾きの点推定の最大は V 0.0054（sum_softmax T=1）、A 0.0276（mode、CI [−0.021, 0.072]）で、閾値 0.1 に届かない。Specificity の CI 下限の最大は V 0.0（mode。点推定も CI も 0）、A −0.0002（sum T=32）で、閾値 0.05 に届かない。Necessity の CI 下限の最大は V 0.0090（sum T=32）で、閾値 0.05 未満。Topic TVD の CI 上限の最大は V 0.0099、A 0.0517（mode_mean）で閾値 0.15 以内。
  - 閾値を自然変位比で比例させた記述的な表（`recalibration_descriptive.csv`、Gate 判定ではない）でも、24 行（12 方式 × V/A）のうち Sufficiency・Specificity・Necessity が通った行は 0。
- **解釈の範囲（事実と仮説を分ける）**:
  - **mode の V は「弱い効果」ではなく「効果がまったく出ない」**: mode では V の自然変位が 0.0、介入による移動も 0.0、Necessity の減衰率を計算できる標本が 0 件（`variant_effects.csv`）。粗い最頻値が動かないため、Valence の NO_GO は構造的にそうなる面がある。mode の結果を「効果が小さいことの証拠」とは読まない。
    - 仕組み（保存済みの summed LL の argmax を読んで確認）: テスト 58 行で、clean_neu・clean_aff・ablate_subspace のいずれも、argmax の候補の Valence は全行 5。Arousal は 5・6・7 に分かれる（候補の並びは Valence が外側、`build_va_candidates`）。したがって |clean_aff − clean_neu| の V は全行 0 で、自然変位の平均が 0。Necessity は自然変位 > 0.05 の行だけを使う（`g1_postprocess_v3_gate.py` L319）ので標本が 0 件になる。介入による V の移動 0.0 は `variant_effects.csv` の値で、介入条件の argmax までは再確認していない。
  - **スコア方式で自然変位の大きさが変わる**: Qwen の V・A の自然変位は mean_softmax で 0.0722・0.0858、sum_softmax（T=1）で 0.109・0.320、sum T=32 で 0.028・0.033。絶対閾値 0.1 は方式ごとに自然変位に対する相対的な厳しさが違う。この点は上の記述的な再較正の表で見ているが、Gate 判定とは別。
  - Topic control の合格は、D-2 と同様、介入がほとんど何も変えていないことの裏返しでもある（Topic 候補分布が平坦なほど TVD は構造的に小さい）。
  - 「NO_GO が 12 方式で維持された」は、Qwen2.5-1.5B-Instruct の Gate、固定した方向、この 1 部位・1 手法・prompt_end の条件での結果である。方向を推定し直す G3、他モデル、他の部位には一般化しない。
- **検証**: 後処理の hard check は全項目合格（`verification.csv`、`summary.json` の `all_checks_passed=true`、`failed_checks=[]`）。確率和 1、VA 候補長一定、T=m の同値性、構造（VA 2182・Topic 174・train 134 行・test 58 行）、V3 設定との閾値一致、bfloat16、コード SHA-256 の記録。
  - **同じ run の `rq1_results.json` との再構成誤差は 2.16e-15**（許容 1e-6）。判定・チェックリストの真偽も完全一致。これは、**CPU 後処理が、同じ GPU run が自分で出した Gate 量を保存済みの対数尤度から正しく組み直せること**の検証である。**主解析の再現を意味しない**。
  - **主解析 `v3_rq1_results.json` との比較は参考値**（別時刻・別コミット。主解析の GPU・ノードの記録がなく、G1-b と同一かは不明）: 判定は NO_GO で一致、数値の最大絶対差は 0.0082909646（`summary.json` の `max_abs_diff_vs_primary_v3_rq1_results`）。**この最大値は Necessity（`attenuation_ratio_v_ci`、Valence 軸）の CI 上限**で、主解析 0.021596 に対し G1-b の run `g1b_qwen_001`（mean_softmax）は 0.029887（`g1b_qwen_001/v3_gate/qwen/reproducibility_vs_primary.csv` で確認）。Gate の 8 量すべてで差があり、点推定の差は最大でも 0.0063（同量）。一致の許容は設けていない。原因（GPU・環境・非決定性）は未特定で、保存結果から断定できない。Sufficiency V の CI 下限は主解析 +0.00043、G1-b 再計算 −0.00015 で 0 をまたぐ位置が違う（どちらも閾値 0.1 には遠い。D-2 の「Sufficiency 単独なら V は閾値 0 で通る」は主解析の値に基づく）。
  - **自然変位の 0.0851（R1）と 0.0858（G1-b）は同じ量ではない**: R1 の値は RQ3 の媒介解析 `v3_path_mediation_qwen.json` の `confirmation.total_affective_shift.mean`（Confirmation 96 ペア全体の平均）。G1-b の `natural_shift_mean_a` は、RQ1 のテスト 58 行での |clean_aff − clean_neu| の平均（コード読み取り: `g1_postprocess_v3_gate.py` L318・L746）。標本も run も別なので、差 0.0007 に環境差を持ち出す必要はなく、**環境差が原因とは言えない**。V の 0.07218（R1）と 0.07217（G1-b）がほぼ一致したのは、この違いからは説明できず、偶然の近さとして扱う。
  - Reader 側の確認: 12 方式のうち mean_softmax ≡ sum_softmax_T12 と mode ≡ mode_mean が同値なのは **VA 空間の Gate 量（slope・specificity・attenuation）だけ**（差 ≤ 1e-14）。Topic TVD は Topic 候補長が 6〜7 で違うため同値でなく、値が異なる（mean_softmax と T12 で V 0.0037 対 0.0021、mode と mode_mean で A 0.0 対 0.017）。判定には影響しない。
- **`summary.json` の `not_verified` について**: 第 1 項目（「実データでの再現性…GPU 本番 run の rq1_results.json との一致で初めて検証される」）は、スクリプトに固定で書かれた文言で、本番 run の後も出力される。実際にはその検証は成功している（同じ run との一致 2.16e-15、`reproducibility_verified_against_same_run_rq1_results=true`）。この項目は「未検証が残っている」ではなく**「古い注意書きが残っている」**と読む。一方、第 2・第 3 項目（方向の推定し直し、Topic の長さ違いの扱いの一般性）は今も未検証である。詳細は §6.4。
- Topic の合格は、介入がほとんど何も変えていないことの裏返しでもある。分布が平坦なので TVD は構造的に小さい。
- **Appendix Q は見出しだけで中身がない**（paper.txt 8928 の直後が 8932「R V3 DISCUSSION」）。R 節には壊れた参照「Table ??」がある（8978）。
  - 表は `iclr2027/tables/v3_gate_decision.tex` ほかに存在し、旧稿 `iclr2027/iclr2027_conference2.tex` L8268–8271 では `\input` されていた。**英語の投稿版に移す際に抜け落ちたもの**。
  - 既存の表にもラベルの誤りがある（"Specificity (β₁)"、"Endogenous (M)"）。また点推定と CI 上限が載っていない。

**D-3. 0.74–0.78 の根拠 [既存]**（`v3/results/raw/v3_discovery_spatiotemporal_maps_qwen.json`、n=15）

| site | C_V | γ_V | C_A | γ_A |
|---|---|---|---|---|
| L14 (d=.519), candidate_start | 0.0036 | 0.0006 | 0.0017 | −0.0002 |
| L20 (d=.741), pre_V | 0.0327 | 0.0333 | – | – |
| L21 (d=.778), pre_A | – | – | 0.0570 | 0.0559 |

- prompt_end に近い candidate_start では、全層で C_V ≤ 0.0086、C_A ≤ 0.0024。大きな効果は**採点される数字の直前のトークン（pre_V / pre_A）**と L16–24 の組み合わせに限られる。
- RQ3 の Discovery 半分（Confirmation と分離した 96 ペア）で decoding 方向（Ridge、α=10）を推定し、同じ Discovery から層化抽出した 16 件の刺激に prompt_end の全層で注入した効果は最大 0.0055 にとどまる（Qwen2.5-1.5B-Instruct、Self タスク、α=1.0）。追加検証（同一 commit・モデル revision・seed・データ。H100 系 GPU 2 回。元の実験の実行 GPU は個別未確認）: NVIDIA H100 NVL（正式採用、2026-11-16）は最大 0.0053・最大層 L3（28 層の最大絶対差 約 0.0019）、NVIDIA H100（先行の 1 回、2026-11-15）は最大 0.0055・最大層 L6（最大絶対差 約 0.0015）。完全再現は未達で、原因は未特定。代表の選択は 2 回の結果を見た後で、事前基準ではない。16 件は方向推定に使った 96 ペアの内側にあるため、方向推定と評価は独立ではない（in-sample）。他の 3 family（Llama 3.2・Gemma 3・OLMo 2 の Instruct）の H2（decoding 方向、prompt_end、各 25 件）の Sufficiency の傾き（用量 α に対するシフトの OLS 傾き）は、6 条件（3 family×Valence・Arousal）で絶対値が 4.3×10⁻⁵〜3.2×10⁻³（中央値は約 1.0×10⁻³）。95% CI が 0 を含まないのは Llama の 2 条件（Valence 0.0032、Arousal 0.0018）だけで、残り 4 条件は 0 を含む。傾きは用量あたりの値で、Qwen の 0.0055（α=1.0 の全層の最大シフト）とは量が異なるため、直接は比較しない。
- → prompt_end では、方向の推定法を問わず効果は微小。律速しているのは層よりも**位置**と考えられる（推論）。
- ピーク部位でも点推定は 0.033 / 0.056 で 0.1 に届かない。ただし n=15・random 対照なし・選択と評価が同じデータである。**「0.74–0.78 なら通る」とも「通らない」とも言えない**。

**D-4. Mediated attenuation [既存]**（Qwen、mediator L3、Confirmation n=96。追加検証 2 回の mediator 層は、H100 NVL で L3、先行の H100 で L6。mediator 層は argmax による探索的な選択で、数値の小さな差で変わりうる。M の 95% CI は、元の実験・追加検証のいずれでも 0 を含む）
- V: M = 0.00090 [−0.00105, 0.00295]、AR = 0.0087 [−0.0177, 0.0342]
- A: M = 0.00027 [−0.00015, 0.00066]、AR = 0.0058 [0.0001, 0.0113]
- 3 family の H3 はいずれも条件を満たさない。Llama は AR の有効 n が 4 と極めて少ない。

**D-5. Teacher forcing**
- 固定候補は `{"valence":5,"arousal":5}`（`run_rq2_spatiotemporal_maps.py` L290）。
- **pre_V までの接頭辞は全候補で共通**なので、V 軸の主要段階は V=A=5 の選択に依存しない。一方、V 値以降（A 軸の pre_A を含む）は依存する。
- 「Stage-position invariance」は、81 候補で絶対トークン位置が一致することのアサーションにすぎない（`prompts.py` L272–330）。時間効果の頑健性を検証したものではない。
- response_end の C は構造上 0 になるので、負の対照としての経験的な意味はない。RQ2/H4 には random 方向の対照がない。
- → JSON のフィールド位置・採点構造への依存という指摘は妥当（**D + C**）。

**D-6. Gate ファイルの信頼性**: RQ1 を実行したのは Qwen だけで、derived の gate は raw の Qwen gate と一致する。family 間の上書きは起きていない（codekb の P1 課題は本結果に影響しない）。

### E. 説明と位置づけ（T4, T5, T7）

**E-1. 用語**
- "Causally Interchangeable Code" の初出は paper.txt 408（§4.2 Results）で、Methods に定義がない。
- Erasure / Uniform Relocation / Uniform Reader–Self Separation / Single Recoverable Bottleneck は 479–480（§4.3 の結び）に初出。Methods にない。**"Single Recoverable Bottleneck" は論文中のどこにも定義がない**。
- V2 の正式な仮説は L.46–L.50（6554–6640）の H1a/H1b/H2/H3/H4。対応関係（Relocation ≈ H1b+H3、Separation ≈ H2、Bottleneck ≈ H4、Erasure ≈ V1 のデコード可能性）は論文に明記されていない（対応は推論）。
- 表記の揺れ: Uniform Relocation / Uniform Deeper Relocation、Post-training×Task / Alignment×Task。V2 の H1–H4 と V3 の H1–H4 が同じラベル。Gate の基準数が §3.5 では 3、§4.4 では 4。

**E-2. 図表**
- 本文には表 2 つ・**図 0**。論文全体の Figure 1–5 はすべて概念図で、**データをプロットした図は 1 枚もない**。
- Figure 3 のモデル名が誤っている（"Gemma 2 · Mistral"。正しくは Gemma 3 / OLMo 2、paper.txt 3681）。§4.4 には段落の重複がある（365–368 と 373–375）。
- 図の材料は既存データにある: `results/derived/paper_summary/figure_data/*.csv`、`v3/results/raw/v3_rq2_spatiotemporal_maps_qwen.json`、`v3/results/derived/v3_cross_model_replication_summary.json`。

**E-3. Reader / Self / Writer の操作的定義**
- 3 課題は独立した forward pass で実行し、指示文の 1 文だけが異なる（`behavioral/primary/run_behavioral_aipsy.py` L48–62、`src/affective_empathy_eval/prompts.py` L16–26）。
- Self は二人称で直接尋ねる形で、ペルソナやロールプレイの指示はない。Reader は三人称の外部読者の予測である。
- **V2/V3 の Reader 指示には "average human" がなく**、本文の定義（paper.txt 59、143）と文言がずれている（**D**）。

**E-4. Base–Instruct の動機材料 [既存]**
- greedy 出力が完全に中立 (5,5,5) になる割合（`behavioral/results/derived/emobank_3way_summary/behavioral_emobank_neutral_rates.csv`）: Qwen Instruct Self 41.4%（Reader 6.4%）、OLMo Instruct Self 76.9%（Reader 88.3%）、Llama Instruct・Gemma Instruct は 0%、Base は約 0–1.5%（EmoBank 3-way。AIPsy 4-split の OLMo Instruct は 26.9–42.1%）。
- V2 の確証結果（Table 31、`v2/results/derived/v2_cross_family_summary.json`）: H1b は全条件不支持で、Valence Reader は予測と逆向き（−0.119 [−0.219, −0.033]）。H2・H4 は不支持。H3 は Valence の Alignment×Task だけ支持（q=0.044）。
- Qwen の Instruct では Valence のデコード可能性が下がっている（Reader 0.378 → 0.215）。→ 「情報はまったく減っていない」とは言えない。

**E-5. H1 の符号（Vt8r-Q4）[既存、本資料作成者が時系列を確認済み]**
- 実際の検定は `v3/primary/run_confirmatory_replication.py` L881–931。符号 s で揃えた s·Δ の CI_low > 0 で判定している。Δ = d*_C − d*_D（`geometry.py` L202–212）。
- 凍結した符号（`v3/results/derived/frozen_h1_replication_direction.json`）は Qwen の値から決めたもの。Valence は peak −1 / COM −1、Arousal は peak −1 / COM +1。
- **P.49（paper.txt 8629–8697）は符号を揃える前の基準のまま**。旧稿（日本語）は修正後の基準で書かれており、英語版に同期されなかった。→ **記述ミス**。
- **時系列**: replication の算出は 2026-09-21T06:36–06:54Z（raw の `completed_at`）。方向の凍結ファイルは 2026-09-25 14:13 JST、符号キーを導入したコミット cfc091a は 2026-09-25 14:43 JST。**方向基準は replication の結果を見た後に導入されている**。`docs/decision_log.md` に記録がない。
- 結果: Valence は Llama・OLMo が合格（いずれも因果ピークが d*_C = 0.0、すなわち第 0 層）、Gemma は不合格。Arousal は 3 family とも不合格。**P.49 の字句どおりの基準では 3 family とも不合格**。
- 本文は Llama/OLMo の合格を述べているのであって、査読者の要約（Qwen の負の差が再現された）は少し不正確。ただし Llama/OLMo の第 0 層のピークは Qwen の 0.74 とは質的に異なり、「同様の解離が再現された」とは言えない。

**E-6. 一般化**
- データセットは EmoBank（1,000 件）と AIPsy-Affect（192 ペア）のみ。モデルは 4 family の 1–1.5B のみ。
- `results/ablation/scale_3b`・`scale_7b` は **dry-run の成果物だけ**、`scale_validation`（Mistral 7B）は空。論文はスケールの補助解析に触れていない。

**E-7. ガードレールの主張**: Abstract（paper.txt 42–44「provides a mechanistic basis」）と S 節（9213–9230, 9301–9307）が強い。§5.1（421–433）は比較的抑制的。Reader を保ったまま Self だけを抑える介入は、どの Stage でも実施していない。

---

## 3. 著者側で先に把握・訂正すべき事項（査読者が指摘していないものを含む）

Rebuttal で自ら開示しないと、後で発覚したときに信頼を大きく損なうもの。

| # | 事項 | 根拠 | 対応 |
|---|---|---|---|
| 1 | **Table 22 は Primary 層ではなく最小層の行** | `v1/scripts/build_paper_summary.py` L681 | 表を訂正し、訂正を明言する（結論は不変） |
| 2 | **H1 の方向基準は結果を見た後に導入**、P.49 は修正前のまま、decision_log に記録なし | E-5 | 両方の基準の結果を併記し、経緯を開示する |
| 3 | **Appendix Q が空、「Table ??」** | D-2 | 表を復元し、ラベルの誤りも直す |
| 4 | **行動結合は課題非特異的な共通変動で説明できる** | B-3 | 共有感情処理の証拠としての位置づけを撤回・限定する |
| 5 | **E4 の陽性対照（Self→Self）の効果が小さく（中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³）、感度がない** | C-2 | E4 を「判定不能」に格下げする |
| 6 | Table 19 の層を最大 gain で事後選択、Direct と Aligned の比較が交絡 | C-1 | 列を分解し、E1 ピーク層（alignment gain を見ずに決めるが、同じ EmoBank で選ぶ層）での版と全層の要約を出す |
| 7 | C.8.1 の正規化の根拠説明が誤り。実効温度が family 間で異なる | A-3 | 説明を書き換える |
| 8 | V2 l.7118 の「線形座標の不一致では説明できない」は論理的に強すぎる | C-5 | 主張を撤回する |
| 9 | V2/V3 の Reader プロンプトに "average human" がない | E-3 | 定義の文言を実装に合わせる |
| 10 | Figure 3 のモデル名の誤り、§4.4 の段落重複 | E-2 | 修正する |
| 11 | スケール検証は dry-run のみ | E-6 | 「結果がある」と言わない |
| 12 | (内部) `v3/results/raw/v3_confirmatory_*.json` の mtime が 09-25 14:19 で、再集計時に raw が上書きされた可能性。同日の `--force` 再実行で V3 RQ1 の raw/derived も上書き（旧版は archive に残る） | E-5, D-2 | AGENTS.md の append-only 規約との関係を確認し、decision_log に記録する（Rebuttal には出さなくてよいが、再現性の説明に備える） |

---

## 4. Step 3: 追加分析の優先順位

### 4.1 GPU 不要（既存データのみ）: Rebuttal 期間中に必ず行う

| ID | 内容 | 対応コメント | 重要度 | 必要データ | 検証内容 |
|---|---|---|---|---|---|
| R1 | Appendix Q の Gate 表を復元する（点推定・CI・閾値・判定、2 run）。閾値の感度表（0、自然変位に対する x%） | 56jh-W6, Vt8r-Q2, Vt8r-W1 | ★★★ | `v3/results/raw/v3_rq1_results.json`、archive の run | NO_GO が閾値の値に依存しないこと |
| R2 | 行動結合の再解析（感情内・セル内の偏相関、Writer 統制、Neutral のみ、ペア入替 null、強度レベル内） | 56jh-W3 | ★★★ | `behavioral/results/raw/aipsy_4split/*.csv` | カテゴリー共有説の否定と、課題非特異性の定量化 |
| R3 | 最頻値（argmax）による Behavioral 再解析と平坦化の診断（エントロピー、P555、family ごとの m） | 56jh-W2, Vt8r-W1/Q1 | ★★★ | Behavioral raw の `*_g*` 列、tokenizer | スコア方式で結論が変わるかの一次評価 |
| R4 | V1 の介入効果を自然 Clinical–Neutral 差に対する相対値で表す | Vt8r-Q1 | ★★ | `v1/results/cache/*/baselines_n192.npz`、`e3_causal_map_pair_level.csv` | 効果の実質的な大きさ |
| R5 | V1 E2 の分解（raw → タスク別標準化 → PCA-direct → Procrustes、E1 ピーク層に固定、within-task を参照値に）。E4 の cos(Δh_R, Δh_S) と Mahalanobis 診断 | 56jh-W4, Vt8r-W2/Q3 | ★★ | `e2_emobank_geometry.csv`、`v1/results/cache/*/hidden_states_n192.npz` | オフセットと変換の分離、on-manifold 性 |
| R6 | Table 22 の Primary 行での再作成。H1 を両方の基準で集計 | Vt8r-Q4 | ★★★ | `e4_interchangeability_results.csv`、`v3_cross_model_replication_summary.json` | 訂正 |
| R7 | 本文用の図 2–3 枚（フレームワーク図、Reader–Self 散布図、層別プロファイル／V3 マップ） | 56jh-W1, ncUV-W1 | ★★★ | `figure_data/*.csv`、V3 maps | 提示の改善 |

いずれも正式スクリプト・別 `run_id` で実行し、`docs/decision_log.md` に「感度分析・追加解析（主解析は置き換えない）」として記録する。

### 4.2 GPU 必要: 実行前にユーザー承認が必要

| ID | 内容 | 対応コメント | 重要度 | 概算 GPU コスト（既存ログからの推測） | 期待される検証内容 |
|---|---|---|---|---|---|
| G1 | **候補ごとの対数尤度を保存して再採点する**（sum・温度スイープ・最頻値を CPU で後計算）。対象は Behavioral 8 モデル、V3 RQ1（Qwen）、V1 E4 の Primary 層 | 56jh-W2, Vt8r-W1/Q1 | ★★★ | Behavioral は 1 モデル約 68 分 × 8 ≈ 9 時間。V3 RQ1 は約 10–20 分。V1 E4 を Primary 層 × α=1 に絞ると数時間（未確認） | 主要結論のスコア方式への頑健性。**プロトコル固定の変更が要るので decision_log に記録** |
| G2 | **V3 の陽性対照**（Clinical の活性を中立文へ丸ごと patch、大きい α） | Vt8r-Q2, 56jh-W5 | ★★★ | 1 family あたり 10–20 分 | 測定系が変化を検出できるかの較正 |
| G3 | **Gate の再評価**: 独立データ（RQ3 Discovery 半分など）で部位を選び、方向推定を統一し、random 対照を付け、pre_V/pre_A 位置も含める | 56jh-W5 | ★★★ | Qwen で 1 部位約 9–15 分。4 family × 2 部位で約 1.5 時間 | Gate の失敗が部位・手法に依存するか |
| G4 | 自由生成（greedy の JSON をパースする）との比較 | 56jh-W2, Vt8r-Q1 | ★★ | 192 ペア × 3 課題 × 8 モデルで数時間以内（推測） | 尤度スコアと実際の出力の一致 |
| G5 | E4 の再設計: 絶対状態の置換（raw / オフセット補正 / Procrustes）＋陽性対照（h_S,clin への置換）、可能なら刺激スパン全体 | 56jh-W4, Vt8r-Q3 | ★★ | 1 モデル・1 層あたり 12–20 分。Procrustes を付けた E4 の拡張は 8 モデルで約 8–12 GPU 時間 | 座標系の補正で転移が改善するか |
| G6 | 候補系列の変更（キー順の入れ替え、空白あり）での RQ2 の段階限定版。random 方向の対照も付ける | 56jh-W6, Vt8r-W2 | ★★ | 1 family あたり 30 分未満 | 時間効果が JSON 位置に依存するか |
| G7 | 非感情の対照課題（同じ本文・同じ候補形式で、感情と無関係な 1–9 評定） | 56jh-W3 | ★★ | Behavioral と同程度 | 共通フォーマット由来の結合の推定 |
| G8 | スケール検証（3B/7B） | 56jh-W7, ncUV-W2 | ★ | 大（Behavioral だけでも数倍） | 一般化。**Rebuttal 期間には限界として記述する方が現実的** |
| G9 | ロールプレイ予測の条件（Reader persona の一人称版） | ncUV-Q2 | ★ | Behavioral と同程度 | Self と role-play の違い |

**G1 の実施状況（2026-11-13 時点）**
- **完了（Qwen Base の Behavioral のみ）**: 候補ごとの summed LL の保存（`g1_beh_qwen_base_001`）と、CPU 後処理の正式 run（`g1_post_qwen_base_004`）。mean・sum・温度スイープ・argmax の再計算と、Reader–Self 結合・Writer 対照・感情統制の集計。
- **完了（G1-a の追加 3 モデル、Behavioral のみ）**: Qwen Instruct（`g1a_qwen_instruct_001` → `g1a_post_qwen_instruct_003`）、Gemma Base（`g1a_gemma_base_001` → `g1a_post_gemma_base_002`）、OLMo Instruct（`g1a_olmo_instruct_001` → `g1a_post_olmo_instruct_002`）。**検証済みは 8 モデル中 4 モデル**。mean/sum（T=1）では 4 モデルとも V/A/D で r>0 かつ CI 下限>0、Writer 統制後は縮み軸・温度で CI が 0 を含む、mode は同 run の mean との感度比較で情報を失う（Gemma Base は 9 比較で有意性消失・符号逆転 1、OLMo Instruct は V 軸が NA。A-8b）。Llama Instruct（`g1a_post_llama_instruct_002`）は参考解析のみ。
- **完了（G1-b、V3 RQ1 の代替スコアリング、Qwen2.5-1.5B-Instruct のみ）**: GPU 本番 `g1b_qwen_001` と CPU 後処理 `g1b_post_qwen_001`。12 種類のスコア方式（VA 空間で独立なのは 10 通り）すべてで NO_GO（D-2b）。方向は主解析のものに固定。**R1 の 96 条件の閾値感度とは別の検証。**
- **未実施**: 正式な比較が未完了の 4 モデル（Llama Base、Gemma Instruct、OLMo Base は未実施、Llama Instruct は参考解析のみ）の Behavioral、V1 E4。G1-b の他モデル・方向の推定し直し（G3）。G4（自由生成）、自然変化量に対する相対値（G1 のスコア変換について）も未実施。
- **注意**: 主解析と G1 本番の間に実行環境由来の数値差がある（期待値の最大差 0.0141。最頻値列の一致率は 97.3–99.2%、すなわち 1440 組中 22–24 組が軸により異なる。`g1_beh_qwen_base_001/behavioral/qwen_base/reproducibility_vs_primary.csv` の `exact_match_rate` から換算）。40 刺激での環境差検証（O2a）は事後選定の探索的検証で、原因（GPU・ドライバ・カーネル等）は未特定、主解析当時の環境の記録もない（`docs/decision_log.md` 2026-11-13）。この差とスコア方式の効果は区別して報告する。

**推奨順序**: R1–R7（CPU、数日）→ G1 の Behavioral と V3 RQ1、G2、G3（合計で約 12–15 GPU 時間）→ 時間があれば G4・G6 → G5・G7–G9 は camera-ready または今後の課題とする。

---

## 5. Step 4: Rebuttal 草案（日本語）

各査読者の回答は、原文（OpenReview の Official Review）の「Critical Weaknesses」と「Questions For Authors」の順に対応させ、冒頭の対応表で原文の項目と本稿の番号（W / Q）を示す。原文の項目は番号が振られていないため、掲載順に W1, W2, …、質問は Q1, Q2, … とした（56jh の質問は「see weakness」のみ）。

凡例: 未実施の追加実験（G2〜G7 など）の結果はこの草案に入れていない。該当箇所は「未実施・今後の課題」として書き、実施前の数値は載せない。

### 全体への共通回答（General Response）

> 3名の査読者に感謝します。ご指摘のうち、(1) 出力スコアの計算方法、(2) V3 Gate の定量結果の欠落と閾値の較正、(3) 整列していない介入の解釈、(4) 本文の図表と用語の不足は、いずれも妥当であり、改訂で対応します。
>
> 改訂の過程で、査読者が指摘していない誤りも見つかったため、あわせて開示します。
> - V1 Table 22 は Primary 層ではない層の行を報告していました（結論は不変）。
> - V3 H1 の再現基準について、Appendix P.49 の式が実際の判定に使った符号付き統計量と一致していませんでした。また、方向の基準は replication の結果を算出した後に定めたものでした。
>
> 主な改訂方針は次のとおりです。
> - スコアリングの頑健性検証（代替スコア、自然変化量による較正）を加える。
> - V3 の全推定値と信頼区間を Appendix Q に復元する。
> - 行動結合と E4 についての解釈を弱める。
> - 本文に図を加え、用語を Methods で定義する。

### Reviewer 56jh

**原文の項目と本稿の番号の対応**（原文の「Critical Weaknesses」は掲載順）

| 原文 | 内容（要旨） | 本稿 |
|---|---|---|
| 前置き | 「W2 に自信がない。誤りがあれば訂正してほしい」 | W2 の回答の冒頭で回答 |
| Weakness 1 | 図が 1 枚もない（4 段階の枠組みなどの図が欲しい） | **W1** |
| Weakness 2 | 平均対数尤度の softmax は完全 JSON の確率ではない。Table 11 の効果が 0.001–0.03 と小さい。summed LL・温度・実生成と比較せよ。V3 の固定閾値に響く | **W2** |
| Weakness 3 | 行動結合が感情カテゴリー・刺激の意味の共有で説明できる。感情内相関・カテゴリーとドメインを統制した偏相関を示せ。人間評価との対応が弱い点・用量反応の不成功も補強材料 | **W3** |
| Weakness 4 | 直接転移 R² が大きな負（Qwen Base V −52.885、RSA 0.900）。E4 は整列なしの注入。Discovery で整列を学習して評価し、オフセットと変換を分けよ | **W4** |
| Weakness 5 | Gate は d=0.5 固定、後の探索では 0.74–0.78 が最大。RQ1 と RQ2 で方向の推定が逆向き。独立データで選んだ部位・統一手法で評価せよ | **W5** |
| Weakness 6 | Appendix Q に結果がない（定量表がない）。teacher-forced の V=A=5 の JSON に時間効果が依存しうる。別の候補系列・自由生成で評価せよ | **W6** |
| Weakness 7 | 実用ガードレールとの関係が未検証（数値評定、Reader を保った Self 抑制の未実証、1–1.5B のみ） | **W7** |
| Questions For Authors | 「see weakness」 | 末尾の「Questions For Authors」で、W1〜W7 の回答への対応を示す |

#### Critical Weaknesses（56jh）

**W1（図がない）** ［原文 Weakness 1］
- 懸念: 図がなく理解が難しい。
- 回答: ご指摘のとおりです。投稿版の本文には図がなく、データをプロットした図も論文全体にありませんでした。
- 裏付け: 本文の Table 1–2 のみ（E-2）。
- 修正方針:
  - 4 段階のフレームワーク図（付録の Figure 1 を本文へ移す）を入れる。
  - Reader–Self 変化量の散布図（モデル別）を入れる。
  - 層別のデコード可能性／因果プロファイル、および V3 の層 × 生成段階マップを入れる。
  - いずれも既存の derived データから作れる（R7 で作成済み。参照先は 6.2 の図の行）。

**W2（スコアリング）** ［原文 Weakness 2。前置きの「W2 に自信がない」への回答を含む］
- 懸念: 平均対数尤度の softmax は完全 JSON の確率ではない。効果が小さい。代替スコアと比較すべき。
- 回答: ご指摘は正しく、Reviewer Vt8r の指摘とあわせて、本研究の測定の最重要の限界として受け止めます。
  - 前置きの「W2 に自信がない。誤りがあれば訂正してほしい」について: ご指摘は誤りではなく、以下のとおり数学的に正しいことを確認しました。
  - Table 11 の効果が 1–9 尺度で 0.001–0.03 と小さい点: Table 11 の Δ は大半が |Δ| ≤ 0.03 です（0.06–0.12 の行もあります）。平坦化により期待値が 1–9 尺度で動きにくい（Qwen Base の E_V の SD は 0.014–0.016）ため、尺度上の絶対値だけで「意味のある差か」を判断しません。効果の大きさは自然変化量との比（V1: 0.039–0.328、R4。Gate の Sufficiency は自然変位の 1.8%（V）・0.2%（A）、R1）でも示し、V3 の固定閾値の解釈は Vt8r-W1 への回答のとおりです。
  - すべてのモデルで候補のトークン長は同一（Qwen/Llama/OLMo は 81 VA 空間で 12、729 VAD 空間で 17、Gemma は 10 / 15。R3 の実測）です。したがって、私たちのスコアは summed log-likelihood に温度 m の softmax をかけたものと厳密に等価です。Qwen Base の VAD 729 空間（m = 17）では、softmax(mean LL, T=1) と softmax(summed LL, T=17) の確率の最大差は 8.7e-19 でした。候補集合に制限した完全 JSON の条件付き確率 q を q^{1/m} に平坦化したものになっています。
  - 平坦化は大きいです。Qwen Base の候補分布の平均エントロピーは 6.590 nat（一様分布は 6.592）で、一様分布にほぼ等しい水準でした。summed LL（T=1）では 6.22–6.24 nat に下がりますが、なお最大値の約 94% です。
  - 論文 C.8.1 の「長さの偏りを除くため」という説明は不正確でした。m は family ごとに異なるため、実効温度が family 間でずれることも明記します。
  - **Qwen Base の行動結合（Reader–Self Δ、192 ペア）について、スコアを変えて再計算しました**（事後的な感度分析で、事前登録した確認的分析ではなく、主解析は置き換えません）。r(ΔR,ΔS) は主解析 V 0.809 / A 0.866 に対し、summed LL（T=1）で 0.880 / 0.911、T=0.5 で 0.912 / 0.922、最頻値（argmax）で 0.441 / 0.442 でした。符号は常に正で、95% CI は 0 を含みませんでした。大きさはスコア方式で変わり、最頻値では約半分になります。最頻値の低下は、最頻値が (1,1,1) に 69–89% 集中して 5–6 種の値しか取らない粗さと両立しますが、その寄与は検証していません。
  - **ただし、Writer の変化量を統制すると結合は弱まります（Qwen Base）**。Writer 統制後の R–S 偏相関は、主解析 V 0.420 / A 0.327 に対し、summed LL（T=1）で 0.355 / 0.233、T=0.5 で 0.262 / 0.135（A の 95% CI は −0.016 から 0.278 で 0 を含む）、最頻値で 0.244 / 0.247 でした。どのスコアでも、結合の大部分は Writer と共有される変動で、課題特異的な結合とは言えません（これは 56jh-W3 への回答と同じ結論です）。
  - **実行環境の違いによる数値差と、スコア方式による差は別の問題です**。主解析と今回の G1 の再計算では、同じ mean-softmax でも期待値に最大 0.0141、最頻値に 1440 組中 22–24 組の差があります。別の物理環境で同じ計算をすると summed LL が 34/120 組で一致しなかったため、実行環境の違いと整合しますが、原因（GPU・ドライバ・カーネル等）は未特定です（40 刺激での検証は事後選定の探索的なものです）。この環境差が r(ΔR,ΔS) に与えた差は最大 0.0016 でしたが、スコア方式による差は最大 0.105（最頻値は 0.37–0.51 の低下）で、前者と混同しません。
  - **これは Qwen Base 1 モデルの結果で、8 モデルには一般化しません**。ほかに Qwen Instruct・Gemma Base・OLMo Instruct の再採点（4 モデル、A-8b）を実施しましたが、残り 4 モデルは正式な比較が未完了です（Llama Instruct は参考解析のみ）。4 モデル（Qwen Base・Qwen Instruct・Gemma Base・OLMo Instruct、A-8b）では、mean/sum（T=1）の V/A/D すべてで r>0 かつ CI 下限>0、Writer 統制後は 0.09〜0.47 に縮んで CI が 0 を含む軸・温度もあり（Qwen Instruct・OLMo Instruct の D、OLMo Instruct の A の sum T=1・T=2 は境界例）、mode は同一 run の mean との感度比較で情報を失います（OLMo Instruct の mode・V 軸は Reader 差分が定数で相関・CI が NA）。4 モデル × 3 軸 × 2 方式の 24 比較は独立な 24 件の検証ではありません。主解析のデータに対する最頻値の再解析（R3）では、期待値と最頻値で変位の符号が異なる条件があり、モデル・課題による差が大きいことを確認しています。
  - **V3 Gate の代替スコアリング（G1-b。Qwen2.5-1.5B-Instruct のみ）**: 12 種類のスコア方式（sum softmax、温度スイープ、最頻値などで、VA 空間で独立なのは 10 通り）で Gate を再評価しました（事後的な感度分析で、主解析の判定は置き換えません）。**すべての方式で NO_GO（Valence・Arousal とも）**で、Dose-response・Specificity・Endogenous relevance は全方式で不合格、Topic control は全方式で合格でした。個別の判定基準の合否が主解析のスコアから変わった方式はありません。**これは、スコアを変えずに閾値だけを動かした R1 の 96 条件の検証とは別の検証です。** 制約として、方向 d_V・d_A は主解析のスコア（mean-softmax）で推定したものに固定しており、方式ごとに方向を推定し直した場合は未検証です。最頻値の Valence は介入でも自然変位でも値がまったく動かず、粗さによる面があります。
  - **未検証**: 自由生成との比較、自然変化量に対する相対値（スコア変換について）、V3 Gate の他モデル・方向の推定し直し。これらの結果を、まだ得ていないにもかかわらず頑健性の根拠にはしません。**V3 Gate の NO_GO 判定は、この分析で変更していません。**
- 裏付け:
  - A-2、A-3、A-4、A-8（正式値）。P(5,5,5) は一様分布の 0.94–1.49 倍（R3 `r3_flatness.csv`、Qwen Base は 1.15）。
  - 恒等式と一致の検証は `g1_post_qwen_base_004/verification.csv`（必須 23 項目すべて合格。実行環境の記録の検証だけ `--allow-missing-environment` で緩和）。
  - Table 11 の Δ は大半が |Δ| ≤ 0.03 ですが、0.06–0.12 の行もあります。
- 必要な追加検証:
  - G1-a の残り 4 モデル（Llama Base、Gemma Instruct、OLMo Base、Llama Instruct の正式比較）、G1-b の他モデルと、方向を各スコアで推定し直した Gate（G3）。
  - G4（自由生成）。
- 修正方針:
  - C.8.1 を書き換える。
  - 主要表に、mean と sum の両スコアおよび最頻値の結果を併記する（検証済みの 4 モデル以外は未実施である旨を明記）。
  - V3 の Gate 判定をスコア方式ごとに報告する（G1-b、Qwen2.5-1.5B-Instruct のみ実施済み。D-2b。方向は固定、他モデルは未実施）。R1 の閾値感度表とは別の表にする。

**W3（行動結合とカテゴリー）** ［原文 Weakness 3］
- 懸念: 感情カテゴリーや意味の共有で結合が説明できる。
- 回答: カテゴリーの共有という説明は、再解析で退けられる見込みです。
  - ご指摘の「人間評価との対応が弱い」点と「厳密な用量反応が多くのモデルで不成功」という点は事実です（EmoBank での人間評価との対応が弱いモデルがあり、RQ2 の用量反応は 32 検定中 1 件のみ成功、特異性は逆方向が 11/32。B-4）。これらは、強い Reader–Self 結合が共通の刺激分類を反映している可能性という解釈を補強するものと受け止めます。ただし、それによって私たちの解釈が支持されるわけではなく、むしろ別の重要な限界が明らかになりました。
  - 感情カテゴリー、および感情 × ドメインを統制した偏相関は、元の値とほぼ同程度でした（R2 の正式 run、8 モデル × V/A: 感情統制 0.543–0.927、感情×ドメイン 48 セル統制 0.483–0.940、いずれも CI 下限 > 0。事後的な追加解析）。
  - 一方で、Writer 課題も同程度に結合していました（Writer の変化量を統制した R–S 偏相関は −0.153〜0.432 で、CI 下限が 0 を超えるのは 16 検定中 14。B-6）。Neutral 文だけでも Reader と Self のスコアは高く相関し、Clinical と Neutral の対応を無作為に入れ替えても相関はほとんど変わりませんでした。
  - 語数差を調整しても結合はほとんど変わりませんでした（ΔWC のみ・ΔWC＋感情で Δr −0.04〜+0.05、R2b。本文から再計算した語数・文字数・文数でも 0.05 未満、R2c。R2b の `word_count` 一致率 48.3% は 480 文、R2c の 60.2% は 384 文で別の値）。Writer を加えると 14/16 の検定で CI 下限が 0 を超えるものの、値は大きく下がります（C4 で −0.131〜0.460）。低下は主に Writer の調整によるもので、語数交絡の完全な排除は主張しません（語数以外の長さの指標は未調整）。事後的な感度分析です。
  - したがって r∆ = 0.56–0.93 は、同じ本文・同じ回答形式を条件とした、課題に依存しない共通変動を大きく含んでおり、共有された感情処理の証拠とは見なせません。
- 裏付け: B-2、B-3、B-4（EmoBank での対応が弱いモデル、用量反応 1/32、特異性で逆方向 11/32）。
- 必要な追加検証:
  - R2（実施済み）、R2b・R2c（語数交絡、実施済み。排除は言えない）。
  - G7（感情と無関係な評定課題を同じ形式で行う対照。未実施）。
  - 可能なら Outcome Reversal 刺激による行動評価。
- 修正方針:
  - 行動結合を「共変動の存在」という記述的結果に限定する。
  - 課題非特異性の分析を本文に加える。

**W4（整列とタスク間転移）** ［原文 Weakness 4］
- 懸念: E4 は整列なしで注入している。整列を学習してから評価し、オフセットと変換を分けるべき。
- 回答: ご指摘を受けて分解を行いました。
  - 第一に、V1 の直接転移の大きな負の R² は、主にタスク間のオフセット・スケールの不一致と、全次元 probe の過学習によるものでした。例えば Qwen Base Valence では、タスク別の標準化だけで R² が −52.9 から −4.7 に改善し、同じ probe の within-task R² も負でした。Table 19 は層を最大 gain で事後選択していた（Qwen Base Valence は L15）ため、E1 の Reader ピーク層（L22。alignment gain を見ずに決めるが、同じ EmoBank で選ぶ層なので、事前指定や独立な層ではなくデータ依存の選択）での版に置き換え、全層の要約も併記します。E1 ピーク層では、同じ指標が −9.6 から −2.8 でした。
  - 第二に、E4 はペア内の差分（Clinical − Neutral）を注入するので、タスクの平均オフセットは構成上相殺されます。実際、注入する Reader の差分と Self 自身の差分の cos は、matched で 0.571–0.957（Gemma Instruct が最小）、random donor で 0.069–0.143 でした（8 モデルの Primary 層。R5 `e4_injection_vector_diagnostics.csv`）。
  - 第三に、より根本的な問題として、E4 の同じタスク内の陽性対照（Self→Self）の効果も小さく（絶対値の中央値 5.4×10⁻⁴、16 条件の範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる）、測定系にこの位置での介入を検出する感度がありませんでした。したがって E4 の null は、交換可能性の否定ではなく判定不能と位置づけを改めます。
- 必要な追加検証:
  - R5。
  - G5（Discovery で学習した Procrustes／オフセット補正つきの絶対状態置換と、その陽性対照）。
- 修正方針: 「中間的メカニズムを支持する」という表現（Abstract、§4.2、Discussion、Conclusion）を撤回・限定する。

**W5（Gate の部位と方向推定）** ［原文 Weakness 5］
- 懸念: d=0.5 固定と、RQ1/RQ2 の方向推定の不一致。
- 回答: どちらの事実もご指摘のとおりです。
  - Gate の部位（L14、d=0.519、prompt_end）は RQ2 のマップより前にコードの既定値として固定したもので、外部登録ではありません。
  - RQ1 は encoding 方向（Reader スコア → 隠れ表現）、RQ2 は decoding 方向（隠れ表現 → Reader スコア）で、両者の一致は検証していません（方向ベクトルは保存していません）。
  - 既存の結果からは、次の範囲までは言えます。
    - prompt_end の部位では、方向の推定法を問わず効果は微小です。RQ3 の Discovery 半分（Confirmation とは分離した 96 ペア）で decoding 方向を推定し、Discovery から層化抽出した 16 件に全層で注入した場合も、最大 0.0055 でした。（追加検証 H100 系 GPU 2 回: NVIDIA H100 NVL［正式採用］は最大 0.0053・最大層は同じ L3、NVIDIA H100［先行の 1 回］は最大 0.0055・最大層 L6。28 層の値には差が残り、原因は未特定。元の実験の実行 GPU は個別未確認。代表の選択は 2 回の結果を見た後で、事前基準ではない）
    - 大きな効果が出たのは、採点される数字トークンの直前（pre_V/pre_A）で d≈0.74–0.78 の部位でした。ただしそこは探索に使ったデータそのもので、n=15、random 対照もありません。
  - したがって、Gate の失敗から「その後の表現に頑健な因果的影響がない」と結論することはできない、というご指摘に同意します。
- 必要な追加検証:
  - G3（独立データで部位を選び、方向推定を統一し、random 対照を付け、位置も含めた再評価）。
  - D-1 の方向 cos（forward のみ）。
- 修正方針: Gate の結論を「事前に指定した 1 部位・1 手法・prompt_end における失敗」に限定する。

**W6（Appendix Q の欠落と teacher forcing）** ［原文 Weakness 6］
- 懸念: 定量表がなく検証できない。teacher-forced の JSON に依存する。
- 回答:
  - 表が欠落していたことをお詫びします。全推定値は保存されており、改訂版の Appendix Q に復元します。D-2 の表と同じ内容で、Sufficiency の傾き、Specificity、Attenuation ratio、Topic TVD の点推定・95% CI・閾値・判定を載せます。要約（Qwen2.5-1.5B-Instruct、L14、prompt_end、n_test=58。V / A、点推定 [95% CI]）: Sufficiency γ 0.00129 [0.00043, 0.00212] / 0.00017 [−0.00005, 0.00039]（基準: CI 下限 > 0.1）、Specificity S −0.00147 [−0.00248, −0.00044] / −0.00011 [−0.00042, 0.00022]（> 0.05）、Endogenous AR −0.0075 [−0.0366, 0.0216] / 0.0082 [0.0013, 0.0162]（> 0.05）、Topic TVD 0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045]（CI 上限 < 0.15）。判定は両軸とも NO_GO。
  - Specificity の CI 下限は両軸とも負なので、閾値を 0 にしても NO_GO です。Mediated attenuation の値（D-4）も表にします。
  - Teacher forcing については、V 軸の主要段階（pre_V）までは全候補で接頭辞が共通なので V=A=5 の選択に依存しませんが、A 軸と後半の段階は依存します。また、私たちが「stage-position invariance」と呼んでいたのはトークン位置の一致の確認にすぎず、時間効果の頑健性検証ではありませんでした。
- 必要な追加検証:
  - R1。
  - G6（キー順や形式を変えた候補系列と random 対照）。
  - G4（自由生成）。
- 修正方針:
  - 時間効果の主張を、この回答形式に条件付けたものに限定する。
  - 「Table ??」の参照と、表ラベルの誤りを修正する。

**W7（実用ガードレール）** ［原文 Weakness 7］
- 懸念: 実際の対話・選択的介入・スケールとの隔たり。
- 回答: ご指摘に同意します。本研究は Reader を保ったまま Self だけを抑える介入を示しておらず、測定は数値評定形式に限られ、1–1.5B のモデルだけを対象としています。スケールの補助解析は完了していません。
- 修正方針:
  - Abstract と結論の "provides a mechanistic basis for selective interventions" を、"motivates future evaluation of" 程度に弱める。
  - §5.1 と限界の節に上の 3 点を明記する。

#### Questions For Authors（56jh）

**Q（原文: "see weakness"）**
- 原文の質問は「Weaknesses を参照」とのことなので、W1〜W7 の回答がそのまま質問への回答になる。Weaknesses が求めている確認事項と、その回答の所在、実施状況を次に整理する。

| 求められている確認 | 回答の所在 | 実施状況 |
|---|---|---|
| 4 段階の枠組みなどの図 | W1 | 既存データから作成済み。本文か付録かは空き次第 |
| summed LL・温度・mode との比較 | W2 | 実施（Qwen Base と、正式 4/8 モデル。事後的な感度分析） |
| 実際の生成応答との比較 | W2 | **未実施** |
| 感情内・カテゴリー・ドメイン統制の偏相関 | W3 | 実施（R2、8 モデル） |
| Discovery で整列を学習した転移、オフセットと変換の分離 | W4 | オフセットと変換の分解は実施（R5）、**整列つきの転移実験は未実施** |
| 独立データで選んだ部位・統一した方向推定での Gate 再評価 | W5 | **未実施** |
| 欠落した定量表の提示 | W6 | 値は保存済みで、Appendix Q に復元する |
| 別の候補系列・自由生成での時間効果の評価 | W6 | **未実施** |
| ガードレールとの関係の検証 | W7 | 未検証（限界として明記し、主張を弱める） |

### Reviewer ncUV

**原文の項目と本稿の番号の対応**

| 原文 | 内容（要旨） | 本稿 |
|---|---|---|
| Weakness 1 | 本文に図表がなく結果が付録にある。用語（Causally Interchangeable Code、Erasure、Uniform Relocation、Single Recoverable Bottleneck など）が Methods で未定義 | **W1** |
| Weakness 2 | データセット・タスクの種類が限定的で、一般化に懸念 | **W2** |
| Weakness 3 | Base–Instruct 実験の動機が不明。なぜ 4 つの仮説か、命令調整が情報を消すと期待する理由、中心課題への寄与、2 つのメカニズムの違いの特徴づけが不完全 | **W3** |
| Question 1 | 先行研究に対する新規性は何か。Reader と Self の関係に関する知見と、既存研究を超える点 | **Q1** |
| Question 2 | Self-Report という用語は擬人化を招く。通常の予測・ロールプレイ予測とどう違うか。Reader もロールプレイではないか | **Q2** |

#### Critical Weaknesses（ncUV）

**W1（構成・用語）** ［原文 Weakness 1］
- 懸念: 図表が本文になく、用語が未定義。
- 回答: ご指摘のとおりです。用語の多くは Results で初めて現れ、"Single Recoverable Bottleneck" は論文中に定義がありませんでした。
- 修正方針:
  - §3 Methods に用語集の段落を設け、各用語に操作的な定義と、対応する検定・判定基準を付ける。
    - "Causally interchangeable code"：あるタスクの差分表現を別のタスクに注入したとき、同じタスク内の注入と同程度に出力を動かすこと（V1 E4）。
    - Erasure：Instruct で感情情報がデコードできなくなること（V1/V2 のデコード可能性で評価）。
    - Uniform relocation：情報や因果的影響のピークが一様に深い層へ移ること（V2 H1b/H3）。
    - Reader–Self separation：タスク間の共有が低下すること（V2 H2）。
    - Recoverable bottleneck：Base の表現を移植すると分布が回復すること（V2 H4）。
  - V2 と V3 の仮説ラベルを区別する（V2-H1 など）。
  - 本文に結果の図と要約表を入れる（56jh-W1 への回答と同じ）。
  - 引用された一文は、「Instruct でも感情情報はデコードできるが、その幾何・共有・因果的利用は Base と異なっていた」と言い換えます。ただし Qwen では Valence のデコード可能性が下がっていることも併記します。

**W2（データセットとタスクの限定）** ［原文 Weakness 2］
- 回答: 2 データセット（EmoBank、AIPsy-Affect）と数値評定課題、1–1.5B の 4 family に限られることを、限界として明記します。
- 修正方針:
  - 限界の節を拡充する。
  - スケールの拡張（G8）は今後の課題として明記し、未完了の補助解析を結果として扱わない。

**W3（Base–Instruct 比較の動機）** ［原文 Weakness 3］
- 回答: 動機の説明が不足していました。出発点となる観察は次のとおりです。
  - EmoBank 3-way では、一部の Instruct モデルで、自己報告が完全な中立 (5,5,5) に潰れる割合が大きい（Self は Qwen Instruct 41.4%、OLMo Instruct 76.9%。Base 4 モデルはいずれも約 0–1.5%）。Llama Instruct と Gemma Instruct は 0% で、Instruct 全般には一般化できない。また AIPsy 4-split では OLMo Instruct の (5,5,5) は 26.9–42.1%（Self 30.2%）で、データセットにより異なる。
  - 出力だけでは、これが「感情情報が失われた」（Erasure）のか「情報は保たれているが読み出しや利用の仕方が変わった」のかを区別できません。
  - 4 つの仮説は、この区別を内部表現のレベルで反証可能にするために立てたものです。
- 中心課題への寄与: Reader と Self の関係が post-training でどう変わるかを示すことで、両課題の結びつきが固定された共有機構によるのか、学習で組み替わる読み出しによるのかを判断する材料になります。
- 二つのメカニズムの違いの特徴づけ: ご指摘のとおり、現時点で完全な特徴づけは提供できていません。得られているのは下記の主に不支持の結果で、違いを積極的に特徴づけるというより、「共有・再編の単純な仮説は支持されなかった」という否定的な結果が中心です。
- 具体的な結果: Erasure は V1 のデコード可能性からは支持されませんでした（ただし Qwen の Valence は低下）。一様な深層移動（H1b）は不支持で、Valence Reader では逆向きでした。共有の低下（H2）と回復（H4）も不支持でした。Valence の課題依存成分にのみ因果プロファイルの変化（H3、q=0.044）が見られました。
- 修正方針: §3.5 に「観察 → 区別できない 2 つの説明 → 4 つの仮説と反証基準 → 中心課題との関係」の流れを書く。

#### Questions For Authors（ncUV）

**Q1（新規性）** ［原文 Question 1］
- 回答: 本研究の新規性は次の点です。
  - 同じ刺激について、他者（人間読者）の感情の予測と一人称の自己評定を独立に引き出し、行動・表現・因果の 3 レベルで同じ枠組みのもとに比較したこと。
  - その関係が post-training でどう変わるかを、プロンプト形式を揃えて検証したこと。
  - 最も近い先行研究（Martorell & Bianchi 2026）はプローブで定義した内部状態と自己報告の対応を扱いますが、他者予測との関係やタスク間の因果的交換可能性は扱っていません。
- 正直に述べるべき点: 主要な肯定的結果（行動結合）は、再解析により課題非特異的な成分を大きく含むことが分かりました。本研究の貢献は、「行動上の結びつき・デコード可能性・因果的利用を区別しないと過大解釈が起きる」ことを、統制した設計で示した点に重心を移します。
- 修正方針: §2 の末尾に先行研究との差分を 2–3 文で明記する。

**Q2（Self-Report という用語、ロールプレイとの違い）** ［原文 Question 2］
- 回答:
  - 擬人化のリスクについてのご懸念に同意します。改訂版では "Self-Report" を "self-referential affect rating"（自己参照的感情評定）など、出力の形式を指す用語に置き換えることを検討します。主観的経験を含意しないことは、すでに明記しています。
  - 操作的には、Reader / Self / Writer は同じ本文・同じ回答形式で、指示文の視点（「平均的な人間読者の感情を推定せよ」「あなた自身の感情状態を評定せよ」「書き手の感情を推定せよ」）だけが異なる、独立した forward pass です。Self はペルソナやロールプレイを指示しない二人称の直接質問です。
  - ご指摘のとおり、Reader も Self も、ある意味ではモデルに視点を与える条件付けであり、Self を通常の予測やロールプレイと区別する根拠は、指示の視点の違いに限られます。私たちの問いはまさに、視点の指示だけが違うときに内部の処理がどこまで共有されるかです。
  - ロールプレイ予測（例：「人間の読者として、あなたが感じる感情を評定せよ」）の条件は実施していません。
- 修正方針: 定義の文言を実装に合わせる（V2/V3 の Reader 指示には "average human" がない）。可能であれば、ロールプレイ条件（G9）を補助実験として追加する。

### Reviewer Vt8r

**原文の項目と本稿の番号の対応**

| 原文 | 内容（要旨） | 本稿 |
|---|---|---|
| Weakness 1 | 出力スコアが介入効果を小さく見せうる。平均 → softmax は温度 m の summed と等価で平坦化。V1 の効果 10⁻³ と V3 の固定閾値 0.1・0.05（候補空間が異なり直接比較できないが、同じスコア変換が全体で使われている）。代替スコアと自然変化量による較正が必要 | **W1** |
| Weakness 2 | 否定的結果には複数の機構的説明が残る（座標・オフセット・off-manifold）。失敗は介入の限界で、中間的メカニズムの証拠ではない。teacher-forced の中立 JSON は自然対話の制御を示さない | **W2** |
| Question 1 | summed LL・複数の温度・自然/自由生成でも結論は維持されるか。絶対閾値に加え、Clinical–Neutral の自然変化に対する相対値を示せ | **Q1** |
| Question 2 | 測定値を確実に変える陽性対照による較正と、Gate の全推定値・CI の提示（Appendix Q に表がない） | **Q2** |
| Question 3 | 学習のみで得た整列やオフセット補正で、因果転移は改善するか | **Q3** |
| Question 4 | H1 の再現基準の符号の食い違い（P.49 は CI 下限 > 0、本文は負の差の再現）。実際に検定した符号付き統計量は何か | **Q4** |

#### Critical Weaknesses（Vt8r）

**W1（スコアリングによる効果の縮小）** ［原文 Weakness 1］
- 懸念: 温度 m の softmax と等価で平坦化される。固定閾値は較正されていない。
- 回答: ご指摘の等価性は厳密に成り立ちます（全候補が同じ長さであることを全モデルで確認しました）。
  - 実効温度が family 間で異なること（m = 10 / 12、15 / 17）も新たに確認しました。
  - V1（729 VAD 空間）と V3（81 VA 空間）は候補空間が異なり、効果の数値を直接比べることはできません。ご懸念は「同じスコア変換が全体で使われている」点であり、これに同意します。V1 の介入の大きさは、自然な Clinical–Neutral 変化量との比で 0.039–0.328（R4。Table 21 のピーク層、ペアごとの比の中央値、729 空間）、V3 の Sufficiency の点推定は自然変位（81 空間）の 1.8%（V）・0.2%（A）（R1）です。いずれも mean-softmax のスコアに対する比で、代替スコアに対する比は未実施です。
  - 数値でも確認しました。Qwen Base の Behavioral（VAD 729、m = 17）では、softmax(mean LL, T=1) と softmax(summed LL, T=17) の確率の最大差は 8.7e-19、最頻値は完全に一致しました。平均エントロピーは 6.590 nat（一様分布 6.592）で、E_V の SD は 0.014–0.016 でした（`g1_post_qwen_base_004`）。
  - **Qwen Base の数値**: 平坦化が Behavioral の結論に与える影響を、Qwen Base のみで調べました（以下 2 項目の数値は Qwen Base で、4 モデルの結果は A-8b。両者を混同しません。事後的な感度分析で、確認的分析ではなく、主解析は置き換えません）。Reader–Self の結合 r(ΔR,ΔS) は、summed LL（T=1）で V 0.880 / A 0.911（主解析 0.809 / 0.866）と、むしろ大きくなりました。最頻値では 0.441 / 0.442 に下がり、符号と「CI が 0 を含まない」ことは維持されました。**一方、Writer の変化量を統制した偏相関は 0.14–0.42 に縮み（T=0.5 の A は CI が 0 を含む）、課題特異的な結合とは言えない点は、スコアを変えても変わりません。**
  - 主解析と G1 の数値差は、実行環境の違いと整合しますが原因は未特定です。r(ΔR,ΔS) への影響は最大 0.0016 でした。スコア方式の効果（最大 0.105、最頻値は 0.37–0.51 の低下）とは別に扱います。
  - V3 の閾値 0.1 は、刺激が自然に引き起こす Self の変化量（Qwen で V 0.072、A 0.085）より大きく、較正されていなかったことを認めます。
  - 一方で、Gate の Specificity の CI 下限は両軸とも負なので、閾値を 0 にしても判定は NO_GO です。Sufficiency の点推定は、自然変化量の 1.8%（V）、0.2%（A）でした。閾値を自然変位の 0〜100%、Endogenous の閾値を 0〜0.05 とした 96 設定でも GO になる設定はありませんでした（R1 の正式値。事後的な感度分析で、事前に指定した判定は変更しません）。ただし**この 96 設定は主解析のスコアのまま閾値だけを変えた結果で、スコアを変えた検証ではありません**。
  - **スコアを変えた検証は別に行いました（G1-b、Qwen2.5-1.5B-Instruct のみ）**。sum softmax・温度 0.5〜32・最頻値など 12 種類のスコア方式（VA 空間で独立なのは 10 通り）で、主解析の絶対閾値を維持したまま Gate を再評価したところ、**すべて NO_GO（Valence・Arousal とも）**で、Dose-response・Specificity・Endogenous relevance は全方式で不合格、Topic control は全方式で合格でした（事後的な感度分析で、主解析の判定は置き換えません）。**R1 の 96 条件（閾値を変える）と G1-b の 12 方式（スコアを変える）は別の検証で、どちらか一方が他方の代わりになるわけではありません。**
  - G1-b の制約: 方向 d_V・d_A は主解析のスコアで推定したものに固定しており、方式ごとの再推定は未検証です。最頻値の Valence は介入でも自然変位でも値が動かず、粗さによる面があります。1 モデル（Qwen2.5-1.5B-Instruct）の結果です。
  - G1-a は 4/8 モデル（Qwen Base・Qwen Instruct・Gemma Base・OLMo Instruct。A-8b）で検証済みで、残り 4 モデルは正式な比較が未完了です（Llama Instruct は参考解析のみ）。自由生成、自然変化量に対する相対値（スコア変換について）は未検証です。Gate の NO_GO 判定は、この分析で変更していません。
- 必要な追加検証: R1（閾値の感度表。正式値を確認済みで D-2 に反映。**G1-b とは別の検証**）、G1-b（スコア方式の感度。正式値を確認済みで D-2b に反映。**R1 とは別の検証**。他モデルと方向の再推定は未実施）、R4（V1 の自然変化量に対する相対値。正式 run は存在し A-6 に反映済みだが、V3 と G1 のスコア変換については未実施）、G1-a の残り 4 モデル、G2（陽性対照）。
- 修正方針:
  - 閾値を、自然な Clinical–Neutral 変化量に対する相対値で再定義した感度分析を加える。
  - 主結果は、事前に指定した絶対閾値の結果として残す。

**W2（否定的結果の代替説明と teacher forcing）** ［原文 Weakness 2］
- 回答: ご指摘に同意します。私たちの介入の失敗は、まずその介入法の限界を示すものです。
  - 座標系については、E4 は差分の注入なのでオフセットは相殺されます。また、注入ベクトルは生座標の時点で Self 自身の差分と高い cos（matched で 0.571–0.957、random donor で 0.069–0.143）を持ち、整列後の cos も raw と近い値であることを確認しました（R5）。整列を加えた E4 自体は未実施です。
  - off-manifold については、簡易的な Mahalanobis 距離（縮小推定に強く依存する目安）で見ると、主条件（matched）が閾値（実在 Self 状態の 95 分位）を超える割合は 8 モデル中 5 モデルで 6–10% ですが、Qwen Base 34%、Gemma Instruct 67% など分布外に出るモデルもあり、「おおむね分布内」とは言えません。random donor はさらに外に出やすく（69–92%）、比較条件が揃っていないという別の問題があります（R5 `e4_injection_mahalanobis.csv`、α=1）。
  - 最も重要な点として、E4 の同じタスク内の陽性対照も小さく（絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³）、この位置・この測定では交換可能性について判定する力がありませんでした。
  - そのため、「完全共有と完全独立の中間のメカニズム」を支持するという Discussion の推論は撤回し、「最も単純な完全共有モデルの予測は支持されなかった」に限定します。
  - V2 で「線形座標の不一致では説明できない」とした箇所も、整列写像の性質上その結論は導けないため撤回します。
  - Teacher forcing: 生成段階の結果が、固定された teacher-forced の中立 JSON に沿った測定であり、自然対話での選択的制御を示すものではないことに同意します。V 軸の主要段階（pre_V）までは全候補で接頭辞が共通なので V=A=5 の選択に依存しませんが、A 軸と後半の段階は依存します。「stage-position invariance」はトークン位置の一致の確認にすぎず、時間効果の頑健性の検証ではありませんでした。時間効果の主張をこの回答形式に条件付けます。別の候補系列や自由生成は未評価です（56jh-W6 も参照）。

#### Questions For Authors（Vt8r）

**Q1（代替スコアで結論は維持されるか、自然変化量に対する相対値）** ［原文 Question 1］
- 回答（2026-11-13 時点で言えること）:
  - **Qwen Base の Behavioral の Reader–Self 結合に限れば、summed LL（T=1、温度 0.5〜32）と最頻値のいずれでも、符号は正で 95% CI は 0 を含みませんでした**（r(ΔR,ΔS)、192 ペア）。値は V / A で主解析 0.809 / 0.866、summed LL（T=1）0.880 / 0.911、最頻値 0.441 / 0.442 です。
  - **V3 Gate（G1-b。Qwen2.5-1.5B-Instruct のみ）**: 12 種類のスコア方式（VA 空間で独立なのは 10 通り）すべてで NO_GO（Valence・Arousal とも）でした。Dose-response・Specificity・Endogenous relevance は全方式で不合格、Topic control は全方式で合格で、個別の合否が主解析から変わった方式はありません（事後的な感度分析。主解析の判定は置き換えません）。**これは R1（主解析のスコアで 96 の閾値設定）とは別の検証です。** ただし方向は主解析のものに固定しており、最頻値の Valence は値が動かない粗さがあります。
  - **結論全体が「維持される」とはまだ主張できません。** 検証したのは Qwen Base の行動結合と、Qwen2.5-1.5B-Instruct の V3 Gate だけです。Writer 統制後の偏相関は（Qwen Base で）0.14–0.42 に縮み、課題特異性は示せません。Behavioral の G1-a は 4 モデル（A-8b）で検証しましたが（4 モデル（Qwen Base・Qwen Instruct・Gemma Base・OLMo Instruct、A-8b）では、mean/sum（T=1）の V/A/D すべてで r>0 かつ CI 下限>0、Writer 統制後は 0.09〜0.47 に縮んで CI が 0 を含む軸・温度もあり（Qwen Instruct・OLMo Instruct の D、OLMo Instruct の A の sum T=1・T=2 は境界例）、mode は同一 run の mean との感度比較で情報を失います（OLMo Instruct の mode・V 軸は Reader 差分が定数で相関・CI が NA）。4 モデル × 3 軸 × 2 方式の 24 比較は独立な 24 件の検証ではありません。）、残りのモデルと V1 の結果は、代替スコアで再評価していません。主解析のデータに対する最頻値の再解析（R3）でも、モデル・課題によって期待値と最頻値の符号が食い違う条件が見つかっています。
  - 事後的な感度分析であり、事前登録した確認的分析ではありません。温度格子と最頻値は、「正しい」スコアを選ぶ根拠ではありません。
  - 環境による数値差（期待値の最大差 0.0141。原因は未特定）は、スコア方式の効果とは別に扱います。
  - 最頻値は 1–9 の少数の整数値に集中する粗い測定で、同じ入力でも環境が違うだけで 1440 組中 22–24 組で変わりました。最頻値で結合が低下したことを、結合の弱さとは解釈しません。同点付近の不安定性そのものは測定しておらず未確認です。
  - V3 Gate の NO_GO 判定は、この分析で変更していません。
  - **自然変化量に対する相対値（質問の後半）**: V1 は R4 で 0.039–0.328（Table 21 のピーク層、ペアごとの比の中央値、8 モデル・課題）、V3 Gate の Sufficiency は自然変位の 1.8%（V）・0.2%（A）（R1）です。代替スコア（summed LL・温度・最頻値）に対する相対値は未実施です。絶対閾値の結果は事前指定の主結果として残します。
  - **未実施**: 自由生成との比較、介入効果の Clinical–Neutral 自然変化量に対する相対値（V1 の既存の算出は別 run であり、今回の G1 には含みません）、V3 Gate の他モデルと方向の推定し直し（G4・G3）。いずれも**現時点で結果はなく**、頑健性の根拠にしません。今後の課題です。

**Q2（陽性対照と Gate の詳細）** ［原文 Question 2］
- 回答:
  - Gate の全推定値と CI は、D-2 の表のとおり Appendix Q に復元します。要約（Qwen2.5-1.5B-Instruct、L14、prompt_end、n_test=58。V / A、点推定 [95% CI]）: Sufficiency γ 0.00129 [0.00043, 0.00212] / 0.00017 [−0.00005, 0.00039]（基準: CI 下限 > 0.1）、Specificity S −0.00147 [−0.00248, −0.00044] / −0.00011 [−0.00042, 0.00022]（> 0.05）、Endogenous AR −0.0075 [−0.0366, 0.0216] / 0.0082 [0.0013, 0.0162]（> 0.05）、Topic TVD 0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045]（CI 上限 < 0.15）。判定は両軸とも NO_GO。用量反応は単調でない。
  - 同じ設定で行った別の本番 run も NO_GO だったことを併記します。
  - 陽性対照は投稿版には含まれていませんでした。Clinical の活性を中立文へ丸ごと patch する条件と、大きい α の条件による陽性対照（G2）は**未実施**で、現時点では測定系がどの程度の変化を検出できるかを示す数値がありません。そのため、Gate の NO_GO は「所定の部位・手法・採点で基準を満たさなかった」という意味にとどまり、介入一般が無効であることの証明ではありません。G2 は今後の課題で、実施した場合も事後的な較正として報告します。

**Q3（整列・オフセット補正で転移は改善するか）** ［原文 Question 3］
- 回答: W2 への回答のとおり、差分注入ではオフセット補正は原理的に効かず、Procrustes による注入ベクトルの変化も小さいことを、既存のキャッシュで確認しました。オフセット補正と Procrustes 整列を、意味を持つ形である絶対状態の置換として評価し、同じタスク内の置換を陽性対照とする実験（G5）は**未実施**です。現時点では、整列やオフセット補正で因果転移が改善するかは示せません。今後の課題です。

**Q4（H1 の符号）** ［原文 Question 4］
- 回答: ご指摘に感謝します。これは記述ミスであり、あわせて経緯も開示します。
  - 実際の判定では、Δ = d*_C − d*_D に、Qwen で得られた符号 s を掛けた s·Δ について、95% CI の下限 > 0 を基準にしました。Valence は peak と COM の両方で s = −1、Arousal は peak で −1、COM で +1 です。
  - Appendix P.49 には符号を揃える前の基準が残っていました。
  - さらに重要な点として、この符号を揃えた基準は、他の family の replication の結果を算出した後に導入したもので、事前に固定したものではありませんでした。
  - 結果は次のとおりです。
    - 符号を揃えた基準では、Valence で Llama と OLMo が合格、Gemma が不合格、Arousal は 3 family とも不合格でした。
    - P.49 の字句どおりの基準では、3 family とも不合格です。
    - Llama と OLMo の合格は因果ピークが第 0 層にあることによるもので、Qwen の d≈0.74–0.78 のピークとは質的に異なります。
  - したがって、「Qwen の深さの解離が再現された」とは主張しません。
- 修正方針:
  - P.49 を実装に合わせて書き直し、両方の基準の結果を併記する。
  - 基準の導入時期を明記する。
  - 本文の再現の記述を「部分的・探索的」に格下げする。

---

## 6. G1 結果に基づく回答の英文案、根拠対応表、未回答事項（2026-11-13 追加）

### 6.1 英文案（投稿用の短文。数値は 6.2 の保存結果に対応）

**投稿用の最終英文は §7**（査読者別・コメント別）。ここ（§6.1）は素材。字数制限は未確認（制限値は推測しない）。査読者ごとの直接回答を残し、G1-a の詳細は末尾の addendum に集め、必要なら付録へ回す。

**56jh-W2 / Vt8r-W1 (scoring)**

> We agree with the reviewers' observation. Since all candidates within a model have the same token length m (m=17 for Qwen/Llama/OLMo and 15 for Gemma in the 729-candidate VAD space), our score, a softmax of the mean log-likelihood at T=1, is exactly a softmax of the summed log-likelihood at temperature m. We verified this numerically for Qwen Base (max probability difference 8.7e-19), and the mean-softmax distribution is nearly uniform (mean entropy 6.590 nats vs. 6.592 for uniform). Our description in C.8.1 was inaccurate and will be rewritten.
>
> **Qwen Base (the numbers in this paragraph are for Qwen Base only; the four-model results are in the G1-a addendum below).** As a post-hoc sensitivity analysis (not a pre-registered confirmatory analysis, and not replacing the primary analysis), we recomputed the behavioral Reader–Self delta coupling (192 pairs) from stored candidate-level log-likelihoods. r(ΔR, ΔS) for V/A was 0.809/0.866 in the primary analysis, 0.880/0.911 with summed log-likelihood (T=1), and 0.441/0.442 with the mode (argmax); the sign was positive and the 95% CI excluded zero for every variant. However, the coupling shrinks after controlling for the Writer-task change (partial r 0.420/0.327 in the primary analysis; 0.355/0.233 for T=1 summed; 0.244/0.247 for the mode; for A at T=0.5 the CI includes zero), so it cannot be attributed to a Reader–Self-specific process. Numerical differences between the original run and our re-run (max 0.0141 in expected values) are consistent with a difference in compute environment (cause not identified; a small exploratory check on another machine also gave non-identical log-likelihoods) and changed r(ΔR, ΔS) by at most 0.0016; this is separate from the effect of the scoring rule (up to 0.105 excluding the mode). The mode is a coarse measure (it concentrates on a few integer values, and it changed for 22–24 of 1,440 stimulus–task cells between the original run and our re-run), so we do not interpret its lower coupling as evidence of a weaker association.
>
> **V3 gate (Qwen2.5-1.5B-Instruct only).** We re-scored the same stored candidate log-likelihoods under 12 scoring variants (summed log-likelihood at T=1, a temperature sweep over T=0.5–32, and the mode; ten of the twelve are distinct on the VA space because all VA candidates have equal length), keeping the pre-specified absolute thresholds. This is a post-hoc sensitivity analysis and does not replace the primary gate decision. The verdict was NO_GO for every variant, for both valence and arousal: dose-response, specificity and endogenous relevance failed under all variants, and topic control passed under all variants. This is distinct from our threshold-sensitivity analysis (96 threshold settings, primary score fixed); neither substitutes for the other. **A NO_GO means that the pre-specified criteria were not met at this layer, position and measurement. Because we have no positive control (not yet run), it does not show that the intervention is ineffective in general.** The steering directions were estimated under the primary score and held fixed, so we cannot say whether re-estimating them under each score would change the outcome; for the mode, the valence axis does not move at all (natural shift and intervention effect both 0), so that result is uninformative about effect size. The result concerns one model, one layer and one position.
>
> **Not yet evaluated:** free-form generation, effects relative to the natural Clinical–Neutral shift, a V3 positive control, and the other models for the V3 gate. We do not rely on them.

**Vt8r-Q1 (do conclusions hold under alternative scoring?)**

> Partly, and only within the scope stated above. (i) Behavioral coupling: for Qwen Base the sign and the exclusion of zero held under summed log-likelihood (T=1 and T=0.5–32) and under the mode, and for four of the eight models under the mean-softmax and summed log-likelihood at T=1 (addendum below), while the magnitude changed and the Writer-controlled partial correlation shrank (Qwen Base 0.14–0.42; four models 0.09–0.47). (ii) V3 gate: the NO_GO verdict held under all 12 scoring variants for one model, with the pre-specified thresholds and steering directions fixed to those estimated under the primary score; this does not establish that the intervention is ineffective. We do not claim that our conclusions hold in general: four models are formally compared, one model (Llama Instruct) only as a reference, V1 and the other V3 models were not re-scored, and free-form generation and normalization by the natural Clinical–Neutral change remain future work. These are post-hoc sensitivity analyses; the mode is coarse and numerically sensitive.

**G1-a addendum (four Behavioral models: Qwen Base, Qwen Instruct, Gemma Base, OLMo Instruct)**

> We extended the post-hoc scoring sensitivity analysis of the behavioral Reader–Self delta coupling to four of the eight models; formal comparisons for the remaining four models are not complete (Llama Base, Gemma Instruct and OLMo Base have not been run; Llama Instruct was run only as a reference, see below), and we do not claim the results generalize to them. The 4 models × 3 axes × 2 scores (mean-softmax and summed log-likelihood at T=1) are not 24 independent confirmations: the two scores are transformations of the same log-likelihoods and the axes share the same stimuli. We keep two comparisons apart: (i) scoring sensitivity, i.e. the mean-softmax versus the alternative scores computed from the same log-likelihoods of the same run, and (ii) reproducibility of the primary analysis, i.e. the same read-out compared across runs. Correlations or intervals that are undefined are reported as NA and are not counted as significant, non-significant, or as a change.
>
> With the mean-softmax and the summed log-likelihood at T=1, r(ΔR, ΔS) was positive and its 95% CI lower bound was positive for valence, arousal and dominance in all four models (smallest r 0.59, smallest CI lower bound 0.45). After controlling for the Writer-task change, the partial correlation shrinks considerably (0.09–0.47) and, for some axes and temperatures, the CI includes zero (e.g. dominance for Qwen Instruct and OLMo Instruct, including under the primary score); most of the coupling is thus shared with the Writer task and should not be read as task-specific. For OLMo Instruct, the Writer-controlled arousal coupling is a borderline case (sum T=1: 0.145, CI [−0.013, 0.306]; T=2: 0.162, CI [−0.006, 0.330]; the same-run mean-softmax gives 0.195, CI [0.030, 0.372]), and these two adjacent temperatures are not independent.
>
> Scoring sensitivity of the mode: for Gemma Base, the mode lost significance in all nine comparisons that were significant under the same-run mean-softmax, and one sign reversal occurred (Writer-controlled valence, from 0.382 to −0.028, CI [−0.354, 0.324]). The Gemma Base mode is degenerate (89–94% of the modes are (1,1,1)), so the Clinical–Neutral differences probably carry little information. For OLMo Instruct the valence mode is nearly constant (98.5–99.2% equal to 5) and the Reader Clinical–Neutral difference is constant over all 192 pairs, so the mode-based valence correlation and its interval are undefined (NA), not zero and not non-significant. We draw no conclusion about the presence or absence of a latent coupling from the mode, and we cannot say how general the degeneration is. Losses of significance under other temperatures (e.g. Gemma Base, Writer-controlled; OLMo Instruct, arousal) are borderline cases of dependent transformations of the same log-likelihoods and are not counted as independent refutations.
>
> Reproducibility of the primary analysis: Gemma Base was reproduced almost exactly (maximum expectation difference 8.9e-16, no mode differences), OLMo Instruct closely (0.0099, 35 of 4,320 mode entries), and Qwen less closely (0.014–0.015); we do not know the cause of these differences across runs. Llama Instruct is reported only as a reference: its chat template inserts the run date into the prompt, and the primary-analysis prompt is not stored, so its differences from the primary analysis cannot be separated from the scoring effect. These behavioral results are separate from the V3 gate analysis, which they neither change nor support.

### 6.2 主張と保存結果の対応表

すべて 2026-11-13 に保存ファイルの存在と、manifest の `status=completed` を確認した（内容の再計算は行っていない。G1-a の `g1_post_qwen_base_004` ほか 4 つの後処理 run は、修正後の再実行時の検証結果を参照）。パスは `results/rebuttal/` からの相対。

| 主張 | 根拠ファイル（列・キー） | 備考 |
|---|---|---|
| 全候補が 17 トークン、`n_scored`＝トークン数 | `g1_scoring/g1_post_qwen_base_004/verification.csv`（`all_candidates_same_length`、`n_scored_equals_n_candidate_tokens`） | Gemma m=15 と VA 空間の m は `r3_mode_flatness/…/r3_candidate_token_lengths.csv`、`summary.json` |
| softmax(mean, T=1) = softmax(sum, T=17)、最大差 8.7e-19 | 同 `verification.csv`（`mean_softmax_T1_equals_sum_softmax_T_m`）、`summary.json` の `identity` | Qwen Base のみ数値検証。他 family は同長性による数学的帰結 |
| 最頻値は mean と sum で一致 | 同 `verification.csv`（`argmax_mean_equals_argmax_sum` = 0） | |
| 再計算が G1 保存値と一致 | 同 `verification.csv`（`mean_softmax_expectations_equal_g1_stored` 1.2e-8、`delta_coupling_*_equals_g1_stored`、`writer_control_equals_g1_stored`） | 許容誤差は同ファイル |
| 主解析 CSV の結合が公表値と一致 | 同 `verification.csv`（`primary_raw_csv_delta_coupling_equals_published_*`） | 公表表 `behavioral/results/derived/aipsy_4split_summary/behavioral_aipsy_coupling_rq4.csv` |
| エントロピー・最大確率・E の範囲・最頻値の集中 | 同 `variant_summary.csv`（`entropy_mean`、`pmax_mean`、`E_V_sd`、`top_mode_fraction`） | 候補分布の平坦さ。刺激別の値は `variant_expectations.csv` |
| r(ΔR,ΔS) と 95% CI | 同 `coupling.csv`（`r_RS`、`r_RS_ci_low/high`；`variant` = `primary_raw_csv`、`mean_softmax`、`sum_softmax`、`sum_softmax_T0.5`、`mode`） | seed 42、bootstrap 1000、R2 と同じペア定義 |
| Writer 統制後の偏相関 | 同 `coupling.csv`（`partial_RS_given_W`、`…_ci_low/high`、`r_WR`、`r_WS`） | T=0.5 の A の CI は −0.016 を含む |
| 感情統制後の偏相関 | 同 `coupling.csv`（`partial_RS_given_emotion`） | |
| 環境差 ≤0.0016、スコア方式 ≤0.105（最頻値 0.37–0.51） | 同 `summary.json`（`separation_environment_vs_scoring`） | 環境差は G1 保存 CSV と主解析 CSV の差 |
| 入力・出力 SHA-256、コマンド、git SHA、seed | 同 `manifest.json`（`inputs_sha256`、`outputs_sha256`、`command`、`config_sha256`）、`summary.json` の `method` | 旧 run は引用しない |
| 40 刺激の環境差検証（O2a）と解釈の限界 | `g1_env_comparison/g1_env_check/g1_env_compare_001/summary.json`、`manifest.json`；`docs/decision_log.md` 2026-11-13 | 事後選定の探索的検証。原因は未特定 |
| R2: 8 モデルの r∆・感情統制・Writer 統制 | `r2_behavioral_coupling/20261112T083127Z_bb1560c_b9bc01dc_96110ab5/r2_long.csv`、`summary.json`、`manifest.json` | 公表値の再現は差 1.3e-15 |
| R3: 最頻値の結合（Qwen Base V 0.441）、符号の食い違い、p555 | `r3_mode_flatness/20261112T083337Z_bb1560c_b9bc01dc_fbe9fd8f/r3_mode_coupling.csv`、`r3_flatness.csv`、`summary.json` | 他モデルの値はここから読む |
| V1 の介入の大きさ ÷ 自然変化量（0.039–0.328）、Table 21 の再現 | `r4_v1_natural_shift/20261112T083211Z_bb1560c_b9bc01dc_7a570953/e3_relative_to_natural.csv`、`summary.json`、`manifest.json` | 8 モデルの V1。G1 のスコア変換とは別 |
| E2 の分解、E4 の cos・相対誤差・Mahalanobis | `r5_v1_alignment/20261112T083215Z_bb1560c_b9bc01dc_ebf71a3f/e2_decomposition.csv`、`e4_injection_vector_diagnostics.csv`、`e4_injection_mahalanobis.csv`、`summary.json`、`manifest.json` | 8 モデル。Mahalanobis は縮小推定に依存する目安 |
| 最頻値列の一致率（97.3–99.2%）、期待値の差 | `g1_scoring/g1_beh_qwen_base_001/behavioral/qwen_base/reproducibility_vs_primary.csv`（`exact_match_rate`、`max_abs_diff`） | 主解析と G1 本番の差。組数は (1−一致率)×480 で換算 |
| Gate の再計算一致、Specificity の CI、96 設定の閾値感度、自然変位に対する比 | `r1_v3_gate/20261112T082041Z_bb1560c_b9bc01dc_6004e733/summary.json`（`decision_checks`、`relative_to_natural_shift`、`sensitivity`）、`gate_criteria_all_runs.csv`、`threshold_sensitivity.csv`、`manifest.json` | Qwen2.5-1.5B-Instruct の V3 RQ1。G1-b とは別 |
| 語数差の調整（ΔWC、＋感情、＋Writer）と Δr、ΔWC の分布 | `r2b_wordcount_control/r2b_wordcount_001/r2b_wide.csv`、`r2b_long.csv`、`r2b_wordcount_descriptives.csv`、`verification.csv`、`summary.json`、`manifest.json` | 8 モデル。C3 と R2 の `partial_dW` の差は 2 つの CSV の派生値 |
| R2c: 本文から再計算した語数・文字数・文数での語数調整（Δr 0.05 未満、C3・C4 は Δr ≥ 0.19）、`word_count` 一致率 60.2%（384 文。R2b の 48.3% は 480 文） | `r2c_wordcount_recomputed/r2c_wordcount_001/`（`r2c_long.csv`、`r2c_wide.csv`、`wordcount_definition_agreement.csv`、`r2c_vs_stored.csv`、`verification.csv`、`summary.json`、`manifest.json`） | 事後的な感度分析。語数交絡の排除は言えない |
| 本文用の図（Reader–Self 散布図、V1 層別プロファイル、V3 マップ） | `r7_figures/20261112T082528Z_bb1560c_b9bc01dc_7db77b3b/`（`fig1_*`、`fig2_*`、`fig3_*`、`fig1_values.csv`、`summary.json`、`manifest.json`） | 参照先はこの run に定める。同日の先の run `…082450Z…56f848fb` とは Fig 1・2 の PNG と `fig1_values.csv` が同一で、Fig 3 の PNG と `summary.json` が異なる。現行 `scripts/rebuttal/r7_figures.py` の出力キー（`candidate_start_at_gate_layer` など）と整合するのは後の run だけで、先の run は旧版の出力（入力も 12 件と 13 件で異なり、後の run は `v3_rq1_results.json` も読む）。どちらを正式とするかの記録は `decision_log.md` にないため、この判断は 2026-11-14 の記録を根拠とする |
| G1-b: 12 方式すべて NO_GO（V・A とも）、Dose-response・Specificity・Endogenous は全方式不合格、Topic は全方式合格、個別合否の変化 0 | `g1_scoring/g1b_post_qwen_001/gate_decisions.csv`（`decision`、`*_pass`、`all_criteria_flags_match_mean_softmax`）、`summary.json` の `decisions` | Qwen2.5-1.5B-Instruct のみ。方向は固定。VA 空間で独立な方式は 10（`verification.csv` の `va_sum_softmax_T_m_equals_mean_softmax`、`va_mode_equals_mode_mean`） |
| G1-b の各方式の点推定・CI・閾値 | 同 `gate_quantities.csv`、`variant_effects.csv`（自然変位・介入移動・減衰標本数）、`recalibration_descriptive.csv`（記述的。Gate 判定ではない） | mode の V は自然変位 0、減衰標本 0 |
| G1-b の同じ run との再構成誤差 2.16e-15、判定・チェックリスト一致 | 同 `verification.csv`（`mean_softmax_vs_same_run_rq1_results/*`）、`reconstruction_vs_rq1_results.csv`（`abs_diff` の最大）、`summary.json` の `reproducibility_verified_against_same_run_rq1_results` | 後処理の組み直しの正しさの検証。主解析の再現ではない |
| G1-b と主解析の差（最大 0.00829、判定一致） | `summary.json` の `max_abs_diff_vs_primary_v3_rq1_results`、`primary_reproduction`、`verification.csv`（`mean_softmax_decision_equals_primary_v3_rq1_results`） | 参考値（別時刻・別コミット。主解析の GPU・ノードの記録がなく、同一かは不明）。許容は設けていない |
| G1-b の固定した制約・未検証 | 同 `summary.json` の `fixed_constraints`、`not_verified` | `not_verified` 第 1 項目は古い注意書き（§6.4） |
| G1-b の実行環境・dtype・構造チェック | `g1_scoring/g1b_qwen_001/manifest.json`、`v3_gate/qwen/model_info.json`（bfloat16、sdpa）、`g1b_post_qwen_001/verification.csv`（`structure/*`） | |
| G1-a 4 モデル: mean/sum（T=1）で V/A/D すべて r>0・CI 下限>0（最小 r 0.590、CI 下限最小 0.454） | `g1_scoring/g1_post_qwen_base_004/coupling.csv`、`g1a_post_qwen_instruct_003/coupling.csv`、`g1a_post_gemma_base_002/coupling.csv`、`g1a_post_olmo_instruct_002/coupling.csv`（`variant`=`mean_softmax`/`sum_softmax`、`r_RS`、`r_RS_ci_low`） | 検証済みは 4/8 モデル。Llama Instruct は含めない |
| G1-a: Writer 統制後に縮む、CI が 0 を含む軸・温度 | 同 `coupling.csv`（`partial_RS_given_W`、`…_ci_low/high`） | Qwen Instruct D（主解析でも CI が 0 を含む）、OLMo Instruct D（9 方式すべて。主解析でも 0 を含む）、Gemma Base sum T=0.5 V・T=4 D・T=8 D |
| OLMo Instruct の A 軸 Writer 統制の境界例（sum T=1: 0.145 [−0.013, 0.306]、T=2: 0.162 [−0.006, 0.330]） | `g1a_post_olmo_instruct_002/coupling.csv`、`sign_significance.csv`（`comparison_kind`=`score_sensitivity`、`lost_significance`） | 同 run の mean-softmax は 0.195 [0.030, 0.372]。隣り合う温度で独立な 2 件ではない |
| 符号逆転・有意性消失・出現（スコア感度 / 主解析の再現性を区別） | 各 run の `sign_significance.csv`（`comparison_kind`、`reference`、`evaluable`、`ci_excludes_zero`）、`summary.json` の `sign_and_significance` | 感度: 同 run の mean-softmax が基準。再現性: 同じ読み出し同士（mode は `coupling_primary_mode.csv`）。NaN は評価不能として除外し件数を別記 |
| Gemma Base mode: 9 比較で有意性消失、符号逆転 1（Writer 統制 V）は**同一 run の mean-softmax との感度比較** | `g1a_post_gemma_base_002/sign_significance.csv`（`comparison_kind`=`score_sensitivity`）、`coupling.csv`（`variant`=`mode`） | 12 件は mode 9 + 温度 3。独立な 12 件ではない。主解析の mode との再現性比較は 0 件 |
| OLMo Instruct mode・V 軸: ΔR が定数で r・偏相関・CI が NA | `g1a_post_olmo_instruct_002/coupling.csv`（`sd_dR`=0、`variant`=`mode`、`axis`=`V`）、`sign_significance.csv`（`evaluable`=False、`ci_excludes_zero`=NA） | 0 でも非有意でもなく、件数に入れない（pandas で読むときは `keep_default_na=False`） |
| mode の退化（Gemma Base で (1,1,1) が 88.8〜93.8%、OLMo Instruct は V 軸が 5 に 98.5〜99.2%） | 各 run の `variant_summary.csv`（`top_mode`、`top_mode_fraction`、`mode_555_fraction`）と主解析 CSV | Qwen Base 68.8〜89.4%、Qwen Instruct 34.4〜52.9% |
| Gemma Base: m=15 の等価性、検証全合格、期待値差 8.9e-16、mode 不一致 0 | 同 `verification.csv`、`g1a_gemma_base_001/behavioral/gemma_base/reproducibility_vs_primary.csv`、`manifest.json` | 主解析 CSV とバイト同一。ホスト・GPU 記録が主解析側に無く、同一環境かは不明 |
| OLMo Instruct: 検証全合格、期待値差 0.0099、mode 不一致 35/4320、テンプレートに動的要素なし | `g1a_post_olmo_instruct_002/verification.csv`、`g1a_olmo_instruct_001/behavioral/olmo_instruct/reproducibility_vs_primary.csv`、`model_info.json` | 実行間の差で、スコア感度とは別。主解析の描画後プロンプトは未保存 |
| Qwen Instruct: 説明可能な float32 同点 1 件、説明不能 0 | `g1a_post_qwen_instruct_003/verification.csv`（`mode_mismatch_unexplained`、`mode_mismatch_explained_by_float32_tie`）、`mode_mismatch_cells.csv` | 旧 run は引用しない |
| Llama Instruct（参考解析のみ、4 モデルに含めない） | `g1a_post_llama_instruct_002/`（`sign_significance.csv`、`model_info.json` の `prompts_sha256`） | 再現性の差は実行日（`Today Date`）の差の可能性を含み、スコア方式の効果と区別できない。split 別 mode 不一致率はどの split でも高い（47.3〜61.1%） |
| 指摘への位置づけ（事後的な感度分析） | `docs/decision_log.md` 2026-11-13（G1-a 後処理の正式化の行、G1-b 結果記録の行） | 事前登録ではない |

### 6.3 依然として未回答・未検証の査読指摘

- **56jh-W2 / Vt8r-Q1**: 自由生成（G4）との比較、自然変化量に対する相対値（G1 のスコア変換について）が未実施。検証済みの 4 モデル（Qwen Base・Qwen Instruct・Gemma Base・OLMo Instruct）以外の 4 モデルは正式な比較が未完了（Llama Base、Gemma Instruct、OLMo Base は再採点が未実施、Llama Instruct は参考解析のみ）（検証済みは 8 モデル中 4 モデル）。mode の退化が他モデルでどの程度一般的かも未確認。
- **Vt8r-W1 / Vt8r-Q1 / 56jh-W2（V3）**: V3 Gate の代替スコアリング（G1-b）は Qwen2.5-1.5B-Instruct で実施済み（12 方式すべて NO_GO、D-2b）。閾値の感度は R1 で確認済み（96 設定すべて NO_GO、D-2）。**両者は別の検証**（G1-b はスコアを変えて閾値は主解析のまま、R1 はスコアは主解析のまま閾値を変える）。**未解決**: ① 方向 d_V・d_A を各スコア方式で推定し直した場合（方向は主解析で固定）。② Qwen2.5-1.5B-Instruct 以外のモデル（V3 RQ1 は Qwen のみ実行）。③ 最頻値の Valence は値が動かず（自然変位 0）、判定に使える情報が乏しい。④ 閾値と方式の同時変化（スコアを変えて閾値も自然変位比で動かす）は記述的な再較正の表（0/24 通過）に留まり、Gate 判定としては未実施。
- **56jh-W3**: Writer 統制後に結合が弱まるという事実は、スコアを変えても残った（Qwen Base。A-8b の 4 モデルでも同様）。語数差（ΔWC）の調整だけでは結合はほとんど変わらなかった（R2b、8 モデル）が、語数以外の長さの指標は未調整で、語数交絡の完全な排除は言えない。`word_count` 列は本文の空白区切りの語数と一致率が低い（R2b 480 文で 48.3%、R2c 384 文で 60.2%）ため、R2c で本文から再計算した語数・文字数・文数でも調整したが、結果は変わらなかった（それでも排除は言えない）。課題非特異性を分離する G7（感情と無関係な評定課題）は未実施。
- **argmax の読み方**: 最頻値は粗く数値に敏感な測定で、同点付近の不安定性（最大候補と次点の差）は未測定。Qwen Base の Self A では最頻値の符号が期待値と逆（R3）。最頻値の低下を結合の弱さとは解釈できない。
- **V3 Gate**: NO_GO は変更していない。G1（Qwen Base の Behavioral）は Gate の代替スコア評価ではない。Gate の代替スコア評価は G1-b（Qwen2.5-1.5B-Instruct、12 方式すべて NO_GO。方向は固定）。
- **主解析と G1 の環境差**: 原因（GPU・ドライバ・カーネル・attention 実装等）は未特定。iag-02 側の環境情報は保存されておらず、主解析当時の環境の記録もない。
- **G1-b と主解析の数値差**: 判定は一致（NO_GO）だが数値の最大絶対差は 0.0082909646。最大は Necessity の V 軸の CI 上限（主解析 0.021596、G1-b 0.029887）。原因（環境差・非決定性など）は未特定で断定しない。A の自然変位 0.0858（G1-b、RQ1 テスト 58 行）と 0.0851（R1、媒介解析の Confirmation 96 ペア）は標本が違う別の量で、同じ量の run 間差ではない。
- **G1-b の未解決**: 方向の各方式での推定し直し、他モデル、最頻値の V が動かない問題（自然変位 0）。

### 6.4 G1-b の `summary.json` における `not_verified` と実際の検証結果の関係（誤解を招きうる記述の確認）

- **誤解を招く記述（1 件）**: `not_verified` の第 1 項目「実データでの再現性（dry-run の合成記録では証明できない。GPU 本番 run の rq1_results.json との一致で初めて検証される）」は、`scripts/rebuttal/g1_postprocess_v3_gate.py` の `summary` に固定の文字列として書かれており（約 L899–905）、検証の成否に関わらず常に出力される。`g1b_post_qwen_001` では、同じ run の `rq1_results.json` との一致は成功している（`reproducibility_verified_against_same_run_rq1_results=true`、`all_checks_passed=true`、`failed_checks=[]`、Gate 量の最大差 2.16e-15、判定・チェックリスト一致）。したがって、この第 1 項目をそのまま読むと「検証されていない」と誤解する。**実際は検証済み**で、その項目は古い（dry-run 想定の）注意書きである。第 2・第 3 項目（方向の推定し直し、Topic の長さ違いの扱いが他の候補集合・他モデルでも同じ結論か）は今も未検証で、その記述は正しい。
- **逆向きの誤解にも注意**: 検証に成功したのは「保存した対数尤度から CPU で組み直した Gate 量が、同じ GPU run が出した値と一致する」ことで、**主解析の再現ではない**。主解析との比較は判定の一致と、数値の最大絶対差 0.00829（許容なし、参考値）にとどまる。Rebuttal では「再現性を検証した」ではなく「後処理が同じ run の値を 2.16e-15 で再構成した」と書く。
- **Rebuttal 本文への扱い**: `not_verified` の第 1 項目を未検証事項として本文に転記しない。第 2・第 3 項目と、固定した方向（`fixed_constraints`）は未解決事項として書く。
- **コードは変更していない**（今回は修正禁止）。修正するなら、`not_verified` を検証結果に応じて出し分けるか第 1 項目を削る必要があり、変更後は別の run_id か後処理の再実行が要る。判断はユーザー。
- 上記以外の指摘（56jh-W1/W4–W7、ncUV、Vt8r-W2/Q2–Q4 の追加実験）は、本更新の範囲外で、状況は変わっていない。

---

## 7. OpenReview 投稿用の英文（査読者別、2026-11-14 作成、同日修正）

このセクションが投稿用の最終英文である。§6.1 は素材として残す（内容は §7 に反映済み）。各コメントは下の枠の中身をそのままコピーして貼る。

**投稿前の確認事項（未確認のもの）**
- **文字数の上限は未確認**。2500 文字を ICLR 固有の確定上限としては扱っていない（公式案内には「コメントごとに字数制限があるが数値は不明、コメント数は無制限」とだけある）。暫定の目安は 1 コメント 2000 文字程度で、最長は 1975 文字（本文の `len`、先頭の見出し行を含み、枠の記号は含まない）。実際の上限が小さい場合は、同じ査読者内でコメントを分割する。
- **General Response（GR-1、GR-2）の投稿先と可視範囲は未確認**（フォーラム直下のコメントか、各査読者への返信か、誰に見えるか）。
- **各コメントの返信先スレッドは、投稿画面で最終確認が必要**（下の表の「宛先」は査読者名だけで、スレッドの指定ではない）。
- 各コメントは、他の査読者のコメントを読まなくても主要な結論・根拠・限界が分かるように書いた（他のコメントへの参照は補足にとどめた）。
- **改訂 PDF は未作成**で、内容もページ数も確定していない。英文の「main text に入れる」とした項目は、「main text か appendix のどちらか（空き次第）」と書いてある。主張の訂正（Appendix C.8.1、P.49、「中間的メカニズム」の撤回、Table 22）は、空きに依存しない。改訂版の 10 ページ制限が付録を含むかは、公式案内からは確認できていない（確認できないことを断定していない）。現行 PDF は本文 9 ページ、参考文献 10〜12 ページ、付録 13 ページ以降で、空きは約 1 ページ。

英文には内部コード（G2〜G5 など）を使わず、未実施の内容を言葉で書いている。新しい数値は作らず、既存の保存結果（R1〜R7、R2b/R2c、G1-a、G1-b）と §5 の日本語回答にある値だけを使った。G1-a は正式 4/8 モデル、Llama Instruct は参考解析のみ。R7 の図は図番号を付けず「図」とだけ書いた（番号は改訂 PDF で確定）。

### 7.1 投稿順序とコメント数

| 順 | コメント ID | 宛先 | 内容 | 文字数 |
|---|---|---|---|---|
| 1 | GR-1 | General | Thanks, acknowledged concerns, and errors we found | 1023 |
| 2 | GR-2 | General | Scope of the new analyses and what is not done | 1601 |
| 3 | 56jh-W1 | 56jh | No figures | 1149 |
| 4 | 56jh-W2-1 | 56jh | Scoring: equivalence and Qwen Base re-scoring | 1361 |
| 5 | 56jh-W2-2 | 56jh | Scoring: Writer control, mode, run-to-run differences | 1178 |
| 6 | 56jh-W2-3 | 56jh | Scoring: four-model results | 1390 |
| 7 | 56jh-W2-4 | 56jh | Scoring: mode, NA, reproducibility | 1351 |
| 8 | 56jh-W2-5 | 56jh | Scoring: V3 gate under 12 scoring variants | 1549 |
| 9 | 56jh-W3 | 56jh | Behavioral coupling and category sharing | 1763 |
| 10 | 56jh-W4 | 56jh | Alignment and cross-task transfer | 1975 |
| 11 | 56jh-W5 | 56jh | Gate site and direction estimation | 1438 |
| 12 | 56jh-W6 | 56jh | Appendix Q and teacher forcing | 1664 |
| 13 | 56jh-W7 | 56jh | Practical guardrails | 526 |
| 14 | ncUV-W1W2 | ncUV | Structure and terminology; datasets and tasks | 1598 |
| 15 | ncUV-W3 | ncUV | Motivation for the Base-Instruct comparison | 1518 |
| 16 | ncUV-Q1 | ncUV | Novelty | 1273 |
| 17 | ncUV-Q2 | ncUV | Self-Report terminology and role-play | 1213 |
| 18 | Vt8r-W1 | Vt8r | Scoring equivalence and threshold calibration | 1973 |
| 19 | Vt8r-W2 | Vt8r | Alternative explanations of the negative result; teacher forcing | 1966 |
| 20 | Vt8r-Q1 | Vt8r | Do conclusions hold under alternative scoring; relative to natural change | 1776 |
| 21 | Vt8r-Q2 | Vt8r | Positive control and full gate estimates | 1324 |
| 22 | Vt8r-Q3 | Vt8r | Train-only alignment / offset correction | 725 |
| 23 | Vt8r-Q4 | Vt8r | Sign of the H1 replication criterion | 1287 |

合計 23 コメント（General 2、56jh 11、ncUV 4、Vt8r 6）、32621 文字、最長 1975 文字（暫定目安 2000 文字以内。分割は不要だった）。

### 7.2 指摘 18 件と英文コメントの対応表

| 査読者 | 指摘 | 日本語回答 | 英文コメント ID | 文字数 |
|---|---|---|---|---|
| 56jh | W1 | §5 56jh W1 | 56jh-W1 | 1149 |
| 56jh | W2 | §5 56jh W2 | 56jh-W2-1, 56jh-W2-2, 56jh-W2-3, 56jh-W2-4, 56jh-W2-5 | 6829 |
| 56jh | W3 | §5 56jh W3 | 56jh-W3 | 1763 |
| 56jh | W4 | §5 56jh W4 | 56jh-W4 | 1975 |
| 56jh | W5 | §5 56jh W5 | 56jh-W5 | 1438 |
| 56jh | W6 | §5 56jh W6 | 56jh-W6 | 1664 |
| 56jh | W7 | §5 56jh W7 | 56jh-W7 | 526 |
| ncUV | W1 | §5 ncUV W1 | ncUV-W1W2 | 1598（ncUV-W1W2 は W1 と W2 を 1 コメントで回答） |
| ncUV | W2 | §5 ncUV W2 | ncUV-W1W2 | 1598（ncUV-W1W2 は W1 と W2 を 1 コメントで回答） |
| ncUV | W3 | §5 ncUV W3 | ncUV-W3 | 1518 |
| ncUV | Q1 | §5 ncUV Q1 | ncUV-Q1 | 1273 |
| ncUV | Q2 | §5 ncUV Q2 | ncUV-Q2 | 1213 |
| Vt8r | W1 | §5 Vt8r W1 | Vt8r-W1 | 1973 |
| Vt8r | W2 | §5 Vt8r W2 | Vt8r-W2 | 1966 |
| Vt8r | Q1 | §5 Vt8r Q1 | Vt8r-Q1 | 1776 |
| Vt8r | Q2 | §5 Vt8r Q2 | Vt8r-Q2 | 1324 |
| Vt8r | Q3 | §5 Vt8r Q3 | Vt8r-Q3 | 725 |
| Vt8r | Q4 | §5 Vt8r Q4 | Vt8r-Q4 | 1287 |

56jh 7 件、ncUV 5 件、Vt8r 6 件の計 18 件すべてに対応する英文コメントがある。General Response は 2 コメント（GR-1、GR-2）。

### 7.3 コメント本文

#### General Response

**GR-1**（General、1023 文字）

```text
[General Response 1/2]
We thank all three reviewers. Four concerns are valid and we will address them in the revision: (1) how the output score is computed, (2) the missing quantitative results of the V3 gate and the calibration of its thresholds, (3) the interpretation of interventions without alignment, and (4) the lack of data figures in the main text and of term definitions in Methods. Each point is answered individually below under the reviewer ID and point number (for example "56jh-W2" or "Vt8r-Q4").

While revising, we also found two errors that no reviewer pointed out, and we disclose them: (a) V1 Table 22 reported rows for a layer that was not the Primary layer (the conclusion does not change); (b) for the V3 H1 replication, the criterion written in Appendix P.49 did not match the sign-aligned statistic that was actually used for the decision, and the sign-aligned criterion was introduced after the replication results had been computed, so it was not pre-specified (details in our answer to Vt8r-Q4).
```

**GR-2**（General、1601 文字）

```text
[General Response 2/2]
All new analyses are post-hoc sensitivity analyses computed from stored outputs or from re-scoring runs. None is pre-registered and none replaces a primary analysis. The scoring re-analysis of the behavioral task is formal for 4 of the 8 models; the other four are not complete.

Planned revisions: (i) report alternative scores (summed log-likelihood, temperature sweep, mode) next to the primary score and rewrite Appendix C.8.1, whose explanation was inaccurate; (ii) restore all V3 gate estimates and CIs in Appendix Q; (iii) weaken the interpretation of the behavioral coupling, which contains a large task-non-specific component (56jh-W3), and of the E4 null, which is indeterminate because its own within-task positive control (Self→Self injection) is small: the median absolute effect over the 16 model-by-axis conditions (8 models × Valence/Arousal) is 5.4e-4 (range 6e-5 to 2.7e-3; at most 1e-4 for Qwen Base); (iv) add data figures and define terms in Methods; (v) weaken "provides a mechanistic basis for selective interventions".

The revised PDF is not yet prepared. Where we say that something will go into the main text, it will go there or into the appendix depending on space under the page limit for revisions; corrections of claims (Appendix C.8.1, Appendix P.49, the "intermediate mechanism" statement, Table 22) do not depend on space.

Not done, and not claimed: free-form generation; a positive control for the V3 gate; re-evaluating the gate with the site chosen on independent data and directions re-estimated; absolute-state patching with alignment and a within-task positive control; a role-play condition; a rating control unrelated to emotion; larger-scale (3B/7B) models. We state these limits wherever they apply.
```

#### Reviewer 56jh

**56jh-W1**（W1、1149 文字）

```text
[Reviewer 56jh | W1 - no figures]
We agree: the submitted main text contains only two tables, and none of the paper's figures plots data (they are conceptual). In the revision we will (i) move the four-stage framework figure from the appendix to the main text if space allows; (ii) add a per-model scatter plot of the Reader-Self change coupling (Clinical minus Neutral, 192 pairs, 8 models; raw r from 0.56 to 0.93 across models and the V/A axes); (iii) add layer-wise decodability and causal profiles for V1; (iv) add the layer x generation-stage map of the V3 causal displacement (Qwen2.5-1.5B-Instruct).

All of these are drawn from stored derived data, with no new experiments. Items (ii)-(iv) will go into the main text or the appendix, depending on space. Figure numbers will be assigned in the revised PDF. The captions will state the limits: the scatter plot shows the raw coupling, which shrinks after controlling for the Writer task (56jh-W3); the V3 map comes from 15 discovery samples, the same data that were used to locate the peak, with no random control, and the gate site (layer 14, prompt end) is not one of its columns (56jh-W5).
```

**56jh-W2-1**（W2、1361 文字）

```text
[Reviewer 56jh | W2 - scoring | 1/5]
You are right, and we regard this as the most important limitation of our measurement. In every model all candidates have the same token length m (Qwen/Llama/OLMo: 12 in the 81-candidate VA space and 17 in the 729-candidate VAD space; Gemma: 10 and 15). Our score, the softmax of the mean log-likelihood at T=1, is therefore exactly the softmax of the summed log-likelihood at temperature m, i.e. the candidate-restricted full-JSON conditional probability flattened to its 1/m-th power. For Qwen Base (VAD, m=17) the maximum probability difference between the two forms is 8.7e-19. The flattening is strong: mean entropy 6.590 nats vs 6.592 for a uniform distribution (6.22-6.24 nats with summed log-likelihood at T=1, still about 94% of the maximum). Our justification in Appendix C.8.1 ("to remove the length bias") was inaccurate and will be rewritten; the effective temperature also differs across families.

Qwen Base only in the rest of this comment (post-hoc sensitivity analysis, not pre-registered, not replacing the primary analysis). We recomputed the Reader-Self change coupling r(dR,dS) (192 pairs) from stored candidate log-likelihoods. For V/A: primary 0.809/0.866; summed log-likelihood (T=1) 0.880/0.911; T=0.5 0.912/0.922; mode (argmax) 0.441/0.442. The sign stayed positive and every 95% CI excluded zero.
```

**56jh-W2-2**（W2、1178 文字）

```text
[Reviewer 56jh | W2 - scoring | 2/5]
Qwen Base, continued. After controlling for the Writer-task change the partial correlation shrinks: primary V/A 0.420/0.327; summed (T=1) 0.355/0.233; T=0.5 0.262/0.135 (for A the 95% CI, -0.016 to 0.278, includes zero); mode 0.244/0.247. Under every score most of the coupling is shared with the Writer task and cannot be called task-specific (see 56jh-W3). The mode is coarse: 69-89% of its values are (1,1,1) and it takes only 5-6 distinct values. Its lower coupling is compatible with this coarseness, which we did not test, so we do not read it as a weaker association.

Run-to-run numerical differences are a separate issue from the scoring rule. The original run and our re-run differ by up to 0.0141 in expected values, and in the mode for 22-24 of 1,440 cells. A small exploratory check on another machine (selected post hoc) also gave non-identical summed log-likelihoods (34 of 120). This is consistent with a possible compute-environment difference (the GPU and software of the original run were not recorded). It changed r(dR,dS) by at most 0.0016, whereas changing the scoring rule changed it by up to 0.105 (0.37-0.51 lower for the mode).
```

**56jh-W2-3**（W2、1390 文字）

```text
[Reviewer 56jh | W2 - scoring | 3/5]
Four models (formal comparison, post hoc). We repeated the analysis for Qwen Base, Qwen Instruct, Gemma Base and OLMo Instruct, i.e. 4 of the 8 models. The remaining four are not complete: Llama Base, Gemma Instruct and OLMo Base have not been run, and Llama Instruct was run only as a reference, because its chat template inserts the run date into the prompt and the primary-analysis prompt was not stored; its differences from the primary analysis therefore cannot be separated from the scoring effect, and we do not count it.

With the mean-softmax and the summed log-likelihood at T=1, r(dR,dS) was positive and its 95% CI lower bound was positive for V, A and D in all four models (smallest r 0.59, smallest lower bound 0.45). These 4 x 3 x 2 comparisons are not 24 independent confirmations: the two scores transform the same log-likelihoods and the axes share the same stimuli. After controlling for the Writer task, the partial correlation falls to 0.09-0.47 and the CI includes zero for some axes and temperatures (D for Qwen Instruct and OLMo Instruct, also under the primary score). OLMo Instruct A is a borderline case: sum T=1 0.145 [-0.013, 0.306] and T=2 0.162 [-0.006, 0.330], versus 0.195 [0.030, 0.372] for the same-run mean-softmax; these adjacent temperatures are not independent. Most of the coupling is shared with the Writer task.
```

**56jh-W2-4**（W2、1351 文字）

```text
[Reviewer 56jh | W2 - scoring | 4/5]
The mode loses information. For Gemma Base it lost significance in all nine comparisons that were significant under the same-run mean-softmax, and one sign reversed (Writer-controlled V, 0.382 to -0.028, CI [-0.354, 0.324]); 89-94% of its modes are (1,1,1), so Clinical-Neutral differences probably carry little information. For OLMo Instruct the valence mode is almost constant (98.5-99.2% equal to 5) and the Reader Clinical-Neutral difference is constant over all 192 pairs, so the mode-based valence correlation and its CI are undefined (NA); they are not zero and not non-significant, and we do not count them as a change. We draw no conclusion about a latent coupling from the mode, and we cannot say how general its degeneration is. Losses of significance at other temperatures (e.g. Gemma Base, Writer-controlled; OLMo Instruct, arousal) are borderline cases of dependent transformations of the same log-likelihoods, not independent refutations.

Reproducibility of the primary analysis is a separate comparison from scoring sensitivity: Gemma Base maximum expectation difference 8.9e-16 with identical modes; OLMo Instruct 0.0099 and 35 of 4,320 mode entries; Qwen 0.014-0.015. We do not know the causes of these differences; the primary-analysis prompts, software versions and hardware were not recorded.
```

**56jh-W2-5**（W2、1549 文字）

```text
[Reviewer 56jh | W2 - scoring | 5/5]
V3 gate (Qwen2.5-1.5B-Instruct only). We re-scored the stored candidate log-likelihoods under 12 scoring variants (summed log-likelihood at T=1, a temperature sweep T=0.5-32, and the mode; ten of the twelve are distinct in the VA space because all VA candidates have equal length), keeping the pre-specified absolute thresholds. This is post hoc and the primary gate decision is unchanged. The verdict was NO_GO for every variant, for valence and arousal: dose-response, specificity and endogenous relevance failed under all variants and topic control passed under all; no criterion changed pass/fail relative to the primary score. This is different from our threshold-sensitivity analysis (96 threshold settings with the primary score fixed; none gave GO).

How far the NO_GO can be read: it means that the pre-specified criteria were not met at this layer, position and measurement. We have no positive control (not yet run), so it does not show that the intervention is ineffective in general. The steering directions were estimated under the primary score and kept fixed, so we cannot say whether re-estimating them per score would change the outcome. For the mode the valence axis does not move at all (natural shift and intervention effect both 0), so that result says nothing about effect size. This concerns one model, one layer and one position. Not yet evaluated: free-form generation, effects relative to the natural Clinical-Neutral shift for the alternative scores, and other models for the V3 gate.
```

**56jh-W3**（W3、1763 文字）

```text
[Reviewer 56jh | W3 - behavioral coupling and categories]
Category sharing does not explain the coupling, but the re-analysis shows a different and important limitation (post hoc, 8 models x V/A). Controlling for emotion category, or for emotion x domain, leaves the coupling about as large (partial correlation 0.543-0.927 with emotion, 0.483-0.940 with 48 emotion x domain cells; all CI lower bounds > 0). However, the Writer task is coupled just as strongly: controlling for the Writer-task change, the Reader-Self partial correlation ranges from -0.153 to 0.432, with the CI lower bound above zero in 14 of 16 tests. Reader and Self scores also correlate strongly on Neutral texts alone, and randomly re-pairing Clinical and Neutral texts hardly changes the correlation.

Word-count differences do not explain it either: adjusting for the word-count difference alone or with emotion changes the coupling by -0.04 to +0.05 (stored word counts) and by less than 0.05 when words, characters or sentences are recomputed from the text. With the Writer adjustment the coupling falls markedly (-0.131 to 0.460; CI lower bound > 0 in 14 of 16); this drop is due to the Writer adjustment, not to length. We do not claim that length confounding is excluded: token count and content length are not adjusted, and the stored word_count agreed with whitespace word counts for only 48.3% of 480 texts (60.2% of 384 texts when recomputed).

Hence r = 0.56-0.93 contains a large task-independent component and is not evidence of shared emotion processing. We will limit the behavioral result to a descriptive covariation and add the task-non-specificity analysis to the main text or the appendix, depending on space. A control rating task unrelated to emotion is not yet done.
```

**56jh-W4**（W4、1975 文字）

```text
[Reviewer 56jh | W4 - alignment and cross-task transfer]
We decomposed the failure as you suggested. (1) The large negative direct-transfer R^2 in V1 is mainly due to task offset/scale mismatch and overfitting of a full-dimensional probe. At the layer used in Table 19 for Qwen Base valence (layer 15, the layer with the maximum alignment gain, chosen post hoc), per-task standardization alone raises R^2 from -52.9 to -4.7, and the within-task R^2 of the same probe is itself negative (-0.988 / -0.971). At the Reader decodability peak layer of E1 (layer 22; chosen without looking at the alignment gain, but on the same EmoBank data, so it is also a data-dependent choice and not a pre-specified or independent layer) the corresponding values are -9.6 (raw) and -2.8 (per-task standardized). Because Table 19 selected its layer by maximum gain, its gain is inflated; we will replace it with a version at the E1 peak layer. (2) E4 injects the within-pair difference (Clinical minus Neutral), so the task mean offset cancels by construction. Consistently, the cosine between the injected Reader difference and the Self difference at the Primary layer was 0.571-0.957 for matched pairs (smallest for Gemma Instruct) and 0.069-0.143 for random donors (8 models), and it stays close to the raw value after Procrustes alignment. (3) More fundamentally, the within-task positive control of E4 (Self to Self) also has an effect of only a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so the measurement could not detect an intervention at this position. The E4 null is therefore indeterminate; it is not evidence against interchangeability.

Not done: absolute-state patching with a Discovery-trained Procrustes/offset correction, evaluated with within-task replacement as positive control. Until it is run we cannot say whether alignment improves causal transfer. We will withdraw the claim that the results support an "intermediate mechanism" (Abstract, Section 4.2, Discussion, Conclusion) or limit it accordingly.
```

**56jh-W5**（W5、1438 文字）

```text
[Reviewer 56jh | W5 - gate site and direction estimation]
Both facts are as you say. The gate site (layer 14, relative depth 0.519, prompt end) was fixed as a code default before the RQ2 maps were computed; it was not externally registered. RQ1 uses an encoding direction (Reader score to hidden state) and RQ2 a decoding direction (hidden state to Reader score), and we have not verified that they agree (the direction vectors were not saved).

What the existing results support: at the prompt-end site the effect is tiny whatever the direction estimator (estimating the decoding direction on the 96 Discovery pairs, which are disjoint from the Confirmation half, and injecting it at all layers into a stratified subset of 16 Discovery stimuli gave at most 0.0055). As additional post-hoc checks, we re-ran this analysis twice (same commit, model revision, seed and input data) on H100-class GPUs; we have not individually confirmed which GPU the original run used. On an NVIDIA H100 NVL (the run we adopt as the additional check) the maximum effect was 0.0053 (original: 0.0055) at layer 3, the same layer as in the original run. In an earlier run on an NVIDIA H100 it was 0.0055 at layer 6. The 28-layer profiles differ from the original (maximum absolute difference about 0.0019 and 0.0015). We chose the adopted run after seeing both results, not by a pre-specified criterion, and have not identified the cause of the differences. Large effects appeared immediately before the scored digit tokens (pre_V, pre_A) at relative depth about 0.74-0.78 (causal displacement 0.0327 for V and 0.0570 for A). But these are the data used to find them, with n=15 and no random control, and even there the point estimates stay below the threshold of 0.1. We therefore cannot say that this site would pass, nor that it would not. We agree that the gate failure does not imply that there is no robust causal influence on later representations, and we will restrict the conclusion to "failure at one pre-specified site, one method and the prompt-end position".

Not done: a re-evaluation with the site chosen on independent data, one direction estimator used throughout, random controls and the pre_V/pre_A positions.
```

**56jh-W6**（W6、1664 文字）

```text
[Reviewer 56jh | W6 - missing Appendix Q table; teacher forcing]
We apologize that the table was missing. All estimates were saved and will be restored in Appendix Q (slopes for sufficiency, specificity, attenuation ratio and topic TVD, with point estimates, 95% CIs, thresholds and decisions, plus the mediated-attenuation values). Summary (Qwen2.5-1.5B-Instruct, layer 14, prompt end, n_test=58; point estimate [95% CI], V / A): sufficiency 0.00129 [0.00043, 0.00212] / 0.00017 [-0.00005, 0.00039] (criterion CI lower > 0.1); specificity -0.00147 [-0.00248, -0.00044] / -0.00011 [-0.00042, 0.00022] (> 0.05); endogenous relevance (attenuation ratio) -0.0075 [-0.0366, 0.0216] / 0.0082 [0.0013, 0.0162] (> 0.05); topic TVD 0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045] (CI upper < 0.15). Verdict: NO_GO on both axes. The specificity CI lower bound is negative for both axes, so the verdict is NO_GO even with a threshold of 0. A second production run with the same settings was also NO_GO.

Teacher forcing: up to the main V-axis stage (pre_V) the prefix is common to all candidates, so that stage does not depend on the V=A=5 choice; the A axis and later stages do. What we called "stage-position invariance" only confirmed that token positions agree; it was not a robustness test of the temporal effect. In the revision we will condition the temporal claim on this response format and fix the "Table ??" references and table labels.

Not done: an evaluation with alternative candidate sequences (key order, whitespace) and random-direction controls, and a comparison with free-form generation. Until then the temporal effect is claimed only for this format.
```

**56jh-W7**（W7、526 文字）

```text
[Reviewer 56jh | W7 - practical guardrails]
We agree. Our study does not show suppression of Self while preserving Reader; the measurements are limited to a numeric rating format; and only 1-1.5B models are studied. Auxiliary analyses at larger scale (3B/7B) are not complete and are not reported as results. We will weaken "provides a mechanistic basis for selective interventions" in the Abstract and Conclusion to "motivates future evaluation of", and state these three limits in Section 5.1 and in the limitations section.
```

#### Reviewer ncUV

**ncUV-W1W2**（W1, W2、1598 文字）

```text
[Reviewer ncUV | W1 - structure and terminology; W2 - datasets and tasks]
W1: We agree. Many terms first appear in Results, and "Single Recoverable Bottleneck" was not defined in the paper. We will add a glossary paragraph to Section 3 (or to an appendix glossary if space is short) with an operational definition and the corresponding test for each term. Causally interchangeable code: a difference representation from one task, injected into another task, moves the output about as much as an injection within the same task (V1 E4). Erasure: emotion information is no longer decodable in the Instruct model (V1/V2 decodability). Uniform relocation: the peak of information or causal influence shifts uniformly to deeper layers (V2 H1b/H3). Reader-Self separation: less sharing between the tasks (V2 H2). Recoverable bottleneck: transplanting Base representations restores the distribution (V2 H4). We will label V2 and V3 hypotheses separately (e.g. V2-H1) and add result figures (a per-model Reader-Self scatter plot, layer-wise profiles, a V3 layer x stage map) and a summary table, in the main text or the appendix depending on space. The quoted sentence will be rephrased as "emotion information remains decodable in Instruct models, but its geometry, sharing and causal use differ from Base", noting that Valence decodability decreases for Qwen.

W2: We will state as limitations that the study uses two datasets (EmoBank, AIPsy-Affect), numeric rating tasks, and four model families at 1-1.5B. Extension to larger scales is future work; incomplete scale analyses are not treated as results.
```

**ncUV-W3**（W3、1518 文字）

```text
[Reviewer ncUV | W3 - motivation for the Base-Instruct comparison]
The motivation was insufficiently explained. The starting observation: on EmoBank (3-way), some Instruct models collapse their self-report to exactly neutral (5,5,5) much more often than Base models (Self: Qwen Instruct 41.4%, OLMo Instruct 76.9%; the four Base models about 0-1.5%). This does not hold for all Instruct models (Llama Instruct and Gemma Instruct: 0%) and it depends on the dataset (OLMo Instruct on AIPsy 4-split: 26.9-42.1%). Output alone cannot tell whether emotion information was lost (Erasure) or retained but read out or used differently. The four hypotheses were set up to make this distinction falsifiable at the level of internal representations.

Contribution to the central question: how the relation between Reader and Self changes with post-training, i.e. whether their link comes from a fixed shared mechanism or from a read-out reorganized by training. Concrete results: Erasure was not supported by V1 decodability (but Qwen Valence decreased); uniform deeper relocation (H1b) was not supported and was reversed for Valence Reader; reduced sharing (H2) and recovery (H4) were not supported; a change in the causal profile (H3, q=0.044) appeared only in the task-dependent component of Valence. We will add a short Section 3.5 (or an appendix paragraph if space is short) that runs: observation, two explanations that output cannot separate, four hypotheses with falsification criteria, relation to the central question.
```

**ncUV-Q1**（Q1、1273 文字）

```text
[Reviewer ncUV | Q1 - novelty]
Our contribution is: (i) eliciting, for the same stimuli, the model's prediction of another person's (an average human reader's) affect and its first-person self-rating independently, and comparing them under one framework at three levels (behavior, representation, causal intervention); (ii) testing how this relation changes with post-training under matched prompt formats. The closest prior work (Martorell and Bianchi, 2026) relates probe-defined internal states to self-reports; it does not address the relation to other-prediction or the causal interchangeability between tasks.

We should also say plainly that, in our re-analysis, the main positive behavioral result (Reader-Self coupling) contains a large task-non-specific component: the raw coupling is 0.56-0.93 across models and remains after controlling for emotion category, but when the Writer-task change is controlled the partial correlation drops to between -0.153 and 0.432 (8 models, valence and arousal). The contribution therefore shifts to showing, with a controlled design, that behavioral coupling, decodability and causal use must be distinguished to avoid over-interpretation. We will state the differences from prior work in 2-3 sentences at the end of Section 2.
```

**ncUV-Q2**（Q2、1213 文字）

```text
[Reviewer ncUV | Q2 - "Self-Report" and role-play]
We agree about the anthropomorphism risk. We will consider replacing "Self-Report" with a term that names the output format, e.g. "self-referential affect rating"; the paper already states that no subjective experience is implied. Operationally, Reader, Self and Writer use the same text and answer format; only the perspective of the instruction differs ("estimate the affect of an average human reader", "rate your own affective state", "estimate the writer's affect"), each as an independent forward pass. Self does not instruct a persona or role-play.

As you note, Reader and Self both condition the model on a perspective, and the only basis for separating Self from ordinary prediction or role-play is the difference in instruction perspective. Our question is exactly how much internal processing is shared when only the perspective differs. We have not run a role-play prediction condition (e.g. "as a human reader, rate the emotion you feel"). We will align the definition with the implementation (the V2/V3 Reader instruction does not contain "average human") and, if possible, add a role-play condition as an auxiliary experiment; it is not done yet.
```

#### Reviewer Vt8r

**Vt8r-W1**（W1、1973 文字）

```text
[Reviewer Vt8r | W1 - scoring and threshold calibration]
The equivalence you describe holds exactly; we verified equal candidate length in all models, and the effective temperature differs by family (m = 10/12 in the VA space, 15/17 in the VAD space). For Qwen Base the maximum probability difference between the two forms is 8.7e-19 and the mean-softmax is nearly uniform (mean entropy 6.590 vs 6.592 nats). We re-scored the behavioral task for four of the eight models (post hoc): for mean-softmax and summed log-likelihood at T=1 the Reader-Self coupling stayed positive with a positive CI lower bound (smallest r 0.59), but the Writer-controlled partial correlation falls to 0.09-0.47 and the mode loses information. For Qwen Base, coupling r(dR,dS) for V/A is 0.809/0.866 (primary), 0.880/0.911 (summed, T=1) and 0.441/0.442 (mode); with the Writer change controlled it falls to 0.14-0.42 (T=0.5, A: the CI includes zero).

Threshold calibration: we acknowledge that the V3 threshold of 0.1 exceeds the change that stimuli naturally induce in Self (Qwen: V 0.072, A 0.085) and was not calibrated. Still, the specificity CI lower bound is negative for both axes, so the verdict is NO_GO even with a threshold of 0; the sufficiency point estimate is 1.8% (V) and 0.2% (A) of the natural change; and none of 96 settings (thresholds at 0-100% of the natural shift, endogenous threshold 0-0.05) gives GO (post hoc; the pre-specified decision is unchanged). These 96 settings vary only the threshold, with the primary score fixed. The separate scoring check (12 scoring variants, Qwen2.5-1.5B-Instruct only, steering directions fixed to those from the primary score) also gives NO_GO for all of them. Neither shows that the intervention is ineffective in general, because no positive control has been run. We will add a sensitivity analysis with thresholds defined relative to the natural Clinical-Neutral change and keep the absolute-threshold result as the primary result.
```

**Vt8r-W2**（W2、1966 文字）

```text
[Reviewer Vt8r | W2 - alternative explanations of the negative result; teacher forcing]
We agree: the failure first shows a limit of our intervention method. Coordinates: E4 injects a difference, so offsets cancel; the injected vector already has a high cosine with the Self difference in raw coordinates (matched 0.571-0.957, random donors 0.069-0.143; Primary layer, 8 models), so we expect little room for improvement by alignment (an aligned E4 has not been run). Off-manifold: using a Mahalanobis distance (a rough indicator that depends strongly on shrinkage), the share of matched injections beyond the 95th percentile of real Self states is 6-10% in 5 of 8 models, but 34% for Qwen Base and 67% for Gemma Instruct, and other models also leave the distribution, so "mostly on-distribution" cannot be claimed. Random donors go further out (69-92%), so the comparison conditions are not matched. Most importantly, the within-task positive control of E4 is also a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so this position and measurement cannot decide interchangeability.

We therefore withdraw the Discussion inference that supports an "intermediate between fully shared and fully independent mechanism", and restrict it to "the prediction of the simplest fully shared model was not supported". We also withdraw the V2 statement that linear coordinate mismatch cannot explain the result, because it cannot be derived for an alignment map. Teacher forcing: we agree that teacher-forced candidates do not by themselves show control in natural dialogue. Up to the main V-axis stage (pre_V) the prefix is common to all candidates, so that stage does not depend on the V=A=5 choice; the A axis and later stages do. What we called "stage-position invariance" only confirmed that token positions agree; it was not a robustness test of the temporal effect. We will condition the temporal claim on this response format; alternative candidate sequences and free-form generation have not been evaluated.
```

**Vt8r-Q1**（Q1、1776 文字）

```text
[Reviewer Vt8r | Q1 - do conclusions hold under alternative scoring?]
Partly, and only within the scope below (all post-hoc sensitivity analyses). Behavioral coupling: for Qwen Base the sign was positive and every 95% CI excluded zero under summed log-likelihood (T=1 and T=0.5-32) and under the mode (V/A: 0.809/0.866 primary; 0.880/0.911 summed, T=1; 0.441/0.442 mode). For four of the eight models the same held for the mean-softmax and for summed log-likelihood at T=1 (Qwen Base, Qwen Instruct, Gemma Base, OLMo Instruct; smallest r 0.59, smallest CI lower bound 0.45). However, these are not 24 independent confirmations, the Writer-controlled partial correlation shrinks (Qwen Base 0.14-0.42; four models 0.09-0.47), and the mode is coarse and numerically sensitive (it lost significance in Gemma Base and is undefined for OLMo Instruct valence).

V3 gate: the NO_GO verdict held under all 12 scoring variants for one model, with the pre-specified absolute thresholds and directions fixed to those estimated under the primary score; this does not show that the intervention is ineffective. Relative to the natural Clinical-Neutral change: for the gate the sufficiency point estimate is 1.8% (V) and 0.2% (A) of it; for V1, the per-pair ratio of the intervention magnitude to the natural Clinical-Neutral change, taken as the median over pairs at the peak layer of Table 21, is 0.039-0.328 across the 8 models and tasks (a separate post-hoc computation). We have not repeated this normalization for the alternative scores.

We cannot claim that the conclusions hold generally: four models are formally compared (Llama Instruct only as a reference), V1 and the other V3 models were not re-scored, and free-form generation is not done. We will report these when available.
```

**Vt8r-Q2**（Q2、1324 文字）

```text
[Reviewer Vt8r | Q2 - positive control and full gate estimates]
All gate estimates will be restored in Appendix Q (Qwen2.5-1.5B-Instruct, layer 14, prompt end, n_test=58; point estimate [95% CI], V / A). Sufficiency gamma: 0.00129 [0.00043, 0.00212] / 0.00017 [-0.00005, 0.00039] (criterion: CI lower > 0.1). Specificity S: -0.00147 [-0.00248, -0.00044] / -0.00011 [-0.00042, 0.00022] (CI lower > 0.05). Endogenous AR: -0.0075 [-0.0366, 0.0216] / 0.0082 [0.0013, 0.0162] (CI lower > 0.05). Topic TVD: 0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045] (CI upper < 0.15). Verdict: NO_GO on both axes. The dose-response is not monotonic. A second production run with the same SHA and seed was also NO_GO; the difference between runs is of the same order as the effect and is probably due to bf16 non-determinism.

A positive control was not part of the submission. A condition that patches the full Clinical activation into the neutral text, and a large-alpha condition, have not been run, so we currently have no number showing what change the measurement can detect. NO_GO therefore means only that the criteria were not met under the specified site, method and scoring; it does not prove that interventions are ineffective in general. A positive control is future work; if run, it will be reported as a post-hoc calibration.
```

**Vt8r-Q3**（Q3、725 文字）

```text
[Reviewer Vt8r | Q3 - does train-only alignment or offset correction improve causal transfer?]
Not shown yet. As explained in our answer to W2, E4 injects within-pair differences, so offset correction cannot matter in principle, and the change of the injected vector under Procrustes alignment is small (checked on cached data). Offset correction and Procrustes alignment are meaningful for absolute-state replacement, which should be evaluated with within-task replacement as a positive control. We have not run this experiment, so we cannot say whether alignment or offset correction improves causal transfer. It is future work, and the E4 null remains indeterminate (the within-task positive control is itself a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base)).
```

**Vt8r-Q4**（Q4、1287 文字）

```text
[Reviewer Vt8r | Q4 - sign of the H1 replication criterion]
Thank you; this is a writing error, and we also disclose how the criterion came about. The actual decision used Delta = d*_C - d*_D multiplied by the sign s obtained in Qwen, and required the lower bound of the 95% CI of s*Delta to be > 0. For Valence s = -1 for both the peak and the center of mass; for Arousal s = -1 for the peak and +1 for the center of mass. Appendix P.49 still contained the criterion before sign alignment. More importantly, the sign-aligned criterion was introduced after the replication results of the other families had been computed; it was not fixed in advance.

Results: under the sign-aligned criterion Llama and OLMo pass for Valence, Gemma fails, and Arousal fails in all three families; under the literal P.49 criterion all three families fail. The passes of Llama and OLMo arise because the causal peak is at layer 0, which is qualitatively different from the Qwen peak at relative depth about 0.74-0.78. We therefore do not claim that the depth dissociation of Qwen was replicated. In the revision we will rewrite P.49 to match the implementation, report both criteria, state when the sign-aligned criterion was introduced, and downgrade the replication statement to partial and exploratory.
```

# 最終回答
提出用にそのまま貼り付けられる最終回答

# Reviewer 56jhへの回答

丁寧な査読と建設的なご指摘に感謝いたします。特に、スコアリングの妥当性、行動結合の解釈、タスク間の因果的転移、State Induction Gateの評価方法に関するご懸念は重要であると考えています。以下、各項目に回答し、追加解析の結果と改訂方針を示します。

### W1. 図の欠落について

ご指摘のとおり、投稿版では結果を理解するための図が不足していました。

改訂版では、付録の4段階の実験フレームワーク図を本文に移し、Reader–Selfの変化量の散布図、層別のデコード可能性と因果効果のプロファイル、生成段階と層の関係を示す図を追加します。これにより、行動・表現・因果の各分析がどのようにつながるかを明確にします。

### W2. スコアリングの妥当性について

ご懸念は数学的に正しいものです。全候補のトークン長が各モデル・候補空間内で等しいことを確認しました。したがって、平均対数尤度にsoftmaxを適用する本研究の方法は、系列対数尤度の総和に温度 (T=m) のsoftmaxを適用する方法と厳密に等価です。

トークン長 (m) はモデル系列と候補空間によって異なり、実効温度も異なります。Qwen Baseの729候補空間では、平均対数尤度による分布の平均エントロピーは6.590 natであり、一様分布の6.592 natに極めて近い値でした。この平坦化が測定感度に影響することを認めます。

この問題を評価するため、事後的な感度分析を実施しました。Qwen BaseのReader–Self変化量相関は、主解析ではValence/Arousalが0.809/0.866、系列対数尤度の総和による採点では0.880/0.911、最頻値による採点では0.441/0.442でした。いずれも正の相関を示し、95%信頼区間は0を含みませんでした。ただし、相関の大きさは採点方式に依存します。

また、Writerの変化量を統制すると、相関は大きく低下しました。これは採点方式を変えても共通しており、観察された結合をReader–Self固有の感情処理の共有と解釈することはできません。

代替スコアによる行動結合の再解析は、現時点で8モデル中4モデルに実施しています。系列対数尤度の総和による採点でも各モデルのValence/Arousal/Dominanceで正の相関が確認されましたが、Writer統制後の結果にはモデル・軸による差があります。したがって、全モデルでの頑健性が確立したとは主張しません。

V3 Gateについても、Qwen2.5-1.5B-Instructで12種類のスコア方式を比較しました。全方式でValence・ArousalともにNO_GOとなり、各判定基準の合否も変わりませんでした。別途実施した96種類の閾値設定でもGOとなる条件はありませんでした。ただし、これらは事後的な分析であり、代替スコアごとの方向ベクトルの再推定や自由生成による評価は実施していません。

改訂版では、スコアリングの数学的性質と平坦化を明示し、検証済みの代替スコア結果を追加します。また、絶対尺度上の効果だけでなく、自然なClinical–Neutral変化量に対する相対的な大きさを報告します。主解析の結果は維持しますが、その解釈を測定方式に条件付けます。

### W3. 行動結合と感情カテゴリーの交絡について

ご指摘を受け、感情カテゴリーとドメインを統制した事後的な追加解析を実施しました。

8モデルのValence/Arousalについて、感情カテゴリー統制後の偏相関は0.543–0.927、感情カテゴリーとドメインの48セルを統制した場合も0.483–0.940であり、いずれも95%信頼区間の下限は0を超えました。したがって、観察された結合は、これらのカテゴリー変数だけでは説明し切れません。

一方、Writerの変化量を統制するとReader–Self偏相関は−0.153〜0.432に低下しました。また、Neutral刺激のみでもReaderとSelfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。

語数差を調整した追加解析でも相関の変化は小さく、主な低下はWriterの統制に由来しました。ただし、刺激の長さや意味内容に由来する交絡を完全に排除できたわけではありません。

以上より、当初の強いReader–Self結合は、共通刺激に対する課題非特異的な応答成分を大きく含むと解釈します。感情カテゴリーを統制しても相関が残ることは、共有された感情処理の存在を直接支持するものではありません。

改訂版では、この結果を記述的な共変動として位置づけ、Writer統制および課題非特異性の分析を加えます。

### W4. 表現の整列とタスク間因果転移について

ご指摘を受け、直接転移の失敗を再検討しました。

Qwen BaseのValenceでは、ReaderからSelfへの直接デコードの (R^2) は−52.9でしたが、タスク別の標準化によって約−4.7まで改善しました。さらに、投稿版Table 19では整列改善量に基づいて層を事後選択していたため、Readerのデコード性能に基づく層で再評価したところ、対応する値は−9.6から−2.8となりました。したがって、大きな負の (R^2) には、オフセット・スケールの不一致やprobeの汎化性能の問題が含まれます。

一方、E4はClinical–Neutralの差分ベクトルを注入するため、タスク間の平均オフセットは構成上相殺されます。8モデルでReader由来の注入差分とSelf自身の差分のcosine similarityを調べたところ、対応する刺激では0.571–0.957、ランダムな刺激では0.069–0.143でした。

しかし、より重要な限界として、同一タスク内の陽性対照であるSelf→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。したがって、現在の介入位置と測定方法では、タスク間の因果的交換可能性を十分に判定できません。

このため、E4の否定的結果を共有メカニズムの不存在の証拠とは扱わず、判定不能な結果として位置づけます。改訂版では、中間的なメカニズムを支持するという強い解釈を撤回します。整列後の絶対状態置換と、その陽性対照による検証は未実施であり、今後の検証課題として明記します。

### W5. Gateの介入位置と方向推定について

ご指摘のとおり、Gateで用いた部位と、その後の探索的分析で強い効果が観察された部位は異なります。

Gateの介入部位はL14、相対深さ0.519、prompt_endであり、後続の探索的マップに先立ってコード上の既定値として固定されていました。ただし、外部で事前登録した部位ではありません。

また、RQ1はReader評定から隠れ表現を予測するencoding方向、RQ2は隠れ表現からReader評定を予測するdecoding方向を用いており、両者の一致は確認していません。

Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endでの最大効果は0.0055でした。なお、同一のコミット、モデルのrevision、乱数シード、入力データでこの解析を再実行する追加検証を、H100系GPUで2回行いました（元の実験の実行GPUは個別には確認できていません）。正式な追加検証として採用したNVIDIA H100 NVLでは、prompt_endでの最大効果は0.0053で、最大を与える層は元の実験と同じ第3層（L3）でした。先行して行ったNVIDIA H100での1回では、最大効果は0.0055、最大を与える層は第6層（L6）でした。いずれも28層の層別の値には差が残り（元の実験との最大絶対差は、H100 NVLで約0.0019、H100で約0.0015）、完全には再現していません。どちらを代表結果とするかは2回の結果を見た後に決めており、事前に定めた基準によるものではありません。差の原因は特定できていません。一方、より大きな効果が観察されたのは、評定トークン直前のpre_V/pre_A、相対深さ約0.74–0.78でした。ただし、後者は探索に使用したデータ上の結果であり、サンプル数15、ランダム対照なしという制約があります。

したがって、Gateの失敗から、他の介入位置や方向推定法でも頑健な因果効果が存在しないとは結論できません。

改訂版では、Gateの結論を「指定した部位・方向推定法・介入手順において判定基準を満たさなかった」という範囲に限定します。

### W6. Appendix Qの欠落とteacher forcingについて

定量結果の表が欠落していたことをお詫びします。全推定値は保存されており、改訂版のAppendix Qに復元します。

Qwen2.5-1.5B-Instruct、L14、prompt_end、テスト刺激58件について、主要な結果は以下のとおりです（Valence / Arousal、括弧内は95%信頼区間）。

- Sufficiency：0.00129 [0.00043, 0.00212] / 0.00017 [−0.00005, 0.00039]
- Specificity：−0.00147 [−0.00248, −0.00044] / −0.00011 [−0.00042, 0.00022]
- Endogenous attenuation ratio：−0.0075 [−0.0366, 0.0216] / 0.0082 [0.0013, 0.0162]
- Topic TVD：0.0036 [0.0031, 0.0043] / 0.0039 [0.0033, 0.0045]

事前に指定した基準では、両軸ともNO_GOでした。改訂版には各指標の閾値、信頼区間、合否、および関連するattenuationの結果を含めます。

Teacher forcingに関するご指摘にも同意します。Valenceの主要評価位置pre_Vまでは全候補で接頭辞が共通ですが、Arousalや後続の生成段階は固定された先行トークンに依存します。

また、投稿版で用いた「stage-position invariance」はトークン位置の一致を確認したものであり、生成過程の時間的な頑健性を検証したものではありませんでした。

改訂版では、この結果を固定されたJSON回答形式における探索的知見に限定します。自由生成や異なる候補系列での再現性は未検証であることを明記し、誤った表参照も修正します。

### W7. 実用的なガードレールへの応用について

ご指摘に同意します。本研究は、Reader Predictionを保持しながらSelfに関する表現だけを選択的に抑制する介入を実証していません。

また、評価は数値評定形式、2つのデータセット、1–1.5Bパラメータのモデルに限定されます。自然対話や大規模モデルへの一般化は検証できていません。

改訂版では、選択的な心理的ガードレールの「メカニズム的基盤を提供する」という表現を撤回し、今後の評価を動機づける探索的知見として位置づけます。

本研究の主な貢献は、行動上の結合、内部情報のデコード可能性、因果的な利用可能性を区別して評価した点にあります。これらの関係について、得られた証拠を超えた主張を行わないよう、Abstract、Discussion、Conclusionを修正します。

## 2. Reviewer ncUVへの回答

# Reviewer ncUVへの回答

丁寧な査読とご指摘に感謝いたします。特に、論文の構成、Base–Instruct比較の動機、新規性の説明、およびSelf-Reportという用語に関するご懸念は、研究の目的と結果を正確に伝えるうえで重要です。以下、各項目に回答します。

### W1. 図表の不足と用語の不明確さについて

ご指摘のとおり、投稿版では主要な結果が付録に偏り、複数の概念が十分に定義されていませんでした。特に「Single Recoverable Bottleneck」は明確な操作的定義を与えていませんでした。

改訂版では、Methodsに主要用語の定義と対応する検証方法を整理します。

- **Causally Interchangeable Code：** あるタスクから得た差分表現を別のタスクに注入し、同一タスク内の注入と同程度の出力変化が生じること。
- **Erasure：** post-training後に感情関連情報のデコード可能性が失われること。
- **Uniform Relocation：** 情報または因果的効果のピークが一様に深い層へ移動すること。
- **Reader–Self Separation：** ReaderとSelfの表現上の共有が減少すること。
- **Recoverable Bottleneck：** Baseモデルの表現を移植することで、変化した評定分布が回復すること。

また、4段階の実験フレームワーク図、主要な散布図、層別プロファイル、および結果の要約表を本文に追加します。仮説ラベルも分析間で区別できるよう整理します。

ご指摘の一文については、「Instructモデルでも感情関連情報はデコード可能である一方、その表現構造・課題間の共有・因果的利用にはBaseモデルとの差が見られた」と修正します。ただし、QwenのValenceではデコード可能性の低下が観察されており、すべてのモデルで情報が同程度に保持されているとは主張しません。

### W2. データセットとタスクの限定について

ご指摘に同意します。本研究はEmoBankとAIPsy-Affectの2データセット、数値評定課題、4モデル系列の1–1.5Bパラメータモデルに限定されています。

したがって、異なる感情状況、自然対話、他のタスク形式、より大規模なモデルへの一般化は確認できていません。

改訂版では、この制約を限界の節で明確にし、未完了のスケール拡張解析を実証的な結果として扱わないようにします。

### W3. Base–Instruct比較の動機と結果について

動機の説明が不足していたことを認めます。

出発点となった観察は、一部のInstructモデルでSelf評定が完全な中立値(5,5,5)に集中することでした。EmoBankでは、Qwen Instructで41.4%、OLMo Instructで76.9%でした。一方、Baseモデルでは約0–1.5%であり、Llama InstructとGemma Instructでは0%でした。この現象はInstructモデル全般に共通するものではありません。

この出力上の変化だけでは、感情関連情報が失われたのか、情報は残っているものの、その表現・読み出し・利用方法が変わったのかを区別できません。

そこで、Erasure、Uniform Relocation、Reader–Self Separation、Recoverable Bottleneckという仮説を設定し、内部表現と因果介入によって検証しました。

結果として、単純なErasureは全体として支持されませんでしたが、QwenのValenceではデコード可能性の低下が見られました。一様な深層移動、Reader–Self共有の一様な低下、Base表現の移植による回復も支持されませんでした。一方、Valenceの課題依存成分については、因果プロファイルの変化が観察されました（q=0.044）。

したがって、現在の結果は2つのメカニズムの違いを完全に特徴づけるものではありません。むしろ、post-trainingによる変化を単純な情報消失や一様な再配置として説明できないことを示しています。

改訂版では、「出発点となった観察 → 競合する説明 → 4つの仮説と判定基準 → Reader–Selfの共有機構という中心課題との関係」の順に動機を再構成します。

### Q1. 本研究の新規性について

本研究の新規性は、同じ刺激に対して、人間読者の感情の予測とモデル自身についての感情評定を、指示の視点だけを変えた独立の課題として引き出し、その関係を行動・内部表現・因果介入の3つのレベルで比較した点にあります。

また、BaseとInstructの比較を通じて、post-trainingに伴うこの関係の変化を、プロンプト形式の差を抑えた条件で検討しています。

既存研究では、感情関連の内部表現と自己参照的な出力の関係が検討されていますが、本研究は他者の感情予測との対応、およびタスク間の因果的交換可能性を直接の検証対象としています。

ただし、追加解析から、主要な肯定的結果である行動結合には課題非特異的な変動が大きく含まれることが分かりました。したがって、本研究の貢献は、両課題が同一の感情メカニズムを共有すると示したことではありません。

むしろ、**行動上の共変動、感情情報のデコード可能性、因果的な利用可能性は異なる証拠であり、相互に同一視できないことを統制された比較によって示した点**にあります。

改訂版では、関連研究との違いと、この限定された貢献をIntroductionおよびRelated Workで明確にします。

### Q2. Self-Reportという用語とロールプレイとの違いについて

擬人化につながる表現へのご懸念に同意します。本研究のSelf-Reportは主観的経験の存在を意味せず、モデルに対して自己参照的な感情評定を求める操作的な課題を指しています。

Reader、Self、Writerの各課題では、同一の刺激と回答形式を使用し、指示文の視点のみを変更しています。Self条件では、ペルソナやロールプレイを明示的には指示せず、モデル自身について直接評定を求めています。

しかし、Self条件も指示文によって特定の視点を与えるという意味では条件付けされた予測であり、通常の予測やロールプレイから本質的に区別できるとは主張できません。今回検証したのは、指示された視点の違いによって、出力と内部処理がどこまで共有されるかという問題です。

改訂版では「Self-Report」を、必要に応じて「self-referential affect rating（自己参照的感情評定）」という、出力形式を明確に表す用語に置き換えます。また、各実験における指示文の実際の違いを明示します。

ロールプレイを指示する独立した対照条件は実施していないため、その違いを実験的に検証したとは主張しません。

## 3. Reviewer Vt8rへの回答

# Reviewer Vt8rへの回答

丁寧な査読と重要なご指摘に感謝いたします。特に、スコアリングが介入効果の推定に与える影響、陰性結果の代替説明、陽性対照の欠如、H1の再現判定基準について再検討しました。以下、追加解析と改訂方針を示します。

### W1. スコアリングによる効果の縮小と固定閾値について

ご指摘は数学的に正しいものです。

各モデル・候補空間内では全候補のトークン長が等しく、平均対数尤度のsoftmaxは系列対数尤度の総和に温度 (T=m) を適用する操作と等価です。候補長 (m) はモデル系列と候補空間によって10、12、15、17となるため、モデル系列間で実効温度が異なるという問題もあります。

Qwen Baseの729候補空間では、平均対数尤度による分布の平均エントロピーは6.590 natであり、一様分布の6.592 natに極めて近い値でした。したがって、元のスコアリングは候補分布を大きく平坦化します。

追加の感度分析では、Qwen BaseのReader–Self変化量相関は主解析のValence/Arousal 0.809/0.866から、系列対数尤度の総和による採点で0.880/0.911、最頻値による採点で0.441/0.442となりました。相関の符号と95%信頼区間が0を含まない点は維持されましたが、効果量は採点方式に依存しました。

また、Writerの変化量を統制した偏相関は大きく低下し、課題特異的な感情処理の共有を示すことはできません。

介入効果についても、絶対値のみで解釈することは適切ではありません。V1の介入効果は、自然なClinical–Neutral変化量に対する比の中央値で0.039–0.328でした。一方、V3 GateのSufficiencyの点推定は自然変位の1.8%（Valence）と0.2%（Arousal）でした。ただし、V1は729候補空間、V3は81候補空間を用いているため、絶対値を直接比較することはできません。

さらに、V3のSufficiency閾値0.1は、対象モデルの自然変位0.072（Valence）、0.085（Arousal）より大きく、適切に較正されていませんでした。

この問題を検討するため、元のスコアリングのまま96種類の閾値設定を評価したところ、GOとなる条件はありませんでした。また、Qwen2.5-1.5B-Instructについて12種類の代替スコア方式を用いてGateを再評価しましたが、すべてValence・ArousalともにNO_GOでした。

ただし、代替スコア解析では介入方向を元のスコアから推定したものに固定しており、スコアごとに方向を再推定した場合は未検証です。また、いずれも事後的な感度分析であり、主解析の確認的結果を置き換えるものではありません。

改訂版では、スコアリングの平坦化、実効温度、自然変位との比較、閾値感度とスコア感度の違いを明確に記載します。GateのNO_GOは指定した測定と介入条件での判定として維持しますが、一般的な因果制御の不可能性を意味するものとは解釈しません。

### W2. 陰性結果の代替説明とteacher forcingについて

ご指摘に同意します。介入の失敗は、まずその介入法と測定系の限界を示すものであり、共有メカニズムの不存在を直接証明するものではありません。

E4では、Clinical–Neutral差分を注入するため、タスク間の平均オフセットは構成上相殺されます。Reader由来の注入ベクトルとSelf自身の差分のcosine similarityは、対応刺激では0.571–0.957、ランダム刺激では0.069–0.143でした。

一方、分布外介入の可能性は残ります。Mahalanobis距離を用いた簡易診断では、実在するSelf状態の95パーセンタイルを超える割合が、Qwen Baseで34%、Gemma Instructで67%でした。ランダム対照では69–92%とさらに高く、対照条件間で分布外への逸脱の程度が異なるという限界もあります。なお、この診断は共分散の縮小推定に依存します。

さらに重要なのは、同一タスク内のSelf→Self陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。この結果から、E4の測定系には当該介入位置で因果転移を十分に検出する感度がなかった可能性があります。

したがって、「完全共有と完全独立の中間的なメカニズムを支持する」という解釈は撤回します。現時点で示せるのは、試験した介入条件で単純な共有モデルの予測が支持されなかったことまでです。

また、V2の整列結果だけから「線形座標の不一致では説明できない」とした記述も撤回します。

Teacher forcingについても、本研究の生成段階解析は固定された中立JSON系列上で行われています。Valenceのpre_Vまでは全候補で接頭辞が共通ですが、Arousalと後続の生成段階は先行トークンに依存します。

改訂版では、この結果を特定の回答形式と生成位置に条件付けた探索的知見として位置づけ、自然対話での選択的な因果制御を実証したとは主張しません。

### Q1. 代替スコアで主要な結論は維持されるか

現時点で、結論全体がすべてのスコア方式で維持されるとは主張できません。

行動結合については、8モデル中4モデルで代替スコアによる再解析を実施しました。系列対数尤度の総和による採点でも、Valence/Arousal/Dominanceの各軸で正のReader–Self変化量相関が確認されました。

ただし、Writer統制後の偏相関は0.09–0.47に縮小し、信頼区間が0を含む条件もありました。また、最頻値は離散的で情報量が少なく、一部の条件では相関を算出できませんでした。

Qwen Baseでは、元のスコアと最頻値で相関係数の大きさが大きく異なりました。したがって、採点方式に対する効果量の不変性は示されていません。

V3 Gateについては、Qwen2.5-1.5B-Instructで評価した12種類の代替スコアすべてでNO_GOでした。ただし、方向ベクトルは元のスコアで推定したものに固定しています。

自然な刺激変化に対する相対的な効果については、V1で0.039–0.328、V3 GateのSufficiencyで1.8%（Valence）および0.2%（Arousal）でした。これらは元のスコアによる結果であり、代替スコアにおける相対的な介入効果は未検証です。

また、自由生成による測定、残り4モデルでの正式なスコア比較、代替スコアに基づく方向ベクトルの再推定も完了していません。

改訂版では、検証済みの結果と未検証の範囲を区別し、主解析の絶対閾値による判定を残したうえで、事後的な感度分析を追加します。

### Q2. 陽性対照とGateの推定値・信頼区間について

ご指摘のとおり、投稿版のAppendix Qには必要な定量結果が欠落していました。改訂版では、すべての推定値、95%信頼区間、閾値、判定結果を復元します。

Qwen2.5-1.5B-Instruct、L14、prompt_end、テスト刺激58件の結果は以下のとおりです。

| 指標            | Valence（95% CI）               | Arousal（95% CI）              |
| ------------- | ----------------------------- | ---------------------------- |
| Sufficiency γ | 0.00129 [0.00043, 0.00212]    | 0.00017 [−0.00005, 0.00039]  |
| Specificity S | −0.00147 [−0.00248, −0.00044] | −0.00011 [−0.00042, 0.00022] |
| Endogenous AR | −0.0075 [−0.0366, 0.0216]     | 0.0082 [0.0013, 0.0162]      |
| Topic TVD     | 0.0036 [0.0031, 0.0043]       | 0.0039 [0.0033, 0.0045]      |

事前に指定した判定基準は、Sufficiencyの95% CI下限が0.1超、Specificityが0.05超、Endogenous ARが0.05超、Topic TVDの95% CI上限が0.15未満です。

この基準では、Valence・ArousalともにNO_GOでした。特にSpecificityの信頼区間下限は両軸とも負であり、閾値を0に下げても判定は変わりません。

一方、投稿版には測定感度を確認するための十分な陽性対照が含まれていませんでした。Clinical活性の完全な置換や、より強い介入による較正は未実施です。

したがって、現時点のNO_GOは、指定した部位・介入法・採点方法で基準を満たさなかったことを意味します。測定系がすべての有効な因果介入を検出できることを保証するものではありません。

改訂版ではAppendix Qを復元するとともに、この制約を明示します。

### Q3. 整列やオフセット補正によって因果転移は改善するか

現時点では、整列やオフセット補正によって因果転移が改善することは実証できていません。

E4は差分ベクトルの注入であるため、タスク間の平均オフセットは相殺されます。また、既存の表現から計算したProcrustes整列後のベクトル方向は、整列前と大きく異なるものではありませんでした。

ただし、これらは整列後の因果転移そのものを検証した結果ではありません。

ご提案のように、Discoveryデータで整列を学習し、オフセット補正を含む絶対状態の置換を行い、同一タスク内の置換を陽性対照として評価する実験は未実施です。

そのため、現時点では、座標系の不一致が因果転移の失敗にどの程度寄与したかは結論できません。改訂版では、直接転移の失敗から強い機構的結論を導かないように修正します。

### Q4. H1の再現判定における符号について

重要な不整合をご指摘いただき、ありがとうございます。

実際の解析では、因果ピーク深さとデコードピーク深さの差を (\Delta=d_C^*-d_D^*) と定義し、Qwenで観察された方向に合わせた符号 (s) を掛けた (s\Delta) について、95%信頼区間の下限が0を超えることを判定基準としていました。

ValenceではpeakとCOMの両方で (s=-1)、Arousalではpeakで (s=-1)、COMで (s=+1) でした。

一方、Appendix P.49には、符号を揃える前の判定基準が残っていました。これは記述上の不整合です。

さらに重要な点として、符号を揃えた判定基準は、他のモデル系列の再現結果を算出した後に導入したものであり、事前に固定された基準ではありませんでした。

実際の結果は以下のとおりです。

- 符号を揃えた基準では、ValenceでLlamaとOLMoが合格し、Gemmaは不合格でした。Arousalでは3系列とも不合格でした。
- Appendix P.49に記載された基準をそのまま適用した場合、3系列とも不合格でした。
- LlamaとOLMoのValenceでの合格は、因果ピークが第0層に位置することによるものであり、Qwenで観察された相対深さ約0.74–0.78のピークとは質的に異なります。

したがって、Qwenで観察された深さの解離が他のモデル系列で再現されたとは主張しません。

改訂版では、判定統計量と符号の扱いを実装に合わせて訂正し、両方の基準による結果を報告します。また、基準の導入時期を明記し、再現に関する記述を部分的・探索的な知見へと修正します。

