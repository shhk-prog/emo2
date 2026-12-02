# 査読回答ファイルの追加訂正の適用記録（2026-11-15、Intent 261114-jp-paper-revision）

Written for: 査読回答ファイルを管理する著者と、変更の根拠を確認する第三者。

承認（人の指示 d0be13dc）に基づき、`docs/rebuttal_iclr2027/rebuttal_draft.md` の **99・324・791 行の 3 行だけ**を訂正した。925 行は変更していない。`review.md`・英語版・他 Intent は変更していない。

## 1. 適用直前の確認

| 項目 | 結果 |
|---|---|
| G2 側の最新状況 | G2 担当セッション（emo2-21）が cross-session で回答: 前回回答後も 2 ファイルを編集しておらず、数分以内の予定もなく、今は触れていない。99・324・791 行の修正は問題なし。GPU ジョブも実行しておらず、今日の予定もない |
| SHA-256 | 適用直前の `rebuttal_draft.md` は `f272d302…`（前回の適用後の値と一致）。`review.md` は `4723dcf3…`（前回の適用後の値と一致、今回は変更しない） |
| 修正前後の文脈 | 各行の前後 1 行を確認（下の §3）。行番号の位置は、前回の適用で動いていない（置換は 1 行内） |

## 2. 保存物（`rebuttal_patches/applied_20261115_b/`）

- `rebuttal_draft.md.before_b`: 適用前の原本（`cp -p`）
- `rebuttal_draft.md.diff_b`: 適用後の `diff -u`（3 行が置換。`git diff --no-index --stat` で 3 insertions・3 deletions）
- `sha256_after_b.txt`: 適用後の SHA-256 `51f11908…`
- 行数は 1421 行のままで、改行・他の行は不変。適用後、`rebuttal_draft.md` に `0.329` は 0 件。

## 3. 適用した 3 行

### 99 行（V1 の相対値、根拠メモ）
- 修正前: 『…ペアごとの比の中央値）÷ 自然 |C−N| は 0.039–0.329 だった（平均の大きさの比は 0.042–0.333）。…』
- 修正後: 『… 0.039–**0.328** だった（平均の大きさの比は 0.042–0.333）。…』
- **同一指標の確認（0.329→0.328 は同一指標の場合のみ、の条件）**: この文の指標は『ペアごとの比の中央値』で、出典は R4 の `e3_relative_to_natural.csv`（`split=all`、16 行）の `median_pairwise_ratio`。今回、CSV を直接読んで確認した: 最小 0.039483、最大 **0.328216**（→ 0.328）。括弧内の『平均の大きさの比』は別の指標（`ratio_of_mean_magnitudes`: 0.042202〜0.333053）で、**変更していない**（0.333 のまま）。CSV の SHA-256 は `039c28c3…`（読み取りのみ）。

### 791 行（§6.2 の主張と保存結果の対応表）
- 修正前: 『V1 の介入の大きさ ÷ 自然変化量（0.039–0.329）、Table 21 の再現』
- 修正後: 『…（0.039–**0.328**）…』
- 同一指標の確認: この行の根拠欄は 99 行と同じ `e3_relative_to_natural.csv`。範囲の表記（0.039–…）も同じで、同じ `median_pairwise_ratio` の範囲。

