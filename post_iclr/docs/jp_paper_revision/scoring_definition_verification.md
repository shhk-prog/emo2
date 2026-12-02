# 採点定義の検証（2026-11-15）

Written for: 論文の著者（採点の定義の記述を、実装・査読回答と合わせるかを決める人）。

**結論**: 実行時の実装は、全 Stage で『**候補トークンの対数確率の合計を候補トークン数で割った平均（token-mean）に、温度 1.0 の softmax をかける**』方式で、付録 C.8 の数式と一致する。**本文 209 行の『条件付き系列対数尤度（conditional sequence log-likelihood）』は、長さ正規化に触れておらず、付録・実装・査読回答と食い違う**（誤りではないが、合計と読める記述）。修正案 S1〜S6 のうち、S1・S2（文）・S4・S5・S6 を 2026-11-15 に適用し、S2 の見出しと S3 は適用しなかった（個別の判断と理由は §7）。

## 1. 実験実行時の commit の特定

各 run の `manifest.json` に記録された `git_commit` と `sequence_likelihood_normalization` を集計した（`behavioral/results/raw/**`、`v1/results/derived/**`、`v2/results/**`、`v3/results/raw/`。計 99 件）。

| Stage | 記録された commit（件数） | `sequence_likelihood_normalization` |
|---|---|---|
| Behavioral | `8326758`（32） | `token_mean`（全件） |
| V1 | `cc8e76b`（20）、`36521b3`（9）、`6ce8318`（9）、`8326758`（2） | `token_mean`（全件） |
| V2 | `8326758`（13）、`6ce8318`（4）、`9b9ec2b`（2）、`36521b3`（1）、`f9b5139`（1） | `token_mean`（全件） |
| V3（Gate・マップ・RQ3・確認的再現） | `6ce8318`（6） | `token_mean`（全件） |

全 commit が現在の履歴に存在する（`git cat-file -t` で確認。`6ce8318` は 2026-09-21 11:33、`8326758` は 09-23、`bb1560c`（HEAD）は 10-21）。`template_mode` は全件 `system_user`。

## 2. 当時の `likelihood.py` と現行コードの比較

`compute_sequence_likelihoods_for_candidates` の本文の SHA を比べた。

| コード | 関数の同一性 |
|---|---|
| `8326758`・`cc8e76b`・`36521b3`・`9b9ec2b`・`f9b5139`・HEAD `bb1560c` | **完全に同一**（Behavioral・V1・V2 の大部分に対応） |
| `6ce8318`（V3 の全 run、V1・V2 の一部） | 呼び出し側の 4 行だけ異なる。`canonicalize_prompt_candidate_boundary`（プロンプト末尾の空白を候補の先頭へ移す）が無く、`prompt`・`candidate` をそのまま渡す |
| 作業ツリー（未コミット、+30 行） | 任意の `raw_recorder`（G1 の再採点用の記録）を追加。**戻り値・測定プロトコルは変えない** |

`6ce8318` の V3 で、この差が数値に影響しないことの確認:
- V3 のプロンプトは `format_type="chat"`（`run_rq1_state_induction.py` L361・L384・L449・L501 ほか）。chat テンプレートの末尾は `assistant\n` などの**改行**で、末尾に ASCII 空白がない。
- 4 つの Instruct モデルのトークナイザ（ローカルのキャッシュ）で、`build_prompt` の出力の末尾の空白数が **0** であることを確認した（Qwen2.5-1.5B-Instruct、Llama-3.2-1B-Instruct、gemma-3-1b-it、OLMo-2-0425-1B-Instruct）。
- 末尾の空白が 0 のとき `canonicalize_prompt_candidate_boundary` は恒等変換（`likelihood.py` L302–331: `n == 0` なら `prompt, candidate` を返す）。したがって `6ce8318` と現行の採点は、V3 では同一の入力を作る。
- 平文（`Response: ` で終わる）のプロンプトを使う Behavioral は、すべて `8326758` 以降の run（境界の正規化あり）。
- 限界: これは差が無いことの推論とキャッシュでのテンプレート確認であり、V3 を実行時の版で再計算したものではない（水準 D）。V1・V2 のうち `6ce8318` の run（Base モデル）が平文プロンプトで採点していたかは未確認（V1 E1・E2 は隠れ状態の解析で、尤度の採点を使わない）。

## 3. 実装が計算していること（`likelihood.py`、`8326758` の行番号。HEAD でも同じ）

