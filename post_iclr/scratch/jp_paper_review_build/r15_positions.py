"""第 15 回（Step 12）: 対応表の本文の位置（現行の .tex の行、PDF のページ）を、語句の検索で求める。読み取りのみ。"""
import re, subprocess, sys
TEX = "iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex"
PDF = sys.argv[1]
tex = open(TEX).read().split("\n")
app = next(i for i, l in enumerate(tex) if l.startswith("\\appendix"))
def pages():
    out = []
    for p in range(1, 12):
        t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), PDF, "-"], capture_output=True, text=True).stdout
        out.append(re.sub(r"\s+", "", t))
    return out
PG = pages()
def pos(tex_phrase, pdf_phrase):
    ln = next((i + 1 for i, l in enumerate(tex[:app]) if not l.lstrip().startswith("%") and tex_phrase in l), None)
    key = re.sub(r"\s+", "", pdf_phrase)
    pg = next((i + 1 for i, t in enumerate(PG) if key in t), None)
    return ln, pg
A = {
 "56jh-W1": [("枠組みの文", "全体図は付録の図\\ref{fig:overall_framework_main}に示す", "全体図は付録の図"), ("散布図", "\\label{fig:reader_self_scatter}", "モデル別のReader"), ("V1 層別図", "\\label{fig:v1_layer_profiles}", "V1の層別プロファイル。上段"), ("V3 のピーク記述", "生成段階と層の関係（Qwen 2.5 Instruct", "生成段階と層の関係（Qwen")],
 "56jh-W2": [("平坦化の注意", "この正規化は候補分布を大きく平坦化する", "この正規化は候補分布を大きく平坦化"), ("代替採点", "代替の採点方式でも正であった", "代替の採点方式でも正であった")],
 "56jh-W3": [("Writer 統制", "Writerの変化量を統制すると偏相関", "Writerの変化量を統制すると")],
 "56jh-W4": [("直接交差デコード", "直接的な交差デコードは大きな負の性能", "直接的な交差デコードは大きな負"), ("タスク間介入", "タスク間介入（cross-task interventions）", "cross-taskinterventions"), ("限界", "失敗した介入や統計的に頑健でない効果", "失敗した介入や統計的に頑健でない効果")],
 "56jh-W5": [("Gate の部位", "指定した部位（L14", "指定した部位（L14"), ("Gate の推定値", "主解析（L14", "主解析（L14"), ("事後の感度分析", "事後の感度分析として", "事後の感度分析として")],
 "56jh-W6": [("teacher forcing", "teacher forcingの固定標準応答上", "teacherforcingの固定標準応答上"), ("限界", "teacher-forced軌跡の解析", "teacher-forced軌跡の解析")],
 "56jh-W7": [("考察のガードレール", "心理的ガードレールを確立していない", "心理的ガードレールを確立していない"), ("要旨", "そのような介入", "そのような介入")],
 "ncUV-W1": [("競合仮説の定義", "四つの競合仮説", "四つの競合仮説"), ("V2 の見出し", "V2：事後学習に関連する差異は一様な情報消失", "V2：事後学習に関連する差異は一様な情報消失")],
 "ncUV-W2": [("限界", "EmoBankとAIPsy-Affectの2つのデータセット", "2つのデータセット、数値評定課題")],
 "ncUV-W3": [("はじめに（動機）", "本研究の動機は、一部のInstructモデル", "本研究の動機は")],
 "ncUV-Q1": [("貢献", "本研究の主な貢献は以下の通りである", "本研究の主な貢献は以下の通りである")],
 "ncUV-Q2": [("実験設定", "\\section{実験設定}", "実験設定")],
 "Vt8r-W1": [("閾値", "元の充足性閾値", "元の充足性閾値")],
 "Vt8r-W2": [("E4 判定不能", "因果的交換可能性は判定不能", "因果的交換可能性は判定不能")],
 "Vt8r-Q1": [("代替スコア 4 モデル", "代替採点の再解析は8モデル中4モデル", "代替採点の再解析は8モデル中4モデル")],
 "Vt8r-Q2": [("陽性対照", "同一タスク内のSelf→Self陽性対照", "同一タスク内のSelf→Self陽性対照")],
 "Vt8r-Q3": [("事後に選ばれた層", "事後に選ばれたものである", "事後に選ばれたものである")],
 "Vt8r-Q4": [("符号付き基準", "符号付き方向性基準", "符号付き方向性基準")],
 "Vt8r-C1": [("限界（較正）", "較正も未解決", "較正も未解決")],
}
print("| 指摘 ID | 位置（現行の `.tex` の行、PDF のページ） |\n|---|---|")
for k, items in A.items():
    cells = []
    for name, tp, pp in items:
        ln, pg = pos(tp, pp)
        cells.append(f"{name}（行 {ln if ln else '未検出'}、p.{pg if pg else '未検出'}）")
    print(f"| {k} | " + "／".join(cells) + " |")