### 324 行（Gate の部位・方向推定の節）
- 修正前: 『- RQ3 Discovery 半分（独立 96 ペア）で、decoding 方向を prompt_end の全層に注入した効果も最大 0.0055 にとどまる。他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度。』
- 修正後: 『- RQ3 の Discovery 半分（**Confirmation と分離した 96 ペア**）で decoding 方向（Ridge、α=10）を**推定**し、**同じ Discovery から層化抽出した 16 件の刺激**に prompt_end の全層で注入した効果は最大 0.0055 にとどまる（Qwen2.5-1.5B-Instruct、Self タスク、α=1.0）。**16 件は方向推定に使った 96 ペアの内側にあるため、方向推定と評価は独立ではない（in-sample）。**他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度。』
- **方向推定と介入評価の区別**: 方向推定は Discovery の全 96 ペア（`run_rq3_path_mediation.py` L385・L390 の `Ridge(alpha=10.0)`、ラベルは Reader の予測）、介入評価は `stratified_causal_subset(n_samples=16, seed, stratify_col="target_emotion")` で選んだ 16 件（L382。同じ `disc_df` の内側）。Discovery と Confirmation の分離は、ペア単位で厳密（L274–284 の `assert disc_pairs.isdisjoint(conf_pairs)`、ログ『96 pairs Discovery、96 pairs Confirmation』）。『独立』は、**Confirmation との分離の意味に限る**ので、元の『独立 96 ペア』を削り、in-sample であることを明記した。
- **パッチ案からの変更（2 点）**: ①パッチ案（`rebuttal_draft.md.patch`）にはなかった『in-sample』の明記を追加した（独立な評価データと誤解されないため）。②パッチ案が書き換えていた後半の『他の 3 family の H2 … も 1e-3 程度』→『10⁻³ 以下（4.3×10⁻⁵〜3.2×10⁻³）』は**適用せず、元のまま**にした。理由: 『10⁻³ 以下』は、同じ括弧の上限 3.2×10⁻³ と矛盾する。また、この範囲（`numeric_verification_table.md` の表 37、25 件）が『他の 3 family』だけの範囲かを確認していない。この後半は、今回の承認範囲（0.329→0.328、96 ペアと 16 件）の外であり、別途、確認してから扱う。

## 4. 925 行（General Response GR-2 の英文）: **変更していない**（報告のみ）

- **現行文**（925 行）: 『Planned revisions: … (iii) weaken the interpretation of the behavioral coupling, which contains a large task-non-specific component (56jh-W3), and of the E4 null, which is indeterminate because its own within-task positive control is only **about 1e-3**; …』
- **訂正案**（`rebuttal_draft.md.patch` の 922 行のハンク）: 『… only **a small effect (median absolute value 5.4e-4; range 6e-5 to 2.7e-3 across the 16 model-by-axis conditions; below 1e-4 for Qwen Base)**; …』
- **根拠**: `results/rebuttal/r6_corrections/table22_e4_primary.csv` の self_to_self（16 条件、|効果| 6e-5〜2.7e-3、中央値 5.37e-4、Qwen Base は 1e-4 以下）。保存配列から独立に再計算（水準 B、`numeric_verification/verify_self_self_effect.py`）。『about 1e-3』は、中央値（5.4×10⁻⁴）の約 2 倍で、最大値（2.7×10⁻³）の約 1/3 であり、どちらとも合わない。
- **対応する Reviewer**: GR-2 は General Response（全体への回答）で、特定の査読者への回答ではない。内容は、56jh（W3 の行動結合、W4 の E4 の陰性結果）と Vt8r（W2 の E4 の陰性結果の代替説明）に対応する。同じ誤り（Self→Self『10⁻³ 程度』）は、56jh W4・Vt8r W2 の本文で訂正済み（前回の適用）。
- **未適用の理由**: GR-2 は、56jh・Vt8r 個別の回答ではなく、投稿先と可視範囲が未確認（`rebuttal_draft.md` 844 行）。訂正案は文字数を約 170 字増やす（GR-2 は現在 1,601 字）。**文字数の上限は確認していない**。適用するには、上限の確認と著者の承認が要る。
- この 925 行の訂正が未適用のため、`rebuttal_draft.md` の中に、本文の『5.4×10⁻⁴』と GR-2 の『about 1e-3』が併存している（GR-2 は未投稿の草案）。

## 5. 残っている不整合（今回の範囲外）

- `rebuttal_draft.md` の 40・234・391 行（根拠メモ・表の見出しの『10⁻³』『±2.7×10⁻³ 程度』）は、もともとパッチに含めていない。
- 324 行の後半『1e-3 程度』（他の 3 family の H2）は、上の §3 のとおり未確認。
- 検証の水準は変わらない。**論文の状態は『暫定改訂版完成・最終検証未了』のまま**。
