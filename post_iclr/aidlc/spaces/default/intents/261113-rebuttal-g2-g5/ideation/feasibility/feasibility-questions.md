# Feasibility & Constraints 質問

前ステージ（Intent Capture）の承認済みの内容を前提にしています。Market Research は、外部市場の検討を含まないため省略しました。レビューで指摘された「G2・G3・G4 の定義が Intent 本文にない」点（R-01）、「G1 の残りの扱い」（R-06）、「GPU 実行の担当」（R-06）は、この質問で確認します。

参考（既存の確認済み事実）:
- G2〜G5 の定義は `docs/rebuttal_iclr2027/rebuttal_draft.md` §4.2 にあります。G2 は V3 の陽性対照（Clinical の活性を中立文へ丸ごと patch、大きい α）、G3 は Gate の再評価（独立データで部位を選び、方向推定を統一、random 対照、pre_V/pre_A 位置を含める）、G4 は自由生成（greedy の JSON をパース）との比較、G5 は E4 の再設計です。
- 既存の実装は `v3/primary/run_rq1_state_induction.py`、`v1/primary/run_phase_c.py`、`scripts/rebuttal/g1_*.py` などにあります。作業ツリーには `likelihood.py` など未コミットの変更が含まれます。
- この環境では `srun`、`sinfo`、`squeue` が使えます。

## Q1. [研究設計] G2〜G4 の定義の確認

G2・G3・G4 の目的と手法は、`rebuttal_draft.md` §4.2 の記述（上の参考）を、この Intent の定義として使ってよいですか。

- A. §4.2 の記述をそのまま定義として使う
- B. 一部を修正して使う（修正点を回答欄に記入）
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
docs/rebuttal_iclr2027/rebuttal_draft.md §4.2 のG2〜G4の定義を正式に採用する。
G2：Clinicalの活性を中立文へ丸ごとpatchし、大きいαを用いるV3陽性対照。
G3：独立データによるGate再評価。部位選択と評価の分離、方向推定の統一、random対照、pre_V/pre_A位置を含める。
G4：greedy自由生成によるJSON回答を解析し、固定候補・teacher forcing条件と比較する。
G5：E4の再設計。絶対状態の置換と陽性対照。
実装前に仮説、指標、成功基準を固定する。

## Q2. [GPU 運用] 使える GPU 資源

SLURM で使えるパーティションと GPU の条件を教えてください。実行時間とメモリの見積りの前提になります。

- A. H200 級 GPU 1 枚を、fairshare 経由で使う（同時に複数ジョブは走らせない）
- B. 複数 GPU を同時に使えるが、1 ジョブは 1 枚
- C. 未確認。仕様段階で `sinfo` などを確認してから決める
- D. Not yet defined
- X. Other (please specify)

[Answer]:C
利用可能なGPU資源は未確認。読み取り専用のsinfo、squeue等でパーティション、GPU種別、VRAM、制限時間を調査し、実行前に提示する。
GPU実行はすべてSLURMのsrun内で行う。同時GPUジョブは原則1件とする。

## Q3. [GPU 運用] GPU 時間の予算

この Intent 全体で使ってよい GPU 時間の上限はありますか。§4.2 の見積りでは G2＋G3 で約 12〜15 GPU 時間です（G4 と G5 は別に数時間〜十数時間）。

- A. G2＋G3 で約 15 時間まで。G4・G5 は結果を見て別途決める
- B. 全体で約 30 時間まで
- C. 上限は決めない。`run_id` ごとの承認で都度判断する
- D. Not yet defined
- X. Other (please specify)

[Answer]:C
Intent全体のGPU時間上限は設定せず、run_idごとに必要時間・GPU資源・コマンドを提示して承認を受ける。
事前承認のないGPU実行は禁止する。G4・G5の実行予算はG2・G3の結果を確認してから判断する。



## Q4. [研究設計] 既存実装の扱い

新しい実験のコードを、既存の実装とどう関係づけますか。主解析の結果と測定プロトコルを変えないことが前提です。

