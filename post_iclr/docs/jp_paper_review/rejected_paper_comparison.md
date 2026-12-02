# 不採録（撤回、不採録）論文との比較

作成日: 2026-11-17
対象: ICLR 2024〜2026 の不採録または撤回の投稿のうち、本論文（ICLR 2027 投稿、日本語版の凍結版 `1664d882…`）に近いもの
関連: `paper_selection_v2.md`（採録論文の選定）、`paper_fulltext_analysis.md`（採録論文の全文）
研究上の状態: 暫定改訂版完成・最終検証未了

## 0. 結論と限界（先に述べる）

- 不採録と判定できた論文は **5 本**（目標 5 本に一致）。ただし、**5 本とも本文も査読も読めていない**。比較は、題名、venue の表記、forum の情報にだけ基づく。
- 査読コメント（OpenReview）は取得できなかった。OpenReview の forum API は `openreview.net/challenge` へリダイレクトされ、forum 画面は bot 検証で止まった（`paper_selection_v2.md` の 6 節）。
- そのため、**「なぜ不採録になったか」「採録論文と何が違ったか」は、確認できていない**。本文で述べる「違い」は、題名と分野から立てた**確認すべき仮説**であり、結果ではない。
- 不採録と判定した根拠は、検索 API の venue 表記（"Withdrawn Submission"、または venueid が `Rejected_Submission`／`Rejected`）。venue が "Submitted to ICLR 20xx" で、venueid による判定がないものは、採否未確認として除いた。

## 1. 対象の一覧

| # | 題名 | 年（venue） | 不採録の種別 | forum | 本論文との近さ |
|---|---|---|---|---|---|
| R1 | Persona Vectors: Monitoring and Controlling Character Traits in Language Models | ICLR 2026（Submitted、venueid: Rejected_Submission） | 不採録 | 20DsUSauCj | 高（活性化による人格の監視と制御。PERSONA と同じ問い） |
| R2 | From Emergence to Control: Probing and Modulating Self-Reflection in Language Models | ICLR 2026（Submitted、venueid: Rejected） | 不採録 | 79uLTCNMpJ | 高（プロービング＋介入。本論文の設計と同じ型） |
| R3 | Emotional Framing as a Control Channel: Effects of Prompt Valence on LLM Performance | ICLR 2026 Conference Withdrawn Submission | 撤回 | vSbV01bdvf | 高（情動の価数。本論文と同じ情動の軸） |
| R4 | Feature-Based Analysis of Theory of Mind Representations in Neural Network Models | ICLR 2025 Conference Withdrawn Submission | 撤回 | cUeYEwc237 | 中（心の状態の表現を線形プローブで分析。交差デコードの型と近い） |
| R5 | Open Character Training | ICLR 2026（Submitted、venueid: Rejected_Submission） | 不採録 | X9MMGZdqmc | 中（人格の訓練。persona の周辺） |

参考（判定を置けない論文。除外した）:
- Latent Structure of Affective Representations in Large Language Models（forum pi9m9SZKtd）: ICLR 2026 "Submitted"、venueid での判定なし。採否未確認のため除く。題名は本論文の主題に最も近い。
- Valence Asymmetries In Language Models: Representation, Behaviour, And Self-Report（forum NZybxmI9Ek）: "ICLR 2027 Conference Submission"。本論文と同じ年の投稿で、主題（表現と自己報告の関係）が重なる可能性がある。ICLR 2027 の審査の結果は、この作業の時点で確認できない。2024〜2026 の比較対象には入れない。本論文の審査との関係は、著者の判断に委ねる。
- Epistemic Integrity in Large Language Models（forum KSPBh07jEO）: ICLR 2025 撤回。自己認識の周辺だが、題名のみ確認。R1〜R5 の代替候補。

## 2. 題名と venue の情報から言えること（確認済み）

