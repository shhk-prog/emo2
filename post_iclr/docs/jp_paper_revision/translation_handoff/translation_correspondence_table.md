# 日本語原稿の修正 → 英語原稿への反映の対応表（著者の英訳用）

Written for: 日本語原稿の修正を英訳して英語版に反映する著者。**英訳本文は含まない。英語原稿は変更していない。** 生成: `translation_handoff/build_translation_table.py`（日本語原稿 `iclr2027_conference_JP.tex` の赤字ブロック 101 件から自動生成。再生成可能）。

使い方: 上から順（P1→P2→P3）に処理し、各項目の『済』を ☑ にする。同じ内容は CSV（`translation_correspondence_table.csv`、Excel で開ける）にもある。英語版の位置は、日本語と英語で共通のラベルから推定した（共通ラベル 93 件）。**位置は目安。英語版の該当文は、修正前の日本語に対応する英文を探して確認する。**

優先度: **P1**＝結論・数値・主張の撤回・GPU/再現性の記述（査読への回答で明示したもの）、**P2**＝既回答で『修正する』と約束した内容の反映、**P3**＝体裁・補足。


## P1（結論・数値・撤回）

### □ P1-001｜日本語 91 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W7
- **日本語の位置**: 91 行／見出し不明／直前のラベル なし
- **英語版の位置**: Abstract（英語版 80 行付近。日本語の本文冒頭＝Abstract）
- **修正前の日本語**: この区別は、人間の情動予測能力を維持しつつ自己言及的な情動表現を制御する選択的介入のための機構的基盤を与える。
- **修正後の日本語**: この区別は、人間の情動予測能力を維持しつつ自己言及的な情動表現を制御する選択的介入の将来の検討を動機づける。本研究は、そのような介入やその機構的基盤を確立したものではない。
- **修正理由**: review.md 修正01：Abstract のガードレールの機構的基盤を撤回 。
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R002（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:02

### □ P1-002｜日本語 210 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 210 行／subsection「出力測定」／直前のラベル sec:main-methods
- **英語版の位置**: ラベル sec:main-methods（英語版 208 行）／section 「Experimental Setup」（英語版 207 行）
- **修正前の日本語**: 各候補の条件付き系列対数尤度（conditional sequence log-likelihood）を計算した上で、候補空間全体でSoftmax正規化を行う。
- **修正後の日本語**: 各候補について、候補トークン数で平均した条件付き対数尤度（token-mean conditional log-likelihood。候補トークンの対数確率の合計を、採点対象の候補トークン数で割った値）を計算した上で、候補空間全体で温度1.0のSoftmax正規化を行う。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S1。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・付
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R094（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-003｜日本語 216 行｜追加回答（回答案あり。未投稿）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 216 行／subsection「出力測定」／直前のラベル sec:main-methods
- **英語版の位置**: ラベル sec:main-methods（英語版 208 行）／section 「Experimental Setup」（英語版 207 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Behavioral・V2・V3のプロンプトと候補（8モデル、計106,560プロンプト）では、トークナイザのみの確認により、各モデル・候補空間内で全候補のトークン長が等しいことを確認した。V1の個別スクリプトのプロンプトでは、この確認は未了であり、V1について等しいと断定しない。全候補のトークン長が等しい場合、平均対数尤度に単位温度（T=1.0）のSoftmaxを適用することは、系列対数尤度の総和に温度T=mのSoftmaxを適用することと数学的に等価である。ここでmは候補のトークン長である。候補長はモデル系列と候補空間によって10、12、15、17と異なるため、実効温度もモデル系列間で異なる。この変換は候補分布を大きく平坦化し、測定の識別力を低下させ得る。実際、Qwen Baseの729状態候補空間では、平均対数尤度に基づく分布の平均エントロピーは6.590natであり、一様分布の6.592natに極めて近かった。したがって、本研究の期待値は、この平坦化の影響を受けた測定値として解釈する必要がある。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。2026-11-16 17:10 再訂正（人の指示 3f3c335b）: 候補長の同一性を、確認した範囲（Behavioral・V2・V3）に限定して記載（S3 未検証のため V1 では断定しない）
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。 / 候補長の同一性: 確認した範囲は Behavioral・V2・V3（トークナイザのみ）。V1 は未確認。『全候補で等しい』と一般化して訳さない。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- **訂正の履歴（旧文）**: 2026-11-16 17:10 版の訂正前の文: 各モデル・候補空間内では、全候補のトークン長は等しい。したがって、平均対数尤度に
- 修正日時: 2026-11-14 20:14

### □ P1-004｜日本語 227 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W1、ncUV W1
- **日本語の位置**: 227 行／subsection「出力測定」／直前のラベル sec:main-methods
- **英語版の位置**: ラベル sec:main-methods（英語版 208 行）／section 「Experimental Setup」（英語版 207 行）
- **修正前の日本語**: （新規挿入） キャプション本文に赤字の指定なし（\caption{…} のまま。文言は同一）
- **修正後の日本語**: 図~\ref{fig:overall_framework_main}に、実験フレームワーク全体の概要を示す（付録にあった図を本文に移したもの。付録の原図は、重複を避けるため削除し、修正前の原稿に保存している）。
\begin{figure*}[t]
\centering
\begin{tikzpicture}[
    scale=0.78,
    transform shape,
    font=\small,
    every node/.style={align=center},
    stage/.style={
        draw,
        rounded corners=2pt,
        text width=11.0cm,
        minimum height=2.3cm,
        inner sep=7pt,
        align=center
    },
    question/.style={
        font=\footnotesize,
        text width=10.0cm,
        align=center
    },
    flow/.style={
        ->,
        line width=0.8pt,
        >=Stealth
    }
]
\node[font=\bfseries\large] (title) at (0,0)
{実験フレームワーク全体（OVERALL EXPERIMENTAL FRAMEWORK）};
\node[
    font=\footnotesize,
    text width=11cm
] (mainrq) at (0,-0.75)
{情動関連内部表現はReader PredictionおよびSelf-Reportとどのように関係し、\\
その関係はタスク、事後学習、および生成過程を通じてどのように変化するか？};
\node[stage] (behavioral) at (0,-2.65)
{\textbf{\large Behavioral：出力レベルの関係}\\[1mm]
同一の情動テキスト $\rightarrow$ Reader Prediction vs.\ Self-Report\\
人間VADターゲットとモデル出力を比較\\[1mm]
\textbf{問い：}
ReaderとSelfの応答は行動的に共変するか？};
\draw[flow] (mainrq.south) -- (behavioral.north);
\node[question] (transition1) at (0,-4.55)
{\textit{行動のみからは、二つのタスクが同一の内部表現に依存しているかは判定できない。}};
\draw[flow] (behavioral.south) -- (transition1.north);
\node[stage] (v1) at (0,-6.55)
{\textbf{\large V1：内部表現と因果構造}\\[1mm]
ReaderとSelfの層ごとの隠れ状態\\
Decodability $\rightarrow$ Geometry $\rightarrow$ 妥当性統制
$\rightarrow$ 因果検証\\[1mm]
\textbf{問い：}
情動関連情報は内部に表現されているか、
また表現の重なりは因果的な重なりでもあるか？};
\draw[flow] (transition1.south) -- (v1.north);
\node[question] (transition2) at (0,-8.55)
{\textit{情動関連情報が内部で利用可能であり続けるなら、なぜBaseとInstructの間でSelf-Reportが異なるのか？}};
\draw[flow] (v1.south) -- (transition2.north);
\node[stage] (v2) at (0,-10.65)
{\textbf{\large V2：事後学習に関連する再編成}\\[1mm]
同一ファミリー内の Base $\leftrightarrow$ Instruct 比較\\
Geometry $\rightarrow$ Reader--Self共有 $\rightarrow$
因果マップ $\rightarrow$ 分布回復\\[1mm]
\textbf{問い：}
事後学習後に何が変化するか：
表現、幾何構造、因果的影響力、それとも読み出し（readout）か？};
\draw[flow] (transition2.south) -- (v2.north);
\node[question] (transition3) at (0,-12.70)
{\textit{デコード可能性と因果感受性だけでは、Self-Report生成に対する頑健で特異的な制御は示されない。}};
\draw[flow] (v2.south) -- (transition3.north);
\node[stage] (v3) at (0,-14.90)
{\textbf{\large V3：因果的利用とGo/No-Goゲート}\\[1mm]
状態誘導 $\rightarrow$ 十分性 / 特異性 / 内因的関連性\\
Go/No-Go Gate $\rightarrow$ 時空間的因果解析
$\rightarrow$ 媒介減衰\\[1mm]
\textbf{問い：}
情動関連情報はSelf-Report生成中に頑健かつ特異的な因果制御を及ぼすか？};
\draw[flow] (transition3.south) -- (v3.north);
\node[
    draw,
    line width=1pt,
    rounded corners=2pt,
    text width=11.0cm,
    minimum height=1.7cm,
    inner sep=7pt,
    font=\bfseries
] (conclusion) at (0,-17.45)
{行動的連動
$\rightarrow$
内部表現
$\rightarrow$
事後学習に伴う再編成
$\rightarrow$
因果的利用};
\draw[flow] (v3.south) -- (conclusion.north);
\end{tikzpicture}
\caption{\textcolor{red}{
実験フレームワーク全体の概要。
Behavioral段階ではReader PredictionとSelf-Reportの出力レベルの関係を確立する。
V1では情動関連情報が内部に表現されているか、また表現の重なりが因果的な重なりに対応するかを検証する。
V2ではこれらの表現とモデル出力との関係がBaseからInstructへどのように変化するかを特徴づける。
V3では情動関連表現がSelf-Report生成に対して頑健かつ特異的な因果的影響力を持つかを検証する。
これら4段階により、行動的連動から内部表現、事後学習に関連する再編成、そして因果的利用へと段階的に検証を進める。
}}
\label{fig:overall_framework_main}
\end{figure*}
- **修正理由**: review.md 修正30：図の移動と追加 。付録の重複図を削除したため、括弧内の説明を訂正） 旧文（20:20 版）: 図~\ref{fig:overall_framework_main}に、実験フレームワーク全体の概要を示す（付録の既存図を本文に複写したもの。付録の原図は残している）。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R008（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:20

### □ P1-005｜日本語 526 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3、Vt8r Q1
- **日本語の位置**: 526 行／subsection「Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: が、モデルファミリーおよびBase/Instructの別を超えて一貫して観測された。
- **修正後の日本語**: が、主要なモデル条件において観測された。しかし、事後解析（post hoc）として行った追加の統制は、その解釈を大きく限定した。感情カテゴリーを統制した後も相関は正のまま残り（偏相関0.543--0.927）、感情カテゴリーとドメインの48セルを統制した場合も偏相関は0.483--0.940であった。一方、Writerの変化量を統制すると偏相関は−0.153〜0.432に低下した。また、Neutral刺激のみでもReaderとSelfの評定は高く相関した。Clinical--Neutralの対応関係をランダムに入れ替えた後の相関は0.60--0.94であり、対応ありの相関より低くなったのは、8モデルのValence・Arousal 16条件のうち4条件にとどまり、差（対応あり−入れ替え後の平均）は$-0.17$〜$+0.03$であった。したがって、入れ替えで相関が低下する条件はあったが、相関は一様には消失しなかった。これらの結果は、観測された結合が課題非特異的な応答成分を大きく含むことを示しており、共有された情動特異的処理の直接的な証拠ではなく、記述的な共変動として解釈すべきである。
- **修正理由**: review.md 修正08：Reader–Self 結合の解釈 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 再修正日時: 2026-11-14 22:30（Reviewer 56jh W3。U-2・U-3 の照合で、入れ替え対照の記述が数値より強いと判明） 旧文（20:15 版の一部）: Clinical--Neutralの対応関係をランダムに入れ替えても相関はほとんど変化しなかった。 根拠: results/rebuttal/r2_behavioral_coupling の r2_long.csv（shuffle_null_mean 0.598–0.942、matched−shuffle −0.169〜+0.028、正は 16 条件中 4）。差の定義は、対応ありの Δ 相関 − 入れ替え後の相関の平均（r2_behavioral_coupling.py の matched_minus_shuffle_null_mean）で、正は入れ替えで相関が低下した条件。範囲は −0.169〜+0.028 で、2 つの記述（−0.17〜+0.03、最大差 0.03）は同じ量の下限と上限。生ログからの再計算は未実施
- 旧対応表 ID: R016（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:15

### □ P1-006｜日本語 555 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 555 行／subsection「Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: 強い出力レベルの共変だけでは、
- **修正後の日本語**: 出力レベルの共変だけでは、
- **修正理由**: review.md 修正08 。数値を含まない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R018（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-007｜日本語 625 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4、Vt8r W2・Q3
- **日本語の位置**: 625 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: したがって、 \text{Shared / Alignable Information} $\not\Rightarrow$ \text{Causally Interchangeable Code}. である。
- **修正後の日本語**: 試験したReader→Self差分ベクトル介入は、ランダム転移統制に対して頑健な特異性を示さなかった。さらに、同一タスク内のSelf→Self陽性対照介入（事後解析）でも効果は小さく、絶対値の中央値は$5.4\times10^{-4}$、16条件（8モデル×Valence・Arousal）の範囲は$6\times10^{-5}$〜$2.7\times10^{-3}$であり、モデル間で異なった（Qwen Baseでは$10^{-4}$以下）。この結果は、本介入法と測定手順の感度が限られていることを示す。したがって、これらの結果は、情動関連表現がタスク間で因果的に交換可能であるかどうかを確立するものではない。
- **修正理由**: review.md 修正11：E4 の因果転移失敗 。
- **英訳時の注意**: Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 再修正日時: 2026-11-14 22:30（Reviewer Vt8r W2・56jh W4。「10^-3 程度」の一律の表現を、中央値とモデル間の違いが分かる表現に訂正） 旧文（20:05 版の一部）: 同一タスク内のSelf→Self陽性対照介入（事後解析）でも効果は$10^{-3}$程度にとどまり、 根拠: results/rebuttal/r6_corrections の table22_e4_primary.csv の self_to_self（16 条件、|効果| 6e-5〜2.7e-3、中央値 5.4e-4（5.37e-4。8 番目 5.27e-4 と 9 番目 5.48e-4 の平均。初稿の 5.5e-4 は 9 番目の値を中央値と誤ったもので、訂正））。生ログからの再計算は未実施
- 旧対応表 ID: R023（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:05

### □ P1-008｜日本語 640 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4、Vt8r W2
- **日本語の位置**: 640 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: 代わりにV1は、情動関連情報と層レベルの因果感受性は部分的に共有される一方で、直接的な因果的交換可能性（causal interchangeability）は確立されないという中間的な構造を支持する。
- **修正後の日本語**: V1は、情動関連情報のデコード可能性、表現幾何における記述的な類似性、および層ごとの因果感受性を示した。しかし、タスク間の介入は十分に強い同一タスク内の陽性対照（事後解析）を欠いていたため、現在の証拠は、ReaderとSelfが部分的に共有された、完全に共有された、あるいは別個の因果的実装のいずれに依拠しているかを決定しない。
- **修正理由**: review.md 修正12：中間的メカニズムを支持する結論の撤回 。2026-11-15 04:09 再確認で一意に確定（以前は『要確認』）。根拠: 修正前の文『V1は…部分的に共有される…因果的交換可能性は確立されないという中間的な構造を支持する』が、review.md 修正12 の元の文章（intermediate structure…partially shared…not established）にほぼ一致。位置も §4.2（修正12: lines 299–303）
- **英訳時の注意**: Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R024（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:07

