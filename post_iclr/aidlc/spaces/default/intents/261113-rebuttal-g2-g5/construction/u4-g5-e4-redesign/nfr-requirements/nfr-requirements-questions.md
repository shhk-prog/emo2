# NFR Requirements 質問: U4 G5 E4 再設計（u4-g5-e4-redesign）

U4 は**仕様のみ**の Unit です。U0 で決めた共通の NFR を**継承**し、ここでは仕様段階の NFR と、将来の実装の前提となる制約（キャッシュの保護、変換の学習の安定性）だけを確認します。U4-O1〜O5、O7 は、解決するまで実装・GPU 実行の承認の対象外です。

## 根拠となる事実

- V1 の既存キャッシュ（`v1/results/cache/<モデル>/hidden_states_n192.npz`）は読み取り専用で、変更しない。実験の入力として使う場合は、サイズにかかわらず SHA-256 が必須（U0 の Q4）。
- Discovery の Neutral は各タスク 96 点で、次元（約 1,536）より少ない。次元削減または正則化と、Discovery の内側での安定性検証が必須（BR2.8）。数値（k、内部分割の数、基準）は未決（U4-O3）。
- 置換の評価は 729 候補の尤度計算で、数時間規模になりうる（暫定）。

## Q1. [既存資産の保護] キャッシュの扱い

- A. キャッシュは**読み取り専用**で開き、使うファイルの SHA-256 を manifest に記録し、実行の前後で一致を検証する。キャッシュの内容を書き換える操作（保存、追記）を実装に持たない。キャッシュのメタ（`dataset_hash`、`prompt_hash`、`intervention_position`）が、G5 の設定と一致しない場合は、使わずに停止する
- B. 読み取り専用のみ（ハッシュの検証なし）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
既存V1キャッシュは読み取り専用とし、使用ファイル全体のSHA-256を実行前後で照合する。
dataset_hash、prompt_hash、intervention_positionなどの必要なメタデータが不一致、または検証不能な場合は、キャッシュを使用せず停止する。
既存キャッシュの書き換えは禁止する。

## Q2. [統計の妥当性] 学習の安定性検証の記録

- A. 学習の診断（内部分割で学習した変換どうしの主角度とスケールのばらつき、held-out の Discovery Neutral での残差、有効ランク、Q と Q_c の主角度、s と s_c）を、`transforms.json` の `fit_diagnostics` に**必ず**記録し、基準を満たさない変換は使わない（その条件は exploratory_only）。基準は、効果を見ずに、事前の根拠で固定する（U4-O3）
- B. 診断の記録のみ（基準を置かない）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
fit_diagnosticsに次の情報を記録する。
内部分割による変換の安定性
主角度、スケールのばらつき
Discovery Neutralのheld-out残差
有効ランク
QとQ_c、sとs_cの比較
安定性基準は科学的効果を見ずに事前固定する。
基準を満たさない条件は確認的判定に使用せず、exploratory_onlyとする。
次元削減後も有効ランクや変換の識別可能性を検証する。

## Q3. [受け入れ基準] 仕様段階の検証

- A. U4 の受け入れは、(1) 仕様書の規則（BR）と要件（FR4.1〜FR4.3、FR5.6、FR5.8）の対応（traceability の通過）、(2) 未決事項（U4-O1〜O5、O7）の管理表、(3) C9 と仕様書の整合の確認の記録、(4) 実装の承認後の CPU テスト（3.1 の §9 の 11 群。U0 のカバレッジ床 80%）の計画、とする
- B. (1)(2) のみ
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
仕様段階ではtraceability、未決事項管理、C9との整合、将来のCPUテスト計画を受け入れ条件とする。
U4-O1〜O5、O7は継続管理する。


## Consolidated Summary Confirmation

回答の要約（NFR 文書はこの要約に基づいて作成する）:

- キャッシュ（Q1 = A）: 既存 V1 キャッシュは読み取り専用。使用ファイル全体の SHA-256 を実行前後で照合。dataset_hash、prompt_hash、intervention_position などのメタが不一致または検証不能なら、キャッシュを使わず停止。書き換えは禁止。
- 学習の安定性（Q2 = A）: fit_diagnostics に、内部分割による変換の安定性、主角度・スケールのばらつき、held-out 残差、有効ランク、Q と Q_c・s と s_c の比較を記録。安定性基準は科学的効果を見ずに事前固定。基準を満たさない条件は確認的判定に使わず exploratory_only。次元削減後も有効ランクと変換の識別可能性を検証。
- 受け入れ（Q3 = A）: 仕様段階の受け入れ条件は、traceability、未決事項管理、C9 との整合、将来の CPU テスト計画。U4-O1〜O5、O7 は継続管理。
- 共通: U0 の NFR を継承。pytest-cov の追加は別承認。

- Looks correct
- Request changes

[Answer]: Looks correct
