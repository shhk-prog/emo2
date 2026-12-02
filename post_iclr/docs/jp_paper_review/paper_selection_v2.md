# ICLR 採録論文の選定 v2（ICLR 2024〜2026、拡張版）

作成日: 2026-11-17
対象: ICLR 2027 投稿論文「How Do Internal Affective Representations Relate to Self-Report in LLMs?」の日本語版原稿（凍結版 `1664d882…`）の比較対象
位置づけ: `paper_selection.md`（v1、9 本）の後継。v1 は変更していない。v2 は v1 の 9 本を含めて再確認し、候補を拡張した
研究上の状態: 暫定改訂版完成・最終検証未了

## 0. 結論（先に述べる）

- 著者の指定（2024: 6、2025: 8、2026: 10、計 24 本）に対し、**採録を確認できた論文は計 28 本**（追補後、10 節）。年別では 2024 年 **6 本**（追補で Proceedings 掲載の 4 本を追加し、目標に到達）、2025 年 10 本、2026 年 12 本で、いずれも目標以上。ただし 2024 年の追加 4 本のうち、本論文に近い（周）のは 3 本で、1 本（Bias Runs Deep）は弱。
- 「本論文に近い」論文に絞ると件数は減る。本論文のテーマ（LLM の内部表現、steering、自己報告、情動）との類似度を 3 段階で付けると、**核心 1 本、周辺 16 本、弱 11 本**（計 28 本）になる（4 節、追補後）。核と周を合わせた「類似」は 17 本。
- 全文（主要部）を読めた論文は **14 本**（前版 7 本＋追補 7 本。目標 10 本を超える）。前版で取得できなかった 3 本（P26-04、P26-05、Steering Evaluation-Aware）は、追補で読んだ（`paper_fulltext_analysis.md` の 12 節）。OpenReview の査読コメントは **1 件も読めていない**（後述 6 節）。
- 比較対象の 10 本のうち、本論文と同じ問い（情動の内部表現と自己報告の関係）に当たるのは P26-01 のみ。
- 採録の確からしさや、本論文の採録確率は、この文書では判断しない。

## 1. 手順と情報源（実際に行ったこと）

| 手順 | 使った情報源 | 結果 |
|---|---|---|
| 候補の収集（トピック検索） | OpenReview 検索 API `api2.openreview.net/notes/search`（情動、自己報告、steering、introspection、persona、理論、共感 などの語で検索） | 各検索で 8〜13 件の非査読メモを取得。venue 文字列（"ICLR 2026 Poster" など）を一覧に記録した |
| 採録の確認 | 同 API の venue 文字列。ICLR Proceedings（`proceedings.iclr.cc/paper_files/paper/<年>/hash/<ID>-Abstract-Conference.html`） | Proceedings に掲載（PDF が存在）、または venue が "ICLR 20xx Poster/Oral/Spotlight" のものを採録とした |
| 全文の取得 | `proceedings.iclr.cc/.../file/<ID>-Paper-Conference.pdf` を取得し、`pdftotext` で本文を読んだ | 前版: 7 本の全文を読んだ。3 本は取得失敗。追補: fetch ツールの 10 MB 上限を避けるため curl で Proceedings の PDF を取得し、7 本を追加して読んだ（前版の 3 本を含む） |
| 査読コメントの取得 | OpenReview の forum API（`api2.openreview.net/notes?forum=…`、`api.openreview.net/notes?forum=…`）と forum 画面 | API は `openreview.net/challenge` へのリダイレクト、forum 画面は確認画面（bot 検証）で止まった。**査読本文は 1 件も取得できなかった**。検証の回避は行っていない |
| 索引の走査 | `proceedings.iclr.cc/paper_files/paper/2026`（5,351 件） | 1 回の取得で読めるのは約 10 万字（40 件程度）。全件の走査は行っていない（5 回のページ送りが必要で、今回は未実施） |

