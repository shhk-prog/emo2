# Unit Test Instructions: 採録に向けた新実験（E1・E2・E3）

テスト戦略は Minimal、方法論は test-after（Testing Contract のとおり）。要件ごとに 1 件以上のテストを書く。すべて CPU で動き、モデルの重み・GPU・ネットワークを使わない。

## テスト環境

- Python は `.venv`（uv 管理、Python 3.12）を使う。グローバル環境には入れない。
- 実行前: `source .venv/bin/activate`
- pytest の設定は `pyproject.toml`（`pythonpath = ["src", "."]`、`testpaths = ["tests"]`、既定は `-m 'not slow'`）。`tests/conftest.py` が `scripts/rebuttal` を import 経路に加える。`scripts/future` を使うテストは、`tests/test_future_*.py` の先頭で同じ流儀で import 経路に加える（`conftest.py` は変更しない）。
- `scripts/future` は pytest の収集対象に入れない（既存の `scripts/` と同じ）。

## 実行コマンド（この作業の範囲のみ。ファイルパスで限定する）

最初のテストを書く前に、基準を確認する（既存スイートが通ること）:

```bash
python -m pytest -q
```

新規テストの単体コマンド（ファイルごと）:

```bash
python -m pytest tests/test_future_prereg.py -q
python -m pytest tests/test_future_e1.py -q
python -m pytest tests/test_future_e2.py -q
python -m pytest tests/test_future_e3.py -q
```

新規テストをまとめて実行:

```bash
python -m pytest tests/test_future_prereg.py tests/test_future_e1.py tests/test_future_e2.py tests/test_future_e3.py -q
```

静的検査（新規・変更したファイルに限定）:

```bash
python -m ruff check src/affective_empathy_eval/future_prereg.py src/affective_empathy_eval/future_runs.py src/affective_empathy_eval/state_space.py scripts/future tests/test_future_prereg.py tests/test_future_e1.py tests/test_future_e2.py tests/test_future_e3.py
python -m ruff format --check src/affective_empathy_eval/future_prereg.py src/affective_empathy_eval/future_runs.py src/affective_empathy_eval/state_space.py scripts/future tests/test_future_prereg.py tests/test_future_e1.py tests/test_future_e2.py tests/test_future_e3.py
```

最後の一括検証（Step 15）では、全体の `python -m ruff check .` と `python -m ruff format --check .` も実行し、既存の指摘との差を分けて報告する。

## `--dry-run` の確認（GPU・SLURM は使わない。出力は隔離先だけ）

実行内容と書き込み先は、実装後に `scripts/future/README.md` に確定して記載する。確認の方針:

- E1・E2: `--run-kind cpu_test`（偽 Engine、出力は `scratch/future_cpu_test/`）と、重みを載せない dry-run（出力は `dry_run/`）。
- E3: `python -m affective_empathy_eval.run --stage behavioral --model-set scale_3b --family qwen --dry-run`（および `--stage v1`、`--family llama`、`scale_7b`）。出力は `results/ablation/<model_set>/dry_run/`。**7B の dry-run も、重みを載せないことを確認してから実行する。**
- 確認項目: 既存の `results/` のファイルが 1 つも変わっていないこと（実行の前後でハッシュを比較）。

## テストの内容（要件との対応）

