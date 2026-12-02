# Functional Spec: U4 G5 E4 再設計（u4-g5-e4-redesign）

**この文書は仕様書で、コードは含みません。U4 は仕様設計のみが承認の対象で、実装と GPU 実行は承認されていません。** 実装・GPU の dry-run・本番は、G2（U1）・G3（U2）の結果と残り時間を確認してから個別承認します（BR7.2）。共通の部品（run_id、manifest、保護、承認の記録）は U0 の仕様に従います。上流: `requirements`（FR4.1〜FR4.3、FR5.6、FR5.8）、`contract-summary`（C9）。ワークフローと判定は、この文書が正本です。**2026-11-14 の第 3 段階の再承認で更新: G5 は確認的判定を行わず、記述的に報告します**（U0 の NFR2.3、NFR2.7、NFR-O1a。θ は撤廃し、U4-O1 は解決済み）。

## 1. 目的

既存の E4 は、Reader のペア内差分を Self に注入する操作で、タスクの平均オフセットは構成上相殺され、Qwen Instruct では同じタスク内の対照（Self → Self）でも効果が検出できず、判定不能でした。G5 は、これを**絶対状態の置換**で再設計し、(a) 整列・補正の有無（R、O、P、OP）、(b) 同じタスク内の陽性対照、(c) Discovery で学習した変換を Confirmation で固定して評価、により、「座標系の補正でタスク間の転移が改善するか」を調べます。**G5 の結果は、層 1 での検証に限った記述で、既存 E4 の判定不能を覆す保証はありません。**

## 2. 固定した設定（実行前の固定。FR5.6）

| 項目 | 値 | 根拠 |
|---|---|---|
| モデル | Qwen2.5-1.5B-Instruct のみ | Q1、Q8 |
| 層、位置 | 層 1、`prompt_end`。再選択なし | 既存 E4 の Primary 層（R4 の保存結果）。Q1 |
| 測定空間 | VAD-729（V1） | Q5。VA-81 とは直接比較しない |
| 分割 | V1 の既存 discovery 96 / confirmation 96 | Q4。既存 E4 との比較可能性 |
| 条件 | R、O、P、OP | Q2。個別に報告 |
| 変換の学習データ | Discovery の Neutral 入力のみ（Reader と Self の対応する Neutral） | Q6 |
| 陽性対照 | Self → Self（主）、Reader → Reader（補助）。sham は random donor と恒等置換 | Q3 |
| 報告する指標（記述的。成功基準ではない） | β（n_i 自身の符号）、Δβ = β_matched − β_random、陽性対照。既存 E4 の比は記述的副次 | Q7、BR6.1 |
| 結果整理用の 8 比較 | R、O、P、OP × V、A。確認的 family ではない。Holm は表示用、p 値は M5 型の探索的な参考値（設計は未決 U4-O2） | BR6.3、U0 の NFR2.3 |
| 区間 | pair_id 単位のパーセンタイル ブートストラップ、B = 1000、seed 42、95% | 主解析と同じ |
| 閾値 θ | **撤廃**（U4-O1 は解決済み） | BR6.2。U1 の H1 と同じ理由 |
| 陽性対照の符号規約 | n_i 自身の符号（主）。期待方向（AIPSY_EXPECTED_DIRECTION version 1.0.0、hash af53da940c835a9b）は副次。結果を見る前に固定 | BR3.4 |

## 3. 条件の定義（BR2.1、BR2.2）

X_R、X_S: Discovery の Neutral の隠れ状態（行がペア、層 1・`prompt_end`）。μ_R、μ_S: その平均。donor は同じペアの Reader の Clinical（h_R,clin）、recipient は Self の Neutral の実行。

| 条件 | 置換する状態 h' | 学習するもの |
|---|---|---|
| R | h_R,clin | なし |
| O | h_R,clin − μ_R + μ_S | μ_R、μ_S |
| P | s · h_R,clin · Q（中心化なし） | 直交行列 Q、スケール s（‖s·X_R·Q − X_S‖ を最小化） |
| OP | s_c · (h_R,clin − μ_R) · Q_c + μ_S | 中心化後の Q_c、s_c、および μ_R、μ_S |

