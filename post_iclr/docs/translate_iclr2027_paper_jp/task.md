# タスクリスト：ICLR 2027 論文 (`iclr2027_conference.tex`) の日本語翻訳

- [x] 翻訳対象ファイルの確認と構造の調査
  - [x] `/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference.tex` の構成・セクション・ラベル・数式・図表の確認
  - [x] 既存の日本語原稿（`ICLR 2027_JP/iclr2027_conference.tex`）とのセクション・用語対応の分析
- [x] 日本語翻訳ファイル `/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP.tex` の作成
  - [x] プリアンブル・LaTeX構成コマンドを保持（日本語コンパイル用の `CJKutf8` 設定を追加）
  - [x] タイトル・Abstract・本文（Section 1〜7、表1・表2、Reproducibility Statement、AI Use Statement）の日本語翻訳
  - [x] Appendix（Section A〜S、5つのTikZ図、表3〜16、全サブセクション見出し・本文）の日本語翻訳および構造整合性の維持
- [x] 構造・LaTeX構文の検証と `walkthrough.md` の作成
  - [x] 環境の開閉（`\begin{...}` / `\end{...}`）、`\label`、`\ref`、`\cite`、`\input` の完全一致確認
