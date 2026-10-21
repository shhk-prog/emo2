# 研究デモ仕様書（ドラフト v0.2）

対象論文: *How Do Internal Affective Representations Relate to Self-Report in LLMs?*（ICLR 2027 投稿稿）
v0.1（静的結果の閲覧のみ）は `docs/research_demo_design/SPEC_v0.1.md` に保存。本版は「実際にモデルを動かす」方針に改訂。

## 0. 読んだ範囲と前提の確認

- 論文: 全 118 ページのテキストを抽出。本文 §1–§7、付録 A–D（背景・枠組み・測定法・Behavioral）、H（V1 手法）、L（V2 概要・RQ1）、O–P（V3 全手法）、S（総合議論）を通読。付録 E/I/M/Q の**結果表の細部は未精読**（数値は実装時に derived CSV から取る）。
- コード: `src/affective_empathy_eval/` の公開関数（`likelihood.py`, `prompts.py`, `models/hooks.py`, `interventions.py`, `probing.py`, `geometry.py` 等）の署名と docstring、`configs/models.yaml`、`results/derived/paper_summary/` の構造を確認。各実装の中身までは精査していない。

実装に効いた発見:

| 事実 | 設計への影響 |
|---|---|
| `v1/ v2/ v3/ behavioral/` の `results/` は**ローカルに空**。あるのは集計済み `results/derived/paper_summary/`（1.4 MB、層別曲線・Gate・表）のみ | 刺激単位の 81 状態分布や層×生成段階マップは**既存データから出せない**。実データで見せたいならローカルで再計測が必要 |
| `.venv` が無い。システム Python は 3.13（プロジェクトは 3.12 固定）。`uv` はある | 環境構築（依存インストール）が必要 → 承認事項 |
| Apple M3 Max / 128 GB。HF キャッシュに Qwen2.5-**1.5B** は無い（Llama-3.1-8B-Instruct、Mistral-7B 等はある） | 1.5B 級モデルは新規ダウンロード（数 GB）が必要 → 承認事項 |
| 実装ライブラリに必要部品が揃っている: `build_prompt`、`evaluate_expected_va_from_prompt`（81 候補の尤度→期待値）、`ActivationHookManager`（方向注入・部分空間除去）、`extract_conditional_directions`、`LayerProber` | デモ用の推論・介入ロジックを**新規に書かず再利用**できる（AGENTS.md 1.6） |

## 1. コンセプト

> **同じ文に 2 つの質問をする。「読者はどう感じる？」(Reader) と「あなたはどう感じる？」(Self)。出力は似る。では、中身は同じか？**

論文の核心「行動の一致 ≠ 表現の共有 ≠ 因果的利用」を、**自分で文を入力し、実モデルの内部を覗き・いじって体験する**ことで理解させる。単に図を見せるのではなく、観客が「確かに一致する」「確かに読み出せる」「でも動かしてもびくともしない」を順に自分の手で確認する構成にする。

対象: 研究室外の聴衆（ポスター発表、研究紹介）。5〜10 分の体験 ＋ 自由探索。

## 2. 動作モード（段階的に「動く」度合いを上げる）

| モード | 中身 | 必要なもの | 位置づけ |
|---|---|---|---|
| **Replay** | 論文の集計結果（層別曲線、Gate、各表）を再生・操作 | ブラウザのみ | **必須・常に動く**。論文の数値そのもの |
| **Cached-Live** | 厳選刺激（約 8〜12 文）について、実モデルで事前計算した 81 状態分布・内部量を再生 | 事前キャッシュ（Git 管理可能な小さな JSON） | モデル無しでも「実モデルの出力」を見せられる保険 |
| **Live** | 任意の文をその場でローカルの実モデルに投げ、分布・内部量・介入結果を計算 | `.venv`＋torch＋モデル重み（CPU 実行を既定） | **本命**。観客の入力に実際に反応する |

Live が使えない環境（モデル未取得・メモリ不足）では自動で Cached-Live → Replay にフォールバックし、画面上部に現在のモードを常時表示する。