| ファイル | テスト | 要件 |
|---|---|---|
| `tests/test_future_prereg.py` | 較正と評価の `pair_id` が重なると失敗、重ならなければ成功 | FR1.3, FR6.2(a)(b) |
| 〃 | 既存 192 ペアと重なる新刺激を拒否 | FR1.3 |
| 〃 | 予約語（`GO`、`NO_GO`、`established`、`not_established`）が出力の値に混ざると失敗、非予約ラベルは通る | FR6.2(c), FR1.5 |
| 〃 | 設定ハッシュが spec の変更で変わること、事前登録行がなければ本番 run を拒否 | FR5.1 |
| 〃 | **run 管理（`future_runs`。U10）**: 既存の出力先は上書きせず拒否、出力先の確保が原子的（同時に 2 つ確保して 1 つだけ成功）、既存ファイルへの書き込み拒否、出力先の外・入力ファイルへの書き込み拒否、管理ファイルの直接書き込み拒否、manifest は 1 度だけ、run_id のパターン違反の拒否、GPU 実行（`dry_run`・`production`）は承認記録なしに開始できない、保護の検査（`results/` のハッシュの変化）で `failed`、`run_state` の導出 | NFR1, NFR2 |
| 〃 | `u0_*` を import していないこと（AST で検査）、`u0_*` のファイルが変更されていないこと（実行の前後のハッシュ）。`u0_runs.py` が存在すれば、同じ入力で同じ拒否になること（読み取りのみ。無ければ skip して報告） | U10 |
| 〃 | 予約語の定数が `u0_records.RESERVED_VERDICTS` と一致すること（`u0_records` が存在する場合のみ。読み取りのみ） | FR6.2(c) |
| `tests/test_future_e1.py` | 閾値の規則 B（ブートストラップ中央値 × 50%）、A（区間の下限）、C（自然変位に対する割合）が手計算と一致 | FR1.2 |
| 〃 | **符号と絶対値**: 中央値 m ≤ 0、または較正の区間下限 ≤ 0 のとき θ_B は未定義で `not_evaluable`。絶対値・符号反転・下限値の代入が起きないこと。規則 C は n̄ ≤ 0 で未定義、符号は固定の符号表で決まり観測の符号で反転しないこと | FR1.2（U8） |
| 〃 | **統一**: 較正と評価が同じ `slope_spec`（α 格子・傾き・符号・集計・集計単位）のハッシュを持ち、不一致なら拒否。α 格子が `configs/v3_experiments.yaml` と一致。傾きが `interventions.estimate_interventional_slope` の値と一致（合成の (α, shift) で手計算）。α=0 の shift が 0.0 でなければ停止 | FR1.2（U8） |
| 〃 | 判定: 区間下限 > θ（厳密な `>`。等しければ満たさない）。V・A の両方で満たしたときだけ `sufficiency_slope_met`。Gate 全体を示す語（`GO` など）が出力に現れないこと | FR1.5（U9） |
| 〃 | 強い対照が未検出なら `not_evaluable` | FR1.5, FR1.1 |
| 〃 | 較正データ上の判定に `confirmatory: false` が付く | FR1.5 |
| 〃 | 検出力 80% の標本数の見積もり（既知の分散で既知の値） | FR1.4 |
| 〃 | 偽 Engine での run が、承認参照なしの本番モードを拒否 | NFR1 |
| 〃 | 出力先が既存ディレクトリなら停止（上書きしない） | NFR2, FR1.6 |
| `tests/test_future_e2.py` | 125・27 状態が {1,3,5,7,9}³・{1,5,9}³ の部分集合で、個数が 125・27 | FR2.1 |
| 〃 | 制限後の Softmax が、手計算の再正規化と一致 | FR2.1 |
| 〃 | 一様分布で H=1.0・D=0.0、尖った分布で H が小さく D が大きい。D = 1 − H が全ての経路で成り立つこと | FR2.3(b) |
| 〃 | **H と D の分位点の混同の防止**: τ_D は D の帰無分布の 95 パーセンタイル（`numpy.percentile(D_null, 95)`）で、H の 5 パーセンタイルから `1 − ·` で作った値と数値的に一致するが、コードと出力には D の閾値だけが現れ、H の分位点のキーが存在しないこと | FR2.3(b)（U3） |
| 〃 | 判定の語が「基準の範囲で矛盾なし」と「未確認」の 2 つだけ | FR2.3 |
| 〃 | dry-run の合成値が `dry_run/` に隔離され、`synthetic: true` が付く | FR2.4（旧スクリプトの問題 #2 の再発防止） |
| `tests/test_future_prereg.py` | 新刺激集合が未確定（ID ファイルのハッシュ・登録行なし）なら、GPU run（production・dry_run）を拒否 | FR1.3（U4） |
| `tests/test_future_e1.py` | ②③（較正・評価の分離、192 ペアとの独立）の違反があると `confirmatory: false` に固定され、確証的ラベル（`sufficiency_slope_met`・`sufficiency_slope_not_met`）の出力を拒否、`exploratory_*` と `not_evaluable` だけ許す。近似重複（5 語シングルの Jaccard ≥ 0.5）と出所の記録の欠落も拒否 | FR1.5（U4） |
| 〃 | 効果量の定義（Gate の傾きと同じ統計量）で規則 B が「分布の中央値 × 50%」になること。G6 の実装ファイルが存在する場合、E1 の閉形式 β_matched・Δβ が G6 側の値と一致すること（G6 のファイルは読み取りのみ。存在しなければ skip し、skip を理由つきで報告） | FR1.2（U8、§1.2b） |
| `tests/test_future_e2.py` | 制限の再正規化が手計算と一致、期待値が元の 1〜9 の値で計算されること、729 の Softmax を S に限って割り直した値と一致、名前が `*_restricted` で「再測定」の語を含まないこと | FR2.1（U1） |
| 〃 | 対照素材が AIPsy 192 ペアと ID・本文で重なると停止。単語順の並べ替えが seed 固定で再現し、語の集合と長さが保たれること | FR2.3（U3） |
| 〃 | 評価の D_pair の中央値のペア単位ブートストラップ区間の**下限 > τ_D** で識別性を満たす（下限が τ_D に等しい・下回る場合は満たさない）。帰無分布が退化（標準偏差 0）なら `not_evaluable`。対照の語数が AIPsy の語数分布に合っていること | FR2.3（U3） |
| 〃 | 主解析と同じ `delta_coupling` の r・CI（`compute_correlation_bootstrap_ci`）を再現すること、差の添字共有ブートストラップ | FR2.3（U5） |
| 〃 | **同値性**: 差の 95% 区間が [−δ, +δ] に完全に収まるときだけ頑健。0 を含んでいても区間の一端が ±δ を超えれば頑健としない。区間が広くて収まらない場合は「未確認」。r_729 の区間が 0 を含まないときだけ符号の条件を課す | FR2.3（U5） |
| 〃 | **G1 再利用の検査** `check_g1_reusable`: pair_id・モデル revision・プロンプトのハッシュ・採点方式・候補順序のハッシュ・配列形状のどれか 1 つの不一致でも `reuse_refused` を返し、静かに別のスコアへ切り替えず停止する（追加の GPU 実行の承認を求めるメッセージを出す）。すべて一致する合成の保存値では再利用される | FR2.3（U11） |
| 〃 | `e2_precheck.py`: δ の根拠（公表値の半幅）、同値性の検出可能性、τ_D の推定精度を出力し、GPU・評価結果を読まないこと（評価用の配列に触れないことを、読み取りの記録で検査） | FR2.3（U14） |
| 〃 | 729 での再現検査が公表値と合わなければ停止 | FR2.3（U5） |
| `tests/test_future_e3.py` | `estimate_resources.py` が推定と実測を別の列に出し、全行に `basis` を持ち、実測が空なら「未実測」と出すこと | FR4.1（§6.1） |
| 〃 | revision が未固定なら停止 | FR3 の前提 |
| 〃 | family が qwen・llama 以外、Stage が behavioral・v1 以外なら拒否 | FR3.1 |
| 〃 | 7B の開始条件 3 件のどれかが欠ければ、7B のコマンドを出さず停止 | FR3.2 |
| 〃 | 設定の差分が model set だけであること | FR3.3 |
| 〃 | `run.py --dry-run` のコマンドが `--stage`・`--model-set`・`--family` を正しく組み立てる | FR3.1 |

## 期待するカバレッジ

- Minimal 戦略: 要件ごとに 1 件以上、コンポーネントごとに正常系 1 件以上。合計 約 40 件。
- `poc` スコープは追加のカバレッジ下限を置かない。プロジェクト全体の行カバレッジの下限は定義されていないので、Build and Test が全スイートで確認する項目はない。**閾値を変えて通すことはしない。**

## モック・スタブの方針

- モデルは読まない。E1 は `u0_synthetic.SyntheticEngine`（偽 Engine）、E2 は合成の候補 LL 配列、E3 は `run.py` を実行せずコマンド組み立てだけを検査する（実行の dry-run は別コマンドで確認）。
- ネットワーク（HF の commit SHA の確認）は、テストでは使わない。revision はテスト用の設定の断片で検査する。

## テストデータ

- 合成データはテストの中で生成（固定 seed 42）。`v1/data/processed/` の CSV は読み取り専用で、必要な場合だけ ID 一覧を参照する。`results/` は読まない・書かない。

## 実行しないもの（Build and Test の前に、実行したことにしない）

- GPU が要る検証（検出力の実測、恒等性の実測、所要時間の実測）。実施時の確認項目として `walkthrough.md` に残す。
