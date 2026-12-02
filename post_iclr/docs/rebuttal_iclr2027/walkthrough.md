# walkthrough: Rebuttal 準備（2026-11-12）

## 実施内容
- `ICLR_2027.pdf` を `pdftotext -layout` でテキスト化した（プロジェクト外の一時領域）。
- 論点 A–E を分担して、読み取り専用で調査した。行ったのは、保存済みの CSV/JSON/npz の CPU 集計と、ローカル tokenizer による候補トークン長の確認だけ。GPU は使っていない。
- 次の点を独立に検算した。
  - V3 gate の CI 下限（`v3/results/derived/v3_gate_decision.json`）
  - 行動結合の再計算（r∆、ペア入替 null、Writer 相関、Neutral のみの相関。4 モデル）
  - Table 22 の行選択（`v1/scripts/build_paper_summary.py` L681 と Qwen Base の CSV）
  - H1 方向基準の時系列（commit cfc091a、frozen ファイルの mtime、replication raw の `completed_at`）

## 主な発見
- スコアリング: 全候補が同じ長さなので、mean→softmax は summed に温度 m の softmax と厳密に等価。m は family で異なる。C.8.1 の根拠説明は誤り。
- 行動結合: カテゴリーを統制しても残るが、Writer・Neutral のみ・ペア入替 null でも同程度に出る。課題非特異的な共通変動が有力な説明。
- E4: 同タスクの陽性対照も 10⁻³ で感度がない。Table 22 は Primary 層の行ではない。
- V3 Gate: 全数値は保存済みで、Appendix Q から欠落していただけ。閾値 0 でも NO_GO。ただし閾値 0.1 は自然変化量より大きい。
- H1: P.49 の式と実装が不一致。方向基準は replication の後に導入されており、decision_log に記録がない。
- スケール検証は dry-run のみ。

## 変更したファイル
- 本ディレクトリの 4 ファイルのみ。コード・論文・results は変更していない。

## 未確認・注意
- 再計算値はすべて暫定で、スクリプトは保存していない。
- NFS サーバの時刻がホストより約 18 分遅れている（別途対応事項）。ファイルの mtime を使った時系列判断では、この誤差を考慮すること（H1 の時系列は日単位の差なので影響しない）。
- `v3/results/raw/v3_confirmatory_*.json` が 09-25 の再集計で上書きされた可能性がある（append-only 規約との関係は未確認）。
