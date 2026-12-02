## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-product-lead-agent
**Date:** 2026-11-16T17:52:14Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.1 と FR4.2 | 本文に入れる範囲の優先順位が定義されていない。FR4.1 は review2.md の約束した変更を「すべて本文に反映」と求め、FR4.2 は本文を 10 ページ以内に圧縮すると求める。両方を満たせない場合に何を付録へ移すか、どの指摘を本文から外すか、外した理由をどう書くかが書かれていない。scope-document の「ページ制限があるため優先度を付け」と intent-backlog の B3「本文に入れなかったものは理由を示す」とも食い違う。開発者が何を書けばよいか判断できない。 | FR4.1 に、本文に入れる約束の優先順位（Must と Should の区分）を加える。10 ページに収まらない場合に本文から外してよい項目と、外した理由の書き方を定める。FR4.2 の受け入れ基準に、外した項目ごとの付録の節番号を含む対応表を加える。 | Unresolved |
| R-02 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/intent-capture/intent-statement.md > Success Metrics（review2.md の各指摘） と requirements.md > FR4.1 | 成功基準は「review2.md の各指摘への対応が本文に入っている」を求める。FR4.1 は約束した変更だけを本文に入れ、それ以外は付録に置くとしている。成功基準と要件の間で、本文に入れるべき範囲が一致していない。 | 成功基準か FR4.1 のどちらを正とするかを決める。決めた文言を要件と成功基準の両方に同じ形で書く。 | Unresolved |
| R-03 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > Assumptions と FR5.3（intent-capture-questions.md の Q10 の回答 B、intent-backlog.md の Assumptions と照合） | 著者は Q10 で英語版との差分を求めた（回答 B）。intent-statement の成功基準も英語版との差分を求めている。要件は凍結版との差分を主とし、英語版は参考とする仮定を置き、Code Generation で再確認するとしている。著者の明示回答を、著者の確認なしに変更している。requirements-analysis の仮定確認（A）は、この仮定を受理の対象にしていない。 | FR5.3 の差分の基準を、著者に確認する質問として出す。確認が取れるまで、英語版との差分を主の基準として残す。凍結版との差分は補助の確認として別に書く。 | Resolved (reviewer) |
| R-04 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR5.1、Constraints、および intent-capture-questions.md の Q11 の回答 B | FR5.1 は「フォント警告を減らす」と書き、件数の目標がない。Q11 の回答 B と成功基準は「フォント警告を消す」を求めている。要件はこの変更を記録せず、確認も取っていない。 | FR5.1 を「C70/min の警告 0 件」のように数えられる基準に改める。「減らす」と「消す」のどちらを採るかを著者に確認し、決めた方を要件と成功基準に同じ文言で書く。 | Resolved (reviewer) |
| R-05 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/intent-capture/intent-statement.md > Success Metrics（Overleaf でエラーなし）、requirements.md > FR5.1 と Constraints | 成功基準は Overleaf の pdfLaTeX でのコンパイルを求める。FR5.1 の受け入れ基準は手元の TeX Live 2026 だけを対象とし、Overleaf 側の TeX Live の版の違いを扱っていない。Overleaf の最終確認は著者が行うとあるが、チームとして合格を判定する基準と記録先がない。同時編集（著者が Overleaf で直した内容と rev の版のずれ）も扱っていない。 | FR5.1 の受け入れ基準を、手元の判定と著者の Overleaf 確認に分けて書く。確認の手順と記録先を示す。版の違いと、Overleaf 側の編集との同期の扱いを一文ずつ加える。 | Resolved (reviewer) |
| R-06 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/scope-definition/scope-document.md > 範囲内「大きすぎる図表（Float too large、Overfull）の修正」、intent-backlog.md > B1、requirements.md > FR5 | 範囲内の「Float too large」と「Overfull」の修正が、どの FR にも対応していない。FR5.1 はエラーなしだけを求め、Overfull や Float の件数を扱わない。前回の凍結記録では Overfull 0 を合格条件として記録している。 | FR5.1 か新しい FR に、Float too large と Overfull の解消を件数 0 を基準にして加える。 | Resolved (reviewer) |
| R-07 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/intent-capture/intent-capture-questions.md > Q7、requirements.md > FR2.1 と FR4.2 | ページ数は OpenReview の PDF で数えると定められている。一方 FR2.1 の測定と FR4.2 の受け入れ基準は、手元の pdfLaTeX で組んだ PDF を対象としている。OpenReview の PDF をどう得るか、手元の版との差をどう扱うかが書かれていない。 | FR4.2 の受け入れ基準に、ページ数を数える PDF の出どころを明記する。手元の版で代用する場合の条件と、代用時の検証方法を書く。 | Resolved (reviewer) |
| R-08 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR1、FR2.2、FR2.4、FR3.2、FR4.1、FR4.3、FR4.6 | 次の FR に pass/fail の受け入れ基準がない、または判定できない記述がある。FR4.1 は「すべての指摘への対応を反映」とだけ書き、対応済みの判定がない。FR4.3 は「補強できるもの」とだけ書き、補強の範囲の基準がない。FR4.6 は禁止語の検査方法がない。FR3.2 の「Claude の判断」は合否を判定できない。FR2.2 と FR2.4 は一覧と表の完成条件がない。phase の要件品質基準（各要件に合否の基準）に反する。 | 各 FR に合否の受け入れ基準を加える。FR4.3 は intent-backlog B5 の完了判定（弱点ごとに対応箇所か理由がある）と同じ形にする。FR4.6 は検査の方法（検索語と確認手順）を書く。FR3.2 は判断の項目と記録先を決める。 | Resolved (reviewer) |
| R-09 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/scope-definition/scope-document.md > 修正の記録、requirements.md > FR2.3 と FR4.4 | 赤字の件数が文書間で食い違う。scope-document は「既存の 110 箇所」、requirements は「101 件」と書く。凍結記録は赤字ブロック 101 件で、grep の行数は 110 である。FR2.3 は三つの単位で数えるとしているが、どの数を正とするかは書かれていない。 | 要件に、ブロック 101 件、行数 110 行のように単位ごとの基準値を書く。scope-document の「110 箇所」を単位つきに直す。 | Resolved (reviewer) |
| R-10 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > Intent analysis と FR5.1 の [Q11 B] | Q11 の回答欄は C（LuaLaTeX）のままである。Q13 の回答 B により Q11 を B に変えたとされるが、Q11 の記録は書き換えられていない。要件は [Q11 B] を引用している。 | Q11 の回答欄に、Q13 により B へ変更したことを記録する。要件の引用は Q13 とする。 | Unresolved |
| R-11 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/scope-definition/scope-document.md > 範囲内「手元のコンパイル環境」、intent-backlog.md > B0 | B0（ユーザー領域の TeX Live の用意）は B1 と B2 の前提だが、どの FR にも対応がない。FR2.1 は既にあることを前提にしている。 | B0 を FR2 に加えるか、既存の環境を使う前提を Assumptions に明記する。 | Resolved (reviewer) |
| R-12 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR2.3 の出典「RE 再スキャン」と FR4.4 の「修正日時」 | 出典の「RE 再スキャン」は Sources に無い。「修正日時」の書式（日付の粒度）が定められていない。FR4.5 の保留の一覧がどこにあるか、また数値要検証の 13 項目の扱いも書かれていない。 | 出典を Sources に加えるか削除する。修正日時の書式（例: 2026-11-16）を FR4.4 に書く。保留の一覧の場所を FR4.5 に書く。 | Resolved (reviewer) |
| R-13 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/ideation/intent-capture/intent-capture-questions.md > Q2、requirements.md > Sources | スコープは bugfix とされているが、要件は論文の再構成と採録水準のレポートを含む。bugfix の既定の要件（回帰テストと既存テストの維持）は適用されない。作業の種別と、どのスコープの要件を採るかが記録されていない。 | 作業の種別を論文改稿として扱うか、スコープの扱いを一文で明記する。 | Resolved (reviewer) |
| R-14 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR2.1 と FR4.2 の受け入れ基準 | 本文の終わりを「付録の最初のページの 1 つ前」と定義しているが、凍結版の原稿では参考文献（`bibliography`、iclr2027_conference_JP.tex の 898 行）が付録（`appendix`、同 902 行）より前にある。この定義では参考文献のページが本文に含まれ、Q7（参考文献を含まない）と食い違う。10 ページの合否が数え方で変わる。 | 本文の終わりを「参考文献の見出しの直前のページ」と定め、参考文献と付録を除外すると明記する。FR2.1 と FR4.2 の両方を直し、凍結版をこの定義で数えた本文ページ数を記録させる。 | Resolved (reviewer) |
| R-15 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > 制約（本文のページ数の項）、FR2.1、FR5.5 | Q7 と intent-statement は 10 ページを OpenReview の PDF で数えると定めるが、要件はページ数を手元の TeX Live と Overleaf の PDF で測る。OpenReview の PDF を生成・確認する受け入れ基準はどの FR にもない。手元と OpenReview でページ数が違えば、合格かどうか決められない。 | 10 ページの合否判定に使う PDF を 1 つに決める。OpenReview の PDF を最終判定とするなら、その確認を著者の作業として FR5.5 に加え、ページ数と版を記録する受け入れ基準を置く。手元の値は参考値と明記する。 | Resolved (reviewer) |
| R-16 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.1 と FR4.7 の受け入れ基準 | FR4.1 は 3 人の査読者のすべての指摘（約束の有無を問わない）への対応を求めるが、FR4.7 の受け入れ基準は約束した変更だけを対象にしている。約束していない指摘が対応表に載ったかを確かめる基準がない。「すべての指摘」の範囲（review2.md だけか、review.md を含むか）も定まっていない（Q2 B と Q12 B は review.md も参考にするとしている）。intent-backlog の B4（Must）にも完了の判定がない。 | 対象の指摘の一覧（査読者 ID と指摘番号）を 1 つの基準で作る。対応表の行数がその一覧と一致し、本文・付録のどちらの位置も持たない行が 0 件、という受け入れ基準を FR4.1 に加える。 | Resolved (reviewer) |
| R-17 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.2 と FR4.4 | FR4.4 は前回の赤字（コマンド 110 件、独立修正ブロック 101 件）を維持するよう求める。一方 FR4.2 は本文を 10 ページに収めるため文を削り、詳細を付録へ移す。削った文や移した文が以前の赤字ブロックにあった場合の扱い（赤字とコメントを残すか、削除を記録するか）が書かれていない。付録へ移した内容が「修正」として赤字になるかも不明。 | 次の 3 点を定める。(a) 移した内容は赤字ブロックと修正前の文のコメントを付けて付録に残す。(b) 削った文は、以前の赤字ブロックの中にあったものも含め、削除の記録（修正日時、対応する指摘、削除前の文）を対応表に残す。(c) 赤字の件数が減る場合は、減った件数と理由を記録する。これを受け入れ基準に加える。 | Resolved (reviewer) |
| R-18 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.2 の本文と受け入れ基準 | 「重要な結論」「撤回した主張」「限界」が本文に残っていることを確かめる基準があるが、どれが該当するかの一覧がない。受け入れ基準の「各項目」が何を指すか定まらず、検査できない。作業者の判断で項目を選べてしまう。 | 本文に残すべき結論、撤回、限界を ID 付きの一覧にする（出典は review2.md の回答と凍結版の本文の位置）。受け入れ基準は、その一覧の全件が本文の位置を持つこと、とする。 | Resolved (reviewer) |
| R-19 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR5.3 と Assumptions & Open Questions。上流: aidlc/spaces/default/intents/261116-jp-paper-review/ideation/scope-definition/intent-backlog.md > B7 の完了の判定と Assumptions | FR5.3 は英語版との差分を主の比較対象とし、「赤字の外の変更 0 件、または 1 件ずつ理由」を合格基準とする。日本語版と英語版は翻訳なので差分は大量に出る。翻訳による差と無断の修正を分ける方法や分類の基準がなく、件数が 0 にならない以上、合否を決められない。また、上流の intent-backlog は B7 の差分の基準を改稿前の日本語版にするという仮定を置き、その理由を「英語版との差分は翻訳の違いが混ざる」としている。FR5.3 はその逆を採るが、この上書きは Assumptions に記録されておらず、著者のゲート指示による上書きであることも書かれていない。 | 差分の分類区分（翻訳による差、内容の変更、赤字の内側）と各区分の判定方法を定める。合格基準は件数で書く（内容の変更の件数が 0）。B7 の仮定を上書きする旨と著者の指示の日付を Assumptions に記録する。凍結版との差分（FR1.1）は別の検査として残す。 | Resolved (reviewer) |
| R-20 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > 制約（研究内容と数値の妥当性の項） | 著者は研究内容と数値の妥当性を、要件の形式とは別に検証するよう求めた。要件はこれを 1 文の制約にとどめ、FR4.5 の数値の記録確認を参照するだけである。研究内容（主張の妥当性、比較の前提、限界の書き方）の検証は、担当、手順、合格基準、成果物のいずれも定まっていない。 | 研究内容と数値の妥当性の検証を独立の機能要件（例: FR6）として追加する。本文に残す主張ごとに、根拠（run_id、集計ファイル、査読コメント）と検証結果を記録する表を作り、未確認の主張を保留の一覧に載せる。未確認の主張が本文に残っていないことを合格基準とする。 | Unresolved |
| R-21 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.5 | FR4.5 は、結論を変えない再実験の値だけを本文に入れ、それ以外は付録に載せるとする。Q9 B が求める「本文では限界として触れる」の記述がない。確認できない数値の置き場所も、Q3 A では「指摘一覧で保留」、FR4.5 では `docs/jp_paper_review/pending_numbers.md` と 2 つある。 | 結論を変える再実験の値は付録に置き、本文に限界として 1 文触れる、と FR4.5 に加える。保留の置き場所を 1 つに決め、対応表から参照させる。 | Resolved (reviewer) |
| R-22 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR2.3 と FR5.2 の受け入れ基準 | 独立修正ブロック数は、基準値 101 件として共通の定義と FR5.2 の照合に使われる。一方で FR2.3 は、101 件を再現できないかもしれないと書いている。数え方が確定する前に、照合の合格基準を決められない。 | FR2.3 の数え方を確定し、その数え方で得た件数を基準値とする手順を書く。FR5.2 の基準は、その確定後の値に合わせる。 | Resolved (reviewer) |
| R-23 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR3.1 と FR3.2 | 「同分野」の採録論文の選び方（会議、年、トピック、検索方法）が定義されていない。20〜30 本という数だけでは、別の作業者が同じ集合を作れない。FR3.3 には独立した受け入れ基準がなく、FR3.2 の「スコアで推測する場合」の条件も曖昧。 | 対象の範囲（会議、年、分野の語）、選ぶ手順、除外の基準を書き、選んだ論文の一覧（ID と出典）を残す。FR3.3 の受け入れ基準（出典のない主張が 0 件、未確認の件数の記録）を加える。 | Resolved (reviewer) |
| R-24 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR2.2 | FR2.2 は参照先を「手元にある / 無い」で分類する。上流の仮定では、Overleaf に無いのは figures の PDF 4 点と tables の 1 ファイルだとしているが、要件はそれを確かめない。Overleaf に無いものを補う作業も受け入れ基準にない。 | 分類の列に「Overleaf にあるか（著者が確認）」を加え、Overleaf に無いものは著者がアップロードする一覧として残す。FR5.5 の確認の前提にする。 | Resolved (reviewer) |
| R-25 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > NFR2 と NFR3 | NFR2（results/、data/raw/、凍結版、backups/ を変更しない）と NFR3（GPU、SLURM、OpenReview への投稿をしない）に検査方法がない。FR1 は凍結版の SHA-256 だけを検査する。 | 作業の前後で results/、data/raw/、backups/ のファイル一覧とハッシュを記録し、差が 0 件であることを受け入れ基準にする。GPU 等を実行しなかったことは、実行ログの有無で確認すると書く。 | Resolved (reviewer) |
| R-26 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.7 | 対応表の「本文の位置（節・行）」の「行」が、.tex の行番号か PDF の行かを定めていない。修正後は両方とも変わるため、位置が後から分からなくなる。 | 位置を「節名」「修正後の .tex の行番号」「PDF のページ」の 3 つで書くと定める。 | Resolved (reviewer) |
| R-27 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR5.6 | 太字・斜体・スモールキャップの代替フォントで警告が 0 件になるかは未確認である。ならない場合、例外の承認が増え、0 件という合格基準が事実上達成できなくなる。 | 代替フォントを手元で試す手順を FR5.1 か FR2 に加え、結果を記録する。例外の記録様式（警告の文言、箇所、原因、理由、承認者、日時）を決める。 | Resolved (reviewer) |
| R-28 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR4.2 の本文の要件と受け入れ基準。同じ要件は intent-backlog の B6 と scope-document の「10 ページへの圧縮」にもある | 「本文だけで研究の内容が伝わるようにする」が、合否を決められない。受け入れ基準は本文の結論と参照の位置を見るだけで、読み手が研究内容を理解できたかを確かめる基準がない。B6 の完了の判定にも同じ言葉がある。 | 合否を決める形に直す。例えば、key_claims.md の C-n、T-n、L-n の各項目について、本文の該当文を読んで、その主張、前提、限界が読み取れることを 1 件ずつ記録する基準にする。確認の担当（著者以外の確認者を含めるか）も決める。 | New |
| R-29 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR5.3 の手順と受け入れ基準「記録のない差分が 0 件」 | 「基準に無い新しい差分」を取り出す方法が決まっていない。圧縮で行番号と段落が動き、翻訳の違いと内容の変更が同じ文に混在する。何を同じ差分とみなすかが決まらないため、0 件という基準を検査できない。 | 照合の単位（節、段落、図表の ID など）と、同じ差分とみなす規則を定める。その対応キーを english_diff.md に残し、新しい差分を数える手順を書く。 | New |
| R-30 | Major | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > 制約「本文のページ数の最終判定」、FR5.7、Assumptions & Open Questions の「未確定（著者に確認）」 | 10 ページの最終判定に使う OpenReview の提出 PDF が、日本語版について得られるかが未確認である。Q1 と Q8 では ICLR への投稿は英語版（iclr2027_conference.tex）とされており、OpenReview に出る PDF は英語版の可能性がある。さらに Assumptions は「Overleaf の PDF を暫定の判定とする」と書くが、FR5.7 は「得られなければ最終判定は未了」と書き、二つの扱いが食い違う。 | 著者に確認する質問として出す。(a) OpenReview に日本語版の PDF を載せる手段があるか、(b) 無ければ最終判定をどう扱うか。確認結果に合わせて FR5.7、制約、Assumptions の文言を一つに揃える。 | New |
| R-31 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > Assumption Confirmation | 受理の範囲が「2 つ目と 3 つ目の [assumption]」とだけ書かれ、1 つ目（完了基準のエンジン）の扱いが読み取れない。requirements-analysis-questions.md では 4 件すべて A（Accept）で受理されている。 | 受理された仮定を 4 件とも名前で挙げ、受理の記録と一致させる。 | New |
| R-32 | Minor | aidlc/spaces/default/intents/261116-jp-paper-review/inception/requirements-analysis/requirements.md > FR6.2 と FR6 の受け入れ基準「検証済みを示す表現」 | 「確認した」「再現した」などの検索語が定義されていない。「確認した」は通常の記述にも現れるため、検索の結果を一件ずつ判定する手順が必要だが、その手順が無い。 | 検索語の一覧と、ヒットを判定する手順（対象の項目に紐づくかどうか）を書く。 | New |