## 3. 体験の流れ（6 幕）

各幕に「論文の主張」「操作」「データ源（Replay / Live）」を定義する。

### 第 1 幕　同じ文、2 つの質問（§3.1, §3.4）
- 操作: 文を選ぶ／入力 → Reader と Self を実行。
- 表示: 9×9（Valence×Arousal）の確率ヒートマップを 2 枚並べ、期待値 E[V], E[A]、貪欲出力の JSON を併記。「1 つの答え」ではなく「確率分布」を測っていること、独立した 2 回の呼び出しであることを図示。
- Live: `build_prompt`（task=READER/SELF）→ `evaluate_expected_va_from_prompt`（81 候補、token-mean 対数尤度、T=1.0）。
- 刺激: AIPsy の Clinical–Neutral ペア、EmoBank の文、自由入力。

### 第 2 幕　Behavioral: 一致する（§4.1）
- 論文の主張: Clinical−Neutral の変化量 ΔR と ΔS が相関（r_Δ=0.56–0.93）。ただし人間評定との対応や用量反応は不安定（r_Δ≠人間一致）。
- 操作: ペアを 1 組ずつ実行 → VA 平面に ΔR（矢印）と ΔS（矢印）が出る。「ランダムに 20 ペア実行」で自分用の ΔR–ΔS 散布図と r_Δ（ブートストラップ CI 付き）が育つ。
- Replay: 論文の 192 ペア分の r_Δ（モデル族×Base/Instruct×V/A、`figure_b4_coupling_summary.csv`）を重ねて比較。
- 注意表示: 絶対的な変位は小さい（`table_b2` 等で実スケールを確認し、軸を拡大して表示する旨を明記）。n=20 のライブ r_Δ は不安定であることを併記。

### 第 3 幕　V1: 読める、でも同じ符号化ではない（§4.2）
- 論文の主張: Reader/Self どちらの隠れ状態からも V/A がデコードできる。RSA は正だが直接 cross-decoding は弱く、Procrustes 整列で改善。Reader→Self の因果転移は random 対照に対して特異性なし。
- Replay（実データ）: 層ごとの R²（`figure_v1_1_decodability.csv`）、direct transfer / RSA / alignment gain（`figure_v1_2_geometry.csv`）、因果マップ（`figure_v1_3`）、interchangeability（`figure_v1_4`）。「Raw ↔ Procrustes」切替、モデル族切替。
- Live（任意・第 2 段階）: 入力文の各層の隠れ状態をキャッシュ済みプローブに通し、「この文は各層でどれだけ"快"側に読めるか」を層別に描く（EmoBank でプローブを一度だけ学習してキャッシュ）。

### 第 4 幕　V2: Base と Instruct（§4.3）
- 論文の主張: Instruct で情報は消えない。整理のされ方（幾何・タスク依存の因果）が違う。Recovery は family 依存。観察的比較であり post-training の因果効果ではない。
- Replay: Procrustes 歪み、Δd*_D、Valence の Post-training×Task（q=0.044）、Recovery AUC（`table_v2_*`）。族ごとの差を明示。
- Live: 第 1 幕と同じ文を Base（plain）と Instruct（chat / matched-plain）で並列実行し、分布の違いを重ねる。Base–Instruct の差が「プロンプト形式の差」と混ざることを matched-plain 切替で体験させる。

