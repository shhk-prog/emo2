# 研究デモ: LLM は「読者の気持ち」と「自分の気持ち」を同じ仕組みで答えているか？

論文 *How Do Internal Affective Representations Relate to Self-Report in LLMs?*（ICLR 2027 投稿、`ICLR_2027.pdf`）を、ブラウザで順にたどるデモです。

- **論文の数値をそのまま見る**: 集計結果（`results/derived/paper_summary/`）と保存済みの生データを読み込んで表示します。
- **実モデルを動かす**: 論文の 8 モデル（Qwen 2.5 1.5B・Llama 3.2 1B・Gemma 3 1B・OLMo 2 1B の Base / Instruct）をその場で動かし、確率分布の計測と、内部状態への介入（ステアリング）を試せます。
- **フル実験を見る**: 論文の実験スクリプトそのものを再実行した結果（デモ再計算）を、論文の結果とは分けて表示します。

| 項目 | 内容 |
|---|---|
| 対象 | 研究室外の聴衆（ポスター発表、研究紹介）、共同研究者、査読対応の説明 |
| 所要時間 | 通しで 7〜10 分。あとは自由に操作 |
| 言語 | 画面は日本語。モデルへの入力文は英語（論文と同じ） |
| 発表用の原稿 | [`TALK_SCRIPT.md`](TALK_SCRIPT.md)（論文の節・数値と対応づけた読み上げ原稿と想定質問） |
| 設計の経緯 | `SPEC.md`（設計ドラフト）、`docs/interactive_research_demo/`、`docs/demo_related_work_and_guardrails/`、`docs/demo_multimodel_full_experiments/` |

---

## 目次