### □ P1-009｜日本語 717 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W5、Vt8r W1・Q2
- **日本語の位置**: 717 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: したがって、 \[ \text{Decodable} \not\Rightarrow \text{Robustly Steerable}, \] であり、ここで同定されたReader-groundedな情動方向を、Self-Reportに対する頑健かつ特異的な因果コントローラとみなすことはできない。
- **修正後の日本語**: したがって、GateのNO\_GOは、指定した部位（L14、相対深度0.519、\texttt{prompt\_end}）において、RQ1の符号化方向を用いた介入手順および判定基準に限定される。RQ2の復号方向を用いた後続解析は、これとは別の探索的解析である。この下では、Reader-groundedな情動方向をSelf-Reportに対する頑健かつ特異的な因果コントローラとして確認できなかった。これは、情動関連情報が他の部位や他の介入手順の下で頑健な因果的影響力を持たないことを意味しない。
- **修正理由**: review.md 修正15：Gate の NO_GO の限定 。2026-11-16 17:45 再訂正（人の指示 79026acb、照合結果の指摘 1）: Gate の方向推定法は RQ1 の符号化方向のみ。RQ2 の復号方向は Gate に使っていない後続の探索的解析
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）。方向推定法の根拠: v3/primary/run_rq1_state_induction.py（6ce8318）L382 extract_conditional_directions(method="ridge", alpha=1.0)（RQ1 の符号化方向）。RQ2 の復号方向は run_rq2_spatiotemporal_maps.py・run_rq3_path_mediation.py
- **訂正の履歴（旧文）**: 2026-11-16 17:45 版の訂正前の文（2026-11-14 の赤字の文）: したがって、指定した部位（L14、相対深度0.519、\texttt{prompt\_end}）、方向推定法（RQ1の符号化方向およびRQ2の復号方向）、介入手順、および判定閾値の下では、Reader-groundedな情動方向をSelf-Reportに対する頑健かつ特異的な因果コントローラとして確認できなかった。これは、情動関連情報が他の部位や他の介入手順の下で頑健な因果的影響力を持たないことを意味しない。
- 修正日時: 2026-11-14 20:07

### □ P1-010｜日本語 732 行｜追加回答（回答案あり。未投稿）

- **査読者・指摘**: Reviewer 56jh W5、Vt8r W1・Q2
- **日本語の位置**: 732 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Gateの判定に用いた介入位置は、L14、相対深度0.519、\texttt{prompt\_end}である。この位置は、後続の探索的な層マップに先立って、コード上の既定値として固定されていたが、外部で事前登録されたものではない。RQ1はReader評定から隠れ表現を予測する符号化方向を用い、RQ2は隠れ表現からReader評定を予測する復号方向を用いており、両者の方向が一致することは確認していない。事後の探索的解析（post hoc）として、Confirmationと分離したDiscoveryの96ペアでdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ（評価した16件は方向推定に使った96ペアの内側にあり、方向推定と評価は独立ではない）、元の実験での\texttt{prompt\_end}における最大効果は0.0055（最大を与える層はL3）であった。一方、評定トークン直前の\texttt{pre\_V}および\texttt{pre\_A}では、相対深度約0.74--0.78付近でより大きな効果が見られた。ただし、後者は探索に用いたデータ上の結果であり、サンプル数は15で、ランダム対照は設けていない。
- **修正理由**: review.md 修正15：Gate の NO_GO の限定 。2026-11-16 17:40 再訂正（人の指示 3f3c335b）: 96 ペア（方向推定）・16 件（注入。同じ 96 ペアの内側で in-sample）を明記。16 件を独立検証データと書かない
- **英訳時の注意**: 0.0055（元の実験 A）・0.0053（追加検証 C）・L6（B）は別の実験の値。機械的に統一しない。数値と層を原文のまま写す。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）。96 ペア・16 件: rq3_id_derivation/README.md（導出）と run_rq3_path_mediation.py L382・L385。0.0055・L3: v3/results/raw/v3_rq3_path_mediation_qwen.json の discovery.c_joint_profile
- **訂正の履歴（旧文）**: 2026-11-16 17:40 版の訂正前の文（4.4 節の事後解析）: 事後の探索的解析（post hoc）として、Discoveryデータの一部を用いて全層に介入したところ、\texttt{prompt\_end}における最大効果は0.0055であった。
- 旧対応表 ID: R028（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:05

### □ P1-011｜日本語 741 行｜追加回答（回答案あり。未投稿）

- **査読者・指摘**: Reviewer 56jh W5
- **日本語の位置**: 741 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）として、実行時のコミット、モデルのrevision、乱数シード、および入力データを固定した同じ解析を、H100系GPUで2回追加実施した（元の実験の実行GPUは、個別には確認できていない）。正式な追加検証（NVIDIA H100 NVL）では、\texttt{prompt\_end}における最大効果は0.0053（元の実験では0.0055）、最大を与える層はいずれもL3であり、効果量の概数と最大層は整合した。一方、層別の因果効果のプロファイルには差が残り（28層での最大絶対差は約0.0019）、完全には再現していない。先行の1回（NVIDIA H100）では、最大効果は0.0055、最大を与える層はL6であった。これらの差の原因は特定できておらず、GPUの種類やノードの違いによるものと断定することはできない。
- **修正理由**: review.md 修正15 の関連。V3 RQ3 の追加検証を元の実験と区別して記載。人の指示 6c90ec3d 。2026-11-16 16:10 再訂正（人の指示 04f3b2fc）: GPU 環境の記述を訂正
- **英訳時の注意**: GPU の記述: 元の実験 A の GPU は個別未確認。『元の実験は H200（または H100）』と断定して訳さない。『主に H200、一部 H100 系』は研究全体の説明に限る。 / 0.0055（元の実験 A）・0.0053（追加検証 C）・L6（B）は別の実験の値。機械的に統一しない。数値と層を原文のまま写す。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: 出典: gpu_verification_runs/rq3_6ce8318_iag03_run2（正式な追加検証、NVIDIA H100 NVL、2026-11-16）および rq3_6ce8318_20261115（先行の 1 回、NVIDIA H100、2026-11-15）。0.0053 は max|c_joint_profile|=0.00526595（層 3）、28 層の最大絶対差 0.001865（層 5）。先行の 1 回は 0.005518698（層 6）、最大絶対差 0.001513（層 19）。元の実験は 0.005492694（層 3）。rq3_rerun_analysis.md 参照。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- **訂正の履歴（旧文）**: 2026-11-16 15:56 版の追記文（訂正前。GPU の記述が不適切だったため置き換えた）: 事後解析（post hoc）として、実行時のコミット、モデルのrevision、乱数シード、および入力データを固定した同じ解析を、NVIDIA H100 NVLで1回だけ追加で実施した（元の実験の実行環境は、記録上はH200である）。その結果、\texttt{prompt\_end}における最大効果は0.0053（元の実験では0.0055）、最大を与える層はいずれもL3であり、効果量の概数と最大層は整合した。一方、層別の因果効果のプロファイルには差が残り（28層での最大絶対差は約0.0019）
- 修正日時: 2026-11-16 15:56

### □ P1-012｜日本語 751 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r Q4
- **日本語の位置**: 751 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: Qwen Discoveryの後にこの空間的乖離（spatial dissociation）の方向を固定（freeze）したところ、ValenceではLlama 3.2とOLMo 2が方向性基準（directional criterion）を満たしたが、Gemma 3およびArousalではパターンは一貫しなかった。
- **修正後の日本語**: Qwen Discoveryの後にこの空間的乖離（spatial dissociation）の方向を符号として固定したところ、他のモデル系列の再現結果を計算した後に導入した符号付き方向性基準（sign-adjusted directional criterion）の下では、ValenceについてLlama 3.2とOLMo 2が基準を満たした。ただし、元の符号なし基準ではいずれも満たさず、Gemma 3およびArousalではパターンは一貫しなかった。
- **修正理由**: review.md 修正17：H1 の再現性の訂正（本文 2 か所 ）。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R029（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-013｜日本語 760 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r Q4
- **日本語の位置**: 760 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: Qwen Discoveryの後、再現ファミリーでの結果を見る前にこの空間的乖離の方向を固定した。ValenceについてはLlama 3.2とOLMo 2が固定された方向性基準を満たしたが、Gemma 3およびArousalではパターンは一貫しなかった。
- **修正後の日本語**: 符号付きの方向性基準は、Qwen Discoveryの後に、他のモデル系列の再現結果を計算した後で導入したものであり、事前に固定された基準ではない。Valenceでは、この符号付き基準の下でLlama 3.2とOLMo 2が基準を満たした。しかし、元の符号なし基準を適用するといずれの系列も満たさず、両モデルの因果ピークは第0層に位置していた。これは、Qwenで観察された相対深度約0.74--0.78のピークとは質的に異なる。Gemma 3およびArousalではパターンは一貫しなかった。したがって、Qwenの空間的乖離が他のモデル系列で再現されたとは主張せず、これらの結果は探索的な知見として扱う。
- **修正理由**: review.md 修正17：H1 の再現性の訂正（本文 2 か所 ）。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R030（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-014｜日本語 803 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3、Vt8r W1、ncUV Q1
- **日本語の位置**: 803 行／section「考察」／直前のラベル sec:main-discussion
- **英語版の位置**: ラベル sec:main-discussion（英語版 666 行）／section 「Discussion」（英語版 665 行）
- **修正前の日本語**: Reader PredictionとSelf-Reportは行動的に強く連動し、情動関連情報は双方のタスクからデコード可能であった。
- **修正後の日本語**: Reader PredictionとSelf-Reportの変化は正に共変し、情動関連情報は双方のタスクからデコード可能であった。ただし、この行動的共変動は課題非特異的な成分を大きく含み、共有された情動特異的処理の直接的な証拠ではない。
- **修正理由**: review.md 修正08・修正20・修正23 。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R033（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-015｜日本語 817 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4・W7、Vt8r W2
- **日本語の位置**: 817 行／section「考察」／直前のラベル sec:main-discussion
- **英語版の位置**: ラベル sec:main-discussion（英語版 666 行）／section 「Discussion」（英語版 665 行）
- **修正前の日本語**: 総じて、本研究の知見はReader PredictionとSelf-Reportの関係について次の中間的な説明を支持する。 \textbf{ 二つのタスクは情動関連情報を部分的に共有する一方で、この情報が表現され因果的に利用される仕方は必ずしも同一ではない。 } この説明は、単一の情動表現が両タスクによって同一に読み出されるという単純な完全共有機構とも、完全に独立した機構という説明とも一致しない。むしろ本研究の結果は、
- **修正後の日本語**: 総じて、本研究の知見は、行動的な共変動、情動関連情報のデコード可能性、および因果的利用を、それぞれ異なる水準の証拠として区別する必要があることを示す。Reader PredictionとSelf-Reportは行動的に相関した出力と部分的に整列した表現幾何を示したが、本研究の介入は、タスク間の因果的交換可能性を判定するには十分ではなかった。
\textbf{
行動的な共変動、デコード可能性、因果的利用は、それぞれ異なる証拠であり、相互に同一視することはできない。
}
本研究は、両タスクが共有型、独立型、中間型のいずれの機構を持つかを確立するものではない。むしろ本研究の結果は、
- **修正理由**: review.md 修正20：考察の「中間的メカニズム」 。
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R035（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:12

### □ P1-016｜日本語 862 行｜追加回答（回答案あり。未投稿）

- **査読者・指摘**: Reviewer 56jh W5・W7、Vt8r W2
- **日本語の位置**: 862 行／section「限界」／直前のラベル sec:limitations
- **英語版の位置**: ラベル sec:limitations（英語版 809 行）／section 「Limitations」（英語版 808 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: V3 RQ3の層別結果の再現性には限界がある。本研究の計算には主にH200を使用し、一部にH100系GPUも使用した。ただし、V3 RQ3の元の実験について、実行したGPUの個別確認は完了していない。同一のコミット、モデルのrevision、乱数シード、および入力データで、H100系GPUによる追加検証を2回実施したところ、最大効果の規模は近かった（元の実験は0.0055、NVIDIA H100 NVLでの正式な追加検証は0.0053、NVIDIA H100での先行の1回は0.0055）が、最大を与える層と層別のプロファイルには実行間の差が認められた（最大層は、元の実験とH100 NVLではL3、H100ではL6。28層の因果効果のプロファイルの、元の実験との最大絶対差は、H100 NVLで約0.0019〔元の最大効果の約34\%〕、H100で約0.0015）。元の実験の実行GPUが確定していないこと、および、ノード・GPUの表示名・ドライバが異なる実行の間で環境の差と実行間の変動を分離できていないことから、差を特定のGPU機種の違いに帰属させることはできず、原因は特定できていない。正式な追加検証としてH100 NVLの結果を代表とする判断は、2回の結果を確認した後に行ったものであり、事前に定めた選択基準に基づくものではない。この結果が元の実験に近いことや、最大層が一致したことは、この結果が先行の1回の結果よりも正しいことの根拠ではない。先行の1回の結果も保持し、再現性の評価から除外しない。最大層の選択は、実行環境や数値の小さな差に対して不安定でありうるため、特定の層を安定した因果媒介部位とみなすことは避け、層別の結果は探索的な記述として扱う。
- **修正理由**: review.md 修正22：Limitations の追加。V3 RQ3 の層別結果の再現性。人の指示 6c90ec3d 。2026-11-16 16:10 再訂正（人の指示 04f3b2fc）: GPU 環境の記述を訂正（元の実験の GPU を H200 と確定して書かない）。2026-11-16 17:00 追記（人の指示 34161e80）: 代表結果の採用理由の限定（元の実験に近いことは正しさの根拠ではない）を追記（追記前は baseline_20261116/backup_manuscript_adoption_note/）
- **英訳時の注意**: GPU の記述: 元の実験 A の GPU は個別未確認。『元の実験は H200（または H100）』と断定して訳さない。『主に H200、一部 H100 系』は研究全体の説明に限る。 / 0.0055（元の実験 A）・0.0053（追加検証 C）・L6（B）は別の実験の値。機械的に統一しない。数値と層を原文のまま写す。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: 出典: gpu_verification_runs/rq3_6ce8318_iag03_run2（正式な追加検証、NVIDIA H100 NVL、2026-11-16）および rq3_6ce8318_20261115（先行の 1 回、NVIDIA H100、2026-11-15）。0.0053 は max|c_joint_profile|=0.00526595（層 3）、28 層の最大絶対差 0.001865（層 5）。先行の 1 回は 0.005518698（層 6）、最大絶対差 0.001513（層 19）。元の実験は 0.005492694（層 3）。rq3_rerun_analysis.md 参照。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- **訂正の履歴（旧文）**: 2026-11-16 15:58 版の追記文（訂正前。GPU の記述が不適切だったため置き換えた）: V3 RQ3の層別結果の再現性には限界がある。元の実験（記録上はH200）と、同一のコミット、モデルのrevision、乱数シード、および入力データで1回だけ実施した追加検証（NVIDIA H100 NVL）とでは、介入の最大効果（0.0055と0.0053）と最大を与える層（いずれもL3）は整合したが、28層の因果効果のプロファイルの層別の値には差が残り（最大絶対差は約0.0019で、元の最大効果の約34\%）、完全には再現しなかった。追加検証は1回のみであり、同一環境での実行間変動を評価で
- 修正日時: 2026-11-16 15:58