> R-01 Reviewer note: 本文から外す約束の優先度（Must と Should の区分）が無い。付録へ移した項目の理由を記録する欄も、move_log（FR4.8）に無い。FR4.7 の理由は保留の場合だけ。

> R-02 Reviewer note: 解釈の記録（Assumptions）で要件を正とすると決めたが、intent-statement の成功基準「review2.md の各指摘への対応が本文に入っている」は文言を変えていない。両方を同じ文言にする指示は未対応。

> R-03 Reviewer note: 差分の基準を英語版にし、B7 の上書きを著者の Q10 の回答と 2026-11-17 のゲートに帰属させた（Assumptions）。

> R-04 Reviewer note: FR5.1 と FR5.6 で、フォント関連の警告 0 件を数える基準にした。

> R-05 Reviewer note: FR5.5 で手元と Overleaf の判定を分け、版、ページ数、ログ件数を overleaf_check.md に記録する。

> R-06 Reviewer note: FR5.4 で Overfull と Float too large の 0 件を定めた。

> R-07 Reviewer note: 共通の定義と FR5.7 で、OpenReview の提出 PDF を最終判定、手元を事前検証と分けた。

> R-08 Reviewer note: FR2.2、FR2.4、FR3.2、FR4.1、FR4.3、FR4.6 にそれぞれ判定できる受け入れ基準が付いた。

