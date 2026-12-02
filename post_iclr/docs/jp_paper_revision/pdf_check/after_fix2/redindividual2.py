import re,json,html
from PIL import Image
import numpy as np
src=open("iclr2027_conference_JP.tex",encoding="utf-8").read()
# --- PDF 語の列 ---
words=[]; pages={}
cur=0
for line in open("bbox.html",encoding="utf-8"):
    m=re.match(r'\s*<page width="([\d.]+)" height="([\d.]+)"',line)
    if m: cur+=1; pages[cur]=(float(m.group(1)),float(m.group(2))); continue
    m=re.match(r'\s*<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*)</word>',line)
    if m and float(m.group(3))>66: words.append((cur,*map(float,m.groups()[:4]),html.unescape(m.group(5))))
stream=""; owner=[]
for i,w in enumerate(words):
    t=re.sub(r"\s+","",w[5]); stream+=t; owner+= [i]*len(t)
imgs={}
def isred(i):
    p,x0,y0,x1,y1,t=words[i]
    if p not in imgs: imgs[p]=np.array(Image.open(f"png100/p-{p:03d}.png").convert("RGB"))
    sc=100/72; a=imgs[p][int(y0*sc):int(y1*sc)+1,int(x0*sc):int(x1*sc)+1]
    if a.size==0: return None
    r,g,b=a[...,0].astype(int),a[...,1].astype(int),a[...,2].astype(int)
    nonwhite=(r+g+b)<640
    if nonwhite.sum()<3: return None
    red=((r-g)>50)&((r-b)>50)
    return red.sum()/nonwhite.sum()
norm=lambda t:re.sub(r"\s+","",t)
def clean(b):
    b="\n".join(l for l in b.split("\n") if not l.lstrip().startswith("%"))
    b=re.sub(r"\\(texttt|textbf|emph|textit|text|mathrm|citep|citet|cite)\{([^}]*)\}",r"\2",b)
    b=re.sub(r"\\(ref|label)\{[^}]*\}","\x00",b)
    b=re.sub(r"\\(begin|end)\{[^}]*\}(\[[^\]]*\])?(\{[^}]*\})?","\x00",b)
    b=re.sub(r"\\includegraphics(\[[^\]]*\])?\{[^}]*\}","\x00",b)
    b=re.sub(r"\\caption(\[[^\]]*\])?\{","",b)
    b=re.sub(r"\\[a-zA-Z]+\*?","",b); b=re.sub(r"[{}$\\~^_&\[\]]","",b)
    return b
blocks=[]
def scan(pat,kind):
    for m in re.finditer(pat,src):
        j=m.end(); d=1; k=j
        while d and k<len(src):
            c=src[k]
            if c=="{" and src[k-1]!="\\": d+=1
            elif c=="}" and src[k-1]!="\\": d-=1
            k+=1
        ln=src.count("\n",0,m.start())+1
        # コメント行の中のものは除く
        ls=src.rfind("\n",0,m.start())+1
        if src[ls:m.start()].lstrip().startswith("%"): continue
        blocks.append((kind,ln,src[j:k-1]))
scan(r"\{\\color\{red\}","block"); scan(r"\\textcolor\{red\}\{","cell")
results=[]
def occurrences(sub):
    k=stream.find(sub)
    while k>=0:
        yield k
        k=stream.find(sub,k+1)
def window_ok(w):
    best=None
    for s0 in occurrences(w):
        a=owner[s0]; z=owner[s0+len(w)-1]
        fr=[isred(i) for i in range(a,z+1)]; fr=[f for f in fr if f is not None]
        if not fr: continue
        frac=sum(1 for f in fr if f>0.5)/len(fr)
        if best is None or frac>best[0]: best=(frac,words[a][0])
    return best
for kind,ln,b in blocks:
    t=clean(b); segs=[norm(x) for x in t.split("\x00")]; segs=[x for x in segs if len(x)>=8]
    if not segs: results.append((kind,ln,"判定不能(短い/数式)",None)); continue
    wins=[]
    for sg in segs:
        n=len(sg); k=min(6,max(1,n//14)); step=max(1,(n-14)//max(1,k-1)) if k>1 else 0
        for j in range(k): wins.append(sg[j*step:j*step+14] if n>=14 else sg)
    res=[window_ok(w) for w in wins]
    found=[r for r in res if r]; ok=[r for r in found if r[0]>=0.9]
    pg=sorted({r[1] for r in ok})
    results.append((kind,ln,"検査",(len(wins),len(found),len(ok),pg[:3])))
json.dump(results,open("redindividual2.json","w"),ensure_ascii=False)
print("ブロック総数",len(results))
def verdict(r):
    if r[2]!="検査": return "判定不能"
    n,f,o,pg=r[3]
    if f==n and o==n: return "確認(全断片が赤)"
    if f>0 and o==f and f>=0.6*n: return "確認(見つかった断片は全て赤、一部は数式・参照で未検出)"
    return "要目視"
V=[verdict(r) for r in results]
import collections; print(collections.Counter(V))
for r,v in zip(results,V):
    if v in("要目視","判定不能"): print(v,r)
