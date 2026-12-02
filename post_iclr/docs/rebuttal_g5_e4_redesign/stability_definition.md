# G5: 変換の学習と安定性指標の厳密な定義(2026-11-17。結果を見る前に固定)

実装: `scripts/rebuttal/g5_e4_redesign.py`(`pca_basis`、`_procrustes`、`fit_transforms`、`stability_check`)。設定: `configs/rebuttal_g5.yaml` の `upstream.fit_config`。**この定義と基準は、結果を見て変更しない。** CPU テスト(`tests/test_g5_e4_redesign.py`)で、独立な参照実装・ゴールデン値・分割の seed を固定している。

## 1. 入力
- `X_R`、`X_S`: V1 キャッシュ(`v1/results/cache/qwen_instruct/hidden_states_n192.npz`、読み取り専用)の、層 1・`prompt_end` の隠れ状態のうち、**V1 の Discovery 96 ペアの Neutral**(Reader 課題と Self 課題の、対応する Neutral)。形状は (96, 1536)。行の順序は、V1 のペア表の Discovery の順。Clinical と Confirmation は使わない。
- `μ_R`、`μ_S`: 全 Discovery 96 点の平均(Reader、Self)。

## 2. PCA の基底(1 度だけ計算して固定)
`B = vstack[ X_R − μ_R , X_S − μ_S ]`(192 × 1536、`basis_from: both`)。`B = U_svd Σ Vᵀ` の特異値分解の、右特異ベクトルの先頭 k 本 `U = V[:, :k]`(1536 × k、k = 32)。有効ランク(特異値 > 1e-10 × 最大)が k 未満なら拒否する。**基底は全 Discovery で 1 度だけ作り、安定性の分割で再計算しない。**

## 3. 直交 Procrustes(`_procrustes`)
`Z_src`、`Z_tgt`(n × k)に対し、`min_{Q 直交, s > 0} ‖ s · Z_src Q − Z_tgt ‖_F`。`Z_srcᵀ Z_tgt = A Σ Bᵀ`(SVD)として、`Q = A Bᵀ`、`s = (Σ の対角和) / ‖Z_src‖_F²`。

- **P**(中心化なし): `Z_src = X_R U`、`Z_tgt = X_S U`。変換: `h' = s · (h U) Q Uᵀ + (h − h U Uᵀ)`(`outside_subspace: keep`)。
- **OP**(中心化して復元): `Z_src = (X_R − μ_R) U`、`Z_tgt = (X_S − μ_S) U`。変換: `h' = s_c · ((h − μ_R) U) Q_c Uᵀ + μ_S + ((h − μ_R) − (h − μ_R) U Uᵀ)`。
- 全 Discovery 96 点で推定した `(Q, s)`(P)と `(Q_c, s_c)`(OP)を、`Q_full`、`s_full` と呼ぶ。評価ではこれを使う。

## 4. 安定性の検査(`stability_check`。P と OP のそれぞれ)
- 分割: `n_splits = 20`。分割 j(j = 0, 1, …, 19)の乱数 `rng_j = numpy.random.default_rng(seed + j)`、`seed = 20261117`(つまり seed は 20261117 + j)。`perm_j = rng_j.permutation(96)`。**学習 = `perm_j[:48]`、held-out = `perm_j[48:]`**(96 点を半分ずつ。互いに素)。
- 各分割で、学習の 48 点だけから Procrustes を推定する: `(Q_j, s_j)`。基底 U は全 Discovery のものを使う。**OP の中心化は、全 Discovery の `μ_R`、`μ_S` を使う**(分割ごとには作らない)。P は中心化しない。
- 3 つの指標(分割 j ごとに計算し、20 分割の最大・範囲を取る):
  1. **回転角** `max_rotation_angle_deg = max_j max( |arg λ| )`(度)。λ は `Q_fullᵀ Q_j` の固有値(複素。単位円上)。arg は偏角、`|arg λ|` は 0〜180 度。k = 32 個の固有値のうち最大。
  2. **スケールの範囲** `scale_relative_range = (max_j s_j − min_j s_j) / s_full`。
  3. **held-out の残差** `max_heldout_residual = max_j ‖ s_j · Z_src,h · Q_j − Z_tgt,h ‖²_F / ‖Z_tgt,h‖²_F`。`Z_src,h`、`Z_tgt,h` は held-out の 48 点(P は中心化なし、OP は全 Discovery の μ で中心化)。分母は `Z_tgt,h` の二乗和。

  注意: P の分母 `‖Z_tgt,h‖²` は、中心化していないので、平均成分を含む。そのため、P の残差は OP の残差より小さく出やすい(OP は中心化後の分散に対する比)。0 を返す変換(何も説明しない)の残差は 1。
- 判定: P と OP のそれぞれについて、`max_rotation_angle_deg ≤ 30`、`scale_relative_range ≤ 0.2`、`max_heldout_residual ≤ 0.5` の**3 つすべて**(等号を含む)を満たすとき `stable`。満たさない変換は、評価に使わず `exploratory_only` として記録する。R と O は学習がないので、この検査の対象外。
- 基準の根拠: 実データの分布を見ずに決めた、保守的な目安。k = 32 は学習点 96 の 3 分の 1。結果を見て、基準・k・seed を変更しない。

## 5. 記録
`transforms.json`(`fit_config`、`fit_diagnostics`、`stability`、変換と学習に使った pair_id のハッシュ)と `transforms.npz`。実行ゲート E-4(`transform_stable`)に、P・OP それぞれの指標と `stable` を記録する。

## 6. 数値規約の混在(明記)
変換の学習(上の 1〜4)は、V1 のキャッシュ(別の日・別の環境で、従来の規約=単独 capture で取った隠れ状態)から行う。評価の donor 状態と恒等置換は、この run で `batch_aligned`(`pad_to=320`)により取り直す。両者の差は summary の `cache_vs_fresh_donor_state_max_abs_diff` に記録し、`numerics.json` に `mixed_numerics: true` と学習データの規約を記録する。
