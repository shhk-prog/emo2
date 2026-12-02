# U-5：付録と表の整合性の確認

実施日: 2026-11-14（日本時間 22 時台）。対象: `iclr2027_conference_JP.tex` の付録（Behavioral結果、V1結果、V1考察、全体の考察ほか）と、原稿が読み込む `tables/` の表。

英語版と日本語版では章構成が異なるため、番号ではなく、表のラベルと文章の内容で対応づけた。

## 表の対応づけ（原稿が `\input` する表）

| 英語版の番号（review.md） | 日本語版での対応 | ラベル／場所 | 内容で確認した根拠 |
|---|---|---|---|
| 表14相当（行動結合と統制解析） | `tables/behavioral_aipsy_summary.tex`（Behavioral結果） | Behavioral 結果の節。ほか `behavioral_emobank_3way_vad.tex` | Reader–Self 結合（Note の「Strong positive … coupling」）、感度・用量反応・特異性 |
| 表19相当（直接デコードと標準化） | `tab:v1_shared_geometry`（`v1_internal_sharing_summary.tex` の E2） | V1結果の節 | Direct Transfer R²、RSA、Aligned R²。Qwen Base Valence の −52.885 が表にある（`grep` で確認） |
| 表21相当（V1 因果マップ） | `tab:v1_causal_profile` | 同上 | 効果量が ×10⁻³ の表 |
| 表22相当（E4 の特異性） | `tab:v1_interchangeability` | 同上 | Matched−random の特異性、FDR 補正後に有意なし |
| 表R相当（H1 の再現判定） | `tab:v3_confirmatory_details`（H1 の行）と、付録 V3 の「再現仮説H1」の小節 | V3結果の節、V3概要 | 符号付き基準・符号なし基準の記述（修正17・18 で訂正済み） |

## 付録 S に相当する記述（「全体の考察」の節）

| 英語版 | 日本語版で特定できた箇所 | 状態 |
|---|---|---|
| S.1（強いbehavioral coupling） | 「全体の考察」の最初の小節。見出し「強いbehavioral couplingは…」と本文「全Primary model conditionsで強い正のcouplingが観測された」 | **修正した**（下記） |
| S.4 | **特定できなかった**。内容から対応する小節を決められないため、書き換えていない | 未対応のまま。著者による特定が必要 |
| S.7（結論。座標系・直接転移。以前は『S.5』と誤記） | 「全体の考察」の結論の第 1 段落「…直接交換可能な同一coordinate systemではなく…」 | **修正した**（判断を含む。要確認） |
| S.5（心理的ガードレールへの含意。以前は『S.7』と誤記） | 「心理的ガードレールへの含意」の小節「ReaderとSelfは…部分的に共有するため…」 | **修正した**（判断を含む。要確認） |

## 今回、原稿に加えた修正（赤字、修正前コメント、修正日時 2026-11-14 22:50）

| 箇所 | 修正前 | 修正後 | Reviewer／修正番号 |
|---|---|---|---|
| 「全体の考察」の最初の小節の見出し | 強いbehavioral couplingはmechanistic identityを意味しない | Behavioral couplingはmechanistic identityを意味しない | 56jh W3／修正08（S.1） |
| 同小節の本文 | 全Primary model conditionsで強い正のcouplingが観測された。 | 正のcouplingが観測された。ただし、事後解析では、課題非特異的な成分を大きく含み、記述的な共変動にとどまる | 56jh W3／修正08（S.1） |
| ガードレールの小節 | ReaderとSelfはaffect-relevant informationを部分的に共有するため、粗い介入は… | 双方から情動関連情報がデコード可能で、表現幾何と層ごとの因果感受性に部分的な重なりが記述的に観測された。この重なりは共有された情動特異的処理を示さない。粗い介入が Reader Prediction に必要な情報にも影響する可能性は排除できない | Vt8r W2、56jh W7／修正12・20・21（S.7） |
| 結論の第 1 段落 | …affect-relevant informationを部分的に共有する一方、…直接交換可能な同一coordinate systemではなく… | …双方からデコード可能で、表現幾何に部分的な重なりが記述的に観測された一方、生のcoordinate systemが直接交換可能であることは示されず… | Vt8r W2、56jh W4／修正10・12・23（S.5） |

- 「部分的に共有する」は、中間的なメカニズムを支持する表現で、著者回答（Vt8r W2）が撤回した「完全共有と完全独立の中間」に近い。そのため、デコード可能性と記述的な重なりに言い換えた。これは私の判断を含む訂正のため、**著者の確認をお願いする**。
- 変更していない記述: 「ReaderとSelfが同一のmechanismを共有するとも、互いに独立したmechanismで処理されるとも結論することはできない」（修正12 で訂正済み）、「Behavioral Coupling ≠ Shared Representation ≠ …」の式（証拠が同一視できないという意味で、著者回答と整合）。
- 「H4 は 3 ファミリーすべてで基準を満たした。causal sensitivity が完全に一様ではない可能性を示す」は、直後に「Gate が NO_GO のため単独では普遍的な機構を同定したとは言えない」とあり、そのまま残した。

## 表に残る旧記述（`tables/` の表のため、承認なしでは変更していない）

| 表 | 残っている記述 | 問題 | 変更案（承認待ち） |
|---|---|---|---|
| 表14相当 `behavioral_aipsy_summary.tex`（Note） | 「Strong positive Reader–Self change coupling was observed … consistently covary」 | 著者回答（56jh W3）は、課題非特異的な成分を大きく含む記述的な共変動と位置づけた。表の Note は強い表現のまま。また、表に感情カテゴリー・ドメイン・Writer 統制後の値がない（本文の事後解析の文章だけが補っている） | Note を「正の共変動が観測されたが、Writer 統制後に大きく低下し、課題非特異的な成分を大きく含む」に直し、`r2_long.csv` の統制後の値を列として追加。生成元は `scripts/summarize_behavioral_aipsy.py` |
| 表19相当 `tab:v1_shared_geometry`（キャプション・Note） | 「Performance generally improved after Procrustes alignment, consistent with … partially alignable」 | この表の層は、整列改善量が最大の層を事後選択したもの（著者回答 W4）。この開示と、タスク別標準化（−52.9→−4.7）・Reader のデコード最良層での再評価（−9.6→−2.8）が、表にない（本文の E2 の補足だけにある） | キャプションに層選択の注記を追加し、標準化後の値を示す。数値は `r5 e2_decomposition.csv` にある |
| 表22相当 `tab:v1_interchangeability`（Note） | 「did not provide robust evidence for cross-task causal interchangeability」 | 表現は妥当。ただし Self→Self の陽性対照（中央値 5.4×10⁻⁴）と Mahalanobis の診断が表にない | 陽性対照の列の追加は任意。本文の E4 の補足で足りるか、著者が判断 |
| 表R相当（H1） | `v3_confirmatory_details.tex` を訂正済み | — | 対応済み |

## 判定（U-5）

- 原稿本文（付録を含む）の旧記述は、特定できた範囲で訂正した。
- 表の旧記述（表14相当の Note、表19相当の層選択の開示）は未訂正で、承認が必要。
- 付録 S.4 に相当する箇所は特定できていない。
- PDF 表示は未確認（LaTeX 未導入）。

## 節番号の訂正（2026-11-15 02:55）

上の表の節番号は、以前『S.5＝座標系、S.7＝ガードレール』と誤記していたため、PDF の番号（S.5＝ガードレール、S.7＝結論）に訂正した。訂正の場所（本文）は正しい。S.4（『4 Stageから得られる統合的な計算像』）は、2026-11-15 02:52 に訂正した。
