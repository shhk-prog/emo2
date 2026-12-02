import re,json,html,sys
from PIL import Image,ImageDraw
import numpy as np
exec(open('locate.py').read().split("cur=blocks(src)")[0])  # reuse blocks(), norm, body
cur=blocks(src)
words=[];pages={};c=0
for line in open('bbox.html',encoding='utf8'):
    m=re.match(r'\s*<page width="([\d.]+)" height="([\d.]+)"',line)
    if m:c+=1;pages[c]=(float(m.group(1)),float(m.group(2)));continue
    m=re.match(r'\s*<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*)</word>',line)
    if m and float(m.group(3))>66: words.append((c,*map(float,m.groups()[:4]),html.unescape(m.group(5))))
stream="";owner=[]
for i,w in enumerate(words):
    t=re.sub(r'\s+','',w[5]);stream+=t;owner+=[i]*len(t)
imgs={}
def img(p):
    if p not in imgs: imgs[p]=np.array(Image.open(f'png100/p-{p:03d}.png').convert('RGB'))
    return imgs[p]
def red(i):
    p,x0,y0,x1,y1,t=words[i];sc=100/72;a=img(p)[int(y0*sc):int(y1*sc)+1,int(x0*sc):int(x1*sc)+1]
    if a.size==0:return None
    r,g,b=[a[...,k].astype(int) for k in range(3)]
    nw=(r+g+b)<640
    if nw.sum()<3:return None
    return float((((r-g)>50)&((r-b)>50)).sum()/nw.sum())
def clean(b):
    b="\n".join(l for l in b.split("\n") if not l.lstrip().startswith('%'))
    b=re.sub(r'\\(texttt|textbf|emph|textit|text|mathrm|citep|citet|cite)\{([^}]*)\}',r'\2',b)
    b=re.sub(r'\\(ref|label)\{[^}]*\}','\x00',b)
    b=re.sub(r'\\(begin|end)\{[^}]*\}(\[[^\]]*\])?(\{[^}]*\})?','\x00',b)
    b=re.sub(r'\\includegraphics(\[[^\]]*\])?\{[^}]*\}','\x00',b)
    b=re.sub(r'\\caption(\[[^\]]*\])?\{','',b)
    b=re.sub(r'\\[a-zA-Z]+\*?','',b);b=re.sub(r'[{}$\\~^_&\[\]]','',b)
    return b
def occ(sub):
    k=stream.find(sub)
    while k>=0: yield k; k=stream.find(sub,k+1)
res=[]
for b in cur:
    kind,s,e,txt,ln=b
    segs=[norm(x) for x in clean(txt).split('\x00')];segs=[x for x in segs if len(x)>=8]
    if not segs: res.append(dict(line=ln,kind=kind,status='判定不能(短い/数式のみ)'));continue
    sg=segs[0];w0=sg[:14] if len(sg)>=14 else sg
    sg2=segs[-1];w1=sg2[-14:] if len(sg2)>=14 else sg2
    best=None
    for k0 in occ(w0):
        # 終端: k0 以降で最初の w1
        k1=stream.find(w1,k0)
        if k1<0:continue
        a=owner[k0];z=owner[k1+len(w1)-1]
        if z-a>1500:continue
        fr=[red(i) for i in range(a,z+1)];fr=[f for f in fr if f is not None]
        if not fr:continue
        frac=sum(1 for f in fr if f>0.5)/len(fr)
        if best is None or frac>best['frac']: best=dict(frac=frac,a=a,z=z,n=len(fr),nred=sum(1 for f in fr if f>0.5))
    if not best: res.append(dict(line=ln,kind=kind,status='PDF内で範囲を特定できず'));continue
    best.update(line=ln,kind=kind,page=words[best['a']][0],pageend=words[best['z']][0])
    res.append(best)
json.dump(res,open('runcheck.json','w'),ensure_ascii=False)
import collections
def st(r):
    if 'frac' not in r:return r['status']
    return '全語が赤' if r['frac']>=0.97 else ('大半が赤(要目視)' if r['frac']>=0.8 else '要目視')
print(collections.Counter(st(r) for r in res))
for r in res:
    if st(r)!='全語が赤': print(r['line'],r['kind'],st(r),{k:r.get(k) for k in('frac','n','nred','page','pageend')})