`compute_sequence_likelihoods_for_candidates`（L441）:

| 項目 | 実装 | 行 |
|---|---|---|
| 対数尤度の定義 | 候補トークンごとの `log P(token_t | prompt + cand_{<t})` の**合計**（teacher forcing）。プロンプト部分は加算しない | L584–593（`cand_tokens = full_ids[c_start:]`、`seq_ll = sum(eval_log_probs)`） |
| 長さ正規化 | `normalize_length` が真なら `seq_ll /= c_len`（**候補トークン数で割る＝token mean**）。`c_len` は、境界の正規化で候補側へ移った先頭の空白トークンを含む | L594–595 |
| 正規化は固定 | `validate_sequence_likelihood_protocol`（L416–438）が、`normalize_length is not True` または `temperature != 1.0` なら例外を投げる。設定 `configs/v3_experiments.yaml` L101–102 も `normalize_length: true`、`temperature: 1.0` | L416–438 |
| softmax | `exp((ll − max)/temperature)` を候補空間全体で正規化（T=1.0） | L605–606 |
| EOS | **付与しない**。`prompt + candidate` の文字列をそのまま符号化し、候補は JSON 文字列（閉じ括弧まで）。EOS トークンは候補に含まれない | L352–353（`encode(..., add_special_tokens=False)`） |
| 特殊トークン | `add_special_tokens=False`。chat テンプレートが入れた特殊トークンを二重に付けない。BOS の有無はテンプレート（プロンプト文字列）に依存 | L352–353、L369 |
| マスク・パディング | バッチ内を右パディング（`pad_token_id`、無ければ EOS の ID）、`attention_mask` を渡す。log-softmax は候補トークンの位置だけを切り出す（`logits[:, min_step:-1]`）。パディング位置は集計に入らない | L497、L520・L572、L575–581 |
| 採点トークンが無い場合 | `seq_ll = -100.0`（正規化の前）。通常は起きない | L593 |

## 4. 原稿の記述・数式・査読回答との対照

| 記述 | 場所 | 実装との一致 |
|---|---|---|
| 『各候補の条件付き系列対数尤度（conditional sequence log-likelihood）を計算した上で、候補空間全体で Softmax 正規化を行う』 | 本文 `iclr2027_conference_JP.tex` 209 行 | **長さ正規化に触れていない。合計と読める**（実装は token-mean）。付録 C.8 の『log likelihood sum ではなく、token-mean』と食い違う |
| 『事前に定義したすべての数値候補について conditional sequence likelihood を計算する』、節見出し『Sequence-Likelihood による出力測定』 | 2182・2185 行 | 同上（『sequence likelihood』が合計と読める） |
| `ℓ(c|p) = (1/m) Σ_{t=1}^{m} log P(c_t | p, c_{<t})`、『log likelihood sum ではなく token-mean』『length normalization は全 Primary experiments で有効、温度 T=1.0 に固定』 | 付録 C.8（2200–2218 行付近） | **一致** |
| 『平均対数尤度に単位温度の softmax を適用することは、総和に温度 T=m の softmax を適用することと等価。候補長 m は 10・12・15・17』（赤字） | 本文 215 行、付録 2226 行 | **一致**（数学的に等価。`r3_mode_flatness/…/summary.json` の `token_length` で、8 モデル×3 課題×2 空間の全候補の長さが等しく、729 空間で 15/17、81 空間で 10/12 を確認。**代表刺激 1 件（B-rage-d1-v1）での確認で、現行のトークナイザ・境界の正規化を使用**） |
| 『leading space を candidate 側へ移し、length normalization にも含める。`add_special_tokens=False` に統一』 | 付録 2429–2433 行 | **一致**（L302–331、L352–353）。ただし、V3（`6ce8318`）では空白が無く恒等（§2） |
| 『長さ正規化は、JSON candidate が tokenizer によって異なる token 数へ分割される場合に、長い candidate が単純に不利になることを軽減するため』 | 付録 2216 行 | **実装の動機の説明としては成り立たない**。同じ候補空間内の全候補の長さが等しい（上の行）ので、正規化は候補の順位を変えず、実効温度 T=m として分布を平坦化するだけ（2226 行の赤字の記述と矛盾） |
| EOS を付与しない | 原稿に記載なし | 実装は付与しない。原稿に明記がない |
| 査読回答（`review.md` 135–137 行 56jh W2、202–204 行 Vt8r W1） | 回答部 | **一致**（『各モデル・候補空間内で全候補の長さが等しく、平均対数尤度の softmax は系列対数尤度の総和に温度 T=m の softmax を適用する操作と等価』『候補長は 10・12・15・17』『平均エントロピー 6.590 nat、一様 6.592 nat』）。査読者 56jh W2 の理解（『mean token log-likelihood に softmax』）は実装と一致 |

