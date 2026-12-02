# Functional Design 質問: U4 G5 E4 再設計（u4-g5-e4-redesign）

U4 は**仕様のみ**のUnit です（実装、GPU 実行は後続の個別承認）。数値と手順は、既存の結果とコードに根拠があるものだけを採用し、根拠が足りない点は質問または未決として扱います。まず、読み取り調査で分かった事実を示します。

## 読み取り調査で確認した事実（CPU の読み取りのみ。GPU 実行なし）

**1. 既存 E4 の設計**（`v1/primary/run_phase_c.py`、R4 の保存結果 `e4_primary_relative_to_natural.csv`）
- 操作: **ペア内の差分**（Reader の Clinical − Neutral）を、Self の実行に重み α（0、0.5、1、2）で**注入**する（`patch_weight = α`）。タスクの平均オフセットは構成上相殺される。絶対状態の置換ではない。
- 対照: 別ペアの donor（random donor）、同じタスク内（Self → Self）、Reader → Reader。
- 測定空間: V1 の VAD-729（`candidate_schema: vad_triplets_729`）、介入位置 `prompt_end`。評価は V1 の Confirmation 96 ペア。
- 層: V1 の E3 の Discovery の結果から、Reader のピーク層、Self のピーク層、その近傍、相対深度 0.85 を候補にし、Primary 層を選ぶ（V1 の discovery 96 ペアによる選択）。

**2. 既存 E4 の結果の読み方**（R4 の再集計）
- Qwen Base の V（層 12、α = 1、matched Reader → Self、Confirmation 96 ペア）: 期待方向を揃えた効果 0.00087、Self の自然な差 0.0068、比 **12.6%**（これが引用されてきた値）。random donor は 1.4%。
- **Qwen2.5-1.5B-Instruct の Primary 層は層 1** で、matched Reader → Self の比は V 1.0%、A −1.0%。同じタスク内の陽性対照 Self → Self も V 4.0%、A −1.7%で、**matched より大きいか同程度**。つまり、**同じタスク内の置換でも効果が検出できず、既存 E4 は感度不足で判定不能**（`rebuttal_draft.md` W4 の「10⁻³ 程度で、感度がない」と一致）。
- 注入ベクトルの診断（R5）: Reader と Self の差分ベクトルの cos は matched で 0.571〜0.957、random donor で 0.069〜0.143（8 モデル）。差分注入ではオフセット補正は原理的に効かず、Procrustes による注入ベクトルの変化も小さい。

**3. G5 の定義**（`rebuttal_draft.md` §4.2、要件 FR4.1〜FR4.3）
- 絶対状態の置換（raw、オフセット補正、Procrustes）と、陽性対照（`h_S,clin` への置換）で再設計する。整列・補正は Discovery で学習し、Confirmation で評価する。整列・補正の有無は別の条件として区別する。可能なら刺激スパン全体も（Could）。

**4. 使える資産**: V1 の保存キャッシュ `v1/results/cache/<モデル>/hidden_states_n192.npz`（8 モデル、192 ペアの隠れ状態、VAD-729 の設定）。**オフセットや Procrustes の学習は、このキャッシュを使って CPU で行える可能性がある**（要確認）。置換の評価（モデルの実行）は GPU。

**5. 不整列パッチングの交絡**: Reader 課題と Self 課題は、指示文が違うためプロンプトが違い、`prompt_end` のトークン位置と、その位置の隠れ状態の意味・スケールが異なる。donor の絶対状態を recipient にそのまま置換すると、(i) タスクの平均オフセット、(ii) スケール、(iii) 座標系（回転）の不一致が、感情の内容の転移と交絡する。raw の置換で効果がないのは、「感情の表現が転移しない」からではなく、「不整列で、置換した状態が recipient にとって分布外」だからかもしれない。オフセット補正と Procrustes は、この交絡を分けるための条件である。

**6. 他との関係**: G2（U1）は、Qwen Instruct の層 14・`prompt_end` での、Clinical → Neutral の**同じタスク内の置換**（P1）の検出感度を較正する。G5 の陽性対照（`h_S,clin` → `h_S,neu`）は、その別の層・別の測定空間での版にあたる。G2 の結果は、G5 の解釈の前提になる。

## Q1. [研究設計] モデル、層、位置の範囲

事実 2 のとおり、既存 E4 の Qwen Instruct の Primary 層は層 1 で、Qwen Base（層 12）の 12.6% と状況が違います。

