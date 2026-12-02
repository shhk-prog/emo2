# Decision Log — 心理的ガードレール特許 簡易実験（patent_simple）

仕様の変更・暫定決定・承認事項を時系列で記録する。

| 日付 | 項目 | 決定・変更内容 | 理由 | 影響範囲 |
|---|---|---|---|---|
| 2026-12-02 | 作業ディレクトリ・隔離方針 | すべての新規実装・設定・テスト・ドキュメント・結果を `tokkyo/` 配下に集約し、`post_iclr/` 等は変更しない | ユーザー指示（「実装はtokkyo/の下に行い，他のコードは変えないこと」）および既存研究コードの完全性保護 | `tokkyo/` 全体 |
| 2026-12-02 | 既存パッケージとの共存 | `tokkyo/src/affective_empathy_eval/guardrail.py` を配置し、実行時に `affective_empathy_eval.__path__` へ追加してインポートする | `post_iclr/src/affective_empathy_eval/` を改変せずに既存関数と新規 `guardrail.py` を同一パッケージ名で利用するため | `tokkyo/scripts/patent_simple/_common.py`, `tokkyo/tests/test_guardrail.py` |
| 2026-12-02 | 暫定仕様（実装指示書準拠） | モデル=`Qwen2.5-1.5B-Instruct`（`post_iclr/configs/models.yaml` から解決）、言語=英語、第2指標=`D-self⊥`、主制御=`C-rerank`、判定用LLM=`null`（未決定） | `tokkyo/docs/実装指示書.md` の暫定決定に準拠。`judge.backend/model` はユーザー決定まで `e4` を拒否する | `tokkyo/configs/patent_simple.yaml` |
