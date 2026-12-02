# NFR Requirements: U4 G5 E4 再設計（u4-g5-e4-redesign）

U0 の NFR（`../../u0-common-foundation/nfr-requirements/security-requirements.md`）を**継承**し、仕様段階の NFR と、将来の実装の前提となる制約（キャッシュの保護、変換の学習の安定性）だけを定義します（コードは含みません）。U4 は仕様のみの Unit で、3.2 は NFR 文書の作成のみです。実装、GPU 実行、Git コミット、サブエージェントは承認されていません。U4-O2〜O5、O7 は、解決するまで実装・GPU 実行の承認の対象外です。**2026-11-14 の第 3 段階の再承認で更新**: NFR2.43、NFR4.41 を書き換え、NFR2.44、NFR3.42 を追加した。確認的判定は採用しない（U0 の NFR2.3、NFR2.7、NFR-O1a）。

## Sources

- `requirements`（NFR1〜NFR6）、U4 の 3.1（`functional-spec.md`、`rules.md`）、契約 C9（2026-11-14 変更後）、U0 の NFR 文書、`nfr-requirements-questions.md`（Q1〜Q3、要約確認済み）。

## U0 から継承する要件

NFR1.1〜NFR1.6、NFR2.1〜NFR2.6、NFR3.1〜NFR3.5、NFR4.1〜NFR4.6、NFR5.1〜NFR5.5、NFR6.1〜NFR6.2。

## U4 固有の要件

| ID | 要件 | 検証の方法 |
|---|---|---|
| NFR3.41 | 既存の V1 キャッシュ（`v1/results/cache/<モデル>/hidden_states_n192.npz` など）は**読み取り専用**とし、使用ファイル全体の SHA-256 を実行の前後で照合する。キャッシュの書き換え（保存、追記）を実装に持たない。`dataset_hash`、`prompt_hash`、`intervention_position` などの必要なメタデータが、不一致または検証不能な場合は、キャッシュを使用せず停止する | 前後のハッシュの不一致で failed のテスト、メタ不一致で停止するテスト |
| NFR2.41 | 変換の学習の診断（内部分割による変換の安定性、主角度とスケールのばらつき、held-out の Discovery Neutral での残差、有効ランク、Q と Q_c・s と s_c の比較）を、`transforms.json` の `fit_diagnostics` に必ず記録する。安定性基準は科学的効果を見ずに事前固定し（U4-O3）、基準を満たさない条件は確認的判定に使わず exploratory_only とする。次元削減後も、有効ランクと変換の識別可能性を検証する | `fit_diagnostics` の必須項目の検証、基準未達で exploratory_only のテスト |
| NFR2.42 | P と OP の差を中心化だけの因果効果と解釈せず、回転・スケールを含む変換全体の差として扱う（3.1 の承認条件）。結果の解釈上の制約に必ず記録する | 制約の項目が欠ければ検証エラー |
| NFR2.43 | **確認的判定は行わない**（U0 の NFR2.3、NFR2.7。NFR-O1a 決定済み、将来の検討は NFR-O1b）。8 比較（R、O、P、OP × V、A）は結果整理用で件数を固定する。Holm は表示用、p 値は探索的（`p_type: exploratory`。U0 の NFR2.8 の注記）で、並べ替えの設計が未決 U4-O2 の間は計算法を確定済みとして扱わず、p 値を出力しない。θ は撤廃（U4-O1 解決済み）。陽性対照の状態は記述的な感度診断で、符号規約（n_i 自身の符号が主、期待方向は副次）を結果を見る前に固定し、逆方向の観測（`reverse_direction_observed`）を `not_detected` に埋もれさせない | 比較件数が 8 で固定されているテスト、確認的な値が出力されないテスト、陽性対照の状態と逆方向の記録のテスト |
| NFR2.44 | **出力契約の整合**: C9・C6 の既存の項目を削除・改名せず、`scientific_verdict` を `inconclusive` または `not_applicable`、`criterion_pass` を `null` に限る。追加の項目（`verdict_reasons`、`gates`、`p_exploratory`、`positive_control_status`）は契約変更の承認（2026-11-14）に従う。`positive_control_status` は記述的で、成功基準・確認的な効果判定ではない。L1 の不合格を効果不存在と解釈しない | 出力の項目の検証テスト（既存の項目の欠落なし、確認的な値なし、`criterion_pass: null`） |
| NFR3.42 | **互換性**: 新しい run の出力にのみ適用する。既存 E4、R4、R5 の保存結果、V1 のキャッシュ、旧 manifest の意味は変更しない。G5 の run はまだ存在しない | 既存の結果・manifest のダイジェストの不変（NFR3.1） |
| NFR4.41 | 仕様段階の受け入れ条件は、(1) 仕様書の規則（BR）と要件（FR4.1〜FR4.3、FR5.6、FR5.8）の対応（traceability の通過）、(2) 未決事項（U4-O2〜O5、O7。O1 は解決済み）の管理表、(3) C9 と仕様書の整合の確認の記録、(4) 実装の承認後の CPU テスト（3.1 の §9 の 13 群と、学習の安定性検証の 1 群。新規コードの行カバレッジ 80% 以上）の計画。U4-O2〜O5、O7 の解決は、後続の実装・GPU 実行の承認の前提として維持する | traceability の通過、管理表、C9 との整合の記録 |
| NFR5.41 | 置換の評価（729 候補の尤度計算）の時間と資源は、3.5 の計画で、条件・陽性対照・sham・random donor の本数（U4-O5）を含めて総計算回数を再算出してから提示する（現時点で暫定の数値を置かない）。`srun --time` は見積りの 2 倍を初期提案とし、本人が個別に承認する | 承認の提示に、再算出した計算回数と上限が含まれる |

## 未決事項（継続管理）

U4-O2〜O5、O7（3.1。O1 は撤廃、O6 は解決済み）、NFR-O1b、NFR-O2〜O6（U0）。NFR-O1a は決定済み。

## Assumptions & Open Questions

- V1 キャッシュが層 1・`prompt_end`・必要な課題の隠れ状態を含むかは U4-O7（3.5 で確認）。