| 観点 | 確認済みの事実 |
|---|---|
| 不採録の割合（同じ検索語で見つかった投稿の中） | 検索の範囲で、ICLR 2026 の人格、steering、自己反省の投稿のうち、不採録が 3 件（R1、R2、R5）、撤回が 1 件（Beyond Unified Directions）見つかった。採録の件数と母数が揃っていないため、割合は示せない |
| R1 と採録論文 PERSONA（P26-02）の関係 | 同じ問い（活性化ベクトルによる人格の制御）。PERSONA は採録、R1 は不採録。両者の違いは、本文を読んでいないため、確認できない |
| R2 と採録論文 P26-05、P26-01 の関係 | R2 は「プロービング＋介入」、P26-05 は「活性化への介入のフィードバック制御」、P26-01 は「情動の部分空間＋学習した介入」。R2 だけが自己反省を対象としている。違いの評価は未確認 |
| R3 と採録論文の関係 | 情動の価数を**プロンプトに入れる**効果（外部からの入力）。採録論文（P26-01）は、**内部表現**での情動の操作。測る対象が違う |
| R4 と採録論文の関係 | 心の理論の表現を線形プローブで分析（R4）。採録の P24-01 は、心理尺度での評価。P25-01 は自己予測。R4 だけが内部表現のプロービングを扱う |

## 3. 4 観点での比較（確認できた範囲）

本文と査読を読んでいないため、以下はすべて **確認が必要な仮説**。判定ではない。

### 3.1 新規性

- R1 は PERSONA（採録）と同じ技術的な型。新規性の差は、本文の比較節を読まないと判断できない（未確認）。
- R3 は、情動の価数を入力に与える実験。採録論文の P26-01 と比べ、内部表現を扱わない点が違う。新規性の差は、本文を読まないと判断できない。

### 3.2 技術的な妥当性

確認が必要な項目（仮説）:
- R2、R4 は線形プローブを使う。採録論文（P26-01、P26-03）と同様に、プローブの正しさ（ground truth の有無）の扱いが問題になりうる。本文が、どう扱ったかは未確認。
- R1、R5 は人格の評価を、採点器（LLM による採点）に頼る可能性がある。P26-02 は採点器の変更（対比プロンプトの生成器）の頑健性を確認していた。R1、R5 が同じ検証をしたかは未確認。

### 3.3 実験の説得力

- 採録論文は信頼区間や検定を付けるものが多い（P25-01、P26-02、P24-01）。不採録の 5 本で、区間や検定の有無は未確認。
- 本論文と同じ、交差デコードと統制の型を持つ R4 は、採録論文の P26-03 と比べ、正解のない読み出しの限界をどう扱ったかが、確認すべき点。

### 3.4 研究上の重要性

- R3（情動の価数の効果）と R4（心の理論の表現）は、分野の問いとしては重要。ただし、不採録の理由が重要性にあったか、方法にあったかは未確認。

## 4. 比較から分かる、確認すべき点（仮説。次の作業で確認する）

1. 不採録の理由が、査読コメントに書かれているか（OpenReview の公開データの取得が必要。取得方法は、bot 検証を通さない手段に限る）。
2. R1 と P26-02 の比較で、同じ実験（人格の評価、採点器、信頼区間）をしているか。
3. R2 と P26-05 の比較で、自己反省の評価に、ランダムな方向の統制があるか。
4. R4 と P26-03 の比較で、線形プローブの解釈の限界（正解なし）が、どう書かれているか。
5. Valence Asymmetries（ICLR 2027 投稿）と本論文の差。両者の主題の重なりを、著者が確認する。

## 5. 本論文への含意（事実に基づく範囲）

- 同じ主題（人格、情動、自己反省の制御）の投稿のうち、採録と不採録が両方ある。したがって、主題が近いことだけでは、採録の根拠にならない。本論文の差別化は、比較の設計と結論の範囲によって示す必要がある。この点は、`iclr_fit_report_v2.md` の 4 観点で扱う。
- 不採録の理由は未確認のため、本論文が避けるべき失敗の型を、ここから断定することはできない。

## 6. 未確認の項目（件数）

| 種類 | 件数 |
|---|---|
| 不採録 5 本の本文 | 5（全件未読） |
| 不採録 5 本の査読コメント | 5（全件未取得。bot 検証で停止） |
| 採否が判定できない参考論文（Latent Structure、Valence Asymmetries など） | 3 |
| 不採録の理由 | 5（全件未確認） |

## 7. 変更していないもの

- 原稿、査読ファイル、`results/`、計画ファイルは変更していない。
- OpenReview へのログイン、投稿、書き込みは行っていない。査読の取得は、bot 検証の画面で止まったため、行っていない（検証の回避は行っていない）。