### 第 5 幕　V3: 読める ≠ 動かせる（§4.4）— 最大の見せ場
- 論文の主張: State Induction Gate は Valence/Arousal とも NO GO（Sufficiency・Specificity・Endogenous Relevance が閾値未達、Topic Control のみ合格）。decodability ピーク d≈0.85 と因果ピーク d≈0.74–0.78 が乖離。
- Replay: Gate の 4 基準を「実測値 vs 事前登録閾値」のゲージで表示（`table_v3_1_gate.csv`: 例 Valence の sufficiency 下限 0.0004 vs 閾値 0.1）。d*_D と d*_C の乖離（`table_v3_2`）、確証再現マトリクス（`table_v3_confirmatory_matrix.csv`）。
- Live（**ステアリング実験室**）: Neutral 文に対し、Reader 由来の Valence 方向を層 d=0.5 の prompt-end に注入（h′ = h + α·σ·d̂、α∈[−1,1]）。Self の分布がどう動くかを、同ノルムの random / orthogonal 方向と並べて表示。「動かない」ことを自分の手で確認させる。Clinical 文では affect 部分空間を除去して自然な変化が減るかも見る。
- 事前登録プロトコル外（例: α を大きく振る）を見せる場合は、画面に「デモ専用・論文の主解析ではない」と明示し、結果は保存しない。→ 未決事項。

### 第 6 幕　まとめ（§5–§6）
- 3 段の証拠レベル（行動 → 表現 → 因果）と、各レベルで観客自身が見たこと。心理支援ガードレールへの含意（「情報の有無でなく利用のされ方を狙う」）と限界（1–1.5B の 4 族のみ、Base–Instruct は観察的、teacher-forced 軌道、729 VAD と 81 VA の絶対値は比較不可）。

## 4. アーキテクチャ

```
demo/
├── SPEC.md
├── README.md                     # 起動手順
├── app/                          # 薄いサーバ（標準ライブラリ http.server、JSON API）
│   └── server.py                 #   既存ライブラリの呼び出しのみ。新規ロジックを持たない
├── web/                          # 静的フロント（HTML/CSS/素の JS+SVG）
├── cache/                        # Cached-Live 用（厳選刺激の実モデル出力・プローブ・方向ベクトル）
├── data/                         # Replay 用 JSON（paper_summary CSV から生成）
└── scripts/
    ├── build_replay_data.py      # CSV → JSON（ソース SHA-256 を埋め込む）
    └── build_live_cache.py       # 既存ライブラリでキャッシュ生成（run_id を発行）
```

- バックエンドは標準ライブラリのみ（新規依存なし）。API: `POST /api/va`（文・タスク・モデル→81 分布）、`POST /api/steer`（方向・α・層→分布）、`GET /api/status`（モード・モデル・revision）。長い処理はジョブ ID＋ポーリング。
- モデル ID・revision・dtype は `configs/models.yaml`（`primary_small` の Qwen2.5-1.5B Base/Instruct）から解決。ハードコードしない。
- 起動時に「仮想環境内か」を検査（AGENTS.md 4.2）。
- 各 Live 応答に出典メタデータ（model_id、revision、prompt_hash、候補空間、code_commit、config_hash、`demo_run_id`）を付け、画面の「詳細」で表示。保存する場合は raw に追記のみ（上書き禁止、失敗・パース不能も理由付きで保持）。
- フロントは `dataviz` スキルの方針（色覚配慮、ライト/ダーク対応）で実装。

## 5. 計算資源・コストの見積もり（実測前の見込み。第 0 段階で実測する）

- 81 候補の尤度は 1 プロンプトにつき、プロンプト 1 回＋候補 81 本のバッチ。1.5B モデルを CPU で動かすと 1 回あたり数秒〜数十秒の見込み（未計測）。Reader＋Self で 2 回。
- 初回のみ: キャッシュ生成（厳選刺激、AIPsy 192 ペアの隠れ状態から方向推定、必要なら EmoBank プローブ学習）。数十分程度の見込み。
- **GPU 規則**: Apple MPS も GPU に当たるため既定は **CPU**。MPS を使う場合は事前に許可を得る（AGENTS.md 1.7）。
- API 課金は発生しない（ローカルのオープンモデルのみ）。

## 6. 誠実さの規約（AGENTS.md 2.1・2.3・7.4 由来）

