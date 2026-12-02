# Tech Stack Decisions: U0 共通基盤（共通の技術選択。U1〜U4 が継承）

新しい技術の導入はありません。既存の環境を使い、**新しい依存は、別承認なしに追加しません**。

## Sources

- `aidlc/spaces/default/codekb/emo2/technology-stack.md`（`uv.lock` の版）、`nfr-requirements-questions.md`（Q1〜Q9）、`security-requirements.md`（NFR1〜NFR6）。

## 決定

| 項目 | 決定 | 根拠 |
|---|---|---|
| 言語・環境 | Python 3.12（`.venv`、uv 管理）。グローバル環境に入れない | プロジェクトの規約（`AGENTS.md`）|
| 主要ライブラリ | torch 2.14.0、transformers 5.17.0、numpy 2.5.3、scipy 1.18.1、pytest 9.1.1、ruff 0.16.8（`uv.lock`） | 既存の環境。版は manifest に記録（NFR1.1） |
| 新規コードの場所 | `scripts/rebuttal/` の新規ファイルと、必要な場合の新規モジュール。既存のコード・結果・測定プロトコルは変更しない | NFR3、要件の制約（T2） |
| 設定 | 数値・seed・モデル名は `configs/` の新規ファイル。コードにハードコードしない | プロジェクトの規約 |
| 統計 | 既存の統計関数は変更せず、新しい統計処理を共通モジュール 1 つに集約（numpy、scipy のみ）。**確認的な成立を表す値は出力せず、Δβ、区間、探索的な参考 p 値、Holm の表示を提供する** | NFR2.1、NFR2.7、NFR2.8 |
| モデルの読み込み | pinned revision、オフライン（ローカルキャッシュのみ）、外部 API なし | NFR1.6、NFR6.2 |
| テスト | pytest（CPU、モックのモデル）。カバレッジの測定は `pytest-cov` を**別承認**で dev 依存に追加（承認まで追加しない） | NFR4.2 |
| Lint、整形 | ruff（対象を絞る。`verification-command.txt`） | NFR4.1 |
| 出力 | 新規 `results/rebuttal/<run_id>/` のみ（manifest、`manifest.start.json`、`run.log`、結果の表） | NFR3.5、NFR5.5 |

## 検討した代替案

- **カバレッジの測定**: (a) `pytest-cov` を追加（採用の方針。別承認）、(b) 標準ライブラリ等で測る（追加の依存がないが、方法と精度の検討が必要）、(c) カバレッジの床を置かず、BR とテストの対応で代替（org の既定の緩和にあたるため不採用）。
- **モデルの読み込み**: (a) オフライン（採用）、(b) ネットワークから取得（revision の取り違え、再現性の低下のおそれがあるため不採用）。
- **統計処理**: (a) 共通モジュールに集約（採用）、(b) Unit ごとに独自実装（整合の検証が難しく、H5 の整合に反するため不採用）。
- **確認的検定の候補**（M1 パーセンタイル反転、M4 bootstrap-t、W-Rad、W-Mam、T-norm、M5 ラベル並べ替え、M5 の変種 R1・R2）: V1〜V9 の CPU 検証（合成）で、第一種の誤りの制御が妥当と確認できず、確認的検定としては不採用（M5 は探索的な参考値としてのみ使う）。これは現時点の運用判断で、検定が原理的に不可能という主張ではない（NFR-O1b）。

## Assumptions & Open Questions

- `pytest-cov` の導入は NFR-O3（別承認）。
- 確認的検定を採用しないことは NFR-O1a（決定済み）。将来の妥当な確認的検定の開発・検証は NFR-O1b（未解決、着手は別承認）。