P と OP の**定義上の違いは中心化の有無だけ**で、平均の差し引きと復元は OP が行う（処理の重複がない）。**ただし、推定される回転行列（Q と Q_c）とスケール（s と s_c）も、中心化の有無により異なり得る**ため、P と OP の効果の差を「中心化だけの因果効果」と断定しない（BR2.7）。Q と Q_c の主角度、s と s_c を記録し、差は条件の組み合わせ全体の差として記述的に報告する。PCA を使う場合は、次元 k で学習し、部分空間の外の成分を保持するか破棄するかを fit_config に固定する。**Discovery の Neutral は各タスク 96 点で、次元（Qwen2.5-1.5B は 1,536）より少ないため、全次元の Procrustes は一意に決まらない**（BR2.5）。次元削減（k < 96）または正則化を実行前に固定し（U4-O3）、学習の安定性を Discovery の内側だけで検証する（Discovery の内部分割で学習した変換どうしの主角度・スケールのばらつきと、held-out の Discovery Neutral での残差。基準は事前固定、満たさない変換は使わず exploratory_only。BR2.8）。

## 4. ワークフロー

### W1: 学習（CPU の可能性あり。3.5 で確認）

1. U0 の W1（出力先、承認の記録、保護の実行前ダイジェスト、`manifest.start.json`）。
2. Discovery の Neutral の隠れ状態（Reader、Self）を、V1 のキャッシュ（読み取り専用）から取得できるかを確認する（BR7.3）。できなければ、学習用の隠れ状態の取得を別の GPU run（別承認）とする。
3. μ_R、μ_S、Q、s、Q_c、s_c を学習し、学習に使った pair_id の SHA-256、変換の SHA-256、診断（残差、有効ランク）を `transforms.json` に保存する（C9、BR2.4）。

### W2: 置換の評価（GPU。本人が srun の中で実行。承認の後）

1. 変換のハッシュを検証した後、Confirmation 96 ペアについて、clean（Neutral、Clinical）、R、O、P、OP の matched donor と random donor、Self → Self、Reader → Reader の陽性対照、恒等置換を評価する（VAD-729 の 729 候補の期待値）。
2. 各尤度計算の記録を保存する（G1 と同じ形式）。
3. U0 の W2（保護の実行後ダイジェスト、`manifest.json`）。

### W3: CPU での集計と判定

1. β、Δβ（matched − random donor）、既存 E4 の比（副次）、陽性対照を、条件 × 軸ごとに、区間つきで記述的に計算する（BR6.1）。
2. 8 比較の一覧に、Holm の表示（探索的な参考値）と、探索的な p 値を付ける（BR6.3）。p 値は、並べ替えの設計（U4-O2）の確定後にのみ出力する。
3. 陽性対照の記述的な状態（`detected`、`reverse_direction_observed`、`not_detected`、`not_evaluable`。BR3.4）を付け、`detected` でない軸の Reader → Self に `sensitivity_limited` を付ける（BR3.3）。
4. 層の分離（BR6.5）を記録する。科学的判定は常に `inconclusive`（理由に `method_unvalidated`、L1 の不合格があれば `quality_gate_failed:<ID>`）。`established`、`not_established` は出力しない（BR6.4）。L1 の不合格を効果不存在と解釈しない。

### W4: 承認の流れ

| 順 | 内容 | 承認 |
|---|---|---|
| 1 | この仕様書（3.1）の承認 | 本人（仕様設計のみ） |
| 2 | 未決の値（U4-O2〜O5。O1 は撤廃で解決済み）の固定と再承認 | 本人 |
| 3 | G2・G3 の結果と残り時間の確認の後、3.5 の実装計画と CPU 検証の承認 | 本人 |
| 4 | dry-run、本番（それぞれ別の run_id、事前承認） | 本人 |
| 5 | 結果の確認 | 本人 |
| 6 | 他モデルへの拡張 | 本人（別承認） |

## 5. 統計の設計（実装前に固定。未決を含む）

- **報告する指標（記述的。成功基準ではない）**: β(c, x) = Σ s_i(c, x) n_i(x) / Σ n_i(x)²。s_i は条件の期待値 − Neutral の期待値、n_i は Self 自身の Clinical − Neutral の自然な差（n_i 自身の符号を使う）。
- **比較量**: 各条件 c の matched donor に対する、対応する random donor の差 Δβ(c, x) = β_matched(c, x) − β_random(c, x)。
- **陽性対照の記述的な状態（BR3.4）**: Δβ_pc の区間で、`detected`（下限 > 0）、`reverse_direction_observed`（上限 < 0。観測された方向と区間を記録）、`not_detected`（0 を含む）、`not_evaluable`。符号規約（n_i 自身の符号が主、期待方向は副次）は結果を見る前に固定する。生の効果量の下限 > 0 を無条件の条件にしない。期待方向との一致（`expected_direction_agreement`）を別に記録する。記述的な感度診断で、確認的な効果判定ではない。
- **探索的な p 値（設計は未決 U4-O2）**: ペアごとに matched と K 本の random donor の K + 1 個の結果のラベルを入れ替える並べ替え（M5 型）。確定するまで、計算法を確定済みとして扱わず、p 値を出力しない。
- **ゲート条件（L1。統計的成立条件ではない）**: 恒等置換が許容誤差以内、split の一致、実行の検証（U0）の合格、変換の学習の安定性、結果の欠落がない。自然な差 n_i の符号と大きさは L2 の記録で、mean|n_i| の区間は検出感度の証拠にしない。
- **注記**: 既存 E4 の Qwen Instruct（層 1）の Self の自然な差（期待方向を揃えた平均）は V 0.0162、A 0.0350 で、小さい。