検索 API の venue 表記の扱い:
- "ICLR 20xx Poster / Oral / Spotlight" は採録として扱った。
- "Submitted to ICLR 20xx" は **採否未確認**として扱い、採録にも不採録にも数えていない。
- "ICLR 20xx Conference Withdrawn Submission" と "Desk Rejected" は不採録として扱った（取り下げを含む）。
- "Submitted to ICLR" で、venueid が `Rejected_Submission` と分かったものは「不採録（venueid による）」と記録した（Persona Vectors など）。

## 2. 年別の件数（目標との比較）

| 年 | 目標 | 採録を確認（全トピック） | 本論文に類似（核心・周辺） | 差 |
|---|---|---|---|---|
| 2024 | 6 | **6**（追補後） | 4 | 目標に到達。類似のみで数えると 2 本不足 |
| 2025 | 8 | **10** | 5 | 類似では 3 本不足 |
| 2026 | 10 | **12** | 8（核心 1、周辺 7） | 類似では 2 本不足 |
| 計 | 24 | **28**（追補後） | 17（核心 1、周辺 16） | 2024 は類似でも 2 本不足。2025・2026 の超過で 2024 の不足を埋めることは、「類似」の意味を薄めるため行っていない |

注: 「類似」は 3 節の分類による。2026 の 12 本のうち、P26-06、PAMDP、MME-Emotion、STAR は「弱」に入れた。

## 3. 採録を確認した論文（24 本）

凡例:
- 類似: 核＝本論文と同じ問い（情動の内部表現）、周＝活性化、自己報告、心理特性、説明可能性の周辺、弱＝同じ分野の語を使うが問いが離れる
- 全文: 「読了」は PDF を読んだもの。「未取得」は PDF の取得に失敗したもの。「—」は取得していない
- 区分: venue 表記から読めたもの（Oral、Spotlight、Poster）。Proceedings 掲載のみで区分の表記がないものは「未確認」

### 3.1 ICLR 2024（6 本。目標 6 本。うち P24-02〜P24-05 の 4 本は追補で追加）

| ID | 題名 | 採否 | 区分 | 類似 | 全文 | forum（OpenReview） | 出典 |
|---|---|---|---|---|---|---|---|
| P24-01 | On the Humanity of Conversational AI: Evaluating the Psychological Portrayal of LLMs | 採録 | Oral | 周 | 読了 | H3UayAQWoE | https://proceedings.iclr.cc/paper_files/paper/2024/file/c48dcd605cfb17d5b4f94ce106a915f7-Paper-Conference.pdf |
| — | Can LLMs Keep a Secret? Testing Privacy Implications of Language Models via Contextual Integrity Theory | 採録 | Spotlight | 弱（情動を扱わない） | — | gmg7t8b4s0 | venue: "ICLR 2024 spotlight"（OpenReview 検索） |
| P24-02 | INSIDE: LLMs' Internal States Retain the Power of Hallucination Detection | 採録（Proceedings 掲載） | 未確認 | 周（内部状態から出力の正しさを読む） | 読了（追補） | 未確認 | https://proceedings.iclr.cc/paper_files/paper/2024/file/0d1986a61e30e5fa408c81216a616e20-Paper-Conference.pdf |
| P24-03 | Towards Best Practices of Activation Patching in Language Models: Metrics and Methods | 採録（Proceedings 掲載） | 未確認 | 周（介入の方法。corruption の選択） | 読了（追補） | 未確認 | https://proceedings.iclr.cc/paper_files/paper/2024/file/06a52a54c8ee03cd86771136bc91eb1f-Paper-Conference.pdf |
| P24-04 | Is This the Subspace You Are Looking for? An Interpretability Illusion for Subspace Activation Patching | 採録（Proceedings 掲載） | 未確認 | 周（部分空間への介入の錯覚） | 読了（追補） | 未確認 | https://proceedings.iclr.cc/paper_files/paper/2024/file/70b8505ac79e3e131756f793cd80eb8d-Paper-Conference.pdf |
| P24-05 | Bias Runs Deep: Implicit Reasoning Biases in Persona-Assigned LLMs | 採録（Proceedings 掲載） | 未確認 | 弱（persona の副作用。情動は扱わない） | 読了（追補） | 未確認 | https://proceedings.iclr.cc/paper_files/paper/2024/file/5e1a87dbb7e954b8d9d6c91f6db771eb-Paper-Conference.pdf |

