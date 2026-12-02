# 保護対象の一覧と SHA-256（作業の開始前）

記録日時: 2026-11-17 03:26 JST（作業ディレクトリ `/mnt/nas/home/hiromi/src/emo2`）
目的: NFR2 の追記専用の保全。作業の前後で、この一覧と `protection_manifest_after.md` を比べ、差が 0 件であることを確かめる。

## 記録の方法

- 木（ディレクトリ）は、配下の通常ファイルを `LC_ALL=C` でパス順に並べ、各ファイルの `sha256sum` の出力を連結して、その全体の `sha256sum` を取った値（集計ハッシュ）で記録する。macOS の `._*` 付属ファイルは対象外とする。
- 個別のファイルは、そのファイルの SHA-256 を記録する。
- 集計ハッシュの再計算コマンド（作業ディレクトリで実行）:
  - `find results -type f -not -name '._*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum`
  - `find results/rebuttal -type f -not -name '._*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum`
  - `find aidlc/spaces/default/intents/261116-jp-paper-review/inception/reverse-engineering/backups -type f -not -name '._*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum`
  - 個別: `sha256sum <パス>`
- 木の件数の確認: `find <木> -type f -not -name '._*' | wc -l`

## 保護対象（木）

| 対象 | 種類 | ファイル数 | SHA-256 | 備考 |
|---|---|---|---|---|
| results/ | 木（集計） | 576 | 9dfbfe350d84105ddde3cf658eb2a204a229dca261cc50f0c645cff74e0de076 | `results/rebuttal/` を含む |
| results/rebuttal/ | 木（集計） | 397 | 928b44dd7b4b2efdadaefc08e74681d01919fec99777f543fe1282905735228e | `results/` の部分木。内訳の確認用 |
| aidlc/spaces/default/intents/261116-jp-paper-review/inception/reverse-engineering/backups/ | 木（集計） | 23 | 9ec228455520f4b38a0f8848e87c983d464daab4c5150dd9ad9e717ecf815f07 | バックアップ |
| data/raw/ | 木 | 0 | （存在しない） | `data/` ディレクトリ自体が無い。確認コマンド: `ls -d data/raw` は「No such file or directory」 |

## 保護対象（個別ファイル）

| 対象 | 種類 | SHA-256 | 備考 |
|---|---|---|---|
| iclr2027/ICLR_2027/iclr2027_conference_JP.tex | 凍結版 | 1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42 | 2026-11-16 凍結。`docs/jp_paper_revision/final_submission/04_pre_submission_checks_and_freeze.md` の記録と一致 |
| iclr2027/ICLR_2027/iclr2027_conference_JP_moto.tex | 凍結版（_moto） | 6985c4663bdfbcb00eda7a15e4955f1caeffe3e05769c6bce9fb59e7ec78ccc6 | 赤字 0 件（`component-inventory.md` の記述と一致） |
| docs/rebuttal_iclr2027/rebuttal_draft.md | 投稿済みの査読回答 | 3e93af7173b65b3e3ba90a42a27c1b9929fd9c4f8e6b0c4840ac4227a37decc0 | |
| iclr2027/ICLR_2027/review.md | 査読コメント（原文） | 00ab320da735c0b391127307bc94693d171805baaf6c6bfdea752f6ccde4701b | |
| iclr2027/ICLR_2027/review2.md | 査読回答（原文） | 6b2355c106bfb836cc769787852e3202c40d14755efa276cb22b307b80bc417e | |

## 参考（保護対象ではないが、この作業で比較に使う）

| 対象 | SHA-256 | 備考 |
|---|---|---|
| iclr2027/ICLR_2027/iclr2027_conference_JP copy.tex | 1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42 | 既存の作業用の複製（凍結版と同一）。編集しない |
| iclr2027/ICLR_2027/iclr2027_conference.tex（英語版） | ff3d6f331a324ff4632d016c771c53bd15a2560d6157357ff91d0e486dca1e66 | 英語版。この作業では変更しない |
| iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex（作業の複製） | 1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42 | Step 1 で `cp -p` により作成。作業開始時点では凍結版と同一。Step 13 で変わる |

## 確認

- 凍結版と `_moto.tex` は、この時点で requirements.md の値と一致した（`sha256sum` の結果）。
- 複製の作成: `cp -p iclr2027/ICLR_2027/iclr2027_conference_JP.tex iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex` の後、両方とも `1664d882139f8c46512cbce66741f58a3b90178ce3659b2f647a5a36f7bc1b42`。
- 凍結版と保護対象の変更: Step 1 から Step 8 の間では、保護対象は読み取りだけである（`cp` の元は読み取り、先は新規の複製）。

## 注記（作業中に検出した、この作業の外の変化）

- 2026-11-17 03:47 JST に、`results/` の集計ハッシュを再計算したところ、この一覧の値（`9dfbfe35…`、576 件）と一致しなかった（`0672c28c…`、583 件）。
- 増えた側の内容: `results/rebuttal/g2_positive_control/g2_qwen_prod_001/`（作成 2026-11-17 02:42〜03:20 JST のファイル群。`manifest.json` に GPU の実行記録）。この作業の操作（読み取り、`cp -p` による `iclr2027/` 内の複製、`scratch/` での測定）は、`results/` に書き込んでいない。
- 増分の正確な内訳（どの 7 件が増えたか）は、Step 1 の時点の個別の一覧を保存していないため特定できない。
- この変化は作業の外のもの。ファイルの削除・変更は行っていない。この一覧（before）の値は、Step 1 の時点の記録のまま変えない。Step 13 の `protection_manifest_after.md` は、この差を理由と共に記録する（著者の確認が必要）。
- 著者に確認が必要な事項: `g2_qwen_prod_001` の実行者と経緯（GPU 実行は、この作業の範囲外）。
