# G5(E4 の再設計): 未確定事項と実行計画(2026-11-17)

**提示のみ。** config・コードは変更していない。GPU は実行していない。`upstream.*` の科学的設定の確定と GPU 実行は、別途承認が要る。G2・G3・G4 は `inconclusive` で、G5 の結果も探索的・記述的として扱う(確認的判定なし。θ なし。`established`・`not_established` は出力しない)。

## 1. 先に決めるべき実行上の問題(G2 の S2 と同じ構造)

G5 の評価は、**単独の前向き計算で capture した活性を、729 候補のバッチ計算の中で置換する**(`collect` の `engine.capture`)。恒等置換(sham `identity_self`・`identity_reader`)と、陽性対照(Self→Self、Reader→Reader)も同じ経路で、G2 の S2 で見つけた bf16 の形状依存の丸めの違いが、同じように混ざる。

| 選択肢 | 内容 | 評価 |
|---|---|---|
| **A(推奨): `batch_aligned` を G5 に適用** | 置換用の活性を、評価と同じ形(バッチ、固定長 `pad_to`)の前向き計算の中で取る。恒等置換は clean とビット一致(τ=0)になる。G2・G3 と同じ数値規約 | 恒等 sham が、数値誤差のない検査になる。**コード変更・CPU 検証が要る**(G3 と同じ手順。承認が要る) |
| B: 従来方式のまま | 恒等置換の誤差を dry-run で実測し、`identity_tolerance` を正の値で固定する | コード変更は不要。ただし、G2 で約 0.003〜0.017(最大 0.03)あった形状依存のノイズが、全条件(R/O/P/OP、陽性対照、sham)に混ざったままで、誤差の許容と効果の区別がつきにくい |

- `pad_to=320` で、G5 の全プロンプト(self・reader、vad729 候補)の最大結合長 **318**(self 316、reader 318)を収められる(読み取りで確認済み。余裕は 2 トークン。超えれば実行前に停止し、切り詰めない)。
- **混在の記録:** 変換(μ、U、Q、s)の学習には、V1 のキャッシュ(別の日に別の環境で取った隠れ状態、従来の規約)を使う(読み取り専用。層 1・`prompt_end` を含む全 28 層が揃っていることを確認済み)。評価の donor 状態は、この run で取り直す(`batch_aligned`)。この混在は manifest に記録する(G3 と同じ)。
- 適用する場合、**環境固定**(iag-03 / NVIDIA H100 NVL)も G5 に入れる(G2〜G4 と同じ。小さなコード変更)。

## 2. 必須の未確定設定(`--preflight` は dry-run で 2 つ、production で 3 つ pending と報告)

### U4-O3 `fit_config`(変換の学習の設定。Discovery の結果ではなく、事前の根拠で固定する)
Discovery の Neutral は各課題 96 点(次元 1,536 より少ない)で、全次元の Procrustes は一意に決まらない。次元削減(k < 96)と、学習の安定性の事前基準が要る。

**提案(根拠つき。Discovery の Neutral のデータは見ていない):**
```yaml
fit_config:
  method: pca_procrustes
  pca: {k: 32, basis_from: both}
  outside_subspace: keep
  stability:
    n_splits: 20
    seed: 20261117
    max_rotation_angle_deg: 30
    max_scale_relative_range: 0.2
    max_heldout_residual: 0.5
```

| 項目 | 提案 | 根拠 |
|---|---|---|
| `pca.k` | 32 | 学習点 96 に対し k = 96/3。1 次元あたり 3 点以上で、直交 Procrustes(k×k の回転)が安定する目安。k < 96(必須)を満たす。Discovery の結果から選ばない |
| `pca.basis_from` | both | Reader と Self の Neutral を併せた PCA。片方だけの基底は、その課題に有利な部分空間になる。基底は Discovery 全体で固定(安定性の検査でも、基底は動かさない) |
| `outside_subspace` | keep | 部分空間の外の成分は donor の状態のまま保持する(介入を、学習した部分空間の変換だけに限る。`discard` は、状態の大部分を捨てる大きな改変になる) |
| `n_splits`、`seed` | 20、20261117 | Discovery の内部分割(半分ずつ)を 20 回。seed はデータと無関係な値(日付) |
| `max_rotation_angle_deg` | 30 | 全 Discovery で学習した Q と、半分で学習した Q の相対回転角の最大が 30° 以内 |
| `max_scale_relative_range` | 0.2 | 20 分割のスケール s の範囲が、全体の s の 20% 以内 |
| `max_heldout_residual` | 0.5 | held-out の Neutral で、変換後の残差(残差の二乗和 / 目標の二乗和)が 0.5 以下。0(何も変換しない)の基準が 1 なので、目標のエネルギーの半分以上を説明すること |

**注意:** 安定性の 3 つの基準は、事前の根拠がデータの理論から導けず(実データの分布が不明)、保守的な目安である。**基準を満たさない変換(P、OP)は、使わず `exploratory_only` として記録される**(R、O は学習がないので影響なし)。基準は結果を見て変えない。