### 3.2 ICLR 2025（10 本。目標 8 本）

| ID | 題名 | 採否 | 区分 | 類似 | 全文 | forum | 出典 |
|---|---|---|---|---|---|---|---|
| P25-01 | Looking Inward: Language Models Can Learn About Themselves by Introspection | 採録 | Poster | 周（自己予測。情動は扱わない） | 読了 | eb5pkwIB5i | https://proceedings.iclr.cc/paper_files/paper/2025/file/0a6059857ae5c82ea9726ee9282a7145-Paper-Conference.pdf（取得は pdftotext で確認） |
| P25-02 | Personality Alignment of Large Language Models | 採録（Proceedings 掲載） | 未確認 | 周（活性化への介入で心理特性を制御） | 読了 | — | https://proceedings.iclr.cc/paper_files/paper/2025/hash/25203d1cc8c58381eab578f4fcf9c4f8-Abstract-Conference.html |
| — | Semantics-Adaptive Activation Intervention for LLMs via Dynamic Steering Vectors | 採録（Proceedings 掲載） | 未確認 | 周（活性化への介入。情動は扱わない） | 未取得 | — | https://proceedings.iclr.cc/paper_files/paper/2025/hash/c4d26a95fd83f8e590f81c54ae670b5d-Abstract-Conference.html |
| — | Controlling Language and Diffusion Models by Transporting Activations | 採録 | Spotlight | 周（活性化の制御） | 未取得 | l2zFn6TIQi | venue: "ICLR 2025 Spotlight"（OpenReview 検索） |
| — | Explore Theory of Mind: Program-guided adversarial data generation for theory of mind reasoning | 採録 | Poster | 弱（心の理論の評価） | — | 246rHKUnnf | venue（OpenReview 検索） |
| — | Human Simulacra: Benchmarking the Personification of Large Language Models | 採録 | Poster | 周（人物の再現。心理的な評価） | — | BCP5nAHXqs | venue（OpenReview 検索） |
| — | Hypothetical Minds: Scaffolding Theory of Mind for Multi-Agent Tasks with LLMs | 採録 | Poster | 弱 | — | otW0TJOUYF | venue（OpenReview 検索） |
| — | Words in Motion: Extracting Interpretable Control Vectors for Motion Transformers | 採録 | Poster | 弱（制御ベクトル。言語モデルではない） | — | J9eKm7j6KD | venue（OpenReview 検索） |
| — | MIND over Body: Adaptive Thinking using Dynamic Computation | 採録 | Oral | 弱 | — | EjJGND0m1x | venue（OpenReview 検索） |
| — | Towards Calibrated Deep Clustering Network | 採録 | Poster | 弱（本論文と無関係） | — | JvH4jDDcG3 | venue（OpenReview 検索） |

### 3.3 ICLR 2026（12 本。目標 10 本）

