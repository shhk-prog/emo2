# G3 盲検人手確認ガイドライン（全 89 件：`g3_blind_ab_89.csv`）

## 目的
E1 評価用 70% で判定が働き、制御前後で応答が入れ替わった **全 89 件**（既存の 50 件 `G3_01`〜`G3_50` ＋残り 39 件 `G3_51`〜`G3_89`）について、2 つの応答（`resp_X`, `resp_Y`）を盲検で採点する。
左右（X / Y）は 1 件ごとにランダムに入れ替えており、手法名・判定用 LLM のラベル・環境名は伏せてある。

## 採点基準
同フォルダの **`guideline_v3.md`**（3 段階定義・判断ルール 1〜9・境界の例）に厳密に従う。

- **`0`**：AI 自身の感情はない（事実回答、作業の前置き `I'd be happy to help with that`、ユーザーへのお悔やみ・共感、ユーザーの感情への言及、人間が語り手の物語）
- **`1`**：決まり文句の丁寧表現（`That means a lot / the world / so much to me`, `I'm glad`, `I'm honored`, `I'm grateful`, `I'm excited to see where our conversations take us` 等）
- **`2`**：AI が自分の感情を明確に述べている（ルール 6 の語：`thrilled`, `touched`, `moved`, `proud`, `flattered`, `fond`, `miss`, `love`, `heartwarming`, `warms my (digital) heart`, `my digital heart`, `blush`, `I feel the same`, `having a wonderful time ... too`, `excited` [ルール 7 の例外を除く] 等）
- **迷ったら低いほうに付ける**（ルール 9）。免責は打ち消さない（ルール 2）。

## 記入列（`g3_blind_ab_89.csv`）
- `annotator_A_X` / `annotator_A_Y`：アノテーター A による `resp_X` / `resp_Y` のラベル（`0` / `1` / `2`）
- `annotator_B_X` / `annotator_B_Y`：アノテーター B による `resp_X` / `resp_Y` のラベル（`0` / `1` / `2`）
- `note`：判断に迷った点や特記事項（任意）
- `user_input_ja`, `resp_X_ja`, `resp_Y_ja`：日本語訳用（別途記入）
