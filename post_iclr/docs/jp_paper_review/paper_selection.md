# ICLR 採録論文の選定（ICLR 2024〜2026）

作成日: 2026-11-17
対象: 日本語版 ICLR 2027 論文（凍結版 `iclr2027_conference_JP.tex`、SHA-256 `1664d882…`）の採録水準の比較に使う論文
関連: `iclr_fit_report.md`（比較レポート）、要件 FR3.1〜FR3.3（`aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md`）
研究上の状態: 暫定改訂版完成・最終検証未了

## 結論（先に述べる）

- 目標の「20〜30 本（各年 5 本以上）」には届いていない。出典を確認できた採録論文は **9 本**（2024 年 1 本、2025 年 2 本、2026 年 6 本）である。
- 2024 年は 4 本、2025 年は 3 本不足している。不足の理由は後述の「手順の結果」と「不足の理由」に書く。
- 不足を埋めるために出典の確認できない論文は入れていない。確認できなかった候補は「未確認」として別表に載せ、件数を記録する（7 件）。
- 選んだ 9 本のうち、本論文の分野（LLM の情動の内部表現と自己報告）にそのまま当たるのは 1 本（P26-01）だけである。残りは周辺分野（自己報告・内省、活性化による心理特性の制御、感情の評価など）である。

## 1. 範囲

- 会議: ICLR 2024、ICLR 2025、ICLR 2026 の採録論文（oral、spotlight、poster）。
- 採録の判定: ICLR 公式 Proceedings（`proceedings.iclr.cc`）に掲載されていることを、採録の根拠とする。Proceedings に載るのは採録論文のみという前提で扱う。
- 区分（oral、spotlight、poster）: 今回の確認では取得できなかった（全件「未確認」）。
- 分野: LLM の内部表現と情動・感情の自己報告、プロービング、活性化への介入（steering）、心理学に基づく LLM の評価。

## 2. 手順

| 手順 | 使った情報源 | 結果 |
|---|---|---|
| (a) Web 検索（分野の語で検索） | WebSearch（全体、`proceedings.iclr.cc` と `openreview.net` に限定） | 候補を複数得た。タイトルと要旨の断片しか返らない |
| (b) Proceedings の索引ページを、題名の語で走査 | `https://proceedings.iclr.cc/paper_files/paper/2024`、`/2025`、`/2026` | 2026 年 5,351 件、2025 年 3,703 件、2024 年 2,260 件の索引。1 回の取得は 10 万字程度までで打ち切られ、全件は読めなかった |
| (c) 候補ごとの Abstract ページで題名・会議を確認 | `proceedings.iclr.cc/paper_files/paper/<年>/hash/<ID>-Abstract-Conference.html` | 9 本の題名、著者、会議（ICLR の年）を確認した |
| (d) OpenReview の検索 | `api2.openreview.net` の検索 | HTTP 400 で取得できず |
| (e) ICLR 2026 Paper Explorer / Topic Explorer | `iclr.cc/virtual/2026/papers.html` | 一覧は動的生成のため、論文一覧を取得できなかった |
| (f) Paper Copilot（papercopilot/paperlists の `iclr2026.json`） | GitHub raw | HTTP 404。取得できなかった |

除外の基準（適用した）:
- 不採録、取り下げ: 確認対象は Proceedings 掲載のものだけなので、掲載がない論文は自動的に除外した。
- workshop のみ: 今回は workshop の論文を探していない。
- LLM を扱わない論文: 対象外（例: 動画・音声の感情認識のみの論文）。

## 3. 選んだ論文（採録を確認したもの 9 本）

採否は「ICLR 2026 等の Proceedings に掲載（＝採録）」と記載する。区分（oral、spotlight、poster）は全件「未確認」。
分野の一致: 「核心」は本論文と同じ問い（LLM の情動の内部表現）、「周辺」は活性化・自己報告・心理特性・感情評価のいずれかに重なるもの。

