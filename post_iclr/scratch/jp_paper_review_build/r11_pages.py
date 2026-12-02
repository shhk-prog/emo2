import sys
sys.path.insert(0,'.')
from measure_round8 import lines_by_page
def summ(pdf):
    out=[]
    for i,ls in enumerate(lines_by_page(pdf)[:11],1):
        body=sorted((l for l in ls if 60<l['ymin']<745), key=lambda l:l['ymin'])
        first="".join(body[0]['text'].split())[:14]; last="".join(body[-1]['text'].split())[:14]
        out.append((i,round(body[-1]['ymax'],1),first,last))
    return out
for a,b in zip(summ(sys.argv[1]),summ(sys.argv[2])):
    print(a, '|', b[1:], '' if a[1:]==b[1:] else '  <== diff')
