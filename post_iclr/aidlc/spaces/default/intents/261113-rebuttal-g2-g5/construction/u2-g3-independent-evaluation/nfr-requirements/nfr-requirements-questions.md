# NFR Requirements 質問: U2 G3 独立評価（u2-g3-independent-evaluation）

U0 で決めた共通の NFR を**継承**します。ここでは U2 固有の追加だけを確認します。U2 の O1〜O3（分割 seed、RQ2 の 15 ペア、選択手続き・対照 seed）と、C2 の条件（積集合の検定、既存 Gate の副次の保存など）は、解決するまで実装・GPU 実行の承認の対象外です。

## 根拠となる事実

- GPU の処理は 2 段階: (i) Discovery の隠れ状態の取得（約 200 回の前向き計算。暫定）、(ii) Confirmation の Gate 評価（1 つの「部位 × 軸」あたり、96 ペアで約 15〜16 分。暫定）。`pre_V`、`pre_A` を含めると増える。
- Discovery の処理の出力（選択済み設定のハッシュ）を記録した後に、Confirmation を評価する規則（BR1.3）。

## Q1. [GPU 運用] 時間と資源の初期値

- A. 想定時間は 3.5 の計画で総計算回数（3 位置、K = 5 の対照を含む）を再算出して提示する。それまで**暫定の初期提案を置かない**（数値の根拠がまだない）。`srun --time` の上限は、U0 の Q5 に従い、想定の 2 倍を初期提案とし、本人が承認時に決める。Discovery の処理（i）と Confirmation の評価（ii）は別の `run_id`
- B. 今、暫定の時間（例: 合計 1 時間）を置く
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
DiscoveryとConfirmationを別run_idとする。
時間と資源は3.5で計算量を再算出してから提示する。
srun --timeは見積りの2倍を初期提案とし、本人が個別承認する。

## Q2. [統計の妥当性] 漏れの防止の検証

- A. Discovery 処理の入力に Confirmation の `pair_id` が含まれないこと、Confirmation の評価が選択済み設定のハッシュの検証の後であること、選択済み設定が評価中に変更されないことを、**CPU のテストと実行時の検証の両方**で必須とする。検証に失敗した run は `failed`
- B. 実行時の検証のみ
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
DiscoveryとConfirmationのpair_id非重複、選択済み設定のハッシュ、評価中の設定不変性を、CPUテストと実行時検証の両方で確認する。
不一致時はfailedとし、確認的結果として使用しない。
なお、過去の192ペアの使用履歴による独立性の制約は、この検証だけでは解消されない。

## Q3. [受け入れ基準] U2 固有の検証

3.1 の §8 は 11 群の CPU テスト（分割、漏れ、層選択、方向と対照、Holm、三値判定、表の分離、C7、制約の必須、15 ペア除外、重なりの件数）を定めています。C2 の条件により、4 基準の AND と積集合の検定の整合の検証が必要です。

- A. §8 の 11 群に加え、**(12) 4 基準の AND と積集合の検定の整合**（既知の入力）、**(13) 既存 Gate（補正なし 95% 区間・2 値）の副次の保存が、既存の `evaluate_go_no_go_gate` と同じ入力で同じ判定になること**（既存関数は変更せず、結果の一致だけを検証）を受け入れ基準に加える。U0 のカバレッジの床（80%）を適用
- B. §8 の 11 群のみ
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
既存11群に次の2群を追加する。
4基準のAND判定と積集合の検定の整合性
既存evaluate_go_no_go_gateとの副次判定の一致
既存Gate関数は変更しない。
新規コード行カバレッジ80%以上を適用する。

## Consolidated Summary Confirmation

回答の要約（NFR 文書はこの要約に基づいて作成する）:

- GPU 運用（Q1 = A）: Discovery と Confirmation は別 run_id。時間と資源は 3.5 で計算量を再算出してから提示。srun --time は見積りの 2 倍を初期提案とし、本人が個別承認。
- 漏れ防止（Q2 = A）: Discovery と Confirmation の pair_id 非重複、選択済み設定のハッシュ、評価中の設定の不変性を、CPU テストと実行時検証の両方で確認。不一致は failed とし、確認的結果として使わない。過去の 192 ペアの使用履歴による独立性の制約は、この検証だけでは解消されない。
- 受け入れ（Q3 = A）: §8 の 11 群に、(12) 4 基準の AND と積集合の検定の整合、(13) 既存 evaluate_go_no_go_gate との副次判定の一致、を追加。既存 Gate 関数は変更しない。新規コード行カバレッジ 80% 以上。
- 共通: U0 の NFR を継承。統計共通モジュールの p 値の定義は実装前に確定。pytest-cov の追加は別承認。

- Looks correct
- Request changes

[Answer]: Looks correct