### U4-O5 `random_donor_spec`(random donor の本数と選び方)
**提案: `{k: 5, seed: 42}`**。自分のペアを含めず、非復元抽出(実装済み)。k=5 は G2(S1 の donor)・G3(random・直交 各 5 本)と同じ。seed は G2 の donor と同じ 42。
- 代替: k=3(計算を約 3 割減らす。比較の分散は増える)。

### L1 `identity_tolerance`(恒等置換の許容誤差。production で必須)
- **A を選ぶ場合:** dry-run で恒等置換と clean の差が 0 であることを確認した後、**0.0**(ビット一致)を提案する。G2 の τ と同じ扱い(恒等性の数値検証にだけ使い、効果量の同等性判定には使わない)。
- **B を選ぶ場合:** dry-run の実測の後に、正の値を固定する(実測の根拠つき)。

## 3. 任意の設定
- **`p_exploratory_design`(U4-O2)**: null のままなら、探索的 p 値は出さず、区間のみ。**提案: `{b_perm: 100000, seed: 42}`**(G2 と同じ。8 比較の Holm は表示用。第一種の誤りの制御は主張しない)。G3 は null だったので、こちらも null でよい(あなたの判断)。

## 4. 実行計画

| 順 | run_id(案) | 内容 | 時間上限(案) | 前提 |
|---|---|---|---|---|
| 0 | (CPU) | 設定の固定、(A の場合)コード変更・CPU 検証・実モデル CPU 検証、`--preflight` | — | あなたの決定 |
| 1 | `g5_qwen_dry_001` | dry-run: Discovery の Neutral から変換を学習して診断(`transforms.json`)、先頭 4 ペアの恒等置換と clean の再計算、所要時間(729 候補の 1 回あたり) | 00:30:00 | 個別承認 |
| 2 | `g5_qwen_prod_001` | 本番: Confirmation 96 ペアで、clean 4、R/O/P/OP × (matched + random donor)、陽性対照、sham | dry-run の実測で決める | 個別承認、identity_tolerance の固定 |

### 計算量と所要時間(**推定。dry-run の実測で更新する**)
1 ペアあたりの 729 候補の尤度計算: clean 4 + 4 条件 × (1 + k) + 陽性対照 2 × (1 + k) + 恒等 2 = 12 + 6k。k=5 で **42 回/ペア、96 ペアで 4,032 回**、capture が約 384 回。
1 回(729 候補 = 81 候補のバッチ 9 回)の時間は、G2・G3 の実測(81 候補で約 0.36 秒)から約 3.2 秒と推定でき、**k=5 で約 3.6 時間、k=3 で約 2.6 時間**(`batch_size` を 243 や 729 に上げると速くなる可能性があるが、未測定)。dry-run(4 ペア × 42 回 ≈ 10 分)で実測して、時間上限を決める。

### 出力(`results/rebuttal/g5_e4_redesign/<run_id>/`)
manifest 一式、`transforms.json`(変換の診断、安定性)、`dry_run_check.json`(dry-run)、本番は `records.csv`、`results_table.csv`、`summary.json` ほか。

## 5. 解釈の制約(結果の報告に必ず付ける)
- 科学的判定は `inconclusive`(`method_unvalidated`)。確認的な判定・θ・成功閾値はない。8 比較(R、O、P、OP × V、A)の Holm は表示用。
- 陽性対照 Self→Self(主)・Reader→Reader(補助)の状態は記述的。検出されない軸の Reader→Self には `sensitivity_limited` を付ける。
- P と OP の違いは、中心化だけの因果効果と断定しない(回転・スケールも異なり得る)。変換は Discovery の Neutral だけで学習する(Confirmation は使わない)。
- G2・G3・G4 は `inconclusive`。192 ペアは既存データの再利用で、独立性は限られる。
- V1 の既存の分割(discovery 96 / confirmation 96)を使う。V1 の VAD-729 と、VA-81 は直接比較しない。
- 旧実装・別 GPU・別の数値規約の結果は、直接プールしない。

## 6. あなたに決めていただくこと
1. **数値規約:** A(`batch_aligned` を G5 に適用。コード変更あり)か B(従来方式のまま)か。
2. `fit_config`(`pca.k=32`、`basis_from: both`、`outside_subspace: keep`、安定性の基準 20 / 30° / 0.2 / 0.5)でよいか。
3. `random_donor_spec`(`{k: 5, seed: 42}` か k=3)。
4. `p_exploratory_design`(`{b_perm: 100000, seed: 42}` か null)。
5. G5 に `environment_pin`(iag-03 / NVIDIA H100 NVL)を追加してよいか。
6. 時間の判断(今日が 11 月 17 日で、締切は 11 月 18 日。k=5 の production は約 3.6 時間の推定)。