## 5. 食い違いと修正案（**未適用**）

根拠コード: `likelihood.py` L584–595（合計→`c_len` で割る）、L416–438（固定）、L605–606（softmax）、`configs/v3_experiments.yaml` L101–102。

| ID | 場所 | 現在の文 | 修正案 | 関連する査読 |
|---|---|---|---|---|
| S1 | 本文 209 行 | 『…各候補の条件付き系列対数尤度（conditional sequence log-likelihood）を計算した上で、候補空間全体でSoftmax正規化を行う。』 | 『…各候補について、候補トークン数で平均した条件付き対数尤度（token-mean conditional log-likelihood）を計算し、候補空間全体で単位温度の Softmax 正規化を行う。』 | 56jh W2、Vt8r W1 |
| S2 | 付録 2185 行・見出し 2182 行 | 『…conditional sequence likelihoodを計算する。』／『Sequence-Likelihoodによる出力測定』 | 『…token 数で平均した条件付き対数尤度を計算する。』／『（長さ正規化した）Sequence-Likelihoodによる出力測定』 | 同上 |
| S3 | 付録 2216 行 | 『これはJSON candidateがtokenizerによって異なるtoken数へ分割される場合に、長いcandidateが単純に不利になることを軽減するためである。』 | 『長さ正規化は、候補のトークン数の差（モデル系列・候補空間による m の違い）が score の尺度に与える影響を揃える操作である。同一の候補空間内では全候補の m が等しいので、候補の順位は変わらず、分布の鋭さ（実効温度 T=m）だけが変わる。』 | 56jh W2、Vt8r W1 |
| S4 | 付録 C.8（2429 行付近） | EOS の記述なし | 『EOS トークンは付与せず、JSON 候補の文字列に対応するトークンだけを採点する。』を追記 | 56jh W2 |
| S5 | 付録 4195 行（E4・Phase C） | 『729-state VAD Sequence-Likelihood Protocol により…』 | 『（候補トークン数で正規化した平均対数尤度の softmax、温度 1.0 の）729-state VAD Sequence-Likelihood Protocol により…』 | 同上 |
| S6 | 付録 6833 行付近（V2 の 81 状態分布）、9832 行付近 | 81 状態分布の定義への参照がない | 『81 候補の VA 分布（候補ごとのトークン平均対数尤度を温度 1.0 で softmax したもの）』と明記 | 同上 |

**科学的意味への影響**: S1〜S6 は、実装・付録の定義と一致させる記述の修正であり、数値・結論・判定は変わらない。S3 は動機の説明の訂正で、『平坦化の影響を受ける』という既存の開示（215 行）と整合する。新しい研究上の解釈は含まないが、採点定義は査読の核心（56jh W2・Vt8r W1）なので、著者の確認後に、赤字・修正前コメント・日時・Reviewer ID をつけて適用する。

## 6. 確認できていないこと

- V3 を実行時の版（`6ce8318`）で再計算した確認（水準 D）。再計算には GPU が必要で、実行していない。
- 『全候補の長さが等しい』ことは、2026-11-15 に、実際のプロンプト構成関数と全刺激で確認した（§7.2）。ただし V1 の個別スクリプトのプロンプトは対象外で、トークナイザはローカルのキャッシュ（pinned revision との一致は未確認）。
- 作業ツリーの `raw_recorder`（G1 の再採点用）が追加された版は、G1 の再分析（`results/rebuttal/g1_*`）で使われた可能性がある。戻り値は変わらないため、本番の run（上表の commit）の数値には影響しない。G1 の各 run が使った版の確認は、各 `manifest.json` の `git_sha` と `git_dirty_paths` を参照（今回は未確認）。

## 7. S1〜S6 の個別精査と適用結果（2026-11-15）

**適用の条件**: ①実行時の commit で確認した『トークン平均対数尤度 → 温度 1.0 の softmax』と一致する、②EOS を追加しない（記述でも追加しない）、③長さ正規化の分母（採点対象の候補トークン数）を明記する、④『全候補の長さが等しい』を一般化しない、⑤数値・解釈の変更を伴う案、根拠が不足する案は適用しない。