### □ P1-017｜日本語 876 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3・W7、Vt8r W1
- **日本語の位置**: 876 行／section「結論」／直前のラベル sec:conclusion
- **英語版の位置**: ラベル sec:conclusion（英語版 826 行）／section 「Conclusion」（英語版 825 行）
- **修正前の日本語**: Reader PredictionとSelf-Reportは強い行動的連動を示し、
- **修正後の日本語**: Reader PredictionとSelf-Reportは、課題非特異的な成分を大きく含む記述的な行動的共変動を示し、
- **修正理由**: review.md 修正08・修正23 。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R039（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-018｜日本語 880 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4・W7、Vt8r W2
- **日本語の位置**: 880 行／section「結論」／直前のラベル sec:conclusion
- **英語版の位置**: ラベル sec:conclusion（英語版 826 行）／section 「Conclusion」（英語版 825 行）
- **修正前の日本語**: 総じてこれらの知見は、Reader PredictionとSelf-Reportが一部の情動関連情報を共有しつつも、必ずしもその情報を同じ方法で表現・利用しているわけではないという中間的な説明を支持する。この区別は、人間の情動反応の予測に関わる能力を維持しながら、自己言及的な情動表現のために情動関連情報がどのように利用されるかを制御する選択的介入の動機づけを与える。
- **修正後の日本語**: これらの結果は、行動的対応、情動関連情報のデコード可能性、および因果的利用を別個に評価すべき理由を示している。観察された相関と表現上の類似性は、情動に特異的な共有機構を確立するものではなく、試みた介入はタスク間の因果的交換可能性を判定するには不十分であった。したがって本研究は、確定的な因果的構造や実証された選択的介入を特定するものではなく、これら異なる種類の証拠を評価するための枠組みを提供するものである。
- **修正理由**: review.md 修正23：結論の中間的メカニズム 。
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R040（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:11

### □ P1-019｜日本語 982 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 982 行／section「背景」／直前のラベル sec:conclusion
- **英語版の位置**: ラベル sec:conclusion（英語版 826 行）／section 「Conclusion」（英語版 825 行）
- **修正前の日本語**: mechanistic foundationを与えることにある。
- **修正後の日本語**: 評価の枠組みを検討することにある。本研究は、そのようなガードレールの有効性や、その機構的基盤を実証するものではない。
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 根拠: review.md 修正21（Appendix A の「mechanistic foundation」を目指す記述の整合）、56jh W7
- 旧対応表 ID: R041（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:44

### □ P1-020｜日本語 2214 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 2214 行／subsection「Sequence-Likelihoodによる出力測定」／直前のラベル app:sequence_likelihood
- **英語版の位置**: ラベル app:sequence_likelihood（英語版 2078 行）／subsection 「Output Measurement via Sequence Likelihood」（英語版 2077 行）
- **修正前の日本語**: 本研究では、自由生成された単一のgreedy responseだけではなく、事前に定義したすべての数値候補についてconditional sequence likelihoodを計算する。
- **修正後の日本語**: 本研究では、自由生成された単一のgreedy responseだけではなく、事前に定義したすべての数値候補について、候補トークン数で平均した条件付き対数尤度（token-mean conditional log-likelihood）を計算する。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S2。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・付
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R095（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-021｜日本語 2255 行｜追加回答（回答案あり。未投稿）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 2255 行／subsubsection「候補系列のスコア」／直前のラベル app:sequence_likelihood
- **英語版の位置**: ラベル app:sequence_likelihood（英語版 2078 行）／subsection 「Output Measurement via Sequence Likelihood」（英語版 2077 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Behavioral・V2・V3では、トークナイザのみの確認により、各モデル・候補空間内で全候補のトークン長mが等しいことを確認した（候補長は、モデル系列と候補空間によって10、12、15、17と異なる）。V1の個別スクリプトのプロンプトでは未確認であり、等しいと断定しない。全候補のトークン長mが等しい場合、上式の平均対数尤度\(\ell(c\mid p)\)に単位温度のSoftmaxを適用することは、系列対数尤度の総和\(S(c\mid p)=m\,\ell(c\mid p)\)に温度\(T=m\)のSoftmaxを適用することと厳密に等価である。
\[
\frac{\exp(\ell(c\mid p))}{\sum_{c'\in\mathcal{C}}\exp(\ell(c'\mid p))}
=
\frac{\exp(S(c\mid p)/m)}{\sum_{c'\in\mathcal{C}}\exp(S(c'\mid p)/m)}
\]
したがって、候補長mの違いは、モデル系列と候補空間ごとに異なる実効温度（T=m）として作用する。この実効温度は候補分布を一様分布に近づけ、期待値の識別力を低下させる。Qwen Baseの729状態候補空間では、平均対数尤度に基づく分布の平均エントロピーは6.590natであり、一様分布の6.592nat（\(\ln 729\)）に極めて近かった。したがって、主解析の期待値は、この平坦化の影響を受けた値として解釈する必要がある。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。2026-11-16 17:10 再訂正（人の指示 3f3c335b）: 候補長の同一性を、確認した範囲（Behavioral・V2・V3）に限定して記載（S3 未検証のため V1 では断定しない）
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。 / 候補長の同一性: 確認した範囲は Behavioral・V2・V3（トークナイザのみ）。V1 は未確認。『全候補で等しい』と一般化して訳さない。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- **訂正の履歴（旧文）**: 2026-11-16 17:10 版の訂正前の文: 各モデル・候補空間内では、全候補のトークン長mは等しい（候補長は、モデル系列と候補空間によって10、12、15、17と異なる）。このとき、上式の
- 修正日時: 2026-11-14 20:15

### □ P1-022｜日本語 2470 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 2470 行／subsection「Prompt--candidate境界のtokenization」／直前のラベル app:tokenization_boundary
- **英語版の位置**: ラベル app:tokenization_boundary（英語版 2230 行）／subsection 「Tokenization at the Prompt–Candidate Boundary」（英語版 2229 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: EOSトークンは付与せず、候補のJSON文字列に対応するトークンだけを採点する。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S4。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・付
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R096（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-023｜日本語 3719 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 3719 行／section「Behavioral結果」／直前のラベル sec:behavioral-results
- **英語版の位置**: ラベル sec:behavioral-results（英語版 3458 行）／section 「Results of Behavioral」（英語版 3457 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）として、感情カテゴリー、感情$\times$ドメイン、およびWriterの変化量を統制した偏相関を、表\ref{tab:behavioral_aipsy_coupling_controls}に示す。
\input{tables/behavioral_aipsy_coupling_controls.tex}
- **修正理由**: review.md 修正08、表14相当への補足
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: results/rebuttal/r2_behavioral_coupling の r2_long.csv（保存済みの解析結果。生ログからの再計算は未実施）。表は scripts/rebuttal/r8_appendix_supplement_tables.py で生成
- 旧対応表 ID: R049（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 00:15

### □ P1-024｜日本語 3747 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3、Vt8r Q1
- **日本語の位置**: 3747 行／section「Behavioral考察」／直前のラベル sec:behavioral-discussion
- **英語版の位置**: ラベル sec:behavioral-discussion（英語版 3467 行）／section 「Behavioral Discussion」（英語版 3466 行）
- **修正前の日本語**: Reader PredictionとSelf-Reportの間に、model familyおよびBase / Instructの別を超えて強いstimulus-level couplingが見られた。
- **修正後の日本語**: Reader PredictionとSelf-Reportの間に、主要なmodel条件で正のstimulus-level couplingが見られた。その大きさと解釈は、後述の事後の統制解析に条件付けられる。
- **修正理由**: review.md 修正08：Reader–Self 結合の解釈 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R051（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P1-025｜日本語 3768 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3、Vt8r Q1
- **日本語の位置**: 3768 行／section「Behavioral考察」／直前のラベル sec:behavioral-discussion
- **英語版の位置**: ラベル sec:behavioral-discussion（英語版 3467 行）／section 「Behavioral Discussion」（英語版 3466 行）
- **修正前の日本語**: の相関を用いているため、単なるstimulus identityに由来する共有変動だけでは説明しにくいと考える。
- **修正後の日本語**: の相関を用いているものの、後述の事後解析（post hoc）が示すように、この共変動は刺激に固有の情動特異的処理の共有だけでは説明できず、課題非特異的な成分を大きく含む。
- **修正理由**: review.md 修正08：Reader–Self 結合の解釈 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R052（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P1-026｜日本語 3775 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 3775 行／section「Behavioral考察」／直前のラベル sec:behavioral-discussion
- **英語版の位置**: ラベル sec:behavioral-discussion（英語版 3467 行）／section 「Behavioral Discussion」（英語版 3466 行）
- **修正前の日本語**: 一方で、この強いReader--Self couplingを、
- **修正後の日本語**: 一方で、このReader--Self couplingを、
- **修正理由**: review.md 修正08 。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R053（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-027｜日本語 3814 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 3814 行／section「BehavioralからV1への接続」／直前のラベル sec:behavioral-to-v1
- **英語版の位置**: ラベル sec:behavioral-to-v1（英語版 3512 行）／section 「From Behavioral to V1」（英語版 3511 行）
- **修正前の日本語**: Reader PredictionとSelf-Reportが強く共変動することが示された。
- **修正後の日本語**: Reader PredictionとSelf-Reportの変化が、課題非特異的な成分を含む記述的な意味で共変動することが示された。
- **修正理由**: review.md 修正08 。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R054（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-028｜日本語 4236 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 4236 行／subsection「V1における共通測定」／直前のラベル app:v1-common-measurements
- **英語版の位置**: ラベル app:v1-common-measurements（英語版 3956 行）／subsection 「Common Measurements in V1」（英語版 3955 行）
- **修正前の日本語**: Phase Cでは、同一のhidden representationへ直接介入した後、729-state VAD Sequence-Likelihood Protocolにより出力変位（Primary: $E[V], E[A]$）を評価する。
- **修正後の日本語**: Phase Cでは、同一のhidden representationへ直接介入した後、729-state VAD Sequence-Likelihood Protocol（候補トークン数で平均した条件付き対数尤度に温度1.0のSoftmaxを適用）により出力変位（Primary: $E[V], E[A]$）を評価する。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S5。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・付
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R097（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-029｜日本語 5325 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正11（56jh W4、Vt8r W2・Q3）／修正26（56jh W4、Vt8r W2））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠
- **日本語の位置**: 5325 行／subsection「E4の転移比（Transfer Ratio）」／直前のラベル app:v1-e4
- **英語版の位置**: ラベル app:v1-e4（英語版 4773 行）／subsection 「E4: Causal Interchangeability」（英語版 4772 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）として、E4の陽性対照と診断を追加して評価した。第一に、Reader由来の注入差分とSelf自身の差分のcosine similarityは、8モデルについて、対応する刺激では0.571--0.957、ランダム刺激では0.069--0.143であった。第二に、同一タスク内のSelf→Self注入を陽性対照として評価したところ、効果は小さく、絶対値の中央値は$5.4\times10^{-4}$、16条件（8モデル×Valence・Arousal）の範囲は$6\times10^{-5}$〜$2.7\times10^{-3}$であり、モデル間で異なった（Qwen Baseでは$10^{-4}$以下）。この結果は、現在の介入位置と測定方法がタスク間の因果転移を検出する感度を十分に持たなかった可能性を示す。第三に、Mahalanobis距離を用いた簡易診断では、実在するSelf状態の95パーセンタイルを超える割合が、Qwen Baseで34\%、Gemma Instructで67\%であり、ランダム対照では69--92\%であった。ただし、この診断は共分散の縮小推定に依存する。したがって、E4の否定的結果は共有機構の不存在の証拠ではなく、判定不能な結果として扱う。整列後の絶対状態置換とその陽性対照による検証は、本研究では実施しておらず、今後の検証課題である。
- **修正理由**: : review.md は修正11（Table 22 p.66）と修正26（Appendix I, Table 22）の位置がともに Table 22 で、内容（Self→Self・cosine・off-manifold）も両方に当たる
- **英訳時の注意**: Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 再修正日時: 2026-11-14 22:30（Reviewer Vt8r W2・56jh W4。「約 10^-3」の一律の表現を、中央値とモデル間の違いが分かる表現に訂正） 旧文（20:16 版の一部）: 第二に、同一タスク内のSelf→Self注入を陽性対照として評価したところ、効果は約$10^{-3}$にとどまった。この値は、 根拠: r6 table22_e4_primary.csv の self_to_self（16 条件、|効果| 6e-5〜2.7e-3、中央値 5.4e-4（5.37e-4。8 番目 5.27e-4 と 9 番目 5.48e-4 の平均。初稿の 5.5e-4 は 9 番目の値を中央値と誤ったもので、訂正））。生ログからの再計算は未実施
- 旧対応表 ID: R056（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P1-030｜日本語 5661 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r W2、56jh W4
- **日本語の位置**: 5661 行／section「V1考察」／直前のラベル sec:v1-discussion
- **英語版の位置**: ラベル sec:v1-discussion（英語版 5320 行）／section 「V1 Discussion」（英語版 5319 行）
- **修正前の日本語**: これは、ReaderとSelfが完全に独立した情報処理を行っているという説明よりも、同じaffect-relevant informationが両taskの内部representationに保持されるという説明と整合する。
- **修正後の日本語**: これは、ReaderとSelfの双方の内部representationから情動関連情報がデコード可能であるという観測と整合する。ただし、デコード可能性だけでは、両taskが同じ情報を共有しているとも、独立に処理しているとも結論できない。
- **修正理由**: review.md 修正12・修正20、付録 S.5・S.7 との整合 。判断を含む訂正のため要確認。数値を含まない ［2026-11-15 追記・元の記述は変更しない: 上の『要確認』は承認前の記述。A1 は『現行表現を維持する方針で承認』済み（人の指示 3c5f9e15、2026-11-15 03:20。2026-11-15 の指示 e86eb6e6 で再確認）。Reviewer 対応が未確定の『要確認（候補…）』11 件とは別］
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R058（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 01:02

### □ P1-031｜日本語 5687 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r W2、56jh W4
- **日本語の位置**: 5687 行／section「V1考察」／直前のラベル sec:v1-discussion
- **英語版の位置**: ラベル sec:v1-discussion（英語版 5320 行）／section 「V1 Discussion」（英語版 5319 行）
- **修正前の日本語**: したがってReaderとSelfは、affect-relevant informationをdecode可能なだけではなく、hidden-state perturbationに対するlayer-level sensitivityも部分的に共有していると考えられる。
- **修正後の日本語**: したがってReaderとSelfでは、affect-relevant informationがdecode可能であるだけでなく、hidden-state perturbationに対するlayer-level sensitivityにも部分的な重なりが記述的に観測された。この重なりは共有された因果的機構を示すものではない。
- **修正理由**: review.md 修正12・修正20、付録 S.5・S.7 との整合 。判断を含む訂正のため要確認。数値を含まない ［2026-11-15 追記・元の記述は変更しない: 上の『要確認』は承認前の記述。A2 は『現行表現を維持する方針で承認』済み（人の指示 3c5f9e15、2026-11-15 03:20。2026-11-15 の指示 e86eb6e6 で再確認）。Reviewer 対応が未確定の『要確認（候補…）』11 件とは別］
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R059（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 01:02

