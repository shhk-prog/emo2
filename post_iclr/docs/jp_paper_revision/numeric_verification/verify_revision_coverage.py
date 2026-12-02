"""初稿（construction/code-generation/original/iclr2027_conference_JP.tex.before）と現在の原稿を比較し、次を検査する
（2026-11-15、標準ライブラリのみ。static_check.py とは別の独立実装。文字単位）。
(1) 現在の原稿で、初稿から変わった箇所のうち『赤字でも、コメントでも、[LAYOUT-FIX] でもない（＝赤字表示されない）』テキストが、
    初稿に存在する文（変更されていない文）だけであるか。新しい文が赤字の外にあれば報告する。
(2) 初稿の文が削除・変更された箇所で、削除・変更された部分がすべて現在の原稿のコメント（修正前）に保存されているか。
V3 新設小節（マーカー間）は、赤字の外のテキストを個別に報告する。"""
import re, difflib
ORIG="aidlc/spaces/default/intents/261114-jp-paper-revision/construction/code-generation/original/iclr2027_conference_JP.tex.before"
CUR="iclr2027/ICLR_2027/iclr2027_conference_JP.tex"
o=open(ORIG,encoding="utf-8").read(); c=open(CUR,encoding="utf-8").read()
cl=c.split("\n"); ol=o.split("\n")
# --- 現在の原稿の文字マスク: 0=通常, 1=コメント, 2=赤字(本体), 3=レイアウト修正, 4=記号({\color{red}, }) ---
mask=[0]*len(c)
pos=0
for ln in cl:
    if ln.lstrip().startswith("%"):
        for k in range(pos,pos+len(ln)): mask[k]=1
    pos+=len(ln)+1
def close(s,j):
    d=1;k=j
    while d and k<len(s):
        ch=s[k]
        if ch=="\\": k+=2; continue
        if ch=="{": d+=1
        elif ch=="}": d-=1
        k+=1
    return k
def commented(i): return mask[i]==1
for m in re.finditer(r"\{\\color\{red\}",c):
    if commented(m.start()): continue
    e=close(c,m.end())
    for k in range(m.start(),m.end()): mask[k]=4
    mask[e-1]=4
    for k in range(m.end(),e-1):
        if mask[k]==0: mask[k]=2
for m in re.finditer(r"\\textcolor\{red\}\{",c):
    if commented(m.start()): continue
    e=close(c,m.end())
    for k in range(m.start(),m.end()): mask[k]=4
    mask[e-1]=4
    for k in range(m.end(),e-1):
        if mask[k]==0: mask[k]=2
for m in re.finditer(r"^% \[LAYOUT-FIX 開始\].*?^% \[LAYOUT-FIX 終了\][^\n]*$",c,re.S|re.M):
    for k in range(m.start(),m.end()):
        if mask[k]!=1: mask[k]=3
v3a=c.index("% <<V3新設小節:開始>>"); v3b=c.index("% <<V3新設小節:終了>>")
norm=lambda t:re.sub(r"\s+","",t)
_ctext="".join(c[k] for k in range(len(c)) if mask[k]==1)
_ctext=re.sub(r"(?:再)?修正日時:\s*[\d-]+ [\d:]+|修正前:|旧文[^:：]*[:：]","",_ctext)   # 見出しの語を除き、複数行にまたがる修正前を連結して比較する
comments=norm(_ctext.replace("%",""))   # 行頭の % を除いて、複数行のコメントを連結する
o_all=norm("".join(l for l in ol if not l.lstrip().startswith("%")))
# 行オフセット
offs=[0]
for l in cl: offs.append(offs[-1]+len(l)+1)
sm=difflib.SequenceMatcher(None,ol,cl,autojunk=False)
new_unmarked=[]; unsaved=[]; v3_unmarked=[]; hunks=0
for tag,i1,i2,j1,j2 in sm.get_opcodes():
    if tag=="equal": continue
    hunks+=1
    a,b=offs[j1],offs[j2]
    U="".join(c[k] for k in range(a,b) if mask[k]==0)   # 赤字・コメント・レイアウトの外のテキスト
    inv3=(v3a<=a<=v3b)
    A="".join(l+"\n" for l in ol[i1:i2] if not l.lstrip().startswith("%"))
    # (1) 赤字の外のテキストが初稿に存在するか
    if norm(U) and norm(U) not in o_all:
        # 行ごとに調べる
        for k in range(j1,j2):
            seg="".join(c[t] for t in range(offs[k],offs[k+1]-1) if mask[t]==0)
            if norm(seg) and norm(seg) not in o_all:
                (v3_unmarked if inv3 else new_unmarked).append((k+1,seg.strip()[:100]))
    # (2) 初稿側の削除・変更部分の保存
    nA,nU=norm(A),norm(U)
    if nA:
        sm2=difflib.SequenceMatcher(None,nA,nU,autojunk=False)
        for t,x1,x2,y1,y2 in sm2.get_opcodes():
            if t in("delete","replace"):
                seg=nA[x1:x2]
                if len(seg)>=3 and seg not in comments: unsaved.append((i1+1,seg[:90]))
print("変更ハンク",hunks)
print("(1) 赤字・コメント・[LAYOUT-FIX] の外にある新しいテキスト:",len(new_unmarked))
for j,s in new_unmarked: print("   現在",j,s)
print("    うち V3 新設小節の内側:",len(v3_unmarked))
for j,s in v3_unmarked: print("   現在",j,s)
print("(2) 修正前コメントに保存されていない、初稿の削除・変更部分:",len(unsaved))
for i,s in unsaved: print("   初稿",i,s)
