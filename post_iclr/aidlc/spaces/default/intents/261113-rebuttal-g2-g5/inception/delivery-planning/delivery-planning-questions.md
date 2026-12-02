# Delivery Planning 質問

承認時の指示で決まっていること（聞き直しません）: U0〜U4 の依存関係とコード依存（U1・U2 が U0 に依存、U3・U4 は仕様のみで依存なし）、優先順位（G2 を最優先、次に G3）、承認ゲート（仕様、実装、CPU 検証、GPU の dry-run と本番を `run_id` ごとに分離、G2 の結果確認から G3 本番の承認）、未決事項は 3.1 または 3.5 の前に解決しGPU 実行の前に残さないこと、GPU の実行は本人がターミナルで行うこと。サブエージェント、Git コミット、実験コードの実装、GPU 実行は禁止のままです。

ここでは、計画を作るために選択が必要な点だけを確認します。この計画で使う言葉: **Bolt**は、作業の一部分を作って動く状態まで持っていく 1 回の作業のまとまりです。

## 読み取り調査で確認した事実（回答の前提）

- Construction の進め方の既定は、Unit ごとに順に進める方式（unit-major、直列）です。もう一つは、ステージごとに全 Unit をまとめて進める方式（stage-major）です。サブエージェントを使えないため、並列実行（swarm）は選べません。
- 作業ツリー全体の `ruff check .` は 4967 件のエラー、`ruff format --check .` は 222 ファイルが要整形で、**新しいコードと関係なく失敗します**。一方、これまでの再解析（rebuttal）関連のファイル（`scripts/rebuttal`、`tests/test_rebuttal_g1.py`、`tests/test_reanalysis.py`、`src/affective_empathy_eval/reanalysis.py`）は、`ruff check` と `ruff format --check` の両方に合格しています。`pytest` は全体で 341 件が合格（3 件は除外）し、約 98 秒でした。
- 今日は 2026-11-14 で、期限の 2026-11-18 まで約 4 日です。

## Q1. [工程] Construction の進め方

仕様（3.1）の承認、実装（3.5）の承認、GPU の承認は分離します。次のどちらで進めますか。

- A. ステージごとに全 Unit をまとめて進める（stage-major、直列）。まず全 Unit の仕様（3.1）と非機能要件（3.2）を作って承認し、その後に実装（3.5）と CPU の検証（3.6）へ進む。仕様を先に並行して固められ、G2・G3 の実装に早く入れる
- B. Unit ごとに順に進める（unit-major、直列）。U0 の仕様から実装まで終えてから U1 へ、というように進める。承認の単位は分かりやすいが、U1 以降の仕様が U0 の実装の完了を待つことになる
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
stage-major（直列）を採用する。
U0〜U4の3.1 Functional Designと3.2 NFR Requirementsを先に完成・承認し、その後にU0、U1、U2の実装とCPU検証を順次進める。
仕様承認、実装承認、GPU実行承認は分離する。

## Q2. [工程] Bolt の束ね方

Bolt（作業のまとまり）を、どう束ねますか。承認時の指示「U3・U4 の仕様作成は U0 の実装の完了に依存させない」に関わります。

- A. 仕様を先に束ねる: Bolt 1 = 全 Unit の仕様と非機能要件（U0〜U4 の 3.1、3.2）、Bolt 2 = U0 の実装と CPU 検証、Bolt 3 = U1 の実装と CPU 検証、Bolt 4 = U2 の実装と CPU 検証。GPU の承認は Bolt の外
- B. Unit ごとに束ねる: Bolt 1 = U0（仕様から CPU 検証まで）、Bolt 2 = U1、Bolt 3 = U2、Bolt 4 = U3・U4（仕様のみ）。GPU の承認は Bolt の外
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
Bolt 1：U0〜U4の仕様設計とNFR確定
Bolt 2：U0の実装・CPU検証
Bolt 3：U1（G2）の実装・CPU検証
Bolt 4：U2（G3）の実装・CPU検証
G4・G5は仕様のみとする。
GPU dry-runと本番実行はBoltに含めず、run_idごとの個別承認とする。

## Q3. [日程] 内部の作業目標日

公開議論の終了（2026-11-18）が正式な期限で、内部の目標日は設定してよい、とのことでした（GPU 実行の自動承認とは扱いません）。目標日を、どうしますか。

- A. 私が計画に提案する（2.9 の成果物に日付を案として載せ、承認の際に確認する）
- B. 設定しない（順序と承認ゲートだけを定める）
- C. こちらで指定する（回答欄に日付を記入）
- D. Not yet defined
- X. Other (please specify)

[Answer]: C
11/16



## Q4. [GPU 運用] GPU 実行の可能な時間帯

GPU の実行は、承認を得た後に本人がターミナルで行います。計画の日程に関わるため、実行できる時間帯を教えてください。

- A. 承認後、その日のうちに随時実行できる
- B. 実行できる日・時間帯が限られている（回答欄に記入）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A


## Q5. [検証] Construction の検証コマンドの範囲

各 Unit の完了時に使う検証コマンド（あとで別に、コマンドの文字列として承認を求めます）の範囲を決めます。作業ツリー全体の `ruff` は、上の事実のとおり、新しいコードと無関係に失敗します。

- A. `pytest` は全体（約 98 秒）、`ruff check` と `ruff format --check` は、再解析（rebuttal）関連と、この Intent で追加する新しいファイルに限定する
- B. `pytest` と `ruff` の両方を、作業ツリー全体に対して実行する（現状では `ruff` が失敗するため、既存のエラーの修正が先に必要になる）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
pytest：既存テスト全体を実行する。
ruff check：既存のrebuttal関連ファイルと今回追加・変更したファイルを対象とする。
ruff format --check：同じ対象範囲で実行する。
既存の全体ruffエラー4967件と整形対象222ファイルは今回の修正対象外とする。
既存テスト341件合格・3件除外をベースラインとして記録する。
新規・変更ファイルに起因するエラーは残さない。
追加条件：
2.9では計画と承認ゲートのみを作成する。
実装、GPU実行、Gitコミット、サブエージェントは禁止を継続する。
成果物を提示してPlan Approval待ちで停止する。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