## 6. 根拠の限界と解釈上の制約（必ず記録）

1. 層 1・`prompt_end`・Qwen2.5-1.5B-Instruct・VAD-729 のみの結果。ほかの層・位置・モデルには一般化しない（BR1.2）。
2. 層 1 は既存 E4 で陽性対照の感度不足が疑われた層。Self → Self が `detected` でない（`not_detected`、`reverse_direction_observed`、`not_evaluable`）場合は、**検出感度不足の可能性**があり、Reader → Self の結果は `sensitivity_limited`（`exploratory_only` として表示）で、効果不存在の証拠にしない（BR3.3、BR6.5）。逆方向が観測された場合も、原因（符号規約、自然差の構造、介入感度）を断定しない。Reader → Reader だけの `detected` は Self 側の感度を保証しない。陽性対照の状態は記述的な感度診断で、確認的な効果判定ではない。
3. 新しい独立データによる検証ではない。V1 の Confirmation 96 ペアは既存 E4 で使用済みで、層の選択も V1 の discovery（E3、E1）で行われた（BR4.2）。
4. Neutral のみで学習しても、タスク差や刺激内容による交絡は完全に除去されない（BR2.6）。
5. 測定空間は VAD-729。V3 の VA-81（G2、G3）と絶対値・回復率を直接比較しない。G2 は参考で、G5 の陽性対照の代替ではない（BR5.1）。
6. 絶対状態の置換は、既存 E4 の差分の注入とは別の操作。既存 E4 との比較は、記述的副次（既存の比）に限る。
7. 刺激スパン全体の置換は未実施（Could）。
8. P と OP の効果の差は、中心化だけの因果効果とは断定しない（回転・スケールも異なり得る。BR2.7）。中心化だけの寄与の分離は、今回の確認的 family に含めない。
10. 確認的検定を採用していない（U0 の NFR2.3、NFR2.7）。探索的 p 値と Holm の表示は、第一種の誤りの制御や仮定の成立を保証しない。並べ替えの設計は U4-O2 が未決のため、確定済みの方法として扱わない。
11. β は自然な差の平均だけでも大きな値になりうる。Δβ は感情の内容と話題・文脈の転移を区別できない。θ は撤廃済みで、回復量の数値基準は置かない。
9. 層 1 では、Reader と Self の `prompt_end` が同じトークン（チャットテンプレートの末尾）である可能性があり、タスク間の隠れ状態の差が小さい可能性がある。これは**未確認の仮説**で、学習の診断（fit_diagnostics）で確認し、結論に使う場合は根拠を示す。

## 7. 実行時間の見積り（暫定。GPU での検証の前に確定値としない）

変換の学習は CPU（キャッシュを使える場合）。置換の評価は、1 ペアあたり、clean 2 + 4 条件 × (matched 1 + random donor の本数) + 陽性対照と sham で、729 候補の尤度計算が必要。729 候補・96 ペアでは G1-b の実績（約 0.25 秒 / 計算）の延長で数時間規模になりうる。random donor の本数（U4-O5）と合わせて、3.5 の計画で総計算回数を再算出する。`rebuttal_draft.md` の見積り（1 モデル・1 層あたり 12〜20 分）は参考で、確定値ではない。

## 8. 異常系

| 状況 | 振る舞い |
|---|---|
| 学習の入力に Clinical または Confirmation の pair_id | 検証エラー、failed |
| Confirmation の pair_id 集合が R4 の保存結果と一致しない | run を failed |
| 変換のハッシュが一致しない | 評価を拒否 |
| fit_config、random_donor_spec が null | 承認しない |
| 確認的な値（established、not_established）の出力を要求された | 出力しない（予約）。科学的判定は常に inconclusive |
| 陽性対照が `detected` でない | Reader → Self に `sensitivity_limited`。逆方向の観測は `reverse_direction_observed` として方向と区間を記録 |
| キャッシュのメタ（dataset_hash、prompt_hash 等）が一致しない | キャッシュを使わず、再取得を別承認 |
| execution_status が failed | 科学的判定は not_applicable |