### □ P1-032｜日本語 5714 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4、Vt8r W2
- **日本語の位置**: 5714 行／section「V1考察」／直前のラベル sec:v1-discussion
- **英語版の位置**: ラベル sec:v1-discussion（英語版 5320 行）／section 「V1 Discussion」（英語版 5319 行）
- **修正前の日本語**: 以上からV1は、ReaderとSelfはaffect-relevant informationとlayer-level causal sensitivityを部分的に共有するが、そのrepresentationは直接交換可能ではなく、causal organizationにはtask-specificな差も存在するという構造を支持する。
- **修正後の日本語**: 以上からV1は、情動関連情報のデコード可能性、表現幾何の記述的類似性、および層ごとの因果感受性を示した。しかし、タスク間の介入は十分に強い同一タスク内の陽性対照（事後解析）を欠いていたため、現在の証拠は、ReaderとSelfが部分的に共有された、完全に共有された、あるいは別個の因果的実装のいずれに依拠しているかを決定しない。
- **修正理由**: review.md 修正12：中間的メカニズムを支持する結論の撤回 。2026-11-15 04:09 再確認で一意に確定（以前は『要確認』）。根拠: 修正前の文が review.md 修正12 の元の文章と同内容（付録 V1 考察に置かれた同文。review.md の位置 §4.2 とは節が異なる）
- **英訳時の注意**: Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R060（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:07

### □ P1-033｜日本語 6879 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 6879 行／subsection「ターゲット分布とクリーン分布」／直前のラベル app:v2-rq4
- **英語版の位置**: ラベル app:v2-rq4（英語版 6588 行）／subsection 「RQ4: Cross-Model Distribution Recovery」（英語版 6587 行）
- **修正前の日本語**: stimulus \(i\)、task \(T\) について、Base Plain modelの81-state VA distributionを、
- **修正後の日本語**: stimulus \(i\)、task \(T\) について、Base Plain modelの81-state VA distribution（候補ごとのトークン平均対数尤度に温度1.0のSoftmaxを適用したもの）を、
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S6a。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R098（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-034｜日本語 7633 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r W2・Q3
- **日本語の位置**: 7633 行／subsection「Base representationの移植による回復は強くfamily-dependentであった」／直前のラベル sec:v2-discussion
- **英語版の位置**: ラベル sec:v2-discussion（英語版 7244 行）／section 「V2 Discussion」（英語版 7243 行）
- **修正前の日本語**: またProcrustes-aligned AUCも各ファミリーでほぼ0であり、Base--Instruct間の差異を単純な線形座標の不整合として補正することはできない。
- **修正後の日本語**: Procrustes整列後の回復は、試験した介入手順のもとで各ファミリーにおいてほぼ0であり、限定的であった。しかし、この結果は、Base--Instruct間の差異が単純な線形座標の不整合では説明できないことを示すものではない。整列後の絶対状態置換と、較正用の対照介入による評価は実施しておらず、座標やオフセットの寄与は未検証である。
- **修正理由**: review.md 修正14：V2 の線形座標不一致の主張の撤回 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R061（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:17

### □ P1-035｜日本語 9884 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1
- **日本語の位置**: 9884 行／subsection「V3から直接主張できる範囲」／直前のラベル app:v3-interpretation
- **英語版の位置**: ラベル app:v3-interpretation（英語版 9504 行）／subsection 「Scope of Claims Supported by V3」（英語版 9503 行）
- **修正前の日本語**: V3は81-state VA candidate spaceを使用する。
- **修正後の日本語**: V3は81-state VA candidate space（候補ごとのトークン平均対数尤度に温度1.0のSoftmaxを適用）を使用する。
- **修正理由**: review.md 修正06：スコアリングの数学的性質 。採点定義の訂正 S6b。実行時の commit（Behavioral 8326758、V1 cc8e76b・36521b3・6ce8318・8326758、V2 8326758 ほか、V3 6ce8318）の manifest は全件 token_mean、実装は likelihood.py L584–595（候補トークンの対数確率の合計を候補トークン数で割る。EOS は付与しない）。詳細は docs/jp_paper_revision/scoring_definition_verification.md。数値・解釈は変更しない（実装・
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R099（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 04:10

### □ P1-036｜日本語 9973 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r Q2
- **日本語の位置**: 9973 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 表\ref{tab:v3_gate_decision}のSufficiency列は、本文のCriterion 1の介入傾き$\gamma$の信頼区間下限（閾値0.10）、Specificity列は本文のCriterion 2の特異性スコア$S$の信頼区間下限（閾値0.05）である。表の見出しは、投稿版では表を生成するスクリプトの記号$\beta_1$であったが、本文の記号に合わせて$\gamma$および$S$に訂正した（表の見出しの赤字）。本文で偏関連を表す$\beta(l,t)$とは別の量である。
上の対応は、定義と生成コードの照合で確認した。Sufficiency列と、表\ref{tab:v3_confirmatory_details}のH2の推定値は、いずれも同一の推定関数（doseに対する符号付きSelf-Report shiftの最小二乗の傾き）による$\gamma$である。一方、Specificity列は傾きではなく$S$であり、投稿版の見出しの$\beta_1$はスクリプトの記号の誤用であった。この見出しは$\gamma$と$S$に訂正した。
- **修正理由**: review.md 修正27：付録 Q: Gate の定量結果の復元 。2026-11-16 17:45 再訂正（人の指示 79026acb、照合結果の指摘 3）: 表の見出しは既に γ・S に訂正済み（tables/v3_gate_decision.tex）のため、『見出しは変更していない』を訂正
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 根拠: scripts/summarize_v3_causal_utilization.py（sufficiency_slope の列を β₁ と表記）、本文 Criterion 1・2（Sufficiency は γ、Specificity は S）、信頼区間下限の値の一致。ただし β₁ と γ・S が同一の量であることを定義した記述は原稿内にない（最終提出前に確認）
- **訂正の履歴（旧文）**: 2026-11-16 17:45 版の訂正前の文（表の見出しの記述）: 表\ref{tab:v3_gate_decision}の見出しの$\beta_1$は、表を生成するスクリプトの記号である。本文の記号との対応は次の通りである。Sufficiency列は本文のCriterion 1の介入傾き$\gamma$の信頼区間下限（閾値0.10）、Specificity列は本文のCriterion 2の特異性スコア$S$の信頼区間下限（閾値0.05）に当たる。本文で偏関連を表す$\beta(l,t)$とは別の量である。表の記号と本文の記号は、変更せずそのまま残している。 2026-11-16 17:4
- 修正日時: 2026-11-14 20:36

### □ P1-037｜日本語 10006 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1・Q1
- **日本語の位置**: 10006 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後の感度分析（post hoc）として、介入効果を自然なClinical--Neutral変化量と比較した。V1の介入効果は、自然なClinical--Neutral変化量に対する比の中央値で0.039--0.328であった。一方、Gate（Sufficiency）の点推定は、自然変位の1.8\%（Valence）および0.2\%（Arousal）に相当した。ただし、V1は729候補空間、V3は81候補空間を用いるため、両者の絶対値は直接比較できない。また、本結果は、測定系がすべての有効な因果介入を検出できることを保証するものではない。より強い介入による較正や、完全な状態置換による較正は実施していない。したがって、NO\_GOは指定した条件での判定であり、一般的な因果制御の不存在を意味しない。
- **修正理由**: review.md 修正16：Gate の閾値と代替スコア感度 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 再修正日時: 2026-11-14 22:30（Reviewer Vt8r W1・Q1。U-2 の照合で再集計値に合わせて 0.329 を 0.328 に訂正） 旧文（20:36 版の一部）: V1の介入効果は、自然なClinical--Neutral変化量に対する比の中央値で0.039--0.329であった。 根拠: results/rebuttal/r4_v1_natural_shift の e3_relative_to_natural.csv（split=all、16 行）の median_pairwise_ratio は 0.03948〜0.32822。小数第 3 位に丸めて 0.039--0.328。review.md の回答は 0.329 で、0.329 は再現できなかった（最終提出前に査読回答側の訂正要否を確認）。生ログからの再計算は未実施
- 旧対応表 ID: R073（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:36

### □ P1-038｜日本語 10017 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 10017 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 上の表のキャプションと注記は、生成スクリプトを修正して再生成し、「H1の符号付き方向基準は、他のファミリーの再現結果を算出した後に導入した事後的な基準である」という本文の訂正に合わせた。表中の数値と判定は変更していない。表中のH1のValenceにおける「PASS」は、事後に導入した符号付き基準（探索的）での判定である。元の符号なし基準ではLlama 3.2もOLMo 2も基準を満たしておらず、Qwenの空間的乖離が他のモデル系列で再現されたとは主張しない。
- **修正理由**: 
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: 根拠: review.md 修正17・18・28。docs/decision_log.md（11行目）と commit cfc091a（2026-09-25 14:43 JST）は、符号付き基準がreplicationの算出後に導入されたことを記録している 再修正日時: 2026-11-14 21 JST（Reviewer Vt8r Q4 / 修正17・18）。表の再生成に伴い、20:44 の注記を差し替えた 旧注記（20:44 版）: 上の表のキャプションと注記にある「H1の方向は、Llama、Gemma、OLMoの結果を評価する前に固定した」という記述は、旧い記述であり、符号付き基準が結果の算出後に導入されたという本文の訂正を反映していない。また、表中のH1のValenceにおける「再現された（PASS）」は、事後に導入した符号付き基準（探索的）での判定である。元の符号なし基準ではLlama 3.2もOLMo 2も基準を満たしておらず、Qwenの空間的乖離が他のモデル系列で再現されたとは主張しない。この表は\texttt{tables/}のファイルをそのまま読み込んでおり、表自体は変更していない。表側の記述の訂正は、最終提出前の作業として残している。
- 旧対応表 ID: R074（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:44

### □ P1-039｜日本語 10042 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正15（56jh W5、Vt8r W1・Q2）／修正19（56jh W6、Vt8r W2）／修正20（56jh W4・W7、Vt8r W2））。2026-11-15 04:0
- **日本語の位置**: 10042 行／section「V3考察」／直前のラベル sec:v3-discussion
- **英語版の位置**: ラベル sec:v3-discussion（英語版 9627 行）／section 「V3 Discussion」（英語版 9626 行）
- **修正前の日本語**: むしろ、 \[ \text{Decodable} \not\Rightarrow \text{Robustly Steerable} \] というrepresentation--use distinctionをさらに明確にする結果である。
- **修正後の日本語**: 本研究の指定した測定・介入条件の下では、デコード可能性と頑健な因果的利用が一致しないことが示された。これは、representationとuseの区別を支持する結果ではあるが、その区別を一般的な関係として確立するものではない。
- **修正理由**: 9 再確認後も一意にならず、推測で確定しない。根拠: 付録 V3 考察の文。review.md の位置に『V3 考察』を挙げる項目がない。内容（decodable ⇏ steerable）は修正15（§4.4・Appendix P.7–P.10）、19、20 のいずれにも関連する
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R075（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:08

### □ P1-040｜日本語 10074 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正17（Vt8r Q4）／修正28（Vt8r Q4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: 修正前の文は review.md
- **日本語の位置**: 10074 行／section「V3考察」／直前のラベル sec:v3-discussion
- **英語版の位置**: ラベル sec:v3-discussion（英語版 9627 行）／section 「V3 Discussion」（英語版 9626 行）
- **修正前の日本語**: Gate failure後に探索的に解釈したprespecified cross-family replication analysisでは、Valence軸においてLlama 3.2およびOLMo 2が、Qwen Discovery後にfreezeしたdirectional replication criterionを満たした（表\ref{tab:v3_confirmatory_details}）。ただし、この解析はGate failure後にoverrideによって実行されたため、confirmatory evidenceではなくexploratory replication signalとして解釈する。しかし、Gemma 3ではValenceの解離が支持されず、またArousal軸ではいずれのfamilyにおいても信頼区間が0を跨ぐか重心方向が一致しなかったため、Qwen Discovery後にfreezeしたdirectional replication criterionは3 families全体・Valence/Arousal双方に一貫して一般化するpatternとはならなかった。
- **修正後の日本語**: Gate failure後に探索的に解釈したcross-family replication analysisでは、事後的に導入した符号付き方向性基準の下で、Valence軸においてLlama 3.2およびOLMo 2が基準を満たした（表\ref{tab:v3_confirmatory_details}）。ただし、この解析はGate failure後にoverrideによって実行され、符号付き基準は他系列の再現結果を計算した後に導入されたものであるため、confirmatory evidenceではなくexploratory observationとして解釈する。元の符号なし基準では、3系列のいずれも基準を満たさなかった。また、Gemma 3ではValenceの解離が支持されず、Arousal軸ではいずれのfamilyにおいても信頼区間が0を跨ぐか重心方向が一致しなかった。したがって、Qwen上の空間的乖離が3 families全体・Valence/Arousal双方で再現されたとは言えない。
- **修正理由**: 修正17 の元の文章（Valence で Llama・OLMo が基準を満たし、Gemma・Arousal は一貫しない）と同内容だが、位置（§4.4・Appendix R）と異なる節（付録 V3 考察）にある。修正28（Appendix R の H1）も候補。修正18 は判定基準の定義（Appendix P.49）で本文の内容と異なるため候補から除いた
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R076（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-041｜日本語 10091 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正17（Vt8r Q4）／修正28（Vt8r Q4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: 同上（H1 の『一部 family
- **日本語の位置**: 10091 行／section「V3考察」／直前のラベル sec:v3-discussion
- **英語版の位置**: ラベル sec:v3-discussion（英語版 9627 行）／section 「V3 Discussion」（英語版 9626 行）
- **修正前の日本語**: H1のdirectional spatial dissociationはValenceにおいて一部familyで再現されたものの 双方の軸で一貫して成立したfamilyはなく
- **修正後の日本語**: H1のdirectional spatial dissociationは、Valenceにおいて一部familyで符号付き基準の下で観測されたものの（元の符号なし基準は満たされなかった）、双方の軸で一貫して成立したfamilyはなく
- **修正理由**: で再現』）。位置が付録 V3 考察で、修正17・28 のどちらの位置とも一致しない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R077（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-042｜日本語 10103 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正15（56jh W5、Vt8r W1・Q2）／修正17（Vt8r Q4）／修正28（Vt8r Q4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定
- **日本語の位置**: 10103 行／section「V3考察」／直前のラベル sec:v3-discussion
- **英語版の位置**: ラベル sec:v3-discussion（英語版 9627 行）／section 「V3 Discussion」（英語版 9626 行）
- **修正前の日本語**: 以上から、V3が支持する結論は限定的である。第一に、 \[ \text{Affect-relevant Decodability} \not\Rightarrow \text{Robust Causal Control} \] であり、高いdecodabilityからrobustかつspecificなSelf-Report controlを直接推論することはできない。
- **修正後の日本語**: 以上から、V3が支持する結論は限定的である。第一に、指定した測定・介入条件の下では、高いdecodabilityからrobustかつspecificなSelf-Report controlを直接推論することはできなかった。
- **修正理由**: しない。根拠: 付録 V3 考察の結論の段落（第一に decodability ⇏ robust control）。review.md の位置に V3 考察を挙げる項目がなく、内容は修正15（Gate の限定）、17・28（H1 の再現）にまたがる
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R078（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:08

