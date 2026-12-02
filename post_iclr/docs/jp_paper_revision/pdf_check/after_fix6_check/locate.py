import re,json,html,sys
from PIL import Image
import numpy as np
sys.path.insert(0,'.')
src=open('iclr2027_conference_JP.tex',encoding='utf8').read()
old=open('/mnt/nas/home/hiromi/src/emo2/docs/jp_paper_revision/baseline_20261115/backup_pdffix3/iclr2027_conference_JP.tex',encoding='utf8').read()
def blocks(src):
    out=[]
    for pat,k in((r'\{\\color\{red\}','block'),(r'\\textcolor\{red\}\{','cell')):
        for m in re.finditer(pat,src):
            ls=src.rfind('\n',0,m.start())+1
            if src[ls:m.start()].lstrip().startswith('%'): continue
            j=m.end();d=1;i=j
            while d and i<len(src):
                c=src[i]
                if c=='{' and src[i-1]!='\\':d+=1
                elif c=='}' and src[i-1]!='\\':d-=1
                i+=1
            out.append((k,m.start(),i,src[j:i-1],src.count('\n',0,m.start())+1))
    out.sort(key=lambda x:x[1]); top=[];end=-1
    for b in out:
        if b[1]>=end: top.append(b); end=b[2]
    return top
norm=lambda t:re.sub(r'\s+','',t)
def body(b):
    return norm("\n".join(l for l in b.split("\n") if not l.lstrip().startswith('%')))
cur=blocks(src); prev=blocks(old)
prevset={}
for b in prev: prevset[body(b[3])]=b
new=[b for b in cur if body(b[3]) not in prevset]
print('top-level current',len(cur),'prev',len(prev),'new(text不一致)',len(new))
for b in new: print(' new',b[0],'line',b[4],body(b[3])[:50])
gone=[b for b in prev if body(b[3]) not in {body(c[3]) for c in cur}]
print('prev blocks changed/removed',len(gone))
for b in gone: print(' gone',b[0],'line',b[4],body(b[3])[:50])
json.dump({'new':[b[4] for b in new],'gone':[b[4] for b in gone]},open('newgone.json','w'))