- A. Qwen2.5-1.5B-Instruct のみ。層は、**既存 E4 の Primary 層（層 1）に固定**し、Discovery での再選択はしない。位置は `prompt_end` のみ。刺激スパン全体の置換は今回の仕様に含めない（Could として未実施と記録）
- B. A に加えて、Discovery（新しい分割）で、置換の効果を見ない指標（例: Reader と Self の隠れ状態の整列の度合い）で層を選ぶ候補を追加する
- C. Qwen2.5-1.5B の Base も対象にする（12.6% の元のモデルとの比較可能性のため）
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
Qwen2.5-1.5B-Instructのみを対象とする。
既存E4のPrimary層である層1、位置prompt_endに固定する。
Discoveryでの層の再選択は行わない。
層1は既存E4で陽性対照の感度不足が疑われているため、今回の結果は層1での検証に限定して解釈する。
刺激スパン全体の置換はCouldとして未実施にする。

## Q2. [研究設計] 置換の条件（絶対状態の置換と整列の有無）

donor は、同じペアの **Reader の Clinical の隠れ状態**（`h_R,clin`）、recipient は **Self の Neutral の実行**（`h_S,neu` の位置）とする、という定義を前提にします。FR4.3 のとおり、整列・補正の有無は別の条件として区別します。

- A. 4 条件: (R) raw の絶対状態の置換、(O) オフセット補正（タスクの平均の差を引いた置換: `h_R,clin − μ_R + μ_S`）、(P) Procrustes（Discovery で学習した回転・スケールによる整列の後に置換）、(OP) オフセット補正 + Procrustes。各条件は別に報告し、効果を混同しない
- B. 3 条件: (R)、(O)、(P) のみ（OP は含めない）
- C. Not yet defined
- X. Other (please specify)

[Answer]: A
次の4条件を採用する。
R：raw絶対状態置換
O：タスク平均オフセット補正
P：Procrustesによる整列
OP：オフセット補正とProcrustesの併用
すべての条件を個別に報告する。
PとOPの処理が重複しないよう、中心化、回転、スケール、平均の復元方法を数式で事前定義する。
変換はDiscoveryのみで学習し、Confirmationでは固定する。

## Q3. [研究設計] 陽性対照と sham

FR4.1 は、陽性対照（`h_S,clin` への置換）を必須としています。事実 2 のとおり、既存 E4 の同じタスク内の対照は、効果が検出できませんでした。

- A. 陽性対照は、Self の Neutral の実行の同じ位置を、同じペアの **Self の Clinical の隠れ状態**（`h_S,clin`）で置換する（同じタスク内の絶対状態の置換。G2 の P1 と同じ操作を、G5 の層・測定空間で行う）。sham は、別ペアの donor（Reader → Self、Self → Self とも）と、恒等置換（Self の Neutral 自身）。**陽性対照が検出できない場合は、整列の条件（R、O、P、OP）の結果を「判定不能」とし、効果の不存在としない**
- B. A に加えて、Reader → Reader の同じタスク内の置換も陽性対照に含める
- C. Not yet defined
- X. Other (please specify)

[Answer]:B
Self→SelfとReader→Readerの両方に、同じタスク内の絶対状態置換による陽性対照を設ける。
主たる陽性対照は、同じペアのSelf Clinical活性をSelf Neutralへ置換する操作とする。
Reader→Readerはdonor側の測定感度を確認する補助的陽性対照とする。
shamには別ペアdonorと恒等置換を含める。
Self→Selfの陽性対照が成立しない場合、Reader→Selfの結果を効果不存在の証拠として扱わない。
Reader→Readerだけが成立しても、Self recipient側の感度が保証されたとは解釈しない。



## Q4. [独立性] Discovery と Confirmation の分割

オフセットの平均 μ と Procrustes の変換は、Discovery だけで学習し、Confirmation で評価します（FR4.2）。既存 E4 は V1 の分割（discovery 96 / confirmation 96）を使い、層の選択もその discovery で行っています（事実 1）。

- A. **V1 の既存の分割**（discovery 96 / confirmation 96、既存 E4 と同じ）を使う。既存 E4 との比較可能性を優先する。V1 の discovery は、層の選択（E3、E1）に使われている点を、独立性の限界として明記する
- B. U2（G3）と同じ**新しい seed の分割**を使う。既存 E4 との直接の比較（同じ Confirmation 96 ペア）はできなくなる
- C. A を主にし、B を感度分析として併記する（計算は倍になる）
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
V1の既存Discovery 96ペア、Confirmation 96ペアを使用する。
既存E4との比較可能性を優先する。
整列・補正の学習はDiscoveryだけで行い、Confirmationでの再調整は禁止する。
ただし、既存E4で同じConfirmationを使用済みであるため、新しい独立データによる検証とは主張しない。
過去の層選択とデータ使用履歴を明記する。