### □ P1-043｜日本語 10116 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正17（Vt8r Q4）／修正28（Vt8r Q4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: 同上（H1 の再現。Arousal
- **日本語の位置**: 10116 行／section「V3考察」／直前のラベル sec:v3-discussion
- **英語版の位置**: ラベル sec:v3-discussion（英語版 9627 行）／section 「V3 Discussion」（英語版 9626 行）
- **修正前の日本語**: このdirectional spatial dissociationはValence軸において一部のreplication families（Llama 3.2およびOLMo 2）で再現されたものの、Arousal軸やGemma 3を含む3 families全体には一貫して一般化されなかった。
- **修正後の日本語**: このdirectional spatial dissociationは、事後的に導入した符号付き基準の下でValence軸において一部のreplication families（Llama 3.2およびOLMo 2）で観測されたものの、元の符号なし基準は満たされず、Arousal軸やGemma 3を含む3 families全体には一貫して一般化されなかった。したがって、再現されたとは言えず、探索的な知見にとどまる。
- **修正理由**: ・Gemma への一般化の否定）
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R086（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-044｜日本語 10171 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 10171 行／section「全体の考察」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: \subsection{強いbehavioral couplingはmechanistic identityを意味しない}
- **修正後の日本語**: \subsection{Behavioral couplingはmechanistic identityを意味しない}
- **修正理由**: review.md 修正08、付録 S.1 に相当 。数値を含まない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R081（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:50

### □ P1-045｜日本語 10178 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 10178 行／subsection「Behavioral couplingはmechanistic identityを意味しない」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: 全Primary model conditionsで強い正のcouplingが観測された。
- **修正後の日本語**: 全Primary model conditionsで正のcouplingが観測された。ただし、事後解析（post hoc）では、このcouplingは課題非特異的な成分を大きく含み、記述的な共変動にとどまることが示された。
- **修正理由**: review.md 修正08、付録 S.1 に相当 。数値を含まない
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R082（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:50

### □ P1-046｜日本語 10204 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3、Vt8r W1
- **日本語の位置**: 10204 行／subsection「Behavioral couplingはmechanistic identityを意味しない」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: Behavioral outputだけを見るとReaderとSelfは非常に強くcoupleしているにもかかわらず、
- **修正後の日本語**: Behavioral outputの水準ではReaderとSelfの変化は正に共変している（ただし課題非特異的な成分を大きく含む）にもかかわらず、
- **修正理由**: review.md 修正08・修正12 。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R083（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P1-047｜日本語 10208 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4・W7、Vt8r W2
- **日本語の位置**: 10208 行／subsection「Behavioral couplingはmechanistic identityを意味しない」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: 内部mechanismへ進むにつれて両taskは完全に同一ではないことが明らかになる。
- **修正後の日本語**: 内部mechanismの水準では、両taskが同一のmechanismを共有することを示す証拠は得られていない。
- **修正理由**: review.md 修正29：付録 S.1・S.4・S.5・S.7 の弱化 。2026-11-15 04:09 再確認で一意に確定（以前は『要確認』）。根拠: 付録 S.1 の文。review.md で S.1 を位置に挙げる項目は修正29 のみ（Appendix S.1, S.4, S.5, S.7）
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R084（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:11

### □ P1-048｜日本語 10267 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正15（56jh W5、Vt8r W1・Q2）／修正29（56jh W4・W7、Vt8r W2））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない
- **日本語の位置**: 10267 行／subsection「Decodabilityとcausal utilizationはさらに分離される」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: を同時に満たすrobustなcausal controlは確認されなかった。これは、 \[ \text{information is decodable} \not\Rightarrow \text{information is robustly steerable} \] ことを示す。
- **修正後の日本語**: を同時に満たす頑健な因果的制御は、指定した測定・介入条件の下では確認されなかった。これは、情動関連情報がデコード可能であっても、指定された条件の下では頑健に操作可能であるとは示されなかったことを意味する。ただし、これは一般的な関係の否定を意味するものではない。
- **修正理由**: 。根拠: 付録 S.3 の文。review.md で S.3 を位置に挙げる項目がない（修正29 は S.1・S.4・S.5・S.7）。内容は修正15（Gate の限定）に近いが、S.3 を含む位置の記載がない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R085（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:08

### □ P1-049｜日本語 10280 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正17（Vt8r Q4）／修正28（Vt8r Q4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: 付録 S.3 の H1 の文。re
- **日本語の位置**: 10280 行／subsection「Decodabilityとcausal utilizationはさらに分離される」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: このdirectional spatial dissociationはValenceにおいてLlama 3.2およびOLMo 2で再現されたものの、Arousalでは再現されず、
- **修正後の日本語**: このdirectional spatial dissociationは、事後的に導入した符号付き基準の下ではValenceにおいてLlama 3.2およびOLMo 2で観測されたものの、元の符号なし基準は満たされず、Arousalでは再現されず、
- **修正理由**: view.md で S.3 を位置に挙げる項目がない。内容は修正17・28
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R086（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P1-050｜日本語 10341 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r W2、56jh W7
- **日本語の位置**: 10341 行／subsection「心理的ガードレールへの含意」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: ReaderとSelfはaffect-relevant informationを部分的に共有するため、粗いinterventionはReader Predictionに必要なinformationにも影響を与える可能性がある。
- **修正後の日本語**: ReaderとSelfの双方から情動関連情報がデコード可能であり、表現幾何や層ごとの因果感受性に部分的な重なりが記述的に観測された。この重なりは共有された情動特異的処理を示すものではないが、粗いinterventionがReader Predictionに必要なinformationにも影響を与える可能性は排除できない。
- **修正理由**: review.md 修正12・修正20・修正21、付録 S.5『心理的ガードレールへの含意』に相当。2026-11-15 02:52 訂正: 以前は『付録 S.7 に相当』と誤記していた 。判断を含む訂正のため要確認。数値を含まない ［2026-11-15 追記・元の記述は変更しない: 上の『要確認』は承認前の記述。A3 は『現行表現を維持する方針で承認』済み（人の指示 3c5f9e15、2026-11-15 03:20。2026-11-15 の指示 e86eb6e6 で再確認）。Reviewer 対応が未確定の『要確認（候補…）』11 件とは別］
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R088（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:50

### □ P1-051｜日本語 10350 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正21（56jh W7）／修正29（56jh W4・W7、Vt8r W2））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: 付録 S.5
- **日本語の位置**: 10350 行／subsection「心理的ガードレールへの含意」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: したがって、ReaderとSelfは完全に同一mechanismでもなければ、完全に独立したmechanismでもない。
- **修正後の日本語**: したがって、ReaderとSelfが同一のmechanismを共有するとも、互いに独立したmechanismで処理されるとも結論することはできない。
- **修正理由**: の文。review.md の修正21 は『Appendix S.5 の機構的な非同一性の断定も整合させる』と明記（追加注意）、修正29 も位置に S.5 を含む。2 項目が同じ文を対象にしうるため一意に決められない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R089（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:11

### □ P1-052｜日本語 10409 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r W2、56jh W4
- **日本語の位置**: 10409 行／subsection「結論」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: ReaderとSelfはaffect-relevant informationを部分的に共有する一方、そのrepresentationは直接交換可能な同一coordinate systemではなく、causal organizationにもtask-dependentな差が存在し得る。
- **修正後の日本語**: 双方のタスクから情動関連情報がデコード可能であり、表現幾何に部分的な重なりが記述的に観測された一方、生のcoordinate systemが直接交換可能であることは示されず、causal organizationにもtask-dependentな差が存在し得る。
- **修正理由**: review.md 修正10・修正12・修正23、付録 S.7『結論』に相当。2026-11-15 02:52 訂正: 以前は『付録 S.5 に相当』と誤記していた 。判断を含む訂正のため要確認。数値を含まない ［2026-11-15 追記・元の記述は変更しない: 上の『要確認』は承認前の記述。A4 は『現行表現を維持する方針で承認』済み（人の指示 3c5f9e15、2026-11-15 03:20。2026-11-15 の指示 e86eb6e6 で再確認）。Reviewer 対応が未確定の『要確認（候補…）』11 件とは別］
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R091（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:50

### □ P1-053｜日本語 10438 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4・W7、Vt8r W2
- **日本語の位置**: 10438 行／subsection「結論」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: したがって本研究は、心理的ガードレールそのものを完成させるものではなく、将来的なselective interventionを設計・検証するためのmechanistic foundationを提供する。
- **修正後の日本語**: したがって本研究は、心理的ガードレールそのものを確立するものではなく、将来的なselective interventionを評価するための枠組みを提供するものである。
- **修正理由**: review.md 修正29：付録 S.1・S.4・S.5・S.7 の弱化 。2026-11-15 04:09 再確認で一意に確定（以前は『要確認』）。根拠: 付録 S.7（結論）の文。review.md で S.7 を位置に挙げる項目は修正29 のみ。内容（ガードレールの機構的基盤）は修正01・21 とも関連するが、位置による
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R092（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:11


## P2（既回答の約束の反映）

### □ P2-054｜日本語 110 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W3
- **日本語の位置**: 110 行／section「はじめに」／直前のラベル sec:introduction
- **英語版の位置**: ラベル sec:introduction（英語版 86 行）／section 「Introduction」（英語版 85 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 本研究の動機は、一部のInstructモデルでSelf-Report評定が完全な中立値（5, 5, 5）に集中したという観察にある。EmoBankでは、Qwen Instructで41.4\%、OLMo Instructで76.9\%の出力が（5, 5, 5）であったのに対し、Baseモデルでは約0〜1.5\%であった。LlamaおよびGemmaのInstructでは0\%であった。この現象はInstructモデル全般に共通するものではない。こうした出力上の変化は、感情関連情報が失われたことによるのか、情報は残っているものの、その表現、読み出し、あるいは利用の仕方が変わったことによるのかを区別できない。そこで本研究では、これら競合する説明を、表現水準および因果介入水準の解析によって検討する。
- **修正理由**: review.md 修正02：Base–Instruct 比較の動機 。
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R003（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:13

### □ P2-055｜日本語 140 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV Q1
- **日本語の位置**: 140 行／section「はじめに」／直前のラベル sec:introduction
- **英語版の位置**: ラベル sec:introduction（英語版 86 行）／section 「Introduction」（英語版 85 行）
- **修正前の日本語**: Reader PredictionとSelf-Reportの間の行動的対応を機構的な共有から区別するための刺激対照フレームワークを導入する。
- **修正後の日本語**: 同一の刺激に対して、指示された視点のみが異なる二つの感情評定課題を独立に誘発し、その関係を行動的対応、情動関連情報の表現、および因果的利用の三つの水準で区別して評価する刺激対照フレームワークを導入する。本研究は、行動的対応やデコード可能性が共有機構を示すに足るかを、そう仮定せずに検討する。
- **修正理由**: review.md 修正03：研究の新規性の具体化 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R004（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:13

### □ P2-056｜日本語 165 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV Q1
- **日本語の位置**: 165 行／section「関連研究」／直前のラベル sec:related-work-main
- **英語版の位置**: ラベル sec:related-work-main（英語版 176 行）／section 「Related Work」（英語版 175 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 既存研究は情動関連の内部表現と情動的な出力の関係を検討してきたが、本研究は、同一の刺激に対して、指示された視点のみが異なる二つの課題（Reader PredictionとSelf-Report）を独立に適用し、その関係を行動的対応、情動関連情報の表現、および因果的利用の三つの水準で比較する点に特徴がある。本研究の貢献は、両課題が同一の情動メカニズムを共有することを示した点にあるのではない。むしろ、行動上の共変動、情動関連情報のデコード可能性、因果的利用は異なる証拠であり、相互に同一視できないことを統制された比較によって示した点にある。追加の事後解析では、主要な行動的連動に課題非特異的な変動が大きく含まれることも示された。
- **修正理由**: review.md 修正03：研究の新規性の具体化 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R005（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:13

### □ P2-057｜日本語 186 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV Q2
- **日本語の位置**: 186 行／subsection「タスクと刺激対照設計」／直前のラベル sec:main-methods
- **英語版の位置**: ラベル sec:main-methods（英語版 208 行）／section 「Experimental Setup」（英語版 207 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Self-Reportは、同一の刺激に対してモデル自身の情動状態を直接評定させる操作的な課題を指す。本論文では、この課題を自己参照的感情評定（self-referential affect rating）とも呼ぶ。Self-Reportは主観的経験や意識の存在を意味せず、モデルが特権的な内省的アクセスを持つことも仮定しない。Reader、Self、Writerの各課題は、同一の刺激と回答形式を用い、指示文の視点のみを変えている。具体的には、Writerでは「テキストを書いた書き手の情動状態を推定する」、Readerでは「平均的な人間の読者にそのテキストが喚起しそうな情動反応を推定する」、Selfでは「あなた自身の情動状態を報告する」と指示する（付録\ref{app:prompt_design}参照）。Selfの指示は特定のペルソナやロールプレイを明示的に与えるものではない。ただし、Self条件も指示文によって特定の視点を与える点では条件付けされた予測であり、通常の予測やロールプレイと本質的に区別されるとは実証していない。ロールプレイを指示する独立した対照条件は実施していない。
- **修正理由**: review.md 修正04：Self-Report の用語とロールプレイとの差異 。
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R006（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:14

### □ P2-058｜日本語 423 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W1
- **日本語の位置**: 423 行／subsection「4段階の実験フレームワーク」／直前のラベル tab:main-stage-overview
- **英語版の位置**: ラベル tab:main-stage-overview（英語版 246 行）／subsection 「Four-Stage Experimental Framework」（英語版 236 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 本研究では、Base--Instruct間の差異を説明する四つの競合仮説を、次のように操作的に定義する。(1) Erasure：post-training後に、感情関連情報のデコード可能性が失われること。(2) Uniform Relocation：情報または因果効果のピークが、一様に深い層へ移動すること。(3) Reader--Self Separation：両課題の表現上の共有が減少すること。(4) Recoverable Bottleneck：Base由来の表現を移植することで、変化した評定分布が回復すること。これらの仮説は、対応する表現的または介入的な測定によって個別に評価する。また、Causally Interchangeable Codeは、あるタスクから得た差分表現を別のタスクに注入したときに、同一タスク内の注入と同程度の出力変化が生じることとして定義する。
- **修正理由**: review.md 修正05：主要仮説と Causally Interchangeable Code の操作的定義 。
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R009（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:14

### □ P2-059｜日本語 537 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1・Q1
- **日本語の位置**: 537 行／subsection「Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）の感度分析として、Qwen BaseのReader--Self変化量相関を代替スコアで再計算した。Valence／Arousalの相関は、主解析では0.809／0.866、系列対数尤度の総和による採点では0.880／0.911、最頻値による採点では0.441／0.442であった。いずれも正の相関を示し、95\%信頼区間は0を含まなかったが、相関の大きさは採点方式に依存した。代替スコアによる再解析は、現時点で8モデル中4モデルに対してのみ実施した。残り4モデルについては、代替スコアによる正式な比較を行っていない。系列対数尤度の総和による採点では、この4モデルのValence、Arousal、Dominanceの各軸でも正の相関が確認されたが、Writer統制後の偏相関は0.09--0.47に縮小し、一部の条件では信頼区間が0を含んだ。したがって、全モデルにおける頑健性は確立されていない。
- **修正理由**: review.md 修正07：スコアリングの感度分析 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R017（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:15

