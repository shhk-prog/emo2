"""改稿の位置（.tex の行番号と PDF のページ）を、語句で探して表示する（読み取りのみ）。"""
import subprocess

TEX = "/mnt/nas/home/hiromi/src/emo2/iclr2027/ICLR_2027/iclr2027_conference_JP_rev.tex"
PDF = "/mnt/nas/home/hiromi/src/emo2/scratch/jp_paper_review_build/rev_build/iclr2027_conference_JP_rev.pdf"
PDFTOTEXT = "pdftotext"

# 語句（.tex 内で一意に探せるもの）と、その位置の名前
PHRASES = [
    ("ABS_MECH", "この区別は、人間の情動予測能力を維持しつつ自己言及的な情動表現を制御する選択的介入の将来の検討を動機づける"),
    ("INTRO_MOTIV", "本研究の動機は、一部のInstructモデルでSelf-Report評定が完全な中立値"),
    ("INTRO_CONTRIB", "同一の刺激に対して、指示された視点のみが異なる二つの感情評定課題を独立に誘発し"),
    ("RW_SUMMARY", "関連研究の概観."),
    ("SELF_DEF", "Selfの指示は特定のペルソナやロールプレイを明示的に与えるものではない"),
    ("SCORING", "候補長はモデル系列と候補空間によって10、12、15、17と異なるため"),
    ("STAGE_TABLE", "\\label{tab:main-stage-overview}"),
    ("FIG_FRAMEWORK", "\\label{fig:overall_framework_main}"),
    ("RES_TABLE2", "\\label{tab:main-key-results}"),
    ("BEH_HDR", "Behavioral：ReaderとSelfの変化は、課題非特異的な成分を含む記述的な共変動を示す"),
    ("BEH_CONTROLS", "感情カテゴリーを統制した後も相関は正のまま残り"),
    ("BEH_SENS", "事後解析（post hoc）の感度分析として、Qwen BaseのReader--Self変化量相関"),
    ("BEH_NOT_ALL", "代替スコアによる再解析は、現時点で8モデル中4モデルに対してのみ実施した"),
    ("FIG_SCATTER", "\\label{fig:reader_self_scatter}"),
    ("V1_HDR", "V1：共有される情報は共有される因果コードを意味しない"),
    ("V1_RSA_CROSS", "直接的な交差デコードは大きな負の性能を示したが"),
    ("V1_E4", "試験したReader→Self差分ベクトル介入は、ランダム転移統制に対して頑健な特異性を示さなかった"),
    ("V1_CAUSAL_SUB", "V1は、情動関連情報のデコード可能性、表現幾何における記述的な類似性"),
    ("V2_HDR", "V2：事後学習に関連する差異は一様な情報消失を支持しないが、その機構は確定していない"),
    ("V2_ERASURE", "検討したInstructモデルでは、情動関連情報は引き続きデコード可能であったが"),
    ("V3_HDR", "V3：デコード可能性は頑健な因果制御を保証しない"),
    ("V3_GATE_NOGO", "GateのNO\\_GOは、指定した部位"),
    ("V3_GATE_SENS", "事後の感度分析として、判定基準は主解析のまま"),
    ("V3_H1", "符号付きの方向性基準は、Qwen Discoveryの後に"),
    ("V3_RQ3_ABC", "V3 RQ3の層別結果の再現性には限界がある"),
    ("DISCUSSION", "総じて、本研究の知見は、行動的な共変動"),
    ("GUARDRAIL", "\\subsection{心理的ガードレールへの含意}"),
    ("LIMITS", "\\section{限界}"),
    ("LIM_PROBE", "採点手続き（平均対数尤度に基づくSoftmax）と限定的な介入の検出力も"),
    ("CONCL", "\\section{結論}"),
    ("REPRO", "\\subsection*{Reproducibility Statement}"),
    ("BIB", "\\bibliography{iclr2027_conference}"),
    ("APPENDIX", "\\appendix"),
]


def pdf_pages():
    info = subprocess.run(["pdfinfo", PDF], capture_output=True, text=True).stdout
    n = int([l for l in info.split("\n") if l.startswith("Pages:")][0].split()[1])
    pages = []
    for p in range(1, n + 1):
        out = subprocess.run([PDFTOTEXT, "-f", str(p), "-l", str(p), "-layout", PDF, "-"], capture_output=True, text=True).stdout
        pages.append(out.replace(" ", "").replace("\n", ""))
    return pages


def main():
    lines = open(TEX, encoding="utf-8").read().split("\n")
    pages = pdf_pages()
    for key, phrase in PHRASES:
        needle = phrase.replace(" ", "")
        hit_line = None
        for i, l in enumerate(lines):
            if phrase in l:
                hit_line = i + 1
                break
        hit_page = None
        if needle:
            for p, text in enumerate(pages, start=1):
                if needle[:24] in text:
                    hit_page = p
                    break
        print(f"{key}\tline={hit_line}\tpage={hit_page}")


if __name__ == "__main__":
    main()