## Q5. [研究設計] 測定空間

既存 E4 は VAD-729（V1）、G2・G3 は VA-81（V3）です。両空間の絶対値は比較しません。

- A. **VAD-729（V1 と同じ）**。既存 E4 との比較可能性を優先する。V3 の VA-81 の結果とは別の測定で、直接比較しない
- B. VA-81（V3 と同じ）。G2・G3 と同じ測定系で、G2 の結果を前提にしやすい。既存 E4 との直接の比較はできない
- C. 両方で測定する（計算は倍）
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
V1と同じVAD-729を採用する。
既存E4との比較可能性を優先する。
V3のVA-81とは別の測定空間であり、絶対値や回復率を直接比較しない。
G2の結果は介入感度の解釈上の参考とするが、G5の測定系の陽性対照を代替するものではない。

## Q6. [研究設計] 整列の学習データと不整列の交絡

事実 5 のとおり、整列の学習データに感情の内容が含まれると、「整列」が感情の方向そのものを学習してしまい、転移の効果の評価が楽観的になるおそれがあります（学習と評価の間の循環）。

- A. オフセット μ と Procrustes は、**Discovery の Neutral の入力だけ**（Reader 課題と Self 課題の、同じ Neutral 文の隠れ状態）から学習する。感情の方向を含まない座標系の整列にする。Clinical の隠れ状態は学習に使わない。次元は全次元か PCA の低次元かを、生成前に固定する（未決）
- B. Neutral と Clinical の両方（Discovery）から学習する（学習データが多いが、感情の内容が整列に入る）
- C. A を主とし、B を感度分析として併記する
- D. Not yet defined
- X. Other (please specify)

[Answer]:A
整列の学習にはDiscoveryのNeutral入力のみを使用する。
ReaderとSelfの対応するNeutral入力で学習する。
Clinical入力を整列の学習に使用しない。
Confirmationの情報を変換の学習や選択に使用しない。
PCAの有無、次元、中心化、スケール推定、正則化を実行前に固定する。
Neutralのみで学習してもタスク差や刺激内容による交絡が完全に除去されるわけではないため、限界を記録する。

## Q7. [統計・判定] 指標、閾値、比較の family

既存 E4 の「比」（効果 ÷ 自然な差の平均）は、事実 2 のとおり、自然な差が小さいと不安定です。U1 の H1 で、回復率は射影係数 β を主たる定義とし、θ = 0.10 は再承認を要する案です。

- A. 指標は U1 と同じ β（置換の効果 s_i と、Self 自身の Clinical − Neutral の自然な差 n_i の射影係数）を主とし、既存 E4 の「比」は記述的な副次（既存 E4 との比較用）として併記する。判定の規則（成立、不成立、判定不能）と閾値 θ は U1 の最終版（H1 の再承認の結果）に従い、**U1 の H1 が解決するまで G5 の数値の閾値は未決**とする。確認的な family は、整列の条件（R、O、P、OP）× {V, A} のうち、陽性対照が成立した条件だけに限る（片側 FWER 0.025、Holm、積集合の検定。U1 の H5 と同じ流儀）。陽性対照が不成立なら、確認的な判定はしない
- B. 既存 E4 の「比」を主とする
- C. Not yet defined
- X. Other (please specify)

[Answer]:X
Aの基本方針を採用するが、確認的familyの定義を修正する。
主指標は射影係数βとする。
既存E4の平均効果÷平均自然差は、比較用の記述的副次指標として併記する。
U1のH1が解決するまで、G5の数値成功閾値は未決とする。
また、VAD-729とVA-81では測定空間が異なるため、U1の閾値を無条件に流用しない。
確認的familyは、事前にR・O・P・OPの4条件×V・Aの2軸、計8比較として固定する。
片側FWER=0.025
Holm補正を適用
各条件の主要な比較対象は、対応するrandom donor対照とする。
具体的な検定統計量と帰無仮説は実装前に固定する。
陽性対照の結果を見てfamilyの比較件数を減らさない。
Self→Selfの陽性対照が不成立の場合、対応する軸のReader→Selfの結果は判定不能または探索的結果として報告し、効果不存在を主張しない。
閾値や検定方法の根拠が確定しない場合は、確認的な成立判定を行わず、記述的報告に限定する。



## Q8. [GPU 運用・範囲] 実行の構成と依存関係

G5 の実行は Could です（仕様の作成は Must）。