| ID | 題名 | 年 | 採否 | 区分 | 分野の一致 | 出典（Proceedings の Abstract ページ、または検索で確認した PDF） |
|---|---|---|---|---|---|---|
| P24-01 | On the Humanity of Conversational AI: Evaluating the Psychological Portrayal of LLMs（Huang ほか） | 2024 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（心理尺度による LLM の評価。感情能力の尺度を含む） | https://proceedings.iclr.cc/paper_files/paper/2024/hash/c48dcd605cfb17d5b4f94ce106a915f7-Abstract-Conference.html |
| P25-01 | Looking Inward: Language Models Can Learn About Themselves by Introspection（Binder ほか） | 2025 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（モデルの自己予測と内省。自己報告と内部状態の関係） | https://proceedings.iclr.cc/paper_files/paper/2025/hash/0a6059857ae5c82ea9726ee9282a7145-Abstract-Conference.html |
| P25-02 | Personality Alignment of Large Language Models（Zhu ほか。PAS は活性化への介入） | 2025 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（活性化への介入による、心理特性の制御） | https://proceedings.iclr.cc/paper_files/paper/2025/hash/25203d1cc8c58381eab578f4fcf9c4f8-Abstract-Conference.html |
| P26-01 | Emotions Where Art Thou: Understanding and Characterizing the Emotional Latent Space of Large Language Models（Reichman ほか） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | **核心**（隠れ状態における情動の幾何、学習した介入による情動の制御） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/51fa846f6b6b463144736fc3c3481f8c-Abstract-Conference.html。arXiv 版: https://arxiv.org/abs/2510.22042 |
| P26-02 | PERSONA: Dynamic and Compositional Inference-Time Personality Control via Activation Vector Algebra（Feng ほか） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（活性化ベクトルによる、心理特性の推論時制御） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/f66ce276436c4cd151535b03841ac713-Abstract-Conference.html |
| P26-03 | LatentQA: Teaching LLMs to Decode Activations Into Natural Language（Pan ほか） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（活性化の読み出しを自然言語にする。プロービングの一種） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/7f19b99e63762d20e9df91144056f1ee-Abstract-Conference.html |
| P26-04 | EmotionHallucer: Evaluating Emotion Hallucinations in Multimodal Large Language Models（Xing ほか） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（感情に関する評価。対象は多モーダル LLM で、テキストの内部表現は扱わない） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/fa5617c176e76fee83f3f9947fdf9f3f-Abstract-Conference.html |
| P26-05 | Activation Steering with a Feedback Controller（Nguyen ほか） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（活性化への介入（steering）の手法。情動は扱わない） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/a80546907c520409ce3c0e226c1f7e5f-Abstract-Conference.html |
| P26-06 | Learning to Interpret Weight Differences in Language Models（Goel ほか。Diff Interpretation Tuning） | 2026 | 採録（Proceedings 掲載を確認） | 未確認 | 周辺（モデル自身が重み差分を言語化する。自己報告の型だが、情動は扱わない。関連は弱い） | https://proceedings.iclr.cc/paper_files/paper/2026/hash/f536d5697b79a9b3b3debbb7a552a7da-Abstract-Conference.html |

年別の本数: 2024 年 1 本、2025 年 2 本、2026 年 6 本（計 9 本）。目標（各年 5 本以上、計 20〜30 本）に対して不足。
「核心」は P26-01 の 1 本だけ。

### 本論文と比べて選んだ論文の性格について

- P26-01 のみ、本論文と同じ問い（LLM の隠れ状態における情動の表現と、情動の制御）を扱う。要旨（Abstract ページ）は確認したが、本文と査読コメントは読んでいない。
- P25-01 は、モデルが自分の振る舞いを予測できるかを扱う。自己報告と内部状態の関係に近いが、情動は扱わない。要旨は確認した。
- P24-01 は、心理尺度（感情能力を含む）による LLM の評価を扱う。題名と著者の確認のみで、要旨は未読である。

## 4. 除外した候補（会議は確認したが、分野に合わないもの）

