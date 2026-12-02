# `rebuttal_draft.md` 925 行・324 行後半の確認（**どちらも変更していない**、2026-11-15、Intent 261114-jp-paper-revision）

Written for: 査読回答ファイルを管理する著者。

## 1. 925 行（General Response GR-2 の英文）

- **現行文**: 『… (iii) weaken the interpretation of the behavioral coupling, which contains a large task-non-specific component (56jh-W3), and of the E4 null, which is indeterminate because its own within-task positive control is only about 1e-3; …』
- **誤りの内容**: 『about 1e-3』は、Self→Self の 16 条件（8 モデル×Valence・Arousal）の |効果| の中央値（5.4×10⁻⁴）の約 2 倍で、最大（2.7×10⁻³）の約 1/3。どの代表値とも合わない。
- **訂正案（元のパッチ案を改めた文）**: 『… and of the E4 null, which is indeterminate because its own within-task positive control (Self→Self injection) is small: the median absolute effect over the 16 model-by-axis conditions is 5.4e-4 (range 6e-5 to 2.7e-3; at most 1e-4 for Qwen Base); …』
- **根拠**: `results/rebuttal/r6_corrections/table22_e4_primary.csv` の self_to_self（16 条件、|効果| 6×10⁻⁵〜2.7×10⁻³、中央値 5.37×10⁻⁴、Qwen Base は 1×10⁻⁴ 以下）。保存配列から独立に再計算（水準 B）。
- **対応する Reviewer**: General Response（全体への回答）。内容は 56jh（W3 行動結合、W4 E4 の陰性結果）と Vt8r（W2 E4 の陰性結果の代替説明）に対応。同じ誤りは 56jh W4・Vt8r W2 の本文で訂正済み。
- **文字数**: GR-2 は現在 **1,601 字**（919 行の見出し）。925 行の文は 595 字。元のパッチ案は +122 字（1,723 字）、上の訂正案は +100 字前後（1,700 字前後）。（以前の報告の『約 170 字増』は誤りで、正しくは +122 字。）
- **投稿先の文字数制限**:
  - 公式の [ICLR 2027 Author Guidelines](https://iclr.cc/Conferences/2027/AuthorGuidelines) は『There is a word limit for each comment, but there is no limit on the number of comments』とあるだけで、**数値の記載がない**。また『word』で、『character』ではない。
  - 第三者の記事（apjraise.org）は『語数の規定なし』とし、公式と食い違う。別の記事は 2025 年に 5,000 字とするが、2025 年の二次情報。
  - **結論: 制限値は確認できなかった**。実際の上限は OpenReview の入力欄で決まる。`rebuttal_draft.md` 843 行の暫定目安（2,000〜2,500 字）には、1,700 字前後なら収まる。投稿前に入力欄で確認する。
  - 投稿先（フォーラム直下か、各査読者への返信か）と可視範囲は未確認（`rebuttal_draft.md` 844 行）。

## 2. 324 行後半『他の 3 family の H2（decoding 方向、prompt_end）も 1e-3 程度』

### 4.3×10⁻⁵〜3.2×10⁻³ の対応（保存結果から確認）

出典: `v3/results/raw/v3_confirmatory_replication_{llama,gemma,olmo}.json` の `results.h2_sufficiency`（`n_intervention_samples` は各 25）。コード: `v3/primary/run_confirmatory_replication.py`（`prompt_end` に注入、`estimate_interventional_slope(alphas, shifts)` で用量 α に対する OLS 傾き、方向は decoding・Ridge α=10）。

| family（Instruct） | 軸 | 傾き | 95% CI | CI が 0 を含むか |
|---|---|---|---|---|
| Llama-3.2-1B | Valence | **+3.19×10⁻³**（範囲の最大） | [2.19×10⁻³, 4.21×10⁻³] | 含まない |
| Llama-3.2-1B | Arousal | +1.85×10⁻³ | [1.50×10⁻³, 2.18×10⁻³] | 含まない |
| Gemma-3-1B | Valence | −1.11×10⁻³ | [−3.58×10⁻³, 1.98×10⁻³] | 含む |
| Gemma-3-1B | Arousal | −9.0×10⁻⁴ | [−1.98×10⁻³, 6.9×10⁻⁵] | 含む |
| OLMo-2-1B | Valence | **+4.27×10⁻⁵**（範囲の最小） | [−8.4×10⁻⁴, 9.5×10⁻⁴] | 含む |
| OLMo-2-1B | Arousal | −1.43×10⁻⁴ | [−3.3×10⁻⁴, 6.1×10⁻⁵] | 含む |

- **4.3×10⁻⁵〜3.2×10⁻³ は、3 family×2 軸＝6 条件の傾きの絶対値の範囲**（最小 = OLMo の Valence、最大 = Llama の Valence）。符号付きの範囲ではない（負が 3 条件）。絶対値の中央値は約 1.0×10⁻³。
- 『1e-3 程度』は中央値としては妥当だが、範囲の説明としては不正確（最小は 1/20 以下、最大は 3 倍）。95% CI が 0 を含まないのは Llama の 2 条件だけ。
- 先に提示された『10⁻³ 以下（4.3×10⁻⁵〜3.2×10⁻³）』は、上限が 10⁻³ を超えるので**誤り**。採用しない。
- **単位の注意**: この傾きは『用量 α（σ 単位）あたりのシフト』で、Qwen の 0.0055（α=1.0 の全層の最大シフト）とは**量が異なる**。直接の大小比較は避ける。傾きの数式の細部（符号・平均の取り方）は今回は検証していない。

### 訂正案（**未適用**）

『他の 3 family（Llama 3.2・Gemma 3・OLMo 2 の Instruct）の H2（decoding 方向、prompt_end、各 25 件）の Sufficiency の傾き（用量 α に対するシフトの OLS 傾き）は、6 条件（3 family×Valence・Arousal）で絶対値が 4.3×10⁻⁵〜3.2×10⁻³（中央値は約 1.0×10⁻³）。95% CI が 0 を含まないのは Llama の 2 条件（Valence 0.0032、Arousal 0.0018）だけで、残り 4 条件は 0 を含む。傾きは用量あたりの値で、Qwen の 0.0055（α=1.0 の全層の最大シフト）とは量が異なるため、直接は比較しない。』

数値はすべて保存済みの JSON から。新しい数値は作っていない。`rebuttal_draft.md` の 40・234・391 行の同種の記述は、別途確認が必要。
