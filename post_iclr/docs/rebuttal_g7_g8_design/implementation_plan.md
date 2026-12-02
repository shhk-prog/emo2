# G7・G8 実装計画(案。未承認)

作成: 2026-11-18。指示: メッセージ d65f7eee。GPU の確保と実行は著者本人が行い、AI はコマンドの提示にとどめる。

## 0. 前提と位置づけ
- G6 は `inconclusive` / `sensitivity_not_established` でクローズ済み。事前登録 P-5 は「G7・G8 へは進まない」だった。著者の指示でこれを逸脱する。**G7・G8 は G6 の判定を置き換えない別実験**(別 run_id、別の出力先、`replaces_primary_analysis: false`)。
- G6 から引き継ぐ知見: (i) V 軸は pre_V の 4 構成と pre_A の層窓 2 構成で探索的に検出できた。(ii) A 軸は P-0a(自然な差の向き)が期待と逆で評価不能。(iii) row-wise 置換で pre_A の全候補恒等性は成立する。
- 既存データ内の分割(192 ペア)は独立ではない。独立な確認は G8 に委ねる(G6 計画 §6)。

## 1. G7: 必要性推定の再設計(`docs/rebuttal_g3_discovery/open_methodological_issues.md` の案 A)
- 内容: 部分空間の除去を、固定の活性の置換ではなく、各行(候補)の自分の活性に対する射影 `h' = h − ((h − μ_neu) Q) Qᵀ`(各行の `prep.pos`)で行う。ゼロ除去は全候補で厳密な恒等になる。
- 注意: pre_A の必要性の estimand が変わる。新旧の値は直接プールしない。prompt_end・pre_V は全行が同じ活性なので従来と数学的に同じ。
- 実装範囲(承認後): `scripts/rebuttal/u0_model.py` に行ごとの射影フック、`configs/rebuttal_g7.yaml`、`scripts/rebuttal/g7_necessity.py`、`tests/test_g7_necessity.py`。既存関数(G6 の row-wise 置換、`u0_*`)を再利用する。
- CPU 検証: (a) 全 81 候補でゼロ除去が恒等(差 0.0)、(b) prompt_end・pre_V で従来と等価、(c) 合成エンジンでの単体テスト、(d) spec ハッシュの固定。
- dry-run(GPU): G6 の dry-run 002 と同じ形式(4 ペア、12 構成相当または必要な構成のみ)。コマンドは CPU 検証の後に提示。
- G6 の P-5 との関係: G7 の結果は「必要性の再推定」であり、G6 の感度が確立したことを前提に解釈しない。必要性の主張は、独立な確認(G8)まで未検証として扱う。

## 2. G8: 独立データ・別モデルへの拡張
- 目的: 既存 192 ペアの外での再現(新規プロンプト、別モデル)。
- 現時点で未確定: データの出所(新規プロンプトの作成方法、件数)、対象モデル(`configs/models.yaml` の別 family、3B/7B など)、判定基準(G6 の V 軸基準を転用するか)。**仕様が決まるまで、実装も GPU コマンドも出さない。**
- 規模: Rebuttal 草稿では「大(Behavioral だけでも数倍)」。GPU 時間の見積りは、仕様の確定後に提示する。

## 3. 確認事項(著者の判断が必要)
- Q1〜Q5: メッセージ 0c7af2c6 で決定済み(`g7_spec.md`・`g8_spec.md` を参照)。

## 4. 運用規則
- GPU 実行は著者が手動で行う。AI は `srun` を投入しない。1 つの run_id ごとに、承認範囲(run_id、spec ハッシュ、時間上限、回数)を明記する。
- 実験仕様の変更は `docs/decision_log.md` に記録する。`results/` は追記専用で、再実行は別 run_id。
- Git コミットは未承認。