- 常時表示: 「本研究はモデルが感情を経験するかを検証しない。Self は出力として得た数値である」。
- 禁止表現: 「AI が悲しむ・共感する」。使用表現: 「自己報告が変化」「出力の変位」。
- 否定的・限定的結果を隠さない（V3 NO GO、V2 Recovery の family 依存、V1 特異性不成立）。
- Replay の数値は論文／derived 由来、Live の数値は「この場の実測（n=1 刺激）」と**画面上で明確に区別**（バッジ: `論文` / `ライブ`）。ライブ結果を論文の知見の裏付けとして示さない。
- Reader と Self は常に独立セッション（会話履歴を共有しない、相互の出力を入力にしない）。
- 729 VAD と 81 VA の期待値を同じ軸で比較しない。

## 7. 検証・受け入れ基準

1. Replay の全数値が derived CSV の行に遡れる（生成スクリプトのテスト）。論文本文の主要値（r_Δ 0.56–0.93、Procrustes 1.455/2.872、Δd*_D=−0.119、q=0.044、Gate=NO GO）との**不一致は丸めて隠さず報告**。
2. Live: 同一プロンプトで、既存スクリプトの出力（`evaluate_expected_va_from_prompt`）とデモ API の出力が一致する（回帰テスト）。
3. フォールバック: モデル未取得環境で Replay / Cached-Live が動く。
4. 事前登録プロトコルの固定値（`normalize_length: true`、`temperature: 1.0`、81 候補、d=0.5 など）をデモが変更していない。
5. `pytest`、`ruff check`、`ruff format --check` が通る。

## 8. 実装フェーズ案

| Phase | 内容 | 承認が必要なもの |
|---|---|---|
| 0 | `uv` で `.venv`（Python 3.12）構築、依存同期、Qwen2.5-1.5B Instruct/Base 取得、CPU で 1 プロンプトの所要時間を実測 | 依存インストール、モデル DL（数 GB）、実行時間の確認 |
| 1 | Replay 版（第 2〜6 幕の集計表示）。モデル不要 | なし |
| 2 | Live 第 1・2 幕（81 分布、ΔR/ΔS） | Phase 0 |
| 3 | Live 第 5 幕（ステアリング）。方向推定のキャッシュ生成 | CPU 実行の確認 |
| 4 | Live 第 3・4 幕（プローブ投影、Base/Instruct 並列） | 追加モデル取得 |
| 5 | 仕上げ（注意書き、出典表示、README、テスト） | なし |

Phase 1 だけでも単体で成立する。Phase 2 以降は Phase 0 の結果次第で範囲を調整する。

## 9. 既知のリスク

- CPU 推論が遅く、対話的でない場合: Cached-Live を主、Live を「持ち込み文だけ」に縮小。
- 1.5B モデルの E[V], E[A] は 5 付近に集中し、変化が小さい（論文でも変位は小さい）。軸の拡大と分布表示で見せるが、「差がある」と過大に見せない。
- ステアリングは論文どおり「ほぼ動かない」ため、画面が地味になる。閾値ゲージと random 対照との並置で「動かないこと自体が結果」であることを伝える設計にする。
- 付録 E/I/M/Q の結果表は精読していないため、数値の解釈ミスの恐れがある。Replay 実装時に論文表と derived CSV を突き合わせる。
- 論文は匿名査読中。公開時は著者情報やリポジトリ内の個人名を含めない。

## 10. 決めてほしいこと

1. **Live 実行を進めてよいか**（`.venv` 構築・依存インストール・Qwen 1.5B の DL・CPU 推論）。不可なら Replay＋Cached-Live（キャッシュ生成にだけ同じ承認が必要）に縮小。
2. **実行デバイス**: CPU のみか、MPS（GPU）も許可するか。
3. **ステアリングの「プロトコル外」表示**（α を大きく振る探索）を、デモ専用ラベル付きで入れてよいか。
4. **対象モデル**: まず Qwen2.5-1.5B（Base/Instruct）のみでよいか。他 3 族（Llama/Gemma/OLMo）は Replay のみとする想定。
5. **サーバ構成**: 標準ライブラリの薄いサーバ（依存追加なし、推奨）か、Streamlit/Gradio（依存追加あり）か。
6. 発表形式（対話操作／自動進行）と言語（日本語のみ／日英）。
