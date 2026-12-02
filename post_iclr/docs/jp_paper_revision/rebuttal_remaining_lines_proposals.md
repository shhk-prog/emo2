# `rebuttal_draft.md` の未対応箇所の確認と修正案（**未適用**、2026-11-16、Intent 261114-jp-paper-revision）

Written for: 査読回答ファイルを管理する著者。人の指示 34161e80 による。**925 行は保留を維持し、著者承認前に変更しない。** 本書の案は、すべて未適用。G2 側の未確定の数値（dry-run の τ、GPU 種類による値のずれ）は、どこにも引用していない（G2 担当 emo2-54 の依頼。確定後に別途検討）。

## 0. 確認の結果（A・B・C の説明との整合）

| 行 | 内容 | A・B・C との矛盾 | 扱い |
|---|---|---|---|
| 925 | GR-2 英文の『only about 1e-3』（E4 の陽性対照） | V3 RQ3 の記述ではなく、A・B・C とは**矛盾しない**。ただし、Self→Self の数値が訂正値（中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³）と合わない | **保留**。案は §1 |
| 40 | 表の Vt8r-W1 の要約『V1 効果 1e-3 vs V3 閾値 0.1/0.05』 | 矛盾しない（V1 の効果と V3 の閾値の記述。E4 の Self→Self の訂正とも無関係の可能性） | 要確認のみ（§2） |
| 234 | 『Self→Self（α=1）の効果も ±2.7×10⁻³ 程度』（根拠メモ） | A・B・C とは矛盾しない。数値は**最大値**を代表値のように書いており、訂正値と合わない | 案は §3 |
| 391 | 表の見出し『E4 の陽性対照が 10⁻³ で感度がない』 | 同上 | 案は §4 |
| 306・801 | G1-b と主解析の比較が『（別 GPU・別時刻・別コミット）』 | **矛盾の可能性**: 主解析（2026-09-21）の GPU は個別未確認。『別 GPU』は確認できていない（G1 の保存結果には H100 NVL の記録があるが、主解析が同じ GPU でなかったとは言えない） | 案は §5 |
| 135・958（英文）・824 付近 | 『環境差』『compute-environment difference』『実行環境だけが違う』 | **断定が強い**: 主解析と G1 の GPU・ドライバの記録がなく、実際に環境が違ったかは未確認（違う可能性は高いが記録なし）。824・437 行は『記録がない』と正しく書いている | 案は §6（任意） |
| 328（D-4 Mediated attenuation [既存]、mediator L3） | 元の実験 A の数値として正しい | 矛盾しないが、追加検証（B で mediator L6）への言及がなく、読者が L3 を安定した選択と誤解しうる | 案は §7（任意） |
| 324・551・1014・1194、`review.md` 149・401 | A・B・C の説明（適用済み） | 矛盾なし（`review.md` 401 は、私が前回の適用で入れた日本語の重複『報告する（元の実験）ことを報告し』を修正済み。1 行のみ。バックアップ・差分: `rebuttal_patches/applied_20261116_e/`） | 適用済み |

## 1. 925 行（GR-2 の英文）— 保留

- **現在の文（該当部分）**: 『… and of the E4 null, which is indeterminate because its own within-task positive control is only about 1e-3; …』
- **訂正案**: 『… and of the E4 null, which is indeterminate because its own within-task positive control (Self→Self injection) is small: the median absolute effect over the 16 model-by-axis conditions is 5.4e-4 (range 6e-5 to 2.7e-3; at most 1e-4 for Qwen Base); …』
- **根拠**: `results/rebuttal/r6_corrections/table22_e4_primary.csv`（self_to_self、16 条件）。保存配列から独立に再計算（水準 B）。
- **対応 Reviewer**: General Response（56jh W3・W4、Vt8r W2 に対応）。
- **文字数**: GR-2 は 1,601 字。案で +100 字前後（約 1,700 字）。
- **任意の追加（承認が必要）**: V3 RQ3 の追加検証を General Response にも入れる場合の文: 『(vi) report the additional re-runs of the V3 discovery analysis, including the run in which the layer with the maximum effect differed.』（約 +130 字）。入れるかは著者の判断。

## 2. 40 行（表の Vt8r-W1 の要約）
- **現在の文**: 『… V1 効果 1e-3 vs V3 閾値 0.1/0.05。代替スコアと自然変化量で較正せよ』。
- A・B・C とは無関係。V1 の効果量の記述が、現在の訂正値（V1 の自然変化量に対する比 0.039–0.328）と整合するか、**要確認**（案は作らない。確認後に必要なら追加）。

