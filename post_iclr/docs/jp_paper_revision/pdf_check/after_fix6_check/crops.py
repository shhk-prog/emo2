import re,html
from PIL import Image,ImageDraw
words=[];c=0
for line in open('bbox.html',encoding='utf8'):
    m=re.match(r'\s*<page ',line)
    if m:c+=1;continue
    m=re.match(r'\s*<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*)</word>',line)
    if m: words.append((c,*map(float,m.groups()[:4]),html.unescape(m.group(5))))
stream="";owner=[]
for i,w in enumerate(words):
    t=re.sub(r'\s+','',w[5]);stream+=t;owner+=[i]*len(t)
targets=[('01_S1_line210','候補トークン数で平均した条件付き対数尤度（token',1,4),
('02_S2_line2191','本研究では、自由生成された単一',1,33),
('03_S4_line2446','EOSトークンは付与せず',1,35),
('04_S5_line4212','PhaseCでは、同一のhidden',1,54),
('05_S6a_line6855','Base Plain modelの81-state',1,83),
('06_S6b_line9860','V3は81-state VA candidate',1,115),
('07_Qhead_line9939','State Induction Gateの定量結果',0,None),
('08_S4fix_line10287','ReaderとSelfの双方の内部表現から情動関連情報',1,None),
('09_fig1cap_226','に、実験フレームワーク全体の概要',1,None),
('10_fig2cap_561','に、モデル別のReader',1,None),
('11_fig3cap_593','の上段と中段に、層別のデコード可能性プロ',1,None),
('12_fig4cap_758','に、生成段階と層の関係を示す',1,None)]
for name,key,_,pg in targets:
    k=re.sub(r'\s+','',key)
    hits=[]; s=stream.find(k)
    while s>=0:
        hits.append(owner[s]); s=stream.find(k,s+1)
    if pg: hits=[h for h in hits if words[h][0]==pg] or hits
    if not hits: print(name,'NOT FOUND'); continue
    h=hits[0]; p,x0,y0,x1,y1,t=words[h]
    im=Image.open(f'png100/p-{p:03d}.png').convert('RGB'); sc=100/72
    top=max(0,int((y0-30)*sc)); bot=min(im.height,int((y1+90)*sc))
    im.crop((0,top,im.width,bot)).save(f'crop_{name}.png'); print(name,'page',p,len(hits),'hits')