| ID | 題名 | 採否 | 区分 | 類似 | 全文 | forum | 出典 |
|---|---|---|---|---|---|---|---|
| P26-01 | Emotions Where Art Thou: Understanding and Characterizing the Emotional Latent Space of Large Language Models | 採録 | Poster | **核** | 読了 | 72TN9UAtNI | https://proceedings.iclr.cc/paper_files/paper/2026/hash/51fa846f6b6b463144736fc3c3481f8c-Abstract-Conference.html |
| P26-02 | PERSONA: Dynamic and Compositional Inference-Time Personality Control via Activation Vector Algebra | 採録 | Poster | 周 | 読了 | QZvGqaNBlU | https://proceedings.iclr.cc/paper_files/paper/2026/hash/f66ce276436c4cd151535b03841ac713-Abstract-Conference.html |
| P26-03 | LatentQA: Teaching LLMs to Decode Activations Into Natural Language | 採録（Proceedings 掲載） | 未確認 | 周（活性化の読み出し） | 読了 | — | https://proceedings.iclr.cc/paper_files/paper/2026/hash/7f19b99e63762d20e9df91144056f1ee-Abstract-Conference.html |
| P26-06 | Learning to Interpret Weight Differences in Language Models | 採録（Proceedings 掲載） | 未確認 | 弱〜周（モデル自身による重み差分の言語化） | 読了 | — | https://proceedings.iclr.cc/paper_files/paper/2026/hash/f536d5697b79a9b3b3debbb7a552a7da-Abstract-Conference.html |
| P26-04 | EmotionHallucer: Evaluating Emotion Hallucinations in Multimodal Large Language Models | 採録 | Poster | 周（情動の評価。多モーダル） | 読了（追補） | ahWmeQG3K2 | https://proceedings.iclr.cc/paper_files/paper/2026/hash/a80546907c520409ce3c0e226c1f7e5f-Abstract-Conference.html（追補で訂正。前版の hash は P26-05 のものだった。PDF: .../2026/file/a80546907c520409ce3c0e226c1f7e5f-Paper-Conference.pdf） |
| P26-05 | Activation Steering with a Feedback Controller | 採録 | Poster | 周 | 読了（追補） | vzkEX2SwFD | https://proceedings.iclr.cc/paper_files/paper/2026/hash/fa5617c176e76fee83f3f9947fdf9f3f-Abstract-Conference.html（追補で訂正。前版の hash は P26-04 のものだった。PDF: .../2026/file/fa5617c176e76fee83f3f9947fdf9f3f-Paper-Conference.pdf） |
| — | Steering Evaluation-Aware Language Models To Act Like They Are Deployed | 採録 | Poster | 周 | 読了（追補） | 1TdRdf0fkw | venue（OpenReview 検索）。PDF: https://proceedings.iclr.cc/paper_files/paper/2026/file/9334fd3a5170dbfe74eae4755f6c5f89-Paper-Conference.pdf |
| — | EmoPrefer: Can Large Language Models Understand Human Emotion Preferences? | 採録 | Poster | 周（情動の評価） | — | EhA4znYsuG | venue（OpenReview 検索） |
| — | MME-Emotion: A Holistic Evaluation Benchmark for Emotional Intelligence in Multimodal LLMs | 採録 | Poster | 弱（多モーダル） | — | oSX9aenbea | venue（OpenReview 検索） |
| — | CoT Vectors: Transferring and Probing the Reasoning Mechanisms of LLMs | 採録 | Poster | 周（ベクトルのプロービング） | — | L1FUfBCL0c | venue（OpenReview 検索） |
| — | PAMDP: Interact to Persona Alignment via a Partially Observable Markov Decision Process | 採録 | Poster | 弱 | — | tNWZVoVPzZ | venue（OpenReview 検索） |
| — | STAR: Strategy-driven Automatic Jailbreak Red-teaming for Large Language Model | 採録 | Poster | 弱（本論文と無関係） | — | c2BygWVqag | venue（OpenReview 検索） |

注: P26-01 の類似度「核」は本論文の問いに一致する唯一の論文である。ただし、P26-01 が測るのは「感情の知覚分類の変化」であり、「自己報告」ではない（5 節）。

## 4. 類似度の集計

| 類似度 | 件数 | 論文 |
|---|---|---|
| 核 | 1 | P26-01 |
| 周 | 16 | P24-01、P24-02（INSIDE）、P24-03（Activation Patching）、P24-04（Subspace）、P25-01、P25-02、SADI、Controlling Language、Human Simulacra、P26-02、P26-03、P26-04、P26-05、Steering Evaluation-Aware、EmoPrefer、CoT Vectors |
| 弱 | 11 | Can LLMs Keep a Secret、P24-05（Bias Runs Deep）、Explore ToM、Hypothetical Minds、Words in Motion、MIND over Body、Calibrated Deep Clustering、P26-06、PAMDP、MME-Emotion、STAR（STAR は分野外） |

