# Intent Capture 質問票

## Sources

- [desc] Initial description: "ICLR 2027 Rebuttal再解析: R2・R3の保存結果とmanifestの確認、G1準備ファイルの有無の確認、完了・未完了・次の作業の報告（確認のみ。コード変更・GPU・サブエージェント禁止）"
- [scope] Workflow-selected scope: `poc`.

## Q1. [研究担当] 今回の確認で「完了」と判断する基準

R2・R3 の保存結果と manifest を見て、どこまで揃っていれば「完了」と報告するかを決めます。報告の判定基準になります。

- A. 保存結果ファイルが存在し、manifest の記録（model / config hash など）と整合している
- B. A に加えて、`docs/decision_log.md` や `docs/rebuttal_iclr2027/` の記録とも突き合わせる
- C. ファイルの有無だけを確認する（中身の整合は見ない）
- D. Not yet defined（確認しながら決める）
- X. Other (please specify)

[Answer]:B

## Q2. [研究担当] G1 準備ファイルの確認範囲

G1 について「準備ファイルの有無」を確認するとき、どこまで見るかを決めます。

- A. `configs/rebuttal_g1_*` と `scripts/rebuttal/` と `results/rebuttal/g1_scoring/` の存在のみ
- B. A に加えて、各ファイルの内容が実行可能な状態か（読むだけ）も見る
- C. None（G1 は今回は確認しない）
- D. Not yet defined
- X. Other (please specify)

[Answer]:B

## Q3. [研究担当] 報告に含める「次の作業」と、今回やらないこと

報告の最後に出す「次の作業」の粒度と、今回の版で扱わないことを決めます。

- A. 次の作業は候補を列挙するだけにとどめ、GPU 実行はコマンド提示も行わない
- B. 次の作業として、承認用に GPU 実行コマンドの案まで提示する（実行はしない）
- C. Not yet defined
- X. Other (please specify)

[Answer]:B

## Consolidated Summary Confirmation

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct

