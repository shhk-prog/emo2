# 査読回答パッチの適用記録（2026-11-15、Intent 261114-jp-paper-revision）

Written for: 査読回答ファイルを管理する著者と、変更の根拠を確認する第三者。

**適用したのは 56jh・Vt8r の確認済み訂正箇所だけ（23 行）。** 英語版、`review.md`・`rebuttal_draft.md` 以外の査読関係ファイル、他 Intent のファイルは変更していない。

## 1. 適用条件の確認結果

| 条件 | 結果 |
|---|---|
| G2 側が 2 ファイルを編集していない | 満たす。G2 担当セッション（emo2-21）が cross-session で「編集しておらず、数分以内にも予定なし、適用して構わない、この 2 ファイルには触れない」と回答（適用直前）。G2 の Intent の最終更新（2026-11-14 18:55）より後に、2 ファイルの更新もない（mtime: review.md 11/14 19:12、rebuttal_draft.md 11/14 02:07） |
| G2 側と同時に編集しない | 満たす。上の回答で合意。`fuser` で 2 ファイルを開いているプロセスなし |
| SHA-256 が基準値と一致 | 満たす（適用直前に再計算。review.md `73502e92…`、rebuttal_draft.md `43a2c849…`） |
| 査読者本人のコメントを変更しない | 満たす。2 ファイルは著者の回答文。変更行はすべて「最終回答」「§5 草案」「§7 英文コメント」の著者の記述で、査読者の指摘本文（Weaknesses・Questions の引用）の行は含まない |
| 変更箇所が 56jh・Vt8r の確認済み訂正箇所だけ | **一部だけ適用**。元のパッチ 21 ハンクのうち、査読者に直接紐づかない 4 ハンク（`rebuttal_draft.md` 99・324・791・925 行。根拠メモ・G1 の節・General Response）は、条件に合わないため**除外**した。適用は review.md 2 ハンク（6 行）＋ rebuttal_draft.md 17 ハンク（17 行） |

## 2. 保存物（`rebuttal_patches/applied_20261115/`）

- `backup/review.md.orig`、`backup/rebuttal_draft.md.orig`: 適用前の原本（`cp -p`）
- `review.md.patch`（元のまま）、`rebuttal_draft.md.patch`（4 ハンクを除いた版）: 適用に使った差分
- `review.md.diff`、`rebuttal_draft.md.diff`: 適用後の `diff -u`
- `sha256_after.txt`: 適用後の SHA-256（review.md `4723dcf3…`、rebuttal_draft.md `f272d302…`）
- 適用は `patch -p1`（`--dry-run` 成功後）。`.orig`・`.rej` の残骸なし。

## 3. 適用しなかった箇所（査読者に直接紐づかない記述）

- `rebuttal_draft.md` 99 行（根拠メモの V1 相対値 0.329）、791 行（§6.2 対応表の 0.039–0.329）: 0.329 が**残っている**。
- 324 行（§2 の根拠メモ）、925 行（General Response の英文 GR-2）。
- 40・234・391 行（もともとパッチに含めていない根拠メモ・表の見出し）。
- これらは、56jh・Vt8r の回答本文ではないため、著者が個別に承認した後に別途適用する。内容は `rebuttal_correction_proposals.md`。**このため `rebuttal_draft.md` の中に、0.328（本文）と 0.329（根拠メモ）が併存している。**

## 4. Reviewer 別の修正前後・根拠・変更行


### Reviewer 56jh

