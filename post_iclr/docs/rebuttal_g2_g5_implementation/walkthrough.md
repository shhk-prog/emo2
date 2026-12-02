# Walkthrough: G2〜G5 の一括実装(2026-11-16)

## 何をしたか

1. **承認の原資料の確認**: 監査ログに本文のない 2026-11-14 の承認(stage1〜3、V1〜V9、`pytest-cov`、developer の限定 dispatch)を、当時の会話記録で確認した(`approval_evidence.md`)。「未承認」という調査結果は、記録の欠落による誤りだった。
2. **一括実装計画と正式承認**(`implementation_plan.md`): 計画、NFR4.12 の改訂(H2、H3、U1-O1 を config の pending で管理し、dry-run と本番の起動を拒否する)、契約 C6 への `sensitivity_limited` の追加、サブエージェントの範囲(実装担当とレビュー担当)、現在の U0 計画の版、の 4 点を承認いただいた。
3. **実装**: U0 の共通基盤、G2、G3、G4、G5 の各スクリプトと config、テスト。GPU は使っていない。
4. **独立の確認**: 実装担当のサブエージェント(aidlc-developer-agent)に、計画 14 ステップの確認を依頼した。結果は下記。

## 独立の確認で見つかった欠陥と修正

| 項目 | 内容 | 対応 |
|---|---|---|
| D1(高) | `finish()` の `extra` で、保護違反の run の `status` と `protection` を上書きして成功に見せかけられた | `extra` で上書きできる項目を拒否した。回帰テストを追加 |
| D2(中) | 保護の検査なしでも成功を記録できた | 成功の記録には `protection_check` を必須にした(失敗は不要)。回帰テストを追加 |
| D3(低〜中) | `execute()` を直接呼ぶと、SLURM の検査が抜けたまま出力先が作られた | 4 実験の `execute()` の先頭で `check_gpu_preconditions` を呼ぶ(承認参照と srun がなければ、出力先を作る前に拒否)。テストを更新 |
| D4(低) | `os.link` が使えない環境(NAS)では、存在確認の後に置換する | 未対応。承認済みの設計(原子的な確保は出力先の `os.mkdir` で担保)の範囲で、ファイル単位の上書き拒否は、確認と置換の間の競合を排除しきれない。run の出力先は 1 プロセスが所有する前提 |
| 制限 | 内容ハッシュは小ファイルと宣言した入力だけ。他は、サイズと mtime_ns | 計画どおり(NFR3.2、NFR3.3)。manifest に省略を記録する |
| 計画との差 | `u0_config.py`、`u0_model.py`(モデルを読む)、`u0_synthetic.py` と `tests/conftest.py` が、計画 §1 にない | 統合計画(承認済み)に記載。U0 の `code-summary.md` に記録 |

## 検証の結果

- 新規テスト 284 件が合格(U0 共通 142、G2 19、G3 39、G4 41、G5 43)。全体は 625 passed、3 deselected。
- 新規 27 ファイルは `ruff check`、`ruff format --check` に合格。新規コードの行カバレッジは、修正前の測定で 93%(各モジュール 82% 以上)。修正後は再測定していない。
- G2、G3、G4、G5 の cpu_test が CLI で最後まで通り、manifest が検証に通り、保護の前後比較は変化なし。
- 実機のモデルは未実行。

## AI-DLC の記録の状態(未完了)

- U0: `code-summary.md`、`source-manifest.json`、`traceability.json`(検査に合格)、計画のチェックボックス(14/14)、実装担当による確認を済ませた。**それでも `aidlc engine orchestrate next` は、同じ U0 のビルドの手順を返し続け、先に進まない。** この stage は、レビューの回数が 0(レビューなし)で、`report` は Unit 単独では拒否される。エンジンが何を完了の条件としているかは、私には特定できなかった。
- U1〜U4 の記録(各 Unit のコード計画、テスト手順、サマリー、traceability)は未作成。実装は U0 の run に含めて行ったため、Unit ごとの記録は、エンジンが次の手順を返した時点で作る。
- この状態は、`/aidlc --doctor` か、エンジンの手順の確認が必要。実験のコードとテストには影響しない。

## 次にあなたがすること

`pending_and_approvals.md` の未確定値の決定、`gpu_run_commands.md` の最初のコマンド(G2 の dry-run)の承認と実行。
