import json,re
exec(open("redindividual2.py",encoding="utf-8").read().split("results=[]")[0])
from PIL import Image, ImageDraw
res=json.load(open("redindividual2.json"))
def window_loc(w):
    best=None
    for s0 in occurrences(w):
        a=owner[s0]; z=owner[s0+len(w)-1]
        fr=[isred(i) for i in range(a,z+1)]; fr=[f for f in fr if f is not None]
        if not fr: continue
        frac=sum(1 for f in fr if f>0.5)/len(fr)
        if best is None or frac>best[0]: best=(frac,a,z)
    return best
def occurrences(sub):
    k=stream.find(sub)
    while k>=0:
        yield k; k=stream.find(sub,k+1)
todo=[]
bl={ (k,l):b for k,l,b in blocks}
for (kind,ln,st,info) in res:
    if st!="検査": todo.append((kind,ln)); continue
    n,f,o,pg=info
    if not (f==n and o==n) and not (f>0 and o==f and f>=0.6*n): todo.append((kind,ln))
crops=[]
for kind,ln in todo:
    b=bl[(kind,ln)]; t=clean(b); segs=[norm(x) for x in t.split("\x00")]; segs=[x for x in segs if len(x)>=8]
    locs=[]
    for sg in segs:
        for j in range(0,max(1,len(sg)-13),max(1,len(sg)//4 or 1)):
            w=sg[j:j+14]; r=window_loc(w)
            if r: locs.append(r)
    if not locs: crops.append((kind,ln,None,None)); continue
    # 最も多いページ
    from collections import Counter
    pg=Counter(words[l[1]][0] for l in locs).most_common(1)[0][0]
    ws=[words[i] for l in locs if words[l[1]][0]==pg for i in range(l[1],l[2]+1)]
    y0=min(w[2] for w in ws); y1=max(w[4] for w in ws)
    crops.append((kind,ln,pg,(y0,y1)))
print("目視対象",len(todo),"位置特定",sum(1 for c in crops if c[2]))
json.dump(crops,open("crops.json","w"))
sc=100/72; sheets=[]; cur=[]; h=0
for kind,ln,pg,yy in crops:
    if pg is None: continue
    im=Image.open(f"png100/p-{pg:03d}.png").convert("RGB"); W,H=im.size
    y0=max(0,int(yy[0]*sc)-12); y1=min(H,int(yy[1]*sc)+12)
    if y1-y0>330: y1=y0+330
    c=im.crop((60,y0,W-50,y1)); d=ImageDraw.Draw(c); d.rectangle((0,0,230,14),fill=(255,255,200)); d.text((3,1),f"{kind} L{ln} p.{pg}",fill=(0,0,0))
    if h+c.size[1]>1500 and cur: sheets.append(cur); cur=[]; h=0
    cur.append(c); h+=c.size[1]+6
if cur: sheets.append(cur)
for i,s in enumerate(sheets,1):
    W=max(c.size[0] for c in s); H=sum(c.size[1]+6 for c in s)
    sh=Image.new("RGB",(W,H),(255,255,255)); y=0
    for c in s: sh.paste(c,(0,y)); y+=c.size[1]+6
    sh.save(f"sheet{i}.png")
print("シート数",len(sheets))
print("位置不明:",[(c[0],c[1]) for c in crops if c[2] is None])