| 指摘 | 誤りの種類 | ファイル:行（箇所） | 修正前（変更部分と前後 12 字） | 修正後 |
|---|---|---|---|---|
| 56jh W3 | 入れ替え対照 | review.md:141（最終回答） | …elfの評定は高く相関し、Clinical–Neutralの対応をランダムに入れ替えても相関はほとんど変化しませんでした。語数差を… | …elfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。語数差を… |
| 56jh W3 | 入れ替え対照 | rebuttal_draft.md:1166（最終回答） | …elfの評定は高く相関し、Clinical–Neutralの対応をランダムに入れ替えても相関はほとんど変化しませんでした。… | …elfの評定は高く相関しました。Clinical–Neutralの対応をランダムに入れ替えた後の相関は0.60–0.94で、対応ありの相関より低くなったのは16条件中4条件にとどまり、差（対応あり−入れ替え後の平均）は−0.17〜+0.03でした。入れ替えで相関が低下する条件はありましたが、一様には消失しませんでした。… |
| 56jh W4 | Self→Self | review.md:145（最終回答） | …→Self注入でも効果は (10^{-3}) 程度にとどまりました。したがって、現在の介入… | …→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。したがって、現在の介入… |
| 56jh W4 | Self→Self | rebuttal_draft.md:539（§5 草案） | …lf→Self）の効果も 10⁻³ 程度で、測定系にこの位置での介… | …lf→Self）の効果も小さく（絶対値の中央値 5.4×10⁻⁴、16 条件の範囲 6×10⁻⁵〜2.7×10⁻³、モデル間で異なる）、測定系にこの位置での介… |
| 56jh W4 | Self→Self | rebuttal_draft.md:1003（§7 英文コメント） | …ct of only about 1e-3, so the mea… | …ct of only a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so the mea… |
| 56jh W4 | Self→Self | rebuttal_draft.md:1182（最終回答） | …→Self注入でも効果は (10^{-3}) 程度にとどまりました。したがって、現在の介入… | …→Self注入でも効果は小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なりました（Qwen Baseでは10⁻⁴以下）。したがって、現在の介入… |
| 56jh W5 | 96 ペアと 16 件 | review.md:149（最終回答） | …一致は確認していません。独立したDiscoveryデータの一部を用いた全層への介入では、prompt_endで… | …一致は確認していません。Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endで… |
| 56jh W5 | 96 ペアと 16 件 | rebuttal_draft.md:551（§5 草案） | …効果は微小です。RQ3 Discovery の独立した半分で decoding 方向を全層に注入した場合も、最大 0… | …効果は微小です。RQ3 の Discovery 半分（Confirmation とは分離した 96 ペア）で decoding 方向を推定し、Discovery から層化抽出した 16 件に全層で注入した場合も、最大 0… |
| 56jh W5 | 96 ペアと 16 件 | rebuttal_draft.md:1014（§7 英文コメント） | … estimator (injecting the decoding direction at all layers, in an independent half of RQ3 Discovery, gave at mos… | … estimator (estimating the decoding direction on the 96 Discovery pairs, which are disjoint from the Confirmation half, and injecting it at all layers into a stratified subset of 16 Discovery stimuli gave at mos… |
| 56jh W5 | 96 ペアと 16 件 | rebuttal_draft.md:1194（最終回答） | …独立したDiscoveryデータの一部を用いた全層への介入では、prompt_endで… | …Confirmationとは分離したDiscoveryデータ（96ペア）でdecoding方向を推定し、その中から層化抽出した16件の刺激に全層で注入したところ、prompt_endで… |
| 56jh W2 | 0.329→0.328 | rebuttal_draft.md:495（§5 草案） | …: 0.039–0.329、R4。Gate の S… | …: 0.039–0.328、R4。Gate の S… |

根拠:
- **入れ替え対照**: `results/rebuttal/r2_behavioral_coupling/r2_long.csv`（shuffle_null_mean 0.598–0.942、対応あり−入れ替え後 −0.169〜+0.028、正は 16 条件中 4）。生出力 CSV から独立再計算（水準 A）
- **Self→Self**: `results/rebuttal/r6_corrections/table22_e4_primary.csv` の self_to_self（16 条件、|効果| 6e-5〜2.7e-3、中央値 5.37e-4。Qwen Base は 1e-4 以下）。保存配列から独立再計算（水準 B、`numeric_verification/verify_self_self_effect.py`）
- **96 ペアと 16 件**: `v3/primary/run_rq3_path_mediation.py`（L318–390）と実行ログ `results/logs/production_v3_20260921_124547.log`（Discovery 96／Confirmation 96 に分割）。16 件は層化抽出した介入刺激（コード上の固定値。刺激 ID はログに無い）
- **0.329→0.328**: `results/rebuttal/r4_v1_natural_shift/` の `e3_relative_to_natural.csv`（split=all、16 行）の median_pairwise_ratio 0.03948〜0.32822。四捨五入で 0.039–0.328（水準 B、`verify_relative_effect_range.py`）

### Reviewer Vt8r

| 指摘 | 誤りの種類 | ファイル:行（箇所） | 修正前（変更部分と前後 12 字） | 修正後 |
|---|---|---|---|---|
| Vt8r W1 | 0.329→0.328 | review.md:204（最終回答） | …値で0.039–0.329でした。一方、V3 Ga… | …値で0.039–0.328でした。一方、V3 Ga… |
| Vt8r W1 | 0.329→0.328 | rebuttal_draft.md:678（§5 草案） | …で 0.039–0.329（R4。Table 21… | …で 0.039–0.328（R4。Table 21… |
| Vt8r W1 | 0.329→0.328 | rebuttal_draft.md:1319（最終回答） | …値で0.039–0.329でした。一方、V3 Ga… | …値で0.039–0.328でした。一方、V3 Ga… |
| Vt8r Q1 | 0.329→0.328 | review.md:212（最終回答） | …1で0.039–0.329、V3 GateのSuf… | …1で0.039–0.328、V3 GateのSuf… |
| Vt8r Q1 | 0.329→0.328 | rebuttal_draft.md:712（§5 草案） | …で 0.039–0.329（Table 21 のピ… | …で 0.039–0.328（Table 21 のピ… |
| Vt8r Q1 | 0.329→0.328 | rebuttal_draft.md:1101（§7 英文コメント） | …s 0.039-0.329 across the … | …s 0.039-0.328 across the … |
| Vt8r Q1 | 0.329→0.328 | rebuttal_draft.md:1359（最終回答） | …1で0.039–0.329、V3 GateのSuf… | …1で0.039–0.328、V3 GateのSuf… |
| Vt8r W2 | Self→Self | review.md:208（最終回答） | …elf陽性対照でも効果が (10^{-3}) 程度にとどまった点です。この結果から、E… | …elf陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。この結果から、E… |
| Vt8r W2 | Self→Self | rebuttal_draft.md:696（§5 草案） | …同じタスク内の陽性対照も 10⁻³ 程度であり、この位置・この測定では… | …同じタスク内の陽性対照も小さく（絶対値の中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³）、この位置・この測定では… |
| Vt8r W2 | Self→Self | rebuttal_draft.md:1090（§7 英文コメント） | …E4 is also about 1e-3, so this po… | …E4 is also a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base), so this po… |
| Vt8r W2 | Self→Self | rebuttal_draft.md:1337（最終回答） | …elf陽性対照でも効果が (10^{-3}) 程度にとどまった点です。この結果から、E… | …elf陽性対照でも効果が小さく、絶対値の中央値は5.4×10⁻⁴、16条件（8モデル×Valence・Arousal）の範囲は6×10⁻⁵〜2.7×10⁻³で、モデル間で異なった（Qwen Baseでは10⁻⁴以下）点です。この結果から、E… |
| Vt8r Q3 | Self→Self | rebuttal_draft.md:1119（§7 英文コメント） | … is itself about 1e-3).… | … is itself a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base)).… |