### 7.1 個別の判断

| ID | 判断 | 適用先（現在の行。赤字ブロックの ID） | 理由・条件の確認 |
|---|---|---|---|
| S1 | **適用** | 本文 3.4（214 行、R094） | 『候補トークン数で平均した条件付き対数尤度（token-mean。合計を採点対象の候補トークン数で割った値）』『温度 1.0 の Softmax』。実装（`likelihood.py` L584–595、L605–606）、付録 C.8、全 manifest の `token_mean` と一致。分母を明記。EOS・等長性には触れない。数値・解釈は不変 |
| S2 | **一部適用** | 付録 C.8 の導入（2195 行、R095）。見出し（2182 行）は**変更しない** | 文は S1 と同じ内容で適用。見出し『Sequence-Likelihood による出力測定』は、プロトコルの名称（4216 行ほか『729-state VAD Sequence-Likelihood Protocol』）として使われ、文の訂正で曖昧さは解消するため、名称は変えない |
| S3 | **適用しない** | （2227 行の動機の説明） | ①『長い候補が不利になる』の置き換え案は『同一空間内で順位は変わらず実効温度 T=m だけが変わる』という解釈を新たに述べるもので、**解釈の変更を伴う**。②その根拠は『全候補の長さが等しい』ことで、全データで確認した範囲（§7.2）は V1 の個別スクリプトのプロンプトを含まない。著者の判断を待つ。なお、既存の記述（221・2237 行『全候補の長さが等しい』）は変更していない |
| S4 | **適用** | 付録（2450 行、R096） | 『EOS トークンは付与せず、候補の JSON 文字列に対応するトークンだけを採点する』。`encode(..., add_special_tokens=False)`（L352–353）と、候補が JSON 文字列のみ（EOS を加える処理なし）であることの記述。EOS を追加する記述ではない。BOS の有無はテンプレート依存なので言及しない |
| S5 | **適用** | 付録 E4（4216 行、R097） | 『（候補トークン数で平均した条件付き対数尤度に温度 1.0 の Softmax を適用）』。V1 の manifest（`cc8e76b`・`36521b3`・`6ce8318`・`8326758`）は全件 `token_mean` |
| S6 | **適用（2 か所）** | V2（6859 行、R098）、V3（9864 行、R099） | 『候補ごとのトークン平均対数尤度に温度 1.0 の Softmax を適用』。V2（`8326758` ほか）・V3（`6ce8318`）の manifest は全件 `token_mean`。数値は不変 |

適用した 6 件は、すべて赤字ブロックで、`% 修正前:`・修正日時・Reviewer（56jh W2、Vt8r W1。review.md 修正06）・実行時 commit の根拠を、コメントに記録した。静的検証 T1〜T10 は合格。

### 7.2 『全候補のトークン長が等しい』の全データでの確認（トークナイザのみ、GPU なし）

`numeric_verification/verify_candidate_lengths.py`（結果: `verify_candidate_lengths_output.txt`、`verify_candidate_lengths_result.json`）。

- 対象: 8 モデルのローカルのトークナイザ。プロンプト族 = 行動 EmoBank（`format_3way_prompt`、1000 刺激×Writer/Reader/Self、VAD729）、行動 AIPsy（`construct_prompt`、480 刺激×3 課題、VAD729）、`build_prompt` の VA81（plain・chat、Reader/Self、EmoBank 1000 と AIPsy 480）、`build_*_prompt_vad` の VAD729（plain・chat、AIPsy 480 と EmoBank 1000）。
- 結果: **確認したプロンプト 106,560 件（各プロンプトで候補 81 または 729 の全件）**で、strict prefix の違反 **0**、候補長が一様でないプロンプト **0**。長さは、VAD729 が Qwen・Llama・OLMo で 17、Gemma で 15、VA81 が 12 と 10（Gemma）。原稿の『10・12・15・17』と一致。
- 限界: V1 の個別スクリプトのプロンプトは対象外。トークナイザはローカルのキャッシュ（models.yaml の pinned revision と一致するかは未確認）。この確認は、トークナイザの性質の確認であり、採点（モデルの推論）の再計算ではない。
- この確認の位置づけ: 原稿の既存の記述（『全候補のトークン長は等しい』）が、確認した範囲で成り立つことの裏づけ。**S3 の適用や、『等しい』を他の範囲へ一般化することの根拠にはしない**。