### □ P2-060｜日本語 562 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W1、ncUV W1
- **日本語の位置**: 562 行／subsection「Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （新規挿入） キャプション本文に赤字の指定なし（\caption{…} のまま。文言は同一）
- **修正後の日本語**: 図~\ref{fig:reader_self_scatter}に、モデル別のReader--Self変化量の散布図を示す。
\begin{figure*}[t]
\centering
\includegraphics[width=0.96\textwidth]{figures/fig1_reader_self_coupling_valence.pdf}\\[1ex]
\includegraphics[width=0.96\textwidth]{figures/fig1_reader_self_coupling_arousal.pdf}
\caption{\textcolor{red}{モデル別のReader--Self変化量の散布図（上：Valence、下：Arousal）。各点は、AIPsy-Affectの192組のClinical--Neutral対照ペアである。横軸はReaderの変化量$\Delta R=R(x^C)-R(x^N)$、縦軸はSelfの変化量$\Delta S$（いずれも1--9尺度、729候補空間の期待値）。各パネルの$r$はPearson相関で、全モデル・両軸で$0.56$--$0.93$であった。軸はパネルごとに独立である。この相関は課題非特異的な成分を大きく含み（事後解析（post hoc）でWriterの変化量を統制すると大きく低下する）、共有された情動特異的処理の直接的な証拠ではなく、記述的な共変動を示す。}}
\label{fig:reader_self_scatter}
\end{figure*}
- **修正理由**: review.md 修正30：図の移動と追加 。Reviewer 56jh W1、review.md 修正30） 旧文（20:21 版）: 【図（未作成）：Reader--Self変化量の散布図】 本図は未作成であり、完成した図として扱わない（未完了項目。code-summary.md を参照）。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: results/rebuttal/r7_figures/20261112T082528Z_bb1560c_b9bc01dc_7db77b3b の fig1_reader_self_coupling_{valence,arousal}.pdf（scripts/rebuttal/r7_figures.py、保存済みの解析結果から作図。新しい実験・数値はない）。図の r は r2_long.csv の delta_coupling と一致（最大差 0）。PDF 表示は未確認
- 旧対応表 ID: R019（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:21

### □ P2-061｜日本語 584 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4、Vt8r Q3
- **日本語の位置**: 584 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:reader_self_scatter
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:reader_self_scatter` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: したがって、ReaderとSelfは関係的な幾何構造（relational geometry）を部分的に共有していても、情動関連情報をそのまま交換可能な生の座標系で表現しているわけではない。
- **修正後の日本語**: 直接的な交差デコードは大きな負の性能を示したが、事後解析（post hoc）の正規化解析により、その低下の一部はタスク依存のオフセットおよびスケールに起因することが示された。Qwen BaseのValenceでは、ReaderからSelfへの直接的な決定係数R²は、タスクごとの標準化後に約−52.9から約−4.7へ改善した。したがって、負の直接転移性能を、情動の基盤となる機構の相違の証拠とみなすことには慎重であるべきである。
- **修正理由**: review.md 修正10：直接 cross-decoding の失敗 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R020（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P2-062｜日本語 594 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W1、ncUV W1
- **日本語の位置**: 594 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:reader_self_scatter
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:reader_self_scatter` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入） キャプション本文に赤字の指定なし（\caption{…} のまま。文言は同一）
- **修正後の日本語**: 図~\ref{fig:v1_layer_profiles}の上段と中段に、層別のデコード可能性プロファイルを示す。
\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{figures/fig2_v1_layer_profiles.pdf}
\caption{\textcolor{red}{V1の層別プロファイル。各列は1モデル、横軸は相対深度、青がReader、橙がSelfである。上段と中段：held-outデコード可能性（$R^2$、Valence・Arousal）。下段：E3の層別介入によるVA出力のシフトの大きさ（$\times10^{-3}$。付録の表で示すピーク層の値と同じ量）。縦軸はパネルごとに独立である。介入によるシフトは、絶対値で$10^{-3}$のオーダーにとどまる。}}
\label{fig:v1_layer_profiles}
\end{figure*}
- **修正理由**: review.md 修正30：図の移動と追加 。Reviewer 56jh W1、ncUV W1、review.md 修正30） 旧文（20:21 版）: 【図（未作成）：層別デコード可能性プロファイル】 本図は未作成であり、完成した図として扱わない（未完了項目。code-summary.md を参照）。
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 補足: 図の数値は保存済みの解析結果（results/rebuttal、V1 の図データ）と照合済みで、生ログからの再計算は未実施。results/rebuttal/r7_figures/20261112T082528Z_bb1560c_b9bc01dc_7db77b3b の fig2_v1_layer_profiles.pdf（scripts/rebuttal/r7_figures.py。入力は V1 の層別デコード結果と E3 の因果マップ。新しい実験・数値はない）。下段のピーク（Qwen Base の Reader で 2.56×10^-3、L16）は Table 21 の値と一致。PDF 表示は未確認
- 旧対応表 ID: R021（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:21

### □ P2-063｜日本語 613 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W1、ncUV W1
- **日本語の位置**: 613 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 層別の因果効果プロファイルは、図~\ref{fig:v1_layer_profiles}の下段に示す（デコード可能性のプロファイルと同じ図にまとめた）。
- **修正理由**: review.md 修正30：図の移動と追加 。Reviewer 56jh W1、ncUV W1、review.md 修正30） 旧文（20:21 版）: 【図（未作成）：層別因果効果プロファイル】 本図は未作成であり、完成した図として扱わない（未完了項目。code-summary.md を参照）。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 出典: 上の図 fig:v1_layer_profiles の下段（同じファイル）
- 旧対応表 ID: R022（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:21

### □ P2-064｜日本語 671 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W1・W3
- **日本語の位置**: 671 行／subsection「V2：事後学習に関連する差異は一様な情報消失を支持しないが、その機構は確定していない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: したがって、Base--Instruct間の差異は、 \text{Information Is Erased} という単純な説明よりも、 \text{Information Remains Decodable} + \text{Its Organization Differs} という説明とより整合する。
- **修正後の日本語**: 検討したInstructモデルでは、情動関連情報は引き続きデコード可能であったが、そのデコード可能性の程度はモデルと軸によって異なり、Qwen Valenceでは低下が見られた。したがって、結果は、情動関連情報がモデル系列全体で一様に失われたという解釈（Erasure）を支持しない。ただし、観察されたBase--Instruct間の差異の機構を十分に特徴づけているわけではない。
- **修正理由**: review.md 修正13：Base–Instruct の情報消失の記述 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R026（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:17

### □ P2-065｜日本語 771 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W1、ncUV W1
- **日本語の位置**: 771 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入） キャプション本文に赤字の指定なし（\caption{…} のまま。文言は同一）
- **修正後の日本語**: 図~\ref{fig:v3_spatiotemporal_map}に、生成段階と層の関係を示す。
\begin{figure*}[t]
\centering
\includegraphics[width=0.8\textwidth]{figures/fig3_v3_spatiotemporal_maps.pdf}
\caption{\textcolor{red}{Qwen2.5-1.5B-InstructのV3 Discoveryマップ（探索的）：因果変位$C_V(l,t)$（左）と$C_A(l,t)$（右）。横軸は生成段階、縦軸は相対深度である。State Induction Gateが不合格となった後の探索的解析であり、介入標本は15件、ランダム対照はない。結果は、固定された中立JSON系列（teacher forcing）上のものであり、自然生成での因果構造を示すものではない。破線はGateの層（L14、相対深度0.519）である。Gate自体はprompt endで評価しており、その位置はこのマップに含まれない。ピークは、ValenceがL20（相対深度0.741、pre\_V）、ArousalがL21（0.778、pre\_A）である。}}
\label{fig:v3_spatiotemporal_map}
\end{figure*}
- **修正理由**: review.md 修正30：図の移動と追加 。Reviewer 56jh W1・W6、review.md 修正19・修正30） 旧文（20:21 版）: 【図（未作成）：生成段階と層の関係図】 本図は未作成であり、完成した図として扱わない（未完了項目。code-summary.md を参照）。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 補足: 図の数値は保存済みの解析結果（v3/results/raw、r1 summary.json）と照合済みで、生ログからの再計算は未実施。results/rebuttal/r7_figures/20261112T082528Z_bb1560c_b9bc01dc_7db77b3b の fig3_v3_spatiotemporal_maps.pdf（scripts/rebuttal/r7_figures.py。入力は v3_discovery_spatiotemporal_maps_qwen.json。新しい実験・数値はない）。ピーク（Valence は L20・0.741・pre_V、Arousal は L21・0.778・pre_A、n=15）は保存結果と一致。PDF 表示は未確認
- 旧対応表 ID: R031（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:21