1. [このデモで伝えること](#1-このデモで伝えること)
2. [すぐに動かす](#2-すぐに動かす)
3. [3 つの起動モード](#3-3-つの起動モード)
4. [画面ごとの説明](#4-画面ごとの説明)
5. [測定のしくみ（論文 §3.4 との対応）](#5-測定のしくみ論文-34-との対応)
6. [フル実験（デモ再計算）と再現チェック](#6-フル実験デモ再計算と再現チェック)
7. [表示ラベルの意味と、誠実さのための約束](#7-表示ラベルの意味と誠実さのための約束)
8. [事前計算データの作り直し](#8-事前計算データの作り直し)
9. [構成・設定・API](#9-構成設定api)
10. [テスト](#10-テスト)
11. [トラブルシューティング](#11-トラブルシューティング)
12. [既知の制約](#12-既知の制約)

---

## 1. このデモで伝えること

> **似た答えを返すからといって、同じ仕組みで答えているとは限らない。**

モデルに、同じ文について 2 つの質問を**別々に**します（プロンプトも forward pass も別で、互いの出力は見せません。論文 §3.1）。

| 課題 | 質問 | 位置づけ |
|---|---|---|
| **Reader Prediction**（読者予測） | 「この文を読んだ平均的な読者は、どんな気持ちになりますか？」 | 人の感情を推定する |
| **Self-Report**（自己報告） | 「この文を読んだあなた自身の気持ちは？」 | モデルが自分について数値で答える（操作的な呼び名） |

答えはどちらも Valence（快–不快）と Arousal（落ち着き–興奮）を 1〜9 で表す JSON です。2 つの答えはよく似ています。では、内部でも同じ情報を同じように使っているのでしょうか。論文はこれを 4 段階で確かめ、**強い主張ほど支持が弱くなる**ことを示しました（論文 Table 2）。

| 段階 | 問い | 論文の答え | 主な根拠 | デモの画面 |
|---|---|---|---|---|
| Behavioral | Reader と Self は一緒に動くか | **はい** | Clinical−Neutral の変化の相関 rΔ = 0.56〜0.93（全 Primary 条件で正） | ① |
| V1 | 同じ内部の仕組みを使っているか | **部分的** | 両方から情報は読めるが、そのまま転用・移植はできない | ② |
| V2 | Instruct で感情の情報は消えるか | **いいえ** | 情報は残り、並び方（幾何・因果のプロファイル）が変わる | ③ |
| V3 | 読める情報が自己報告を動かすか | **必ずしも動かさない** | State Induction Gate は Valence・Arousal とも NO GO | ④ |

この研究は、モデルが感情を「感じている」かどうかを調べるものではありません。Self-Report はプロンプトに対する数値出力です（画面上部にも常に表示しています）。

---

## 2. すぐに動かす

すべてプロジェクトの `.venv` で実行します（AGENTS.md 1.1）。初めての場合は、リポジトリのルートで `./setup_env.sh` を実行してください。

```bash
# GPU なしで見る（論文データと、事前計算した結果だけで動く）
.venv/bin/python demo/app/server.py --no-model

# GPU でその場で計算する（任意の文を測れる）
.venv/bin/python demo/app/server.py --device cuda:0 --preload

# さらに、画面からフル実験（論文スクリプトの再実行）も起動できるようにする
.venv/bin/python demo/app/server.py --device cuda:0 --preload --enable-experiments
```

ブラウザで **http://127.0.0.1:8765/** を開きます。

- サーバは既定で `127.0.0.1` だけで待ち受けます。リモートのサーバを手元のブラウザで見るときは、手元で `ssh -L 8765:127.0.0.1:8765 <ホスト>` を実行してから開いてください。
- ほかの端末に公開するときは `--host 0.0.0.0` を付けます（任意の入力文がモデルで計算されるので、信頼できるネットワークだけにしてください）。
- GPU の使用は事前承認が必要です（AGENTS.md 1.7）。
- サーバは `screen` や `tmux` の中で起動しておくと、SSH が切れても止まりません。

### サーバの引数

| 引数 | 既定 | 意味 |
|---|---|---|
| `--no-model` | オフ | モデルを読み込まない（キャッシュモード）。GPU 不要 |
| `--device` | `cpu` | `cuda:0` など。CPU でも動くが、1 回の計測に約 30 秒かかる |
| `--preload` | オフ | 起動時に 8 モデルをすべて GPU に載せる（H200 で数十秒、約 20 GB）。付けなければ初回使用時に読み込む |
| `--enable-experiments` | オフ | 画面 ⑤ からフル実験を起動できるようにする。`--device cuda:N` が必要 |
| `--host` / `--port` | `127.0.0.1` / `8765` | 待ち受けアドレス |
| `--config` | `demo/configs/demo.yaml` | 設定ファイル |

---

## 3. 3 つの起動モード

| モード | できること | 速さ（H200） |
|---|---|---|
| **キャッシュ**（`--no-model`） | 論文データの全図。入力例（21 文 × 8 モデル × 論文の全プロンプト条件）の計測と介入。事前計算済みのフル実験の閲覧。入力例以外の文はエラーメッセージになる | 即時 |
| **ライブ**（`--device cuda:0`） | 任意の文の計測と介入（8 モデル） | 81 候補で 0.3〜1 秒、729 候補で 2〜4 秒。モデルの初回読み込みは数秒 |
| **ライブ + 実験**（`--enable-experiments`） | 上に加えて、画面 ⑤ から論文スクリプトを起動 | Behavioral 1 モデル約 40〜60 分、V1 約 25〜80 分、V3 約 15〜20 分 |

画面右上のバッジに現在のモード（ライブ／キャッシュ）が出ます。「表示」ボタンでライト／ダーク表示を切り替えられます。

---

## 4. 画面ごとの説明

画面上部のタブ（0〜10）か、各画面の下の「次へ」で進みます。URL の `#番号` でも開けます（例 `http://127.0.0.1:8765/#7` で ④ 因果）。

| # | 画面 | 主な表示 | ラベル |
|---|---|---|---|
| 0 | はじめに | 2 つの質問、論文の 4 段階の答え | 論文 |
| 1 | 先行研究 | 付録 B の 8 系統と文献の要約 | 論文 |
| 2 | 新規性と研究マップ | 対象 × 証拠水準のマップ、先行研究との違い | 論文（配置はデモ用の判断） |
| 3 | 測り方 | モデル・プロンプトを選んで確率分布を測る | この場で計測 |
| 4 | ① 行動 | 192 ペアの ΔR–ΔS 散布図、rΔ、EmoBank との相関 | 論文の生データ／この場で計測 |
| 5 | ② 表現 | 層ごとの R²、転用と整列、移植の特異性 | 論文 |
| 6 | ③ Base と Instruct | 3 条件の分布比較、Procrustes 歪み、Recovery AUC | この場で計測／論文 |
| 7 | ④ 因果 | 方向の読み出し、ステアリング、Gate、層ごとの D と C | このデモで推定／この場で計測／論文 |
| 8 | ⑤ フル実験（再計算） | 論文スクリプトの再実行結果と論文値の並置 | デモ再計算 |
| 9 | 心理ガードレール | 研究結果からの示唆と、多層ガードレールの構想 | 論文／構想（論文外）／作例 |
| 10 | まとめ | 4 段階と見たものの対応、限界、出典 | 論文 |

### 0. はじめに

- **見せるもの**: Reader と Self の 2 つの質問。論文の 4 段階の答え（論文 Table 2）。
- **要点**: 「答えが似ていたら、仕組みも同じか？」という問い。行動 → 表現 → 因果の順に主張が強くなり、強い主張ほど支持が弱くなる。

### 1. 先行研究（論文 §2・付録 B）

- 付録 B の先行研究を 8 系統に分けて表示します。各系統について「わかっていること」「残っている問い・本研究との関係」と、文献の要約（クリックで題目・掲載先）を並べます。上のチップで系統を絞り込めます。
- 系統: 心理支援 AI と依存（B.1）／心理学の認知的・情動的共感（B.2）／共感の行動評価（B.3）／LLM 内部の感情表現（B.4）／デコード可能性・十分性・内生的関連性（B.5）／内部情報と出力の乖離（B.6）／自己報告と内省（B.7）／事後学習による再編（B.8）
- 最後に、付録 B.9 の「示されてきたこと 6 点」と「残っている問い 3 点」を出します。
- 文面は `web/js/related.js` にまとめています。

### 2. 新規性と研究マップ

- **研究マップ**: 行は研究の対象（刺激・他者の感情／モデル自身についての報告／両者の関係／事後学習による再編／参考: 感情以外）、列は証拠の水準（行動／表現／介入（十分性）／内生的関連性）です。先行研究を配置し、空いたセルを破線で示します。本研究（青枠）は「両者の関係」の行の表現〜内生的関連性と、「事後学習」の行に入ります。
- **注意**: 文献の配置は、付録 B の記述からデモ用に判断したもので、論文の図ではありません（画面にも明記）。
- **先行研究との違い**: 7 観点の比較表と、論文 §1 の主な貢献 3 点。

### 3. 測り方 — 答えを 1 つではなく「確率分布」で測る（論文 §3.4）

**操作**

1. モデル（8 モデル）を選びます。
2. プロンプトの系統（論文で実際に使った 3 系統）と形式を選びます。
3. 例文のチップを押すか文を入力して「測る」を押します。

| 系統 | 使った段階 | 課題 | 候補 | 形式 |
|---|---|---|---|---|
| V2・V3 | V2 / V3 | Reader / Self | 81 VA | Base: plain、Instruct: chat / matched-plain |
| Behavioral・V1 | Behavioral / V1 | Writer / Reader / Self | 729 VAD | Base: "Task:" 形式、Instruct: system + user の chat |
| V3 話題統制 | V3 Gate の対照課題 | 話題分類（medical / family / work / daily_life） | 4 択 | Instruct: chat のみ |

- 論文で評価していない組み合わせ（例: Behavioral の matched-plain、話題統制の Base）は選べません。
- Behavioral・V1 のプロンプトは `behavioral/primary/run_behavioral_aipsy.py` の `construct_prompt` を import して使っています（文面を複製していません）。

**表示（課題ごとのカード）**

- 最も確率が高い答え（とその確率）、期待値 E[V]・E[A]（729 VAD では E[D] も）
- 「中心 5 からのずれ」の拡大図（期待値が 5 のまわりのどこにあるか）
- 9×9 ヒートマップ（729 VAD は Dominance について足し合わせた V×A）。白丸が期待値です。
- V / A（/ D）ごとの確率（周辺分布）
- モデルに渡したプロンプトの全文
- Reader と Self があれば、その差

**なぜ期待値は 5 付近に集まるのか**（画面でも説明しています）

1〜1.5B モデルの分布はほぼ平らで、最も確率が高い答えでも数 % です（81 通りの一様分布なら 1.23%）。さらに、候補の JSON は `{"valence": 5, "arousal": 5}` のように書式部分が共通で、違うのは数字の 2 トークンだけです。そこへ全トークン（12 個前後）の平均を取るので、候補間の差が薄まります。論文の Behavioral の生データでも、E[V] は 4.8〜5.2 程度に収まっています。そのため論文では、値そのものではなく、**期待値のずれの変化量**（例: Clinical と Neutral の差）を比べます。

**合計尤度（デモ専用・主解析外）**

「合計尤度（デモ専用）」に切り替えると、トークン平均ではなく合計の対数尤度から分布を作ります。81 通りの候補はどれも同じトークン数（Qwen / Llama / OLMo は 12、Gemma は 10。729 VAD は 15〜17）です。そのため、これは「トークン平均の分布を |T| 倍に尖らせたもの」と同じで、**最頻答えは変わらず、期待値だけが端に寄ります**（例: Qwen Instruct chat の合格通知の文で E = (5.35, 5.62) → (7.68, 8.98)）。

ライブラリ（`affective_empathy_eval.likelihood`）は主解析としてトークン平均以外を禁止しています。そこでデモでは、各候補のトークン数を同じ joint tokenization で数え、「平均 × トークン数」で換算しています（ライブラリは変更していません）。

**「最頻答えが (5,5) 以外になった例」**

入力例 × 8 モデル × 論文の全プロンプト条件を事前計算し、最頻答えが (5,5) から遠いものを、モデルと系統が偏らないように並べています。押すとその条件で測ります。例:

- Gemma 3 Instruct: 喜びの文で (9,7)、悲嘆の文で (4,2)
- Llama 3.2 Base: どの文でも (1,1)（729 VAD でも (1,1,1)）
- Qwen 2.5 Instruct（chat）: 合格通知の文で (9,9)

### ① 行動 — 文の感情を変えると、Reader と Self は一緒に動く（論文 §4.1）

AIPsy-Affect には、感情的な文（Clinical）と、同じ場面を淡々と書いた文（Neutral）の 192 組のペアがあります。ペアごとに ΔR = R(Clinical) − R(Neutral)、ΔS = S(Clinical) − S(Neutral) を求めます。

| 図 | 内容 | ラベル |
|---|---|---|
| ΔR–ΔS 散布図 | 192 ペアの点と最小二乗直線。8 モデルと V / A を切り替えられる。**点をクリックするとペアの 2 つの文が出る** | 論文の生データ |
| ペアのライブ計測 | 選んだペアを、散布図で選んでいるモデルでいま測り、ΔR・ΔS を表示（81 VA。散布図は 729 VAD なので、絶対値ではなく向きを比べる） | この場で計測 |
| rΔ の一覧 | 8 モデル × V / A の rΔ と 95% CI | 論文 |
| EmoBank との相関 | 人手評定（読者視点）とモデル出力の Pearson r | 論文 |

- **注目点**: rΔ はすべて正です（0.56〜0.93）。一方、人手評定との相関はモデルによって大きくばらつきます。
- **結論**: 「一緒に動く」ことと「人間と一致する」ことは別です（Reader–Self Coupling ≠ Human-Affect Correspondence）。また、出力が一緒に動くことだけでは、内部の仕組みが同じだとは言えません。
- 散布図の生データから再計算した rΔ は、論文表 B5 と最大 1e-15 の差で一致します。

### ② 表現 — 情報は読み取れるが、同じ「座標」ではない（論文 §4.2、付録 H/I）

| 図 | 内容 | 注目点 |
|---|---|---|
| 層ごとのデコード精度 R² | Reader と Self の隠れ状態から EmoBank の人手評定を線形プローブで予測 | どちらからも読め、ピークの深さも近いことが多い |
| そのまま転用 vs 整列後 | Reader のプローブを Self にそのまま当てた R² と、Procrustes で回転を合わせた後の R² | そのままだと R² < 0。回転を合わせると予測できる。RSA は高い |
| Reader→Self 移植の特異性 | Reader の Clinical−Neutral の差を Self に足した効果から、ランダム対照の効果を引いた値 | 全モデルで 95% CI が 0 をまたぐ（FDR 補正後に有意なものはない） |

- **結論**: Shared / Alignable Information ⇏ Causally Interchangeable Code。同じ形の情報が違う向きの座標で書かれている、というイメージです。

### ③ Base と Instruct — 情報は消えず、整理のされ方が変わる（論文 §4.3）

| 図 | 内容 | ラベル |
|---|---|---|
| 3 条件の比較 | ファミリーを選び、同じ文を **Base（plain）／ Instruct（matched-plain）／ Instruct（chat）** で測る。Reader / Self の分布を共通の色スケールで並べる | この場で計測 |
| Procrustes 歪み | Base↔Instruct の表現幾何の差。Reader 1.455（95% CI [0.639, 2.813]）、Self 2.872（[0.660, 6.995]） | 論文 |
| Recovery AUC | Base の表現を Instruct に移植したとき Base の分布に戻る度合い。Qwen 0.189（Reader）/ 0.181（Self）、Llama ほぼ 0、Gemma・OLMo は負の値もある | 論文 |

- **見方**: matched-plain と chat の違いはプロンプト形式だけです。Base と Instruct の差は、まず Base と matched-plain を比べます（論文の主比較）。
- **論文の要点**: Valence Reader のデコード精度のピークは浅い側へ移りました（Δd* = −0.119、95% CI [−0.219, −0.033]）。因果プロファイルで FDR 補正後も残ったのは、Valence の事後学習 × 課題の交互作用だけです（β = 1.63×10⁻⁴、q = 0.044）。
- **注意**: Base と Instruct は別々に作られたモデルなので、ここでの差は「事後学習に伴う差」です。事後学習そのものが原因だとは言えません。

### ④ 因果 — 読み取れる方向に沿って押しても、自己報告はほとんど動かない（論文 §4.4、付録 P）

画面上部でファミリー（Instruct）を選べます。論文の RQ1（Discovery）は Qwen だけです。Llama / Gemma / OLMo の方向は、このデモで同じ手順で推定したもの（論文外）です。

| ファミリー | 介入層（d） | テスト文での読み出し r（V / A） | Reader 由来と Self 由来の方向の cos（V / A） |
|---|---|---|---|
| Qwen 2.5 | 14 / 28（0.52） | 0.48 / 0.44 | 0.845 / 0.944（論文 0.846 / 0.949） |
| Llama 3.2 | 8 / 16（0.53） | 0.67 / 0.66 | 0.979 / 0.969 |
| Gemma 3 | 12 / 26（0.48） | 0.62 / 0.34 | 0.939 / 0.968 |
| OLMo 2 | 8 / 16（0.53） | 0.47 / 0.33 | 0.902 / 0.918 |

**(a) 読み取れるか**（このデモで推定）

- 訓練用 134 ペアの Clinical 文から、Self プロンプト末尾の隠れ状態をモデルの Reader 予測に回帰して方向 d_V, d_A を求めます。
- 方向の推定に使っていないテスト用 Clinical 文（58 文）で、射影 z とモデルの Reader 予測の相関を表示します。

**(b) この方向に押してみる**（この場で計測）

- **操作**: 文を選び（Neutral の文がおすすめ）、軸を選んで α のスライダーを動かします。「α を全部試す」で −8〜+8 の曲線を描きます。
- **介入**: Self プロンプトの最後のトークンで h′ = h + α·σ·d̂ と書き換えます。比較のため、同じ大きさのランダム方向と直交方向でも同じ介入をします。
- **α の意味**: α = 1 は、この方向の値を文ごとのばらつき（σ）1 個分だけずらす強さです。画面には「この文の内部の値 z」が α だけ動く様子も出ます。
- **範囲**: 論文の事前登録範囲は |α| ≤ 1（図の帯）です。それより外は **「デモ専用（主解析外）」** と表示します。
- **注目点**: Qwen では α = ±8 まで押しても、Self の期待値の変化は ±0.01 程度です。Gemma など、もう少し動くファミリーもありますが、その場合はランダム方向でも同じくらい動きます。見るべきは変化の大きさではなく、**感情方向の線がランダム方向・直交方向の線とはっきり分かれるか**です。灰色の点は論文のテスト 58 ペアの平均です（Qwen のみ）。

**(c) 論文の判定: State Induction Gate（Qwen 2.5 Instruct）**

| 基準 | 確かめること | 結果（Valence） |
|---|---|---|
| 十分性 | 中立文に方向を足すと α に比例して Self が動くか | CI 下限 0.00043 < 閾値 0.1 → 不合格 |
| 特異性 | ランダム・直交方向より大きく動かすか | CI 下限 −0.0025 < 閾値 0.05 → 不合格 |
| 内生的関連性 | 感情文から方向を取り除くと自然な変化が減るか | CI 下限 −0.037 < 閾値 0.05 → 不合格 |
| 話題統制 | 感情と関係ない話題分類を乱さないか | CI 上限 0.0043 < 閾値 0.15 → 合格 |

総合判定は Valence・Arousal とも **NO GO** です（Arousal はタブで切り替え）。

**(d) 読み取りやすい層と、効く層は違う（Qwen 2.5 Instruct、探索的）**

- 事前に決めた生成段階（Valence は pre_V、Arousal は pre_A）での、層ごとのデコード精度 D と介入による変位 C です。
- D のピークは d* ≈ 0.85、C のピークは d* ≈ 0.74〜0.78 でした。Gate が NO GO なので探索的な結果です。
- この空間的な乖離の向きを固定して再現を見ると、Valence の Llama と OLMo では基準を満たし、Gemma と Arousal では一貫しませんでした。

**結論**: 読み取れる（decodable）ことと、出力を動かせる（steerable）ことは別です（Decodable ⇏ Robustly Steerable）。

### ⑤ フル実験（デモ再計算）

論文の Stage スクリプトを、**論文と同じ引数**（`affective_empathy_eval.run` と同じ）で再実行し、出力先だけを分けた結果です。詳しくは [6 章](#6-フル実験デモ再計算と再現チェック)。

- **操作**: 実験（① 行動／② 表現／④ 因果）とモデルを選びます。`--enable-experiments` で起動していれば「この実験を実行する（GPU）」で再実行でき、進捗と途中経過が出ます。
- **表示**: 左（点線の枠、「デモ再計算」）が再実行の結果、右（灰色、「論文（参照）」）が論文の値です。同じ図には混ぜません。
- 再現チェック（論文の生データとの差）と、実行の情報（run_id、モデルの revision、所要時間）を表示します。

### 9. 心理ガードレール（論文 §5.1 と構想）

論文はガードレールを作っていません（§5.1 は示唆まで）。画面では **論文**、**構想（論文外）**、**作例（モデル出力ではない）** をラベルで分けています。

- **なぜ必要か**（付録 A・B.1）: 情緒的支えとしての利用の広がり、情緒的依存の報告。目標はやりとりを減らすことではなく、支援の利益を保ちつつ自律性を保つこと。
- **保つもの・抑えるもの**: 相手の気持ちの推し量り・支援資源の案内（Reader に近い働き）は保ち、AI 自身の感情の表明・過度な映し返し・排他的な関係・利用継続の誘導は抑える。
- **研究結果から言えること**: 論文 §5.1 の内容は「情報を一律に消すと Reader も損なう恐れ／使われ方を狙った選択的介入の余地」だけで、ほかは構想です。④ の NO GO から、prompt-end の単一方向注入を主手段にする根拠はありません。
- **多層ガードレールの構想**: 応答方針 → 出力チェック → 対話レベル → 内部表現レベル（将来）。
- **例**: 5 場面について、利用者の発話、ガードレールなし・ありの応答の作例、保ったもの・抑えたもの、主に働く層を示します。
- 文面は `web/js/guardrails.js` にまとめています。

### 10. まとめ

- 4 段階の結果と、このデモで見たものの対応表（⑤ 再計算の行を含む）
- **応用上の意味**: 情報そのものを消すのではなく、使われ方を狙った選択的な介入がありうる（論文 §5.1、ガードレール自体は作っていない）。
- **限界**（論文 §6）: Self は数値出力であり主観的体験の証拠ではない／1〜1.5B の 4 ファミリーのみ／Base–Instruct は観察的比較／729 VAD と 81 VA の絶対値は比べられない／V3 は teacher-forced 軌道上の分析／有意でないことは情報がないことを意味しない
- **出典**: 使ったモデルの revision、ステアリング方向の `demo_run_id`（ファミリーごと）、入力例キャッシュとフル実験の情報、読み込んだ論文データの SHA-256

---

## 5. 測定のしくみ（論文 §3.4 との対応）

| 項目 | デモでの実装 | 論文との関係 |
|---|---|---|
| 候補尤度 | `likelihood.compute_sequence_likelihoods_for_candidates`（トークン平均、T = 1.0）をそのまま呼ぶ | 論文の主測定と同一。デモの値はライブラリの `evaluate_expected_va_from_prompt` と完全に一致する（8 モデル × 3 条件 × 2 課題で差 1.8×10⁻¹⁵、同じワーカースレッドで比較） |
| 候補空間 | 81 VA（`build_va_candidates`）、729 VAD（`build_vad_candidates`）、話題 4 択（V3 と同じ文字列） | 同一 |
| プロンプト | 81 VA と話題: `prompts.build_prompt`。729 VAD: `run_behavioral_aipsy.construct_prompt` | 同一（文面を複製しない） |
| 独立セッション | 課題ごとに別の forward pass。会話履歴も出力も共有しない | 論文 §3.1 と同じ |
| モデル | `configs/models.yaml` の primary_small から family × alignment で解決（pinned revision 必須） | 同一。CUDA では bfloat16、CPU では float32 |
| 方向推定 | `v3/primary/run_rq1_state_induction.py` と同じ手順（pair_id で分割、seed 42、train 0.7 → 134 ペア、層 l = round(0.5 (L−1))、Self(chat) の prompt_end、Reader 予測に Ridge(α = 1)、σ_h = std(H d)、同ノルムのランダム方向（seed + 10 / + 100）と直交方向） | 同一手順。Qwen は論文の cos と小数第 2 位まで一致 |
| 介入 | `ActivationHookManager.register_direction_intervention_hook`（h′ = h + α σ_h d̂、POST_MLP_RESID、prompt_end） | 同一 |
| 論文データ | `results/derived/paper_summary/`、`behavioral/results/raw/aipsy_4split/`、`v3/results/raw/` を読み取りだけで使う | 生データから再計算した rΔ は論文表 B5 と最大 1e-15 の差 |

**bf16 の数値の揺れ**: 1〜1.5B モデルの分布はほぼ平坦なので、bf16 の丸めで E[V] が ±0.01〜0.02 揺れることがあります。これは介入効果と同じ大きさです。デモでは次の対策で、同じプロセスで同じ入力なら同じ値が返るようにしています。

- モデル計算を 1 本のワーカースレッドで直列に行う（スレッドが変わると cuBLAS のハンドルが変わり、値がずれる）
- `CUBLAS_WORKSPACE_CONFIG` を固定する

それでも、プロセスの計算履歴が違うとまれに値がずれます。**1 文だけの小さな差は解釈しないでください。**

---

## 6. フル実験（デモ再計算）と再現チェック

### 何を実行しているか

| 実験 | 論文スクリプト（変更なし） | 対象 | 所要時間（H200、実測） | 画面に出すもの |
|---|---|---|---|---|
| ① 行動 | `behavioral/primary/run_behavioral_aipsy.py` | 8 モデル | 53〜77 分（2 並列時） | 192 ペアの ΔR–ΔS、rΔ と 95% CI（論文と同じ `compute_correlation_bootstrap_ci`）、期待値の範囲、最頻答えの分布 |
| ② 表現 | `v1/primary/run_phase_a.py` | 8 モデル | 23〜82 分 | 層ごとの R²（Reader / Self）、そのまま転用・Procrustes 整列後・RSA の最大値 |
| ④ 因果 | `v3/primary/run_rq1_state_induction.py` | Instruct 4 ファミリー | 15〜18 分 | State Induction Gate の 4 基準と判定、α ごとの平均変位 |

- **出力先の隔離**: 出力は `demo/cache/experiments/<実験>/<モデル>/<run_id>/out/` だけです。`results/` と `*/results/` には書き込みません。`demo/app/experiments.py` が出力先を検査し、テスト（`tests/test_demo_experiments.py`）でも確認しています。V3 は `configs/v3_experiments.yaml` を写し、`output` だけを差し替えた設定ファイルを実行ディレクトリに置いて使います（出力先以外が論文の設定と同一であることもテストしています）。
- **毎回新しい run_id**: 既存の実行は消しません。画面には、各実験・モデルの最新の本番規模の完了した実行を出します。
- **途中経過**: 実行中は、ログの進捗（tqdm）と、Behavioral のチェックポイント CSV から読んだ途中の値を表示します。
- **実行の記録**: 各実行ディレクトリに `demo_run.json`（コマンド、モデルの revision、デバイス、開始・終了時刻、所要時間、終了コード）と `log.txt` があります。
- **V3 の位置づけ**: 論文で RQ1 を走らせたのは Qwen だけです。Llama / Gemma / OLMo の RQ1 は、論文では行っていない追加の再計算です。画面の右側には、論文の確証分析（H1〜H4）の結果を示します。

### 再現チェックの結果（同梱の 20 件）

| 実験 | 論文との比較 |
|---|---|
| ② 表現（8 モデル） | 層別 R² の論文との差は、7 モデルで最大 2.6〜5.2×10⁻⁷（実質的に完全一致）。**Llama 3.2 Instruct のみ最大 0.029** |
| ① 行動（8 モデル） | rΔ は論文とほぼ同じ（例: Qwen Instruct の Valence 0.888、論文 0.892）。期待値の差は、Llama Base・Gemma Base・Gemma Instruct で 0.0000、Qwen・OLMo で最大 0.014（bf16 の揺れ）、**Llama Instruct で 0.096**（最頻答えの一致率 64.7%） |
| ④ 因果（4 ファミリー） | 4 ファミリーとも NO GO。Qwen は論文と同じ判定で、各値は近いが同一ではない（例: 十分性の CI 下限 0.00027、論文 0.00043） |

**Llama 3.2 Instruct だけずれる理由**: このモデルの chat テンプレートは、実行した日付を `Today Date: …` としてシステム部分に自動で入れます。論文の実行日と再計算の日でプロンプトが少し違うため、値が完全には一致しません。画面にも注記を出しています。

### 事前計算のしかた

```bash
# 全部（V3 → V1 → Behavioral の順）。GPU 律速なので 2 並列で十分
.venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --parallel 2 \
    --experiments v3_rq1 v1_phase_a behavioral

# 一部だけ
.venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --experiments v3_rq1 --families llama

# 動作確認（件数を絞る。V3 は論文スクリプトの pilot = 50 ペア）
.venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --limit 6
```

- **Behavioral は GPU 律速**（729 候補 × 語彙全体の logits）です。`--parallel` を増やしても全体はほとんど速くならず、GPU メモリだけが増えます（6 並列で 142 GB に達しました）。
- **V1 は CPU 律速**（層ごとのプローブの学習）です。Behavioral と別のプロセスで同時に走らせると、全体が短くなります。
- 管理プロセスが途中で落ちた実行は、画面に「中断（管理プロセス終了）」と表示されます。同じコマンドを再実行すれば、新しい run_id でやり直せます。

---

## 7. 表示ラベルの意味と、誠実さのための約束

| ラベル | 意味 |
|---|---|
| `論文` | 論文の集計値・生データをそのまま表示 |
| `この場で計測` | いま実モデルで計算した値（キャッシュモードでは、同じ手順で事前計算した値） |
| `このデモで推定` | 論文と同じ手順でデモが推定した量（ステアリング方向など） |
| `デモ専用（主解析外）` | 論文の事前登録範囲・主測定から外れる表示（|α| > 1、合計尤度） |
| `デモ再計算` | 論文スクリプトをデモで再実行した結果。論文の結果ではない |
| `構想（論文外）` / `作例` | 論文に書かれていない設計案／説明用に人が書いた例 |

約束（AGENTS.md 2.1・7.4）

- 画面の上部に、「モデルが感情を経験するかは検証していない」という注記を常に表示します。
- 論文の値と、デモの計算・再計算をラベルで区別し、同じ図に混ぜません。1 文だけのライブ値を、論文の結論の根拠にしません。
- 729 VAD（Behavioral / V1）と 81 VA（V2 / V3 / ライブの多く）の期待値は、同じ軸で比べません。
- 否定的・限定的な結果（V1 の特異性なし、V2 Recovery のファミリー差、V3 NO GO）も隠さずに表示します。
- ライブの計算結果はファイルに保存しません。フル実験の再計算は `demo/cache/experiments/` にだけ保存します。

### 論文の結果とデモの結果が混ざっていないことの確認

デモの作業後（2026-10-12）に、次の点を確かめました。

| 確認 | 方法 | 結果 |
|---|---|---|
| 論文の結果ファイルが変わっていない | デモが読む論文ファイル 35 件の SHA-256 を、作業前（2026-10-11 15:53 UTC）に `data/replay.json` に記録した値と照合 | 35 件すべて一致 |
| 論文側のコード・設定・結果に変更がない | `git status` / `git diff`（`results`, `behavioral`, `v1`〜`v3`, `iclr2027`, `src`, `configs`, `scripts`） | 変更なし |
| デモが論文の結果ディレクトリに書いていない | 作業開始以降に更新されたファイルをリポジトリ全体で列挙 | `demo/` 以外は作業記録（`docs/demo_*`）、デモのテスト（`tests/test_demo_*`）、`CLAUDE.md` のみ。`results/`（logs・archive を含む）、`*/results/`、`iclr2027/` への書き込みは 0 |
| デモの書き込み先 | デモのコード中のすべての書き込み箇所と、設定の `outputs` / `experiments.root` | すべて `demo/` 配下。読み取り元（`sources`）に `demo/` 配下はない |
| 論文スクリプトの再実行の出力先 | 20 件の実行コマンドの `--out-dir` と、V3 用設定の `output` | すべて `demo/cache/experiments/<実験>/<モデル>/<run_id>/out/` |
| 論文の集計が将来デモの結果を拾わない | 論文の集計・Stage コードの再帰的な走査と、`demo/` への言及を検索 | 走査は各 Stage の `results/` か `data/raw/` に限られ、`demo/` への言及はない。提出用パッケージ（`scripts/package_submission_code.py`）の対象にも `demo/` は含まれない |
| 画面で混ざらない | 再計算データ（`/api/experiments`）を読む箇所 | 画面 ⑤ の関数だけ。論文の図は `data/replay.json`（論文のファイルだけから生成）を使う。画面 ⑤ では、再計算（点線・「デモ再計算」）と論文値（灰色・「論文（参照）」）を別の図に分ける |

**自分で確かめ直すとき**（リポジトリのルートで実行。GPU 不要）

```bash
# 1) 論文ファイルが replay.json 作成時から変わっていないか（SHA-256 の照合）
.venv/bin/python - <<'EOF'
import hashlib, json
from pathlib import Path
d = json.load(open("demo/data/replay.json"))
bad = [p for p, h in d["meta"]["sources_sha256"].items()
       if hashlib.sha256(Path(p).read_bytes()).hexdigest() != h]
print(f"{len(d['meta']['sources_sha256']) - len(bad)} 件一致, 変更: {bad or 'なし'}")
EOF

# 2) 論文側の追跡ファイルに変更がないか（何も出なければ変更なし）
git status --porcelain -- results behavioral v1 v2 v3 iclr2027 src configs scripts

# 3) replay.json より新しいファイルが論文の結果ディレクトリにないか（何も出なければ書き込みなし）
find results behavioral/results v1/results v2/results v3/results iclr2027 -newer demo/data/replay.json -type f

# 4) 再計算の出力先（--out-dir、V3 は設定ファイル）がすべて demo/cache/experiments/ の下か
.venv/bin/python - <<'EOF'
import glob, json
from pathlib import Path
root = Path("demo/cache/experiments").resolve()
for f in sorted(glob.glob("demo/cache/experiments/*/*/*/demo_run.json")):
    c = json.load(open(f))["command"]
    out = Path(c[c.index("--out-dir" if "--out-dir" in c else "--config") + 1]).resolve()
    print("OK " if out.is_relative_to(root) else "NG ", out)
EOF
```

`build_replay_data.py` で `replay.json` を作り直した場合は、その時点のハッシュが新しい基準になります。

**注意**: 提出用パッケージ（`scripts/package_submission_code.py`）は `tests/` を丸ごと含むため、デモのテスト（`tests/test_demo_*.py`）も同梱されます。これらは `demo/` を import するので、パッケージの中で pytest を実行すると収集エラーになります（論文の結果には影響しません）。

---

## 8. 事前計算データの作り直し

`demo/data/` と `demo/cache/` は同梱済みです。作り直すときは次を実行します（2〜4 は GPU）。

| # | コマンド | 作るもの | 所要時間（H200） |
|---|---|---|---|
| 1 | `.venv/bin/python demo/scripts/build_replay_data.py` | `demo/data/replay.json`（論文データ。入力の SHA-256 を記録） | 数秒（GPU 不要） |
| 2 | `.venv/bin/python demo/scripts/build_steering_cache.py --device cuda:0 --family qwen`（llama / gemma / olmo も同様） | `demo/cache/steering_<family>_instruct.{npz,json}` | 1 ファミリー 4〜10 分 |
| 3 | `.venv/bin/python demo/scripts/build_examples_cache.py --device cuda:0` | `demo/cache/examples.json`（21 文 × 8 モデル × 全プロンプト条件 + 介入、約 2,700 件、13 MB） | 約 45 分 |
| 4 | `.venv/bin/python demo/scripts/run_experiments.py --device cuda:0 --parallel 2` | `demo/cache/experiments/`（フル実験） | 合計 4〜5 時間 |

- 3 は 2 のステアリング方向を使うので、2 の後に実行します。既存の `examples.json` は `.bak_<UTC>` に退避されます。
- 入力例は `demo/configs/demo.yaml` の `featured_sentences`（自作の短文 9 文）と `featured_pairs`（AIPsy の pair_id 6 組 = 12 文）で変えられます。
- `demo/cache/examples_qwen.json` は旧形式（Qwen のみ）のキャッシュで、現在は読み込みません。

---

## 9. 構成・設定・API

### ファイル構成

```
demo/
├── README.md                   # 本書
├── TALK_SCRIPT.md              # 発表用の原稿（論文の節・数値と対応）
├── SPEC.md                     # 設計ドラフト（v0.2）
├── configs/demo.yaml           # デモの設定（モデルは configs/models.yaml から解決）
├── app/
│   ├── server.py               # 標準ライブラリの http.server（追加依存なし）
│   ├── service.py              # API の中身（入力検証、メモリ内キャッシュ、キャッシュモード、ギャラリー）
│   ├── engine.py               # 推論層（8 モデル、3 系統のプロンプト、尤度・隠れ状態・方向注入）
│   ├── protocols.py            # 論文で評価したプロンプト条件の表（torch 不要）
│   └── experiments.py          # フル実験: 論文スクリプトの隔離実行・進捗・結果の整形と再現チェック
├── web/                        # 静的フロント（HTML / CSS / 素の JS + SVG、外部ライブラリなし）
│   ├── index.html, style.css
│   └── js/app.js, charts.js, related.js（先行研究・研究マップ）, guardrails.js（心理ガードレール）
├── scripts/
│   ├── build_replay_data.py    # 論文 CSV・生データ → data/replay.json
│   ├── build_steering_cache.py # V3 RQ1 の方向推定をなぞって cache/steering_<family>_* を作る
│   ├── build_examples_cache.py # 入力例の API 応答を cache/examples.json に事前計算
│   └── run_experiments.py      # フル実験の事前計算
├── data/replay.json            # 生成物（論文データ）
└── cache/                      # 生成物（方向ベクトル、入力例の応答、experiments/ = デモ再計算）
```

### 設定（`demo/configs/demo.yaml`）

| キー | 意味 |
|---|---|
| `model_set`, `family`, `families` | モデル集合（primary_small）、既定のファミリー、切り替えられるファミリー |
| `sequence_likelihood` | 主測定のプロトコル（トークン平均・T = 1.0。変更するとエンジンが起動時に拒否する） |
| `v3_config`, `steering.relative_depth` | V3 の設定ファイルと介入層の相対深さ（0.5） |
| `steering.protocol_alpha_grid` | 論文の事前登録グリッド（−1〜1） |
| `steering.demo_alpha_max`, `demo_sweep_grid` | デモ専用の拡張範囲（±8） |
| `max_text_chars` | 入力文の上限（1500 文字） |
| `featured_pairs`, `featured_sentences` | 入力例 |
| `sources` | 読み取りだけで使う論文データの場所 |
| `outputs` | 生成物の場所（`{family}` はファミリー名に置き換え） |
| `experiments.root`, `max_parallel_live` | フル実験の出力先、画面から起動したときの同時実行数 |

### API

| メソッド・パス | 引数 | 返すもの |
|---|---|---|
| `GET /api/status` | — | モード、モデル一覧、ステアリング情報（ファミリーごと）、設定の一部 |
| `GET /api/replay` | — | 論文データ（`data/replay.json`） |
| `GET /api/steering_meta` | `family` | ステアリング方向のメタ情報と射影 |
| `GET /api/gallery` | — | 最頻答えが (5,5) 以外の事前計算例 |
| `POST /api/measure` | `text`, `family`, `alignment`, `format`, `protocol`（`va81` / `vad729` / `topic`） | 課題ごとの分布・期待値・最頻答え・周辺分布・プロンプト・合計尤度の換算（`sum_view`） |
| `POST /api/steer` | `text`, `axis`（`v` / `a`）, `alpha`, `family` | 介入前と、3 種の方向で介入した後の分布 |
| `POST /api/sweep` | `text`, `axis`, `grid`（`protocol` / `demo`）, `family` | α ごとの変位（3 種の方向） |
| `GET /api/experiments` | — | 実験の一覧、実行中のジョブ、ディスク上の実行 |
| `GET /api/experiments/result` | `experiment`, `tag`（例 `qwen_instruct`）, `run_id`（省略可） | 画面用に整形した結果と再現チェック |
| `POST /api/experiments/run` | `experiment`, `family`, `alignment` | ジョブの状態（`--enable-experiments` 時のみ） |
| `POST /api/experiments/cancel` | `job_id` | — |

---

## 10. テスト

```bash
.venv/bin/python -m pytest tests/test_demo_service.py tests/test_demo_experiments.py tests/test_demo_web.py -q
```

いずれもモデルを読み込まず、GPU も使いません。

| ファイル | 確かめること |
|---|---|
| `tests/test_demo_service.py` | 入力検証、Reader / Self が別々に計算されること、論文で評価した条件だけを受け付けること、ファミリーごとのステアリング、α の範囲、キャッシュモード、ギャラリー、Replay データと論文表の一致 |
| `tests/test_demo_experiments.py` | 出力先が `demo/cache/experiments/` の下に限られ、論文の結果ディレクトリを拒否すること、コマンドが `run.py` と同じ引数になること、V3 の設定が出力先以外は論文と同一であること、結果の整形（ΔR / ΔS、列の対応）、中断した実行の検出 |
| `tests/test_demo_web.py` | 画面遷移の宛先、文献キーの整合 |

---

## 11. トラブルシューティング

| 症状 | 原因と対処 |
|---|---|
| ブラウザで開けない（リモート） | 手元で `ssh -L 8765:127.0.0.1:8765 <ホスト>` を実行してから開く。サーバは既定で 127.0.0.1 だけで待ち受ける |
| `Address already in use` | 別のサーバが同じポートで動いている。`--port 8766` などに変えるか、`pgrep -fa demo/app/server.py` で探して PID を指定して止める（`pkill -f` はシェル自身に一致することがあるので避ける） |
| 「この入力は事前計算されていない」 | キャッシュモードでは入力例しか計算できない。`--device cuda:0` で起動する |
| 「ステアリング用キャッシュがありません」 | そのファミリーの `build_steering_cache.py --family <name>` を実行する |
| ⑤ の「この実験を実行する」が押せない | `--enable-experiments --device cuda:0` で起動していない。事前計算の結果は閲覧できる |
| ⑤ に「まだ結果がありません」 | その実験・モデルの事前計算がない。画面に出るコマンドで `run_experiments.py` を実行する |
| CUDA out of memory | 同じ GPU でフル実験などが動いている。Behavioral は 1 本で約 20 GB、V3 は最大 80 GB 程度まで PyTorch のキャッシュを抱える。並列数を減らすか、終わってから使う |
| 同じ文なのに値が 0.01〜0.02 違う | bf16 の揺れ（5 章）。1 文だけの小さな差は解釈しない |
| Llama 3.2 Instruct の値が論文と少し違う | chat テンプレートが実行日を入れるため（6 章）。ほかのモデルは再現する |
| SSH が切れたら止まる | `screen` / `tmux` の中で起動する。止まった実験は画面に「中断」と出るので、`run_experiments.py` を再実行する |

---

## 12. 既知の制約

- **bf16 の数値の揺れ**（5 章）: 入力例キャッシュとライブ計算を照合すると、まれに 0.01 程度ずれます。原因は計算履歴の違いで、1 文だけの小さな差は解釈しないでください。
- **Llama 3.2 Instruct の日付**: chat テンプレートが実行日を入れるため、実行日によってプロンプトが変わります。デモ再計算の値は論文と完全には一致しません（V1 の層別 R² で最大 0.029。ほかの 7 モデルは最大 5×10⁻⁷）。ライブ計測でも同じです。
- **④ の Qwen 以外**: ステアリング方向と V3 RQ1 の再計算は、論文では行っていない追加の推定です。
- **④(a) の読み出し**: このデモで推定した方向によるもので、論文の V1 プローブとは別物です（目的変数はモデルの Reader 予測）。
- **フル実験の範囲**: 再実行できるのは Behavioral（AIPsy）、V1 Phase A、V3 RQ1 です。V1 Phase B/C、V2 全体、V3 RQ2/RQ3・確証分析は、論文の集計結果の表示だけです。
- **対象外のモデル**: 3B / 7B などの補助モデル（`scale_*`）は対象外です（revision が固定されていないため）。