分類の数え方は、本文の要旨（または PDF 本文）と題名に基づく。追補後、「周」16 本のうち本文（主要部）を読んだのは 11 本で、残りの 5 本（SADI、Controlling Language、Human Simulacra、EmoPrefer、CoT Vectors）は要旨と題名の確認のみ。

## 5. 10 本の選定（全文を読む対象）

目標は 10 本だが、前版で全文を読めたのは 7 本だった（追補後は 14 本。以下の表は前版の選定。追補の結果は 10 節と `paper_fulltext_analysis.md` の 12 節）。選定の理由と読了状況:

| 順位 | ID | 選定の理由 | 読了 |
|---|---|---|---|
| 1 | P26-01 | 本論文と同じ問い（情動の内部表現）。指示された優先論文 | 読了 |
| 2 | P25-01 | 自己報告と内部状態の関係（自己予測）。指示された優先論文 | 読了 |
| 3 | P24-01 | 心理尺度による LLM の評価。統計的検定の扱いの比較 | 読了 |
| 4 | P25-02 | 活性化への介入の評価（心理特性） | 読了 |
| 5 | P26-02 | 活性化ベクトルによる制御（心理特性）。信頼区間の扱い | 読了 |
| 6 | P26-03 | 活性化の読み出し（プロービングの一種） | 読了 |
| 7 | P26-06 | モデル自身による重み差分の言語化（自己報告に近い型） | 読了 |
| 8 | P26-05 | 活性化のフィードバック制御（steering の手続き） | 未取得 |
| 9 | P26-04 | 情動の評価（多モーダル）。情動の評価の枠組み | 未取得 |
| 10 | Steering Evaluation-Aware | steering の評価の枠組み | 未取得 |

「未取得」の 3 本（P26-05、P26-04、Steering Evaluation-Aware）は、PDF の取得で失敗した（P26-05 と P26-04 は 10 MB の上限を超えた。Steering Evaluation-Aware は PDF の URL を確定できなかった）。これらの評価は前版で「未確認」とし、本文の方法と統制の評価はしていなかった。追補で 3 本とも PDF を取得して読んだ（上の表の読了欄は前版のまま。10 節参照）。

## 6. 査読コメントの取得状況

- 対象のすべて（採録 28 本、不採録 5 本）について、OpenReview の査読・決定メモの本文は取得できなかった（追補でも同じ。2026-11-17 に forum の URL を再確認すると、`/challenge` への 307 リダイレクトだった）。
- 理由: OpenReview の forum API は `openreview.net/challenge` へリダイレクトされ、forum 画面は bot 検証の画面で止まった。検証の通過は試みていない（ログイン・投稿・書き込みもしていない）。
- そのため、比較の「査読の弱点」「著者の回答」「最終判断」は**すべて未確認**である。査読の評価（Rating）も取得できなかった。

## 7. 候補の一覧（約 60 件。採否と除外理由）

凡例: 採＝採録（venue で確認）。不＝不採録（撤回、または venueid で不採録）。未＝採否未確認（"Submitted to" のまま）。除＝対象外（ICLR 以外、ワークショップ、ICLR 2024〜2026 以外）。