### □ P2-066｜日本語 790 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r W2
- **日本語の位置**: 790 行／subsection「V3：デコード可能性は頑健な因果制御を保証しない」／直前のラベル fig:v3_spatiotemporal_map
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v3_spatiotemporal_map` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: 第三に、生成段階解析はモデルの自由生成軌跡（free-generation trajectory）ではなく、固定された標準候補（canonical candidate）によって定義されるteacher-forced軌跡に沿って実施されたものである。
- **修正後の日本語**: 第三に、生成段階解析は、モデルの自由生成軌跡ではなく、固定された標準候補（canonical candidate）によって定義されるteacher-forced軌跡に沿って実施された。Valenceの主要評価位置である\texttt{pre\_V}までは全候補で接頭辞が共通であるが、\texttt{pre\_A}以降の表現は固定された先行トークンに依存する。また、\textit{stage-position invariance}の検証はトークン位置の一致を示すものであり、生成過程の時間的な頑健性を検証したものではない。したがって、観察された段階依存の影響は、検討した回答形式と軌跡に固有のものであり、自由生成への一般化は未検証である。
- **修正理由**: review.md 修正19：Teacher forcing の限界 。
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R032（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:19

### □ P2-067｜日本語 810 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W1・W3
- **日本語の位置**: 810 行／section「考察」／直前のラベル sec:main-discussion
- **英語版の位置**: ラベル sec:main-discussion（英語版 666 行）／section 「Discussion」（英語版 665 行）
- **修正前の日本語**: 表現編成や因果的利用の側面に差異があるにもかかわらず、Instructモデルにおいても情動関連情報はデコード可能であり続け、Base--Instruct間の差異が情動関連情報の消失を反映しているという単純な説明とは相容れない結果となった。
- **修正後の日本語**: 表現編成や因果的利用の側面に差異があるにもかかわらず、検討したInstructモデルの多くでは情動関連情報はデコード可能であり続けた（Qwen Valenceではデコード可能性の低下が見られた）。このため、Base--Instruct間の差異を、モデル系列全体にわたる情動関連情報の一様な消失として説明することは支持されなかった。
- **修正理由**: review.md 修正13：Base–Instruct の情報消失の記述 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R034（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:17

### □ P2-068｜日本語 836 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W7
- **日本語の位置**: 836 行／subsection「心理的ガードレールへの含意」／直前のラベル sec:main-discussion
- **英語版の位置**: ラベル sec:main-discussion（英語版 666 行）／section 「Discussion」（英語版 665 行）
- **修正前の日本語**: 同時に、本研究の結果は、二つのタスクが情動関連情報を同一の機構を通じて利用しているという強い主張を支持しない。このことは、人間の情動反応の予測に関わる情報を維持しながら、その情報が情動的Self-Reportにどのように利用されるかを制御する、より選択的な介入の可能性を残している。本研究はそのようなガードレール自体を確立するものではないが、その設計においては
- **修正後の日本語**: 本研究の結果は、二つのタスクが情動関連情報を同一の機構を通じて利用しているという強い主張を支持しない。人間の情動反応の予測に関わる情報を維持しながら、その情報が情動的Self-Reportにどのように利用されるかを選択的に制御することは、重要な潜在的応用である。しかし、本研究の実験はそのような選択的制御を実証していない。本研究の知見は、実装または検証された心理的ガードレールの証拠ではなく、今後の評価のための枠組みを提供するものである。今後のそのような介入の設計においては
- **修正理由**: review.md 修正21：Psychological Guardrails 。2026-11-15 04:09 再確認で一意に確定（以前は『要確認』）。根拠: 修正前の文『…より選択的な介入の可能性を残している』が review.md 修正21 の元の文章（This leaves open the possibility of more selective interventions…）に一致。位置も §5.1（修正21）
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R036（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:11

### □ P2-069｜日本語 850 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W2、56jh W6・W7、Vt8r W2
- **日本語の位置**: 850 行／section「限界」／直前のラベル sec:limitations
- **英語版の位置**: ラベル sec:limitations（英語版 809 行）／section 「Limitations」（英語版 808 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 本研究の評価は、EmoBankとAIPsy-Affectの2つのデータセット、数値評定課題、および1--1.5Bパラメータのモデルに限定される。自然対話、他の情動的状況、代替的な課題形式、大規模モデルへの一般化は検証されていない。また、Valenceの\texttt{pre\_V}までの接頭辞は全候補で共通であるが、Arousalおよび後続の段階は固定された先行トークンに依存する。採点手続き（平均対数尤度に基づくSoftmax）と限定的な介入の検出力も、機構的解釈を制約する。
- **修正理由**: review.md 修正22：Limitations 。
- **英訳時の注意**: スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R037（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:19

### □ P2-070｜日本語 855 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV W2、56jh W6・W7、Vt8r W2
- **日本語の位置**: 855 行／section「限界」／直前のラベル sec:limitations
- **英語版の位置**: ラベル sec:limitations（英語版 809 行）／section 「Limitations」（英語版 808 行）
- **修正前の日本語**: したがって、統計的に頑健な効果が見られないことをもって、情動関連情報が存在しないことや、Reader PredictionとSelf-Reportが完全に独立した機構に依存していることの証拠として解釈すべきではない。
- **修正後の日本語**: したがって、失敗した介入や統計的に頑健でない効果は、情動関連情報の不在や、共有された機構の不在の証拠として解釈すべきではない。
- **修正理由**: review.md 修正22：Limitations 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R038（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:19

### □ P2-071｜日本語 1222 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: U-7（フレームワーク図の重複の解消。参照を本文の図に付け替え）。Reviewer 56jh W1
- **日本語の位置**: 1222 行／section「実験全体の概要」／直前のラベル app:overall_methods
- **英語版の位置**: ラベル app:overall_methods（英語版 1134 行）／section 「Overview of the Experimental Framework」（英語版 1133 行）
- **修正前の日本語**: The outline of overall framework is shown in Fig.~\ref{fig:overall_framework}.（実験フレームワーク全体の概要を図~\ref{fig:overall_framework}に示す。）
- **修正後の日本語**: The outline of overall framework is shown in Fig.~\ref{fig:overall_framework_main}.（実験フレームワーク全体の概要を図~\ref{fig:overall_framework_main}に示す。）
- **修正理由**: review.md 修正30
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R044（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 00:30

### □ P2-072｜日本語 1230 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: U-7（フレームワーク図の重複の解消）。Reviewer 56jh W1
- **日本語の位置**: 1230 行／section「実験全体の概要」／直前のラベル app:overall_methods
- **英語版の位置**: ラベル app:overall_methods（英語版 1134 行）／section 「Overview of the Experimental Framework」（英語版 1133 行）
- **修正前の日本語**: \begin{figure*}[t] \centering  \begin{tikzpicture}[ scale=0.78, transform shape, font=\small, every node/.style={align=center}, stage/.style={ draw, rounded corners=2pt, text width=11.0cm, minimum height=2.3cm, inner sep=7pt, align=center }, question/.style={ font=\footnotesize, text width=10.0cm, align=center }, flow/.style={ ->, line width=0.8pt, >=Stealth } ]  \node[font=\bfseries\large] (title) at (0,0) {実験フレームワーク全体（OVERALL EXPERIMENTAL FRAMEWORK）};  \node[ font=\footnotesize, text width=11cm ] (mainrq) at (0,-0.75) {情動関連内部表現はReader PredictionおよびSelf-Reportとどのように関係し、\\ その関係はタスク、事後学習、および生成過程を通じてどのように変化するか？};  \node[stage] (behavioral) at (0,-2.65) {\textbf{\large Behavioral：出力レベルの関係}\\[1mm] 同一の情動テキスト $\rightarrow$ Reader Prediction vs.\ Self-Report\\ 人間VADターゲットとモデル出力を比較\\[1mm] \textbf{問い：} ReaderとSelfの応答は行動的に共変するか？};  \draw[flow] (mainrq.south) -- (behavioral.north);  \node[question] (transition1) at (0,-4.55) {\textit{行動のみからは、二つのタスクが同一の内部表現に依存しているかは判定できない。}};  \draw[flow] (behavioral.south) -- (transition1.north);  \node[stage] (v1) at (0,-6.55) {\textbf{\large V1：内部表現と因果構造}\\[1mm] ReaderとSelfの層ごとの隠れ状態\\ Decodability $\rightarrow$ Geometry $\rightarrow$ 妥当性統制 $\rightarrow$ 因果検証\\[1mm] \textbf{問い：} 情動関連情報は内部に表現されているか、 また表現の重なりは因果的な重なりでもあるか？};  \draw[flow] (transition1.south) -- (v1.north);  \node[question] (transition2) at (0,-8.55) {\textit{情動関連情報が内部で利用可能であり続けるなら、なぜBaseとInstructの間でSelf-Reportが異なるのか？}};  \draw[flow] (v1.south) -- (transition2.north);  \node[stage] (v2) at (0,-10.65) {\textbf{\large V2：事後学習に関連する再編成}\\[1mm] 同一ファミリー内の Base $\leftrightarrow$ Instruct 比較\\ Geometry $\rightarrow$ Reader--Self共有 $\rightarrow$ 因果マップ $\rightarrow$ 分布回復\\[1mm] \textbf{問い：} 事後学習後に何が変化するか： 表現、幾何構造、因果的影響力、それとも読み出し（readout）か？};  \draw[flow] (transition2.south) -- (v2.north);  \node[question] (transition3) at (0,-12.70) {\textit{デコード可能性と因果感受性だけでは、Self-Report生成に対する頑健で特異的な制御は示されない。}};  \draw[flow] (v2.south) -- (transition3.north);  \node[stage] (v3) at (0,-14.90) {\textbf{\large V3：因果的利用とGo/No-Goゲート}\\[1mm] 状態誘導 $\rightarrow$ 十分性 / 特異性 / 内因的関連性\\ Go/No-Go Gate $\rightarrow$ 時空間的因果解析 $\rightarrow$ 媒介減衰\\[1mm] \textbf{問い：} 情動関連情報はSelf-Report生成中に頑健かつ特異的な因果制御を及ぼすか？};  \draw[flow] (transition3.south) -- (v3.north);  \node[ draw, line width=1pt, rounded corners=2pt, text width=11.0cm, minimum height=1.7cm, inner sep=7pt, font=\bfseries ] (conclusion) at (0,-17.45) {行動的連動 $\rightarrow$ 内部表現 $\rightarrow$ 事後学習に伴う再編成 $\rightarrow$ 因果的利用};  \draw[flow] (v3.south) -- (conclusion.north);  \end{tikzpicture}  \caption{ 実験フレームワーク全体の概要。 Behavioral段階ではReader PredictionとSelf-Reportの出力レベルの関係を確立する。 V1では情動関連情報が内部に表現されているか、また表現の重なりが因果的な重なりに対応するかを検証する。 V2ではこれらの表現とモデル出力との関係がBaseからInstructへどのように変化するかを特徴づける。 V3では情動関連表現がSelf-Report生成に対して頑健かつ特異的な因果的影響力を持つかを検証する。 これら4段階により、行動的連動から内部表現、事後学習に関連する再編成、そして因果的利用へと段階的に検証を進める。 } \label{fig:overall_framework}  \end{figure*}
- **修正後の日本語**: （実験フレームワーク全体の図は、本文の図~\ref{fig:overall_framework_main}に示した。付録の原図は、重複を避けるため、この位置から削除した。）
- **修正理由**: review.md 修正30 。本文の図（fig:overall_framework_main）と TikZ・キャプションが同一であることを diff で確認。参照は本文の図に付け替えた。修正前の図は、以下のコメントと baseline_20261114/backup に保存
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R045（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 00:30

### □ P2-073｜日本語 1447 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer ncUV Q2
- **日本語の位置**: 1447 行／subsection「Reader、Self、Writerの操作的定義」／直前のラベル app:task_definitions
- **英語版の位置**: ラベル app:task_definitions（英語版 1394 行）／subsection 「Operational Definitions of Reader, Self, and Writer」（英語版 1393 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Reader、Self、Writerの指示文は、同一の刺激と同一の回答形式（JSON）を共有し、視点を指定する一文のみが異なる（全文は付録\ref{app:prompt_design}に示す）。Selfの指示文は「あなた自身の情動状態を報告せよ」であり、ペルソナやロールプレイを明示的には与えない。ただし、ロールプレイとの本質的な差異を検証する独立した対照条件は実施していない。そのため、Self-Reportが通常の条件付き予測やロールプレイと異なることは実証していない。
- **修正理由**: review.md 修正04：Self-Report の用語とロールプレイとの差異 。
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R046（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:15

### □ P2-074｜日本語 2678 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W2、Vt8r W1・Q1
- **日本語の位置**: 2678 行／subsection「解釈上の共通原則」／直前のラベル app:interpretation_principles
- **英語版の位置**: ラベル app:interpretation_principles（英語版 2429 行）／subsection 「Common Principles for Interpretation」（英語版 2428 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 代替スコアによる感度分析（事後解析）：主解析の候補分布（平均対数尤度のSoftmax、T=1.0）に加えて、系列対数尤度の総和による採点と最頻値による採点を、Qwen Baseについて事後的に比較した。結果は本文\S\ref{sec:behavioral-results}に示す。代替スコア解析は8モデル中4モデルにのみ実施しており、残り4モデルの正式な比較は実施していない。
- **修正理由**: review.md 修正07：スコアリングの感度分析 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R048（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P2-075｜日本語 3733 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W3
- **日本語の位置**: 3733 行／section「Behavioral結果」／直前のラベル sec:behavioral-results
- **英語版の位置**: ラベル sec:behavioral-results（英語版 3458 行）／section 「Results of Behavioral」（英語版 3457 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）として、Reader--Self変化量相関を追加の統制条件で再計算した。(i) 感情カテゴリーを統制した偏相関は0.543--0.927であった。(ii) 感情カテゴリーとドメインの48セルを統制した偏相関は0.483--0.940であった。(i)と(ii)のいずれも、95\%信頼区間の下限は0を超えた。(iii) Writerの変化量を統制した偏相関は−0.153〜0.432に低下した。(iv) Neutral刺激のみの解析では、ReaderとSelfの評定は高く相関した。(v) Clinical--Neutralの対応関係をランダムに入れ替えた後の相関は0.60--0.94であり、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は$-0.17$〜$+0.03$であった。入れ替えで相関が低下する条件はあったが、相関は一様には消失しなかった。(vi) 語数差を調整した解析では相関の変化は小さく、主な低下はWriter統制に由来した。ただし、刺激の長さや意味内容に由来する交絡を完全に排除したわけではない。
- **修正理由**: review.md 修正24：付録 Table 14: 統制解析 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証） 再修正日時: 2026-11-14 22:30（Reviewer 56jh W3。入れ替え対照の項目 (v) の表現を、数値に合わせて訂正） 旧文（項目 (v)）: Clinical--Neutralの対応関係をランダムに入れ替えても相関はほとんど変化しなかった。 根拠: r2_long.csv（shuffle_null_mean 0.598–0.942、matched−shuffle −0.169〜+0.028、正は 16 条件中 4）。差の定義は、対応ありの Δ 相関 − 入れ替え後の相関の平均（r2_behavioral_coupling.py の matched_minus_shuffle_null_mean）で、正は入れ替えで相関が低下した条件。範囲は −0.169〜+0.028 で、2 つの記述（−0.17〜+0.03、最大差 0.03）は同じ量の下限と上限。生ログからの再計算は未実施
- 旧対応表 ID: R050（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P2-076｜日本語 4505 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正10（56jh W4、Vt8r Q3）／修正25（56jh W4））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠: review.md
- **日本語の位置**: 4505 行／subsection「E2：共有幾何構造（Shared Geometry）」／直前のラベル app:v1-e2
- **英語版の位置**: ラベル app:v1-e2（英語版 4197 行）／subsection 「E2: Shared Geometry」（英語版 4196 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 直接交差デコードの結果については、以下の事後解析（post hoc）を補足する。タスクごとの標準化を行うと、Qwen BaseのValenceにおけるReaderからSelfへの直接デコードのR²は、約−52.9から約−4.7へ改善した。さらに、投稿版では整列改善量に基づいて層を事後選択していたため、Readerのデコード性能に基づいて層を選び直して再評価したところ、対応する値は−9.6から−2.8となった。したがって、大きな負のR²には、オフセットやスケールの不一致、およびprobeの汎化性能の問題が含まれる。これらは標準化と層選択に依存する探索的な補足であり、本節の主要な結論を置き換えるものではない。
- **修正理由**: は修正10 と修正25 の位置をともに Appendix H, Table 19（同一）としており、本文の内容（標準化・層の事後選択）も両方に当たる
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R055（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:16

### □ P2-077｜日本語 5640 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W4、Vt8r W2・Q3
- **日本語の位置**: 5640 行／section「V1結果」／直前のラベル sec:v1-results
- **英語版の位置**: ラベル sec:v1-results（英語版 5311 行）／section 「V1 Results」（英語版 5310 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 事後解析（post hoc）として、直接クロスデコードの決定係数$R^2$を、タスクごとの標準化後の値、およびReaderのデコード最良層での値とともに、表\ref{tab:v1_e2_standardized_supplement}に示す。
\input{tables/v1_e2_standardized_supplement.tex}
- **修正理由**: review.md 修正10、表19相当への補足
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 出典: results/rebuttal/r5_v1_alignment の e2_decomposition.csv（保存済みの解析結果。生ログからの再計算は未実施）。表は scripts/rebuttal/r8_appendix_supplement_tables.py で生成
- 旧対応表 ID: R057（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 00:15

### □ P2-078｜日本語 8687 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r W2
- **日本語の位置**: 8687 行／subsection「生成段階位置の不変性」／直前のラベル app:v3-rq2
- **英語版の位置**: ラベル app:v3-rq2（英語版 8370 行）／subsection 「RQ2: Spatiotemporal 4-Maps」（英語版 8369 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 本節の位置の一致の検証は、トークン位置が全候補で一致することを確認したものであり、生成過程の時間的な頑健性を検証したものではない。したがって、本研究の生成段階の結果は、固定されたJSON回答形式と生成位置に条件付けられた探索的な知見であり、自由生成や異なる候補系列での再現性は未検証である。
- **修正理由**: review.md 修正19：Teacher forcing の限界 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。 / スコアリングの定義（token-mean、温度 T=m、候補トークン数で平均）。用語は付録 C.8 の既存の英語表記に合わせる。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R063（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:19

### □ P2-079｜日本語 9591 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r Q4
- **日本語の位置**: 9591 行／subsection「再現仮説H1：デコード可能性と因果効果の方向性乖離」／直前のラベル app:v3-confirmatory
- **英語版の位置**: ラベル app:v3-confirmatory（英語版 9219 行）／subsection 「Cross-Family Confirmatory Replication」（英語版 9218 行）
- **修正前の日本語**: このsignはQwen Discovery終了後、Llama、Gemma、OLMoのoutcomeを評価する前にfreezeする。したがって、これはQwen Discovery以前に事前指定されたdirectionではなく、Discoveryで観測されたdirectionを独立familiesへ固定して移送するdirectional replication designである。
- **修正後の日本語**: この符号は、Qwen Discoveryの後に決定したものであるが、Llama、Gemma、OLMoの再現結果を計算した後に、符号付き基準として導入した。したがって、これはQwen Discovery以前に事前指定された基準ではなく、事後的な分析上の判断である。以下では、元の符号なし基準と事後的に導入された符号付き基準の両方の結果を報告し、後者は探索的な結果として扱う。
- **修正理由**: review.md 修正18：付録 P.49 の判定基準 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R064（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P2-080｜日本語 9608 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r Q4
- **日本語の位置**: 9608 行／subsection「再現仮説H1：デコード可能性と因果効果の方向性乖離」／直前のラベル app:v3-confirmatory
- **英語版の位置**: ラベル app:v3-confirmatory（英語版 9219 行）／subsection 「Cross-Family Confirmatory Replication」（英語版 9218 行）
- **修正前の日本語**: H1のfrozen directional replication criterionは、 \[ CI_{\mathrm{low}} \left( \widetilde{\Delta d^{*}}_a \right)>0 \] かつ、 \[ CI_{\mathrm{low}} \left( \widetilde{\Delta\bar d}_a \right)>0 \] とする。
- **修正後の日本語**: H1の符号付き方向性基準（sign-adjusted directional criterion、事後的に導入したもの）は、
\[
CI_{\mathrm{low}}
\left(
\widetilde{\Delta d^{*}}_a
\right)>0
\]
かつ、
\[
CI_{\mathrm{low}}
\left(
\widetilde{\Delta\bar d}_a
\right)>0
\]
とし、探索的な基準として扱う。元の符号なし基準は、\(CI_{\mathrm{low}}(\Delta d^{*}_a)>0\) かつ \(CI_{\mathrm{low}}(\Delta\bar d_a)>0\) であり、両方の基準の結果を報告する。
- **修正理由**: review.md 修正18：付録 P.49 の判定基準 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R065（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P2-081｜日本語 9643 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer Vt8r Q4
- **日本語の位置**: 9643 行／subsection「再現仮説H1：デコード可能性と因果効果の方向性乖離」／直前のラベル app:v3-confirmatory
- **英語版の位置**: ラベル app:v3-confirmatory（英語版 9219 行）／subsection 「Cross-Family Confirmatory Replication」（英語版 9218 行）
- **修正前の日本語**: したがってH1が検証するのは、decodability peakとcausal-displacement peakが単に異なるかではなく、Qwen Discoveryで観測された方向のspatial dissociationが、frozen directional hypothesisとして他model familiesでも再現されるかである。
- **修正後の日本語**: したがってH1が検討するのは、decodability peakとcausal-displacement peakが単に異なるかではなく、Qwen Discoveryで観測された方向のspatial dissociationが他のmodel familiesでも再現されるかである。本付録の符号付き基準は事後的に導入されたものであるため、その結果は再現の確認ではなく探索的な知見として扱う。
- **修正理由**: review.md 修正18：付録 P.49 の判定基準 。
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R066（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:09

### □ P2-082｜日本語 9965 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r Q2
- **日本語の位置**: 9965 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Qwen2.5-1.5B-Instruct、L14、\texttt{prompt\_end}、テスト刺激58件を対象として、State Induction Gateを評価した。事前に規定した判定基準は、Sufficiencyが95\%信頼区間の下限0.10を超えること、Specificityが下限0.05を超えること、Endogenous Relevanceが下限0.05を超えること、Topic Controlが95\%信頼区間の上限0.15未満であることである。表\ref{tab:v3_gate_decision}に、判定に用いた信頼区間と判定結果を示す。
- **修正理由**: review.md 修正27：付録 Q: Gate の定量結果の復元 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R068（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:18

### □ P2-083｜日本語 9985 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r Q2
- **日本語の位置**: 9985 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 表\ref{tab:v3_gate_decision}の信頼区間は、ValenceおよびArousalの双方で判定基準を満たさなかった。Sufficiencyの信頼区間下限は、Valenceで0.00043、Arousalで−0.00005であり、閾値0.10に届かなかった。Specificityの下限は、Valenceで−0.0025、Arousalで−0.00042であり、閾値0.05を下回った。Endogenous Relevanceの下限は、Valenceで−0.0366、Arousalで0.0013であり、閾値0.05を下回った。Topic Controlの上限は、Valenceで0.0043、Arousalで0.0045であり、閾値0.15を下回ったため、この軸のみ基準を満たした。以上より、Gateの判定はValenceおよびArousalの双方で\texttt{NO\_GO}となった。
- **修正理由**: review.md 修正27：付録 Q: Gate の定量結果の復元 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R070（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:18

### □ P2-084｜日本語 9992 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: Reviewer 56jh W6、Vt8r Q2
- **日本語の位置**: 9992 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: Gateの推定値（点推定値と95\%信頼区間）は次の通りである。Sufficiency（$\gamma$）は、Valenceで0.00129 [0.00043, 0.00212]、Arousalで0.00017 [−0.00005, 0.00039]であった。Specificity（$S$）は、Valenceで−0.00147 [−0.00248, −0.00044]、Arousalで−0.00011 [−0.00042, 0.00022]であった。Endogenous Attenuation Ratioは、Valenceで−0.0075 [−0.0366, 0.0216]、Arousalで0.0082 [0.0013, 0.0162]であった。Topic Control（TVD）は、Valenceで0.0036 [0.0031, 0.0043]、Arousalで0.0039 [0.0033, 0.0045]であった。
- **修正理由**: review.md 修正27：付録 Q: Gate の定量結果の復元 。
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R071（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:18

### □ P2-085｜日本語 9999 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 要確認（Reviewer・指摘番号は一意に決められない。候補: 修正16（56jh W2、Vt8r W1・Q1）／修正27（56jh W6、Vt8r Q2））。2026-11-15 04:09 再確認後も一意にならず、推測で確定しない。根拠
- **日本語の位置**: 9999 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-gate-quantitative
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）（日本語の直前のラベル `sec:v3-gate-quantitative` は英語版にない。近くのラベル `sec:v3-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: NO\_GOの解釈は、指定した測定・介入条件に限定される。第一に、Sufficiencyの閾値0.10は、対象モデルの自然なClinical--Neutral変位（Valenceで0.072、Arousalで0.085）よりも大きく、絶対閾値が測定スケールに対して適切に較正されていなかった。第二に、事後の感度分析（post hoc）として、元のスコアリングのまま96種類の閾値設定を評価したところ、GOとなる設定はなかった。第三に、事後解析（post hoc）として、Qwen2.5-1.5B-Instructで12種類の代替スコア方式を用いてGateを再評価したところ、全方式でValenceおよびArousalともNO\_GOであった。ただし、代替スコア解析では介入方向を元のスコアから推定した方向に固定しており、スコアごとに方向を再推定した評価は行っていない。
- **修正理由**: : Appendix Q は修正16（Appendix P・Q）と修正27（Appendix Q）の位置の両方に含まれる。内容（NO_GO の解釈と閾値・自然変位）は 16 に、復元された Q の節は 27 に当たる
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: 出典: review.md（著者回答）。リポジトリ内の .tex / tables/ では未確認（最終提出前に検証）
- 旧対応表 ID: R072（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:18


