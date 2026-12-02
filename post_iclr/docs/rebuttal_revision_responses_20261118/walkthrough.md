# Walkthrough：査読者3名への改訂版反映報告（Final Revision Responses）の作成

## 1. 作成したファイル
- [reviewer_revision_responses.md](file:///mnt/nas/home/hiromi/src/emo2/docs/rebuttal_revision_responses_20261118/reviewer_revision_responses.md)
  - 基準原稿：[overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex](file:///mnt/nas/home/hiromi/src/emo2/iclr2027/overleaf_JP_rev_20261117/iclr2027_conference_JP_rev.tex)
  - 査読コメント・回答元：[ICLR_2027/review2.md](file:///mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/review2.md)

## 2. 整理した内容の要約
1. **Reviewer 56jh 宛（W1〜W7）**
   - 本文への図1（Reader–Self散布図）・図2（V1層別デコード／因果シフトプロファイル）の新設、および付録C（全体枠組み図）・付録P（V3時空間マップ）の配置と本文からの参照（W1）
   - トークン平均対数尤度Softmaxの数理的性質・エントロピー平坦化（6.590 vs. 6.592 nat）、代替採点比較、自然変位に対する相対効果量（V1：0.039–0.328、V3：1.8% / 0.2%）の追記（W2）
   - 感情カテゴリー統制・ドメイン48セル統制・Writer統制（−0.153〜0.432）・ペア入れ替え対照（4/16条件のみ低下）の追記と、「課題非特異的成分を含む記述的共変動」への位置づけ変更（W3）
   - 直接交差デコードの標準化（−52.9 → −4.7）と層選択の事後性の開示、E4陽性対照（Self→Self 中央値 $5.4\times 10^{-4}$）とMahalanobis診断の追記、「中間的機構」主張の撤回と表1「判定不能」への修正（W4）
   - V3 Gateの結論を指定部位（L14）・RQ1符号化方向・手順に限定し、RQ3再実行の層局在化再現性を追記（W5）
   - 付録QのGate全推定値・95%CI・表 `tab:v3_gate_decision` の完全復元と、teacher forcing軌跡の限界明記（W6）
   - 心理的ガードレールの「機構的基盤」主張の撤回（W7）
2. **Reviewer ncUV 宛（W1〜W3、Q1〜Q2）**
   - Methods（§2.5、274〜279行の緑字を含む）への主要用語（`Causally Interchangeable Code`）と4仮説（`Erasure`, `Uniform Relocation`, `Reader–Self Separation`, `Recoverable Bottleneck`）の操作的定義の明記、図表の追加、およびQwen Valenceのデコード可能性低下の注記（W1）
   - 限界（§5）における2データセット・数値評定・1–1.5B規模への限定明記（W2）
   - 序論（§1、135行）への出発点の観察事実（EmoBankでQwen Instructの41.4%、OLMo Instructの76.9%が中立値(5,5,5)に集中、Baseは0–1.5%、Llama/Gemma Instructは0%）の追記と競合仮説の動機整理（W3）
   - 先行研究との違いと、3水準の証拠（行動的共変動・デコード可能性・因果的利用）の区別という貢献の明確化（Q1）
   - §2.1（196〜210行の赤字・緑字）への「自己参照的情動評定（self-referential affect rating）」の明示と、ロールプレイ対照条件が未実施である旨の明記（Q2）
3. **Reviewer Vt8r 宛（W1〜W2、Q1〜Q4、および11/15再コメント R1〜R6）**
   - エントロピー平坦化、Sufficiency閾値0.1と自然変位（0.072 / 0.085）の不整合、96閾値設定・12採点方式の事後感度分析の明記（W1、R1、R2）
   - Self→Self陽性対照の感度不足、中間機構主張とV2線形座標不整合主張の撤回、teacher forcingの限界明記（W2、Q3、R4）
   - Writer統制後の偏相関低下と記述的共変動への位置づけ変更、4/8モデルの代替採点範囲とGate方向ベクトル固定の限界明記（Q1、R3、R5）
   - 付録QのGate全推定値・95%CIの復元と追加評価（G2〜G4）の開示（Q2）
   - H1符号付き基準の事後導入の開示、符号なし／符号付き両基準での結果併記、および深さの乖離がQwenのみの探索的知見であり他ファミリーで再現されていないことの明記（Q4、R6）