## 3. 234 行（根拠メモ）
- **現在の文**: 『**陽性対照が機能していない**: Self→Self（α=1）の効果も ±2.7×10⁻³ 程度で、Transfer Ratio は全行で計算不能（|E[S→S]|<0.05、paper.txt 4740–4745）。』
- **訂正案**: 『**陽性対照が機能していない**: Self→Self（α=1）の効果も小さく（|効果| の中央値 5.4×10⁻⁴、16 条件の範囲 6×10⁻⁵〜2.7×10⁻³）、Transfer Ratio は全行で計算不能（|E[S→S]|<0.05、paper.txt 4740–4745）。』
- 根拠・Reviewer: §1 と同じ（56jh W4、Vt8r W2）。

## 4. 391 行（表の見出し）
- **現在の文**: 『**E4 の陽性対照が 10⁻³ で感度がない**』。
- **訂正案**: 『**E4 の陽性対照（Self→Self）の効果が小さく（中央値 5.4×10⁻⁴、範囲 6×10⁻⁵〜2.7×10⁻³）、感度がない**』。

## 5. 306・801 行（『別 GPU』）
- **現在の文**: 306 行『…との比較は参考値（別 GPU・別時刻・別コミット）…』、801 行『参考値（別 GPU・別時刻・別コミット）。許容は設けていない』。
- **問題**: 主解析（2026-09-21）の GPU は個別未確認で、G1-b と別の GPU であったことは確認できていない。
- **訂正案**: 『（別時刻・別コミット。主解析の GPU・ノードの記録がなく、G1-b と同一かは不明）』。
- 根拠: 主解析のログ・manifest に GPU 型番・ホストの記録なし（`rq3_rerun_analysis.md` §2）。同種の記述（811・824 行）は『記録がなく不明』と正しく書かれている。

## 6. 135 行・958 行（英文）・その他（任意）
- 135 行『環境差（G1 保存 CSV［iag-02］と主解析 raw CSV。同じ mean-softmax で、実行環境だけが違う）』→ 『…（G1 保存 CSV［iag-02］と主解析 raw CSV。同じ mean-softmax。主解析の実行環境の記録がなく、実行環境が違った可能性がある）』。
- 958 行（英文）『a compute-environment difference whose cause (GPU, driver, kernels) we have not identified』→ 『a possible compute-environment difference (the GPU and software of the original run were not recorded)』。
- 501 行『実行環境の違いと整合します』は、『整合』なので修正不要。

## 7. 328 行（D-4）に追加する 1 文（任意）
- 『（V3 RQ3 の追加検証 2 回では、mediator 層は H100 NVL で L3、先行の H100 では L6 となった。mediator 層は argmax で選ばれる探索的な選択で、数値の小さな差で変わりうる。Confirmation の M の信頼区間は、元の実験・追加検証 2 回のいずれでも 0 を含む。）』
- 根拠: `rq3_rerun_analysis.md` §3.3。

## 8. 適用の手順（承認後）
1. 適用直前に G2 側へ再確認し、SHA-256（`rebuttal_draft.md` `2f957eef…`、`review.md` `00ab320d…`）を照合。
2. バックアップ・差分・ハッシュを `rebuttal_patches/` に保存。
3. 925 行は、著者の明示の承認があるまで変更しない。

## 9. 適用の状況（2026-11-16、人の指示 5ec86633）

- **適用済み**（`rebuttal_draft.md`、G2 担当 emo2-54 に事前確認済み、バックアップ・差分・ハッシュ: `rebuttal_patches/applied_20261116_f/`、適用後 SHA-256 `0e6ca400…`）: **234 行**（Self→Self を中央値・範囲で表記。根拠: `r6_corrections/table22_e4_primary.csv`、水準 B）、**391 行**（表の見出し）、**306・801 行**（『別 GPU』の断定を、『別時刻・別コミット。主解析の GPU・ノードの記録がなく、同一かは不明』に訂正）、**135 行**・**958 行（英文）**（環境差を原因として断定しない表現に）、**328 行**（追加検証 2 回の mediator 層 L3／L6 の必要最小限の補足）。
- **変更なし**: **40 行**（査読者の指摘の要約。V1 の一次由来の保存値でも Table 21 の介入の大きさは 7.5×10⁻⁴〜8.2×10⁻³ で、10⁻³ 台と整合。変更不要）、**925 行（保留。変更していない）**。
- G2 の未確定の数値は、どこにも引用していない。
