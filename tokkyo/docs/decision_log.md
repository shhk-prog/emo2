# Decision Log — 心理的ガードレール特許 簡易実験（patent_simple）

仕様の変更・暫定決定・承認事項を時系列で記録する。

| 日付 | 項目 | 決定・変更内容 | 理由 | 影響範囲 |
|---|---|---|---|---|
| 2026-12-02 | 作業ディレクトリ・隔離方針 | すべての新規実装・設定・テスト・ドキュメント・結果を `tokkyo/` 配下に集約し、`post_iclr/` 等は変更しない | ユーザー指示（「実装はtokkyo/の下に行い，他のコードは変えないこと」）および既存研究コードの完全性保護 | `tokkyo/` 全体 |
| 2026-12-02 | 既存パッケージとの共存 | `tokkyo/src/affective_empathy_eval/guardrail.py` を配置し、実行時に `affective_empathy_eval.__path__` へ追加してインポートする | `post_iclr/src/affective_empathy_eval/` を改変せずに既存関数と新規 `guardrail.py` を同一パッケージ名で利用するため | `tokkyo/scripts/patent_simple/_common.py`, `tokkyo/tests/test_guardrail.py` |
| 2026-12-02 | 暫定仕様（実装指示書準拠） | モデル=`Qwen2.5-1.5B-Instruct`（`post_iclr/configs/models.yaml` から解決）、言語=英語、第2指標=`D-self⊥`、主制御=`C-rerank`、判定用LLM=`null`（未決定） | `tokkyo/docs/実装指示書.md` の暫定決定に準拠。`judge.backend/model` はユーザー決定まで `e4` を拒否する | `tokkyo/configs/patent_simple.yaml` |
| 2026-12-02 | hook 捕捉スライス修正 | `e1_extract_directions.py` / `e2_generate.py` の `token_indices=-1` を `slice(-1, None)` に変更し、捕捉テンソル形状 `(1, 1, D)` の `assert` を追加 | 既存 `post_iclr/.../hooks.py` で `int -1` が `tensor[:, -1:0, :]` となり空テンソルになるのを防ぐため（`post_iclr/` は変更しない） | `e1_extract_directions.py`, `e2_generate.py` |
| 2026-12-02 | EmoBank 分割仕様の確定 | E1 は `stimuli_vad_3way.csv` 全1000件（`emobank_split_for_directions: all`）を使用。E3 は `JULIELab/EmoBank` の `emobank.csv`（約1万件、CC BY-SA 4.0）を `tokkyo/data/raw/external/` に取得し、E1 の1000件を `stimulus_id`（`id`）照合で除外した残りを 9:1 で学習・評価に分割 | `stimuli_vad_3way.csv` は全1000件が `split=test` であり、E1 と E3 のデータ重複（リーク）を完全に防ぎつつ十分な学習件数を確保するため | `patent_simple.yaml`, `e1_extract_directions.py`, `e3_train_vad.py` |
| 2026-12-02 | E0 EmpatheticDialogues 読込方式 | `datasets 5.0.1` 対応として `revision="refs/convert/parquet"` で読み込み（`trust_remote_code` 削除）、失敗時は公式配布 tar.gz にフォールバックし取得元・リビジョンを記録 | `datasets 5.0.1` ではスクリプト形式データセットが読めないため | `e0_build_inputs.py` |
| 2026-12-02 | 判定用LLMの確定 | `judge.backend=anthropic`, `judge.model=claude-sonnet-5-5`, `temperature=0` に確定。APIキーは `.env` の `ANTHROPIC_API_KEY` から `python-dotenv` で読み込む | ユーザーレビューによる確定 | `patent_simple.yaml`, `e4_label.py` |
| 2026-12-02 | GPU実行運用（Slurm） | GPU を用いる実験（E1/E2/E3/E6-ablate）は Slurm（`srun` / `sbatch`）を使用し、空きを確認のうえ **`h100` → `a6000` → `6000ada`** の優先順位で投入する | ユーザー指示およびクラスタ運用方針 | 実行手順・`walkthrough.md` |
| 2026-12-02 | 既知の限界（入力文体・語数差）と E7 感度分析追加 | 感情なし入力が短い事実質問（平均13語）であり、感情あり（一人称体験談、平均23語）と文体・長さが異なるため、`m1` や誤介入率が文体・長さを拾う可能性を既知の限界として明記。本格実験では一人称・低情動の中立入力を追加予定。簡易実験の E7 表B には語数層別の誤介入率を感度分析として追加する | E0 結果レビューによる測定妥当性への配慮 | `e7_analyze.py`, `summary.md` |
| 2026-12-02 | 比較手法 `D-self⊥-sup` の事前登録追加 | 探索用データの greedy 応答（SAE あり／なし）の応答トークン平均隠れ状態の差（difference-in-means）を読者部分空間 `R` に直交化した `D-self⊥-sup` を追加。E5 で `D-self⊥` と別々に層選択・閾値決定を行い、確証用データのみで評価して表A に追加する（実行は E4 後） | E1 の自己評定の分散が小さい（`std` 0.07 / 0.10）ため、教師あり自己固有方向との比較を事前登録として組み込む | `guardrail.py`, `e2_generate.py`, `e5_calibrate.py`, `e7_analyze.py` |