## 9. 契約と CPU テスト（実装の承認後）

C9（入出力）、C2（manifest）、C6（結果）に従う。**C9 との差**: C9 の入力は「C3 の split.json（新しい分割）」と条件 4 つ（raw、offset、procrustes、陽性対照）だが、Q4 で V1 の既存の分割を使い、条件は R、O、P、OP と、Self → Self・Reader → Reader の陽性対照、sham に拡張した。**契約の変更（U4-O6）は 2026-11-14 に承認され、`contract-summary.md` の C9 と「契約の変更の記録」に反映済み**（split、4 条件、陽性対照、sham、site、`fit_diagnostics`。旧契約と既存の run は変更しない）。C9 と本書の整合（split、条件、site、学習データ、`transforms.json`）を確認した。追加する CPU テスト（モックのモデル、GPU なし）: (1) P と OP の数式（定義上の違いが中心化の有無だけであること。既知の回転で復元）、(1b) 学習の安定性検証（内部分割、主角度、k ≥ n の拒否、基準未達で exploratory_only）、(2) 変換の学習が Discovery の Neutral のみであること、(3) 学習のハッシュと再現性、(4) 全次元の学習が n < d で拒否される、または fit_config を要求すること、(5) Holm は表示用（8 比較）、(6) β と Δβ の計算、(7) random donor が自分のペアにならない、(8) 陽性対照が `detected` でないとき Reader → Self に `sensitivity_limited` が付き、逆方向が `reverse_direction_observed` として方向と区間を記録され `not_detected` に埋もれない、(9) θ が存在せず、確認的な値（established、not_established）が出力されない、(10) キャッシュの読み取り専用（ハッシュの不変）、(11) 必須の解釈上の制約、(12) 探索的 p 値の注記（NFR2.8。U4-O2 の確定前は p 値を出力しない）、(13) 陽性対照の記述的な状態の導出（符号規約が結果に依存しないこと、生の効果量の下限 > 0 を条件にしないこと、期待方向との一致の別記録）。

## 10. 未決事項（追跡。固定してから実行し、結果を見て変更しない）

| ID | 内容 | 解決の時期 |
|---|---|---|
| U4-O1 | 閾値 θ | **解決済み（撤廃。2026-11-14 の第 3 段階の承認）** |
| U4-O2 | 探索的な並べ替え p 値の設計（B_perm、seed、ラベルの単位）。確定するまで計算法を確定済みとして扱わない | 実装の承認の前 |
| U4-O3 | fit_config: PCA の有無・次元 k（k < 96）、変換の推定方法、スケール推定、正則化、部分空間外の成分の扱い、安定性検証（内部分割の数、主角度・スケールのばらつき・held-out 残差の基準）。Discovery の結果ではなく事前の根拠で固定 | 学習の承認の前 |
| U4-O4 | 陽性対照の記述的な状態の定義と符号規約の確認（数値基準は置かない。将来の採用は NFR-O1b）。結果を見る前に固定 | 本番の承認の前 |
| U4-O5 | random donor の本数、選び方、seed | 実行の承認の前 |
| U4-O6 | C9 の変更（split、条件）の再承認 | **解決済み**（2026-11-14 承認。C9 に反映済み） |
| U4-O7 | V1 キャッシュが層 1・`prompt_end`・必要な課題を含むか（CPU の学習の可否） | 3.5 の計画 |

あわせて継続管理: U1 の H2、H3、U1-O1（H1 は解決、H4 は終了）、U2 の O1〜O3 と U2-O4、U3 の U3-O1〜O3、NFR-O1b。

## 11. 要件の対応

FR4.1 は BR1.1、BR1.2、BR2.1、BR3.1〜BR3.3、BR5.1、BR6.5。FR4.2 は BR2.4、BR2.6、BR4.1、BR4.2、BR7.3。FR4.3 は BR2.2、BR2.3。FR5.6 は BR2.5、BR3.4、BR6.1、BR6.2、BR7.1、BR7.2。FR5.8 は BR6.3、BR6.4。

## Assumptions & Open Questions

- U4-O1〜O7 は §10。
- 層 1 でのタスク間の差の大きさは未確認（§6 の 8）。