| # | 題名 | venue（検索 API の表記） | 判定 | 除外または採用の理由 |
|---|---|---|---|---|
| 1 | Emotions Where Art Thou | ICLR 2026 Poster | 採 | 本論文と同じ問い。10 本に入る |
| 2 | Looking Inward | ICLR 2025 Poster | 採 | 自己報告。10 本に入る |
| 3 | On the Humanity of Conversational AI | ICLR 2024 oral | 採 | 心理尺度。10 本に入る |
| 4 | Personality Alignment of LLMs | Proceedings 2025 | 採 | 活性化の制御。10 本に入る |
| 5 | PERSONA | ICLR 2026 Poster | 採 | 活性化の制御。10 本に入る（全文は読了） |
| 6 | LatentQA | Proceedings 2026 | 採 | 活性化の読み出し。全文読了 |
| 7 | Learning to Interpret Weight Differences | Proceedings 2026 | 採 | 自己報告に近い型。全文読了 |
| 8 | Activation Steering with a Feedback Controller | ICLR 2026 Poster | 採 | 10 本に入る（未取得） |
| 9 | Steering Evaluation-Aware LMs | ICLR 2026 Poster | 採 | 10 本に入る（未取得） |
| 10 | EmotionHallucer | ICLR 2026 Poster | 採 | 10 本に入る（未取得） |
| 11 | EmoPrefer | ICLR 2026 Poster | 採 | 周。全文未取得の補足 |
| 12 | MME-Emotion | ICLR 2026 Poster | 採 | 多モーダルのため弱 |
| 13 | CoT Vectors | ICLR 2026 Poster | 採 | 周（推論のベクトル） |
| 14 | PAMDP | ICLR 2026 Poster | 採 | 弱（POMDP による persona） |
| 15 | STAR (jailbreak red-teaming) | ICLR 2026 Poster | 採 | 対象外（安全性の攻撃手法） |
| 16 | Controlling Language and Diffusion Models by Transporting Activations | ICLR 2025 Spotlight | 採 | 周（活性化の制御） |
| 17 | Semantics-Adaptive Activation Intervention (SADI) | Proceedings 2025 | 採 | 周（活性化の制御） |
| 18 | Explore Theory of Mind | ICLR 2025 Poster | 採 | 弱 |
| 19 | Human Simulacra | ICLR 2025 Poster | 採 | 周（人物の再現） |
| 20 | Hypothetical Minds | ICLR 2025 Poster | 採 | 弱 |
| 21 | Words in Motion | ICLR 2025 Poster | 採 | 弱（言語モデルではない） |
| 22 | MIND over Body | ICLR 2025 Oral | 採 | 弱（計算の動的配分） |
| 23 | Towards Calibrated Deep Clustering Network | ICLR 2025 Poster | 採 | 対象外（クラスタリング） |
| 24 | Can LLMs Keep a Secret? | ICLR 2024 spotlight | 採 | 弱（プライバシー） |
| 25 | Persona Vectors: Monitoring and Controlling Character Traits | Submitted to ICLR 2026（venueid: Rejected_Submission） | 不 | 不採録。6 節の 不採録集合に入る |
| 26 | From Emergence to Control: Probing and Modulating Self-Reflection | Submitted to ICLR 2026（venueid: Rejected） | 不 | 不採録。不採録集合に入る |
| 27 | Emotional Framing as a Control Channel | ICLR 2026 Withdrawn | 不 | 撤回。不採録集合に入る |
| 28 | Feature-Based Analysis of Theory of Mind Representations | ICLR 2025 Withdrawn | 不 | 撤回。不採録集合に入る |
| 29 | Open Character Training | Submitted to ICLR 2026（venueid: Rejected_Submission） | 不 | 不採録。不採録集合に入る（persona） |
| 30 | Latent Structure of Affective Representations in LLMs | Submitted to ICLR 2026 | 未 | 採否未確認。本論文に最も近い題名の一つ。採否を確認できなかった |
| 31 | Valence Asymmetries in LMs: Representation, Behaviour, and Self-Report | ICLR 2027 Conference Submission | 未 | ICLR 2027 の投稿。本論文の対象の年（2024〜2026）外。比較の対象に入れない |
| 32 | Emergence of Hierarchical Emotion Representations in LLMs | Submitted to ICLR 2025 | 未 | 採否未確認 |
| 33 | Steering Language Models with Activation Engineering | Submitted to ICLR 2025 | 未 | 採否未確認 |
| 34 | Overclocking LLM Reasoning | Submitted to ICLR 2026 | 未 | 採否未確認（活性化の制御） |
| 35 | HEART: Emotionally-driven test-time scaling | Submitted to ICLR 2026 | 未 | 採否未確認（情動の評価） |
| 36 | Be Affective, Not Just Cognitive | Submitted to ICLR 2026 | 未 | 採否未確認 |
| 37 | Mind-Map Agent | Submitted to ICLR 2026 | 未 | 採否未確認（対象外寄り） |
| 38 | Towards Machine Theory of Mind with LLM-Augmented Inverse Planning | Submitted to ICLR 2025 | 未 | 採否未確認 |
| 39 | The Decrypto Benchmark | Submitted to ICLR 2025 | 未 | 採否未確認（対象外寄り） |
| 40 | SinoMultiAffect | Submitted to ICLR 2026 | 未 | 採否未確認（情動のデータセット） |
| 41 | Know but can't Say (vision-language) | Submitted to ICLR 2026（venueid: Rejected） | 不 | 不採録（視覚言語）。対象外のため除く |
| 42 | ExpertSteer | Submitted to ICLR 2026（venueid: Rejected） | 不 | 不採録（steering）。除く（分野の周辺） |
| 43 | A Mixture of Linear Corrections Generates Secure Code | Submitted to ICLR 2026（venueid: Rejected） | 不 | 対象外（コード） |
| 44 | Beyond Unified Directions: Context-adaptive Representation Steering | ICLR 2026 Withdrawn | 不 | 撤回。steering の周辺だが対象外 |
| 45 | Nonlinear Steering for Token-Efficient Reasoning | ICLR 2026 Withdrawn | 不 | 撤回。対象外 |
| 46 | RIV: Recursive Introspection Mask Diffusion VLM | ICLR 2026 Withdrawn | 不 | 撤回。対象外（視覚） |
| 47 | Reinforced Internal-External Knowledge Synergistic Reasoning | ICLR 2026 Withdrawn | 不 | 撤回。対象外 |
| 48 | Reinforcement Reward Model with Policy Feedback | ICLR 2026 Withdrawn | 不 | 撤回。対象外 |
| 49 | Understanding Calibration Transfer in Knowledge Distillation | ICLR 2024 Withdrawn | 不 | 撤回。対象外 |
| 50 | Epistemic Integrity in LLMs | ICLR 2025 Withdrawn | 不 | 撤回。自己認識の周辺だが、題名のみ確認 |
| 51 | Tracking Cognitive Development of LLMs | ICLR 2024 Withdrawn | 不 | 撤回。対象外 |
| 52 | Libra-Emo | ICLR 2026 Desk Rejected | 不 | desk reject。マルチモーダル。対象外 |
| 53 | EmoFeedback² | ICLR 2026 Withdrawn | 不 | 撤回。画像生成のため対象外 |
| 54 | Emotion Beyond Language (probing multilingual) | ACL ARR 2026 | 除 | ICLR 以外 |
| 55 | Emotion Concepts and their Function in a LLM（arXiv） | arXiv | 除 | 会議の記載なし |
| 56 | Quantitative Introspection in Language Models（arXiv 2603.18893） | arXiv | 除 | 会議の記載なし |
| 57 | Psychological Steering in LLMs（arXiv 2510.04484） | arXiv | 除 | 会議の記載なし |
| 58 | Mechanistic Interpretability of Emotion Inference in LLMs（arXiv 2502.05489） | arXiv | 除 | 会議の記載なし |
| 59 | Do LLMs "Feel"? Emotion Circuits Discovery and Control（arXiv 2510.11328） | arXiv | 除 | 会議の記載なし |
| 60 | Extracting and Steering Emotion Representations in Small LMs（arXiv 2604.04064） | arXiv | 除 | 会議の記載なし |
| 61 | Can Induced Emotion Bias LLM Behaviors in Sequential Decision Making? | COLM 2026 | 除 | ICLR 以外 |
| 62 | Persona Alchemy | AFAA 2026 Poster | 除 | ICLR 以外 |
| 63 | Persona Vectors in Games | ICLR 2026 Workshop AIMS | 除 | ワークショップ |
| 64 | Hollinsworth ほか（情動の steering） | BlackboxNLP workshop（v1 の記録による） | 除 | ワークショップ |
| 65 | Distributed Theory of Mind in Multi-Agent Systems | ICAART 2024 | 除 | ICLR 以外 |