- A. U4 は今回、仕様の完成までとする。実装、dry-run、本番は、G2（U1）・G3（U2）の結果と残り時間を確認してから個別承認する（dry-run と本番は別の run_id）。Qwen2.5-1.5B-Instruct のみ。オフセットと Procrustes の学習は、V1 のキャッシュを使って CPU で行えるかを 3.5 の計画で確認する（既存のキャッシュを変更しない）。実行は本人が srun の中で行い、Claude Code は実行コマンドの提示のみ。他モデルへの拡張は、別承認
- B. 最初から複数モデル
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
U4は今回、仕様完成までとする。
G5の実装、GPU dry-run、本番実行はG2・G3の結果と残り時間を確認してから個別承認する。
初期対象はQwen2.5-1.5B-Instructのみ。
V1の既存キャッシュを変更せず、CPUで整列の学習が可能かを後続の実装計画で確認する。
GPU実行は本人がSLURMのsrun内で行い、Claude Codeはコマンド提示のみとする。

追加条件：
U1のH1〜H4、U2のO1〜O3、U3のU3-O1〜O3を継続管理する。
G5の統計的判定はU1のH1の解決後に再確認する。
U4のfunctional-spec.md、rules.md、entities.md、traceability.jsonを提示した時点で停止する。
実験コードの実装、GPU実行、Gitコミット、サブエージェント使用は禁止を継続する。

## Consolidated Summary Confirmation

回答の要約（仕様書はこの要約に基づいて作成する）:

- 範囲（Q1 = A）: Qwen2.5-1.5B-Instruct のみ。層は既存 E4 の Primary 層（層 1）、位置 `prompt_end` に固定し、Discovery での再選択はしない。層 1 は既存 E4 で陽性対照の感度不足が疑われるため、結果は層 1 での検証に限定して解釈する。刺激スパン全体の置換は Could として未実施。
- 条件（Q2 = A）: R（raw 絶対状態置換）、O（タスク平均オフセット補正）、P（Procrustes）、OP（併用）の 4 条件を個別に報告。P と OP が重複しないよう、中心化・回転・スケール・平均の復元方法を数式で事前に定義する。変換は Discovery のみで学習し、Confirmation では固定。
- 陽性対照（Q3 = B）: Self → Self（主）と Reader → Reader（補助。donor 側の感度）の同じタスク内の絶対状態置換。sham は別ペア donor と恒等置換。Self → Self が不成立なら Reader → Self を効果不存在の証拠にしない。Reader → Reader だけ成立しても Self 側の感度は保証されたと解釈しない。
- 分割（Q4 = A）: V1 の既存の discovery 96 / confirmation 96。整列・補正の学習は Discovery のみ。既存 E4 が同じ Confirmation を使用済みのため、新しい独立データによる検証とは主張しない。過去の層選択とデータ使用履歴を明記。
- 測定空間（Q5 = A）: VAD-729。VA-81 とは別の空間で、絶対値や回復率を直接比較しない。G2 の結果は介入感度の解釈の参考で、G5 の陽性対照の代替ではない。
- 学習データ（Q6 = A）: Discovery の Neutral 入力のみ（Reader と Self の対応する Neutral）。Clinical 入力は学習に使わない。PCA の有無・次元・中心化・スケール推定・正則化は実行前に固定。Neutral のみでも交絡は完全には除去されない限界を記録。
- 統計（Q7 = X）: 主指標は射影係数 β。既存 E4 の平均効果 ÷ 平均自然差は記述的副次。U1 の H1 が解決するまで数値の成功閾値は未決で、U1 の閾値を無条件に流用しない。確認的 family は R・O・P・OP × V・A の 8 比較で事前固定（片側 FWER 0.025、Holm）。各条件の主要な比較対象は対応する random donor 対照。検定統計量と帰無仮説は実装前に固定。陽性対照の結果を見て比較件数を減らさない。Self → Self が不成立なら、対応する軸の Reader → Self は判定不能または探索的。閾値や検定方法の根拠が確定しない場合は、確認的な成立判定をせず記述的報告に限定。
- 実行構成（Q8 = A）: 仕様の完成まで。実装、dry-run、本番は G2・G3 の結果と残り時間を確認してから個別承認。V1 の既存キャッシュは変更せず、CPU で整列を学習できるかは 3.5 の計画で確認。

仕様書作成で未決として残す点: 閾値 θ（U1 の H1 の解決後）、検定統計量と帰無仮説、P と OP の数式の詳細（回転・スケールの推定、PCA、正則化）、random donor 対照の定義、Self → Self と Reader → Reader の成立の判定基準。

- Looks correct
- Request changes

[Answer]: Looks correct
