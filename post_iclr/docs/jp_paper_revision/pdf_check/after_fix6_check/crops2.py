import json
exec(open('runcheck.py').read().split("res=[]")[0])
rc=json.load(open('runcheck.json')); ng=json.load(open('newgone.json'))
skip=set(ng['new'])|set(ng['gone'])
flag=[r['line'] for r in rc if not('frac' in r and r['frac']>=0.97)]
flag=[l for l in flag if l not in skip]
print(len(flag),flag)
byline={b[4]:b for b in cur}
out=[]
for ln in flag:
    kind,s,e,txt,_=byline[ln]
    segs=[norm(x) for x in clean(txt).split('\x00')];segs=[x for x in segs if len(x)>=8]
    if not segs: out.append((ln,None));continue
    best=None
    for sg in segs:
        for st in range(0,max(1,len(sg)-13),max(1,len(sg)//4)):
            w=sg[st:st+14]
            for k in occ(w):
                i=owner[k]; f=red(i)
                if f is not None and f>0.5:
                    best=best or i; break
            if best: break
        if best: break
    out.append((ln,best))
import PIL
from PIL import Image,ImageDraw
ok=[(l,b) for l,b in out if b is not None]; ng_=[l for l,b in out if b is None]
print('located',len(ok),'not located',ng_)
for l,b in ok:
    p,x0,y0,x1,y1,t=words[b]; im=Image.open(f'png100/p-{p:03d}.png').convert('RGB'); sc=100/72
    im.crop((0,max(0,int((y0-25)*sc)),im.width,min(im.height,int((y1+60)*sc)))).save(f'c2_{l:05d}_p{p}.png')
import glob
fs=sorted(glob.glob('c2_*.png'))
for s in range(0,len(fs),9):
    part=fs[s//9*9:s//9*9+9] if False else fs[s:s+9]; ims=[Image.open(f) for f in part]
    H=sum(i.height+18 for i in ims); W=max(i.width for i in ims)
    sh=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(sh); y=0
    for f,i in zip(part,ims): d.text((4,y+3),f,fill='blue'); y+=18; sh.paste(i,(0,y)); y+=i.height
    sh.save(f'sheet2_{s//9+1}.png'); print(f'sheet2_{s//9+1}',sh.size,len(part))