> R-09 Reviewer note: 共通の定義で 110 件（コマンド数）と 101 件（独立修正ブロック）を単位別に分けた。

> R-10 Reviewer note: Q11 の回答欄は C のまま。要件は [Q11] と [Q13 B] を混在して引用している（FR2.6、FR5.6、共通の定義）。Q13 で置き換えた旨は Assumptions にあるが、引用の揃えがない。

> R-11 Reviewer note: FR2.5 で手元の TeX Live の確認を要件にした。

> R-12 Reviewer note: [RE] を Sources で定義し、FR4.4 に修正日時の書式、FR4.5 に保留の置き場所を書いた。

> R-13 Reviewer note: 「作業の種別とスコープの扱い」の節で bugfix の既定要件の読み替えを書いた。

> R-14 Reviewer note: 本文の終わりを参考文献の見出し直前と定め、898 行と 902 行の順序も記録した（確認済み）。

> R-15 Reviewer note: 最終判定の PDF を OpenReview の提出 PDF に一本化した。ただし入手できるかは未確認（新規 N-3）。

> R-16 Reviewer note: FR2.4 で 3 人の全指摘を ID 付きの一覧にし、FR4.7 で行数と一致させる基準を置いた。

> R-17 Reviewer note: FR4.4 と FR4.8 で、移動、削除、赤字の件数の減少を記録する基準を置いた。