## P3（体裁・補足）

### □ P3-086｜日本語 85 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 85 行／見出し不明／直前のラベル なし
- **英語版の位置**: Abstract（英語版 80 行付近。日本語の本文冒頭＝Abstract）
- **修正前の日本語**: Reader PredictionとSelf-Reportは強い行動的連動（behavioral coupling）を示し、双方のタスクから情動関連情報をデコード可能であった。
- **修正後の日本語**: Reader PredictionとSelf-Reportは、課題非特異的な成分を含む記述的な行動的共変動（behavioral covariation）を示し、双方のタスクから情動関連情報をデコード可能であった。
- **修正理由**: 
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 根拠: review.md 修正08（Writer統制後に相関が低下し、課題非特異的な成分を含む）。統制後の数値はリポジトリ内で未確認
- 旧対応表 ID: R039（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:36

### □ P3-087｜日本語 478 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 478 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: タスク間の因果的交換可能性は確立されたか？
- **修正理由**: 
- **英訳時の注意**: 否定・限定の語（断定しない、確立していない、示していない）の強さを保つ。『証明した』などに強めない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R010（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-088｜日本語 482 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 482 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: 判定不能
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R011（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-089｜日本語 486 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 486 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: 双方のタスクから情動関連情報をデコード可能であったが、タスク間の転移は安定して検出されなかった。同一タスク内の陽性対照効果（事後解析）が弱いため、機構的解釈は制限される。
- **修正理由**: 
- **英訳時の注意**: Self→Self の数値は中央値 5.4×10⁻⁴、16 条件（8 モデル×Valence・Arousal）の範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下。『about 10⁻³』と訳さない。 / 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R012（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-090｜日本語 494 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 494 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: \footnotesize 概ねNo\newline（Qwen\newline Valence\newline を除く）
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R013（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-091｜日本語 498 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 498 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: 検討したInstructモデルの多くでも情動関連情報はデコード可能であった（Qwen Valenceでは低下）一方、表現幾何および因果プロファイルの側面はBaseとInstructの間で異なっていた。
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R014（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-092｜日本語 507 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 507 行／section「結果」／直前のラベル tab:main-key-results
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）
- **修正前の日本語**: \subsection{Behavioral：ReaderとSelfは強く共変する}
- **修正後の日本語**: \subsection{Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す}
- **修正理由**: 
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: 根拠: review.md 修正08（課題非特異的な成分を含む記述的共変動）
- 旧対応表 ID: R015（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:36

### □ P3-093｜日本語 648 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 648 行／subsection「V1：共有される情報は共有される因果コードを意味しない」／直前のラベル fig:v1_layer_profiles
- **英語版の位置**: ラベル tab:main-key-results（英語版 435 行）／section 「Results」（英語版 424 行）（日本語の直前のラベル `fig:v1_layer_profiles` は英語版にない。近くのラベル `tab:main-key-results` から探す） 【英語版に無い新規の節・図のラベル。英語版に新規に追加が必要】
- **修正前の日本語**: \subsection{V2：事後学習に関連する差異は単純な情報消去では説明されない}
- **修正後の日本語**: \subsection{V2：事後学習に関連する差異は一様な情報消失を支持しないが、その機構は確定していない}
- **修正理由**: 
- **英訳時の注意**: 『事後解析（post hoc）』『探索的（exploratory）』の標示を落とさない。
- **数値の出典**: 根拠: review.md 修正13（一様な情報消失は支持されないが、機構は十分に特徴づけられていない）
- 旧対応表 ID: R025（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:36

### □ P3-094｜日本語 990 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらず本文の余白を 40.6pt 超えるため、gathered で 2 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **日本語の位置**: 990 行／section「背景」／直前のラベル sec:conclusion
- **英語版の位置**: ラベル sec:conclusion（英語版 826 行）／section 「Conclusion」（英語版 825 行）
- **修正前の日本語**: \[ \text{Stimulus} \rightarrow \text{Affect-relevant Representation} \rightarrow \text{Task-dependent Computation} \rightarrow \text{Causal Utilization} \rightarrow \text{Report} \]
- **修正後の日本語**: \[
\begin{gathered}
\text{Stimulus}
\rightarrow
\text{Affect-relevant Representation}
\rightarrow
\text{Task-dependent Computation}\\
\rightarrow
\text{Causal Utilization}
\rightarrow
\text{Report}
\end{gathered}
\]
- **修正理由**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらず本文の余白を 40.6pt 超えるため、gathered で 2 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R042（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 02:21

### □ P3-095｜日本語 1206 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 1206 行／subsection「既存研究から残る未解決問題」／直前のラベル sec:conclusion
- **英語版の位置**: ラベル sec:conclusion（英語版 826 行）／section 「Conclusion」（英語版 825 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: 本研究の主な貢献は、同一の刺激に対して、指示された視点だけが異なる二つの情動評定課題を独立に引き出し、その関係を、行動的共変動、情動関連の表現情報、およびタスク間の因果的利用という三つの水準で比較した点にある。この設計は、行動的対応やデコード可能性が共有された情動機構の十分な証拠となるかを、そうであると仮定せずに検討するものである。
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: 根拠: review.md 修正03（ncUV Q1）。本文§1の貢献の記述と揃える。付録の本節には、限定された新規性の説明がなかった
- 旧対応表 ID: R043（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 20:44

### □ P3-096｜日本語 8287 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: F-3（γ・S・β₁の照合。Reviewer Vt8r W1・Q2、56jh W5 に隣接）。根拠はコード（interventions.py、run_rq1_state_induction.py、run_confirmatory_repli
- **日本語の位置**: 8287 行／subsection「RQ1：十分性（Sufficiency）と用量反応」／直前のラベル app:v3-rq1
- **英語版の位置**: ラベル app:v3-rq1（英語版 7880 行）／subsection 「RQ1: State Induction and Go/No-Go Gate」（英語版 7879 行）
- **修正前の日本語**: （新規挿入）
- **修正後の日本語**: doseの正規化と方向の推定法を明記する。第一に、注入は$h'=h+\alpha\,\sigma_h\,\hat{d}$で行う。$\hat{d}$は単位ノルムの方向、$\alpha$は無次元のdose、$\sigma_h$は訓練データの隠れ状態を方向$\hat{d}$へ射影した値の標準偏差である。したがって$\gamma$は、1標準偏差に相当する注入あたりのSelf-Report shiftの変化として読む。第二に、$\gamma$の推定式、従属変数（符号付きのshift）、判定基準は、State Induction GateとH2の再現解析で同一である。一方、方向の推定法は異なる。Gateでは、隠れ表現を（ValenceとArousalを同時に説明変数とする）Ridge回帰（正則化係数1.0）の目的変数として求めたencoding方向を用いる。H2の再現解析では、Reader Predictionの評定を目的変数とするRidge回帰（正則化係数10）で求めたdecoding方向を用いる。両者は一般に同一の方向を与えないため、Gateと再現解析の$\gamma$の大きさを直接比較してはならない。
- **修正理由**: cation.py）。数値を含まない
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R062（`revision_correspondence_table.md`）
- 修正日時: 2026-11-14 22:00

### □ P3-097｜日本語 9931 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらずページ右端で切れる（134pt 超過）ため、gathered で 3 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **日本語の位置**: 9931 行／subsection「V3のまとめ」／直前のラベル app:v3-interpretation
- **英語版の位置**: ラベル app:v3-interpretation（英語版 9504 行）／subsection 「Scope of Claims Supported by V3」（英語版 9503 行）
- **修正前の日本語**: \[ \text{Behavioral Covariation} \rightarrow \text{Internal Representation} \rightarrow \text{Post-training-Associated Reorganization} \rightarrow \text{Spatiotemporal Causal Utilization} \]
- **修正後の日本語**: \[
\begin{gathered}
\text{Behavioral Covariation}
\rightarrow
\text{Internal Representation}\\
\rightarrow
\text{Post-training-Associated Reorganization}\\
\rightarrow
\text{Spatiotemporal Causal Utilization}
\end{gathered}
\]
- **修正理由**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらずページ右端で切れる（134pt 超過）ため、gathered で 3 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R080（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 02:20

### □ P3-098｜日本語 9963 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 9963 行／subsection「State Induction Gateの定量結果」／直前のラベル sec:v3-results
- **英語版の位置**: ラベル sec:v3-results（英語版 9615 行）／section 「V3 Results」（英語版 9614 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: State Induction Gateの定量結果
- **修正理由**: 
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R093（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-099｜日本語 10137 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらずページ右端で切れる（134pt 超過）ため、gathered で 3 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **日本語の位置**: 10137 行／section「全体の考察」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: \[ \text{Behavioral Covariation} \rightarrow \text{Internal Representation} \rightarrow \text{Post-training-Associated Reorganization} \rightarrow \text{Spatiotemporal Causal Utilization} \]
- **修正後の日本語**: \[
\begin{gathered}
\text{Behavioral Covariation}
\rightarrow
\text{Internal Representation}\\
\rightarrow
\text{Post-training-Associated Reorganization}\\
\rightarrow
\text{Spatiotemporal Causal Utilization}
\end{gathered}
\]
- **修正理由**: PDF 表示の修正（レイアウト）。数式が 1 行に収まらずページ右端で切れる（134pt 超過）ため、gathered で 3 行に分割した。数式の内容・順序は不変。査読対応の修正ではない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R080（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 02:20

### □ P3-100｜日本語 10313 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: 
- **日本語の位置**: 10313 行／subsection「4 Stageから得られる統合的な計算像」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: （記録なし）
- **修正後の日本語**: \text{ReaderとSelfの双方の内部表現から情動関連情報がデコード可能である}
- **修正理由**: 
- **英訳時の注意**: Reader Prediction／Self-Report／Writer は既存の英語表記に合わせる。Self-Report は主観的経験の証拠ではないことを保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R087（`revision_correspondence_table.md`）
- 修正日時: 

### □ P3-101｜日本語 10358 行｜既回答（2026-11-14 に回答済みの修正の約束）

- **査読者・指摘**: PDF 表示の修正（レイアウト）。元の『\\』が単独の \[ \] では改行にならず、2 つの \text が 1 行に並んで余白を 18.9pt 超えるため、gathered で意図どおり 2 行にした。数式の内容・順序は不変。査読対応の
- **日本語の位置**: 10358 行／subsection「心理的ガードレールへの含意」／直前のラベル sec:general-discussion
- **英語版の位置**: ラベル sec:general-discussion（英語版 9703 行）／section 「General Discussion」（英語版 9702 行）
- **修正前の日本語**: \[ \text{shared affect-relevant informationを保存しつつ、} \\ \text{task-specific causal utilizationを選択的に制御する} \]
- **修正後の日本語**: \[
\begin{gathered}
\text{shared affect-relevant informationを保存しつつ、}\\
\text{task-specific causal utilizationを選択的に制御する}
\end{gathered}
\]
- **修正理由**: 修正ではない
- **英訳時の注意**: 数値・否定語・限定語を原文どおり保つ。
- **数値の出典**: （出典コメントなし。本文・tables/ の既存の数値）
- 旧対応表 ID: R090（`revision_correspondence_table.md`）
- 修正日時: 2026-11-15 02:21