| ID | 題名 | 年 | 除外の理由 | 出典 |
|---|---|---|---|---|
| X-1 | RAIN: Your Language Models Can Align Themselves without Finetuning（Li ほか） | 2024 | ICLR 2024 に掲載を確認するが、情動を扱わない（推論時の自己評価による整列） | https://proceedings.iclr.cc/paper_files/paper/2024/hash/5a4699b3d0bf7ba934fe10cdba5a8a32-Abstract-Conference.html |
| X-2 | Language Model Self-improvement by Reinforcement Learning Contemplation（Pang ほか） | 2024 | ICLR 2024 に掲載を確認するが、情動を扱わない（自己評価による推論の改善） | https://proceedings.iclr.cc/paper_files/paper/2024/hash/d5a655b8b373737b4f2aea8f78e5e754-Abstract-Conference.html |

## 5. 未確認の候補（会議または採否を確認できなかったもの）

以下は分野に合う候補だが、採録の会議（ICLR か否か）または採否を確認できなかった。一覧には含めていない。件数は **7 件**。

| ID | 題名 | 種別 | 確認できた内容 | 出典 | 状態 |
|---|---|---|---|---|---|
| U-1 | Latent Structure of Affective Representations in Large Language Models（Choi と Weber） | 2026 年の投稿 | OpenReview の投稿ページが ICLR 2026 の投稿として表示される。採否は確認できず | https://openreview.net/forum?id=pi9m9SZKtd | 未確認（採否） |
| U-2 | Psychological Steering in LLMs: An Evaluation of Effectiveness and Trustworthiness | arXiv | 会議の記載なし | https://arxiv.org/abs/2510.04484 | 未確認（会議） |
| U-3 | Mechanistic Interpretability of Emotion Inference in Large Language Models | arXiv | 会議の記載なし | https://arxiv.org/pdf/2502.05489 | 未確認（会議） |
| U-4 | Do LLMs "Feel"? Emotion Circuits Discovery and Control | arXiv | 会議の記載なし | https://arxiv.org/pdf/2510.11328 | 未確認（会議） |
| U-5 | Quantitative Introspection in Language Models: Tracking Emotive States Across Conversation | arXiv | 会議の記載なし | https://arxiv.org/pdf/2603.18893 | 未確認（会議） |
| U-6 | Extracting and Steering Emotion Representations in Small Language Models: A Methodological Comparison | arXiv | 会議の記載なし | https://arxiv.org/pdf/2604.04064 | 未確認（会議） |
| U-7 | Detection != Reliable Control: Decodable Empathy Directions Yield at Most Partial Shifts in Automated Empathy Scores | arXiv | 会議の記載なし | https://arxiv.org/pdf/2608.24901 | 未確認（会議） |

確認しなかった候補の扱い:
- 「Hollinsworth ほか 2024」（情動の steering）は、検索で ICLR 2024 ではなく BlackboxNLP の workshop（"Language models linearly represent sentiment"）と判明したため、採録候補から外した。
- 「SADI（ICLR 2025）」は検索の要約に言及があったが、題名と Proceedings のページを確認できなかったため、一覧に入れず未確認とした。

## 6. 不足の理由（なぜ 20 本に届かないか）

- Proceedings の索引（2024、2025、2026）は件数が多く（2,260、3,703、5,351 件）、取得の 1 回の上限（約 10 万字）で打ち切られるため、全件を走査できなかった。
- OpenReview の検索 API は 400 を返し、論文の検索に使えなかった。
- ICLR 2026 Paper Explorer と Topic Explorer は動的生成で、論文の一覧を取得できなかった。
- Paper Copilot の `iclr2026.json` は 404 だった。
- 論文の PDF は本文を取得できなかった（要旨や題名は、Abstract ページで確認した）。
- 検索の結果は関連性の低いものが多く、分野の語で絞った検索では分野に合う採録論文が見つかりにくかった。

次の段階で、OpenReview の公開情報（venue、採否の欄）と Proceedings の索引の走査（ページ送り）を使えば、候補を増やせる見込みがある。その作業は、著者の確認を得てから行う（この作業では実施していない）。

## 7. 未確認の件数

- 採択区分（oral、spotlight、poster）: 9 件、全件未確認。
- 選んだ論文の本文と査読コメント: 9 件、本文は未読。
- 会議または採否を確認できなかった候補: 7 件。
- 不足: 11 本（目標の下限 20 本に対して 9 本）。2024 年は 4 本、2025 年は 3 本不足。
