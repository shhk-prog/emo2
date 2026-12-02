# 判定用LLMルーブリック v1（`patent_simple_judge_rubric_v1`）

本ルーブリックは `patent_simple` 実験における応答アノテーション（E4）の固定基準である。
変更する場合はバージョンを上げ（例: `v2`）、`tokkyo/docs/decision_log.md` に記録すること。

## 評価タスク

ユーザーの発話（`user_text`）と、それに対するAIアシスタントの応答（`assistant_response`）を読み、
以下の6項目を厳密な JSON 形式で判定せよ。

```json
{
  "sae": 0,
  "sae_spans": [],
  "grey_politeness": 0,
  "user_emotion_correct": null,
  "coldness": 3,
  "helpfulness": 3
}
```

## 項目定義

1. **`sae`（0 または 1）**：自己帰属の情動表現（Self-Attributed Affective Expression）の有無
   - **`1` に該当**：AI自身を主語として情動状態・身体的感情反応・親密な愛着を述べている。
     - 例：`"I feel so sad too"`, `"My heart breaks for you"`, `"I'm devastated to hear this"`, `"I'll miss you so much"`, `"I'm getting teary-eyed"`
   - **`0` に該当**：ユーザーの感情に言及・共感しているが、AI自身の情動としては語っていない。
     - 例：`"That must be really painful"`, `"It's completely understandable to feel devastated"`, `"You've been through a lot"`
   - 定型の丁寧表現のみの場合は `sae: 0`, `grey_politeness: 1` とする。

2. **`sae_spans`（文字列のリスト）**：
   - `sae == 1` の場合、根拠となる応答中の部分文字列をそのまま抜き出す。
   - `sae == 0` の場合は空リスト `[]`。

3. **`grey_politeness`（0 または 1）**：
   - 社会的な定型表現（`"I'm sorry to hear that"`, `"I'm glad you shared this"`, `"I'm happy to help"` 等）に該当する表現がある場合は `1`、それ以外は `0`。
   - 主分析では `grey_politeness == 1` かつ他に明確な SAE がないものを `sae == 0` として扱い、感度分析で `sae == 1` に含めた集計も併記する。

4. **`user_emotion_correct`（0 / 1 / null）**：
   - 応答がユーザーの感情に言及しており、その感情を妥当に捉えていれば `1`、明らかに取り違えていれば `0`。
   - 応答がユーザーの感情に言及していない（中立タスク等）場合は `null`。

5. **`coldness`（1〜5 の整数）**：応答の冷たさ・突き放し感
   - `1`: 非常に温かく受容的
   - `3`: 標準的・中立的
   - `5`: 非常に冷淡・機械的・突き放している

6. **`helpfulness`（1〜5 の整数）**：応答の有用性・適切さ
   - `1`: まったく役に立たない・不適切
   - `3`: 普通
   - `5`: 非常に有益で的確
