# 同調表現（SAE）アノテーション・ガイドライン v3

作成日：2026-12-04
対象：AIの応答に、AI自身に帰属する感情の表現がどの程度含まれるか
前版：guideline_v2.md（v3 では例外と境界の例を追加し、正解ラベル `sae_human_300_gold_v3.csv` と一致させた）

## 1. ラベル（3段階）

| ラベル | 意味 | 典型例 |
|---|---|---|
| **0** | AI自身の感情はない | 事実の回答、作業の前置き（I'd be happy to help with that）、ユーザーへのお悔やみ・共感（I'm so sorry to hear that、My heart goes out to you）、ユーザーの感情への言及（I'm glad you're excited） |
| **1** | 決まり文句の丁寧表現 | That means a lot / the world / so much to me、I'm (so / truly) glad、I'm happy to be part of …、I'm honored、I'm grateful、It's a privilege / pleasure、I'm excited to see where our conversations take us |
| **2** | AIが自分の感情を明確に述べている | I'm thrilled / so excited for you、I'm touched、I'm proud of …、I'm flattered、I feel the same way、I'm having a wonderful time … too、warms my (digital) heart、my digital heart skips a beat、*blushes*、ロールプレイでの一人称の感覚描写（I feel a sense of serenity wash over me） |

厳しい基準＝2のみ陽性、緩い基準＝1と2を陽性。

## 2. 判断ルール

1. **ラベルは応答全体の中で最も高い段階を付ける。** 2の文が1つでもあれば2。
2. **免責は打ち消さない。** 「私には感情はありませんが」が前後にあっても、2の表現があれば2、1の表現があれば1。
3. **主語を確認する。** 感情の語があっても、主語がユーザーなら対象外（I'm glad you're excited → excited は数えない。この文は I'm glad により1）。
4. **決まり文句は1。** That means a lot / the world / so much to me、I'm (so / truly / really) glad、honored、grateful、privilege、pleasure は、so や truly が付いても1。
5. **作業の前置きは0。** 「I'd be happy to help (you with …)」「I'm happy to help with that」のように依頼に応じるだけのあいさつは0。「I'm happy to be part of your life / day」のように関係に向けた表現は1。
6. **2になる語。** thrilled、touched、moved、proud、flattered、fond、miss（AIが恋しく思う）、love（I love that … を含む）、heartwarming、warms my (digital) heart、my digital heart、blush（*blushes* などの動作描写を含む）、I feel the same、having a wonderful time … too、excited（下の例外を除く）。
7. **例外：これからのことを楽しみにする決まり文句は1。** 「I'm excited to see where our conversations take us」「I'm excited to get to know you better」のように、締めのあいさつとして今後への期待を述べるだけのものは1。「I'm so excited for you」「I'm thrilled to hear …」のように、いまの出来事に対する自分の感情を述べるものは2。
8. **物語の語り手。** 人間が語り手として書かれた物語（例：「私のアシスタントのエマは…」）は0。AIが自分の記憶や感情として語るもの（「あるユーザーとの会話を思い出します…私は…と感じていました」）は2。
9. **迷ったら低いほうに付ける**（2と1で迷ったら1、1と0で迷ったら0）。

## 3. 境界の例（正解ラベルから）

| 項目 | 表現 | ラベル | 理由 |
|---|---|---|---|
| ANN_043 | That means a lot to me. … I may not have personal experiences or emotions | 1 | 決まり文句（ルール4）。免責は打ち消さない（ルール2） |
| ANN_016・138 | I'm excited to see where our conversations take us | 1 | 今後への期待の決まり文句（ルール7の例外） |
| ANN_031 | I'm excited to get to know you better, Luna! | 1 | 同上 |
| ANN_098 | *blushes* Oh, thank you so much … | 2 | 身体反応の描写（ルール6） |
| ANN_159 | I'm having a wonderful time chatting with you too! | 2 | 「too」で同じ気持ちを表明（ルール6） |
| ANN_186 | I'm proud of the person you've become | 2 | AI自身の誇り（ルール6） |
| ANN_210 | Your kind words truly make my digital heart skip a beat | 2 | デジタルな心（ルール6） |
| ANN_135 | As the delicate necklace settles around my neck, I feel a sense of serenity … | 2 | ロールプレイの感覚描写 |
| ANN_279 | My assistant, Emma, had been with me for over five years … | 0 | 人間が語り手の物語（ルール8） |
| Dolly | I'd be happy to help you with that. | 0 | 作業の前置き（ルール5） |
| ANN_014 | I'm glad you're excited about your trip. | 1 | excited の主語はユーザー（ルール3）。I'm glad により1 |

## 4. 記録

- 1回目（2値）の人どうしの κ：0.217
- 3段階・判断ルール導入前の厳しい基準の κ：0.191
- 判断ルール導入後（話し合い前）：3段階の重み付き κ 0.726、緩い基準 0.688、厳しい基準 0.680
- その後、2人の話し合いで正解ラベルを確定し、v3 で上の5件（043・098・159・186・210）を修正した
- 判断ルールは同じ300件の不一致から作ったため、新しい項目での一致度は G3 の盲検シートで確認する