- A. 既存の関数とスクリプトを再利用し、新しい処理は `scripts/rebuttal/` に追加する（主解析のスクリプトは変更しない）
- B. 既存のスクリプトに引数や分岐を追加して拡張する
- C. Not yet defined
- X. Other (please specify)

[Answer]:A
既存の関数を可能な範囲で再利用し、新規実験コードは原則scripts/rebuttal/配下に追加する。
主解析コード・既存結果・測定プロトコルは変更しない。再利用できない部分は理由と差分を示して承認を求める。

## Q5. [組織] 作業ツリーの未コミット変更

現在、`likelihood.py` や `run_rq1_state_induction.py` などに未コミットの変更があります。新しい実験は、これらの変更に依存してよいですか。

- A. 依存してよい。現在の作業ツリーを実験の基準にする（実行時のコミットと差分を記録する）
- B. 依存しない。基準にするコミットを決め、それに合わせて再現できるようにする
- C. 未コミットの変更の内容を確認してから決める
- D. Not yet defined
- X. Other (please specify)

[Answer]:C
未コミット変更の内容を読み取り専用で調査してから、実験に用いるコードの基準を決める。
likelihood.py、run_rq1_state_induction.pyなどの差分を確認し、実験結果への影響と依存関係を報告する。
ユーザーの既存変更をstash、reset、checkout、上書き、コミットしない。
実行時のコミットID、差分、環境情報を記録して再現性を確保する。

## Q6. [法規・ライセンス] 利用上の制約

追加実験で使うモデル、データ、API について、守るべき規制やライセンス上の制約はありますか。

- A. ない。既存の実験と同じモデル・データ（`configs/models.yaml`、既存の刺激 CSV）だけを使う
- B. ある（内容を回答欄に記入）
- C. Not applicable
- D. Not yet defined
- X. Other (please specify)

[Answer]:D
ライセンス・利用条件は現段階では未確認。
既存モデル、刺激データ、データセットの利用条件を確認する。外部APIや新規データの追加は事前承認制とし、制約がないと推測しない。

## Q7. [組織] 期限に対する優先順位

2026-11-18 の公開議論終了までの残りは約 5 日です。時間が足りなくなった場合、何を優先して何を落としますか。

- A. G2・G3 を優先し、G4・G5 は先送りする
- B. G2 を最優先、次に G3 の縮小版（Qwen のみ）とし、G4・G5 は先送りする
- C. G2〜G5 すべてを、モデル範囲を縮めてでも実施する
- D. Not yet defined
- X. Other (please specify)

[Answer]:B
2026-11-18の公開議論終了を考慮し、G2を最優先とする。
次にG3を実施するが、時間不足ならQwen Instructに限定した縮小版を提案し、承認を取る。
G4・G5は原則として後回しにする。
ただしG2〜G5すべての実験仕様は、このIntent内で設計する。

追加制約：

旧R2/R3/G1 Intentには触れない。
新規run_idを使用し、過去の結果を上書きしない。
G2の結果を確認してからG3の本番実行を承認する。
GPU実行は必ずsrun内。
サブエージェントとGitコミットは禁止。
まずFeasibilityと実験計画を完成させ、実行前に承認待ちで停止する。

## Q8. [運用] サブエージェントによる成果物レビューの扱い（Q7 の追加制約との確認）

Q7 に「サブエージェントとGitコミットは禁止」とあります。一方、Intent Capture のレビューで、サブエージェントによる成果物レビューを「以降のレビューもすべて許可」としていただきました。このステージにも成果物のレビュー（助言のみ）がありますが、どちらを優先しますか。

- A. 以前の許可を維持する。成果物のレビューには使ってよい（実験の実行や分析には使わない）
- B. Q7 の追加制約を優先する。サブエージェントは使わず、レビューは省略して進める
- C. ステージごとに都度確認する
- X. Other (please specify)

[Answer]: A. 以前の許可を維持する（成果物のレビュー＝助言のみに限り使う。実験の実行・分析には使わない）

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