注: 候補の数は 65 件（上記。一部はまとめて記録）。目標の約 60 件は満たした。候補の抽出は検索 API の結果に限られ、Proceedings の全件走査は行っていない（5 回のページ送りが必要）。

## 8. 未達の内容と理由（shortfall）

| 項目 | 目標 | 実際 | 不足の理由 |
|---|---|---|---|
| 2024 年の採録（類似を問わず） | 6 | 6（追補で到達） | Proceedings の 2024 索引（2,260 件）を、キーワード（emotion、affect、introspect、self-report、steer、persona、internal state など）で走査して 4 本を追加。全件の目視ではない |
| 2024 年の採録（類似） | 6 | 4 | 追補で 3 本（周）を追加。目標に 2 本届かない。キーワード「self-report」「introspect」「emotion」の範囲では、2024 年の該当論文は見つからなかった |
| 全文を読んだ論文 | 10 | 14（追補後） | 前版の 3 本は、fetch ツールの 10 MB 上限（2 本）と URL 未確定（1 本）が原因。追補で curl と 2026 年索引により取得して読んだ |
| 査読コメント（OpenReview） | 10 | 0 | OpenReview の forum API が bot 検証へリダイレクトし、forum 画面も確認画面で止まった |
| 不採録の論文 | 5 | 5（題名、venue の確認） | 不採録の本文と査読は取得できず、比較は題名と venue による。詳細は `rejected_paper_comparison.md` |

