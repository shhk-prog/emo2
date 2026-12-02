# Approval & Handoff 質問

アイデア出しの段階（Ideation）の成果物（`intent-statement`、`stakeholder-map`、`feasibility-assessment`、`constraint-register`、`scope-document`、`intent-backlog`）を、1 枚の概要（initiative brief）にまとめて承認し、設計の段階（Inception）へ進みます。省略したステージは、Market Research、Team Formation、Rough Mockups です（いずれも実施条件に当たらないため）。

すでに決まっていて、ここでは聞き直さないこと: 範囲と優先度（Scope Definition）、制約（Feasibility）、GPU 実行の承認の方法（`run_id` ごと）。

## Q1. [承認] 意図と範囲への合意

最終判断者はご本人です。ここまでの意図（Intent Capture）と範囲（Scope Definition）に合意し、次の段階へ進んでよいですか。

- A. 合意する。Go（次の段階へ進む）
- B. 条件つきで Go（条件を回答欄に記入）
- C. No-go（ここで止めて見直す）
- D. Not yet defined
- X. Other (please specify)

[Answer]:B
条件つきGoとする。
Ideationの意図・範囲に合意し、Inceptionへの移行を承認する。
ただし、今回の承認は実験仕様の設計と計画策定に限定する。
G2〜G5のGPU実行は承認しない。
新規Intentの設計承認とGPU実行承認を分離する。
各実験の仮説、対照群、評価指標、成功基準、実行条件を事前に固定する。
実験ごとの仕様と依存関係を提示し、承認待ちで停止する。
既存のR2/R3/G1 Intent、結果、作業ツリーは保護する。

## Q2. [リスク] 重大なリスクの認識

`raid-log.md` のリスク RK1〜RK7（期限に G3 が終わらない、共有 GPU の混雑、環境由来の数値差、未コミット差分の再現性、否定的な結果、利用条件、G4 のパース失敗）を認識していて、記載の対応の方針で進めてよいですか。

- A. 認識しており、記載の方針で進める
- B. 一部のリスクの対応の方針を変える（内容を回答欄に記入）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
RK1〜RK7のリスクを認識し、raid-log.mdに記載された対応方針を基本的に採用する。
特に以下を重視する。
G3の期限超過時は縮小版を優先する。
GPU混雑時も承認ゲートを省略しない。
環境差と未コミット差分を記録する。
否定的結果も保存し、過剰な主張を避ける。
モデル・データの利用条件を確認する。
G4のJSONパース失敗を事前定義した評価方法で扱う。
Inceptionで新しい重大リスクが判明した場合は、計画を見直して再承認を求める。

## Q3. [資源] 資源の確約

GPU 時間と作業時間について、確約できる範囲を教えてください。

- A. Intent 全体の上限は決めず、`run_id` ごとの承認で都度決める（Feasibility の Q3 と同じ）。作業時間の確約は特にない
- B. 上記に加えて、作業に使える日数または時間の上限がある（回答欄に記入）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
Intent全体のGPU時間上限は設定しない。
各run_idについて、実行コマンド、GPU種別、VRAM、想定時間、dry-run結果を確認して個別に承認する。
作業時間の確約は設けない。
ただし、2026-11-18の公開議論終了を計画上の制約とし、G2を最優先、G3を次点とする。

## Q4. [工程] 残りの工程の進め方

この Intent の残りには、設計の段階（Inception）と、実装・実行の段階（Construction）で、約 23 のステージがあります。多くは製品開発向けの内容で、今回のような実験の仕様設計には重いものが含まれます。どう進めますか。

- A. 計画どおり、すべてのステージを順に進める
- B. 実験の仕様設計と承認ゲートに必要なステージだけに絞った計画を、まず提案してもらう（提案を見て承認してから進める）
- C. 省略するステージを、こちらから指定する（回答欄に記入）
- D. Not yet defined
- X. Other (please specify)

[Answer]:B
InceptionとConstructionの全23ステージを機械的には実施しない。
まず、研究実験の仕様設計、実装、検証、再現性確保、承認ゲートに必要なステージのみを選定した簡略化計画を提示する。
各ステージについて、以下を明示する。
実施・簡略化・省略の区分
判断理由
必要な成果物
前提となる依存関係
承認が必要なタイミング
既存研究への影響、再現性、統計的妥当性、安全なGPU運用に関係する工程は省略しない。
簡略化計画を提示した段階で停止し、承認を待つ。
追加制約：
今回のGoはInceptionへの移行のみを許可する。
GPU実験、Gitコミット、サブエージェントは明示承認まで禁止する。
旧AI-DLC Intentと既存成果物を変更しない。
G2の結果確認をG3本番実行の承認条件とする。
G4・G5の実行はG2・G3の結果確認後に判断する。
Rebuttal本文への結果反映も確認・承認後とする。

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
