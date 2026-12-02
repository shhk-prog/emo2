import re,subprocess,sys
src=open("iclr2027_conference_JP.tex",encoding="utf-8").read()
pages=subprocess.run(["pdftotext","-raw","iclr2027_conference_JP.pdf","-"],capture_output=True,text=True).stdout.split("\f")
norm=lambda t:re.sub(r"\s+","",t)
P=[norm(p) for p in pages]; ALL="".join(P)
def clean(b):
    b="\n".join(l for l in b.split("\n") if not l.lstrip().startswith("%"))
    b=re.sub(r"\\(texttt|textbf|emph|textit|text|mathrm|citep|citet|ref|label|cite)\{([^}]*)\}",r"\2",b)
    b=re.sub(r"\\[a-zA-Z]+\*?","",b); b=re.sub(r"[{}$\\~^_&\[\]]","",b)
    return norm(b)
blocks=[]
i=0
while True:
    j=src.find("{\\color{red}",i)
    if j<0:break
    d=0;k=j
    while k<len(src):
        if src[k]=="{" and src[k-1]!="\\":d+=1
        elif src[k]=="}" and src[k-1]!="\\":
            d-=1
            if d==0:break
        k+=1
    blocks.append(("block",src.count("\n",0,j)+1,src[j+len("{\\color{red}"):k]));i=k
for m in re.finditer(r"\\textcolor\{red\}\{",src):
    j=m.end();d=1;k=j
    while d and k<len(src):
        if src[k]=="{":d+=1
        elif src[k]=="}":d-=1
        k+=1
    blocks.append(("cell",src.count("\n",0,m.start())+1,src[j:k-1]))
found=miss=0;rows=[]
for kind,ln,b in blocks:
    t=clean(b)
    if len(t)<6: rows.append((kind,ln,"短すぎ",t[:20]));continue
    key=t[:14]
    pg=[n+1 for n,p in enumerate(P) if key in p]
    if pg: found+=1; rows.append((kind,ln,"有",pg[0]))
    else: miss+=1; rows.append((kind,ln,"無",t[:30]))
print("赤字ブロック(color{red})",sum(1 for b in blocks if b[0]=="block"),"件、textcolor{red}",sum(1 for b in blocks if b[0]=="cell"),"件")
print("PDF文面で先頭が確認できた",found,"確認できず",miss)
for r in rows:
    if r[2]!="有": print(r)
import json;json.dump(rows,open("redcheck.json","w"),ensure_ascii=False)