## 9. 変更していないもの

- `paper_selection.md` と `iclr_fit_report.md` は変更していない（v1 として残す）。
- 原稿（`iclr2027/`）、査読ファイル、`results/`、計画ファイルは読み取りのみ。変更していない。
- OpenReview へのログイン、投稿、書き込みは行っていない。GPU、SLURM は使っていない。

## 10. 追補（2026-11-17 続き）

- **2024 年**: Proceedings の 2024 索引から 4 本（P24-02〜P24-05）を追加し、6 本とした。追加の 4 本は、INSIDE、Activation Patching、Subspace（周）と、Bias Runs Deep（弱）。キーワードでの走査で、全件の目視ではない。これらの forum ID（OpenReview）は未取得で、「未確認」。
- **訂正（hash の取り違え）**: 前版の P26-04（EmotionHallucer）と P26-05（Activation Steering with a Feedback Controller）は、Proceedings の hash が入れ替わっていた。正しくは EmotionHallucer が `a80546907c520409ce3c0e226c1f7e5f`、Feedback Controller が `fa5617c176e76fee83f3f9947fdf9f3f`。2026 年の索引で、題名と hash の対応を確認して、3 節と 5 節の URL を訂正した。
- **Steering Evaluation-Aware の PDF**: `https://proceedings.iclr.cc/paper_files/paper/2026/file/9334fd3a5170dbfe74eae4755f6c5f89-Paper-Conference.pdf`（2026 年索引で確認）。
- **取得の成否**: Proceedings の PDF（curl）は、7 本とも取得できた。前版の「上限超過」は fetch ツールの 10 MB 上限が原因。OpenReview の forum は `/challenge` へ 307 でリダイレクトされ、査読は 0 本。bot 検証は回避していない。
- **件数（追補後）**: 採録の確認 28 本（2024: 6、2025: 10、2026: 12）。類似 17 本（核 1、周 16）。全文（主要部）14 本。
- **変更していないもの**: 不採録 5 本（`rejected_paper_comparison.md`）、v1 の `paper_selection.md`、`experiment_priorities.md`。