根拠:
- **0.329→0.328**: `results/rebuttal/r4_v1_natural_shift/` の `e3_relative_to_natural.csv`（split=all、16 行）の median_pairwise_ratio 0.03948〜0.32822。四捨五入で 0.039–0.328（水準 B、`verify_relative_effect_range.py`）
- **Self→Self**: `results/rebuttal/r6_corrections/table22_e4_primary.csv` の self_to_self（16 条件、|効果| 6e-5〜2.7e-3、中央値 5.37e-4。Qwen Base は 1e-4 以下）。保存配列から独立再計算（水準 B、`numeric_verification/verify_self_self_effect.py`）

## 5. 日本語原稿の数値との整合の再検証

対象: `iclr2027/ICLR_2027/iclr2027_conference_JP.tex`（今回は変更していない）。

| 訂正した数値 | 回答（適用後） | 日本語原稿（表示される本文） | 判定 |
|---|---|---|---|
| 入れ替え後の相関・差・条件数 | 0.60–0.94、差 −0.17〜+0.03、16 条件中 4 | 3717 行: 0.60--0.94、16 条件中 4 条件、$-0.17$〜$+0.03$ | 一致 |
| Self→Self | 中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³、Qwen Base は 10⁻⁴ 以下 | 636・5309 行: 同じ値 | 一致 |
| V1 の相対効果 | 0.039–0.328 | 9988 行: 0.039--0.328（0.329 は「旧文」コメント 9985 行にのみ残る） | 一致 |
| 96 ペアと 16 件 | Discovery 96 ペアで方向推定、層化抽出 16 件に注入 | 9048 行: Discovery 96 pairs。735 行付近: Gate の位置と探索マップの区別 | 矛盾なし（原稿の記述は 16 件の選択方法まで書いていない。『要確認』の追加説明は著者判断） |

- 適用後の `review.md` に 0.329 は 0 件、`(10^{-3}) 程度` は 0 件。`rebuttal_draft.md` に 0.329 が 2 件（上の §3 の除外分）。
- 原稿の本文と回答の数値は、今回の 4 種の誤りについて矛盾していない。ncUV への回答は対象外（再確認済み）。