> R-18 Reviewer note: FR2.7 で C-n、T-n、L-n の ID 付き一覧を作り、抜けが 0 件の基準を置いた。

> R-19 Reviewer note: FR5.3 に 3 区分の分類と手順を置いた。B7 の上書きを Assumptions に記録した。照合方法は新規 N-2 で扱う。

> R-20 Reviewer note: FR6 で根拠と検証状態の区分と手順を定めた。ただし、主張の妥当性、比較の前提、限界の書き方を検証する要件がない。R-20 の「未確認の主張を本文に残さない」は、FR6.2 の開示方式に置き換わっており、この置き換えは著者の指示と整合する。

> R-21 Reviewer note: FR4.5 で、結論を変える再実験値は付録に置き本文で限界として触れると定め、保留の置き場所を 1 か所にした。

> R-22 Reviewer note: FR2.3 で数え方を先に確定し、その基準値を FR5.2 が使う手順にした。

> R-23 Reviewer note: FR3.1 で範囲、手順、除外、各年 5 本以上、20〜30 本を定めた。

> R-24 Reviewer note: FR2.2 に「Overleaf にあるか」の列と、著者がアップロードする一覧を加えた。

> R-25 Reviewer note: NFR2 で前後のハッシュ比較の記録を、NFR3 で実行コマンドの記録による確認を定めた。

> R-26 Reviewer note: FR4.7 で位置を節名、修正後の .tex 行番号、PDF ページの 3 つで書くとした。

> R-27 Reviewer note: FR2.6 で代替フォントの試行を、FR5.6 で例外の記録様式（文言、箇所、原因、理由、承認者、日時）を定めた。

### Summary

全体として、前回の 27 件のうち 22 件は解消されている。特に、ページ数の数え方、赤字の単位、フォント警告、OpenReview の PDF の扱い、保留の置き場所は要件の形になった。ただし、Major が 5 件（R-01、R-20、N-1、N-2、N-3）残るため NOT-READY とする。最も重いのは、10 ページの最終判定に使う PDF が日本語版について得られるかが未確認なことと、「本文だけで研究の内容が伝わる」という品質の要件に合否の基準が無いことである。Critical の指摘は無い。
