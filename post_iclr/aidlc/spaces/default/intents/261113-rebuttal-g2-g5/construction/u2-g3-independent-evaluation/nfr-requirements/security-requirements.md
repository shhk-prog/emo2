# NFR Requirements: U2 G3 独立評価（u2-g3-independent-evaluation）

U0 の NFR（`../../u0-common-foundation/nfr-requirements/security-requirements.md`）を**継承**し、U2 固有の追加だけを定義します（コードは含みません）。3.2 は NFR 文書の作成のみで、実装、GPU 実行、Git コミット、サブエージェントは承認されていません。U2 の O1〜O3、U2-O4 と C2 の維持する条件は、解決するまで実装・GPU 実行の承認の対象外です。

**2026-11-14 の第 3 段階の再承認で更新**: NFR2.23、NFR4.21、NFR4.22 を書き換え、NFR2.24、NFR3.21 を追加した。確認的判定は採用しない（U0 の NFR2.3、NFR2.7。NFR-O1a 決定済み、NFR-O1b 未解決）。

## Sources

- `requirements`（NFR1〜NFR6）、U2 の 3.1（`functional-spec.md`、`rules.md`、`holds-and-checks.md`）、U0 の NFR 文書、`nfr-requirements-questions.md`（Q1〜Q3、要約確認済み）。

## U0 から継承する要件

NFR1.1〜NFR1.6、NFR2.1〜NFR2.9、NFR3.1〜NFR3.5、NFR4.1〜NFR4.6、NFR5.1〜NFR5.5、NFR6.1〜NFR6.2。

## U2 固有の要件

| ID | 要件 | 検証の方法 |
|---|---|---|
| NFR1.21 | 選択済み設定（部位、方向、対照、前処理）のハッシュを、Discovery 処理の出力として記録し、Confirmation の評価の前に検証する。評価中に設定が変更されないことを検証する。分割の seed（O1）、対照方向の seed と選択手続き（O3）は、Discovery の結果を見る前に固定する | ハッシュ不一致で評価を拒否するテスト |
| NFR2.21 | Discovery と Confirmation の `pair_id` が重複しないこと、Discovery 処理の入力に Confirmation の `pair_id` が含まれないこと、Confirmation の評価が選択済み設定のハッシュの検証の後であることを、**CPU のテストと実行時の検証の両方**で確認する。不一致は failed とし、結果として使わない | テストと実行時の検証。failed の記録 |
| NFR2.22 | **過去の 192 ペアの使用履歴による独立性の制約は、この検証だけでは解消されない。** 結果の解釈上の制約に、(i) 過去の分割との重なりの件数、(ii) RQ2 が全 192 ペアで選択した位置（`pre_V`、`pre_A`、相対深度 0.65）、(iii) 独立性は「新しい部位選択の手続き」に限ること を記録する | 制約の項目が欠ければ検証エラー |
| NFR2.23 | **確認的判定は行わない**（U0 の NFR2.3、NFR2.7。NFR-O1a 決定済み、将来の検討は NFR-O1b）。Holm は表示用、探索的な並べ替え p 値は `p_type: exploratory`（U0 の NFR2.8 の注記）で、**設計が未決 U2-O4 の間は計算法を確定済みとして扱わず、p 値を結果として出力しない**。旧 Gate は補正なしの記述的結果として維持し、科学的判定と分けて記録する | 確認的な値が出力されないテスト。U2-O4 の確定前に p 値が出力されないテスト |
| NFR2.24 | **出力契約の整合と旧 Gate の区別**: C6・C7 の既存の項目を削除・改名せず、`scientific_verdict` を `inconclusive` または `not_applicable`、`criterion_pass` を `null` に限る。旧 Gate は `legacy_gate`（種別 `descriptive_legacy`）に記録し、`scientific_verdict` の値として使わない。人が読む表では「記述的な旧 Gate 判定」と表示し、G3 の科学的結論にも実行許可にも使わない（BR6.6）。追加の項目は契約変更の承認（2026-11-14）に従う。L1 の不合格を効果不存在と解釈しない | 出力の項目の検証テスト（既存の項目の欠落なし、確認的な値なし、旧 Gate の種別とラベル、`criterion_pass: null`） |
| NFR3.21 | **互換性**: 新しい run の出力にのみ適用する。既存の V3 Gate の出力（`v3_gate_decision.json`）、G1・G1-b・RQ1・RQ2・RQ3 の保存結果、旧 manifest の意味は変更しない。G3 の run はまだ存在しない | 既存の結果・manifest のダイジェストの不変（NFR3.1） |
| NFR4.21 | CPU テストは 3.1 の §8 の 14 群（(12) 旧 Gate と既存 `evaluate_go_no_go_gate` の一致（既存関数は変更せず、同じ入力での結果の一致だけを検証）、(13) 特異性の対比と探索的 p 値の注記、(14) 旧 Gate の表示ラベルと `criterion_pass: null` を含む）。新規コードの行カバレッジ 80% 以上。測定できない状態は合格としない | テストの一覧、カバレッジのレポート |
| NFR4.22 | O1（分割 seed）、O2（RQ2 の 15 ペアの特定可否）、O3（選択手続き、対照 seed）、**U2-O4（探索的 p 値の設計）**、C2 の維持する条件（旧 Gate の保存）が解決するまで、実装と GPU 実行を承認しない。仕様の実質的な変更が必要になれば、変更箇所と影響を提示して再承認を求める | 保留事項の管理表の状態 |
| NFR5.21 | GPU の処理は、Discovery の隠れ状態の取得と、Confirmation の Gate の評価を、別の `run_id` とする。G3 の production では、契約 C2 の `g2_additional_approval` を G3 の `run_id`、参照元 G2 の run、`g2_verdict_sha256` と照合し、照合できない、または個別承認の有効性を検証できない場合は GPU 実行を拒否する。時間と資源は、3.5 の計画で総計算回数（3 位置、K = 5 の対照を含む）を再算出してから提示する（現時点で暫定の数値を置かない）。`srun --time` は見積りの 2 倍を初期提案とし、本人が個別に承認する | 承認の提示に、再算出した計算回数と上限が含まれる。照合失敗で拒否するテスト |

## 未決事項（継続管理）

O1〜O3、U2-O4（3.1）、C2 の維持する条件、NFR-O1b、NFR-O2〜O6（U0）。NFR-O1a は決定済み。

## Assumptions & Open Questions

- 時間の見積りは 3.1 の暫定値（1 つの部位 × 軸あたり約 15〜16 分）のみ。確定値ではない。
